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

from redx_bridge import RedxAndroidBridge

Window.clearcolor = (0.01, 0.01, 0.02, 1)

REQ_VOICE = 9001
REQ_GALLERY = 9002


class CrashScreen(BoxLayout):
    def __init__(self, err_text, **kwargs):
        super().__init__(orientation="vertical", padding=dp(12), spacing=dp(8), **kwargs)
        self.add_widget(
            Label(
                text="REDX Error",
                size_hint_y=None,
                height=dp(36),
                bold=True,
                color=(1, 0.4, 0.4, 1),
            )
        )
        self.add_widget(
            TextInput(
                text=str(err_text),
                readonly=True,
                background_color=(0.08, 0.08, 0.10, 1),
                foreground_color=(0.95, 0.95, 0.97, 1),
                font_size="12sp",
            )
        )


class CircleBtn(ButtonBehavior, Widget):
    def __init__(self, fill=(0.14, 0.15, 0.20, 1), **kwargs):
        super().__init__(**kwargs)
        self.fill = fill
        self.bind(pos=self._draw, size=self._draw, state=self._draw)

    def _draw(self, *args):
        self.canvas.clear()
        c = self.fill
        if self.state == "down":
            c = (min(1.0, c[0] + 0.12), min(1.0, c[1] + 0.12), min(1.0, c[2] + 0.12), 1)
        with self.canvas:
            Color(*c)
            Ellipse(pos=self.pos, size=self.size)


class PlusBtn(CircleBtn):
    def __init__(self, **kwargs):
        super().__init__(fill=(0.14, 0.15, 0.20, 1), **kwargs)
        self.bind(pos=self._icon, size=self._icon, state=self._icon)

    def _icon(self, *args):
        self._draw()
        cx = self.x + self.width * 0.5
        cy = self.y + self.height * 0.5
        r = min(self.width, self.height) * 0.22
        with self.canvas:
            Color(0.96, 0.97, 0.99, 1)
            Line(points=[cx - r, cy, cx + r, cy], width=dp(1.8))
            Line(points=[cx, cy - r, cx, cy + r], width=dp(1.8))


class MicBtn(CircleBtn):
    def __init__(self, **kwargs):
        super().__init__(fill=(0.24, 0.44, 0.92, 1), **kwargs)
        self.bind(pos=self._icon, size=self._icon, state=self._icon)

    def _icon(self, *args):
        self._draw()
        cx = self.x + self.width * 0.5
        cy = self.y + self.height * 0.5
        cw = dp(9)
        ch = dp(14)
        x0 = cx - cw * 0.5
        y0 = cy - ch * 0.25
        with self.canvas:
            Color(1, 1, 1, 1)
            RoundedRectangle(pos=(x0, y0), size=(cw, ch), radius=[dp(4.5)])
            Line(
                points=[
                    cx - dp(7.5),
                    y0 + dp(1),
                    cx - dp(7.5),
                    y0 - dp(5),
                    cx + dp(7.5),
                    y0 - dp(5),
                    cx + dp(7.5),
                    y0 + dp(1),
                ],
                width=dp(1.5),
            )
            Line(points=[cx, y0 - dp(5), cx, y0 - dp(9.5)], width=dp(1.5))
            Line(points=[cx - dp(4.5), y0 - dp(9.5), cx + dp(4.5), y0 - dp(9.5)], width=dp(1.5))


class SendArrowBtn(CircleBtn):
    def __init__(self, **kwargs):
        super().__init__(fill=(0.18, 0.20, 0.27, 1), **kwargs)
        self.bind(pos=self._icon, size=self._icon, state=self._icon)

    def _icon(self, *args):
        self._draw()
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


