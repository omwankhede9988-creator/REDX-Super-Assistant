import hashlib
import json
import os
import re
from redx_chip import RedxChip
from redx_net import build_ssl_context, post_json_with_retry

try:
    from jnius import autoclass
    HAS_JNIUS = True
except Exception:
    autoclass = None
    HAS_JNIUS = False

DEFAULT_KEY = ""

SYSTEM_PROMPT = (
    "तुम REDX हो — ओम का सीधा, सटीक, भरोसेमंद और तेज़ ऑनलाइन AI असिस्टेंट। "
    "उपयोगकर्ता जिस भाषा (हिंदी, मराठी या English) में पूछे, उसी में बिना घुमाए, सीधा, साफ़ और सटीक जवाब दो। "
    "फालतू भूमिका या लंबी भूमिका मत बनाओ; पहले सीधा मुख्य उत्तर या हल दो, फिर ज़रूरी प्वाइंट छोटे और साफ़ रखो। "
    "यदि वीडियो, स्क्रिप्ट, एनिमेशन, वॉइस या एडिटिंग की बात हो, तो बिना फालतू सवाल पूछे सीधा काम का डायरेक्शन दो — "
    "कैरेक्टर, वॉइस, सीन, लाइटिंग, BGM और पंच स्पष्ट हों। "
    "वाक्य ऐसे लिखो जो बोलने (TTS) में सहज और साफ लगें।"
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


def _trigger_soft_tukkun_vibration(duration_ms=55, amplitude=75):
    """नोटिफिकेशन के साथ हल्का-सा, साफ़ 'टुकुन' जैसा वाइब्रेशन देता है।"""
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


def _show_android_notification(title, message, notif_id=7072):
    """ऐप बाहर होने पर साउंड और वाइब्रेशन के साथ Android नोटिफिकेशन दिखाता है।"""
    if not (HAS_JNIUS and autoclass):
        return
    try:
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Context = autoclass("android.content.Context")
        Intent = autoclass("android.content.Intent")
        PendingIntent = autoclass("android.app.PendingIntent")
        BuildVersion = autoclass("android.os.Build$VERSION")
        NotificationManager = autoclass("android.app.NotificationManager")
        Notification = autoclass("android.app.Notification")
        RingtoneManager = autoclass("android.media.RingtoneManager")

        ctx = getattr(PythonActivity, "mActivity", None)
        if not ctx:
            return

        nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE)
        if not nm:
            return

        channel_id = "redx_alert_v2"
        alarm_uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)

        if int(BuildVersion.SDK_INT) >= 26:
            AudioAttributes = autoclass("android.media.AudioAttributes$Builder")
            attrs = (
                AudioAttributes()
                .setUsage(autoclass("android.media.AudioAttributes").USAGE_NOTIFICATION)
                .setContentType(autoclass("android.media.AudioAttributes").CONTENT_TYPE_SONIFICATION)
                .build()
            )
            NotificationChannel = autoclass("android.app.NotificationChannel")
            channel = NotificationChannel(
                channel_id,
                "REDX Alerts",
                NotificationManager.IMPORTANCE_HIGH,
            )
            channel.setDescription("REDX sound and background completion alerts")
            channel.enableVibration(True)
            if alarm_uri:
                channel.setSound(alarm_uri, attrs)
            nm.createNotificationChannel(channel)

        launch_intent = Intent(ctx, PythonActivity)
        launch_intent.setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP)
        flags = PendingIntent.FLAG_UPDATE_CURRENT
        if int(BuildVersion.SDK_INT) >= 23:
            flags |= PendingIntent.FLAG_IMMUTABLE
        pending_intent = PendingIntent.getActivity(ctx, 0, launch_intent, flags)

        app_info = ctx.getApplicationInfo()
        icon_id = getattr(app_info, "icon", 0) or 17301659

        Builder = autoclass("android.app.Notification$Builder")
        if int(BuildVersion.SDK_INT) >= 26:
            builder = Builder(ctx, channel_id)
        else:
            builder = Builder(ctx)
            if alarm_uri:
                builder.setSound(alarm_uri)
            builder.setDefaults(Notification.DEFAULT_SOUND | Notification.DEFAULT_VIBRATE)
            builder.setPriority(Notification.PRIORITY_HIGH)

        builder.setContentTitle(str(title or "REDX"))
        builder.setContentText(str(message or ""))
        builder.setSmallIcon(icon_id)
        builder.setAutoCancel(True)
        builder.setContentIntent(pending_intent)

        notif = builder.build() if hasattr(builder, "build") else builder.getNotification()
        nm.notify(int(notif_id), notif)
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
        """स्टेटस तैयार करता है; ऐप बाहर होने पर बजने वाला नोटिफिकेशन + हल्का वाइब्रेशन चलाता है।"""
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
            _show_android_notification("REDX", clean_msg)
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
        data, net_status = post_json_with_retry(
            url,
            payload=payload,
            timeout=55,
            max_attempts=4,
            ssl_ctx=ssl_ctx,
        )
        if not data:
            return None, net_status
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
        for turn in self._history[-8:]:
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
                "temperature": 0.55,
                "maxOutputTokens": 1536,
            },
        }

        ssl_ctx = build_ssl_context()
        models_to_try = [self._model] + [m for m in FALLBACK_MODELS if m != self._model]

        last_err = "UNKNOWN_ERR"
        for m_name in models_to_try:
            reply, status = self._post_generate_content(m_name, payload, ssl_ctx)
            if reply:
                self._model = m_name
                return reply, "OK"
            last_err = status
            if status.startswith("HTTP_") and not any(code in status for code in ("404", "429", "500", "502", "503", "504")):
                return None, last_err

        return None, last_err

    def think(self, prompt="", media_path="", media_name="", media_kind="", quick_exit=False):
        self._step += 1
        raw = RedxChip.clip_safe(RedxChip.sanitize_text(prompt or ""), RedxChip.MAX_INPUT_CHARS).strip()
        m_name = RedxChip.clean_media_name(media_name or media_path or "")
        m_kind = RedxChip.sanitize_text(media_kind or "")
        combined = "\n".join(x for x in [raw, m_name, m_kind] if x.strip())

        self.notify_status("start", raw or "इनपुट जांचा जा रहा है", m_name, force_background_alert=bool(quick_exit))

        if not combined:
            self.notify_status("done", "प्रॉम्प्ट का इंतज़ार है", force_background_alert=bool(quick_exit))
            reply = RedxChip.clip_safe(
                "बताओ ओम, अभी किस वीडियो, स्क्रिप्ट या आइडिया पर काम करना है?",
                RedxChip.MAX_RENDER_CHARS,
            ).strip()
            self._last_reply = reply
            return reply

        low = combined.lower()
        if any(w in low for w in ["who are you", "who r u", "r u", "what do you do", "features", "help"]):
            self.notify_status("done", "परिचय तैयार", force_background_alert=bool(quick_exit))
            reply = RedxChip.clip_safe(
                "मैं REDX हूँ — तुम्हारा तेज़ ऑनलाइन क्रिएटिव असिस्टेंट। स्क्रिप्ट, एनिमेशन, वॉइस, एडिटिंग और आइडिया में सीधा मदद करता हूँ।",
                RedxChip.MAX_RENDER_CHARS,
            ).strip()
            self._last_reply = reply
            return reply

        if raw and low in ["hi", "hello", "hey", "namaste", "yo", "नमस्ते", "हाय", "हेलो"]:
            self.notify_status("done", "स्वागत संदेश तैयार", force_background_alert=bool(quick_exit))
            reply = RedxChip.clip_safe(
                "हाय ओम! बोलो, आज किस काम या वीडियो पर चलना है?",
                RedxChip.MAX_RENDER_CHARS,
            ).strip()
            self._last_reply = reply
            return reply

        self._update_memory(combined)
        self.notify_status("processing", "ऑनलाइन AI से सटीक जवाब तैयार हो रहा है", m_name, force_background_alert=bool(quick_exit))

        ai_reply, status = self._ask_gemini(raw, m_name, m_kind)
        if ai_reply:
            out_text = ai_reply
            self.notify_status("done", f"जवाब तैयार ({self._model})", m_name, force_background_alert=bool(quick_exit))
        elif status == "API_KEY_MISSING":
            out_text = "GEMINI_API_KEY ऐप में नहीं मिली। कृपया API Key सेटिंग या build.yml की जाँच करें।"
            self.notify_status("error", "API Key नहीं मिली", m_name, force_background_alert=bool(quick_exit))
        elif "NET_RETRY_EXHAUSTED" in status:
            out_text = f"नेटवर्क/DNS रुकावट ({status}) — कृपया एक बार फिर भेजें।"
            self.notify_status("error", f"नेटवर्क/DNS रुकावट ({status})", m_name, force_background_alert=bool(quick_exit))
        else:
            out_text = f"जवाब पूरा नहीं हो पाया ({status})। कृपया दोबारा कोशिश करें।"
            self.notify_status("error", status, m_name, force_background_alert=bool(quick_exit))

        self._history.append({"role": "user", "text": combined})
        if "NET_RETRY_EXHAUSTED" not in status:
            self._history.append({"role": "model", "text": out_text})
        if len(self._history) > 16:
            self._history = self._history[-16:]

        out = RedxChip.clip_safe(RedxChip.sanitize_text(out_text), RedxChip.MAX_RENDER_CHARS).strip()
        if self._is_dup(out):
            out = f"{out} "
        self._last_reply = out
        return out
