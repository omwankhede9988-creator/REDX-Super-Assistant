import traceback
from kivy.app import App
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

try:
    from redx_bridge import RedxBridge
except Exception:
    RedxBridge = None


class PlusIconButton(ButtonBehavior, Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.size_hint = (None, None)
        self.size = (dp(44), dp(44))
        self.bind(pos=self._redraw, size=self._redraw, state=self._redraw)
        self._redraw()

    def _redraw(self, *args):
        self.canvas.clear()
        bg = (0.18, 0.18, 0.18, 1) if self.state == "normal" else (0.28, 0.28, 0.28, 1)
        cx = self.x + self.width / 2
        cy = self.y + self.height / 2
        arm = dp(8)
        with self.canvas:
            Color(*bg)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(22)])
            Color(1, 1, 1, 1)
            Line(points=[cx - arm, cy, cx + arm, cy], width=dp(2.2), cap="round")
            Line(points=[cx, cy - arm, cx, cy + arm], width=dp(2.2), cap="round")


class MicIconButton(ButtonBehavior, Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.size_hint = (None, None)
        self.size = (dp(44), dp(44))
        self.bind(pos=self._redraw, size=self._redraw, state=self._redraw)
        self._redraw()

    def _redraw(self, *args):
        self.canvas.clear()
        bg = (0.78, 0.12, 0.12, 1) if self.state == "normal" else (0.92, 0.2, 0.2, 1)
        cx = self.x + self.width / 2
        cy = self.y + self.height / 2
        mic_w = dp(8)
        mic_h = dp(12)
        with self.canvas:
            Color(*bg)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(22)])
            Color(1, 1, 1, 1)
            RoundedRectangle(
                pos=(cx - mic_w / 2, cy - dp(2)),
                size=(mic_w, mic_h),
                radius=[dp(4)],
            )
            Line(
                bezier=[
                    cx - dp(6.5),
                    cy - dp(1),
                    cx - dp(6.5),
                    cy - dp(8.5),
                    cx,
                    cy - dp(8.5),
                    cx + dp(6.5),
                    cy - dp(8.5),
                    cx + dp(6.5),
                    cy - dp(1),
                ],
                width=dp(1.8),
            )
            Line(points=[cx, cy - dp(8.5), cx, cy - dp(12)], width=dp(1.8), cap="round")
            Line(
                points=[cx - dp(4.5), cy - dp(12), cx + dp(4.5), cy - dp(12)],
                width=dp(1.8),
                cap="round",
            )


class RedxRoot(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=dp(10), spacing=dp(8), **kwargs)
        self.bridge = None

        with self.canvas.before:
            Color(0.04, 0.04, 0.04, 1)
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._update_bg, size=self._update_bg)

        self.header = Label(
            text="REDX",
            size_hint_y=None,
            height=dp(44),
            bold=True,
            font_size=dp(22),
            color=(1, 1, 1, 1),
        )
        self.add_widget(self.header)

        self.chat_scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        self.chat_box = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(8),
            padding=[dp(4), dp(4)],
        )
        self.chat_box.bind(minimum_height=self.chat_box.setter("height"))
        self.chat_scroll.add_widget(self.chat_box)
        self.add_widget(self.chat_scroll)

        self.input_row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))

        self.plus_btn = PlusIconButton()
        self.plus_btn.bind(on_press=self.on_plus)

        self.msg_input = TextInput(
            hint_text="यहाँ लिखें...",
            multiline=False,
            background_color=(0.12, 0.12, 0.12, 1),
            foreground_color=(1, 1, 1, 1),
            hint_text_color=(0.55, 0.55, 0.55, 1),
        )
        self.msg_input.bind(on_text_validate=self.on_enter)

        self.mic_btn = MicIconButton()
        self.mic_btn.bind(on_press=self.on_mic)

        self.input_row.add_widget(self.plus_btn)
        self.input_row.add_widget(self.msg_input)
        self.input_row.add_widget(self.mic_btn)
        self.add_widget(self.input_row)

        self._init_bridge_safely()

    def _update_bg(self, instance, value):
        self.bg_rect.pos = instance.pos
        self.bg_rect.size = instance.size

    def _init_bridge_safely(self):
        try:
            if RedxBridge is not None:
                self.bridge = RedxBridge()
            self.add_message("REDX तैयार है।", side="left")
        except Exception:
            self.add_message(traceback.format_exc(), side="left")

    def add_message(self, text, side="left"):
        try:
            row = BoxLayout(size_hint_y=None, height=dp(40))
            align = "right" if side == "right" else "left"
            text_color = (1, 1, 1, 1) if side == "right" else (0.85, 0.85, 0.85, 1)

            lbl = Label(
                text=str(text),
                halign=align,
                valign="middle",
                color=text_color,
                text_size=(Window.width - dp(36), None),
            )
            lbl.bind(
                texture_size=lambda inst, val: setattr(
                    row, "height", max(dp(36), val[1] + dp(10))
                )
            )
            row.add_widget(lbl)
            self.chat_box.add_widget(row)
        except Exception as exc:
            self.header.text = f"ERR: {exc}"

    def on_plus(self, instance):
        try:
            self.add_message("[ + ] गैलरी / फ़ाइल ऑप्शन खुला", side="left")
        except Exception:
            self.add_message(traceback.format_exc(), side="left")

    def on_mic(self, instance):
        try:
            self.add_message("[ MIC ] वॉइस इनपुट तैयार", side="left")
        except Exception:
            self.add_message(traceback.format_exc(), side="left")

    def on_enter(self, instance):
        try:
            msg = (self.msg_input.text or "").strip()
            if not msg:
                return
            self.msg_input.text = ""
            self.add_message(msg, side="right")
            if self.bridge:
                self.bridge.handle_action("chat", {"text": msg})
            self.add_message(f"REDX: {msg}", side="left")
        except Exception:
            self.add_message(traceback.format_exc(), side="left")


class RedxApp(App):
    def build(self):
        try:
            self.title = "REDX"
            return RedxRoot()
        except Exception:
            return Label(text=traceback.format_exc())


if __name__ == "__main__":
    try:
        RedxApp().run()
    except Exception:
        print(traceback.format_exc())
