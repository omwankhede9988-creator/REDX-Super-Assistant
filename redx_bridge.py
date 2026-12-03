import os
import shutil
import time
from kivy.clock import Clock

try:
    from jnius import autoclass, PythonJavaClass, java_method
    from android import activity
    from android.permissions import Permission, request_permissions

    HAS_ANDROID = True
except Exception:
    HAS_ANDROID = False


VIDEO_EXTS = (".mp4", ".mkv", ".mov", ".avi", ".webm", ".3gp", ".m4v")


def _is_video(path_or_mime):
    s = (path_or_mime or "").lower()
    return s.startswith("video/") or s.endswith(VIDEO_EXTS)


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


class RedxAndroidBridge:
    def __init__(self, root_ui):
        self.root = root_ui
        self._tts = None
        self._tts_ready = False
        self._tts_listener = None
        self._req_media = 7788
        self._req_voice = 7789

        self.received_photos = []
        self.received_videos = []
        self.script_lines = []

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
        """फोटो और वीडियो (छोटे या 1-2 घंटे के बड़े वीडियो) दोनों चुनने के लिए गैलरी/फ़ाइल पिकर खोलता है"""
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
                fallback.setType("video/*")
                PythonActivity.mActivity.startActivityForResult(fallback, self._req_media)
            except Exception:
                pass

    def _uri_to_local_copy(self, uri):
        """बड़े वीडियो (1-2 घंटे) या फ़ोटो को स्ट्रीमिंग से कैश में कॉपी करता है"""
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

            # बफ़र के ज़रिए बिना ज़्यादा RAM लिए कॉपी करें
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

    def _build_truthful_reply(self, text, media_path):
        q = (text or "").strip()
        ql = q.lower()

        if media_path:
            is_vid = _is_video(media_path)
            size_mb = 0.0
            try:
                size_mb = os.path.getsize(media_path) / (1024.0 * 1024.0)
            except Exception:
                pass
            size_str = f" ({size_mb:.1f} MB)" if size_mb > 0 else ""

            if is_vid:
                self.received_videos.append(media_path)
                if q:
                    return (
                        f"वीडियो मिल गया{size_str} और तुम्हारी बात '{q}' भी दर्ज है। "
                        "सच यह है कि अभी इसमें असली वीडियो कट, डबिंग या BGM जोड़ने का इंजन नहीं डला है—"
                        "अभी सिर्फ़ फ़ाइल सुरक्षित रखी गई है।"
                    )
                return (
                    f"वीडियो मिल गया{size_str}। सच बताऊँ तो अभी इसमें वीडियो एडिट करने या "
                    "आवाज़/BGM डालने वाला फ़ीचर नहीं जुड़ा है, बस वीडियो फ़ाइल यहाँ आ गई है।"
                )
            else:
                self.received_photos.append(media_path)
                if q:
                    return (
                        f"अभी तक सिर्फ़ फोटो मिली है और तुम्हारी बात '{q}' दर्ज हुई है। "
                        "वीडियो या एनीमेशन का काम अभी मेरे अंदर नहीं डला है।"
                    )
                return (
                    "अरे, अभी तक तुमने फोटो ही भेजी है। मेरे अंदर वीडियो या एनीमेशन बनाने के "
                    "असली फ़ीचर अभी डाले ही नहीं गए हैं, सिर्फ़ फोटो यहाँ आई है।"
                )

        if not q:
            return "कुछ बोला या लिखा नहीं गया। एनीमेशन के लिए अपनी कहानी या सीन बताओ।"

        # झूठ/अधूरे दावे पर सच्चाई
        if any(w in ql for w in ("झूठ", "नहीं डाले", "नहीं डाला", "फोटो ही", "क्या क्या है")):
            p_count = len(self.received_photos)
            v_count = len(self.received_videos)
            s_count = len(self.script_lines)
            return (
                f"सीधी और सच्ची बात: अभी मेरे पास {p_count} फोटो, {v_count} वीडियो और "
                f"{s_count} स्क्रिप्ट लाइनें आई हैं। असली वीडियो एडिटिंग, वॉयस डबिंग और "
                "एनीमेशन जनरेशन के मॉड्यूल अभी डाले ही नहीं गए हैं।"
            )

        # एनीमेशन पर फोकस
        if any(w in ql for w in ("एनीमेशन", "animation", "किल्लू", "कहानी", "सीन", "स्क्रिप्ट")):
            self.script_lines.append(q)
            return (
                f"एनीमेशन के लिए यह लाइन नोट कर ली है: '{q}'। "
                "साफ़ बात यह है कि अभी एनीमेशन वीडियो अपने आप बनाने का इंजन नहीं जुड़ा है—"
                "अभी हम कहानी/सीन की सामग्री तैयार कर रहे हैं। अगली लाइन या सीन बताओ।"
            )

        if any(w in ql for w in ("वीडियो", "video", "घंटे", "डबिंग", "bgm", "एडिट")):
            v_count = len(self.received_videos)
            return (
                f"अभी तक {v_count} वीडियो मिला है। सच्ची बात यह है कि 1–2 घंटे या किसी भी वीडियो को "
                "काटने, डब करने या BGM मिक्स करने का कोड अभी इसमें नहीं डला है।"
            )

        if any(w in ql for w in ("कैसे हो", "क्या हाल", "ठीक हो")):
            return "ठीक हूँ ओम। बिना किसी दिखावे के—अभी फ़ोटो/वीडियो लेना और बात करना चल रहा है, एनीमेशन इंजन जुड़ना बाकी है।"

        return (
            f"तुम्हारी बात '{q}' सुन ली ओम। अभी जो चीज़ मेरे अंदर है वही करूँगा—झूठा वादा नहीं। "
            "एनीमेशन या सीन के बारे में आगे क्या जोड़ना है?"
        )

    def handle_command(self, text, media_path):
        time.sleep(0.25)
        reply = self._build_truthful_reply(text, media_path)
        Clock.schedule_once(
            lambda dt, r=reply: self.root.add_message(r, is_user=False, speak=True),
            0,
        )

