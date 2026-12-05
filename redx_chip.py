import re
import time


class RedxChip:
    MAX_TEXT_LEN = 12000

    @staticmethod
    def sanitize_text(val):
        s = "" if val is None else str(val)
        s = re.sub(r"\]*\]", "", s)
        s = s.replace("\ufffd", "").replace("□", "").replace("▯", "")
        cleaned = []
        for ch in s:
            code = ord(ch)
            # ASCII, देवनागरी (0900-097F) और सामान्य विराम/डैश/कोट चिह्न ही रखें
            if code < 128 or (0x0900 <= code <= 0x097F) or ch in "•—–…“”‘’":
                cleaned.append(ch)
        out = "".join(cleaned)
        out = re.sub(r"[ \t]{2,}", " ", out)
        return out

    @staticmethod
    def clean_media_name(raw_name, ext=""):
        base = str(raw_name or "").strip().split("/")[-1].split("\\")[-1]
        if ext and base.lower().endswith(ext.lower()):
            base = base[: -len(ext)]
        ascii_part = re.sub(r"[^A-Za-z0-9_-]+", "", base)
        if not ascii_part:
            ascii_part = f"REDX_{int(time.time())}"
        if not ascii_part.upper().startswith("REDX"):
            ascii_part = f"REDX_{ascii_part}"
        return f"{ascii_part}{ext}" if ext else ascii_part

    @classmethod
    def clip_safe(cls, text, limit=None):
        lim = limit or cls.MAX_TEXT_LEN
        return cls.sanitize_text(text).strip()[:lim]

    @staticmethod
    def chunk_for_speech(text, chunk_size=260):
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
