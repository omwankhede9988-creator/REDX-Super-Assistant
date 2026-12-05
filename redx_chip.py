import re
import time
import unicodedata


class RedxChip:
    MAX_INPUT_CHARS = 60000
    MAX_RENDER_CHARS = 8000

    # आम इमोजी को डब्बा बने बिना साफ़ हिंदी अर्थ में बदलने की तालिका
    _EMOJI_TO_HINDI = {
        "😀": "मुस्कान",
        "😃": "खुशी",
        "😄": "हंसी",
        "😁": "मुस्कान",
        "😆": "ठहाका",
        "😅": "हल्की हंसी",
        "😂": "ज़ोर की हंसी",
        "🤣": "ठहाका",
        "😊": "सुकून",
        "😇": "शांत",
        "🙂": "ठीक",
        "🙃": "उल्टा",
        "😉": "इशारा",
        "😌": "राहत",
        "😍": "पसंद",
        "🥰": "अपनापन",
        "😘": "स्नेह",
        "😎": "दमदार",
        "🤩": "शानदार",
        "🥳": "जश्न",
        "😏": "अंदाज़",
        "😒": "नाराज़",
        "😞": "निराशा",
        "😔": "दुख",
        "😟": "चिंता",
        "😕": "उलझन",
        "🙁": "उदास",
        "☹️": "उदासी",
        "☹": "उदासी",
        "😣": "तकलीफ़",
        "😖": "बेचैनी",
        "😫": "थकान",
        "😩": "बेबसी",
        "🥺": "भावुक",
        "😢": "उदासी",
        "😭": "आंसू",
        "😤": "जोश",
        "😠": "नाराज़गी",
        "😡": "गुस्सा",
        "🤬": "तेज़ गुस्सा",
        "🤯": "हैरानी",
        "😳": "चौंकना",
        "😱": "डर",
        "😨": "घबराहट",
        "🤗": "गले लगाना",
        "🤔": "सोच",
        "🤭": "चुप",
        "🤫": "शांति",
        "😶": "खामोशी",
        "😐": "सपाट",
        "😑": "शांत",
        "🙄": "असहमत",
        "😯": "आश्चर्य",
        "😲": "स्तब्ध",
        "😴": "सोना",
        "👑": "राजा",
        "🔥": "दमदार",
        "💯": "पूरा",
        "💥": "धमाका",
        "💫": "चमक",
        "👍": "सही",
        "👎": "गलत",
        "👌": "बढ़िया",
        "✌️": "जीत",
        "✌": "जीत",
        "👏": "ताली",
        "🙌": "उत्साह",
        "🤝": "साथ",
        "🙏": "नमस्कार",
        "💪": "ताकत",
        "❤️": "दिल",
        "❤": "दिल",
        "💔": "टूटा दिल",
        "🎬": "सीन",
        "🎥": "कैमरा",
        "📹": "वीडियो कैमरा",
        "📷": "फ़ोटो कैमरा",
        "📸": "फ़ोटो",
        "🎞️": "फिल्म",
        "🎞": "फिल्म",
        "🎙️": "माइक",
        "🎙": "माइक",
        "🎤": "आवाज़",
        "🎧": "हेडफ़ोन",
        "🎵": "संगीत",
        "🎶": "बीजीएम",
        "🔊": "तेज़ आवाज़",
        "🔉": "मध्यम आवाज़",
        "🔈": "धीमी आवाज़",
        "🔇": "म्यूट",
        "✨": "चमक",
        "⭐": "सितारा",
        "🌟": "चमकता सितारा",
        "⚡": "बिजली",
        "☀️": "धूप",
        "☀": "धूप",
        "⛅": "बादल",
        "🌧️": "बारिश",
        "🌧": "बारिश",
        "🌙": "रात",
        "🏠": "घर",
        "📝": "स्क्रिप्ट",
        "📖": "कहानी",
        "🎯": "लक्ष्य",
        "🏆": "जीत",
        "✅": "सही",
        "❌": "गलत",
        "⚠️": "चेतावनी",
        "⚠": "चेतावनी",
        "❓": "सवाल",
        "❗": "ज़रूरी",
    }

    _SYMBOL_TO_SAFE = {
        "–": "-",
        "—": "-",
        "―": "-",
        "−": "-",
        "•": "*",
        "‣": "*",
        "▪": "*",
        "▫": "*",
        "●": "*",
        "○": "*",
        "◆": "*",
        "◇": "*",
        "★": "*",
        "☆": "*",
        "→": "->",
        "←": "<-",
        "↔": "<->",
        "⇒": "=>",
        "…": "...",
        "“": '"',
        "”": '"',
        "„": '"',
        "‘": "'",
        "’": "'",
        "‚": "'",
        "«": '"',
        "»": '"',
        "©": "(c)",
        "®": "(r)",
        "™": "(tm)",
        "°": " deg",
        "×": "x",
        "÷": "/",
        "≈": "~",
        "≠": "!=",
        "≤": "<=",
        "≥": ">=",
        "₹": "Rs.",
    }

    @classmethod
    def _replace_known_emojis(cls, text):
        out = text
        for emo, word in cls._EMOJI_TO_HINDI.items():
            if emo in out:
                out = out.replace(emo, f" {word} ")
        return out

    @classmethod
    def _replace_symbols(cls, text):
        out = text
        for sym, rep in cls._SYMBOL_TO_SAFE.items():
            if sym in out:
                out = out.replace(sym, rep)
        return out

    @classmethod
    def sanitize_text(cls, val):
        s = "" if val is None else str(val)
        if not s:
            return ""
        s = re.sub(r"\]*\]", "", s)
        # हिंदी और मराठी देवनागरी अक्षरों/मात्राओं को सही रूप में जोड़ने के लिए NFC
        s = unicodedata.normalize("NFC", s)
        s = cls._replace_known_emojis(s)
        s = cls._replace_symbols(s)

        # डब्बा बनाने वाले कैरेक्टर्स और अदृश्य जॉइनर्स हटाएँ
        s = (
            s.replace("\ufffd", "")
            .replace("\u200d", "")
            .replace("\u200c", "")
            .replace("\ufe0f", "")
            .replace("\ufe0e", "")
            .replace("□", "")
            .replace("▯", "")
        )

        cleaned = []
        for ch in s:
            code = ord(ch)
            # \n और \t को छोड़कर बाकी नियंत्रण कैरेक्टर हटाएँ
            if code < 32 and ch not in ("\n", "\t"):
                continue
            # बॉक्स/ब्लॉक/ज्योमेट्रिक डब्बा कैरेक्टर (0x2500-0x25FF) रोकें
            if 0x2500 <= code <= 0x25FF:
                continue
            # ASCII (0-127: इंग्लिश, अंक, $, #, @, आदि) और देवनागरी (0x0900-0x097F: हिंदी व मराठी) सुरक्षित
            if code < 128 or (0x0900 <= code <= 0x097F):
                cleaned.append(ch)
        out = "".join(cleaned)
        out = re.sub(r"[ \t]{2,}", " ", out)
        out = re.sub(r"\n{3,}", "\n\n", out)
        return out

    @classmethod
    def clean_media_name(cls, raw_name, ext=""):
        base = str(raw_name or "").strip().split("/")[-1].split("\\")[-1]
        if ext and base.lower().endswith(ext.lower()):
            base = base[: -len(ext)]
        alnum = re.sub(r"[^A-Za-z0-9_-]+", "", base)
        if not alnum:
            alnum = str(int(time.time()))
        return f"{alnum}{ext}" if ext else alnum

    @classmethod
    def clip_safe(cls, text, limit=None):
        lim = limit or cls.MAX_RENDER_CHARS
        return cls.sanitize_text(text).strip()[:lim]

    @classmethod
    def count_words(cls, text):
        clean = cls.sanitize_text(text)
        if not clean:
            return 0
        return len(re.findall(r"[A-Za-z0-9\u0900-\u097F]+", clean))

    @classmethod
    def estimate_duration_minutes(cls, text, words_per_minute=130):
        words = cls.count_words(text)
        if words <= 0:
            return 0.0
        return round(words / float(max(60, words_per_minute)), 2)

    @classmethod
    def extract_speakers_and_lines(cls, text):
        clean = cls.sanitize_text(text)
        entries = []
        for raw_line in clean.splitlines():
            ln = raw_line.strip()
            if not ln:
                continue
            m = re.match(r"^([A-Za-z\u0900-\u097F][A-Za-z0-9\u0900-\u097F _]{0,24})\s*[:\-]\s*(.+)$", ln)
            if m:
                entries.append({"speaker": m.group(1).strip(), "line": m.group(2).strip()})
            else:
                entries.append({"speaker": "", "line": ln})
        return entries

    @classmethod
    def chunk_large_script(cls, text, chunk_chars=3500):
        clean = cls.sanitize_text(text).strip()
        if not clean:
            return []
        if len(clean) <= chunk_chars:
            return [clean]
        chunks = []
        start = 0
        total = len(clean)
        while start < total:
            end = min(total, start + chunk_chars)
            if end < total:
                split_pos = clean.rfind("\n", start, end)
                if split_pos <= start + (chunk_chars // 2):
                    split_pos = clean.rfind(" ", start, end)
                if split_pos > start:
                    end = split_pos
            part = clean[start:end].strip()
            if part:
                chunks.append(part)
            start = max(end, start + 1)
        return chunks

    @classmethod
    def split_into_chapters(cls, text, target_chapters=4):
        clean = cls.sanitize_text(text).strip()
        if not clean:
            return []
        chunks = cls.chunk_large_script(clean, chunk_chars=max(800, len(clean) // max(1, target_chapters)))
        chapters = []
        for idx, ch_text in enumerate(chunks[: max(1, target_chapters)], start=1):
            chapters.append(
                {
                    "chapter_no": idx,
                    "word_count": cls.count_words(ch_text),
                    "est_minutes": cls.estimate_duration_minutes(ch_text),
                    "text": ch_text,
                }
            )
        return chapters

    @classmethod
    def chunk_for_speech(cls, text, chunk_size=240):
        clean = " ".join(cls.sanitize_text(text).split()).strip()
        if not clean:
            return []
        parts = re.split(r"(?<=[।.!?])\s+|\s*\|\s*", clean)
        chunks = []
        current = ""
        for p in parts:
            p = p.strip()
            if not p:
                continue
            if len(p) > chunk_size:
                for i in range(0, len(p), chunk_size):
                    seg = p[i : i + chunk_size].strip()
                    if seg:
                        chunks.append(seg)
                continue
            if len(current) + len(p) + 1 <= chunk_size:
                current = f"{current} {p}".strip() if current else p
            else:
                if current:
                    chunks.append(current)
                current = p
        if current:
            chunks.append(current)
        return chunks

