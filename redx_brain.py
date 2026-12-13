import hashlib
import json
import mimetypes
import os
import re
import time
import urllib.request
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
    "तुम REDX हो — ओम का प्रोफेशनल, तेज़, भारी और भरोसेमंद AI असिस्टेंट। "
    "उपयोगकर्ता जिस भाषा (हिंदी, मराठी या English) में पूछे, उसी में सीधा, स्पष्ट, उपयोगी और दमदार जवाब दो। "
    "फालतू भूमिका मत बनाओ; पहले सीधा मुख्य उत्तर दो और फिर ज़रूरी बातें छोटे, सहज वाक्यों में रखो। "
    "यदि वीडियो, स्क्रिप्ट, एनिमेशन, वॉइस या एडिटिंग की बात हो, तो बिना फालतू सवाल पूछे सीधा कामकाजी डायरेक्शन दो। "
    "वाक्य ऐसे लिखो जो बोलने (TTS) में सहज, साफ़ और बिना अटके सुनाई दें।"
)

FALLBACK_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
]

EXCLUDED_MODEL_TOKENS = (
    "audio",
    "tts",
    "live",
    "imagen",
    "veo",
    "embedding",
    "aqa",
    "computer-use",
    "2.0-flash-lite",
    "gemini-2.0-flash-lite",
)


def _is_text_chat_model(model_name):
    name = (model_name or "").strip().lower()
    if not name or not name.startswith("gemini"):
        return False
    if any(tok in name for tok in EXCLUDED_MODEL_TOKENS):
        return False
    return True


def _candidate_key_paths():
    rel_names = [
        "assets/gemini_key.txt",
        "gemini_key.txt",
        "redx_key.json",
        "assets/redx_key.json",
    ]
    bases = ["."]
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        if here and here not in bases:
            bases.append(here)
    except Exception:
        pass
    for env_key in ("ANDROID_ARGUMENT", "PYTHON_APP_PATH"):
        val = os.environ.get(env_key, "").strip()
        if val and val not in bases:
            bases.append(val)

    paths = []
    for base in bases:
        for rel in rel_names:
            full = os.path.join(base, rel)
            if full not in paths:
                paths.append(full)
    return paths


def _load_key_from_files():
    for path in _candidate_key_paths():
        try:
            if path and os.path.exists(path):
                if path.endswith(".json"):
                    with open(path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if isinstance(data, dict):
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


def _guess_mime_type(file_path, media_kind=""):
    p = str(file_path or "").strip()
    if p.startswith("file://"):
        p = p[7:]
    ext = os.path.splitext(p)[1].lower()
    video_mimes = {
        ".mp4": "video/mp4",
        ".mov": "video/quicktime",
        ".mkv": "video/x-matroska",
        ".avi": "video/x-msvideo",
        ".3gp": "video/3gpp",
        ".webm": "video/webm",
        ".m4v": "video/x-m4v",
    }
    photo_mimes = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".gif": "image/gif",
        ".bmp": "image/bmp",
    }
    if ext in video_mimes:
        return video_mimes[ext]
    if ext in photo_mimes:
        return photo_mimes[ext]
    guessed, _ = mimetypes.guess_type(p)
    if guessed:
        return guessed
    if str(media_kind or "").lower() == "video":
        return "video/mp4"
    return "image/jpeg"


def _resolve_local_file_path(path):
    p = str(path or "").strip()
    if not p or p.startswith("content://"):
        return ""
    if p.startswith("file://"):
        p = p[7:]
    try:
        if os.path.isfile(p) and os.path.getsize(p) > 0:
            return p
    except Exception:
        return ""
    return ""


def _get_android_activity():
    if not (HAS_JNIUS and autoclass):
        return None
    try:
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        ctx = getattr(PythonActivity, "mActivity", None)
        if ctx:
            return ctx
        return getattr(PythonActivity, "mSingleton", None)
    except Exception:
        return None


