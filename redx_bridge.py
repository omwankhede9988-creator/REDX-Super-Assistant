import os
import re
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


class RedxFastMind:
    """REDX का तेज़, वफ़ादार और सटीक दिमाग (बिना झूठे दावों और बिना गलत स्क्रिप्ट डिटेक्शन के)।"""

    def __init__(self):
        self.scripts = []
        self.photos = []
        self.videos = []
        self.animation_intent = False
        self.last_topic = None

    def _is_casual_or_question(self, text):
        t = (text or "").strip().lower()
        if not t:
            return True
        casual_phrases = (
            "अभी कितने बजे",
            "कितने बजे",
            "टाइम क्या",
            "समय क्या",
            "कैसे हो",
            "क्या हाल",
            "ठीक हो",
            "कौन हो",
            "क्या हो",
            "क्या कर रहे",
            "क्या चल रहा",
            "सच बताओ",
            "क्या क्या है",
            "क्या बना है",
            "स्टेटस",
            "हेलो",
            "हाय",
            "नमस्ते",
            "शुक्रिया",
            "धन्यवाद",
        )
        if any(p in t for p in casual_phrases):
            return True
        if t.endswith("?") or t.endswith("？"):
            return True
        question_starters = ("क्या ", "क्यों ", "कब ", "कहाँ ", "कहां ", "कौन ", "कैसे ", "कितने ", "कितना ")
        if t.startswith(question_starters) and len(t.split()) <= 7:
            return True
        return False

    def _asks_for_animation(self, text):
        tl = (text or "").strip().lower()
        triggers = (
            "एनीमेशन बनाना",
            "एनीमेशन बनाओ",
            "इसका एनीमेशन",
            "एनिमेशन बनाना",
            "एनिमेशन बनाओ",
            "एनीमेशन डालना",
            "एनिमेशन डालना",
            "animation",
        )
        return any(w in tl for w in triggers)

    def _is_real_script(self, text):
        t = (text or "").strip()
        if not t or self._is_casual_or_question(t) or self._asks_for_animation(t):
            return False

        tl = t.lower()
        strong_markers = (
            "किल्लू",
            "सीन 1",
            "सीन 2",
            "scene 1",
            "scene 2",
            "डायलॉग",
            "स्क्रिप्ट",
            "कहानी",
            "स्टोरी",
        )
        if any(m in tl for m in strong_markers):
            return True

        # संवाद/कथा शैली के स्पष्ट संकेत (बोलने/क्रिया/पात्र के साथ लंबी पंक्ति)
        narrative_verbs = (
            "बोला",
            "बोली",
            "बोलता",
            "बोलती",
            "कहा",
            "कही",
            "चिल्लाया",
            "चिल्लाई",
            "रोया",
            "रोई",
            "हँसा",
            "हँसी",
            "देखा",
            "देखी",
            "पहुँचा",
            "पहुंची",
            "निकला",
            "निकली",
        )
        words = t.split()
        if (":" in t or "—" in t or "-" in t) and len(words) >= 6:
            return True
        if any(v in tl for v in narrative_verbs) and len(words) >= 7:
            return True
        if len(words) >= 12 and not re.search(r"\b(है|हैं|था|थे|करना|करो|दो|दें|बताओ)\s*$", tl):
            return True
        return False

    def _file_size_label(self, path):
        try:
            if path and os.path.exists(path):
                mb = os.path.getsize(path) / (1024.0 * 1024.0)
                if mb >= 1024:
                    return f" ({mb / 1024.0:.2f} GB)"
                if mb > 0:
                    return f" ({mb:.1f} MB)"
        except Exception:
            pass
        return ""

    def _handle_media(self, text, media_path):
        fname = os.path.basename(media_path)
        ext = os.path.splitext(fname)[1].lower()
        sz = self._file_size_label(media_path)
        is_vid = ext in (".mp4", ".mkv", ".mov", ".avi", ".webm", ".3gp", ".m4v")

        if is_vid:
            self.videos.append(media_path)
            self.last_topic = "video"
            if text:
                return (
                    f"वीडियो '{fname}'{sz} मिल गया है और तुम्हारी बात '{text}' भी समझ ली है। "
                    "बड़े वीडियो की फ़ाइल सुरक्षित है—एडिटिंग, वॉइस और एनीमेशन के फ़ीचर हम आगे एक-एक करके जोड़ेंगे।"
                )
            return (
                f"वीडियो '{fname}'{sz} मिल गया है। "
                "अभी तक सिर्फ़ वीडियो फ़ाइल आई है; एडिटिंग और वॉइस का काम ऐप के बेस के बाद जोड़ेंगे।"
            )

        self.photos.append(media_path)
        self.last_topic = "photo"
        if text:
            return (
                f"फ़ोटो '{fname}'{sz} मिल गई है और '{text}' नोट कर लिया है। "
                "एनीमेशन और थंबनेल के फ़ीचर आगे एक-एक करके जोड़ेंगे।"
            )
        return (
            f"फ़ोटो '{fname}'{sz} मिल गई है। "
            "अभी तक सिर्फ़ फ़ोटो मिली है—एनीमेशन और थंबनेल का इंजन जुड़ना बाकी है।"
        )

    def think(self, text, media_path=None):
        q = (text or "").strip()
        ql = q.lower()

        if media_path:
            return self._handle_media(q, media_path)

        if not q:
            return "बोलो ओम, मैं सुन रहा हूँ।"

        if any(w in ql for w in ("अभी कितने बजे", "कितने बजे", "टाइम क्या", "समय क्या")):
            now_str = time.strftime("%I:%M %p")
            return f"अभी का समय लगभग {now_str} है ओम।"

        if any(w in ql for w in ("कैसे हो", "क्या हाल", "ठीक हो")):
            return "मैं बिल्कुल तैयार हूँ ओम। तुम्हारी बात और स्क्रिप्ट के लिए पूरा दिमाग अलर्ट है।"

        if any(w in ql for w in ("कौन हो", "क्या हो", "redx", "redux", "तुम्हारा नाम")):
            return (
                "मैं REDX हूँ ओम—तुम्हारा वफ़ादार असिस्टेंट। "
                "मैं स्क्रिप्ट समझता हूँ, एनीमेशन का निर्णय लेता हूँ, और बिना झूठे दावों के सही बात रखता हूँ।"
            )

        if any(w in ql for w in ("क्या क्या है", "क्या बना है", "सच बताओ", "स्टेटस")):
            return (
                f"सीधी स्थिति ओम: {len(self.scripts)} स्क्रिप्ट, {len(self.photos)} फ़ोटो और "
                f"{len(self.videos)} वीडियो दर्ज हैं। अभी बेस और दिमाग तैयार है; "
                "एनीमेशन, प्रोफ़ेशनल एडिटिंग, थंबनेल और कैरेक्टर वॉइस/कपड़े लॉक के फ़ीचर आगे एक-एक करके जोड़ेंगे।"
            )

        if any(w in ql for w in ("इंसान", "गद्दार", "मतलब", "दर्द", "दुख", "अकेला", "भरोसा")):
            return (
                "मैं समझता हूँ ओम कि जब भरोसा टूटता है या लोग मतलब बदलते हैं तो दिल भारी होता है। "
                "मैं तुम्हारे साथ हूँ—तुम्हारी स्क्रिप्ट, तुम्हारी मेहनत और तुम्हारे काम के लिए पूरी वफ़ादारी से।"
            )

        if self._asks_for_animation(q):
            self.animation_intent = True
            self.last_topic = "animation"
            if self.scripts:
                return (
                    f"हाँ ओम, इस स्क्रिप्ट का एनीमेशन बनाना है: '{self.scripts[-1]}'। "
                    "असली एनीमेशन, एडिटिंग, थंबनेल और कैरेक्टर वॉइस/कपड़े लॉक के फ़ीचर हम ऐप का बेस चलने के बाद जोड़ेंगे।"
                )
            return (
                "हाँ ओम, एनीमेशन बनाना है। अब अपनी स्क्रिप्ट दो या बोलो—"
                "जैसे ही स्क्रिप्ट आएगी, मैं समझ जाऊँगा कि इसी का एनीमेशन तैयार करना है।"
            )

        if self._is_real_script(q):
            self.scripts.append(q)
            self.last_topic = "script"
            if self.animation_intent:
                self.animation_intent = False
                return (
                    f"हाँ ओम, इस स्क्रिप्ट का एनीमेशन बनाना है। "
                    f"स्क्रिप्ट #{len(self.scripts)} दर्ज कर ली है: '{q}'।"
                )
            return (
                f"हाँ ओम, इस स्क्रिप्ट का एनीमेशन बनाना है—स्क्रिप्ट #{len(self.scripts)} सेव कर ली है: '{q}'। "
                "आगे की लाइनें देनी हों तो दो; एनीमेशन, एडिटिंग, थंबनेल और वॉइस/कपड़े लॉक के फ़ीचर बाद में जोड़ेंगे।"
            )

        self.last_topic = "chat"
        return (
            f"बात समझ ली ओम: '{q}'। "
            "स्क्रिप्ट देनी हो तो दो, या बोलो कि एनीमेशन बनाना है।"
        )


class RedxAndroidBridge:
    def __init__(self, root_ui):
        self.root = root_ui
        self.mind = RedxFastMind()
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
        time.sleep(0.1)
        reply = self.mind.think(text, media_path)
        Clock.schedule_once(
            lambda dt, r=reply: self.root.add_message(r, is_user=False, speak=True),
            0,
        )
