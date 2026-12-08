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
        self.memory_path = os.path.join(self.app_dir, "redx_memory.json")
        self.memory = self._load_memory()
        self.brain = RedxBrain(memory_data=self.memory)
        self.input_mode = "text"
        self.media_path = ""
        self.media_name = ""
        self.media_kind = ""
        self.last_saved_media_path = ""
        self._speech_chunks = []
        self._speech_idx = 0
        self.is_paused = False
        self.notes = self._load_notes()

    def _load_memory(self):
        default_mem = {
            "rules": [
                "जो कामकाजी नियम या स्टाइल एक बार तय हो जाए, उसे हमेशा याद रखो और डिलीट मत करो।",
                "यूज़र का टेक्स्ट वापस दोहराकर 'समझ गया ओम... बताओ इसे आगे किस तरह पूरा करना है' मत बोलो।",
                "लंबे वीडियो, थंबनेल और एनिमेशन में यूज़र जो कहे वह और जो छूट जाए वह अपने आप पूरा रखो।"
            ],
            "saved_facts": []
        }
        try:
            if os.path.exists(self.memory_path):
                with open(self.memory_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    rules = data.get("rules")
                    facts = data.get("saved_facts")
                    merged_rules = list(default_mem["rules"])
                    if isinstance(rules, list):
                        for r in rules:
                            if isinstance(r, str) and r.strip() and r.strip() not in merged_rules:
                                merged_rules.append(r.strip())
                    merged_facts = []
                    if isinstance(facts, list):
                        for item in facts:
                            if isinstance(item, str) and item.strip() and item.strip() not in merged_facts:
                                merged_facts.append(item.strip())
                    return {"rules": merged_rules, "saved_facts": merged_facts}
        except Exception:
            pass
        self._write_memory(default_mem)
        return default_mem

    def _write_memory(self, mem_obj):
        try:
            with open(self.memory_path, "w", encoding="utf-8") as f:
                json.dump(mem_obj, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def remember_fact(self, fact_text):
        clean = str(fact_text or "").strip()
        if not clean:
            return
        if clean not in self.memory["saved_facts"]:
            self.memory["saved_facts"].append(clean)
            self._write_memory(self.memory)
            self.brain.update_memory(self.memory)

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

    def _resolve_mode(self, media_path="", media_name="", media_kind=""):
        kind_low = str(media_kind or "").strip().lower()
        name_low = str(media_name or "").strip().lower()
        path_low = str(media_path or "").strip().lower()

        if kind_low in ("video", "photo"):
            return kind_low

        try:
            detected = str(
                self.brain.detect_input_mode(
                    media_path=media_path,
                    media_name=media_name,
                    media_kind=media_kind,
                )
                or ""
            ).strip().lower()
            if detected in ("video", "photo"):
                return detected
        except Exception:
            pass

        video_exts = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".3gp", ".m4v", ".ts")
        photo_exts = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
        if name_low.endswith(video_exts) or path_low.endswith(video_exts):
            return "video"
        if name_low.endswith(photo_exts) or path_low.endswith(photo_exts):
            return "photo"
        return "text"

    def set_media(self, path="", name="", kind=""):
        clean_path = str(path or "").strip()
        clean_name = str(name or "").strip()
        mode = self._resolve_mode(
            media_path=clean_path,
            media_name=clean_name,
            media_kind=kind,
        )
        if mode in ("photo", "video") and (clean_path or clean_name):
            self.input_mode = mode
            self.media_kind = mode
            self.media_path = clean_path
            self.media_name = clean_name or (os.path.basename(clean_path) if clean_path else f"{mode}_1")

    def clear_media(self):
        self.input_mode = "text"
        self.media_path = ""
        self.media_name = ""
        self.media_kind = ""

    def has_saveable_media(self, media_path="", media_kind=""):
        src_path = str(media_path or self.media_path or "").strip()
        if src_path and os.path.exists(src_path) and os.path.getsize(src_path) > 0:
            return True
        if self.last_saved_media_path and os.path.exists(self.last_saved_media_path) and os.path.getsize(self.last_saved_media_path) > 0:
            return True
        return False

    def can_show_download_option(self, media_path="", media_kind=""):
        return self.has_saveable_media(media_path=media_path, media_kind=media_kind)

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

    def _sanitize_reply(self, reply_text, user_prompt=""):
        txt = str(reply_text or "").strip()
        if not txt:
            return "बताओ ओम, अभी क्या करना है?"

        false_patterns = [
            r".*(फोटो|तस्वीर|स्क्रीनशॉट|इमेज|वीडियो|फ़ाइल|फाइल).*(देख ली|देख लिया|देखा|आ गई|भेजी|अटक गई|नंबर बनकर).*",
            r".*(मैंने|मैने).*(फोटो|तस्वीर|स्क्रीनशॉट|इमेज|वीडियो).*(देख).*",
            r"^समझ गया ओम\s*:.*बताओ इसे आगे किस तरह पूरा करना है\??$",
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
            return "ठीक है ओम, बताओ आगे क्या करना है?"
        return "बताओ ओम, इस पर आगे क्या करना है?"

    def _auto_save_memory_from_prompt(self, prompt_text):
        t = str(prompt_text or "").strip()
        if not t:
            return
        triggers = ("याद रखना", "हमेशा", "डिलीट मत", "भूलना मत", "नियम", "सेट कर लो")
        if any(k in t.lower() for k in triggers):
            self.remember_fact(t)

    def ask_brain(self, prompt="", media_path="", media_name="", media_kind=""):
        p_txt = RedxChip.clip_safe(str(prompt or ""), RedxChip.MAX_INPUT_CHARS).strip()
        self._auto_save_memory_from_prompt(p_txt)

        m_path = str(media_path or "").strip()
        m_name = str(media_name or "").strip()
        m_kind = str(media_kind or "").strip().lower()

        mode = self._resolve_mode(
            media_path=m_path,
            media_name=m_name,
            media_kind=m_kind,
        )

        if mode in ("photo", "video"):
            self.set_media(path=m_path, name=m_name, kind=mode)
        elif not (self.media_path or self.media_name):
            self.clear_media()

        active_path = self.media_path
        active_name = self.media_name or (os.path.basename(active_path) if active_path else "")
        active_kind = self.media_kind or (mode if mode in ("photo", "video") else "")

        reply = self.brain.ask(
            prompt=p_txt,
            media_path=active_path,
            media_name=active_name,
            media_kind=active_kind,
        )
        return self._sanitize_reply(reply, user_prompt=p_txt)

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
        src_path = str(media_path or self.media_path or self.last_saved_media_path or "").strip()
        mode = self._resolve_mode(
            media_path=src_path,
            media_name=os.path.basename(src_path) if src_path else self.media_name,
            media_kind=media_kind or self.media_kind,
        )

        if mode not in ("photo", "video") or not src_path or not os.path.exists(src_path):
            return ""

        if mode == "video":
            target_dir = "/storage/emulated/0/Movies/REDX"
            ext = ".mp4"
            mime = "video/mp4"
        else:
            target_dir = "/storage/emulated/0/Pictures/REDX"
            ext = ".jpg"
            mime = "image/jpeg"

        try:
            os.makedirs(target_dir, exist_ok=True)
        except Exception:
            target_dir = os.path.join(self.app_dir, "REDX_Gallery")
            os.makedirs(target_dir, exist_ok=True)

        ts = int(time.time())
        out_file = os.path.join(target_dir, f"redx_{mode}_{ts}{ext}")

        try:
            with open(src_path, "rb") as rf, open(out_file, "wb") as wf:
                wf.write(rf.read())
            self.last_saved_media_path = out_file
            self._scan_to_gallery(out_file, mime)
            return out_file
        except Exception:
            return ""

