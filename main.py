import math
import os
import threading
import time
import traceback
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

try:
    Window.clearcolor = (0.04, 0.04, 0.05, 1)
    Window.softinput_mode = "pan"
except Exception:
    pass


def find_hindi_font():
    try:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    except Exception:
        base_dir = "."

    candidates = [
        os.path.join(base_dir, "hindi.ttf"),
        os.path.join(base_dir, "NotoSansDevanagari-Regular.ttf"),
        os.path.join(base_dir, "NotoSansDevanagari-Bold.ttf"),
        os.path.join(base_dir, "assets", "hindi.ttf"),
        os.path.join(base_dir, "assets", "NotoSansDevanagari-Regular.ttf"),
        "/system/fonts/NotoSansDevanagari-Regular.ttf",
        "/system/fonts/NotoSansDevanagariUI-Regular.ttf",
        "/system/fonts/NotoSerifDevanagari-Regular.ttf",
        "/system/fonts/DroidSansDevanagari-Regular.ttf",
    ]
    for path in candidates:
        try:
            if path and os.path.exists(path) and os.path.getsize(path) > 10000:
                return path
        except Exception:
            pass

    fonts_dir = "/system/fonts"
    if os.path.isdir(fonts_dir):
        try:
            for fname in sorted(os.listdir(fonts_dir)):
                low = fname.lower()
                if low.endswith(".ttf") and ("devanagari" in low or "hindi" in low):
                    fpath = os.path.join(fonts_dir, fname)
                    if os.path.getsize(fpath) > 10000:
                        return fpath
        except Exception:
            pass
    return None


HINDI_FONT = find_hindi_font()


def _safe_text(txt):
    s = "" if txt is None else str(txt)
    if HINDI_FONT:
        return s
    try:
        s.encode("ascii")
        return s
    except Exception:
        pass
    trans = {
        "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
        "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
        "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
        "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
        "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
        "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
        "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
        "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
        "ष": "sh", "स": "s", "ह": "h",
        "ा": "a", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
        "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
        "ं": "n", "ँ": "n", "ः": "h", "्": "", "़": "", "।": ".",
    }
    out = []
    for ch in s:
        try:
            if ord(ch) < 128:
                out.append(ch)
            elif ch in trans:
                out.append(trans[ch])
            else:
                out.append("*")
        except Exception:
            out.append("*")
    return "".join(out)


class HindiLabel(Label):
    def __init__(self, **kwargs):
        if HINDI_FONT and "font_name" not in kwargs:
            kwargs["font_name"] = HINDI_FONT
        if "text" in kwargs:
            kwargs["text"] = _safe_text(kwargs["text"])
        super().__init__(**kwargs)

    @property
    def text(self):
        return super().text

    @text.setter
    def text(self, val):
        try:
            Label.text.fset(self, _safe_text(val))
        except Exception:
            pass


class HindiTextInput(TextInput):
    def __init__(self, **kwargs):
        if HINDI_FONT and "font_name" not in kwargs:
            kwargs["font_name"] = HINDI_FONT
        if "text" in kwargs:
            kwargs["text"] = _safe_text(kwargs["text"])
        if "hint_text" in kwargs:
            kwargs["hint_text"] = _safe_text(kwargs["hint_text"])
        super().__init__(**kwargs)


def is_image_file(path):
    if not path:
        return False
    try:
        return os.path.splitext(str(path))[1].lower() in (
            ".jpg",
            ".jpeg",
            ".png",
            ".webp",
            ".bmp",
        )
    except Exception:
        return False


def is_video_file(path):
    if not path:
        return False
    try:
        return os.path.splitext(str(path))[1].lower() in (
            ".mp4",
            ".mkv",
            ".mov",
            ".avi",
            ".webm",
            ".3gp",
            ".m4v",
        )
    except Exception:
        return False


def format_size_label(path):
    try:
        if path and os.path.exists(path):
            mb = os.path.getsize(path) / (1024.0 * 1024.0)
            if mb >= 1024:
                return f"{mb / 1024.0:.2f} GB"
            return f"{mb:.1f} MB"
    except Exception:
        pass
    return ""


class ThreeDotsLoader(Widget):
    def __init__(self, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(72), dp(28)), **kwargs)
        self.phase = 0.0
        self._ev = None
        self.bind(pos=self._redraw, size=self._redraw)
        self.start()

    def start(self):
        try:
            if self._ev is None:
                self._ev = Clock.schedule_interval(self._tick, 1.0 / 30.0)
        except Exception:
            pass

    def stop(self):
        try:
            if self._ev is not None:
                self._ev.cancel()
                self._ev = None
        except Exception:
            pass

    def _tick(self, dt):
        try:
            self.phase += (dt or 0.03) * 7.0
            self._redraw()
        except Exception:
            pass

    def _redraw(self, *args):
        try:
            self.canvas.clear()
            cy = self.center_y
            start_x = self.x + dp(12)
            gap = dp(19)
            with self.canvas:
                for i in range(3):
                    wave = 0.5 + 0.5 * math.sin(self.phase - i * 0.95)
                    r = dp(4.0) + dp(2.4) * wave
                    alpha = 0.35 + 0.65 * wave
                    Color(0.32, 0.68, 1.0, alpha)
                    Ellipse(
                        pos=(start_x + i * gap - r, cy - r),
                        size=(r * 2, r * 2),
                    )
        except Exception:
            pass


