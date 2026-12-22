import re
import unicodedata
from urllib.parse import unquote


class RedxChip:
    MAX_INPUT_CHARS = 32000
    MAX_RENDER_CHARS = 64000

    _CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
    _MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
    _MULTI_NL_RE = re.compile(r"\n{3,}")
    _URI_PREFIX_RE = re.compile(
        r"^(?:primary|raw|document|image|video|audio)(?:%3[aA]|:)",
        flags=re.IGNORECASE,
    )

    @classmethod
    def sanitize_text(cls, text, max_chars=None):
        if text is None:
            return ""
        s = str(text)
        if not s:
            return ""
        if max_chars is not None:
            try:
                cap = max(1, int(max_chars))
                if len(s) > cap:
                    s = s[:cap]
            except Exception:
                pass
        try:
            s = unicodedata.normalize("NFC", s)
        except Exception:
            pass
        s = s.replace("\r\n", "\n").replace("\r", "\n")
        s = cls._CONTROL_RE.sub("", s)
        lines = []
        for line in s.split("\n"):
            cleaned = cls._MULTI_SPACE_RE.sub(" ", line).strip()
            lines.append(cleaned)
        out = "\n".join(lines)
        out = cls._MULTI_NL_RE.sub("\n\n", out)
        return out.strip()

    @classmethod
    def limit_input(cls, text, max_chars=None):
        cap = cls.MAX_INPUT_CHARS if max_chars is None else max_chars
        return cls.sanitize_text(text, max_chars=cap)

    @classmethod
    def clip_safe(cls, text, max_chars=None):
        try:
            limit = cls.MAX_RENDER_CHARS if max_chars is None else max(1, int(max_chars))
        except Exception:
            limit = cls.MAX_RENDER_CHARS
        s = "" if text is None else str(text)
        if len(s) <= limit:
            return s
        cut = s[:limit]
        for sep in ("\n\n", "\n", "।", ". ", " "):
            idx = cut.rfind(sep)
            if idx >= int(limit * 0.7):
                end_idx = idx + len(sep) if sep in ("।", ". ") else idx
                candidate = cut[:end_idx].strip()
                if candidate and len(candidate) <= limit:
                    return candidate
        return cut[:limit].strip()

    @classmethod
    def clean_media_name(cls, raw_name, max_len=120):
        s = cls.sanitize_text(raw_name or "", max_chars=4096)
        if not s:
            return ""
        for _ in range(2):
            try:
                decoded = unquote(s)
                if decoded == s:
                    break
                s = decoded
            except Exception:
                break

        if s.startswith("content://") or s.startswith("file://"):
            tail = s.split("/")[-1].split("?")[0]
            tail = cls._URI_PREFIX_RE.sub("", tail)
            if tail:
                s = tail
        else:
            s = s.split("/")[-1].split("\\")[-1].split("?")[0]
            s = cls._URI_PREFIX_RE.sub("", s)

        s = cls._MULTI_SPACE_RE.sub(" ", s).strip()
        try:
            cap = max(1, int(max_len))
        except Exception:
            cap = 120
        clipped = cls.clip_safe(s, cap)
        return clipped[:cap].strip()
