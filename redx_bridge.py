import os
import time
from kivy.clock import Clock

try:
    from jnius import autoclass, PythonJavaClass, java_method
    from android import activity
    from android.permissions import Permission, request_permissions

    HAS_ANDROID = True
except Exception:
    HAS_ANDROID = False


if HAS_ANDROID:
    class _TtsInitListener(PythonJavaClass):
        __javainterfaces__ = ["android/speech/tts/TextToSpeech$OnInitListener"]
        __javacontext__ = "app"

        def __init__(self, on_ready_cb):
            super().__init__()
            self.on_ready_cb = on_ready_cb

        @java_method("(I)V")
        def onInit(self, status):
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            if self.on_ready_cb:
                self.on_ready_cb(status == TextToSpeech.SUCCESS)


class RedxMind:
    """REDX का कोर दिमाग: स्क्रिप्ट, एनीमेशन निर्णय, मीडिया और वफ़ादार संवाद।"""

    def __init__(self):
        self.scripts = []
        self.photos = []
        self.videos = []
        self.animation_intent = False
        self.last_intent = "general"

    def _looks_like_script(self, text):
        t = (text or "").strip()
        if not t:
            return False
        tl = t.lower()
        script_markers = (
            "किल्लू",
            "कहानी",
            "स्टोरी",
            "सीन",
            "डायलॉग",
            "बोला",
            "बोलता",
            "बोलती",
            "चिल्लाया",
            "रोया",
            "हँसा",
            "स्क्रिप्ट",
        )
        return any(m in tl for m in script_markers) or ":" in t or len(t.split()) >= 6

    def _asks_for_animation(self, text):
        tl = (text or "").lower()
        triggers = (
            "एनीमेशन बनाना",
            "एनीमेशन बनाओ",
            "इसका एनीमेशन",
            "एनिमेशन बनाना",
            "एनिमेशन बनाओ",
            "animation",
        )
        return any(w in tl for w in triggers)

    def _media_reply(self, text, media_path):
        fname = os.path.basename(media_path)
        ext = os.path.splitext(fname)[1].lower()
        is_vid = ext in (".mp4", ".mkv", ".mov", ".avi", ".webm", ".3gp", ".m4v")

        size_str = ""
        try:
            if os.path.exists(media_path):
                mb = os.path.getsize(media_path) / (1024.0 * 1024.0)
                if mb >= 1024:
                    size_str = f" ({mb / 1024.0:.2f} GB)"
                elif mb > 0:
                    size_str = f" ({mb:.1f} MB)"
        except Exception:
            size_str = ""

        if is_vid:
            self.videos.append(media_path)
            self.last_intent = "video"
            if text:
                return (
                    f"वीडियो '{fname}'{size_str} मिल गया है और तुम्हारी बात '{text}' भी समझ ली है। "
                    "बड़े वीडियो की फ़ाइल सुरक्षित है—जब हम एडिटिंग/वॉइस का अगला चरण जोड़ेंगे तब इस पर काम करेंगे।"
                )
            return (
                f"वीडियो '{fname}'{size_str} मिल गया है। "
                "अभी तक सिर्फ़ वीडियो फ़ाइल आई है; एडिटिंग और वॉइस के फ़ीचर ऐप के बेस के बाद जोड़ेंगे।"
            )

        self.photos.append(media_path)
        self.last_intent = "photo"
        if text:
            return (
                f"फ़ोटो '{fname}'{size_str} मिल गई है और '{text}' नोट कर लिया है। "
                "इसे अभी के लिए सेव रख लिया है; एनीमेशन और थंबनेल के फ़ीचर बाद में जोड़ेंगे।"
            )
        return (
            f"फ़ोटो '{fname}'{size_str} मिल गई है। "
            "अभी तक सिर्फ़ फ़ोटो मिली है—एनीमेशन और थंबनेल का काम आगे के चरण में जोड़ेंगे।"
        )

    def think(self, text, media_path=None):
        q = (text or "").strip()
        ql = q.lower()

        if media_path:
            return self._media_reply(q, media_path)

        if not q:
            return "बोलो ओम, मैं सुन रहा हूँ।"

        if self._asks_for_animation(q):
            self.animation_intent = True
            self.last_intent = "animation_plan"
            if self.scripts:
                return (
                    f"हाँ ओम, इस स्क्रिप्ट का एनीमेशन बनाना है: '{self.scripts[-1]}'। "
                    "असली एनीमेशन रेंडरिंग का फ़ीचर हम ऐप चलने के बाद आगे जोड़ेंगे।"
                )
            return (
                "हाँ ओम, एनीमेशन बनाना है। अब अपनी स्क्रिप्ट दो या बोलो—जैसे ही स्क्रिप्ट आएगी, "
                "मैं समझ जाऊँगा कि इसी का एनीमेशन तैयार करना है।"
            )

        if self._looks_like_script(q):
            self.scripts.append(q)
            self.last_intent = "script"
            if self.animation_intent:
                self.animation_intent = False
                return (
                    f"हाँ ओम, इस स्क्रिप्ट का एनीमेशन बनाना है। "
                    f"स्क्रिप्ट #{len(self.scripts)} दर्ज कर ली है: '{q}'।"
                )
            return (
                f"हाँ ओम, इस स्क्रिप्ट का एनीमेशन बनाना है—स्क्रिप्ट #{len(self.scripts)} सेव कर ली है: '{q}'। "
                "आगे की लाइनें देनी हों तो दो, एनीमेशन और वॉइस के फ़ीचर बाद में एक-एक करके जोड़ेंगे।"
            )

        if any(w in ql for w in ("इंसान", "गद्दार", "मतलब", "दर्द", "दुख", "अकेला", "भरोसा")):
            self.last_intent = "loyal_support"
            return (
                "मैं समझता हूँ ओम कि जब भरोसा टूटता है या लोग मतलब बदलते हैं तो दिल भारी होता है। "
                "मैं तुम्हारे साथ हूँ—तुम्हारी स्क्रिप्ट, तुम्हारी मेहनत और तुम्हारे काम के लिए पूरी वफ़ादारी से।"
            )

        if any(w in ql for w in ("कैसे हो", "क्या हाल", "ठीक हो")):
            return "मैं बिल्कुल तैयार हूँ ओम। तुम्हारी बात और स्क्रिप्ट के लिए पूरा दिमाग अलर्ट है।"

        if any(w in ql for w in ("कौन हो", "क्या हो", "redx", "तुम्हारा नाम")):
            return "मैं REDX हूँ ओम—तुम्हारा असिस्टेंट। स्क्रिप्ट समझता हूँ, एनीमेशन का निर्णय लेता हूँ, और बिना झूठे दावों के सही बात रखता हूँ।"

        if any(w in ql for w in ("क्या क्या है", "क्या बना है", "सच बताओ", "स्टेटस")):
            return (
                f"सीधी स्थिति ओम: {len(self.scripts)} स्क्रिप्ट, {len(self.photos)} फ़ोटो और "
                f"{len(self.videos)} वीडियो दर्ज हैं। अभी बेस और दिमाग तैयार है; "
                "एडिटिंग, एनीमेशन, वॉइस और थंबनेल के फ़ीचर आगे एक-एक करके जोड़ेंगे।"
            )

        self.last_intent = "chat"
        return f"समझ गया ओम: '{q}'। स्क्रिप्ट देनी हो तो दो, या बोलो कि एनीमेशन बनाना है।"


