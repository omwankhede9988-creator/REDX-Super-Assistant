from kivy.utils import platform


class RedxAndroidBridge:
    def __init__(self, on_voice_result=None, on_gallery_result=None, on_notice=None):
        self.on_voice_result = on_voice_result
        self.on_gallery_result = on_gallery_result
        self.on_notice = on_notice
        self._tts = None
        self._tts_listener = None
        self._bound = False
        self._voice_req = 9001
        self._gallery_req = 9002

    def _notify(self, text):
        if callable(self.on_notice):
            self.on_notice(text)

    def init_services(self):
        if platform != "android":
            return
        try:
            from android import activity
            from jnius import PythonJavaClass, autoclass, java_method

            if not self._bound:
                activity.bind(on_activity_result=self._on_activity_result)
                self._bound = True

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            Locale = autoclass("java.util.Locale")
            bridge = self

            class TtsListener(PythonJavaClass):
                __javainterfaces__ = ["android/speech/tts/TextToSpeech$OnInitListener"]
                __javacontext__ = "app"

                @java_method("(I)V")
                def onInit(self, status):
                    try:
                        if status == TextToSpeech.SUCCESS and bridge._tts is not None:
                            bridge._tts.setLanguage(Locale("hi", "IN"))
                    except Exception:
                        pass

            self._tts_listener = TtsListener()
            self._tts = TextToSpeech(PythonActivity.mActivity, self._tts_listener)
        except Exception:
            pass

    def speak_hindi(self, text):
        if platform != "android" or not text or self._tts is None:
            return
        try:
            from jnius import autoclass

            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            self._tts.speak(str(text), TextToSpeech.QUEUE_FLUSH, None)
        except Exception:
            pass

    def open_gallery(self, req_code=9002):
        self._gallery_req = req_code
        if platform != "android":
            self._notify("गैलरी फ़ोन पर खुलेगी।")
            return
        try:
            from jnius import autoclass

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")

            intent = Intent(Intent.ACTION_PICK)
            intent.setType("image/*")
            PythonActivity.mActivity.startActivityForResult(intent, self._gallery_req)
        except Exception:
            self._notify("गैलरी खोलने में दिक्कत आई है।")

    def start_voice(self, req_code=9001):
        self._voice_req = req_code
        if platform != "android":
            self._notify("माइक फ़ोन पर चलेगा।")
            return
        try:
            from android.permissions import Permission, check_permission, request_permissions
            from jnius import autoclass

            if not check_permission(Permission.RECORD_AUDIO):
                request_permissions([Permission.RECORD_AUDIO])
                self._notify("पहले माइक की अनुमति दें।")
                return

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")
            RecognizerIntent = autoclass("android.speech.RecognizerIntent")

            intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            intent.putExtra(
                RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                RecognizerIntent.LANGUAGE_MODEL_FREE_FORM,
            )
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "hi-IN")
            PythonActivity.mActivity.startActivityForResult(intent, self._voice_req)
        except Exception:
            self._notify("माइक खुल नहीं पाया है।")

    def _on_activity_result(self, request_code, result_code, intent):
        if platform != "android":
            return
        try:
            from jnius import autoclass

            Activity = autoclass("android.app.Activity")
            RecognizerIntent = autoclass("android.speech.RecognizerIntent")

            if request_code == self._voice_req:
                if result_code == Activity.RESULT_OK and intent is not None:
                    matches = intent.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
                    if matches is not None and matches.size() > 0:
                        heard = matches.get(0)
                        if callable(self.on_voice_result):
                            self.on_voice_result(heard)

            elif request_code == self._gallery_req:
                if result_code == Activity.RESULT_OK and intent is not None:
                    uri = intent.getData()
                    if uri is not None and callable(self.on_gallery_result):
                        self.on_gallery_result(uri.toString())
        except Exception:
            self._notify("आवाज़ या फ़ाइल पढ़ने में दिक्कत आई है।")