class VoiceToggleButton(ButtonBehavior, Widget):
    def __init__(self, active=True, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(36), dp(36)), **kwargs)
        self.active = active
        self.bind(pos=self._redraw, size=self._redraw)
        Clock.schedule_once(lambda dt: self._redraw(), 0)

    def set_active(self, active):
        self.active = bool(active)
        self._redraw()

    def _redraw(self, *args):
        try:
            self.canvas.clear()
            cx, cy = self.center_x, self.center_y
            with self.canvas:
                if self.active:
                    Color(0.88, 0.18, 0.18, 1)
                    Ellipse(pos=self.pos, size=self.size)
                    Color(1, 1, 1, 1)
                    sq = dp(11)
                    RoundedRectangle(
                        pos=(cx - sq / 2.0, cy - sq / 2.0),
                        size=(sq, sq),
                        radius=[dp(2.5)],
                    )
                else:
                    Color(0.16, 0.52, 0.96, 1)
                    Ellipse(pos=self.pos, size=self.size)
                    Color(1, 1, 1, 1)
                    Line(
                        points=[
                            cx - dp(5),
                            cy - dp(7),
                            cx + dp(7.5),
                            cy,
                            cx - dp(5),
                            cy + dp(7),
                            cx - dp(5),
                            cy - dp(7),
                        ],
                        width=dp(2.0),
                        joint="round",
                        close=True,
                    )
        except Exception:
            pass


class CleanVisualFrame(BoxLayout):
    def __init__(self, media_path, height_dp=200, **kwargs):
        super().__init__(
            orientation="vertical",
            size_hint_y=None,
            height=dp(height_dp),
            padding=[dp(6), dp(6)],
            **kwargs,
        )
        try:
            with self.canvas.before:
                Color(0.09, 0.11, 0.16, 1)
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(14)])
            self.bind(
                pos=lambda inst, p: setattr(self._bg, "pos", p),
                size=lambda inst, s: setattr(self._bg, "size", s),
            )

            if is_image_file(media_path) and os.path.exists(media_path):
                img = Image(
                    source=media_path,
                    allow_stretch=True,
                    keep_ratio=True,
                )
                self.add_widget(img)
            else:
                sz = format_size_label(media_path)
                badge_row = BoxLayout(size_hint_y=1)
                circle = BoxLayout(size_hint=(None, None), size=(dp(58), dp(58)))
                with circle.canvas.before:
                    Color(0.18, 0.48, 0.95, 0.95)
                    self._c = Ellipse(pos=circle.pos, size=circle.size)
                circle.bind(
                    pos=lambda inst, p: setattr(self._c, "pos", p),
                    size=lambda inst, s: setattr(self._c, "size", s),
                )
                tri = Widget(size_hint=(1, 1))
                tri.bind(pos=self._draw_tri, size=self._draw_tri)
                circle.add_widget(tri)

                badge_row.add_widget(Widget())
                badge_row.add_widget(circle)
                badge_row.add_widget(Widget())

                lbl = HindiLabel(
                    text=f"REDX  {sz}".strip(),
                    size_hint_y=None,
                    height=dp(22),
                    font_size=dp(12),
                    bold=True,
                    color=(0.75, 0.86, 1, 1),
                    halign="center",
                    valign="middle",
                )
                lbl.bind(size=lambda inst, s: setattr(inst, "text_size", s))
                self.add_widget(badge_row)
                self.add_widget(lbl)
        except Exception:
            pass

    def _draw_tri(self, inst, *args):
        try:
            inst.canvas.clear()
            cx, cy = inst.center_x, inst.center_y
            with inst.canvas:
                Color(1, 1, 1, 1)
                Line(
                    points=[
                        cx - dp(6),
                        cy - dp(9),
                        cx + dp(10),
                        cy,
                        cx - dp(6),
                        cy + dp(9),
                        cx - dp(6),
                        cy - dp(9),
                    ],
                    width=dp(2.2),
                    joint="round",
                    close=True,
                )
        except Exception:
            pass


class PremiumPlusButton(ButtonBehavior, Widget):
    def __init__(self, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(46), dp(46)), **kwargs)
        self.bind(pos=self._redraw, size=self._redraw)
        Clock.schedule_once(lambda dt: self._redraw(), 0)

    def _redraw(self, *args):
        try:
            self.canvas.clear()
            cx, cy = self.center_x, self.center_y
            r = min(self.width, self.height) / 2.0
            with self.canvas:
                Color(0.14, 0.15, 0.19, 1)
                Ellipse(pos=self.pos, size=self.size)
                Color(0.32, 0.58, 0.98, 0.55)
                Line(circle=(cx, cy, r - dp(1)), width=dp(1.2))
                Color(1, 1, 1, 1)
                arm = dp(8.5)
                Line(points=[cx - arm, cy, cx + arm, cy], width=dp(2.2), cap="round")
                Line(points=[cx, cy - arm, cx, cy + arm], width=dp(2.2), cap="round")
        except Exception:
            pass


