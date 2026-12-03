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


class RedxSmartMind:
    def __init__(self):
        self.scripts = []
        self.photos = []
        self.videos = []
        self.scenes = []
        self.edit_tasks = []
        self.thumbnail_ideas = []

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

    def _build_scenes_from_script(self, script_text):
        parts = [
            p.strip()
            for p in re.split(r"[।\n]+", script_text or "")
            if p.strip()
        ]
        if not parts:
            parts = [script_text.strip()]
        created = []
        for idx, line in enumerate(parts[:8], start=1):
            scene = {"scene_no": idx, "line": line}
            self.scenes.append(scene)
            created.append(scene)
        return created

    def _is_casual_question(self, q_low):
        casual = (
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
            "हेलो",
            "हाय",
            "नमस्ते",
            "शुक्रिया",
            "धन्यवाद",
        )
        return any(c in q_low for c in casual)

    def _is_script_input(self, text, q_low):
        if self._is_casual_question(q_low):
            return False
        if any(
            k in q_low
            for k in (
                "एनीमेशन बनाना",
                "एनीमेशन बनाओ",
                "एनिमेशन बनाना",
                "एनिमेशन बनाओ",
                "एडिटिंग",
                "एडिट करना",
                "वॉइस",
                "आवाज डाल",
                "थंबनेल",
                "स्टेटस",
                "सच बताओ",
            )
        ):
            return False

        markers = (
            "किल्लू",
            "सीन",
            "डायलॉग",
            "स्क्रिप्ट",
            "कहानी",
            "स्टोरी",
            "बोला",
            "बोली",
            "बोलता",
            "बोलती",
            "कहा",
            "चिल्लाया",
            "रोया",
            "हँसा",
        )
        words = (text or "").split()
        if any(m in q_low for m in markers) and len(words) >= 4:
            return True
        if (":" in (text or "") or "—" in (text or "")) and len(words) >= 5:
            return True
        if len(words) >= 10:
            return True
        return False

    def _handle_media_list(self, q, media_list):
        added_photos = []
        added_videos = []
        for p in media_list:
            fname = os.path.basename(p)
            ext = os.path.splitext(fname)[1].lower()
            is_vid = ext in (".mp4", ".mkv", ".mov", ".avi", ".webm", ".3gp", ".m4v")
            if is_vid:
                self.videos.append(p)
                added_videos.append(p)
                self.edit_tasks.append({"video": fname, "note": q or "एडिटिंग क्यू"})
            else:
                self.photos.append(p)
                added_photos.append(p)
                self.thumbnail_ideas.append({"photo": fname, "note": q or "विज़ुअल संदर्भ"})

        v_cnt = len(added_videos)
        p_cnt = len(added_photos)
        total = v_cnt + p_cnt

        if total == 1:
            p = media_list[0]
            fname = os.path.basename(p)
            sz = self._file_size_label(p)
            if v_cnt == 1:
                return (
                    f"वीडियो '{fname}'{sz} बड़े फ़्रेम में आ गया है और सुरक्षित है। "
                    "एडिटिंग, एनीमेशन और वॉइस के फ़ीचर आगे एक-एक करके जोड़ेंगे।"
                )
            return (
                f"फ़ोटो '{fname}'{sz} आ गई है। "
                "इसे विज़ुअल/थंबनेल संदर्भ में रख लिया है; आगे के फ़ीचर एक-एक करके जोड़ेंगे।"
            )

        return (
            f"कुल {total} मीडिया फ़ाइलें ({p_cnt} फ़ोटो, {v_cnt} वीडियो) सुरक्षित आ गई हैं। "
            "सब बड़े फ़्रेम में दर्ज हैं; आगे के फ़ीचर एक-एक करके जोड़ेंगे।"
        )

    def think(self, text, media_paths=None):
        q = (text or "").strip()
        ql = q.lower()
        media_list = list(media_paths) if media_paths else []

        if media_list:
            return self._handle_media_list(q, media_list)

        if not q:
            return "बोलो ओम, मैं सुन रहा हूँ।"

        if any(w in ql for w in ("अभी कितने बजे", "कितने बजे", "टाइम क्या", "समय क्या")):
            return f"अभी का समय {time.strftime('%I:%M %p')} है ओम।"

        if any(w in ql for w in ("कैसे हो", "क्या हाल", "ठीक हो")):
            return "मैं बिल्कुल तैयार हूँ ओम। बोलो, क्या करना है?"

        if any(w in ql for w in ("कौन हो", "क्या हो", "redx", "redux", "तुम्हारा नाम")):
            return "मैं REDX हूँ ओम—तुम्हारा वफ़ादार असिस्टेंट।"

        if any(w in ql for w in ("इंसान", "गद्दार", "मतलब", "दर्द", "दुख", "अकेला", "भरोसा")):
            return (
                "मैं समझता हूँ ओम कि जब भरोसा टूटता है तो दिल भारी होता है। "
                "मैं तुम्हारे साथ हूँ—पूरी वफ़ादारी से।"
            )

        if any(w in ql for w in ("क्या क्या है", "क्या बना है", "सच बताओ", "स्टेटस")):
            return (
                f"सीधी स्थिति ओम: {len(self.scripts)} स्क्रिप्ट, {len(self.scenes)} सीन, "
                f"{len(self.photos)} फ़ोटो और {len(self.videos)} वीडियो दर्ज हैं। "
                "बेस तैयार है; एनीमेशन, एडिटिंग, थंबनेल और वॉइस/कपड़े लॉक आगे एक-एक करके जोड़ेंगे।"
            )

        if any(
            w in ql
            for w in (
                "एनीमेशन बनाना",
                "एनीमेशन बनाओ",
                "इसका एनीमेशन",
                "एनिमेशन बनाना",
                "एनिमेशन बनाओ",
                "एनीमेशन",
            )
        ):
            if self.scripts:
                scenes = self._build_scenes_from_script(self.scripts[-1])
                return (
                    f"समझ गया ओम—पिछली स्क्रिप्ट से {len(scenes)} सीन तैयार कर लिए हैं। "
                    "असली एनीमेशन रेंडर इंजन आगे के चरण में जोड़ेंगे।"
                )
            return "समझ गया ओम—एनीमेशन बनाना है। स्क्रिप्ट दोगे तो मैं उसके सीन बाँट लूँगा।"

        if any(w in ql for w in ("एडिटिंग", "एडिट करना", "एडिट कर")):
            return (
                f"समझ गया ओम—एडिटिंग के लिए {len(self.videos)} वीडियो दर्ज हैं। "
                "प्रोफ़ेशनल कट/लेयर एडिटिंग इंजन आगे के चरण में जोड़ेंगे।"
            )

        if any(w in ql for w in ("वॉइस", "आवाज", "कैरेक्टर", "कपड़े")):
            return (
                "समझ गया ओम—कैरेक्टर की आवाज़ और कपड़े लॉक का नियम नोट है। "
                "आवाज़ बंद करने का स्टॉप बटन भी लगा दिया है; कैरेक्टर वॉइस/कपड़े लॉक आगे जोड़ेंगे।"
            )

        if any(w in ql for w in ("थंबनेल", "thumbnail")):
            return (
                f"समझ गया ओम—थंबनेल के लिए {len(self.photos)} फ़ोटो संदर्भ दर्ज हैं। "
                "थंबनेल मॉड्यूल आगे के चरण में जोड़ेंगे।"
            )

        if self._is_script_input(q, ql):
            self.scripts.append(q)
            scenes = self._build_scenes_from_script(q)
            return (
                f"स्क्रिप्ट #{len(self.scripts)} दर्ज कर ली है और {len(scenes)} सीन बना लिए हैं। "
                "आगे की लाइनें देनी हों तो दो।"
            )

        return f"समझ गया ओम: '{q}'।"


