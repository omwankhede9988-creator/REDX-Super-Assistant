import os
import traceback
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import platform

Window.clearcolor = (0.01, 0.01, 0.02, 1)

REQ_VOICE = 9001
REQ_GALLERY = 9002


class CrashView(BoxLayout):
    def __init__(self, err_text, **kwargs):
        super().__init__(orientation="vertical", padding=dp(14), spacing=dp(10), **kwargs)
        self.add_widget(
            Label(
                text="REDX Error Log",
                size_hint_y=None,
                height=dp(40),
                bold=True,
                color=(1, 0.4, 0.4, 1),
            )
        )
        box = TextInput(
            text=err_text,
            readonly=True,
            background_color=(0.08, 0.08, 0.10, 1),
            foreground_color=(0.95, 0.95, 0.97, 1),
            font_size="13sp",
        )
        self.add_widget(box)


class ChatRow(BoxLayout):
    def __init__(self, sender, text, is_user=False, **kwargs):
        super().__init__(
            orientation="vertical",
            size_hint_y=None,
            padding=[dp(14), dp(10), dp(14), dp(10)],
            spacing=dp(4),
            **kwargs,
        )
        if is_user:
            with self.canvas.before:
                Color(0.11, 0.12, 0.16, 1)
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(18)])
            self.bind(pos=self._sync_bg, size=self._sync_bg)

        lbl_who = Label(
            text=sender,
            size_hint_y=None,
            height=dp(18),
            halign="left",
            valign="middle",
            bold=True,
            font_size="12sp",
            color=(0.56, 0.74, 1.0, 1) if is_user else (0.65, 0.67, 0.74, 1),
        )
        lbl_who.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))

        lbl_msg = Label(
            text=text,
            size_hint_y=None,
            halign="left",
            valign="top",
            font_size="15sp",
            color=(0.95, 0.96, 0.98, 1),
        )
        lbl_msg.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
        lbl_msg.bind(
            texture_size=lambda inst, val: setattr(inst, "height", max(dp(24), val[1]))
        )

        self.add_widget(lbl_who)
        self.add_widget(lbl_msg)
        self.bind(minimum_height=lambda inst, val: setattr(self, "height", val))

    def _sync_bg(self, *args):
        if hasattr(self, "_bg"):
            self._bg.pos = self.pos
            self._bg.size = self.size