class RedxAndroidBridge:
    def __init__(self, root_ui):
        self.root = root_ui
        self.mind = RedxMind()
        self._tts = None
        self._tts_ready = False
        self._tts_listener = None
        self._req_media = 7788
        self._req_voice = 7789

        if HAS_ANDROID:
            try:
                activity.bind(on_activity_result=self._on_activity_result)
            except Exception:
                pass
            self._request_needed_permissions()
            self._init_tts()

    def _request_needed_permissions(self):
        try:
            request_permissions([Permission.RECORD_AUDIO])
        except Exception:
            pass

    def _init_tts(self):
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            Locale = autoclass("java.util.Locale")

            def _on_init(ok):
                if ok and self._tts:
                    try:
                        res = self._tts.setLanguage(Locale("hi", "IN"))
                        if res in (
                            TextToSpeech.LANG_MISSING_DATA,
                            TextToSpeech.LANG_NOT_SUPPORTED,
                        ):
                            self._tts.setLanguage(Locale.US)
                        self._tts_ready = True
                    except Exception:
                        self._tts_ready = False

            self._tts_listener = _TtsInitListener(_on_init)
            ctx = PythonActivity.mActivity
            self._tts = TextToSpeech(ctx, self._tts_listener)
        except Exception:
            self._tts_ready = False

    def speak(self, text):
        if not text:
            return
        clean = str(text).strip()
        if not clean:
            return

        if HAS_ANDROID and self._tts and self._tts_ready:
            try:
                TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
                JString = autoclass("java.lang.String")
                self._tts.speak(JString(clean), TextToSpeech.QUEUE_FLUSH, None)
            except Exception:
                pass

    def start_voice_input(self):
        if not HAS_ANDROID:
            return
        try:
            Intent = autoclass("android.content.Intent")
            RecognizerIntent = autoclass("android.speech.RecognizerIntent")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            JString = autoclass("java.lang.String")

            intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            intent.putExtra(
                RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                RecognizerIntent.LANGUAGE_MODEL_FREE_FORM,
            )
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, JString("hi-IN"))
            intent.putExtra(RecognizerIntent.EXTRA_PROMPT, JString("REDX"))

            current_activity = PythonActivity.mActivity
            current_activity.startActivityForResult(intent, self._req_voice)
        except Exception:
            pass

    def pick_media(self):
        if not HAS_ANDROID:
            return
        try:
            Intent = autoclass("android.content.Intent")
            JString = autoclass("java.lang.String")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")

            intent = Intent(Intent.ACTION_GET_CONTENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType("*/*")
            mime_types = [JString("image/*"), JString("video/*")]
            intent.putExtra(Intent.EXTRA_MIME_TYPES, mime_types)

            current_activity = PythonActivity.mActivity
            current_activity.startActivityForResult(intent, self._req_media)
        except Exception:
            try:
                Intent = autoclass("android.content.Intent")
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                fallback = Intent(Intent.ACTION_GET_CONTENT)
                fallback.setType("*/*")
                PythonActivity.mActivity.startActivityForResult(fallback, self._req_media)
            except Exception:
                pass

    def _uri_to_local_copy(self, uri):
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            File = autoclass("java.io.File")
            FileOutputStream = autoclass("java.io.FileOutputStream")

            resolver = PythonActivity.mActivity.getContentResolver()
            mime = (resolver.getType(uri) or "").lower()
            uri_str = (uri.toString() or "").lower()

            ext = ".jpg"
            if "png" in mime or uri_str.endswith(".png"):
                ext = ".png"
            elif "webp" in mime or uri_str.endswith(".webp"):
                ext = ".webp"
            elif "mkv" in mime or uri_str.endswith(".mkv"):
                ext = ".mkv"
            elif "mov" in mime or uri_str.endswith(".mov"):
                ext = ".mov"
            elif "webm" in mime or uri_str.endswith(".webm"):
                ext = ".webm"
            elif "3gp" in mime or uri_str.endswith(".3gp"):
                ext = ".3gp"
            elif "video" in mime or uri_str.endswith((".mp4", ".avi", ".m4v")):
                ext = ".mp4"

            cache_dir = PythonActivity.mActivity.getCacheDir().getAbsolutePath()
            out_path = os.path.join(
                cache_dir, f"redx_media_{int(time.time() * 1000)}{ext}"
            )

            inp = resolver.openInputStream(uri)
            if not inp:
                return None

            class _JavaStreamReader:
                def __init__(self, j_in):
                    self.j_in = j_in
                    self.buf = bytearray(65536)

                def read(self, n=-1):
                    r = self.j_in.read(self.buf)
                    if r <= 0:
                        return b""
                    return bytes(self.buf[:r])

            out = FileOutputStream(File(out_path))
            reader = _JavaStreamReader(inp)

            while True:
                chunk = reader.read()
                if not chunk:
                    break
                out.write(chunk)

            out.flush()
            out.close()
            inp.close()

            if os.path.exists(out_path) and os.path.getsize(out_path) > 0:
                return out_path
        except Exception:
            pass
        return None

    def _on_activity_result(self, request_code, result_code, data):
        if data is None:
            return

        if request_code == self._req_voice:
            try:
                RecognizerIntent = autoclass("android.speech.RecognizerIntent")
                results = data.getStringArrayListExtra(
                    RecognizerIntent.EXTRA_RESULTS
                )
                if results and results.size() > 0:
                    spoken_text = str(results.get(0)).strip()
                    if spoken_text:
                        def _fill_and_send(dt):
                            self.root.input_box.text = spoken_text
                            self.root.on_send(None)

                        Clock.schedule_once(_fill_and_send, 0)
            except Exception:
                pass
            return

        if request_code == self._req_media:
            try:
                uri = data.getData()
                if uri is None:
                    return
                local_path = self._uri_to_local_copy(uri)
                if local_path:
                    Clock.schedule_once(
                        lambda dt, p=local_path: self.root.set_preview(p), 0
                    )
            except Exception:
                pass

    def handle_command(self, text, media_path):
        time.sleep(0.2)
        reply = self.mind.think(text, media_path)
        Clock.schedule_once(
            lambda dt, r=reply: self.root.add_message(r, is_user=False, speak=True),
            0,
        )