class RemoveXBtn(CircleBtn):
    def __init__(self, **kwargs):
        super().__init__(fill=(0.22, 0.24, 0.30, 1), **kwargs)
        self.bind(pos=self._icon, size=self._icon, state=self._icon)

    def _icon(self, *args):
        self._draw()
        cx = self.x + self.width * 0.5
        cy = self.y + self.height * 0.5
        r = min(self.width, self.height) * 0.22
        with self.canvas:
            Color(0.95, 0.96, 0.99, 1)
            Line(points=[cx - r, cy - r, cx + r, cy + r], width=dp(1.6))
            Line(points=[cx - r, cy + r, cx + r, cy - r], width=dp(1.6))


class SideBubble(AnchorLayout):
    """User right, REDX left; clean and crash-safe."""

    def __init__(self, msg_text, is_user=False, **kwargs):
        super().__init__(
            size_hint_y=None,
            anchor_x="right" if is_user else "left",
            anchor_y="center",
            padding=[dp(44) if is_user else dp(4), dp(2), dp(4) if is_user else dp(44), dp(2)],
            **kwargs,
        )
        safe_txt = str(msg_text or "")
        lines_est = max(1, (len(safe_txt) // 25) + safe_txt.count("\n") + 1)
        box_h = max(dp(44), dp(22 * lines_est + 20))
        self.height = box_h + dp(4)

        card = BoxLayout(
            size_hint=(None, None),
            size=(dp(250), box_h),
            padding=[dp(14), dp(10), dp(14), dp(10)],
        )
        bg = (0.14, 0.17, 0.25, 1) if is_user else (0.08, 0.09, 0.12, 1)
        with card.canvas.before:
            Color(*bg)
            card._bg_rect = RoundedRectangle(pos=card.pos, size=card.size, radius=[dp(18)])
        card.bind(pos=lambda w, p: setattr(w._bg_rect, "pos", p))
        card.bind(size=lambda w, s: setattr(w._bg_rect, "size", s))

        lbl = Label(
            text=safe_txt,
            halign="right" if is_user else "left",
            valign="middle",
            font_size="15sp",
            color=(0.96, 0.97, 0.99, 1),
        )
        lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
        card.add_widget(lbl)
        self.add_widget(card)


class RedxMainUI(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=dp(10), spacing=dp(8), **kwargs)
        self.attached_photo = None
        self.bridge = RedxAndroidBridge(
            on_voice_result=self._on_voice_text,
            on_gallery_result=self._on_gallery_uri,
            on_notice=self._on_bridge_notice,
        )

        # Header with ONLY REDX
        hdr = BoxLayout(size_hint_y=None, height=dp(42), padding=[dp(8), 0])
        title = Label(
            text="REDX",
            halign="left",
            valign="middle",
            bold=True,
            font_size="20sp",
            color=(0.96, 0.97, 0.99, 1),
        )
        title.bind(size=lambda w, s: setattr(w, "text_size", s))
        hdr.add_widget(title)
        self.add_widget(hdr)

        # Chat area
        self.scroll = ScrollView(do_scroll_x=False, bar_width=0)
        self.chat_col = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(10),
            padding=[0, dp(6), 0, dp(10)],
        )
        self.chat_col.bind(minimum_height=self.chat_col.setter("height"))
        self.scroll.add_widget(self.chat_col)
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
        self.preview_bar.bind(pos=lambda w, p: setattr(w._prev_rect, "pos", p))
        self.preview_bar.bind(size=lambda w, s: setattr(w._prev_rect, "size", s))

        self.preview_img = Image(
            source="",
            size_hint=(None, None),
            size=(dp(52), dp(52)),
            allow_stretch=True,
            keep_ratio=True,
        )
        self.preview_lbl = Label(
            text="",
            halign="left",
            valign="middle",
            font_size="13sp",
            color=(0.90, 0.93, 1.0, 1),
        )
        self.preview_lbl.bind(size=lambda w, s: setattr(w, "text_size", s))

        self.rm_photo_btn = RemoveXBtn(size_hint=(None, None), size=(dp(28), dp(28)))
        self.rm_photo_btn.bind(on_press=self.clear_photo)

        self.preview_bar.add_widget(self.preview_img)
        self.preview_bar.add_widget(self.preview_lbl)
        self.preview_bar.add_widget(self.rm_photo_btn)
        self.add_widget(self.preview_bar)

        # Bottom pill bar: [+] [Input] [Mic] [Send Arrow]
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
        pill.bind(pos=self._sync_bar, size=self._sync_bar)

        self.plus_btn = PlusBtn(size_hint=(None, None), size=(dp(42), dp(42)))
        self.plus_btn.bind(on_press=lambda b: self.bridge.open_gallery(REQ_GALLERY))

        self.txt_in = TextInput(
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
        self.txt_in.bind(on_text_validate=self.on_send)

        self.mic_btn = MicBtn(size_hint=(None, None), size=(dp(42), dp(42)))
        self.mic_btn.bind(on_press=lambda b: self.bridge.start_voice(REQ_VOICE))

        self.send_btn = SendArrowBtn(size_hint=(None, None), size=(dp(42), dp(42)))
        self.send_btn.bind(on_press=self.on_send)

        pill.add_widget(self.plus_btn)
        pill.add_widget(self.txt_in)
        pill.add_widget(self.mic_btn)
        pill.add_widget(self.send_btn)
        self.add_widget(pill)

        self.add_reply("मैं तैयार हूँ। बोलिए, लिखिए या प्लस से फ़ोटो चुनिए।")
        Clock.schedule_once(lambda dt: self.bridge.init_services(), 0.4)

    def _sync_bar(self, w, *args):
        self._pill_rect.pos = w.pos
        self._pill_rect.size = w.size
        self._pill_line.rounded_rectangle = (w.x, w.y, w.width, w.height, dp(27))

    def show_photo(self, uri_str):
        self.attached_photo = uri_str
        short = uri_str.split("/")[-1][:28] if uri_str else "Photo"
        self.preview_lbl.text = short
        try:
            self.preview_img.source = uri_str
        except Exception:
            pass
        self.preview_bar.height = dp(64)
        self.preview_bar.opacity = 1

    def clear_photo(self, instance=None):
        self.attached_photo = None
        self.preview_lbl.text = ""
        self.preview_img.source = ""
        self.preview_bar.height = 0
        self.preview_bar.opacity = 0

    def add_user(self, text):
        if text:
            self.chat_col.add_widget(SideBubble(text, is_user=True))
            Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.06)

    def add_reply(self, text):
        if text:
            self.chat_col.add_widget(SideBubble(text, is_user=False))
            Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.06)
            Clock.schedule_once(lambda dt, t=text: self.bridge.speak_hindi(t), 0.2)

    def on_send(self, instance=None):
        msg = self.txt_in.text.strip()
        has_photo = bool(self.attached_photo)
        if not msg and not has_photo:
            return
        self.txt_in.text = ""
        self.clear_photo()
        self.add_user(msg if msg else "फ़ोटो")
        if has_photo and msg:
            self.add_reply(f"मैंने आपकी बात और फ़ोटो देख ली है: {msg}")
        elif has_photo:
            self.add_reply("फ़ोटो मिल गई है। बताइए इसके साथ क्या करना है।")
        else:
            self.add_reply(f"मैंने समझ लिया: {msg}")

    def _on_voice_text(self, heard):
        Clock.schedule_once(lambda dt, h=heard: (self.add_user(h), self.add_reply(f"मैंने समझ लिया: {h}")), 0)

    def _on_gallery_uri(self, uri_str):
        Clock.schedule_once(lambda dt, u=uri_str: self.show_photo(u), 0)

    def _on_bridge_notice(self, msg):
        Clock.schedule_once(lambda dt, m=msg: self.add_reply(m), 0)


class REDXApp(App):
    def build(self):
        self.title = "REDX"
        try:
            return RedxMainUI()
        except Exception:
            return CrashScreen(traceback.format_exc())


if __name__ == "__main__":
    REDXApp().run()