class RedxAndroidBridge:
    def __init__(self, root_ui):
        self.root = root_ui
        self.mind = RedxSmartMind()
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

    def _configure_natural_voice(self):
        TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
        Locale = autoclass("java.util.Locale")

        for loc in (Locale("hi", "IN"), Locale("en", "IN"), Locale.US):
            try:
                avail = self._tts.isLanguageAvailable(loc)
                if avail in (
                    TextToSpeech.LANG_AVAILABLE,
                    TextToSpeech.LANG_COUNTRY_AVAILABLE,
                    TextToSpeech.LANG_COUNTRY_VAR_AVAILABLE,
                ):
                    self._tts.setLanguage(loc)
                    break
            except Exception:
                continue

        try:
            voices = self._tts.getVoices()
            if voices is not None:
                best_voice = None
                for v in voices.toArray():
                    try:
                        v_loc = v.getLocale()
                        lang_str = (v_loc.getLanguage() or "").lower() if v_loc else ""
                        is_net = bool(v.isNetworkConnectionRequired())
                        if lang_str == "hi":
                            best_voice = v
                            if not is_net:
                                break
                    except Exception:
                        continue
                if best_voice is not None:
                    self._tts.setVoice(best_voice)
        except Exception:
            pass

        try:
            self._tts.setPitch(1.0)
            self._tts.setSpeechRate(0.96)
        except Exception:
            pass

    def _init_tts(self):
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")

            def _on_init(ok):
                if ok and self._tts:
                    try:
                        self._configure_natural_voice()
                        self._tts_ready = True
                    except Exception:
                        self._tts_ready = False

            self._tts_listener = _TtsInitListener(_on_init)
            ctx = PythonActivity.mActivity
            try:
                self._tts = TextToSpeech(ctx, self._tts_listener, "com.google.android.tts")
            except Exception:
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
                self._tts.speak(JString(clean), TextToSpeech.QUEUE_FLUSH, None, "redx_utt")
            except Exception:
                try:
                    TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
                    JString = autoclass("java.lang.String")
                    self._tts.speak(JString(clean), TextToSpeech.QUEUE_FLUSH, None)
                except Exception:
                    pass

    def stop_speaking(self):
        if HAS_ANDROID and self._tts:
            try:
                self._tts.stop()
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
            intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, True)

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

    def _uri_to_local_copy(self, uri, idx=0):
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
                cache_dir, f"redx_media_{int(time.time() * 1000)}_{idx}{ext}"
            )

            inp = resolver.openInputStream(uri)
            if not inp:
                return None

            buf_size = 262144
            buf = bytearray(buf_size)
            out = FileOutputStream(File(out_path))

            while True:
                r = inp.read(buf)
                if r <= 0:
                    break
                out.write(buf, 0, r)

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
                uris = []
                clip = data.getClipData()
                if clip is not None and clip.getItemCount() > 0:
                    for i in range(clip.getItemCount()):
                        u = clip.getItemAt(i).getUri()
                        if u is not None:
                            uris.append(u)
                else:
                    u = data.getData()
                    if u is not None:
                        uris.append(u)

                copied = []
                for idx, uri in enumerate(uris):
                    lp = self._uri_to_local_copy(uri, idx=idx)
                    if lp:
                        copied.append(lp)

                if copied:
                    Clock.schedule_once(
                        lambda dt, paths=copied: self.root.set_multi_preview(paths), 0
                    )
            except Exception:
                pass

    def handle_command(self, text, media_paths):
        time.sleep(0.05)
        reply = self.mind.think(text, media_paths)
        Clock.schedule_once(
            lambda dt, r=reply: self.root.add_message(r, is_user=False, speak=True),
            0,
        )

