import os
import re
import shutil
import time
from redx_brain import RedxBrain
from redx_chip import RedxChip


class RedxBridge:
    def __init__(self, app_dir=None, api_key=None, model="gemini-2.5-flash"):
        self.app_dir = str(app_dir or ".").strip() or "."
        try:
            os.makedirs(self.app_dir, exist_ok=True)
        except Exception:
            pass

        self.brain = RedxBrain(api_key=api_key, model=model)
        self._media_path = ""
        self._media_name = ""
        self._media_kind = ""
        self._speech_chunks = []
        self._speech_idx = 0
        self.is_paused = False
        self._notes_path = os.path.join(self.app_dir, "redx_notes.txt")

    def set_app_foreground(self, is_foreground):
        try:
            self.brain.set_app_foreground(bool(is_foreground))
        except Exception:
            pass

    def is_app_foreground(self):
        try:
            return bool(self.brain.is_app_foreground())
        except Exception:
            return True

    def set_media(self, path="", name="", kind=""):
        self._media_path = str(path or "").strip()
        self._media_name = RedxChip.clean_media_name(name or os.path.basename(self._media_path) or "")
        self._media_kind = str(kind or "").strip().lower()

    def clear_media(self):
        self._media_path = ""
        self._media_name = ""
        self._media_kind = ""

    def _split_for_speech(self, text):
        clean = " ".join(RedxChip.sanitize_text(str(text or "")).split()).strip()
        if not clean:
            return []
        raw_parts = re.split(r"(?<=[।.!?])\s+|\n+", clean)
        chunks = []
        buf = ""
        for part in raw_parts:
            p = part.strip()
            if not p:
                continue
            if len(p) > 420:
                for i in range(0, len(p), 420):
                    sub = p[i : i + 420].strip()
                    if sub:
                        chunks.append(sub)
                continue
            if len(buf) + len(p) + 1 <= 420:
                buf = f"{buf} {p}".strip() if buf else p
            else:
                if buf:
                    chunks.append(buf)
                buf = p
        if buf:
            chunks.append(buf)
        return chunks

    def prepare_speech(self, text):
        self.is_paused = False
        self._speech_chunks = self._split_for_speech(text)
        self._speech_idx = 0
        if not self._speech_chunks:
            return ""
        first = self._speech_chunks[0]
        self._speech_idx = 1
        return first

    def next_speech_chunk(self):
        if self.is_paused:
            return ""
        if self._speech_idx < len(self._speech_chunks):
            chunk = self._speech_chunks[self._speech_idx]
            self._speech_idx += 1
            return chunk
        return ""

    def stop_speech(self):
        self.is_paused = True

    def resume_speech(self):
        self.is_paused = False
        if self._speech_idx < len(self._speech_chunks):
            chunk = self._speech_chunks[self._speech_idx]
            self._speech_idx += 1
            return chunk
        return ""

    def has_saveable_media(self, media_path="", media_kind=""):
        p = str(media_path or self._media_path or "").strip()
        return bool(p and os.path.exists(p) and os.path.isfile(p))

    def download_media_or_script(self, text="", media_path="", media_kind=""):
        src = str(media_path or self._media_path or "").strip()
        ts = int(time.time() * 1000)
        out_dirs = [
            "/sdcard/Download/REDX",
            "/sdcard/Pictures/REDX",
            os.path.join(self.app_dir, "exports"),
        ]
        target_dir = None
        for d in out_dirs:
            try:
                os.makedirs(d, exist_ok=True)
                target_dir = d
                break
            except Exception:
                continue
        if not target_dir:
            return ""

        if src and os.path.exists(src) and os.path.isfile(src):
            ext = os.path.splitext(src)[1] or (".mp4" if media_kind == "video" else ".jpg")
            dest = os.path.join(target_dir, f"redx_{ts}{ext}")
            try:
                shutil.copy2(src, dest)
                if os.path.exists(dest) and os.path.getsize(dest) > 0:
                    return dest
            except Exception:
                pass

        clean_txt = RedxChip.sanitize_text(str(text or "")).strip()
        if clean_txt:
            dest_txt = os.path.join(target_dir, f"redx_note_{ts}.txt")
            try:
                with open(dest_txt, "w", encoding="utf-8") as f:
                    f.write(clean_txt)
                if os.path.exists(dest_txt):
                    return dest_txt
            except Exception:
                pass
        return ""

    def save_notes(self):
        try:
            last_rep = str(self.brain.get_last_reply() or "").strip()
            if not last_rep:
                return
            with open(self._notes_path, "a", encoding="utf-8") as f:
                f.write(f"[{int(time.time())}] {last_rep}\n\n")
        except Exception:
            pass

    def ask_brain(self, prompt="", media_path="", media_name="", media_kind="", quick_exit=False):
        p_path = str(media_path or self._media_path or "").strip()
        p_name = str(media_name or self._media_name or "").strip()
        p_kind = str(media_kind or self._media_kind or "").strip()
        try:
            reply = self.brain.think(
                prompt=prompt,
                media_path=p_path,
                media_name=p_name,
                media_kind=p_kind,
                quick_exit=bool(quick_exit),
            )
            return str(reply or "REDX तैयार है।").strip()
        except Exception:
            return "REDX का जवाब तैयार करने में अस्थायी रुकावट आई है — कृपया दोबारा भेजें।"
