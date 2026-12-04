import difflib
import os
import re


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
            self.last_media_name = str(name).strip()
        elif self.last_media_path:
            self.last_media_name = os.path.basename(self.last_media_path)
        if kind:
            self.last_media_kind = str(kind).strip()

    def remember(self, note):
        clean = " ".join((note or "").split()).strip()
        if clean and len(clean) > 1 and clean not in self.memory_notes:
            self.memory_notes.append(clean)
            self.memory_notes = self.memory_notes[-400:]

    def _fix_typos(self, raw_text):
        txt = (raw_text or "").strip()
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
            "hour": "घंटा",
            "photo": "फ़ोटो",
            "gallery": "गैलरी",
            "save": "सेव",
            "paste": "पेस्ट",
            "dard": "दर्द",
            "dukhi": "दुखी",
            "emotional": "इमोशनल",
            "comedy": "कॉमेडी",
            "funny": "मज़ेदार",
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
                if m:
                    out.append(hinglish_map[m[0]])
                else:
                    out.append(tok)
            else:
                out.append(tok)
        return " ".join(out).replace(" ,", ",").replace(" .", ".").replace(" ?", "?")

    def _casual_reply(self, text):
        low = (text or "").strip().lower()
        words = set(re.findall(r"[A-Za-z\u0900-\u097F]+", low))
        if words & {"नमस्ते", "हाय", "हेलो", "hi", "hello", "namaste"} and len(words) <= 3:
            return (
                "नमस्ते! REDX तैयार है। चाहे हल्की-फुल्की बात करनी हो या लंबी कहानी, एनीमेशन और वीडियो एडिटिंग का प्लान बनाना हो—बताओ कैसे शुरू करें?"
            )
        if ("कैसे हो" in low or "क्या हाल" in low or ("kaise" in words and ("ho" in words or "hain" in words))):
            return (
                "मैं एकदम तैयार हूँ। तुम बताओ, आज किस कहानी, एनीमेशन या वीडियो एडिट पर काम आगे बढ़ाना है?"
            )
        if any(k in low for k in ("धन्यवाद", "शुक्रिया", "thanks", "thank you")):
            return "बिल्कुल! आगे जो भी स्क्रिप्ट, फ़ोटो, वीडियो या आइडिया हो, बेझिझक भेजो।"
        if len((text or "").strip()) <= 18 and not any(
            k in low
            for k in (
                "कहानी", "story", "स्क्रिप्ट", "script", "एनीमेशन", "animation",
                "वीडियो", "video", "एडिट", "edit", "सीन", "scene", "बीजीएम", "bgm",
                "दर्द", "इमोशनल", "घंटा", "hour", "फ़ोटो", "photo",
            )
        ):
            return (
                f"समझ गया: '{(text or '').strip()}'। इसे किसी कहानी, सीन, एनीमेशन या वीडियो एडिट के साथ जोड़ना हो तो आगे की लाइन या निर्देश भेजो।"
            )
        return None

    def _detect_duration(self, text):
        low = (text or "").lower()
        m = re.search(r"(\d+)\s*(?:घंटे|घंटा|hr|hrs|hour|hours|ghante|ghanta)", low)
        if m:
            hrs = int(m.group(1))
            return f"{hrs} घंटे का लंबा स्टूडियो फ्लो (चैप्टर व सीन ब्लॉक के साथ)"
        return "स्टूडियो सीन, एनीमेशन व एडिटिंग फ्लो"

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
                "pacing": "धीमी और संवेदनशील टाइमिंग, पॉज़ के साथ असली इमोशन",
                "animation": "भावपूर्ण चेहरे के एक्सप्रेशन, धीमा कैमरा ज़ूम और स्वाभाविक चाल",
                "lighting": "कम और गहरी लाइटिंग, हल्की छाया और शांत बैकग्राउंड",
                "bgm": "धीमा और भावुक बीजीएम (-18 dB), आवाज़ साफ़ और दिल से जुड़ी हुई",
                "editing": "स्मूथ क्रॉस-फेड कट्स, भावनात्मक पॉज़ पर हल्का ज़ूम और साफ़ सबटाइटल टाइमिंग",
            }
        if any(w in low for w in funny_words):
            return {
                "mode": "REDX क्रिएटर स्टूडियो (मज़ेदार व दमदार अंदाज़)",
                "pacing": "चुस्त कट्स और पंचलाइन पर सही टाइमिंग",
                "animation": "एक्सप्रेसिव रिएक्शन, हल्का ज़ूम-पैन और जीवंत मोशन",
                "lighting": "साफ़ और उजली लाइटिंग, स्पष्ट फोकस और रंगीन बैकग्राउंड",
                "bgm": "हल्का-फुल्का ताल वाला बीजीएम (-16 dB), डायलॉग सबसे ऊपर",
                "editing": "तेज़ जंप-कट्स, रिएक्शन हाइलाइट और स्पष्ट टाइमिंग",
            }
        if any(w in low for w in thrill_words):
            return {
                "mode": "REDX हाई-इम्पैक्ट स्टूडियो",
                "pacing": "तनावपूर्ण बिल्ड-अप और तेज़ ट्रांज़िशन",
                "animation": "डायनामिक कैमरा एंगल, तेज़ मोशन और गहरे सीन बदलाव",
                "lighting": "कंट्रास्ट लाइटिंग, गहरा बैकग्राउंड और नाटकीय फोकस",
                "bgm": "सस्पेंस/ड्राइविंग बीजीएम (-16 dB), आवाज़ पूरी तरह स्पष्ट",
                "editing": "रिदम-आधारित कट्स, अचानक ज़ूम-इन और दमदार साउंड ट्रांज़िशन",
            }
        return {
            "mode": "REDX क्रिएटर स्टूडियो (कहानी, एनीमेशन व एडिट)",
            "pacing": "स्पष्ट शुरुआत, मुख्य कहानी और दमदार अंत",
            "animation": "साफ़ कैरेक्टर मोशन, सहज कैमरा मूवमेंट और सुसंगत सीन",
            "lighting": "संतुलित स्टूडियो लाइटिंग और साफ़ बैकग्राउंड",
            "bgm": "संतुलित बीजीएम (-16 dB), आवाज़ एकदम साफ़ और प्राकृतिक",
            "editing": "साफ़ सीन कट्स, सुसंगत रंग टोन और स्पष्ट ऑडियो बैलेंस",
        }

    def _extract_characters(self, text):
        found = []
        for m in re.finditer(r"(?:^|\n)\s*([A-Za-z\u0900-\u097F]{2,20})\s*[:\-]", text or ""):
            name = m.group(1).strip()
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
                "सीन 2: मुख्य घटना और पात्रों की बातचीत",
                "सीन 3: भावनात्मक मोड़ और यादगार समापन",
            ]
        scenes = []
        for idx, part in enumerate(parts[:4], start=1):
            short = part if len(part) <= 52 else part[:49] + "..."
            scenes.append(f"सीन {idx}: {short}")
        return scenes

    def process_request(self, user_text="", media_path="", media_name="", media_kind=""):
        if media_path or media_name or media_kind:
            self.set_media(path=media_path, name=media_name, kind=media_kind)

        raw = (user_text or "").strip()
        fixed = self._fix_typos(raw)
        if fixed:
            self.remember(fixed)
            self.last_script = fixed

        casual = self._casual_reply(fixed or raw)
        if casual and not (media_path or media_name or media_kind):
            return casual

        style = self._analyze_mood_and_style(fixed or raw)
        duration_tag = self._detect_duration(fixed or raw)
        chars = self._extract_characters(fixed or raw)
        scenes = self._build_scenes(fixed or raw)

        media_info = ""
        if self.last_media_name or self.last_media_path:
            k_hin = (
                "वीडियो"
                if "video" in (self.last_media_kind or "").lower()
                else (
                    "फ़ोटो"
                    if "photo" in (self.last_media_kind or "").lower()
                    else (self.last_media_kind or "मीडिया")
                )
            )
            media_info = f"\nमीडिया: {self.last_media_name or 'REDX_मीडिया'} ({k_hin})"

        lines = [
            f"{style['mode']}{media_info}",
            f"अवधि व ढाँचा: {duration_tag}",
            f"पात्र व आवाज़: {chars} — हर पात्र की एक ही पक्की आवाज़",
            "सीन व एनीमेशन प्लान:",
        ]
        for sc in scenes:
            lines.append(f"• {sc}")
        lines.append(f"एनीमेशन व चाल: {style['animation']} ({style['pacing']})")
        lines.append(f"एडिटिंग फ्लो: {style['editing']}")
        lines.append(f"लाइटिंग व बैकग्राउंड: {style['lighting']}")
        lines.append(f"बीजीएम व आवाज़: {style['bgm']}")
        lines.append("तैयार होने पर नीचे 'Save to Gallery' दबाएँ।")
        return "\n".join(lines)

