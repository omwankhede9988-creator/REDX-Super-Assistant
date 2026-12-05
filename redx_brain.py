import difflib
import os
import re
from redx_chip import RedxChip


class RedxBrain:
    def __init__(self):
        self.last_media_path = ""
        self.last_media_name = ""
        self.last_media_kind = ""
        self.memory_notes = []
        self.last_script = ""

    def set_media(self, path="", name="", kind=""):
        if path:
            self.last_media_path = str(path).strip()
        if name:
            self.last_media_name = RedxChip.clean_media_name(name)
        elif self.last_media_path:
            self.last_media_name = RedxChip.clean_media_name(os.path.basename(self.last_media_path))
        if kind:
            self.last_media_kind = RedxChip.sanitize_text(kind).strip()

    def remember(self, note):
        clean = " ".join(RedxChip.sanitize_text(note).split()).strip()
        if clean and len(clean) > 1 and clean not in self.memory_notes:
            self.memory_notes.append(clean)
            self.memory_notes = self.memory_notes[-200:]

    def _fix_typos(self, raw_text):
        txt = RedxChip.sanitize_text(raw_text).strip()
        if not txt:
            return ""
        hinglish_map = {
            "hi": "नमस्ते",
            "hello": "नमस्ते",
            "namaste": "नमस्ते",
            "kaise": "कैसे",
            "kya": "क्या",
            "haal": "हाल",
            "chal": "चाल",
            "hamen": "हमें",
            "hame": "हमें",
            "karna": "करना",
            "hai": "है",
            "hain": "हैं",
            "jara": "ज़रा",
            "zara": "ज़रा",
            "batao": "बताओ",
            "mujhe": "मुझे",
            "meri": "मेरी",
            "mera": "मेरा",
            "kahani": "कहानी",
            "story": "कहानी",
            "animation": "एनीमेशन",
            "anim": "एनीमेशन",
            "script": "स्क्रिप्ट",
            "voice": "आवाज़",
            "aawaz": "आवाज़",
            "awaz": "आवाज़",
            "light": "लाइटिंग",
            "lighting": "लाइटिंग",
            "background": "बैकग्राउंड",
            "bgm": "बीजीएम",
            "music": "संगीत",
            "edit": "एडिट",
            "editing": "एडिटिंग",
            "cut": "कट",
            "video": "वीडियो",
            "ghanta": "घंटा",
            "ghante": "घंटे",
            "hour": "घंटा",
            "hours": "घंटे",
            "photo": "फ़ोटो",
            "gallery": "गैलरी",
            "dard": "दर्द",
            "dukhi": "दुखी",
            "emotional": "इमोशनल",
            "comedy": "कॉमेडी",
            "funny": "मज़ेदार",
            "roast": "रोस्ट",
            "theek": "ठीक",
            "thik": "ठीक",
        }
        tokens = re.findall(r"[A-Za-z0-9\u0900-\u097F]+|[^\w\s]", txt)
        out = []
        keys = list(hinglish_map.keys())
        for tok in tokens:
            low = tok.lower()
            if low in hinglish_map:
                out.append(hinglish_map[low])
            elif low.isascii() and len(low) >= 4 and low.isalpha():
                m = difflib.get_close_matches(low, keys, n=1, cutoff=0.76)
                out.append(hinglish_map[m[0]] if m else tok)
            else:
                out.append(tok)
        return " ".join(out).replace(" ,", ",").replace(" .", ".").replace(" ?", "?")

    def _casual_reply(self, text):
        low = (text or "").strip().lower()
        words = set(re.findall(r"[A-Za-z\u0900-\u097F]+", low))
        if words & {"नमस्ते", "हाय", "हेलो", "hi", "hello", "namaste"} and len(words) <= 3:
            return (
                "नमस्ते! REDX पूरी तरह तैयार है। चाहे हल्की-फुल्की बात करनी हो या 1 से 2 घंटे की गहरी कहानी, एनीमेशन, लाइटिंग, बीजीएम और एडिटिंग प्लान बनाना हो—बताओ क्या शुरू करें?"
            )
        if "कैसे हो" in low or "क्या हाल" in low or ("kaise" in words and ("ho" in words or "hain" in words)):
            return "एकदम तैयार हूँ! बताओ, आज किस कहानी या एनीमेशन को लोगों के दिल में उतारना है?"
        if any(k in low for k in ("धन्यवाद", "शुक्रिया", "thanks", "thank you")):
            return "बिल्कुल! आगे की स्क्रिप्ट, सीन या फ़ोटो भेजो, हम पूरा प्लान तैयार करते हैं।"
        if len((text or "").strip()) <= 16 and not any(
            k in low
            for k in (
                "कहानी", "story", "स्क्रिप्ट", "script", "एनीमेशन", "animation",
                "वीडियो", "video", "एडिट", "edit", "सीन", "scene", "बीजीएम", "bgm",
                "दर्द", "इमोशनल", "घंटा", "घंटे", "hour", "hours", "फ़ोटो", "photo",
            )
        ):
            return (
                f"समझ गया: '{(text or '').strip()}'। इसे कहानी, एनीमेशन सीन या 1 से 2 घंटे के वीडियो प्लान में ढालना हो तो आगे की बात या स्क्रिप्ट दो।"
            )
        return None

    def _duration_plan(self, text):
        low = (text or "").lower()
        m = re.search(r"(\d+)\s*(?:घंटे|घंटा|hr|hrs|hour|hours|ghante|ghanta)", low)
        hrs = int(m.group(1)) if m else 1
        if hrs >= 2:
            return (
                f"{hrs} घंटे का महा-स्टूडियो प्लान: "
                f"भाग 1 (0-30 मि.): शुरुआत व पात्र परिचय | "
                f"भाग 2 (30-60 मि.): संघर्ष व मोड़ | "
                f"भाग 3 (60-90 मि.): गहरा भावनात्मक उतार-चढ़ाव | "
                f"भाग 4 (90-{hrs*60} मि.): क्लाइमेक्स व दिल छू लेने वाला अंत"
            )
        if hrs == 1:
            return (
                "1 घंटे का पूर्ण स्टूडियो प्लान: "
                "अध्याय 1 (0-15 मि.): माहौल व पात्र | "
                "अध्याय 2 (15-30 मि.): मुख्य घटना | "
                "अध्याय 3 (30-45 मि.): भावनात्मक मोड़ | "
                "अध्याय 4 (45-60 मि.): निष्कर्ष व यादगार समापन"
            )
        return f"{hrs} घंटे का स्टूडियो प्लान (चैप्टर, सीन व एनीमेशन फ्लो सहित)"

    def _analyze_mood_and_style(self, text):
        low = (text or "").lower()
        sad_words = (
            "दर्द", "दुख", "दुखी", "आंसू", "रोना", "रोया", "इमोशनल", "भावना",
            "अकेला", "टेंशन", "संघर्ष", "सपना", "कहानी", "dard", "dukhi", "sad",
        )
        funny_words = (
            "कॉमेडी", "मस्ती", "मज़ेदार", "हंसी", "रोस्ट", "funny", "comedy", "roast",
        )
        thrill_words = (
            "एक्शन", "सस्पेंस", "खतरनाक", "थ्रिलर", "लड़ाई", "action", "suspense",
        )

        if any(w in low for w in sad_words):
            return {
                "mode": "REDX स्टोरी स्टूडियो (गहरी भावनात्मक कहानी)",
                "hook": "शुरुआती 15 सेकंड में ऐसा भाव व सवाल जो दर्शक को रोक ले",
                "pacing": "धीमी, संवेदनशील गति और हर अहम वाक्य के बाद छोटा भावनात्मक ठहराव",
                "animation": "सूक्ष्म चेहरे के भाव, धीमा कैमरा पुश-इन और स्वाभाविक चाल",
                "lighting": "कम व गहरी लाइटिंग, मुलायम छाया और शांत मूड बैकग्राउंड",
                "bgm": "धीमा, दिल को छूने वाला बीजीएम (-18 dB), मुख्य आवाज़ सबसे साफ़",
                "editing": "स्मूथ क्रॉस-डिसॉल्व, इमोशनल बीट्स पर हल्का ज़ूम और साफ़ टाइमिंग",
            }
        if any(w in low for w in funny_words):
            return {
                "mode": "REDX क्रिएटर स्टूडियो (मज़ेदार व दमदार अंदाज़)",
                "hook": "शुरुआत में ही तेज़ पंच या मज़ेदार स्थिति से ध्यान खींचना",
                "pacing": "चुस्त रिदम, तेज़ कट्स और पंचलाइन पर सटीक टाइमिंग",
                "animation": "स्पष्ट रिएक्शन, हल्का कैमरा पैन-ज़ूम और जीवंत मोशन",
                "lighting": "साफ़ व उजली लाइटिंग, स्पष्ट फोकस और जीवंत बैकग्राउंड",
                "bgm": "हल्का-फुल्का ताल वाला बीजीएम (-16 dB), डायलॉग स्पष्ट",
                "editing": "टाइम-सिंक कट्स, रिएक्शन हाइलाइट और साफ़ ट्रांज़िशन",
            }
        if any(w in low for w in thrill_words):
            return {
                "mode": "REDX हाई-इम्पैक्ट स्टूडियो",
                "hook": "अचानक पैदा होने वाले तनाव या रहस्य से तुरंत पकड़ बनाना",
                "pacing": "बढ़ता तनाव, सस्पेंस बिल्ड-अप और तेज़ सीन शिफ्ट",
                "animation": "डायनामिक कैमरा एंगल, तेज़ मोशन और नाटकीय फ्रेमिंग",
                "lighting": "गहरा कंट्रास्ट, डार्क बैकग्राउंड और तीखी हाइलाइट लाइटिंग",
                "bgm": "सस्पेंस/ड्राइविंग बीजीएम (-16 dB), आवाज़ पूरी तरह साफ़",
                "editing": "रिदम कट्स, अचानक ज़ूम-इन और दमदार साउंड ट्रांज़िशन",
            }
        return {
            "mode": "REDX क्रिएटर स्टूडियो (कहानी, एनीमेशन व एडिट)",
            "hook": "स्पष्ट शुरुआत और दर्शक को जोड़ने वाला पहला दृश्य",
            "pacing": "स्पष्ट शुरुआत, मजबूत मध्य भाग और दमदार समापन",
            "animation": "सुसंगत पात्र चाल, सहज कैमरा मूवमेंट और साफ़ सीन बदलाव",
            "lighting": "संतुलित स्टूडियो लाइटिंग और साफ़ बैकग्राउंड",
            "bgm": "संतुलित बीजीएम (-16 dB), आवाज़ एकदम साफ़ और प्राकृतिक",
            "editing": "साफ़ सीन कट्स, एकसमान रंग टोन और संतुलित आवाज़",
        }

    def _extract_characters(self, text):
        found = []
        for m in re.finditer(r"(?:^|\n)\s*([A-Za-z\u0900-\u097F]{2,20})\s*[:\-]", text or ""):
            name = RedxChip.sanitize_text(m.group(1)).strip()
            if name and name not in found:
                found.append(name)
        if not found:
            found = ["मुख्य पात्र / कहानीकार", "सह-पात्र"]
        return ", ".join(found[:4])

    def _build_scenes(self, text):
        parts = [p.strip() for p in re.split(r"[.!?\n।]+", text or "") if p.strip()]
        if not parts:
            return [
                "सीन 1: कहानी की दमदार शुरुआत और माहौल",
                "सीन 2: मुख्य घटना और पात्रों का टकराव/संवाद",
                "सीन 3: भावनात्मक मोड़ और गहरी समझ",
                "सीन 4: यादगार समापन",
            ]
        scenes = []
        for idx, part in enumerate(parts[:4], start=1):
            short = part if len(part) <= 52 else part[:49] + "..."
            scenes.append(f"सीन {idx}: {short}")
        return scenes

    def process_request(self, user_text="", media_path="", media_name="", media_kind=""):
        if media_path or media_name or media_kind:
            self.set_media(path=media_path, name=media_name, kind=media_kind)

        raw = RedxChip.sanitize_text(user_text).strip()
        fixed = self._fix_typos(raw)
        if fixed:
            self.remember(fixed)
            self.last_script = fixed

        casual = self._casual_reply(fixed or raw)
        if casual and not (media_path or media_name or media_kind):
            return RedxChip.sanitize_text(casual)

        style = self._analyze_mood_and_style(fixed or raw)
        duration_plan = self._duration_plan(fixed or raw)
        chars = self._extract_characters(fixed or raw)
        scenes = self._build_scenes(fixed or raw)

        media_line = ""
        if self.last_media_name or self.last_media_path:
            low_k = (self.last_media_kind or "").lower()
            if "वीडियो" in self.last_media_kind or "video" in low_k:
                k_hin = "वीडियो"
            elif "फ़ोटो" in self.last_media_kind or "photo" in low_k or "image" in low_k:
                k_hin = "फ़ोटो"
            else:
                k_hin = self.last_media_kind or "मीडिया"
            safe_name = RedxChip.clean_media_name(self.last_media_name or "REDX_media")
            media_line = f"\nजुड़ा मीडिया: {safe_name} ({k_hin})"

        lines = [
            f"{style['mode']}{media_line}",
            f"टाइमलाइन प्लान: {duration_plan}",
            f"हुक व रिटेंशन: {style['hook']}",
            f"पात्र व आवाज़: {chars} - हर पात्र की एक ही पक्की आवाज़",
            "सीन प्लान:",
        ]
        for sc in scenes:
            lines.append(f"* {sc}")
        lines.append(f"एनीमेशन व गति: {style['animation']} ({style['pacing']})")
        lines.append(f"लाइटिंग व बैकग्राउंड: {style['lighting']}")
        lines.append(f"बीजीएम व बोलना: {style['bgm']}")
        lines.append(f"एडिटिंग फ्लो: {style['editing']}")
        return RedxChip.sanitize_text("\n".join(lines))
