import json
import os
import re
import time

from redx_brain import RedxBrain
from redx_chip import RedxChip

try:
    from jnius import autoclass
    HAS_ANDROID = True
except Exception:
    autoclass = None
    HAS_ANDROID = False


class RedxBridge:
    def __init__(self, app_dir="."):
        self.app_dir = app_dir or "."
        os.makedirs(self.app_dir, exist_ok=True)
        self.notes_path = os.path.join(self.app_dir, "redx_notes.json")
        self.brain = RedxBrain()
        self.media_path = ""
        self.media_name = ""
        self.media_kind = ""
        self.last_saved_media_path = ""
        self._speech_chunks = []
        self._speech_idx = 0
        self.is_paused = False
        self.notes = self._load_notes()

    def _load_notes(self):
        try:
            if os.path.exists(self.notes_path):
                with open(self.notes_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
        return {}

    def save_notes(self):
        try:
            with open(self.notes_path, "w", encoding="utf-8") as f:
                json.dump(self.notes, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def set_media(self, path="", name="", kind=""):
        clean_path = str(path or "").strip()
        clean_name = str(name or "").strip()
        k = str(kind or "").strip().lower()

        if k in ("video", "photo"):
            self.media_kind = k
        elif clean_path.lower().endswith((".mp4", ".mov", ".mkv", ".webm", ".3gp")):
            self.media_kind = "video"
        elif clean_path.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            self.media_kind = "photo"
        else:
            self.media_kind = ""

        self.media_path = clean_path
        self.media_name = clean_name or (os.path.basename(clean_path) if clean_path else "")

        if not (self.media_path or self.media_name or self.media_kind):
            self.clear_media()

    def clear_media(self):
        self.media_path = ""
        self.media_name = ""
        self.media_kind = ""

    def has_saveable_media(self, media_path="", media_kind=""):
        src_path = str(media_path or self.media_path or "").strip()
        kind = str(media_kind or self.media_kind or "").strip().lower()
        return bool(kind in ("photo", "video") and src_path and os.path.exists(src_path))

    def _clean_spoken_text(self, text):
        t = str(text or "")
        t = re.sub(r"\*+|#+|`{1,3}", "", t)
        t = re.sub(r"[,;:\-\(\)\[\]\"'’“”/\\]", " ", t)
        t = " ".join(t.split()).strip()
        return t

    def prepare_speech(self, text):
        self.is_paused = False
        cleaned = self._clean_spoken_text(text)
        if not cleaned:
            self._speech_chunks = []
            self._speech_idx = 0
            return ""
        self._speech_chunks = [cleaned]
        self._speech_idx = 0
        return self._speech_chunks[0]

    def next_speech_chunk(self):
        if self.is_paused:
            return ""
        self._speech_idx += 1
        if 0 <= self._speech_idx < len(self._speech_chunks):
            return self._speech_chunks[self._speech_idx]
        return ""

    def stop_speech(self):
        self.is_paused = True

    def resume_speech(self):
        self.is_paused = False
        if 0 <= self._speech_idx < len(self._speech_chunks):
            return self._speech_chunks[self._speech_idx]
        return ""

    def _sanitize_text_only_reply(self, reply_text, user_prompt=""):
        txt = str(reply_text or "").strip()
        if not txt:
            return "ठीक है ओम, बताओ आगे क्या करना है?"

        false_patterns = [
            r".*(फोटो|तस्वीर|स्क्रीनशॉट|इमेज|वीडियो|फ़ाइल|फाइल).*(देख ली|देख लिया|देखा|आ गई|भेजी|अटक गई|नंबर बनकर).*",
            r".*(मैंने|मैने).*(फोटो|तस्वीर|स्क्रीनशॉट|इमेज|वीडियो).*(देख).*",
        ]
        cleaned_lines = []
        for line in txt.splitlines():
            ln = line.strip()
            if not ln:
                continue
            if any(re.search(pat, ln, flags=re.IGNORECASE) for pat in false_patterns):
                continue
            cleaned_lines.append(ln)

        result = "\n".join(cleaned_lines).strip()
        if result:
            return result

        p_low = str(user_prompt or "").strip().lower()
        if p_low in ("ok", "okj", "kddo", "okay", "hmm", "hm", "haan", "हां"):
            return "ठीक है ओम, बताओ आगे क्या बात करनी है?"
        return "ठीक है ओम, बताओ अब क्या करना है?"

    def ask_brain(self, prompt="", media_path="", media_name="", media_kind=""):
        p_txt = RedxChip.clip_safe(str(prompt or ""), RedxChip.MAX_INPUT_CHARS).strip()
        m_path = str(media_path or "").strip()
        m_name = str(media_name or "").strip()
        m_kind = str(media_kind or "").strip().lower()

        has_real_photo = bool(m_kind == "photo" and m_path and os.path.exists(m_path))
        has_real_video = bool(m_kind == "video" and m_path and os.path.exists(m_path))
        has_new_media = has_real_photo or has_real_video or bool(m_name)

        if has_new_media:
            self.set_media(path=m_path, name=m_name, kind=m_kind)
            if has_real_photo:
                guided_prompt = (
                    p_txt
                    if p_txt
                    else "यूज़र ने फोटो/स्क्रीनशॉट भेजा है। दिख रही चीज़ या टेक्स्ट के आधार पर सीधा जवाब दो।"
                )
            elif has_real_video:
                guided_prompt = (
                    p_txt
                    if p_txt
                    else f"यूज़र ने वीडियो ({self.media_name or 'video'}) अटैच किया है। सीधा और संक्षेप में पूछो कि इसके साथ क्या करना है।"
                )
            else:
                guided_prompt = p_txt if p_txt else "बताओ ओम, क्या करना है?"

            reply = self.brain.ask(
                prompt=guided_prompt,
                media_path=self.media_path if (has_real_photo or has_real_video) else "",
                media_name=self.media_name,
                media_kind=self.media_kind,
            )
            return str(reply or "").strip() or "REDX तैयार है।"

        self.clear_media()
        reply = self.brain.ask(
            prompt=p_txt,
            media_path="",
            media_name="",
            media_kind="",
        )
        return self._sanitize_text_only_reply(reply, user_prompt=p_txt)

    def _scan_to_gallery(self, file_path, mime_type=None):
        if not (HAS_ANDROID and autoclass and file_path):
            return
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            MediaScannerConnection = autoclass("android.media.MediaScannerConnection")
            ctx = getattr(PythonActivity, "mActivity", None)
            if ctx and os.path.exists(file_path):
                mimes = [mime_type] if mime_type else None
                MediaScannerConnection.scanFile(ctx, [file_path], mimes, None)
        except Exception:
            pass

    def download_media_or_script(self, text="", media_path="", media_kind=""):
        src_path = str(media_path or self.media_path or "").strip()
        kind = str(media_kind or self.media_kind or "").strip().lower()

        if not (src_path and os.path.exists(src_path)):
            return ""

        if kind == "video":
            target_dir = "/storage/emulated/0/Movies/REDX"
            ext = ".mp4"
            mime = "video/mp4"
        elif kind == "photo":
            target_dir = "/storage/emulated/0/Pictures/REDX"
            ext = ".jpg"
            mime = "image/jpeg"
        else:
            return ""

        try:
            os.makedirs(target_dir, exist_ok=True)
        except Exception:
            target_dir = os.path.join(self.app_dir, "REDX_Gallery")
            os.makedirs(target_dir, exist_ok=True)

        ts = int(time.time())
        out_file = os.path.join(target_dir, f"redx_{kind}_{ts}{ext}")

        try:
            with open(src_path, "rb") as rf, open(out_file, "wb") as wf:
                wf.write(rf.read())
            self.last_saved_media_path = out_file
            self._scan_to_gallery(out_file, mime)
            return out_file
        except Exception:
            return ""
