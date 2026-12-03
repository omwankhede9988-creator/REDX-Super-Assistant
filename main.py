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
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import platform

# Pure dark/black background like Gemini
Window.clearcolor = (0.01, 0.01, 0.02, 1)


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
    """Clean chat row on dark background without heavy boxes."""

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

        # Minimal top bar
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

        self.mic_status = Label(
            text="Ready",
            halign="right",
            valign="middle",
            font_size="12sp",
            color=(0.55, 0.85, 0.65, 1),
        )
        self.mic_status.bind(size=lambda inst, val: setattr(inst, "text_size", val))

        top.add_widget(brand)
        top.add_widget(self.mic_status)
        self.add_widget(top)

        # Scrollable conversation area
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

        # Bottom pill bar: [+] [Text/Script Input] [MIC] [Send]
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

        self.say(
            "REDX",
            "Main taiyar hoon. Bolkar batayein, script likhein, ya + se video/photo bhejein.",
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

    def say(self, sender, text, is_user=False):
        self.messages.add_widget(ChatRow(sender=sender, text=text, is_user=is_user))
        Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.05)

    def on_plus_press(self, instance):
        if platform == "android":
            try:
                from android.permissions import Permission, check_permission, request_permissions

                perms = [
                    Permission.READ_EXTERNAL_STORAGE,
                    Permission.READ_MEDIA_VIDEO,
                    Permission.READ_MEDIA_IMAGES,
                ]
                missing = [p for p in perms if not check_permission(p)]
                if missing:
                    request_permissions(missing)
            except Exception:
                pass

        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        path_input = TextInput(
            text="/storage/emulated/0/DCIM/Camera/",
            hint_text="Video ya photo ka path likhein...",
            multiline=False,
            size_hint_y=None,
            height=dp(44),
        )
        actions = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        btn_cancel = Button(text="Cancel")
        btn_ok = Button(text="Attach")
        actions.add_widget(btn_cancel)
        actions.add_widget(btn_ok)

        box.add_widget(Label(text="Media Path (+)", size_hint_y=None, height=dp(26)))
        box.add_widget(path_input)
        box.add_widget(actions)

        pop = Popup(title="Add Video / Photo", content=box, size_hint=(0.9, 0.4))
        btn_cancel.bind(on_press=pop.dismiss)

        def confirm(btn):
            p = path_input.text.strip()
            pop.dismiss()
            if p:
                self.attached_media = p
                self.mic_status.text = "Media Ready"
                self.say("Aap", f"[Attached: {os.path.basename(p) or p}]", is_user=True)
                self.say(
                    "REDX",
                    "Media mil gaya. Ab boliye ya likhiye iske saath kya karna hai.",
                    is_user=False,
                )

        btn_ok.bind(on_press=confirm)
        pop.open()

    def on_send_press(self, instance):
        msg = self.input_box.text.strip()
        if not msg:
            return
        self.input_box.text = ""
        self.process_input(msg)

    def process_input(self, text):
        self.say("Aap", text, is_user=True)
        extra = f"\n[Media: {self.attached_media}]" if self.attached_media else ""
        self.say(
            "REDX",
            f"Aapne kaha: \"{text}\"{extra}\nAb hum iske aage ka logic (character/voice lock, reaction/BGM, animation aur editing) jodne wale hain.",
            is_user=False,
        )

    def on_mic_press(self, instance):
        if platform != "android":
            self.mic_status.text = "Android only"
            self.say("REDX", "Mic speech recognition Android device par chalega.", is_user=False)
            return

        try:
            from android.permissions import Permission, check_permission, request_permissions
            from jnius import PythonJavaClass, autoclass, java_method

            if not check_permission(Permission.RECORD_AUDIO):
                request_permissions([Permission.RECORD_AUDIO])
                self.mic_status.text = "Allow Mic"
                return

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            RecognizerIntent = autoclass("android.content.Intent")
            Intent = autoclass("android.content.Intent")
            SpeechRecognizer = autoclass("android.speech.SpeechRecognizer")

            activity = PythonActivity.mActivity
            ui = self

            class Listener(PythonJavaClass):
                __javainterfaces__ = ["android/speech/RecognitionListener"]
                __javacontext__ = "app"

                @java_method("(Landroid/os/Bundle;)V")
                def onReadyForSpeech(self, params):
                    Clock.schedule_once(lambda dt: setattr(ui.mic_status, "text", "Sun raha hoon..."), 0)

                @java_method("()V")
                def onBeginningOfSpeech(self):
                    pass

                @java_method("(F)V")
                def onRmsChanged(self, rmsdB):
                    pass

                @java_method("([B)V")
                def onBufferReceived(self, buffer):
                    pass

                @java_method("()V")
                def onEndOfSpeech(self):
                    Clock.schedule_once(lambda dt: setattr(ui.mic_status, "text", "Process..."), 0)

                @java_method("(I)V")
                def onError(self, error):
                    Clock.schedule_once(
                        lambda dt: (
                            setattr(ui.mic_status, "text", f"Mic {error}"),
                            ui.say("REDX", f"Voice error code: {error}", is_user=False),
                        ),
                        0,
                    )

                @java_method("(Landroid/os/Bundle;)V")
                def onResults(self, results):
                    matches = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                    heard = matches.get(0) if matches and matches.size() > 0 else ""
                    Clock.schedule_once(
                        lambda dt: (
                            setattr(ui.mic_status, "text", "Ready"),
                            ui.process_input(heard) if heard else None,
                        ),
                        0,
                    )

                @java_method("(Landroid/os/Bundle;)V")
                def onPartialResults(self, partialResults):
                    pass

                @java_method("(ILandroid/os/Bundle;)V")
                def onEvent(self, eventType, params):
                    pass

            def start_listen(dt):
                rec = SpeechRecognizer.createSpeechRecognizer(activity)
                lis = Listener()
                self._listener = lis
                self._recognizer = rec
                rec.setRecognitionListener(lis)

                intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                intent.putExtra(
                    RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                    RecognizerIntent.LANGUAGE_MODEL_FREE_FORM,
                )
                intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "hi-IN")
                rec.startListening(intent)

            Clock.schedule_once(start_listen, 0)

        except Exception:
            self.mic_status.text = "Mic Error"
            self.say("REDX", "Mic open karne mein error:\n" + traceback.format_exc(), is_user=False)


class REDXApp(App):
    def build(self):
        self.title = "REDX"
        try:
            if platform == "android":
                from android.permissions import Permission, request_permissions

                request_permissions([Permission.RECORD_AUDIO, Permission.INTERNET])
            return RedxBlackUI()
        except Exception:
            return CrashView(traceback.format_exc())


if __name__ == "__main__":
    REDXApp().run()
