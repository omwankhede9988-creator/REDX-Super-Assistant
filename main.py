import traceback
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import platform

Window.clearcolor = (0.01, 0.01, 0.02, 1)
Window.softinput_mode = "resize"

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


class CircleAction(ButtonBehavior, Widget):
    def __init__(self, bg_color=(0.14, 0.15, 0.20, 1), **kwargs):
        super().__init__(**kwargs)
        self.bg_color = bg_color
        self.bind(pos=self._draw_base, size=self._draw_base, state=self._draw_base)

    def _draw_base(self, *args):
        self.canvas.clear()
        col = self.bg_color
        if self.state == "down":
            col = (
                min(1.0, col[0] + 0.12),
                min(1.0, col[1] + 0.12),
                min(1.0, col[2] + 0.12),
                1,
            )
        with self.canvas:
            Color(*col)
            Ellipse(pos=self.pos, size=self.size)


class PlusIconBtn(CircleAction):
    def __init__(self, **kwargs):
        super().__init__(bg_color=(0.14, 0.15, 0.20, 1), **kwargs)
        self.bind(pos=self._draw_icon, size=self._draw_icon, state=self._draw_icon)

    def _draw_icon(self, *args):
        self._draw_base()
        cx = self.x + self.width * 0.5
        cy = self.y + self.height * 0.5
        arm = min(self.width, self.height) * 0.22
        with self.canvas:
            Color(0.96, 0.97, 0.99, 1)
            Line(points=[cx - arm, cy, cx + arm, cy], width=dp(1.8))
            Line(points=[cx, cy - arm, cx, cy + arm], width=dp(1.8))


class MicIconBtn(CircleAction):
    def __init__(self, **kwargs):
        super().__init__(bg_color=(0.24, 0.44, 0.92, 1), **kwargs)
        self.bind(pos=self._draw_icon, size=self._draw_icon, state=self._draw_icon)

    def _draw_icon(self, *args):
        self._draw_base()
        cx = self.x + self.width * 0.5
        cy = self.y + self.height * 0.5
        cap_w = dp(9)
        cap_h = dp(14)
        cap_x = cx - cap_w * 0.5
        cap_y = cy - cap_h * 0.25
        with self.canvas:
            Color(1, 1, 1, 1)
            RoundedRectangle(pos=(cap_x, cap_y), size=(cap_w, cap_h), radius=[dp(4.5)])
            Line(
                bezier=[
                    cx - dp(7.5),
                    cap_y + dp(2),
                    cx - dp(7.5),
                    cap_y - dp(5.5),
                    cx,
                    cap_y - dp(5.5),
                    cx + dp(7.5),
                    cap_y - dp(5.5),
                    cx + dp(7.5),
                    cap_y + dp(2),
                ],
                width=dp(1.5),
            )
            Line(points=[cx, cap_y - dp(5.5), cx, cap_y - dp(9.5)], width=dp(1.5))
            Line(points=[cx - dp(4.5), cap_y - dp(9.5), cx + dp(4.5), cap_y - dp(9.5)], width=dp(1.5))


class ArrowSendBtn(CircleAction):
    """Right-pointing arrow send button."""

    def __init__(self, **kwargs):
        super().__init__(bg_color=(0.18, 0.20, 0.27, 1), **kwargs)
        self.bind(pos=self._draw_icon, size=self._draw_icon, state=self._draw_icon)

    def _draw_icon(self, *args):
        self._draw_base()
        cx = self.x + self.width * 0.5
        cy = self.y + self.height * 0.5
        r = min(self.width, self.height) * 0.23
        with self.canvas:
            Color(0.96, 0.97, 1.0, 1)
            Line(points=[cx - r, cy, cx + r, cy], width=dp(1.8))
            Line(
                points=[cx + r * 0.2, cy + r * 0.72, cx + r, cy, cx + r * 0.2, cy - r * 0.72],
                width=dp(1.8),
            )


