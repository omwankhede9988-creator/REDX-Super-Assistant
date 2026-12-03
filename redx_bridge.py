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


class RedxAndroidBridge:
    def __init__(self, root_ui):
        self.root = root_ui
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
            MediaStoreImages = autoclass("android.provider.MediaStore$Images$Media")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")

            intent = Intent(Intent.ACTION_PICK, MediaStoreImages.EXTERNAL_CONTENT_URI)
            intent.setType("image/*")

            current_activity = PythonActivity.mActivity
            current_activity.startActivityForResult(intent, self._req_media)
        except Exception:
            try:
                Intent = autoclass("android.content.Intent")
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                fallback = Intent(Intent.ACTION_GET_CONTENT)
                fallback.setType("image/*")
                PythonActivity.mActivity.startActivityForResult(fallback, self._req_media)
            except Exception:
                pass

    def _uri_to_local_copy(self, uri):
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            File = autoclass("java.io.File")
            FileOutputStream = autoclass("java.io.FileOutputStream")

            resolver = PythonActivity.mActivity.getContentResolver()
            mime = resolver.getType(uri) or ""

            ext = ".jpg"
            if "png" in mime:
                ext = ".png"
            elif "webp" in mime:
                ext = ".webp"
            elif "mp4" in mime:
                ext = ".mp4"
            elif "video" in mime:
                ext = ".mp4"

            cache_dir = PythonActivity.mActivity.getCacheDir().getAbsolutePath()
            out_path = os.path.join(
                cache_dir, f"redx_picked_{int(time.time() * 1000)}{ext}"
            )

            inp = resolver.openInputStream(uri)
            if not inp:
                return None

            out = FileOutputStream(File(out_path))
            buf = bytearray(8192)
            while True:
                n = inp.read(buf)
                if n <= 0:
                    break
                out.write(buf, 0, n)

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

    def _build_smart_reply(self, text, media_path):
        q = (text or "").strip().lower()

        if media_path:
            if q:
                return f"फोटो अटैच हो गई है और '{text}' नोट कर लिया है। यह फोटो एडिटिंग और सीन पाइपलाइन के लिए तैयार है।"
            return "फोटो अटैच हो गई है। इसे एडिटिंग और सीन के लिए तैयार कर लिया गया है।"

        if not q:
            return "माइक ऑन करें या अपनी स्क्रिप्ट/कमांड लिखें।"

        if any(w in q for w in ("किल्लू", "कहानी", "स्टोरी", "स्क्रिप्ट", "एनीमेशन", "animation")):
            return "किल्लू और कहानी/एनीमेशन मोड तैयार है। स्क्रिप्ट के हिसाब से कैरेक्टर सीन और वॉइस लेयर जोड़ी जा रही है।"

        if any(w in q for w in ("वीडियो", "video", "एडिट", "edit", "डबिंग", "आवाज़", "bgm", "गाना")):
            return "वीडियो एडिटिंग, वॉयस डबिंग और BGM मॉड्यूल के लिए इनपुट तैयार रखा गया है।"

        if any(w in q for w in ("कैसे हो", "क्या हाल", "ठीक हो")):
            return "एकदम फिट हूँ ओम। तुम्हारे वीडियो और एनीमेशन काम के लिए तैयार हूँ।"

        if any(w in q for w in ("कौन हो", "क्या हो", "redx", "gemini")):
            return "मैं REDX हूँ—तुम्हारी स्क्रिप्ट, आवाज़, फोटो और वीडियो एडिटिंग के लिए बना असिस्टेंट।"

        return f"'{text}' पर काम नोट कर लिया गया है। स्क्रिप्ट, वीडियो या फोटो के साथ सीधे कमांड देते जाओ।"

    def handle_command(self, text, media_path):
        time.sleep(0.3)
        reply = self._build_smart_reply(text, media_path)
        Clock.schedule_once(
            lambda dt, r=reply: self.root.add_message(r, is_user=False, speak=True),
            0,
        )

