import os
import traceback
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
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


class MicGlyph(Widget):
    """Drawn microphone symbol (capsule + stand + base) so it never breaks across fonts."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *args):
        self.canvas.clear()
        cx = self.x + self.width * 0.5
        cy = self.y + self.height * 0.5

        cap_w = dp(10)
        cap_h = dp(15)
        cap_x = cx - cap_w * 0.5
        cap_y = cy - cap_h * 0.25

        with self.canvas:
            Color(1, 1, 1, 1)
            # Mic capsule
            RoundedRectangle(pos=(cap_x, cap_y), size=(cap_w, cap_h), radius=[dp(5)])
            # U-holder around capsule
            Line(
                bezier=[
                    cx - dp(8),
                    cap_y + dp(2),
                    cx - dp(8),
                    cap_y - dp(6),
                    cx,
                    cap_y - dp(6),
                    cx + dp(8),
                    cap_y - dp(6),
                    cx + dp(8),
                    cap_y + dp(2),
                ],
                width=dp(1.6),
            )
            # Vertical stem
            Line(points=[cx, cap_y - dp(6), cx, cap_y - dp(10)], width=dp(1.6))
            # Base line
            Line(points=[cx - dp(5), cap_y - dp(10), cx + dp(5), cap_y - dp(10)], width=dp(1.6))


class MicButton(Button):
    def __init__(self, **kwargs):
        super().__init__(text="", **kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0.24, 0.44, 0.92, 1)
        self._glyph = MicGlyph(size_hint=(1, 1), pos=self.pos, size=self.size)
        self.add_widget(self._glyph)
        self.bind(pos=self._sync_glyph, size=self._sync_glyph)

    def _sync_glyph(self, *args):
        self._glyph.pos = self.pos
        self._glyph.size = self.size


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
        self.attached_photo = None
        self._tts = None
        self._activity_bound = False

        # Top header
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

        # Chat area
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

        # Top preview strip when a photo is selected from gallery (like Gemini attachment chip)
        self.attach_bar = BoxLayout(
            size_hint_y=None,
            height=0,
            opacity=0,
            padding=[dp(10), dp(4), dp(10), dp(4)],
            spacing=dp(8),
        )
        with self.attach_bar.canvas.before:
            Color(0.11, 0.13, 0.18, 1)
            self._att_rect = RoundedRectangle(
                pos=self.attach_bar.pos, size=self.attach_bar.size, radius=[dp(12)]
            )
        self.attach_bar.bind(pos=self._sync_att, size=self._sync_att)

        self.attach_lbl = Label(
            text="",
            halign="left",
            valign="middle",
            font_size="13sp",
            color=(0.88, 0.92, 1.0, 1),
        )
        self.attach_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))

        self.clear_att_btn = Button(
            text="×",
            size_hint=(None, None),
            size=(dp(28), dp(28)),
            bold=True,
            background_normal="",
            background_color=(0.22, 0.24, 0.30, 1),
            color=(1, 1, 1, 1),
        )
        self.clear_att_btn.bind(on_press=self.clear_attachment)

        self.attach_bar.add_widget(self.attach_lbl)
        self.attach_bar.add_widget(self.clear_att_btn)
        self.add_widget(self.attach_bar)

        # Bottom pill bar: [+] [Input] [Mic Icon] [Send]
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

        self.mic_btn = MicButton(
            size_hint=(None, None),
            size=(dp(44), dp(42)),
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

        Clock.schedule_once(lambda dt: self._init_android(), 0.2)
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

    def _sync_att(self, widget, *args):
        self._att_rect.pos = widget.pos
        self._att_rect.size = widget.size

    def set_photo_preview(self, uri_str):
        self.attached_photo = uri_str
        short_name = uri_str.split("/")[-1] if uri_str else "Photo"
        self.attach_lbl.text = f"Photo: {short_name[:34]}"
        self.attach_bar.height = dp(38)
        self.attach_bar.opacity = 1

    def clear_attachment(self, instance=None):
        self.attached_photo = None
        self.attach_lbl.text = ""
        self.attach_bar.height = 0
        self.attach_bar.opacity = 0

    def _init_android(self):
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
                        res = ui._tts.setLanguage(Locale("hi", "IN"))
                        if res in (
                            TextToSpeech.LANG_MISSING_DATA,
                            TextToSpeech.LANG_NOT_SUPPORTED,
                        ):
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
            self._tts.speak(spoken_text, TextToSpeech.QUEUE_FLUSH, None)
        except Exception:
            pass

    def say(self, sender, text, is_user=False, speak_text=None):
        self.messages.add_widget(ChatRow(sender=sender, text=text, is_user=is_user))
        Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.05)
        if not is_user and speak_text:
            Clock.schedule_once(lambda dt: self.speak_hindi(speak_text), 0.15)

    def on_plus_press(self, instance):
        if platform != "android":
            self.say("REDX", "Gallery Android phone par khulegi.", speak_text="गैलरी फ़ोन पर खुलेगी।")
            return
        try:
            from jnius import autoclass

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")

            intent = Intent(Intent.ACTION_PICK)
            intent.setType("image/*")
            PythonActivity.mActivity.startActivityForResult(intent, REQ_GALLERY)
            self.status_lbl.text = "Gallery..."
        except Exception:
            self.status_lbl.text = "Ready"
            self.say(
                "REDX",
                "Gallery kholne mein error aaya:\n" + traceback.format_exc(),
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
        if self.attached_photo:
            reply = f"मैंने आपकी बात समझ ली है: \"{text}\"। जुड़ी हुई फ़ोटो के साथ हम आगे का काम करेंगे।"
        else:
            reply = f"मैंने आपकी बात समझ ली है: \"{text}\"। हम हिंदी में आगे बढ़ रहे हैं।"
        self.say("REDX", reply, is_user=False, speak_text=reply)

    def on_mic_press(self, instance):
        if platform != "android":
            self.status_lbl.text = "Android only"
            self.say("REDX", "Mic Android phone par chalega.", speak_text="माइक एंड्रॉइड फ़ोन पर चलेगा।")
            return
        try:
            from android.permissions import Permission, check_permission, request_permissions
            from jnius import autoclass

            if not check_permission(Permission.RECORD_AUDIO):
                request_permissions([Permission.RECORD_AUDIO])
                self.status_lbl.text = "Allow Mic"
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
            PythonActivity.mActivity.startActivityForResult(intent, REQ_VOICE)
            self.status_lbl.text = "Sun raha hoon..."
        except Exception:
            self.status_lbl.text = "Ready"
            self.say(
                "REDX",
                "Mic open nahi ho paya:\n" + traceback.format_exc(),
                speak_text="माइक खुल नहीं पाया है।",
            )

    def _on_activity_result(self, request_code, result_code, intent):
        if platform != "android":
            return
        try:
            from jnius import autoclass

            Activity = autoclass("android.app.Activity")
            RecognizerIntent = autoclass("android.speech.RecognizerIntent")

            Clock.schedule_once(lambda dt: setattr(self.status_lbl, "text", "Ready"), 0)

            if request_code == REQ_VOICE:
                if result_code == Activity.RESULT_OK and intent is not None:
                    matches = intent.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
                    if matches is not None and matches.size() > 0:
                        spoken = matches.get(0)
                        Clock.schedule_once(lambda dt, s=spoken: self.process_input(s), 0)

            elif request_code == REQ_GALLERY:
                if result_code == Activity.RESULT_OK and intent is not None:
                    uri = intent.getData()
                    if uri is not None:
                        uri_str = uri.toString()
                        Clock.schedule_once(
                            lambda dt, u=uri_str: (
                                self.set_photo_preview(u),
                                self.speak_hindi("फ़ोटो ऊपर जुड़ गई है।"),
                            ),
                            0,
                        )
        except Exception:
            Clock.schedule_once(
                lambda dt: self.say(
                    "REDX",
                    "Result error:\n" + traceback.format_exc(),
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
                    ]
                )
            return RedxBlackUI()
        except Exception:
            return CrashView(traceback.format_exc())


if __name__ == "__main__":
    REDXApp().run()
