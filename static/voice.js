(() => {
  const panel = document.getElementById("voice-panel");
  const openBtn = document.getElementById("voice-open");
  const closeBtn = document.getElementById("voice-close");
  const startBtn = document.getElementById("voice-start");
  const stopBtn = document.getElementById("voice-stop");
  const language = document.getElementById("voice-language");
  const status = document.getElementById("voice-status");
  const transcriptBox = document.getElementById("voice-transcript");
  const replyBox = document.getElementById("voice-reply");
  if (!panel) return;

  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  let recognition = null;

  const words = {
    "ta-IN": {
      listening: "கேட்கிறேன்... இப்போது பேசுங்கள்.",
      unsupported: "இந்த browser-ல் voice recognition இல்லை. Chrome பயன்படுத்தவும்.",
      sales: "இன்றைய விற்பனை", profit: "இன்றைய லாபம்",
      low: "குறைந்த ஸ்டாக் பொருட்கள்", none: "குறைந்த ஸ்டாக் பொருட்கள் இல்லை.",
      billing: "பில்லிங் பக்கத்தை திறக்கிறேன்.", inventory: "சரக்கு பக்கத்தை திறக்கிறேன்.",
      reports: "அறிக்கைகள் பக்கத்தை திறக்கிறேன்.", forecast: "தேவை கணிப்பு பக்கத்தை திறக்கிறேன்.",
      notfound: "மன்னிக்கவும், அந்த கட்டளையை புரிந்துகொள்ள முடியவில்லை."
    },
    "en-IN": {
      listening: "Listening... Speak now.",
      unsupported: "Voice recognition is not supported in this browser. Please try Chrome.",
      sales: "Today's sales", profit: "Today's profit",
      low: "Low-stock products", none: "There are no low-stock products.",
      billing: "Opening billing.", inventory: "Opening inventory.",
      reports: "Opening reports.", forecast: "Opening demand forecast.",
      notfound: "Sorry, I could not understand that command."
    },
    "hi-IN": {
      listening: "सुन रहा हूँ... अब बोलिए।",
      unsupported: "इस ब्राउज़र में वॉइस रिकग्निशन उपलब्ध नहीं है। कृपया Chrome इस्तेमाल करें।",
      sales: "आज की बिक्री", profit: "आज का मुनाफ़ा",
      low: "कम स्टॉक वाले उत्पाद", none: "कोई उत्पाद कम स्टॉक में नहीं है।",
      billing: "बिलिंग खोल रहा हूँ।", inventory: "इन्वेंटरी खोल रहा हूँ।",
      reports: "रिपोर्ट खोल रहा हूँ।", forecast: "मांग का अनुमान खोल रहा हूँ।",
      notfound: "माफ़ कीजिए, मैं यह कमांड समझ नहीं पाया।"
    }
  };

  function say(message) {
    replyBox.textContent = message;
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(message);
      utterance.lang = language.value;
      utterance.rate = 0.95;
      window.speechSynthesis.speak(utterance);
    }
  }

  const has = (text, phrases) => phrases.some(p => text.includes(p));

  async function handleCommand(raw) {
    const text = raw.toLowerCase().trim();
    const t = words[language.value] || words["en-IN"];

    if (has(text, ["open billing", "billing", "பில்லிங்", "பில் போடு", "बिलिंग", "बिल बनाओ", "बिल खोलो"])) {
      say(t.billing); location.href = "/billing"; return;
    }
    if (has(text, ["open inventory", "inventory", "stock page", "சரக்கு", "ஸ்டாக் பக்கம்", "इन्वेंटरी", "स्टॉक पेज"])) {
      say(t.inventory); location.href = "/products"; return;
    }
    if (has(text, ["open reports", "reports", "அறிக்கைகள்", "ரிப்போர்ட்", "रिपोर्ट", "रिपोर्ट खोलो"])) {
      say(t.reports); location.href = "/reports"; return;
    }
    if (has(text, ["forecast", "demand prediction", "தேவை கணிப்பு", "தேவை முன்னறிவிப்பு", "मांग का अनुमान", "डिमांड फोरकास्ट"])) {
      say(t.forecast); location.href = "/forecast"; return;
    }

    const asksLow = has(text, ["low stock", "out of stock", "stock alert", "குறைந்த ஸ்டாக்", "ஸ்டாக் குறைவு", "கையிருப்பு குறைவு", "कम स्टॉक", "स्टॉक कम", "स्टॉक अलर्ट"]);
    const asksSales = has(text, ["today sales", "today's sales", "sales today", "இன்றைய விற்பனை", "இன்று விற்பனை", "आज की बिक्री", "आज की सेल", "आज बिक्री"]);
    const asksProfit = has(text, ["today profit", "profit today", "இன்றைய லாபம்", "இன்று லாபம்", "आज का मुनाफा", "आज का लाभ"]);

    if (asksLow || asksSales || asksProfit) {
      const response = await fetch("/api/voice/summary");
      if (!response.ok) throw new Error("Summary request failed");
      const data = await response.json();
      if (asksLow) {
        if (!data.low_stock.length) { say(t.none); return; }
        say(`${t.low}: ${data.low_stock.map(p => `${p.name}: ${p.stock}`).join(", ")}`);
        return;
      }
      if (asksSales) { say(`${t.sales}: ${data.revenue} rupees.`); return; }
      say(`${t.profit}: ${data.profit} rupees.`);
      return;
    }

    // Product lookup: e.g. "stock of rice", "Rice 1kg stock".
    let query = text
      .replace(/^(what is the stock of|stock of|how many|quantity of|show stock of)\s*/i, "")
      .replace(/(இருப்பு எவ்வளவு|ஸ்டாக் எவ்வளவு|எவ்வளவு உள்ளது|எவ்வளவு இருக்கிறது)$/g, "")
      .replace(/(का स्टॉक कितना है|का स्टॉक बताओ|कितना स्टॉक है)$/g, "")
      .trim();

    if (query.length > 1) {
      const response = await fetch(`/api/voice/search?q=${encodeURIComponent(query)}`);
      if (!response.ok) throw new Error("Product search failed");
      const data = await response.json();
      if (data.products.length) {
        const p = data.products[0];
        const message = language.value === "ta-IN"
          ? `${p.name}. கையிருப்பு ${p.stock}. விலை ${p.price} ரூபாய்.`
          : language.value === "hi-IN"
          ? `${p.name}. उपलब्ध स्टॉक ${p.stock}. कीमत ${p.price} रुपये।`
          : `${p.name}. Available stock ${p.stock}. Price ${p.price} rupees.`;
        say(message); return;
      }
    }
    say(t.notfound);
  }

  openBtn.addEventListener("click", () => {
    panel.classList.add("show");
    openBtn.classList.add("d-none");
  });
  closeBtn.addEventListener("click", () => {
    panel.classList.remove("show");
    openBtn.classList.remove("d-none");
  });

  startBtn.addEventListener("click", () => {
    if (!SpeechRecognition) { say(words[language.value].unsupported); return; }
    if (recognition) { try { recognition.stop(); } catch (_) {} }
    recognition = new SpeechRecognition();
    recognition.lang = language.value;
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    recognition.onstart = () => {
      status.textContent = words[language.value].listening;
      startBtn.disabled = true;
    };
    recognition.onresult = async event => {
      const transcript = event.results[0][0].transcript;
      transcriptBox.textContent = transcript;
      status.textContent = "Command received.";
      try { await handleCommand(transcript); }
      catch (_) { say("Could not contact SmartKadai. Please try again."); }
    };
    recognition.onerror = event => {
      status.textContent = `Voice error: ${event.error}. Check microphone permission and try again.`;
    };
    recognition.onend = () => { startBtn.disabled = false; };
    try { recognition.start(); }
    catch (_) { status.textContent = "Could not start microphone. Try again."; startBtn.disabled = false; }
  });

  stopBtn.addEventListener("click", () => {
    if (recognition) recognition.stop();
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    status.textContent = "Stopped.";
  });
})();
