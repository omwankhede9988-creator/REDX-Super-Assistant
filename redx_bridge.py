import os
import re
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
    def __init__(self, app_dir=".", api_key=None, model="gemini-3.5-flash-lite"):
        self.app_dir = app_dir or "."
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
                self.brain = RedxBrain(api_key=api_key, model=model or "gemini-3.5-flash-lite")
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

    def prepare_speech(self, text):
        raw = str(text or "").strip()
        if not raw:
            self._chunks = []
            self._chunk_idx = 0
            return ""
        parts = [p.strip() for p in re.split(r"(?<=[।.!?;\n])\s+", raw) if p.strip()]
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

    def ask_brain(self, prompt="", media_path="", media_name="", media_kind=""):
        p = prompt or ""
        m_path = media_path or self._media.get("path", "")
        m_name = media_name or self._media.get("name", "")
        m_kind = media_kind or self._media.get("kind", "")

        if self.brain is None and RedxBrain is not None:
            try:
                self.brain = RedxBrain(model="gemini-3.5-flash-lite")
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

    def download_media_or_script(self, text=""):
        content = str(text or "").strip()
        if not content:
            return ""
        try:
            out_dir = os.path.join(self.app_dir, "exports")
            os.makedirs(out_dir, exist_ok=True)
            fname = f"redx_note_{int(time.time())}.txt"
            fpath = os.path.join(out_dir, fname)
            with open(fpath, "w", encoding="utf-8") as f:
                f.write(content)
            return fpath
        except Exception:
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