class RedxBlackUI(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=dp(10), spacing=dp(8), **kwargs)
        self.attached_media = None
        self._tts = None
        self._activity_bound = False

        top = BoxLayout(size_hint_y=None, height=dp(42), padding=[dp(6), 0])
        brand = Label(
            text="REDX",
            halign="left",
            valign="middle",
            bold=True,
            font_size="19sp",
            color=(0.96, 0.97, 0.99, 1),
        )
        brand.bind(size=lambda inst, val: setattr(inst, "text_size", val))

        self.status_lbl = Label(
            text="Ready",
            halign="right",
            valign="middle",
            font_size="12sp",
            color=(0.55, 0.85, 0.65, 1),
        )
        self.status_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))

        top.add_widget(brand)
        top.add_widget(self.status_lbl)
        self.add_widget(top)

        self.scroll = ScrollView(do_scroll_x=False)
        self.messages = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(12),
            padding=[0, dp(6), 0, dp(10)],
        )
        self.messages.bind(minimum_height=self.messages.setter("height"))
        self.scroll.add_widget(self.messages)
        self.add_widget(self.scroll)

        pill = BoxLayout(
            size_hint_y=None,
            height=dp(54),
            spacing=dp(6),
            padding=[dp(6), dp(5), dp(6), dp(5)],
        )
        with pill.canvas.before:
            Color(0.09, 0.10, 0.13, 1)
            self._pill_rect = RoundedRectangle(pos=pill.pos, size=pill.size, radius=[dp(27)])
            Color(0.22, 0.24, 0.30, 1)
            self._pill_line = Line(
                rounded_rectangle=(pill.x, pill.y, pill.width, pill.height, dp(27)),
                width=1,
            )
        pill.bind(pos=self._sync_pill, size=self._sync_pill)

        self.plus_btn = Button(
            text="+",
            size_hint=(None, None),
            size=(dp(42), dp(42)),
            bold=True,
            font_size="20sp",
            background_normal="",
            background_color=(0.15, 0.16, 0.21, 1),
            color=(0.95, 0.96, 0.99, 1),
        )
        self.plus_btn.bind(on_press=self.on_plus_press)

        self.input_box = TextInput(
            hint_text="Boliye ya script likhiye...",
            multiline=False,
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            foreground_color=(0.96, 0.97, 0.99, 1),
            hint_text_color=(0.52, 0.55, 0.62, 1),
            cursor_color=(0.56, 0.74, 1.0, 1),
            font_size="15sp",
            padding=[dp(6), dp(11)],
        )
        self.input_box.bind(on_text_validate=self.on_send_press)

        self.mic_btn = Button(
            text="MIC",
            size_hint=(None, None),
            size=(dp(50), dp(42)),
            bold=True,
            background_normal="",
            background_color=(0.24, 0.44, 0.92, 1),
            color=(1, 1, 1, 1),
        )
        self.mic_btn.bind(on_press=self.on_mic_press)

        self.send_btn = Button(
            text="Send",
            size_hint=(None, None),
            size=(dp(52), dp(42)),
            bold=True,
            background_normal="",
            background_color=(0.16, 0.17, 0.22, 1),
            color=(0.92, 0.94, 0.98, 1),
        )
        self.send_btn.bind(on_press=self.on_send_press)

        pill.add_widget(self.plus_btn)
        pill.add_widget(self.input_box)
        pill.add_widget(self.mic_btn)
        pill.add_widget(self.send_btn)
        self.add_widget(pill)

        Clock.schedule_once(lambda dt: self._init_android_hooks(), 0.2)
        self.say(
            "REDX",
            "Main taiyar hoon. Aap kisi bhi bhasha mein bolein ya likhein, main aapko hindi mein bolkar bataunga.",
            speak_text="मैं तैयार हूँ। आप किसी भी भाषा में बोलें या लिखें, मैं आपको हिंदी में बोलकर बताऊँगा।",
            is_user=False,
        )

    def _sync_pill(self, widget, *args):
        self._pill_rect.pos = widget.pos
        self._pill_rect.size = widget.size
        self._pill_line.rounded_rectangle = (
            widget.x,
            widget.y,
            widget.width,
            widget.height,
            dp(27),
        )

    def _init_android_hooks(self):
        if platform != "android":
            return
        try:
            from android import activity
            from jnius import PythonJavaClass, autoclass, java_method

            if not self._activity_bound:
                activity.bind(on_activity_result=self._on_activity_result)
                self._activity_bound = True

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            Locale = autoclass("java.util.Locale")
            ui = self

            class TtsInitListener(PythonJavaClass):
                __javainterfaces__ = ["android/speech/tts/TextToSpeech$OnInitListener"]
                __javacontext__ = "app"

                @java_method("(I)V")
                def onInit(self, status):
                    if status == TextToSpeech.SUCCESS and ui._tts is not None:
                        hi_locale = Locale("hi", "IN")
                        res = ui._tts.setLanguage(hi_locale)
                        if res == TextToSpeech.LANG_MISSING_DATA or res == TextToSpeech.LANG_NOT_SUPPORTED:
                            ui._tts.setLanguage(Locale.forLanguageTag("hi-IN"))

            self._tts_listener = TtsInitListener()
            self._tts = TextToSpeech(PythonActivity.mActivity, self._tts_listener)
        except Exception:
            pass

    def speak_hindi(self, spoken_text):
        if platform != "android" or not spoken_text or self._tts is None:
            return
        try:
            from jnius import autoclass

            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            Bundle = autoclass("android.os.Bundle")
            self._tts.speak(spoken_text, TextToSpeech.QUEUE_FLUSH, Bundle(), "redx_utt")
        except Exception:
            pass

    def _build_hindi_reply(self, user_text):
        clean = user_text.strip()
        if self.attached_media:
            media_name = os.path.basename(self.attached_media) or self.attached_media
            return (
                f"मैंने आपकी बात समझ ली है: \"{clean}\"। "
                f"गैलरी से जुड़ी फ़ाइल {media_name} के साथ हम आगे का काम करेंगे।"
            )
        return (
            f"मैंने आपकी बात समझ ली है: \"{clean}\"। "
            f"हमारा एनीमेशन और जवाब हिंदी में ही चलेगा। आगे बताइए क्या करना है।"
        )

    def say(self, sender, text, is_user=False, speak_text=None):
        self.messages.add_widget(ChatRow(sender=sender, text=text, is_user=is_user))
        Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.05)
        if not is_user and speak_text:
            Clock.schedule_once(lambda dt: self.speak_hindi(speak_text), 0.1)

    def on_plus_press(self, instance):
        if platform != "android":
            self.say("REDX", "Gallery picker Android phone par khulega.", speak_text="गैलरी पिकर फ़ोन पर खुलेगा।")
            return
        try:
            from android.permissions import Permission, check_permission, request_permissions
            from jnius import autoclass

            perms = [
                Permission.READ_EXTERNAL_STORAGE,
                Permission.READ_MEDIA_IMAGES,
                Permission.READ_MEDIA_VIDEO,
            ]
            missing = [p for p in perms if not check_permission(p)]
            if missing:
                request_permissions(missing)

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")

            pick_intent = Intent(Intent.ACTION_PICK)
            pick_intent.setType("*/*")
            mime_types = ["image/*", "video/*"]
            pick_intent.putExtra(Intent.EXTRA_MIME_TYPES, mime_types)

            chooser = Intent.createChooser(pick_intent, "Photo ya Video chunein")
            PythonActivity.mActivity.startActivityForResult(chooser, REQ_GALLERY)
            self.status_lbl.text = "Gallery..."
        except Exception:
            self.status_lbl.text = "Gallery Err"
            self.say(
                "REDX",
                "Gallery kholne mein dikkat aayi:\n" + traceback.format_exc(),
                speak_text="गैलरी खोलने में दिक्कत आई है।",
            )

    def on_send_press(self, instance):
        msg = self.input_box.text.strip()
        if not msg:
            return
        self.input_box.text = ""
        self.process_input(msg)

    def process_input(self, text):
        self.say("Aap", text, is_user=True)
        hindi_reply = self._build_hindi_reply(text)
        self.say("REDX", hindi_reply, is_user=False, speak_text=hindi_reply)

    def _launch_voice_intent(self):
        from jnius import autoclass

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")
        RecognizerIntent = autoclass("android.speech.RecognizerIntent")

        intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
        intent.putExtra(
            RecognizerIntent.EXTRA_LANGUAGE_MODEL,
            RecognizerIntent.LANGUAGE_MODEL_FREE_FORM,
        )
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "hi-IN")
        intent.putExtra(RecognizerIntent.EXTRA_PROMPT, "REDX: Boliye...")
        PythonActivity.mActivity.startActivityForResult(intent, REQ_VOICE)

    def on_mic_press(self, instance):
        if platform != "android":
            self.status_lbl.text = "Android only"
            self.say("REDX", "Mic Android phone par chalega.", speak_text="माइक एंड्रॉइड फ़ोन पर चलेगा।")
            return
        try:
            from android.permissions import Permission, check_permission, request_permissions

            if not check_permission(Permission.RECORD_AUDIO):
                request_permissions([Permission.RECORD_AUDIO])
                self.status_lbl.text = "Allow Mic"
                self.say(
                    "REDX",
                    "Pehle mic permission allow karein, phir dobara MIC dabayein.",
                    speak_text="पहले माइक की अनुमति दें, फिर दोबारा माइक दबाएँ।",
                )
                return

            self.status_lbl.text = "Mic..."
            self._launch_voice_intent()
        except Exception:
            self.status_lbl.text = "Mic Err"
            self.say(
                "REDX",
                "Mic khulne mein error aaya:\n" + traceback.format_exc(),
                speak_text="माइक खुलने में समस्या आई है।",
            )

    def _on_activity_result(self, request_code, result_code, intent):
        if platform != "android":
            return
        try:
            from jnius import autoclass

            Activity = autoclass("android.app.Activity")
            RecognizerIntent = autoclass("android.speech.RecognizerIntent")

            if request_code == REQ_VOICE:
                Clock.schedule_once(lambda dt: setattr(self.status_lbl, "text", "Ready"), 0)
                if result_code == Activity.RESULT_OK and intent is not None:
                    matches = intent.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
                    if matches and matches.size() > 0:
                        spoken = matches.get(0)
                        Clock.schedule_once(lambda dt, s=spoken: self.process_input(s), 0)
            elif request_code == REQ_GALLERY:
                Clock.schedule_once(lambda dt: setattr(self.status_lbl, "text", "Ready"), 0)
                if result_code == Activity.RESULT_OK and intent is not None:
                    uri = intent.getData()
                    if uri is not None:
                        uri_str = uri.toString()
                        self.attached_media = uri_str
                        Clock.schedule_once(
                            lambda dt, u=uri_str: self.say(
                                "REDX",
                                f"Gallery se media aa gaya hai:\n{u}",
                                is_user=False,
                                speak_text="गैलरी से फ़ोटो या वीडियो आ गया है। बताइए इसके साथ क्या करना है।",
                            ),
                            0,
                        )
        except Exception:
            Clock.schedule_once(
                lambda dt: self.say(
                    "REDX",
                    "Result padhne mein error:\n" + traceback.format_exc(),
                    is_user=False,
                    speak_text="फ़ाइल या आवाज़ पढ़ने में दिक्कत आई है।",
                ),
                0,
            )


class REDXApp(App):
    def build(self):
        self.title = "REDX"
        try:
            if platform == "android":
                from android.permissions import Permission, request_permissions

                request_permissions(
                    [
                        Permission.RECORD_AUDIO,
                        Permission.INTERNET,
                        Permission.READ_EXTERNAL_STORAGE,
                        Permission.READ_MEDIA_IMAGES,
                        Permission.READ_MEDIA_VIDEO,
                    ]
                )
            return RedxBlackUI()
        except Exception:
            return CrashView(traceback.format_exc())


if __name__ == "__main__":
    REDXApp().run()

