from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, Response
import sqlite3
import csv
import io
from datetime import date, timedelta
from pathlib import Path
import pandas as pd
from sklearn.linear_model import LinearRegression

app = Flask(__name__)
app.secret_key = "change-this-secret-key"
DB = Path(__file__).with_name("smartkadai.db")

def connect():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT DEFAULT 'General',
            price REAL NOT NULL CHECK(price >= 0),
            cost_price REAL NOT NULL DEFAULT 0 CHECK(cost_price >= 0),
            stock INTEGER NOT NULL DEFAULT 0 CHECK(stock >= 0),
            reorder_level INTEGER NOT NULL DEFAULT 5,
            expiry_date TEXT
        );
        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_date TEXT NOT NULL,
            total REAL NOT NULL,
            total_cost REAL NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS sale_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_id INTEGER NOT NULL REFERENCES sales(id),
            product_id INTEGER NOT NULL REFERENCES products(id),
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            unit_cost REAL NOT NULL
        );
        """)
        count = db.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if count == 0:
            sample = [
                ("Rice 1kg", "Staples", 65, 52, 40, 10, None),
                ("Sugar 1kg", "Staples", 48, 39, 25, 8, None),
                ("Milk 500ml", "Dairy", 30, 25, 12, 5, None),
                ("Cooking Oil 1L", "Grocery", 145, 128, 18, 5, None),
                ("Biscuits", "Snacks", 10, 7, 80, 15, None),
                ("Toothpaste", "Personal Care", 55, 43, 14, 5, None),
            ]
            db.executemany("""INSERT INTO products
                (name,category,price,cost_price,stock,reorder_level,expiry_date)
                VALUES (?,?,?,?,?,?,?)""", sample)
        # Demo-only historical sales make reports and the forecast visible immediately.
        # Remove this block if you want to start with a completely empty sales history.
        sales_count = db.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
        if sales_count == 0:
            product_map = {r["name"]: r for r in db.execute("SELECT * FROM products").fetchall()}
            demo_patterns = [
                ("Rice 1kg", 2), ("Sugar 1kg", 1), ("Milk 500ml", 3),
                ("Cooking Oil 1L", 1), ("Biscuits", 5), ("Toothpaste", 1)
            ]
            for day_offset in range(21, 0, -1):
                sale_day = (date.today() - timedelta(days=day_offset)).isoformat()
                daily_items = []
                for index, (product_name, base_qty) in enumerate(demo_patterns):
                    # Small deterministic variation creates a visible sample trend.
                    qty = max(1, base_qty + ((21 - day_offset + index) % 3) - 1)
                    p = product_map.get(product_name)
                    if p:
                        daily_items.append((p, qty))
                total = sum(p["price"] * q for p, q in daily_items)
                total_cost = sum(p["cost_price"] * q for p, q in daily_items)
                cur = db.execute("INSERT INTO sales(sale_date,total,total_cost) VALUES(?,?,?)",
                                 (sale_day, total, total_cost))
                sale_id = cur.lastrowid
                for p, qty in daily_items:
                    db.execute("""INSERT INTO sale_items
                        (sale_id,product_id,quantity,unit_price,unit_cost) VALUES(?,?,?,?,?)""",
                        (sale_id, p["id"], qty, p["price"], p["cost_price"]))

def money(value):
    return round(float(value or 0), 2)


@app.route("/api/voice/summary")
def voice_summary():
    with connect() as db:
        today = date.today().isoformat()
        revenue = db.execute("SELECT COALESCE(SUM(total),0) FROM sales WHERE sale_date=?", (today,)).fetchone()[0]
        profit = db.execute("SELECT COALESCE(SUM(total-total_cost),0) FROM sales WHERE sale_date=?", (today,)).fetchone()[0]
        low = db.execute("SELECT name, stock, reorder_level FROM products WHERE stock <= reorder_level ORDER BY stock").fetchall()
    return jsonify({"revenue": money(revenue), "profit": money(profit), "low_stock": [dict(x) for x in low]})

@app.route("/api/voice/search")
def voice_search():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"products": []})
    with connect() as db:
        rows = db.execute("SELECT name, stock, price FROM products WHERE name LIKE ? LIMIT 5", (f"%{query}%",)).fetchall()
    return jsonify({"products": [dict(x) for x in rows]})

@app.route("/")
def dashboard():
    with connect() as db:
        today = date.today().isoformat()
        revenue = db.execute("SELECT COALESCE(SUM(total),0) FROM sales WHERE sale_date=?", (today,)).fetchone()[0]
        profit = db.execute("SELECT COALESCE(SUM(total-total_cost),0) FROM sales WHERE sale_date=?", (today,)).fetchone()[0]
        products_count = db.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        low_stock = db.execute("SELECT COUNT(*) FROM products WHERE stock <= reorder_level").fetchone()[0]
        recent = db.execute("SELECT * FROM sales ORDER BY id DESC LIMIT 5").fetchall()
        alerts = db.execute("SELECT * FROM products WHERE stock <= reorder_level ORDER BY stock ASC").fetchall()
        top = db.execute("""SELECT p.name, SUM(si.quantity) qty
            FROM sale_items si JOIN products p ON p.id=si.product_id
            GROUP BY p.id ORDER BY qty DESC LIMIT 5""").fetchall()
    return render_template("dashboard.html", revenue=money(revenue), profit=money(profit),
                           products_count=products_count, low_stock=low_stock,
                           recent=recent, alerts=alerts, top=top)

@app.route("/products", methods=["GET", "POST"])
def products():
    if request.method == "POST":
        try:
            name = request.form["name"].strip()
            category = request.form.get("category", "General").strip()
            price = float(request.form["price"])
            cost = float(request.form["cost_price"])
            stock = int(request.form["stock"])
            reorder = int(request.form.get("reorder_level", 5))
            expiry = request.form.get("expiry_date") or None
            if not name or min(price, cost, stock, reorder) < 0:
                raise ValueError("Check product details.")
            with connect() as db:
                db.execute("""INSERT INTO products
                    (name,category,price,cost_price,stock,reorder_level,expiry_date)
                    VALUES (?,?,?,?,?,?,?)""", (name, category, price, cost, stock, reorder, expiry))
            flash("Product added successfully.", "success")
        except (ValueError, KeyError):
            flash("Please enter valid product details.", "danger")
        return redirect(url_for("products"))
    with connect() as db:
        rows = db.execute("SELECT * FROM products ORDER BY name").fetchall()
    return render_template("products.html", products=rows)

@app.route("/products/<int:product_id>/update", methods=["POST"])
def update_product(product_id):
    try:
        with connect() as db:
            db.execute("""UPDATE products SET price=?, cost_price=?, stock=?, reorder_level=?
                          WHERE id=?""",
                       (float(request.form["price"]), float(request.form["cost_price"]),
                        int(request.form["stock"]), int(request.form["reorder_level"]), product_id))
        flash("Product updated.", "success")
    except ValueError:
        flash("Invalid values.", "danger")
    return redirect(url_for("products"))

@app.route("/billing", methods=["GET", "POST"])
def billing():
    with connect() as db:
        product_rows = db.execute("SELECT * FROM products WHERE stock > 0 ORDER BY name").fetchall()
    if request.method == "POST":
        quantities = request.form.getlist("quantity")
        ids = request.form.getlist("product_id")
        cart = []
        try:
            with connect() as db:
                for pid, qty in zip(ids, quantities):
                    qty = int(qty or 0)
                    if qty > 0:
                        p = db.execute("SELECT * FROM products WHERE id=?", (int(pid),)).fetchone()
                        if not p or p["stock"] < qty:
                            raise ValueError(f"Insufficient stock for {p['name'] if p else 'product'}.")
                        cart.append((p, qty))
                if not cart:
                    raise ValueError("Choose at least one product quantity.")
                total = sum(p["price"] * q for p, q in cart)
                total_cost = sum(p["cost_price"] * q for p, q in cart)
                cur = db.execute("INSERT INTO sales(sale_date,total,total_cost) VALUES(?,?,?)",
                                 (date.today().isoformat(), total, total_cost))
                sale_id = cur.lastrowid
                for p, q in cart:
                    db.execute("""INSERT INTO sale_items
                        (sale_id,product_id,quantity,unit_price,unit_cost) VALUES(?,?,?,?,?)""",
                        (sale_id, p["id"], q, p["price"], p["cost_price"]))
                    db.execute("UPDATE products SET stock=stock-? WHERE id=?", (q, p["id"]))
            flash(f"Bill #{sale_id} created. Total: ₹{total:.2f}", "success")
            return redirect(url_for("bill_detail", sale_id=sale_id))
        except (ValueError, TypeError) as e:
            flash(str(e), "danger")
            return redirect(url_for("billing"))
    return render_template("billing.html", products=product_rows)

@app.route("/bill/<int:sale_id>")
def bill_detail(sale_id):
    with connect() as db:
        sale = db.execute("SELECT * FROM sales WHERE id=?", (sale_id,)).fetchone()
        items = db.execute("""SELECT si.*, p.name FROM sale_items si
                              JOIN products p ON p.id=si.product_id WHERE si.sale_id=?""",
                           (sale_id,)).fetchall()
    if not sale:
        return "Bill not found", 404
    return render_template("bill.html", sale=sale, items=items)

@app.route("/reports")
def reports():
    with connect() as db:
        daily = db.execute("""SELECT sale_date, SUM(total) revenue, SUM(total-total_cost) profit
                              FROM sales GROUP BY sale_date ORDER BY sale_date DESC LIMIT 14""").fetchall()
        best = db.execute("""SELECT p.name, SUM(si.quantity) quantity, SUM(si.quantity*si.unit_price) revenue
                             FROM sale_items si JOIN products p ON p.id=si.product_id
                             GROUP BY p.id ORDER BY quantity DESC LIMIT 10""").fetchall()
    labels = [r["sale_date"] for r in reversed(daily)]
    revenues = [money(r["revenue"]) for r in reversed(daily)]
    return render_template("reports.html", daily=daily, best=best,
                           labels=labels, revenues=revenues)

@app.route("/reports/export.csv")
def export_reports():
    """Download item-level sales data as a CSV spreadsheet."""
    with connect() as db:
        rows = db.execute("""SELECT s.id AS bill_id, s.sale_date, p.name AS product,
                                    si.quantity, si.unit_price,
                                    si.quantity * si.unit_price AS line_total,
                                    si.quantity * (si.unit_price - si.unit_cost) AS line_profit
                             FROM sale_items si
                             JOIN sales s ON s.id = si.sale_id
                             JOIN products p ON p.id = si.product_id
                             ORDER BY s.sale_date DESC, s.id DESC, p.name""").fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Bill ID", "Sale Date", "Product", "Quantity", "Unit Price (INR)",
                     "Line Total (INR)", "Line Profit (INR)"])
    for row in rows:
        writer.writerow([row["bill_id"], row["sale_date"], row["product"], row["quantity"],
                         f'{row["unit_price"]:.2f}', f'{row["line_total"]:.2f}',
                         f'{row["line_profit"]:.2f}'])
    return Response("\ufeff" + output.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=smartkadai_sales_report.csv"})


@app.route("/forecast")
def forecast():
    with connect() as db:
        rows = db.execute("""SELECT sale_date, SUM(si.quantity) qty
            FROM sale_items si JOIN sales s ON s.id=si.sale_id
            GROUP BY sale_date ORDER BY sale_date""").fetchall()
        products_rows = db.execute("SELECT * FROM products ORDER BY name").fetchall()
    # Baseline: product-level average daily units sold over last 7 calendar days.
    # Linear regression is used only when enough dated observations exist.
    forecasts = []
    today = date.today()
    for p in products_rows:
        with connect() as db:
            history = db.execute("""SELECT s.sale_date, SUM(si.quantity) qty
                FROM sale_items si JOIN sales s ON s.id=si.sale_id
                WHERE si.product_id=? GROUP BY s.sale_date ORDER BY s.sale_date""",
                (p["id"],)).fetchall()
        frame = pd.DataFrame([dict(x) for x in history])
        predicted = 0.0
        method = "7-day average"
        if not frame.empty:
            frame["sale_date"] = pd.to_datetime(frame["sale_date"])
            frame["day"] = (frame["sale_date"] - frame["sale_date"].min()).dt.days
            frame["qty"] = frame["qty"].astype(float)
            if len(frame) >= 3 and frame["day"].nunique() >= 3:
                model = LinearRegression().fit(frame[["day"]], frame["qty"])
                future_day = (pd.Timestamp(today) - frame["sale_date"].min()).days + 1
                predicted = max(0, float(model.predict(pd.DataFrame({"day":[future_day]}))[0]))
                method = "Linear trend estimate"
            else:
                predicted = float(frame["qty"].tail(7).mean())
        suggested = max(0, round(predicted * 7) - p["stock"])
        forecasts.append({"name":p["name"], "stock":p["stock"],
                          "daily":round(predicted,1), "suggested":suggested, "method":method})
    return render_template("forecast.html", forecasts=forecasts)

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
