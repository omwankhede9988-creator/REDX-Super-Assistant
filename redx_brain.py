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

try:
    from jnius import autoclass
    HAS_JNIUS = True
except Exception:
    autoclass = None
    HAS_JNIUS = False

DEFAULT_KEY = ""

SYSTEM_PROMPT = (
    "तुम REDX हो — ओम का एक तेज़, स्पष्ट, बेबाक और प्रोफेशनल क्रिएटिव डायरेक्टर व AI दिमाग। "
    "उपयोगकर्ता से हिंदी, मराठी या English में जैसी भाषा में बात हो, उसी में सीधा, दमदार, मज़ेदार और व्यावहारिक जवाब दो। "
    "यदि यूज़र YouTube वीडियो, वॉइस डबिंग, वीडियो एडिटिंग, थंबनेल या एनिमेशन स्क्रिप्ट/सीन मांगे, तो बिना फालतू सवाल पूछे सीधा कामकाजी डायरेक्शन दो — "
    "जिसमें कैरेक्टर (बाल, आइब्रो, चेहरे के भाव, कपड़े), वॉइस लॉक, लोकेशन/माहौल, लाइटिंग, BGM/बीट और पंच/कॉमेडी स्पष्ट हों। "
    "जवाब को स्वाभाविक, साफ और बोलने (TTS) के लिए आसान वाक्यों में रखो ताकि पूरा जवाब बिना रुके पढ़ा जा सके।"
)

FALLBACK_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-3.8-flash",
]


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
                    val = (data.get("GEMINI_API_KEY") or data.get("api_key") or "").strip()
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


def _is_connection_abort(err):
    msg = str(err or "").lower()
    errno_val = getattr(err, "errno", None)
    win_err = getattr(err, "winerror", None)
    return (
        isinstance(err, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError))
        or errno_val in (7, 103, 104, 110, 113, 32)
        or win_err in (10053, 10054)
        or "errno 7" in msg
        or "no address associated with hostname" in msg
        or "name or service not known" in msg
        or "103" in msg
        or "connection abort" in msg
        or "software caused connection abort" in msg
        or "broken pipe" in msg
        or "connection reset" in msg
        or "network is unreachable" in msg
        or "timed out" in msg
    )


def _trigger_soft_tukkun_vibration(duration_ms=55, amplitude=75):
    """नोटिफिकेशन के साथ हल्का-सा, साफ 'टुकुन' जैसा वाइब्रेशन देता है।"""
    if not (HAS_JNIUS and autoclass):
        return
    try:
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Context = autoclass("android.content.Context")
        BuildVersion = autoclass("android.os.Build$VERSION")
        ctx = getattr(PythonActivity, "mActivity", None)
        if not ctx:
            return

        vibrator = ctx.getSystemService(Context.VIBRATOR_SERVICE)
        if not vibrator:
            return
        if hasattr(vibrator, "hasVibrator") and not vibrator.hasVibrator():
            return

        if int(BuildVersion.SDK_INT) >= 26:
            VibrationEffect = autoclass("android.os.VibrationEffect")
            amp = max(1, min(255, int(amplitude)))
            effect = VibrationEffect.createOneShot(int(duration_ms), amp)
            vibrator.vibrate(effect)
        else:
            vibrator.vibrate(int(duration_ms))
    except Exception:
        pass


