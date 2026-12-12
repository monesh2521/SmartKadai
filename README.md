# SmartKadai – AI Kirana Store Manager

A beginner-friendly Flask + SQLite hackathon MVP.

## Features
- Product inventory management
- Billing and stock deduction
- Low-stock alerts
- Daily revenue and profit snapshot
- Sales reports and best-selling products
- AI-assisted demand estimate (linear regression when enough history exists; otherwise 7-day average)
- Printable invoice

## Run locally
1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Create and activate a virtual environment (recommended).
4. Install dependencies:

   `pip install -r requirements.txt`

5. Start the app:

   `python app.py`

6. Open `http://127.0.0.1:5000`

The database `smartkadai.db`, sample products, and 21 days of clearly simulated demo sales are created automatically on first run. The demo sales populate reports and provide history for the forecast screen.

## Important prototype notes
- This is a hackathon MVP, not production-ready software.
- No login, roles, tax/GST logic, payment gateway, cloud backup, or multi-shop isolation is included.
- Use fake/sample data for the public demo.
- The forecasting feature is a simple baseline. It needs sufficient real sales history and should not be presented as guaranteed AI accuracy.
- Before deployment: disable Flask debug mode, use a strong secret key, add authentication and authorization, validate all inputs, and configure backups.

## Suggested next improvements
- Add user login and shop-specific data isolation.
- Add CSV import/export.
- Add expiry-date reminders.
- Add Tamil/English language toggle.
- Add barcode scanning and supplier purchase records.
- Add tests for billing and stock updates.


## Refreshed interface and voice assistant
The app includes a responsive green-and-white retail interface and a floating Tamil, English, and Hindi browser voice assistant. Microphone permission is required; browser speech recognition may require internet access.


UI enhancements: responsive green theme, active navigation, improved dashboard cards, searchable inventory, live billing totals, cleaner printable invoices, and Tamil/English/Hindi browser voice assistant. Voice data commands use the Flask `/api/voice/summary` and `/api/voice/search` endpoints. Browser speech support and internet availability may vary.
