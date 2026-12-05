import re
import time


class RedxChip:
    # बड़े पेस्ट (20k-40k+ शब्द) पर Android Kivy को क्रैश से बचाने के लिए सुरक्षित सीमा
    MAX_INPUT_CHARS = 25000
    MAX_RENDER_CHARS = 6000

    @staticmethod
    def sanitize_text(val):
        s = "" if val is None else str(val)
        s = re.sub(r"\]*\]", "", s)
        s = s.replace("\ufffd", "").replace("□", "").replace("▯", "").replace("–", "-").replace("—", "-")
        cleaned = []
        for ch in s:
            code = ord(ch)
            # ASCII (इंग्लिश/अंक/चिह्न) और देवनागरी (हिंदी) दोनों को साफ़ रखें
            if code < 128 or (0x0900 <= code <= 0x097F):
                cleaned.append(ch)
        out = "".join(cleaned)
        out = re.sub(r"[ \t]{2,}", " ", out)
        return out

    @staticmethod
    def clean_media_name(raw_name, ext=""):
        base = str(raw_name or "").strip().split("/")[-1].split("\\")[-1]
        if ext and base.lower().endswith(ext.lower()):
            base = base[: -len(ext)]
        digits_or_alnum = re.sub(r"[^A-Za-z0-9_-]+", "", base)
        if not digits_or_alnum:
            digits_or_alnum = str(int(time.time()))
        return f"{digits_or_alnum}{ext}" if ext else digits_or_alnum

    @classmethod
    def clip_safe(cls, text, limit=None):
        lim = limit or cls.MAX_RENDER_CHARS
        return cls.sanitize_text(text).strip()[:lim]

    @staticmethod
    def chunk_for_speech(text, chunk_size=240):
        clean = " ".join(RedxChip.sanitize_text(text).split()).strip()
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
