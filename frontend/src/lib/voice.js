/* Vernacular browser-native Web Speech API helpers (zero external API keys). */

export const SPEECH_LOCALES = {
  en: "en-IN",
  hi: "hi-IN",
  kn: "kn-IN",
  mr: "mr-IN",
  ta: "ta-IN",
  te: "te-IN",
  bn: "bn-IN",
};

const KEYWORD_SYNONYMS = {
  electrician: ["electric", "wiring", "switch", "mcb", "fan", "light", "bijli", "vidyut", "ವಿದ್ಯುತ್", "ಎಲೆಕ್ಟ್ರಿಷಿಯನ್", "बिजली"],
  plumber: ["plumb", "pipe", "tap", "leak", "water", "nal", "ನಲ್ಲಿ", "ಪ್ಲಂಬರ್", "नल", "प्लंबर"],
  carpenter: ["carpent", "wood", "door", "lock", "furniture", "badagi", "ಬಡಗಿ", "ಮರಗೆಲಸ", "बढ़ई"],
  painter: ["paint", "wall", "color", "texture", "ಪೇಂಟ್", "ಬಣ್ಣ", "पेंट"],
  cleaning: ["clean", "deep clean", "house", "safai", "ಸ್ವಚ್ಛ", "ಶುಚಿ", "सफाई"],
  driver: ["driver", "car", "drive", "chalak", "ಚಾಲಕ", "ड्राइवर"],
  gardener: ["garden", "lawn", "plant", "mali", "ತೋಟ", "ಮಾಲಿ", "माली"],
  caregiver: ["care", "elder", "patient", "nurse", "ಆರೈಕೆ", "देखभाल"],
  "domestic helper": ["maid", "cook", "helper", "domestic", "ಮನೆ ಕೆಲಸ", "अडूगे", "घरेलू"],
  "ac technician": ["ac", "air condition", "cooling", "split", "ಎಸಿ", "एसी"],
  "salon for women": ["women salon", "facial", "waxing", "haircut women", "beauty", "ಮಹಿಳೆಯರ ಸಲೂನ್"],
  "salon for men & kids": ["men salon", "beard", "haircut", "shave", "ಪುರುಷರ ಸಲೂನ್"],
  "spa for women": ["women spa", "massage women", "ಮಹಿಳೆಯರ ಸ್ಪಾ"],
  "spa for men": ["men spa", "massage men", "ಪುರುಷರ ಸ್ಪಾ"],
  "pest control": ["pest", "cockroach", "termite", "mosquito", "ant", "ಕೀಟ", "पेस्ट"],
  "washing machine repair": ["washing machine", "washer", "spin", "ವಾಷಿಂಗ್ ಮೆಷಿನ್", "वॉशिंग"],
  "refrigerator repair": ["fridge", "refrigerator", "freezer", "ಫ್ರಿಡ್ಜ್", "फ्रिज"],
  "water purifier (ro) service": ["ro", "purifier", "water filter", "ಪ್ಯೂರಿಫೈಯರ್", "आरओ"],
  "microwave & chimney repair": ["microwave", "chimney", "oven", "ಮೈಕ್ರೋವೇವ್", "ಚಿಮಣಿ"],
  "tv & laptop repair": ["tv", "laptop", "computer", "led", "ಟಿವಿ", "ಲ್ಯಾಪ್"],
  "sofa & carpet cleaning": ["sofa", "carpet", "cushion", "ಸೋಫಾ", "ಕಾರ್ಪೆಟ್"],
  "bathroom & kitchen cleaning": ["bathroom", "kitchen", "toilet", "tile", "ಬಾತ್", "ಅಡುಗೆಮನೆ"],
};

const ZONE_KEYWORDS = {
  North: ["north", "yelahanka", "hebbal", "ಉತ್ತರ", "उत्तर"],
  South: ["south", "jayanagar", "jp nagar", "btm", "ದಕ್ಷಿಣ", "दक्षिण"],
  East: ["east", "indiranagar", "whitefield", "ಪೂರ್ವ", "पूर्व"],
  West: ["west", "rajajinagar", "vijayanagar", "ಪಶ್ಚಿಮ", "पश्चिम"],
  Central: ["central", "mg road", "majestic", "ಕೇಂದ್ರ", "मध्य"],
};

export function isSpeechRecognitionSupported() {
  return typeof window !== "undefined" && Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
}

export function startVoiceRecognition({ lang = "en", onResult, onError, onEnd }) {
  if (!isSpeechRecognitionSupported()) {
    onError?.("Voice input is not supported in this browser");
    return null;
  }
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const rec = new SR();
  rec.lang = SPEECH_LOCALES[lang] || "en-IN";
  rec.interimResults = false;
  rec.maxAlternatives = 1;
  rec.onresult = (ev) => {
    const text = ev?.results?.[0]?.[0]?.transcript || "";
    if (text.trim()) onResult?.(text.trim());
  };
  rec.onerror = (ev) => onError?.(ev?.error || "Voice capture cancelled");
  rec.onend = () => onEnd?.();
  rec.start();
  return rec;
}

export function speakText(text, lang = "en") {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return false;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = SPEECH_LOCALES[lang] || "en-IN";
  utter.rate = 0.96;
  window.speechSynthesis.speak(utter);
  return true;
}

export function parseVoiceIntent(transcript, services = [], tService = (s) => s) {
  const q = (transcript || "").trim().toLowerCase();
  let matchedZone = null;
  for (const [z, words] of Object.entries(ZONE_KEYWORDS)) {
    if (words.some((w) => q.includes(w))) {
      matchedZone = z;
      break;
    }
  }
  const urgent = ["urgent", "emergency", "fast", "now", "ತುರ್ತು", "तुरंत", "आपात"].some((w) => q.includes(w));

  let matchedService = null;
  for (const s of services) {
    const enName = (s.name || "").toLowerCase();
    const locName = (tService(s.name) || "").toLowerCase();
    if (q.includes(enName) || (locName && q.includes(locName))) {
      matchedService = s;
      break;
    }
    const syns = KEYWORD_SYNONYMS[enName] || [];
    if (syns.some((kw) => q.includes(kw.toLowerCase()))) {
      matchedService = s;
      break;
    }
  }
  return { query: transcript, service: matchedService, zone: matchedZone, urgent };
}