class RemoveBtn(CircleAction):
    def __init__(self, **kwargs):
        super().__init__(bg_color=(0.22, 0.24, 0.30, 1), **kwargs)
        self.bind(pos=self._draw_icon, size=self._draw_icon, state=self._draw_icon)

    def _draw_icon(self, *args):
        self._draw_base()
        cx = self.x + self.width * 0.5
        cy = self.y + self.height * 0.5
        r = min(self.width, self.height) * 0.22
        with self.canvas:
            Color(0.95, 0.96, 0.99, 1)
            Line(points=[cx - r, cy - r, cx + r, cy + r], width=dp(1.6))
            Line(points=[cx - r, cy + r, cx + r, cy - r], width=dp(1.6))


class SideChatBubble(AnchorLayout):
    """User chat on the RIGHT side; assistant chat on the LEFT side; no name labels."""

    def __init__(self, text, photo_source=None, is_user=False, **kwargs):
        super().__init__(
            size_hint_y=None,
            anchor_x="right" if is_user else "left",
            anchor_y="center",
            padding=[dp(48) if is_user else dp(4), dp(2), dp(4) if is_user else dp(48), dp(2)],
            **kwargs,
        )

        card = BoxLayout(
            orientation="vertical",
            size_hint=(None, None),
            width=dp(260),
            padding=[dp(14), dp(10), dp(14), dp(10)],
            spacing=dp(6),
        )
        bg = (0.14, 0.17, 0.25, 1) if is_user else (0.08, 0.09, 0.12, 1)
        with card.canvas.before:
            Color(*bg)
            card._rect = RoundedRectangle(pos=card.pos, size=card.size, radius=[dp(18)])
        card.bind(pos=lambda inst, val: setattr(inst._rect, "pos", val))
        card.bind(size=lambda inst, val: setattr(inst._rect, "size", val))

        card_h = dp(20)

        if photo_source:
            img = Image(
                source=photo_source,
                size_hint=(None, None),
                size=(dp(232), dp(140)),
                allow_stretch=True,
                keep_ratio=True,
            )
            card.add_widget(img)
            card_h += dp(146)

        if text:
            lbl = Label(
                text=text,
                size_hint=(None, None),
                width=dp(232),
                halign="right" if is_user else "left",
                valign="top",
                font_size="15sp",
                color=(0.96, 0.97, 0.99, 1),
            )
            lbl.bind(texture_size=lambda inst, val: setattr(inst, "size", (dp(232), max(dp(24), val[1]))))
            card.add_widget(lbl)

            def _update_heights(inst, tex_size):
                th = max(dp(24), tex_size[1])
                lbl.height = th
                total = dp(20) + th + (dp(146) if photo_source else 0)
                card.height = total
                self.height = total + dp(4)

            lbl.bind(texture_size=_update_heights)
        else:
            card.height = card_h
            self.height = card_h + dp(4)

        self.add_widget(card)


