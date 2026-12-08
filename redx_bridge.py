import os
import re
import shutil
import time

try:
    from redx_brain import RedxBrain
except Exception:
    RedxBrain = None

try:
    from redx_chip import RedxChip
except Exception:
    RedxChip = None


class RedxBridge:
    def __init__(self, app_dir=".", api_key=None, model="gemini-2.5-flash"):
        self.app_dir = app_dir or "."
        self.api_key = (api_key or "").strip()
        self.model = (model or "gemini-2.5-flash").strip()
        self.is_paused = False
        self._chunks = []
        self._chunk_idx = 0
        self._media = {"path": "", "name": "", "kind": ""}
        self._notes = []
        self.brain = None

        try:
            os.makedirs(self.app_dir, exist_ok=True)
        except Exception:
            pass

        if RedxBrain is not None:
            try:
                self.brain = RedxBrain(
                    api_key=(self.api_key or None),
                    model=self.model,
                )
            except Exception:
                self.brain = None

    def set_media(self, path="", name="", kind="photo"):
        self._media = {
            "path": path or "",
            "name": name or "",
            "kind": kind or "photo",
        }

    def clear_media(self):
        self._media = {"path": "", "name": "", "kind": ""}

    def has_saveable_media(self, media_path="", media_kind=""):
        p = media_path or self._media.get("path", "")
        if p and os.path.exists(p):
            return True
        return bool(media_kind or self._media.get("kind", ""))

    def prepare_speech(self, text):
        raw = str(text or "").strip()
        if not raw:
            self._chunks = []
            self._chunk_idx = 0
            return ""
        parts = [p.strip() for p in re.split(r"(?<=[.!?।!\n])\s+", raw) if p.strip()]
        if not parts:
            parts = [raw]
        self._chunks = parts
        self._chunk_idx = 0
        self.is_paused = False
        first = self._chunks[0]
        self._chunk_idx = 1
        return first

    def next_speech_chunk(self):
        if self.is_paused:
            return ""
        if self._chunk_idx < len(self._chunks):
            chunk = self._chunks[self._chunk_idx]
            self._chunk_idx += 1
            return chunk
        return ""

    def stop_speech(self):
        self.is_paused = True

    def resume_speech(self):
        self.is_paused = False
        if self._chunk_idx > 0 and self._chunk_idx <= len(self._chunks):
            return self._chunks[self._chunk_idx - 1]
        return self.next_speech_chunk()

    def _scan_gallery_file(self, file_path):
        try:
            from jnius import autoclass
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")
            Uri = autoclass("android.net.Uri")
            ctx = getattr(PythonActivity, "mActivity", None)
            if ctx and os.path.exists(file_path):
                uri = Uri.fromFile(autoclass("java.io.File")(file_path))
                scan_intent = Intent(Intent.ACTION_MEDIA_SCANNER_SCAN_FILE, uri)
                ctx.sendBroadcast(scan_intent)
        except Exception:
            pass

    def ask_brain(self, prompt="", media_path="", media_name="", media_kind=""):
        p = prompt or ""
        m_path = media_path or self._media.get("path", "")
        m_name = media_name or self._media.get("name", "")
        m_kind = media_kind or self._media.get("kind", "")

        if self.brain is None and RedxBrain is not None:
            try:
                self.brain = RedxBrain(
                    api_key=(self.api_key or None),
                    model=self.model,
                )
            except Exception:
                self.brain = None

        if self.brain is not None:
            try:
                res = self.brain.think(
                    prompt=p,
                    media_path=m_path,
                    media_name=m_name,
                    media_kind=m_kind,
                )
                if res:
                    self._notes.append(f"Q: {p}\nA: {res}")
                    return str(res)
            except Exception as e:
                return f"REDX brain error: {type(e).__name__}: {e}"

        return "REDX तैयार है। बताओ ओम, किस वीडियो या आइडिया पर काम करना है?"

    def download_media_or_script(self, text="", media_path="", media_kind="script"):
        ts = int(time.time())
        kind = (media_kind or "script").lower()

        if media_path and os.path.exists(media_path):
            is_vid = kind == "video" or media_path.lower().endswith((".mp4", ".mov", ".mkv", ".avi"))
            ext = os.path.splitext(media_path)[1] or (".mp4" if is_vid else ".jpg")
            gallery_dirs = (
                ["/sdcard/Movies/REDX", "/storage/emulated/0/Movies/REDX", "/sdcard/DCIM/REDX"]
                if is_vid
                else ["/sdcard/Pictures/REDX", "/storage/emulated/0/Pictures/REDX", "/sdcard/DCIM/REDX"]
            )
            for gdir in gallery_dirs:
                try:
                    os.makedirs(gdir, exist_ok=True)
                    dest = os.path.join(gdir, f"redx_{'video' if is_vid else 'thumb'}_{ts}{ext}")
                    shutil.copy2(media_path, dest)
                    if os.path.exists(dest) and os.path.getsize(dest) > 0:
                        self._scan_gallery_file(dest)
                        return dest
                except Exception:
                    continue

        content = str(text or "").strip()
        if not content:
            return ""

        doc_dirs = ["/sdcard/Download/REDX", "/storage/emulated/0/Download/REDX", os.path.join(self.app_dir, "exports")]
        for d in doc_dirs:
            try:
                os.makedirs(d, exist_ok=True)
                fpath = os.path.join(d, f"redx_script_{ts}.txt")
                with open(fpath, "w", encoding="utf-8") as f:
                    f.write(content)
                if os.path.exists(fpath) and os.path.getsize(fpath) > 0:
                    self._scan_gallery_file(fpath)
                    return fpath
            except Exception:
                continue
        return ""

    def save_notes(self):
        if not self._notes:
            return
        try:
            fpath = os.path.join(self.app_dir, "redx_notes.txt")
            with open(fpath, "a", encoding="utf-8") as f:
                f.write("\n---\n".join(self._notes) + "\n---\n")
            self._notes.clear()
        except Exception:
            pass

