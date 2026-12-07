import json
import os
import shutil
import time
from redx_chip import RedxChip

try:
    from redx_brain import RedxBrain
except Exception:
    RedxBrain = None


class RedxBridge:
    def __init__(self, app_dir="."):
        self.app_dir = app_dir
        self.brain = RedxBrain() if RedxBrain else None
        self.notes = []
        self.last_media_path = ""
        self.last_media_name = ""
        self.last_media_kind = ""
        self.speech_chunks = []
        self.speech_index = 0
        self.is_paused = False
        self._load_notes()

    def _notes_path(self):
        return os.path.join(self.app_dir, "redx_notes.json")

    def _load_notes(self):
        p = self._notes_path()
        if not os.path.exists(p):
            return
        try:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f) or {}
            raw_list = data.get("notes") or []
            self.notes = [RedxChip.clip_safe(x, 3000) for x in raw_list if str(x).strip()][-200:]
            if self.brain and hasattr(self.brain, "remember"):
                for n in self.notes[-40:]:
                    try:
                        self.brain.remember(n)
                    except Exception:
                        pass
        except Exception:
            self.notes = []

    def save_notes(self):
        try:
            os.makedirs(self.app_dir, exist_ok=True)
            with open(self._notes_path(), "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "notes": self.notes[-200:],
                        "updated_at": int(time.time()),
                    },
                    f,
                    ensure_ascii=False,
                )
        except Exception:
            pass

    def add_note(self, text):
        clean = RedxChip.clip_safe(text, RedxChip.MAX_RENDER_CHARS)
        if clean:
            if not self.notes or self.notes[-1] != clean:
                self.notes.append(clean)
                self.notes = self.notes[-200:]
            if self.brain and hasattr(self.brain, "remember"):
                try:
                    self.brain.remember(clean)
                except Exception:
                    pass
            self.save_notes()

    def set_media(self, path="", name="", kind=""):
        if path:
            self.last_media_path = str(path).strip()
        if kind:
            self.last_media_kind = RedxChip.clip_safe(kind, 40)
        if name:
            ext = ""
            low = str(name).lower()
            for e in (".mp4", ".mov", ".mkv", ".jpg", ".jpeg", ".png", ".webp", ".mp3", ".wav"):
                if low.endswith(e):
                    ext = e
                    break
            self.last_media_name = RedxChip.clean_media_name(name, ext=ext)
        elif self.last_media_path:
            self.last_media_name = RedxChip.clean_media_name(os.path.basename(self.last_media_path))

        if self.brain and hasattr(self.brain, "set_media"):
            try:
                self.brain.set_media(
                    path=self.last_media_path,
                    name=self.last_media_name,
                    kind=self.last_media_kind,
                )
            except Exception:
                pass

    def clear_media(self):
        self.last_media_path = ""
        self.last_media_name = ""
        self.last_media_kind = ""
        if self.brain and hasattr(self.brain, "clear_media"):
            try:
                self.brain.clear_media()
            except Exception:
                pass

    def download_media_or_script(self, text="", media_path="", media_name=""):
        target_dirs = [
            "/sdcard/Download/REDX",
            "/sdcard/DCIM/REDX",
            os.path.join(self.app_dir, "REDX_Downloads"),
        ]
        out_dir = None
        for d in target_dirs:
            try:
                parent = os.path.dirname(d)
                if d.startswith("/sdcard/") and not os.path.isdir(parent):
                    continue
                os.makedirs(d, exist_ok=True)
                out_dir = d
                break
            except Exception:
                pass
        if not out_dir:
            out_dir = self.app_dir
            os.makedirs(out_dir, exist_ok=True)

        src = media_path or self.last_media_path
        if src and os.path.exists(src):
            safe_n = RedxChip.clean_media_name(media_name or self.last_media_name or os.path.basename(src))
            dest = os.path.join(out_dir, safe_n)
            shutil.copy2(src, dest)
            return dest

        dest_txt = os.path.join(out_dir, f"REDX_Plan_{int(time.time())}.txt")
        content = RedxChip.sanitize_text(text or "\n\n".join(self.notes[-20:]))
        with open(dest_txt, "w", encoding="utf-8") as f:
            f.write(content)
        return dest_txt

    def prepare_speech(self, text):
        self.speech_chunks = RedxChip.chunk_for_speech(text, chunk_size=240)
        self.speech_index = 0
        self.is_paused = False
        return self.next_speech_chunk()

    def next_speech_chunk(self):
        if self.is_paused:
            return ""
        if 0 <= self.speech_index < len(self.speech_chunks):
            chunk = self.speech_chunks[self.speech_index]
            self.speech_index += 1
            return chunk
        return ""

    def stop_speech(self):
        if self.speech_chunks and self.speech_index > 0:
            self.speech_index = max(0, min(len(self.speech_chunks) - 1, self.speech_index - 1))
        self.is_paused = True

    def resume_speech(self):
        if not self.speech_chunks:
            return ""
        self.is_paused = False
        if self.speech_index >= len(self.speech_chunks):
            self.speech_index = 0
        return self.next_speech_chunk()

    def ask_brain(self, prompt, media_path="", media_name="", media_kind=""):
        clean_prompt = RedxChip.clip_safe(prompt, RedxChip.MAX_RENDER_CHARS)
        m_path = media_path or self.last_media_path
        m_name = media_name or self.last_media_name
        m_kind = media_kind or self.last_media_kind

        if media_path or media_name or media_kind:
            self.set_media(path=media_path, name=media_name, kind=media_kind)
        if clean_prompt:
            self.add_note(clean_prompt)

        if self.brain is None:
            return RedxChip.clip_safe(
                "RedxBrain लोड नहीं हो सका। कृपया redx_brain.py की जाँच करें।",
                RedxChip.MAX_RENDER_CHARS,
            )

        try:
            if hasattr(self.brain, "think"):
                res = self.brain.think(
                    prompt=clean_prompt,
                    media_path=m_path,
                    media_name=m_name,
                    media_kind=m_kind,
                )
            elif hasattr(self.brain, "process_request"):
                res = self.brain.process_request(
                    user_text=clean_prompt,
                    media_path=m_path,
                    media_name=m_name,
                    media_kind=m_kind,
                )
            else:
                return RedxChip.clip_safe(
                    "RedxBrain में think मेथड नहीं मिला।",
                    RedxChip.MAX_RENDER_CHARS,
                )

            if res and str(res).strip():
                return RedxChip.clip_safe(res, RedxChip.MAX_RENDER_CHARS)
            return RedxChip.clip_safe(
                "Gemini से खाली जवाब आया। कृपया दोबारा कोशिश करें।",
                RedxChip.MAX_RENDER_CHARS,
            )
        except Exception as e:
            return RedxChip.clip_safe(
                f"ब्रेन कॉल में एरर आया ({type(e).__name__}: {e})।",
                RedxChip.MAX_RENDER_CHARS,
            )