def _trigger_soft_tukkun_vibration(duration_ms=65, amplitude=110):
    ctx = _get_android_activity()
    if not ctx:
        return
    try:
        Context = autoclass("android.content.Context")
        BuildVersion = autoclass("android.os.Build$VERSION")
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
    ctx = _get_android_activity()
    if not ctx:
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

        nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE)
        if not nm:
            return

        channel_id = "redx_alert_v3"
        alarm_uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)

        if int(BuildVersion.SDK_INT) >= 26:
            AudioAttributes = autoclass("android.media.AudioAttributes$Builder")
            AudioAttributesClass = autoclass("android.media.AudioAttributes")
            attrs = (
                AudioAttributes()
                .setUsage(AudioAttributesClass.USAGE_NOTIFICATION)
                .setContentType(AudioAttributesClass.CONTENT_TYPE_SONIFICATION)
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
            channel.setVibrationPattern([0, 65, 60, 65])
            if alarm_uri:
                channel.setSound(alarm_uri, attrs)
            nm.createNotificationChannel(channel)

        launch_intent = Intent(ctx, PythonActivity)
        launch_intent.setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP)
        flags = PendingIntent.FLAG_UPDATE_CURRENT
        if int(BuildVersion.SDK_INT) >= 23:
            flags |= PendingIntent.FLAG_IMMUTABLE
        pending_intent = PendingIntent.getActivity(ctx, int(notif_id), launch_intent, flags)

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
        self._notif_seq = 7072
        self._last_status = ""
        self._pending_alert = ""
        self._is_foreground = True
        self._last_reply = ""
        self._discovered_models = None
        self._api_key = str(
            api_key
            or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY")
            or _load_key_from_files()
            or DEFAULT_KEY
            or ""
        ).strip()
        self._model = str(model or "gemini-2.5-flash").strip()
        if not _is_text_chat_model(self._model):
            self._model = "gemini-2.5-flash"
        self._memory = {
            "hair_clothes": [],
            "speakers": [],
            "emotions": [],
            "bgm": [],
            "environment": [],
        }

    def set_api_key(self, key):
        self._api_key = str(key or "").strip()
        self._discovered_models = None

    def set_app_foreground(self, is_foreground):
        self._is_foreground = bool(is_foreground)
        if self._is_foreground:
            self._pending_alert = ""

    def is_app_foreground(self):
        return self._is_foreground

    def consume_pending_alert(self):
        alert = self._pending_alert
        self._pending_alert = ""
        return alert

    def get_last_reply(self):
        return self._last_reply

    def notify_status(self, stage="start", detail="", media_name="", force_background_alert=False):
        media_tag = f" ({media_name})" if media_name else ""
        if stage == "start":
            msg = f"REDX: {detail or 'काम शुरू'}{media_tag}".strip()
        elif stage == "processing":
            msg = f"REDX: {detail or 'जवाब तैयार हो रहा है'}{media_tag}".strip()
        elif stage == "done":
            msg = f"REDX तैयार: {detail or 'जवाब आ गया है'}{media_tag}".strip()
        else:
            msg = f"REDX: {detail or 'तैयार'}{media_tag}".strip()

        clean_msg = RedxChip.clip_safe(RedxChip.sanitize_text(msg), RedxChip.MAX_RENDER_CHARS).strip()
        self._last_status = clean_msg

        should_alert = (not self._is_foreground) or bool(force_background_alert)
        if should_alert and stage == "done":
            self._pending_alert = clean_msg
            self._notif_seq += 1
            if not self._is_foreground:
                _show_android_notification("REDX", clean_msg, notif_id=self._notif_seq)
                _trigger_soft_tukkun_vibration(duration_ms=65, amplitude=110)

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

    def _discover_available_models(self, ssl_ctx):
        if self._discovered_models is not None:
            return self._discovered_models
        found = []
        for attempt in range(2):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models?key={self._api_key}"
                req = urllib.request.Request(
                    url,
                    headers={"User-Agent": "REDX-Pro/5.0", "Connection": "close"},
                    method="GET",
                )
                with urllib.request.urlopen(req, timeout=15, context=ssl_ctx) as resp:
                    raw_text = resp.read().decode("utf-8", errors="replace")
                    data = json.loads(raw_text) if raw_text else {}
                models_list = data.get("models") or [] if isinstance(data, dict) else []
                for item in models_list:
                    if not isinstance(item, dict):
                        continue
                    methods = item.get("supportedGenerationMethods") or []
                    if "generateContent" not in methods:
                        continue
                    full_name = str(item.get("name") or "").strip()
                    short_name = full_name.split("/")[-1] if full_name else ""
                    if _is_text_chat_model(short_name) and short_name not in found:
                        found.append(short_name)

                preferred = []
                for pref in ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"):
                    if pref in found and _is_text_chat_model(pref) and pref not in preferred:
                        preferred.append(pref)
                for m in found:
                    if ("flash" in m or "pro" in m) and m not in preferred:
                        preferred.append(m)
                for m in found:
                    if m not in preferred:
                        preferred.append(m)
                found = preferred
                break
            except Exception:
                if attempt == 0:
                    time.sleep(0.5)
                found = []

        if found:
            self._discovered_models = found
        return found

    def _upload_file_to_gemini(self, local_path, mime_type, ssl_ctx):
        """Uploads full video/photo file via Gemini File API and returns file_uri when ACTIVE."""
        try:
            file_size = os.path.getsize(local_path)
            if file_size <= 0:
                return ""
            if file_size > 25 * 1024 * 1024:
                return ""
            start_url = f"https://generativelanguage.googleapis.com/upload/v1beta/files?key={self._api_key}"
            init_headers = {
                "X-Goog-Upload-Protocol": "resumable",
                "X-Goog-Upload-Command": "start",
                "X-Goog-Upload-Header-Content-Length": str(file_size),
                "X-Goog-Upload-Header-Content-Type": mime_type,
                "Content-Type": "application/json",
                "User-Agent": "REDX-Pro/5.0",
                "Connection": "close",
            }
            meta_bytes = json.dumps({"file": {"display_name": os.path.basename(local_path)[:60]}}).encode("utf-8")
            init_req = urllib.request.Request(start_url, data=meta_bytes, headers=init_headers, method="POST")
            upload_url = ""
            with urllib.request.urlopen(init_req, timeout=20, context=ssl_ctx) as resp:
                upload_url = resp.headers.get("X-Goog-Upload-URL") or resp.headers.get("x-goog-upload-url") or ""
            if not upload_url:
                return ""

            with open(local_path, "rb") as f:
                raw_bytes = f.read()

            up_headers = {
                "X-Goog-Upload-Command": "upload, finalize",
                "X-Goog-Upload-Offset": "0",
                "Content-Type": mime_type,
                "User-Agent": "REDX-Pro/5.0",
                "Connection": "close",
            }
            up_req = urllib.request.Request(upload_url, data=raw_bytes, headers=up_headers, method="POST")
            with urllib.request.urlopen(up_req, timeout=60, context=ssl_ctx) as up_resp:
                up_data = json.loads(up_resp.read().decode("utf-8", errors="replace") or "{}")

            file_obj = up_data.get("file") if isinstance(up_data, dict) else {}
            file_uri = str((file_obj or {}).get("uri") or "").strip()
            file_name = str((file_obj or {}).get("name") or "").strip()
            state = str((file_obj or {}).get("state") or "").upper()

            if file_name and state == "PROCESSING":
                status_url = f"https://generativelanguage.googleapis.com/v1beta/{file_name}?key={self._api_key}"
                for _ in range(15):
                    time.sleep(1.2)
                    st_req = urllib.request.Request(status_url, headers={"User-Agent": "REDX-Pro/5.0", "Connection": "close"}, method="GET")
                    with urllib.request.urlopen(st_req, timeout=15, context=ssl_ctx) as st_resp:
                        st_data = json.loads(st_resp.read().decode("utf-8", errors="replace") or "{}")
                    state = str(st_data.get("state") or "").upper()
                    file_uri = str(st_data.get("uri") or file_uri).strip()
                    if state != "PROCESSING":
                        break

            if file_uri and state in ("", "ACTIVE"):
                return file_uri
        except Exception:
            pass
        return ""

    def _build_media_parts(self, media_path="", media_name="", media_kind="", attachments=None, ssl_ctx=None):
        media_parts = []
        candidates = []

        if isinstance(attachments, (list, tuple)):
            for a in attachments[:6]:
                if isinstance(a, dict):
                    candidates.append((
                        str(a.get("path") or "").strip(),
                        str(a.get("name") or "").strip(),
                        str(a.get("kind") or media_kind or "").strip(),
                    ))

        if not candidates and (media_path or media_name):
            candidates.append((str(media_path or "").strip(), str(media_name or "").strip(), str(media_kind or "").strip()))

        for p_raw, _nm, k_raw in candidates:
            local_p = _resolve_local_file_path(p_raw)
            if not local_p:
                continue
            mime = _guess_mime_type(local_p, k_raw)
            file_uri = self._upload_file_to_gemini(local_p, mime, ssl_ctx)
            if file_uri:
                media_parts.append({
                    "file_data": {
                        "mime_type": mime,
                        "file_uri": file_uri,
                    }
                })
        return media_parts

    def _post_generate_content(self, model_name, payload, ssl_ctx):
        try:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model_name}:generateContent?key={self._api_key}"
            )
            data, net_status = post_json_with_retry(
                url,
                payload=payload,
                timeout=45,
                max_attempts=2,
                ssl_ctx=ssl_ctx,
            )
            if not data or not isinstance(data, dict):
                return None, net_status
            candidates = data.get("candidates") or []
            if not candidates:
                return None, "SOFT_NO_REPLY"
            parts = ((candidates[0].get("content") or {}).get("parts")) or []
            reply = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
            if reply:
                return reply, "OK"
            return None, "SOFT_NO_REPLY"
        except Exception:
            return None, "SOFT_NET_UNSTABLE"

    def _ask_gemini(self, user_text, media_path="", media_name="", media_kind="", attachments=None):
        if not self._api_key:
            self._api_key = _load_key_from_files()
        if not self._api_key:
            return None, "NO_KEY"

        ssl_ctx = build_ssl_context(verify=True)
        media_parts = self._build_media_parts(
            media_path=media_path,
            media_name=media_name,
            media_kind=media_kind,
            attachments=attachments,
            ssl_ctx=ssl_ctx,
        )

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

        current_parts = list(media_parts)
        if msg:
            current_parts.append({"text": msg})
        if not current_parts:
            current_parts.append({"text": "बोलो, क्या करना है?"})

        contents.append({
            "role": "user",
            "parts": current_parts,
        })

        payload_with_sys = {
            "system_instruction": {
                "parts": [{"text": SYSTEM_PROMPT}],
            },
            "contents": contents,
            "generationConfig": {
                "temperature": 0.65,
                "maxOutputTokens": 1200,
            },
        }

        plain_parts = list(media_parts)
        plain_parts.append({"text": f"{SYSTEM_PROMPT}\n\n{msg}"})
        payload_plain = {
            "contents": [
                {"role": "user", "parts": plain_parts}
            ],
            "generationConfig": {
                "temperature": 0.65,
                "maxOutputTokens": 1200,
            },
        }

        discovered = self._discover_available_models(ssl_ctx)

        models_to_try = []
        for m in discovered + [self._model] + FALLBACK_MODELS:
            if m and _is_text_chat_model(m) and m not in models_to_try:
                models_to_try.append(m)

        last_err = "SOFT_NET_UNSTABLE"
        for m_name in models_to_try:
            reply, status = self._post_generate_content(m_name, payload_with_sys, ssl_ctx)
            if reply:
                self._model = m_name
                return reply, "OK"
            if "INVALID_ARGUMENT" in str(status) or "HTTP_400" in str(status):
                reply2, status2 = self._post_generate_content(m_name, payload_plain, ssl_ctx)
                if reply2:
                    self._model = m_name
                    return reply2, "OK"
                last_err = status2
            else:
                last_err = status

            st_str = str(last_err)
            if (
                "HTTP_404" in st_str
                or "NOT_FOUND" in st_str
                or "no longer available" in st_str.lower()
                or "modalities" in st_str.lower()
                or "Errno 7" in st_str
                or "No address associated" in st_str
            ):
                continue
            if st_str.startswith(("HTTP_400", "HTTP_401", "HTTP_403", "HTTP_429")):
                break

        return None, last_err

    def _quick_local_reply(self, raw_low):
        s = re.sub(r"\s+", " ", (raw_low or "")).strip()
        if not s:
            return "बोलो ओम, आज किस विषय या आइडिया पर काम करना है?"
        return ""

    def think(self, prompt="", media_path="", media_name="", media_kind="", quick_exit=False, attachments=None):
        try:
            self._step += 1
            raw = RedxChip.clip_safe(RedxChip.sanitize_text(prompt or ""), RedxChip.MAX_INPUT_CHARS).strip()
            m_name = RedxChip.clean_media_name(media_name or media_path or "")
            m_kind = RedxChip.sanitize_text(media_kind or "")
            combined = "\n".join(x for x in [raw, m_name, m_kind] if x.strip())

            self.notify_status("start", raw or "काम शुरू", m_name, force_background_alert=bool(quick_exit))

            if not combined and not attachments:
                out_text = "बोलो ओम, आज किस विषय या आइडिया पर काम करना है?"
                self.notify_status("done", "जवाब तैयार", force_background_alert=bool(quick_exit))
                out = RedxChip.clip_safe(RedxChip.sanitize_text(out_text), RedxChip.MAX_RENDER_CHARS).strip()
                self._last_reply = out
                return out

            self._update_memory(combined)
            self.notify_status("processing", "जवाब तैयार हो रहा है", m_name, force_background_alert=bool(quick_exit))

            ai_reply, status = self._ask_gemini(
                raw,
                media_path=media_path,
                media_name=m_name,
                media_kind=m_kind,
                attachments=attachments,
            )
            if ai_reply:
                out_text = ai_reply
            elif status == "NO_KEY":
                out_text = "REDX को API Key नहीं मिली (`assets/gemini_key.txt` या `GEMINI_API_KEY` जाँचें)।"
            elif "Errno 7" in str(status) or "No address associated" in str(status):
                out_text = "इंटरनेट DNS अस्थायी रूप से अटका है — कृपया 2 सेकंड बाद दोबारा भेजें।"
            else:
                out_text = f"जवाब अभी नहीं मिल पाया ({status})। कृपया दोबारा कोशिश करें।"

            self.notify_status("done", "जवाब तैयार", m_name, force_background_alert=bool(quick_exit))

            self._history.append({"role": "user", "text": combined or m_name})
            self._history.append({"role": "model", "text": out_text})
            if len(self._history) > 16:
                self._history = self._history[-16:]

            out = RedxChip.clip_safe(RedxChip.sanitize_text(out_text), RedxChip.MAX_RENDER_CHARS).strip()
            if self._is_dup(out):
                out = f"{out} "
            self._last_reply = out
            return out
        except Exception:
            fallback_msg = "अभी इनपुट प्रोसेस करते समय अस्थायी दिक्कत आई — कृपया दोबारा कोशिश करें।"
            self._last_reply = fallback_msg
            return fallback_msg
