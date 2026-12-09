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
        self._is_foreground = True
        self._chunks = []
        self._chunk_idx = 0
        self._media = {"path": "", "name": "", "kind": ""}
        self._notes = []
        self._notifications = []
        self._notif_id = 7075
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

    def set_app_foreground(self, is_foreground):
        """ऐप अंदर (True) है या बाहर/बैकग्राउंड (False) में है, यह सेट करता है।"""
        self._is_foreground = bool(is_foreground)
        if self.brain is not None and hasattr(self.brain, "set_app_foreground"):
            try:
                self.brain.set_app_foreground(self._is_foreground)
            except Exception:
                pass

    def is_app_foreground(self):
        return bool(self._is_foreground)

    def _clean_for_speech(self, text):
        s = str(text or "").strip()
        if not s:
            return ""
        s = re.sub(r"[*_`#>-]{2,}", " ", s)
        s = s.replace("*", "").replace("`", "")
        s = re.sub(r"\s+", " ", s).strip()
        return s

    def _record_status(self, stage, detail="", media_name="", send_push=False, title="REDX"):
        msg = ""
        if self.brain is not None and hasattr(self.brain, "notify_status"):
            try:
                msg = self.brain.notify_status(
                    stage=stage,
                    detail=detail,
                    media_name=media_name,
                    force_background_alert=False,
                )
            except Exception:
                msg = ""
        if not msg:
            m_tag = f" ({media_name})" if media_name else ""
            msg = f"REDX [{stage}]: {detail}{m_tag}".strip()

        self._notifications.append(msg)
        if len(self._notifications) > 50:
            self._notifications = self._notifications[-50:]

        # मुख्य साउंड/वाइब्रेशन अलर्ट brain/main संभालते हैं; जरूरत पड़े तो एक ही बार push_notification चले
        if send_push and (not self._is_foreground) and (self.brain is None):
            self.push_notification(title=title, message=msg)
        return msg

    def _build_content_intent(self, ctx):
        """नोटिफिकेशन पर क्लिक करने पर सीधा REDX ऐप खोलने वाला PendingIntent बनाता है।"""
        try:
            from jnius import autoclass
            Intent = autoclass("android.content.Intent")
            PendingIntent = autoclass("android.app.PendingIntent")
            BuildVERSION = autoclass("android.os.Build$VERSION")

            launch_intent = None
            pm = ctx.getPackageManager()
            if pm is not None:
                launch_intent = pm.getLaunchIntentForPackage(ctx.getPackageName())

            if launch_intent is None:
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                launch_intent = Intent(ctx, PythonActivity)

            launch_intent.setFlags(
                Intent.FLAG_ACTIVITY_NEW_TASK
                | Intent.FLAG_ACTIVITY_SINGLE_TOP
                | Intent.FLAG_ACTIVITY_CLEAR_TOP
            )

            flags = PendingIntent.FLAG_UPDATE_CURRENT
            if int(BuildVERSION.SDK_INT) >= 23:
                flags |= getattr(PendingIntent, "FLAG_IMMUTABLE", 0x04000000)

            return PendingIntent.getActivity(ctx, self._notif_id, launch_intent, flags)
        except Exception:
            return None

    def push_notification(self, title="REDX", message="", force=False):
        """Android नोटिफिकेशन बार में साउंड/वाइब्रेशन के साथ क्लिक करने योग्य अलर्ट दिखाता है।"""
        if self._is_foreground and not force:
            return False

        text = str(message or "").strip()
        head = str(title or "REDX").strip()
        if not text:
            return False

        try:
            from jnius import autoclass
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Context = autoclass("android.content.Context")
            NotificationManager = autoclass("android.app.NotificationManager")
            Notification = autoclass("android.app.Notification")
            BuildVERSION = autoclass("android.os.Build$VERSION")
            RingtoneManager = autoclass("android.media.RingtoneManager")

            ctx = getattr(PythonActivity, "mActivity", None)
            if ctx is None:
                return False

            nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE)
            if nm is None:
                return False

            channel_id = "redx_alert_v2"
            sound_uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)

            if int(BuildVERSION.SDK_INT) >= 26:
                NotificationChannel = autoclass("android.app.NotificationChannel")
                AudioAttributesBuilder = autoclass("android.media.AudioAttributes$Builder")
                AudioAttributes = autoclass("android.media.AudioAttributes")
                attrs = (
                    AudioAttributesBuilder()
                    .setUsage(AudioAttributes.USAGE_NOTIFICATION)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                    .build()
                )
                channel = NotificationChannel(
                    channel_id,
                    "REDX Alerts",
                    NotificationManager.IMPORTANCE_HIGH,
                )
                channel.setDescription("REDX sound and background completion alerts")
                channel.enableVibration(True)
                if sound_uri:
                    channel.setSound(sound_uri, attrs)
                nm.createNotificationChannel(channel)

            if int(BuildVERSION.SDK_INT) >= 26:
                builder = Notification.Builder(ctx, channel_id)
            else:
                builder = Notification.Builder(ctx)
                if sound_uri:
                    builder.setSound(sound_uri)
                builder.setDefaults(Notification.DEFAULT_SOUND | Notification.DEFAULT_VIBRATE)
                builder.setPriority(Notification.PRIORITY_HIGH)

            self._notif_id += 1
            pending_intent = self._build_content_intent(ctx)
            app_info = ctx.getApplicationInfo()
            icon_id = getattr(app_info, "icon", 0) or 17301659

            builder.setContentTitle(head)
            builder.setContentText(text)
            builder.setStyle(
                autoclass("android.app.Notification$BigTextStyle")().bigText(text)
            )
            builder.setSmallIcon(icon_id)
            builder.setAutoCancel(True)
            if pending_intent is not None:
                builder.setContentIntent(pending_intent)

            notif = builder.build() if hasattr(builder, "build") else builder.getNotification()
            nm.notify(self._notif_id, notif)
            return True
        except Exception:
            return False

    def get_last_status(self):
        if self.brain is not None and hasattr(self.brain, "get_last_status"):
            try:
                st = self.brain.get_last_status()
                if st:
                    return st
            except Exception:
                pass
        return self._notifications[-1] if self._notifications else ""

    def get_notifications(self):
        return list(self._notifications)

    def set_media(self, path="", name="", kind="photo"):
        self._media = {
            "path": path or "",
            "name": name or "",
            "kind": kind or "photo",
        }
        self._record_status(
            "processing",
            f"मीडिया लॉक किया गया ({kind or 'photo'})",
            name or path,
            send_push=False,
        )

    def clear_media(self):
        self._media = {"path": "", "name": "", "kind": ""}

    def has_saveable_media(self, media_path="", media_kind=""):
        p = media_path or self._media.get("path", "")
        if p and os.path.exists(p):
            return True
        return bool(media_kind or self._media.get("kind", ""))

    def prepare_speech(self, text):
        cleaned = self._clean_for_speech(text)
        if not cleaned:
            self._chunks = []
            self._chunk_idx = 0
            return ""

        parts = [p.strip() for p in re.split(r"(?<=[.!?।!\n])\s+", cleaned) if p.strip()]
        if not parts:
            parts = [cleaned]

        merged = []
        buf = ""
        for part in parts:
            candidate = f"{buf} {part}".strip() if buf else part
            if len(candidate) < 40:
                buf = candidate
            else:
                if buf:
                    merged.append(buf)
                    buf = part
                else:
                    merged.append(part)
        if buf:
            if merged and len(buf) < 25:
                merged[-1] = f"{merged[-1]} {buf}".strip()
            else:
                merged.append(buf)

        self._chunks = merged if merged else [cleaned]
        self._chunk_idx = 0
        self.is_paused = False
        first = self._chunks[0]
        self._chunk_idx = 1
        return first

    def get_speech_chunks(self):
        return list(self._chunks)

    def get_full_speech_text(self):
        return " ".join(self._chunks).strip()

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
        return self.next_speech_chunk()

    def _scan_gallery_file(self, file_path):
        try:
            from jnius import autoclass
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            MediaScannerConnection = autoclass("android.media.MediaScannerConnection")
            ctx = getattr(PythonActivity, "mActivity", None)
            if ctx and os.path.exists(file_path):
                MediaScannerConnection.scanFile(
                    ctx,
                    [str(file_path)],
                    None,
                    None,
                )
        except Exception:
            pass

    def ask_brain(self, prompt="", media_path="", media_name="", media_kind=""):
        p = prompt or ""
        m_path = media_path or self._media.get("path", "")
        m_name = media_name or self._media.get("name", "")
        m_kind = media_kind or self._media.get("kind", "")

        self._record_status(
            "start",
            p[:60] if p else "रिक्वेस्ट प्रोसेस शुरू",
            m_name,
            send_push=False,
        )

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
                if hasattr(self.brain, "set_app_foreground"):
                    self.brain.set_app_foreground(self._is_foreground)
                res = self.brain.think(
                    prompt=p,
                    media_path=m_path,
                    media_name=m_name,
                    media_kind=m_kind,
                )
                if res:
                    self._notes.append(f"Q: {p}\nA: {res}")
                    self._record_status(
                        "done",
                        "जवाब और डायरेक्शन तैयार है, क्लिक करके देखें",
                        m_name,
                        send_push=False,
                        title="REDX तैयार",
                    )
                    return str(res)
            except Exception as e:
                err_msg = f"REDX brain error: {type(e).__name__}: {e}"
                self._record_status("error", err_msg, m_name, send_push=False, title="REDX अलर्ट")
                return err_msg

        return "REDX तैयार है। बताओ ओम, किस वीडियो या आइडिया पर काम करना है?"

    def download_media_or_script(self, text="", media_path="", media_kind="script"):
        ts = int(time.time())
        kind = (media_kind or "script").lower()
        self._record_status("processing", f"{kind} सेव किया जा रहा है", media_path, send_push=False)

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
                        self._record_status(
                            "done",
                            f"गैलरी में सेव हो गया: {dest}",
                            os.path.basename(dest),
                            send_push=False,
                            title="REDX मीडिया सेव",
                        )
                        return dest
                except Exception:
                    continue

        content = str(text or "").strip()
        if not content:
            self._record_status("error", "सेव करने के लिए कोई कंटेंट नहीं मिला", send_push=False)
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
                    self._record_status(
                        "done",
                        f"स्क्रिप्ट सेव हो गई: {fpath}",
                        os.path.basename(fpath),
                        send_push=False,
                        title="REDX स्क्रिप्ट सेव",
                    )
                    return fpath
            except Exception:
                continue

        self._record_status("error", "फ़ाइल सेव करने में समस्या आई", send_push=False, title="REDX अलर्ट")
        return ""

    def save_notes(self):
        if not self._notes:
            return
        try:
            fpath = os.path.join(self.app_dir, "redx_notes.txt")
            with open(fpath, "a", encoding="utf-8") as f:
                f.write("\n---\n".join(self._notes) + "\n---\n")
            self._notes.clear()
            self._record_status("done", "नोट्स सेव हो गए", "redx_notes.txt", send_push=False)
        except Exception:
            pass