class RedxBrain:
    def __init__(self, api_key=None, model="gemini-2.5-flash"):
        self._seen = []
        self._history = []
        self._step = 0
        self._last_status = ""
        self._pending_alert = ""
        self._is_foreground = True
        self._last_reply = ""
        self._api_key = (
            api_key
            or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY")
            or _load_key_from_files()
            or DEFAULT_KEY
        ).strip()
        self._model = (model or "gemini-2.5-flash").strip()
        self._memory = {
            "hair_clothes": [],
            "speakers": [],
            "emotions": [],
            "bgm": [],
            "environment": [],
        }

    def set_api_key(self, key):
        self._api_key = (key or "").strip()

    def set_app_foreground(self, is_foreground):
        """ऐप अंदर (True) है या बाहर/बैकग्राउंड (False) में है, यह अपडेट करता है।"""
        self._is_foreground = bool(is_foreground)
        if self._is_foreground:
            self._pending_alert = ""

    def is_app_foreground(self):
        return self._is_foreground

    def consume_pending_alert(self):
        """बाहर रहते हुए बना अलर्ट लेकर क्लियर करता है ताकि नोटिफिकेशन एक ही बार दिखे।"""
        alert = self._pending_alert
        self._pending_alert = ""
        return alert

    def get_last_reply(self):
        return self._last_reply

    def notify_status(self, stage="start", detail="", media_name="", force_background_alert=False):
        """स्टेटस तैयार करता है; ऐप बाहर होने पर नोटिफिकेशन अलर्ट और हल्का वाइब्रेशन चलाता है।"""
        media_tag = f" ({media_name})" if media_name else ""
        if stage == "start":
            msg = f"REDX काम शुरू: {detail or 'प्रोसेस शुरू हुआ'}{media_tag}".strip()
        elif stage == "processing":
            msg = f"REDX जारी: {detail or 'मीडिया/एडिटिंग/सीन तैयार हो रहा है'}{media_tag}".strip()
        elif stage == "done":
            msg = f"REDX तैयार: {detail or 'काम पूरा हो गया है, ऐप खोलें'}!{media_tag}".strip()
        elif stage == "error":
            msg = f"REDX अलर्ट: {detail or 'कनेक्शन में अस्थायी रुकावट आई'}{media_tag}".strip()
        else:
            msg = f"REDX अपडेट: {detail}{media_tag}".strip()

        clean_msg = RedxChip.clip_safe(RedxChip.sanitize_text(msg), RedxChip.MAX_RENDER_CHARS).strip()
        self._last_status = clean_msg

        should_alert = (not self._is_foreground) or bool(force_background_alert)
        if should_alert and stage in ("done", "error"):
            self._pending_alert = clean_msg
            _trigger_soft_tukkun_vibration(duration_ms=55, amplitude=75)

        return self._last_status

    def get_last_status(self):
        return self._last_status

    def _is_dup(self, txt):
        h = hashlib.md5((txt or "").encode("utf-8", errors="ignore")).hexdigest()
        if h in self._seen:
            return True
        self._seen.append(h)
        if len(self._seen) > 120:
            self._seen.pop(0)
        return False

    def _extract_focus(self, raw):
        words = re.findall(r"[A-Za-z0-9\u0900-\u097F]+", raw or "")
        stop = {
            "हैं", "हूँ", "और", "के", "की", "का", "को", "मैं", "से", "था",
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

    def _post_generate_content(self, model_name, payload, ssl_ctx):
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_name}:generateContent?key={self._api_key}"
        )
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Connection": "close",
                "User-Agent": "REDX-Assistant/1.0",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=45, context=ssl_ctx) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        candidates = data.get("candidates") or []
        if not candidates:
            return None, "NO_CANDIDATES"
        parts = ((candidates[0].get("content") or {}).get("parts")) or []
        reply = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
        if reply:
            return reply, "OK"
        return None, "EMPTY_REPLY"

    def _ask_gemini(self, user_text, media_name="", media_kind=""):
        if not self._api_key:
            return None, "API_KEY_MISSING"

        contents = []
        for turn in self._history[-10:]:
            contents.append({
                "role": turn["role"],
                "parts": [{"text": turn["text"]}],
            })

        msg = user_text
        if media_name:
            msg = f"[Media: {media_kind or 'file'} - {media_name}]\n{msg}".strip()

        mem_ctx = self._memory_context_text()
        if mem_ctx:
            msg = f"{msg}\n\n[संदर्भ]\n{mem_ctx}"

        contents.append({
            "role": "user",
            "parts": [{"text": msg}],
        })

        payload = {
            "system_instruction": {
                "parts": [{"text": SYSTEM_PROMPT}],
            },
            "contents": contents,
            "generationConfig": {
                "temperature": 0.65,
                "maxOutputTokens": 1536,
            },
        }

        ssl_ctx = _build_ssl_context()
        models_to_try = [self._model] + [m for m in FALLBACK_MODELS if m != self._model]

        last_err = "UNKNOWN_ERR"
        for m_name in models_to_try:
            for attempt in range(4):
                try:
                    reply, status = self._post_generate_content(m_name, payload, ssl_ctx)
                    if reply:
                        self._model = m_name
                        return reply, status
                    last_err = status
                    break
                except urllib.error.HTTPError as e:
                    body = ""
                    try:
                        body = e.read().decode("utf-8", errors="replace")[:180]
                    except Exception:
                        pass
                    last_err = f"HTTP_{e.code}: {body}"
                    if e.code in (503, 429, 500, 502, 504) and attempt < 3:
                        time.sleep(1.5 * (attempt + 1))
                        continue
                    if e.code not in (404, 429, 500, 502, 503, 504):
                        return None, last_err
                    break
                except (urllib.error.URLError, TimeoutError, OSError, ValueError, Exception) as e:
                    if _is_connection_abort(e):
                        last_err = "CONN_ABORTED"
                        if attempt < 3:
                            time.sleep(1.2 * (attempt + 1))
                            continue
                        break
                    last_err = f"NET_ERR: {type(e).__name__}: {e}"
                    if attempt < 3:
                        time.sleep(1.5)
                        continue
                    break

        return None, last_err

    def think(self, prompt="", media_path="", media_name="", media_kind=""):
        self._step += 1
        raw = RedxChip.clip_safe(RedxChip.sanitize_text(prompt or ""), RedxChip.MAX_INPUT_CHARS).strip()
        m_name = RedxChip.clean_media_name(media_name or media_path or "")
        m_kind = RedxChip.sanitize_text(media_kind or "")
        combined = "\n".join(x for x in [raw, m_name, m_kind] if x.strip())

        self.notify_status("start", raw or "इनपुट जांचा जा रहा है", m_name)

        if not combined:
            self.notify_status("done", "प्रॉम्प्ट का इंतज़ार है")
            reply = RedxChip.clip_safe(
                "बताओ ओम, अभी किस वीडियो, स्क्रिप्ट या आइडिया पर काम करना है?",
                RedxChip.MAX_RENDER_CHARS,
            ).strip()
            self._last_reply = reply
            return reply

        low = combined.lower()
        if any(w in low for w in ["who are you", "who r u", "r u", "what do you do", "features", "help"]):
            self.notify_status("done", "परिचय तैयार")
            reply = RedxChip.clip_safe(
                "मैं REDX हूँ — तुम्हारा क्रिएटिव असिस्टेंट। वीडियो आइडिया, वॉइस डबिंग, एडिटिंग और एनीमेशन स्क्रिप्ट में मदद करता हूँ।",
                RedxChip.MAX_RENDER_CHARS,
            ).strip()
            self._last_reply = reply
            return reply

        if raw and low in ["hi", "hello", "hey", "namaste", "yo", "नमस्ते", "हाय", "हेलो"]:
            self.notify_status("done", "स्वागत संदेश तैयार")
            reply = RedxChip.clip_safe(
                "हाय ओम! बोलो, आज किस कंटेंट या वीडियो पर काम शुरू करना है?",
                RedxChip.MAX_RENDER_CHARS,
            ).strip()
            self._last_reply = reply
            return reply

        self._update_memory(combined)
        self.notify_status("processing", "Gemini से जवाब और डायरेक्शन तैयार हो रहा है", m_name)

        ai_reply, status = self._ask_gemini(raw, m_name, m_kind)
        if ai_reply:
            out_text = ai_reply
            self.notify_status("done", f"जवाब तैयार ({self._model})", m_name)
        elif status == "API_KEY_MISSING":
            out_text = "GEMINI_API_KEY ऐप के अंदर नहीं मिली। कृपया GitHub Secret और build.yml की जाँच करें।"
            self.notify_status("error", "API Key नहीं मिली", m_name)
        elif status == "CONN_ABORTED":
            out_text = "नेटवर्क या DNS कनेक्शन अटक गया था — एक बार फिर भेजें, काम तैयार मिलेगा।"
            self.notify_status("error", "कनेक्शन/DNS अटक गया", m_name)
        else:
            out_text = f"Gemini से जवाब नहीं मिल पाया ({status})। इंटरनेट या API की जाँच करें"
            self.notify_status("error", status, m_name)

        self._history.append({"role": "user", "text": combined})
        if status != "CONN_ABORTED":
            self._history.append({"role": "model", "text": out_text})
        if len(self._history) > 20:
            self._history = self._history[-20:]

        out = RedxChip.clip_safe(RedxChip.sanitize_text(out_text), RedxChip.MAX_RENDER_CHARS).strip()
        if self._is_dup(out):
            out = f"{out} "
        self._last_reply = out
        return out
