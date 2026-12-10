import json
import os
import re
import time
import urllib.error
import urllib.request


class RedxBridge:
    DEFAULT_MODELS = (
        "gemini-2.5-flash",
        "gemini-2.0-flash",
    )

    def __init__(self, app_dir=".", api_key="", models=None, max_retries=2):
        self.app_dir = app_dir or "."
        os.makedirs(self.app_dir, exist_ok=True)

        self.api_key = (
            (api_key or "").strip()
            or os.environ.get("GEMINI_API_KEY", "").strip()
            or os.environ.get("GOOGLE_API_KEY", "").strip()
            or self._load_saved_key()
        )
        self.models = tuple(models) if models else self.DEFAULT_MODELS
        self.max_retries = max(1, int(max_retries))

        self.is_paused = False
        self._foreground = True
        self._media = {"path": "", "name": "", "kind": ""}
        self._speech_chunks = []
        self._speech_idx = 0
        self._notes_path = os.path.join(self.app_dir, "redx_notes.json")
        self._notes = self._load_notes()

    def _key_file(self):
        return os.path.join(self.app_dir, "redx_api_key.txt")

    def _load_saved_key(self):
        p = self._key_file()
        try:
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    return (f.read() or "").strip()
        except Exception:
            pass
        return ""

    def set_api_key(self, key, persist=True):
        clean = (key or "").strip()
        self.api_key = clean
        if persist and clean:
            try:
                with open(self._key_file(), "w", encoding="utf-8") as f:
                    f.write(clean)
            except Exception:
                pass

    def _load_notes(self):
        try:
            if os.path.exists(self._notes_path):
                with open(self._notes_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    return data[-100:]
        except Exception:
            pass
        return []

    def save_notes(self):
        try:
            with open(self._notes_path, "w", encoding="utf-8") as f:
                json.dump(self._notes[-100:], f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def set_app_foreground(self, fg: bool):
        self._foreground = bool(fg)

    def is_app_foreground(self) -> bool:
        return bool(self._foreground)

    def set_media(self, path="", name="", kind=""):
        self._media = {
            "path": path or "",
            "name": name or "",
            "kind": kind or "",
        }

    def clear_media(self):
        self._media = {"path": "", "name": "", "kind": ""}

    def has_saveable_media(self, media_path="", media_kind=""):
        p = media_path or self._media.get("path", "")
        return bool(p and os.path.exists(p))

    def _split_long_script(self, text, chunk_chars=9000):
        src = str(text or "")
        if len(src) <= chunk_chars:
            return [src]
        chunks = []
        start = 0
        n = len(src)
        while start < n:
            end = min(n, start + chunk_chars)
            if end < n:
                split_pos = src.rfind("\n\n", start, end)
                if split_pos <= start + int(chunk_chars * 0.4):
                    split_pos = src.rfind("\n", start, end)
                if split_pos <= start + int(chunk_chars * 0.4):
                    split_pos = src.rfind(" ", start, end)
                if split_pos > start:
                    end = split_pos
            part = src[start:end].strip()
            if part:
                chunks.append(part)
            start = end
        return chunks or [src]

    def _system_instruction(self):
        return (
            "तुम REDX का मुख्य क्रिएटिव, एनिमेशन और एडिटिंग दिमाग हो। "
            "यूज़र सिर्फ स्क्रिप्ट या विचार देगा — तुम्हें बिना फालतू सवाल पूछे, बिना रटा-रटाया अभिवादन किए, "
            "सीधे और सटीक ढंग से पूरा काम तैयार करना है। "
            "हर जवाब में:\n"
            "1. सीन-बाय-सीन योजना (Scene Breakdown): कहानी/स्क्रिप्ट को स्पष्ट सीन में बाँटो और हर सीन में क्या घटता है बताओ।\n"
            "2. कैरेक्टर व डायलॉग लॉक (Character & Dialogue): किस पल कौन-सा कैरेक्टर बोलेगा, उसका स्वभाव, बाल/आइब्रो/भाव/कपड़े और बोलने की टोन/स्पीड स्थिर रखो।\n"
            "3. घर, लोकेशन व माहौल (House, Location & Props): घर के अंदर/बाहर, लोकेशन, समय (दिन/रात) और ज़रूरी प्रॉप्स तय करो।\n"
            "4. लाइटिंग, कैमरा व एडिटिंग (Lighting, Camera & Editing): मूड के हिसाब से लाइटिंग, कट, ज़ूम/पैन, रिएक्शन शॉट, BGM, SFX और कॉमिक पंच/बीट बताओ।\n"
            "5. स्क्रिप्ट/वॉयस-ओवर टेक्स्ट: बोलने योग्य साफ़ लाइनें दो ताकि TTS या वॉयस-ओवर आसानी से बोला जा सके। "
            "नकली/रटे हुए वाक्य मत लिखो; सीधे काम की बात करो।"
        )

    def _call_gemini_once(self, model_name, system_prompt, user_prompt, timeout=30.0):
        if not self.api_key:
            raise RuntimeError("API key missing: Gemini API key सेट नहीं है।")

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_name}:generateContent?key={self.api_key}"
        )
        payload = {
            "system_instruction": {
                "parts": [{"text": system_prompt}]
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": user_prompt}],
                }
            ],
            "generationConfig": {
                "temperature": 0.75,
                "maxOutputTokens": 4096,
            },
        }
        raw_body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=raw_body,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            raise RuntimeError(f"HTTP {e.code}: {err_body or e.reason}") from e
        except urllib.error.URLError as e:
            raise RuntimeError(f"Network error: {e.reason}") from e

        parsed = json.loads(body)
        candidates = parsed.get("candidates") or []
        if not candidates:
            raise RuntimeError(f"Empty response from {model_name}")
        content = (candidates[0] or {}).get("content") or {}
        parts = content.get("parts") or []
        texts = [str(p.get("text") or "") for p in parts if isinstance(p, dict) and p.get("text")]
        out = "\n".join(t for t in texts if t.strip()).strip()
        if not out:
            raise RuntimeError(f"No text parts in response from {model_name}")
        return out

    def _ask_with_fallback(self, user_prompt):
        sys_p = self._system_instruction()
        last_err = None
        quota_hit = False

        for model_name in self.models:
            for attempt in range(self.max_retries):
                try:
                    return self._call_gemini_once(model_name, sys_p, user_prompt, timeout=30.0)
                except Exception as e:
                    msg = str(e)
                    low = msg.lower()
                    last_err = e
                    if "429" in low or "resource_exhausted" in low or "quota" in low:
                        quota_hit = True
                        break
                    if attempt < self.max_retries - 1:
                        time.sleep(min(4.0, 1.2 * (attempt + 1)))

        if quota_hit:
            raise RuntimeError(f"429 RESOURCE_EXHAUSTED quota exceeded: {last_err}")
        raise RuntimeError(f"Brain call failed: {last_err}")

    def ask_brain(self, prompt="", media_path="", media_name="", media_kind=""):
        p = str(prompt or "").strip()
        m_path = media_path or self._media.get("path", "")
        m_name = media_name or self._media.get("name", "")
        m_kind = media_kind or self._media.get("kind", "")

        media_note = ""
        if m_path or m_name:
            media_note = f"\n[Attached Media: name={m_name or os.path.basename(m_path)}, kind={m_kind or 'file'}]"

        if not p and not media_note:
            return "स्क्रिप्ट या आइडिया दो — सीन, कैरेक्टर, लोकेशन और एडिटिंग प्लान तैयार किया जाएगा।"

        full_input = f"{p}{media_note}".strip()
        parts = self._split_long_script(full_input, chunk_chars=9000)

        if len(parts) == 1:
            result = self._ask_with_fallback(parts[0])
        else:
            combined = []
            total = len(parts)
            for idx, chunk in enumerate(parts, start=1):
                sub_prompt = (
                    f"यह लंबी स्क्रिप्ट का भाग {idx}/{total} है। "
                    f"इस हिस्से का पूरा सीन, कैरेक्टर, लोकेशन और एडिटिंग डायरेक्शन तैयार करो:\n\n{chunk}"
                )
                combined.append(f"--- भाग {idx}/{total} ---\n{self._ask_with_fallback(sub_prompt)}")
            result = "\n\n".join(combined)

        self._notes.append({
            "ts": int(time.time()),
            "prompt_preview": p[:180],
            "reply_preview": result[:400],
        })
        self.save_notes()
        return result

    def prepare_speech(self, text):
        self.is_paused = False
        clean = re.sub(r"[*_`#]+", " ", str(text or ""))
        clean = re.sub(r"\s+", " ", clean).strip()
        if not clean:
            self._speech_chunks = []
            self._speech_idx = 0
            return ""

        sentences = re.split(r"(?<=[।.!?])\s+", clean)
        chunks = []
        buf = ""
        for s in sentences:
            s = s.strip()
            if not s:
                continue
            if len(buf) + len(s) + 1 <= 260:
                buf = f"{buf} {s}".strip() if buf else s
            else:
                if buf:
                    chunks.append(buf)
                buf = s
        if buf:
            chunks.append(buf)

        self._speech_chunks = chunks or [clean[:260]]
        self._speech_idx = 1
        return self._speech_chunks[0]

    def next_speech_chunk(self):
        if self.is_paused:
            return ""
        if self._speech_idx < len(self._speech_chunks):
            out = self._speech_chunks[self._speech_idx]
            self._speech_idx += 1
            return out
        return ""

    def stop_speech(self):
        self.is_paused = True

    def resume_speech(self):
        self.is_paused = False
        if self._speech_idx < len(self._speech_chunks):
            return self.next_speech_chunk()
        return ""

    def download_media_or_script(self, text="", media_path="", media_kind=""):
        src_media = media_path or self._media.get("path", "")
        if src_media and os.path.exists(src_media):
            out_dir = os.path.join(self.app_dir, "exports")
            os.makedirs(out_dir, exist_ok=True)
            base = os.path.basename(src_media)
            dst = os.path.join(out_dir, f"{int(time.time())}_{base}")
            try:
                with open(src_media, "rb") as rf, open(dst, "wb") as wf:
                    wf.write(rf.read())
                return dst
            except Exception:
                return src_media

        if text:
            out_dir = os.path.join(self.app_dir, "exports")
            os.makedirs(out_dir, exist_ok=True)
            dst = os.path.join(out_dir, f"redx_plan_{int(time.time())}.txt")
            try:
                with open(dst, "w", encoding="utf-8") as f:
                    f.write(str(text))
                return dst
            except Exception:
                return ""
        return ""