class ActionCircleButton(ButtonBehavior, Widget):
    def __init__(self, mode="mic", **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(46), dp(46)), **kwargs)
        self.mode = mode
        self.bind(pos=self._redraw, size=self._redraw)
        Clock.schedule_once(lambda dt: self._redraw(), 0)

    def set_mode(self, mode):
        if self.mode != mode:
            self.mode = mode
            self._redraw()

    def _redraw(self, *args):
        try:
            self.canvas.clear()
            cx, cy = self.center_x, self.center_y
            with self.canvas:
                if self.mode == "mic":
                    Color(0.88, 0.17, 0.17, 1)
                    Ellipse(pos=self.pos, size=self.size)
                    Color(1, 1, 1, 1)
                    mw, mh = dp(8), dp(13)
                    RoundedRectangle(
                        pos=(cx - mw / 2.0, cy - dp(1.5)),
                        size=(mw, mh),
                        radius=[dp(4)],
                    )
                    Line(circle=(cx, cy + dp(2), dp(8), 180, 360), width=dp(1.6))
                    Line(points=[cx, cy - dp(6), cx, cy - dp(10)], width=dp(1.6))
                    Line(points=[cx - dp(4), cy - dp(10), cx + dp(4), cy - dp(10)], width=dp(1.6))
                else:
                    Color(0.16, 0.48, 0.96, 1)
                    Ellipse(pos=self.pos, size=self.size)
                    Color(1, 1, 1, 1)
                    Line(
                        points=[
                            cx - dp(6),
                            cy - dp(5.5),
                            cx + dp(7.5),
                            cy,
                            cx - dp(6),
                            cy + dp(5.5),
                            cx - dp(3),
                            cy,
                            cx - dp(6),
                            cy - dp(5.5),
                        ],
                        width=dp(2.0),
                        joint="round",
                        close=True,
                    )
        except Exception:
            pass


class CloseCircleButton(ButtonBehavior, Widget):
    def __init__(self, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(30), dp(30)), **kwargs)
        self.bind(pos=self._redraw, size=self._redraw)
        Clock.schedule_once(lambda dt: self._redraw(), 0)

    def _redraw(self, *args):
        try:
            self.canvas.clear()
            cx, cy = self.center_x, self.center_y
            d = dp(5)
            with self.canvas:
                Color(0.22, 0.22, 0.27, 1)
                Ellipse(pos=self.pos, size=self.size)
                Color(1, 0.55, 0.55, 1)
                Line(points=[cx - d, cy - d, cx + d, cy + d], width=dp(1.8))
                Line(points=[cx - d, cy + d, cx + d, cy - d], width=dp(1.8))
        except Exception:
            pass


class RoundedComposerBar(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        try:
            with self.canvas.before:
                Color(0.11, 0.12, 0.15, 1)
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(23)])
                Color(0.25, 0.27, 0.34, 0.7)
                self._border = Line(
                    rounded_rectangle=(self.x, self.y, self.width, self.height, dp(23)),
                    width=dp(1.0),
                )
            self.bind(pos=self._sync, size=self._sync)
        except Exception:
            pass

    def _sync(self, *args):
        try:
            self._bg.pos = self.pos
            self._bg.size = self.size
            self._border.rounded_rectangle = (
                self.x,
                self.y,
                self.width,
                self.height,
                dp(23),
            )
        except Exception:
            pass


class MediaPreviewStrip(BoxLayout):
    def __init__(self, on_clear_cb, **kwargs):
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=0,
            opacity=0,
            padding=[dp(10), dp(6)],
            spacing=dp(10),
            **kwargs,
        )
        self.on_clear_cb = on_clear_cb
        try:
            with self.canvas.before:
                Color(0.10, 0.11, 0.14, 1)
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(16)])
            self.bind(
                pos=lambda inst, p: setattr(self._bg, "pos", p),
                size=lambda inst, s: setattr(self._bg, "size", s),
            )

            self.circle_box = BoxLayout(size_hint=(None, None), size=(dp(64), dp(64)))
            with self.circle_box.canvas.before:
                Color(0.18, 0.19, 0.24, 1)
                self._c_bg = Ellipse(pos=self.circle_box.pos, size=self.circle_box.size)
            self.circle_box.bind(
                pos=lambda inst, p: setattr(self._c_bg, "pos", p),
                size=lambda inst, s: setattr(self._c_bg, "size", s),
            )

            self.thumb = Image(allow_stretch=True, keep_ratio=True)
            self.play_icon = Widget(size_hint=(None, None), size=(dp(28), dp(28)))
            self.play_icon.bind(pos=self._draw_play, size=self._draw_play)

            self.info_lbl = HindiLabel(
                text
