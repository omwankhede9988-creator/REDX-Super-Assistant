import os
import time
import traceback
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
                self._tts.speak(clean, TextToSpeech.QUEUE_FLUSH, None, "redx_utt")
            except Exception as e:
                Clock.schedule_once(
                    lambda dt, err=str(e): self.root.add_message(
                        f"TTS बोलने में दिक्कत: {err}", is_user=False, speak=False
                    ),
                    0,
                )

    def start_voice_input(self):
        if not HAS_ANDROID:
            Clock.schedule_once(
                lambda dt: self.root.add_message(
                    "माइक सिर्फ Android पर काम करेगा।", is_user=False, speak=False
                ),
                0,
            )
            return

        try:
            Intent = autoclass("android.content.Intent")
            RecognizerIntent = autoclass("android.speech.RecognizerIntent")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")

            intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            intent.putExtra(
                RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                RecognizerIntent.LANGUAGE_MODEL_FREE_FORM,
            )
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "hi-IN")
            intent.putExtra(RecognizerIntent.EXTRA_PROMPT, "REDX से बोलिए...")

            current_activity = PythonActivity.mActivity
            current_activity.startActivityForResult(intent, self._req_voice)
        except Exception:
            err = f"माइक खोलने में त्रुटि:\n{traceback.format_exc()}"
            Clock.schedule_once(
                lambda dt: self.root.add_message(err, is_user=False, speak=False), 0
            )

    def pick_media(self):
        """सीधा गैलरी / फोटो पिकर खोलता है"""
        if not HAS_ANDROID:
            Clock.schedule_once(
                lambda dt: self.root.add_message(
                    "गैलरी सिर्फ Android पर काम करेगी।", is_user=False, speak=False
                ),
                0,
            )
            return

        try:
            Intent = autoclass("android.content.Intent")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")

            intent = Intent(Intent.ACTION_GET_CONTENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType("image/*")

            current_activity = PythonActivity.mActivity
            chooser = Intent.createChooser(intent, "फोटो चुनें")
            current_activity.startActivityForResult(chooser, self._req_media)
        except Exception:
            err = f"गैलरी खोलने में त्रुटि:\n{traceback.format_exc()}"
            Clock.schedule_once(
                lambda dt: self.root.add_message(err, is_user=False, speak=False), 0
            )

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
                err = f"आवाज़ समझने में त्रुटि:\n{traceback.format_exc()}"
                Clock.schedule_once(
                    lambda dt: self.root.add_message(err, is_user=False, speak=False), 0
                )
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
                else:
                    Clock.schedule_once(
                        lambda dt: self.root.add_message(
                            "फ़ाइल कॉपी नहीं हो सकी। दूसरी फोटो चुनें।",
                            is_user=False,
                            speak=True,
                        ),
                        0,
                    )
            except Exception:
                err = f"मीडिया लाने में त्रुटि:\n{traceback.format_exc()}"
                Clock.schedule_once(
                    lambda dt: self.root.add_message(err, is_user=False, speak=False), 0
                )

    def _build_answer(self, text, media_path):
        q = (text or "").strip().lower()

        if media_path:
            fname = os.path.basename(media_path)
            if q:
                return f"फोटो {fname} मिल गई है। आपके सवाल '{text}' पर नोट कर लिया गया है।"
            return f"फोटो {fname} मिल गई है और प्रीव्यू में सेट हो गई है।"

        if not q:
            return "बताइए ओम, मैं आपकी क्या मदद करूँ?"

        if any(k in q for k in ("कौन हो", "क्या हो", "redx क्या", "नाम क्या")):
            return "मैं REDX हूँ, आपका असिस्टेंट। अभी आवाज़, फोटो और सवालों के जवाब के लिए तैयार हूँ।"
        if any(k in q for k in ("क्या कर सकते", "फीचर", "काम")):
            return "अभी मैं आपकी बात सुन सकता हूँ, सवालों का जवाब बोलकर दे सकता हूँ और गैलरी से फोटो ला सकता हूँ। आगे एनीमेशन और एडिटिंग जोड़ेंगे।"
        if any(k in q for k in ("नमस्ते", "हेलो", "hi", "hello")):
            return "नमस्ते ओम! बताइए, आज क्या सवाल है या क्या काम करना है?"

        return f"आपके सवाल '{text}' का जवाब है: मैंने आपकी बात समझ ली है। कोई और सवाल पूछना हो तो बताइए।"

    def handle_command(self, text, media_path):
        time.sleep(0.5)
        reply = self._build_answer(text, media_path)
        Clock.schedule_once(
            lambda dt, r=reply: self.root.add_message(r, is_user=False, speak=True),
            0,
        )