class RedxCleanUI(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=dp(10), spacing=dp(8), **kwargs)
        self.attached_photo = None
        self._tts = None
        self._activity_bound = False
        self._scroll_ev = None

        # Header with ONLY "REDX"
        header = BoxLayout(size_hint_y=None, height=dp(42), padding=[dp(8), 0])
        title = Label(
            text="REDX",
            halign="left",
            valign="middle",
            bold=True,
            font_size="20sp",
            color=(0.96, 0.97, 0.99, 1),
        )
        title.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        header.add_widget(title)
        self.add_widget(header)

        # Chat area
        self.scroll = ScrollView(do_scroll_x=False, bar_width=0)
        self.chat_box = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(10),
            padding=[0, dp(6), 0, dp(10)],
        )
        self.chat_box.bind(minimum_height=self.chat_box.setter("height"))
        self.scroll.add_widget(self.chat_box)
        self.add_widget(self.scroll)

        # Top photo preview bar above input bar
        self.preview_bar = BoxLayout(
            size_hint_y=None,
            height=0,
            opacity=0,
            padding=[dp(10), dp(6), dp(10), dp(6)],
            spacing=dp(10),
        )
        with self.preview_bar.canvas.before:
            Color(0.09, 0.11, 0.15, 1)
            self._prev_rect = RoundedRectangle(
                pos=self.preview_bar.pos, size=self.preview_bar.size, radius=[dp(16)]
            )
        self.preview_bar.bind(pos=lambda inst, val: setattr(inst._prev_rect, "pos", val))
        self.preview_bar.bind(size=lambda inst, val: setattr(inst._prev_rect, "size", val))

        self.preview_img = Image(
            source="",
            size_hint=(None, None),
            size=(dp(54), dp(54)),
            allow_stretch=True,
            keep_ratio=True,
        )
        self.preview_spacer = Widget()
        self.remove_photo_btn = RemoveBtn(size_hint=(None, None), size=(dp(28), dp(28)))
        self.remove_photo_btn.bind(on_press=self.clear_photo_preview)

        self.preview_bar.add_widget(self.preview_img)
        self.preview_bar.add_widget(self.preview_spacer)
        self.preview_bar.add_widget(self.remove_photo_btn)
        self.add_widget(self.preview_bar)

        # Bottom pill input bar: [+] [Input] [Mic] [Arrow Send]
        pill = BoxLayout(
            size_hint_y=None,
            height=dp(54),
            spacing=dp(6),
            padding=[dp(6), dp(6), dp(6), dp(6)],
        )
        with pill.canvas.before:
            Color(0.08, 0.09, 0.12, 1)
            self._pill_rect = RoundedRectangle(pos=pill.pos, size=pill.size, radius=[dp(27)])
            Color(0.20, 0.22, 0.28, 1)
            self._pill_line = Line(
                rounded_rectangle=(pill.x, pill.y, pill.width, pill.height, dp(27)),
                width=1,
            )
        pill.bind(pos=self._sync_pill, size=self._sync_pill)

        self.plus_btn = PlusIconBtn(size_hint=(None, None), size=(dp(42), dp(42)))
        self.plus_btn.bind(on_press=self.on_plus_press)

        self.input_box = TextInput(
            hint_text="",
            multiline=False,
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            foreground_color=(0.96, 0.97, 0.99, 1),
            cursor_color=(0.56, 0.74, 1.0, 1),
            font_size="15sp",
            padding=[dp(8), dp(11)],
        )
        self.input_box.bind(on_text_validate=self.on_send_press)
        self.input_box.bind(focus=self._on_focus)

        self.mic_btn = MicIconBtn(size_hint=(None, None), size=(dp(42), dp(42)))
        self.mic_btn.bind(on_press=self.on_mic_press)

        self.send_btn = ArrowSendBtn(size_hint=(None, None), size=(dp(42), dp(42)))
        self.send_btn.bind(on_press=self.on_send_press)

        pill.add_widget(self.plus_btn)
        pill.add_widget(self.input_box)
        pill.add_widget(self.mic_btn)
        pill.add_widget(self.send_btn)
        self.add_widget(pill)

        Clock.schedule_once(lambda dt: self._setup_android(), 0.25)
        self.push_reply(
            "मैं तैयार हूँ। बोलिए, लिखिए या प्लस से फ़ोटो चुनिए—मैं हिंदी में बोलकर बताऊँगा।"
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

    def _on_focus(self, instance, focused):
        if focused:
            self._schedule_bottom_scroll()

    def _schedule_bottom_scroll(self):
        if self._scroll_ev is not None:
            self._scroll_ev.cancel()
        self._scroll_ev = Clock.schedule_once(
            lambda dt: setattr(self.scroll, "scroll_y", 0), 0.08
        )

    def show_photo_preview(self, uri_str):
        self.attached_photo = uri_str
        self.preview_img.source = uri_str
        self.preview_img.reload()
        self.preview_bar.height = dp(66)
        self.preview_bar.opacity = 1

    def clear_photo_preview(self, instance=None):
        self.attached_photo = None
        self.preview_img.source = ""
        self.preview_bar.height = 0
        self.preview_bar.opacity = 0

    def _setup_android(self):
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

            class TtsInit(PythonJavaClass):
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

            self._tts_init = TtsInit()
            self._tts = TextToSpeech(PythonActivity.mActivity, self._tts_init)
        except Exception:
            pass

    def speak(self, text):
        if platform != "android" or not text or self._tts is None:
            return
        try:
            from jnius import autoclass

            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            self._tts.speak(text, TextToSpeech.QUEUE_FLUSH, None)
        except Exception:
            pass

    def push_user(self, text, photo_source=None):
        self.chat_box.add_widget(
            SideChatBubble(text=text, photo_source=photo_source, is_user=True)
        )
        self._schedule_bottom_scroll()

    def push_reply(self, text, photo_source=None):
        self.chat_box.add_widget(
            SideChatBubble(text=text, photo_source=photo_source, is_user=False)
        )
        self._schedule_bottom_scroll()
        Clock.schedule_once(lambda dt, t=text: self.speak(t), 0.15)

    def on_plus_press(self, instance):
        if platform != "android":
            self.push_reply("गैलरी फ़ोन पर खुलेगी।")
            return
        try:
            from jnius import autoclass

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")

            intent = Intent(Intent.ACTION_PICK)
            intent.setType("image/*")
            PythonActivity.mActivity.startActivityForResult(intent, REQ_GALLERY)
        except Exception:
            self.push_reply("गैलरी खोलने में दिक्कत आई है।")

    def on_send_press(self, instance=None):
        msg = self.input_box.text.strip()
        photo = self.attached_photo
        if not msg and not photo:
            return
        self.input_box.text = ""
        self.clear_photo_preview()
        self.handle_user_turn(msg, photo)

    def handle_user_turn(self, text, photo_source=None):
        self.push_user(text, photo_source=photo_source)
        if photo_source and text:
            reply = f"मैंने आपकी बात और फ़ोटो देख ली है: {text}।"
        elif photo_source:
            reply = "फ़ोटो मिल गई है। बताइए इसके साथ क्या करना है।"
        else:
            reply = f"मैंने समझ लिया: {text}।"
        self.push_reply(reply)

    def on_mic_press(self, instance):
        if platform != "android":
            self.push_reply("माइक एंड्रॉइड फ़ोन पर चलेगा।")
            return
        try:
            from android.permissions import Permission, check_permission, request_permissions
            from jnius import autoclass

            if not check_permission(Permission.RECORD_AUDIO):
                request_permissions([Permission.RECORD_AUDIO])
                self.push_reply("पहले माइक की अनुमति दें।")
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
        except Exception:
            self.push_reply("माइक खुल नहीं पाया है।")

    def _on_activity_result(self, request_code, result_code, intent):
        if platform != "android":
            return
        try:
            from jnius import autoclass

            Activity = autoclass("android.app.Activity")
            RecognizerIntent = autoclass("android.speech.RecognizerIntent")

            if request_code == REQ_VOICE:
                if result_code == Activity.RESULT_OK and intent is not None:
                    matches = intent.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
                    if matches is not None and matches.size() > 0:
                        spoken = matches.get(0)
                        Clock.schedule_once(
                            lambda dt, s=spoken: self.handle_user_turn(s, self.attached_photo),
                            0,
                        )
            elif request_code == REQ_GALLERY:
                if result_code == Activity.RESULT_OK and intent is not None:
                    uri = intent.getData()
                    if uri is not None:
                        uri_str = uri.toString()
                        Clock.schedule_once(
                            lambda dt, u=uri_str: self.show_photo_preview(u),
                            0,
                        )
        except Exception:
            Clock.schedule_once(
                lambda dt: self.push_reply("फ़ाइल या आवाज़ पढ़ने में दिक्कत आई है।"),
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
            return RedxCleanUI()
        except Exception:
            return CrashView(traceback.format_exc())


if __name__ == "__main__":
    REDXApp().run()

