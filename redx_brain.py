import base64
import hashlib
import json
import os
import re
import ssl
import time
import urllib.error
import urllib.request
from redx_chip import RedxChip

try:
    import certifi
except Exception:
    certifi = None

DEFAULT_KEY = ""

SYSTEM_PROMPT = (
    "तुम REDX हो — ओम का एक स्पष्ट, ईमानदार, सीधा और मददगार AI असिस्टेंट। "
    "जिस भाषा (हिंदी, मराठी या English) में बात हो, उसी में साफ़, सीधा और सटीक जवाब दो। "
    "कड़े नियम: "
    "1. जब तक वास्तव में कोई फोटो या इमेज साथ में न हो, तब तक कभी यह मत कहो कि तुमने कोई फोटो, तस्वीर या स्क्रीनशॉट देख लिया है या उसमें कुछ लिखा है। "
    "2. जब तक कोई फ़ाइल या वीडियो न हो, तब तक 'फ़ाइल' या 'अटक गई' जैसी बात मत करो। "
    "3. सादे टेक्स्ट या छोटे मैसेज (जैसे ok, okj, kddo, hi) का सीधा, स्वाभाविक और सच्चा जवाब दो।"
)


def _load_key_from_files():
    candidates = [
        "assets/gemini_key.txt",
        "gemini_key.txt",
        "redx_key.json",
        "assets/redx_key.json",
    ]
    for path in candidates:
        try:
            if os.path.exists(path):
                if path.endswith(".json"):
                    with open(path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        val = (data.get("GEMINI_API_KEY") or "").strip()
                        if val:
                            return val
                else:
                    with open(path, "r", encoding="utf-8") as f:
                        val = f.read().strip()
                        if val:
                            return val
        except Exception:
            pass
    return ""


def _build_ssl_context():
    if certifi is not None:
        try:
            ca_file = certifi.where()
            if ca_file and os.path.exists(ca_file):
                return ssl.create_default_context(cafile=ca_file)
        except Exception:
            pass
    try:
        return ssl.create_default_context()
    except Exception:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx


def _guess_image_mime(path="", name=""):
    ref = f"{path or ''} {name or ''}".lower()
    if ref.endswith(".png"):
        return "image/png"
    if ref.endswith(".webp"):
        return "image/webp"
    if ref.endswith(".gif"):
        return "image/gif"
    return "image/jpeg"


class RedxBrain:
    def __init__(self, api_key=None, model="gemini-3.5-flash-lite"):
        self._seen = []
        self._history = []
        self._step = 0
        self._api_key = (
            api_key
            or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY")
            or _load_key_from_files()
            or DEFAULT_KEY
        ).strip()
        self._model = model or "gemini-3.5-flash-lite"
        self._memory = {
            "hair_clothes": [],
            "speakers": [],
            "emotions": [],
            "bgm": [],
            "environment": [],
        }

    def set_api_key(self, key):
        self._api_key = (key or "").strip()

    def _is_dup(self, txt):
        h = hashlib.md5((txt or "").encode("utf-8", errors="ignore")).hexdigest()
        if h in self._seen:
            return True
        self._seen.append(h)
        if len(self._seen) > 120:
            self._seen.pop(0)
        return False

    def _extract_focus(self, raw):
        words = re.findall(r"[A-Za-z0-9_\u0900-\u097F]+", raw or "")
        stop = {
            "है", "हैं", "और", "के", "की", "का", "को", "में", "से", "था",
            "कैसे", "क्या", "क्यों", "कौन", "वाली", "वाले", "ही", "ये",
            "the", "is", "are", "a", "an", "to", "for", "of", "in", "on",
        }
        picked = []
        for w in words:
            wl = w.lower()
            if wl not in stop and len(wl) > 1 and wl not in picked:
                picked.append(w)
        return picked[:6]

    def _update_memory(self, text):
        t = (text or "").lower()
        if any(k in t for k in ["बाल", "कपड़े", "hair", "cloth", "outfit", "shirt", "jacket"]):
            self._memory["hair_clothes"].append(text)
            self._memory["hair_clothes"] = self._memory["hair_clothes"][-5:]
        if any(k in t for k in ["बोल", "आवाज़", "आवाज", "speak", "dialog", "character"]):
            self._memory["speakers"].append(text)
            self._memory["speakers"] = self._memory["speakers"][-5:]
        if any(k in t for k in ["गुस्सा", "डर", "खुश", "उदास", "angry", "sad", "happy", "fear"]):
            self._memory["emotions"].append(text)
            self._memory["emotions"] = self._memory["emotions"][-5:]
        if any(k in t for k in ["bgm", "बैकग्राउंड", "म्यूजिक", "music", "audio", "sfx"]):
            self._memory["bgm"].append(text)
            self._memory["bgm"] = self._memory["bgm"][-5:]
        if any(k in t for k in ["कमरा", "जंगल", "घर", "door", "light", "dark", "room", "scene"]):
            self._memory["environment"].append(text)
            self._memory["environment"] = self._memory["environment"][-5:]

    def _memory_context_text(self):
        parts = []
        if self._memory["hair_clothes"]:
            parts.append("कपड़े/बाल: " + " | ".join(self._memory["hair_clothes"][-2:]))
        if self._memory["speakers"]:
            parts.append("आवाज़/पात्र: " + " | ".join(self._memory["speakers"][-2:]))
        if self._memory["emotions"]:
            parts.append("भाव: " + " | ".join(self._memory["emotions"][-2:]))
        if self._memory["bgm"]:
            parts.append("ऑडियो/BGM: " + " | ".join(self._memory["bgm"][-2:]))
        if self._memory["environment"]:
            parts.append("माहौल: " + " | ".join(self._memory["environment"][-2:]))
        return "\n".join(parts)

    def _build_image_part(self, media_path="", media_name="", media_kind=""):
        if media_kind != "photo" or not media_path or not os.path.exists(media_path):
            return None
        try:
            file_size = os.path.getsize(media_path)
            if file_size <= 0 or file_size > 6 * 1024 * 1024:
                return None
            with open(media_path, "rb") as f:
                raw_bytes = f.read()
            if not raw_bytes:
                return None
            return {
                "inline_data": {
                    "mime_type": _guess_image_mime(media_path, media_name),
                    "data": base64.b64encode(raw_bytes).decode("ascii"),
                }
            }
        except Exception:
            return None

    def _ask_gemini(self, user_text, media_path="", media_name="", media_kind=""):
        if not self._api_key:
            return None, "API_KEY_MISSING"

        contents = []
        for turn in self._history[-10:]:
            contents.append({
                "role": turn["role"],
                "parts": [{"text": turn["text"]}],
            })

        has_photo = bool(media_kind == "photo" and media_path and os.path.exists(media_path))
        msg = user_text
        if has_photo:
            msg = (msg or "इस फोटो या स्क्रीनशॉट में जो दिख रहा है, उसके आधार पर सीधा और सटीक जवाब दो।").strip()
        elif media_name:
            msg = f"[Attached file name: {media_name}]\n{msg}".strip()

        mem_ctx = self._memory_context_text()
        if mem_ctx:
            msg = f"{msg}\n\n[संदर्भ]\n{mem_ctx}"

        user_parts = []
        img_part = self._build_image_part(media_path=media_path, media_name=media_name, media_kind=media_kind)
        if img_part is not None:
            user_parts.append(img_part)
        user_parts.append({"text": msg})

        contents.append({
            "role": "user",
            "parts": user_parts,
        })

        payload = {
            "system_instruction": {
                "parts": [{"text": SYSTEM_PROMPT}],
            },
            "contents": contents,
            "generationConfig": {
                "temperature": 0.5,
                "maxOutputTokens": 1024,
            },
        }

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._model}:generateContent?key={self._api_key}"
        )
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        ssl_ctx = _build_ssl_context()

        last_err = "UNKNOWN_ERR"
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=25, context=ssl_ctx) as resp:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                    candidates = data.get("candidates") or []
                    if not candidates:
                        return None, "NO_CANDIDATES"
                    parts = ((candidates[0].get("content") or {}).get("parts")) or []
                    reply = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
                    if reply:
                        return reply, "OK"
                    return None, "EMPTY_REPLY"
            except urllib.error.HTTPError as e:
                body = ""
                try:
                    body = e.read().decode("utf-8", errors="replace")[:180]
                except Exception:
                    pass
                last_err = f"HTTP_{e.code}: {body}"
                if e.code == 503 and attempt < 2:
                    time.sleep(1.2)
                    continue
                return None, last_err
            except (urllib.error.URLError, TimeoutError, ValueError, Exception) as e:
                last_err = f"NET_ERR: {type(e).__name__}: {e}"
                if attempt < 2:
                    time.sleep(1.0)
                    continue
                return None, last_err

        return None, last_err

    def think(self, prompt="", media_path="", media_name="", media_kind=""):
        self._step += 1
        raw = RedxChip.clip_safe(RedxChip.sanitize_text(prompt or ""), RedxChip.MAX_INPUT_CHARS).strip()
        m_name = RedxChip.clean_media_name(media_name or media_path or "")
        m_kind = RedxChip.sanitize_text(media_kind or "").lower()
        combined = "\n".join(x for x in [raw, m_name, m_kind] if x.strip())

        if not combined:
            return RedxChip.clip_safe(
                "बताओ ओम, क्या पूछना है या क्या करना है?",
                RedxChip.MAX_RENDER_CHARS,
            ).strip()

        low = combined.lower()
        if any(w in low for w in ["who are you", "who r u", "r u", "what do you do", "features", "help"]):
            return RedxChip.clip_safe(
                "मैं REDX हूँ — तुम्हारा AI असिस्टेंट। सवालों के सीधे जवाब, आइडिया और आगे के फ़ीचर्स में साथ हूँ।",
                RedxChip.MAX_RENDER_CHARS,
            ).strip()

        if raw and low in ["hi", "hello", "hey", "namaste", "yo", "नमस्ते", "हाय", "हेलो"]:
            return RedxChip.clip_safe(
                "हाय ओम! बोलो, क्या बात है?",
                RedxChip.MAX_RENDER_CHARS,
            ).strip()

        self._update_memory(combined)

        ai_reply, status = self._ask_gemini(
            raw,
            media_path=media_path,
            media_name=m_name,
            media_kind=m_kind,
        )
        if ai_reply:
            out_text = ai_reply
        elif status == "API_KEY_MISSING":
            out_text = "GEMINI_API_KEY ऐप के अंदर नहीं मिली है। कृपया GitHub Secret और build.yml की जाँच करें।"
        else:
            out_text = f"जवाब नहीं मिल पाया ({status})। इंटरनेट या API की जाँच करें।"

        self._history.append({"role": "user", "text": combined})
        self._history.append({"role": "model", "text": out_text})
        if len(self._history) > 20:
            self._history = self._history[-20:]

        out = RedxChip.clip_safe(RedxChip.sanitize_text(out_text), RedxChip.MAX_RENDER_CHARS).strip()
        if self._is_dup(out):
            out = f"{out} "
        return out

    def ask(self, prompt="", media_path="", media_name="", media_kind=""):
        return self.think(
            prompt=prompt,
            media_path=media_path,
            media_name=media_name,
            media_kind=media_kind,
        )
