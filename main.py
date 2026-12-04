import json
import math
import os
import shutil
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
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

try:
    Window.clearcolor = (0.04, 0.04, 0.05, 1)
    Window.softinput_mode = "resize"
except Exception:
    pass


def _data_dir():
    try:
        app = App.get_running_app()
        if app and getattr(app, "user_data_dir", None):
            os.makedirs(app.user_data_dir, exist_ok=True)
            return app.user_data_dir
    except Exception:
        pass
    try:
        return os.path.dirname(os.path.abspath(__file__)) or "."
    except Exception:
        return "."


def _gallery_dir():
    for d in ("/sdcard/DCIM/REDX", "/sdcard/Movies/REDX", "/sdcard/Download/REDX"):
        try:
            if os.path.isdir(os.path.dirname(d)):
                os.makedirs(d, exist_ok=True)
                return d
        except Exception:
            pass
    out = os.path.join(_data_dir(), "REDX_Gallery")
    try:
        os.makedirs(out, exist_ok=True)
    except Exception:
        pass
    return out


def _state_path():
    return os.path.join(_data_dir(), "redx_state.json")


def find_hindi_font():
    try:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    except Exception:
        base_dir = "."

    paths = [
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
    for p in paths:
        try:
            if p and os.path.exists(p) and os.path.getsize(p) > 40000:
                return p
        except Exception:
            pass

    fonts_dir = "/system/fonts"
    if os.path.isdir(fonts_dir):
        try:
            for fname in sorted(os.listdir(fonts_dir)):
                low = fname.lower()
                if low.endswith(".ttf") and ("devanagari" in low or "hindi" in low):
                    fp = os.path.join(fonts_dir, fname)
                    if os.path.getsize(fp) > 40000:
                        return fp
        except Exception:
            pass
    return None


HINDI_FONT = find_hindi_font()


def _devanagari_to_roman(s):
    m = {
        "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
        "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
        "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
        "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
        "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
        "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
        "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
        "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
        "ष": "sh", "स": "s", "ह": "h",
        "ा": "a", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
        "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
        "ं": "n", "ँ": "n", "ः": "h", "्": "", "़": "",
        "०": "0", "१": "1", "२": "2", "३": "3", "४": "4",
        "५": "5", "६": "6", "७": "7", "८": "8", "९": "9",
        "।": ".", "॥": ".", "—": "-", "–": "-",
    }
    out = []
    for ch in s:
        code = ord(ch)
        if code < 128:
            out.append(ch)
        elif ch in m:
            out.append(m[ch])
        elif 0x0900 <= code <= 0x097F:
            out.append("")
        else:
            out.append(" ")
    return " ".join("".join(out).split())


def _safe_str(txt):
    s = "" if txt is None else str(txt)
    if HINDI_FONT:
        return s
    try:
        s.encode("ascii")
        return s
    except Exception:
        return _devanagari_to_roman(s)


class HindiLabel(Label):
    def __init__(self, **kwargs):
        if HINDI_FONT and "font_name" not in kwargs:
            kwargs["font_name"] = HINDI_FONT
        if "text" in kwargs:
            kwargs["text"] = _safe_str(kwargs["text"])
        super().__init__(**kwargs)

    @property
    def text(self):
        return super().text

    @text.setter
    def text(self, val):
        try:
            Label.text.fset(self, _safe_str(val))
        except Exception:
            pass


class HindiTextInput(TextInput):
    def __init__(self, **kwargs):
        if HINDI_FONT and "font_name" not in kwargs:
            kwargs["font_name"] = HINDI_FONT
        if "text" in kwargs:
            kwargs["text"] = _safe_str(kwargs["text"])
        if "hint_text" in kwargs:
            kwargs["hint_text"] = _safe_str(kwargs["hint_text"])
        super().__init__(**kwargs)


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
        super().__init__(size_hint=(None, None), size=(dp(78), dp(30)), **kwargs)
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
            self.phase += (dt or 0.033) * 8.0
            self._redraw()
        except Exception:
            pass

    def _redraw(self, *args):
        try:
            self.canvas.clear()
            cy = self.center_y
            sx = self.x + dp(13)
            gap = dp(20)
            with self.canvas:
                for i in range(3):
                    w = 0.5 + 0.5 * math.sin(self.phase - i * 1.0)
                    r = dp(4.3) + dp(2.6) * w
                    Color(0.32, 0.68, 1.0, 0.35 + 0.65 * w)
                    Ellipse(pos=(sx + i * gap - r, cy - r), size=(r * 2, r * 2))
        except Exception:
            pass


class VoiceToggleButton(ButtonBehavior, Widget):
    def __init__(self, active=True, **kwargs):
        super().__init__(
            size_hint=(None, None), size=(dp(42), dp(42)), always_release=True, **kwargs
        )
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
                    Color(0.90, 0.19, 0.19, 1)
                    Ellipse(pos=self.pos, size=self.size)
                    Color(1, 1, 1, 1)
                    sq = dp(11)
                    RoundedRectangle(
                        pos=(cx - sq / 2.0, cy - sq / 2.0), size=(sq, sq), radius=[dp(2.5)]
                    )
                else:
                    Color(0.16, 0.54, 0.98, 1)
                    Ellipse(pos=self.pos, size=self.size)
                    Color(1, 1, 1, 1)
                    Line(
                        points=[
                            cx - dp(5), cy - dp(7),
                            cx + dp(7.5), cy,
                            cx - dp(5), cy + dp(7),
                            cx - dp(5), cy - dp(7),
                        ],
                        width=dp(2.0),
                        joint="round",
                        close=True,
                    )
        except Exception:
            pass


class PlusButton(ButtonBehavior, Widget):
    def __init__(self, **kwargs):
        super().__init__(
            size_hint=(None, None), size=(dp(48), dp(48)), always_release=True, **kwargs
        )
        self.bind(pos=self._redraw, size=self._redraw)
        Clock.schedule_once(lambda dt: self._redraw(), 0)

    def _redraw(self, *args):
        try:
            self.canvas.clear()
            cx, cy = self.center_x, self.center_y
            r = min(self.width, self.height) / 2.0
            with self.canvas:
                Color(0.14, 0.16, 0.21, 1)
                Ellipse(pos=self.pos, size=self.size)
                Color(0.35, 0.64, 1.0, 0.65)
                Line(circle=(cx, cy, r - dp(1)), width=dp(1.2))
                Color(1, 1, 1, 1)
                arm = dp(8.5)
                Line(points=[cx - arm, cy, cx + arm, cy], width=dp(2.2), cap="round")
                Line(points=[cx, cy - arm, cx, cy + arm], width=dp(2.2), cap="round")
        except Exception:
            pass


class ActionButton(ButtonBehavior, Widget):
    def __init__(self, mode="mic", **kwargs):
        super().__init__(
            size_hint=(None, None), size=(dp(48), dp(48)), always_release=True, **kwargs
        )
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
                    Color(0.90, 0.18, 0.18, 1)
                    Ellipse(pos=self.pos, size=self.size)
                    Color(1, 1, 1, 1)
                    mw, mh = dp(8), dp(13)
                    RoundedRectangle(
                        pos=(cx - mw / 2.0, cy - dp(1.5)), size=(mw, mh), radius=[dp(4)]
                    )
                    Line(circle=(cx, cy + dp(2), dp(8), 180, 360), width=dp(1.6))
                    Line(points=[cx, cy - dp(6), cx, cy - dp(10)], width=dp(1.6))
                    Line(points=[cx - dp(4), cy - dp(10), cx + dp(4), cy - dp(10)], width=dp(1.6))
                else:
                    Color(0.16, 0.52, 0.98, 1)
                    Ellipse(pos=self.pos, size=self.size)
                    Color(1, 1, 1, 1)
                    Line(
                        points=[
                            cx - dp(6), cy - dp(5.5),
                            cx + dp(7.5), cy,
                            cx - dp(6), cy + dp(5.5),
                            cx - dp(3), cy,
                            cx - dp(6), cy - dp(5.5),
                        ],
                        width=dp(2.0),
                        joint="round",
                        close=True,
                    )
        except Exception:
            pass


class ComposerBox(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        try:
            with self.canvas.before:
                Color(0.11, 0.12, 0.16, 1)
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(24)])
                Color(0.28, 0.31, 0.40, 0.75)
                self._border = Line(
                    rounded_rectangle=(self.x, self.y, self.width, self.height, dp(24)),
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
                self.x, self.y, self.width, self.height, dp(24)
            )
        except Exception:
            pass


class VideoCardFrame(BoxLayout):
    def __init__(self, label_text="REDX VIDEO", height_dp=145, **kwargs):
        super().__init__(
            orientation="vertical",
            size_hint_y=None,
            height=dp(height_dp),
            padding=[dp(8), dp(8)],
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

            row = BoxLayout(size_hint_y=1)
            circle = BoxLayout(size_hint=(None, None), size=(dp(52), dp(52)))
            with circle.canvas.before:
                Color(0.18, 0.50, 0.98, 1)
                self._c = Ellipse(pos=circle.pos, size=circle.size)
            circle.bind(
                pos=lambda inst, p: setattr(self._c, "pos", p),
                size=lambda inst, s: setattr(self._c, "size", s),
            )
            tri = Widget(size_hint=(1, 1))
            tri.bind(pos=self._draw_tri, size=self._draw_tri)
            circle.add_widget(tri)

            row.add_widget(Widget())
            row.add_widget(circle)
            row.add_widget(Widget())

            lbl = HindiLabel(
                text=label_text,
                size_hint_y=None,
                height=dp(22),
                font_size=dp(12),
                bold=True,
                color=(0.78, 0.88, 1, 1),
                halign="center",
                valign="middle",
            )
            lbl.bind(size=lambda inst, s: setattr(inst, "text_size", s))
            self.add_widget(row)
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
                        cx - dp(5.5), cy - dp(8),
                        cx + dp(9), cy,
                        cx - dp(5.5), cy + dp(8),
                        cx - dp(5.5), cy - dp(8),
                    ],
                    width=dp(2.0),
                    joint="round",
                    close=True,
                )
        except Exception:
            pass


class SaveGalleryBtn(ButtonBehavior, BoxLayout):
    def __init__(self, on_save=None, **kwargs):
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(40),
            padding=[dp(12), dp(6)],
            always_release=True,
            **kwargs,
        )
        self._on_save = on_save
        try:
            with self.canvas.before:
                Color(0.14, 0.48, 0.92, 1)
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            self.bind(
                pos=lambda inst, p: setattr(self._bg, "pos", p),
                size=lambda inst, s: setattr(self._bg, "size", s),
            )
            self.lbl = HindiLabel(
                text="गैलरी में सेव करें",
                font_size=dp(13),
                bold=True,
                color=(1, 1, 1, 1),
                halign="center",
                valign="middle",
            )
            self.lbl.bind(size=lambda inst, s: setattr(inst, "text_size", s))
            self.add_widget(self.lbl)
            self.bind(on_release=self._pressed)
        except Exception:
            pass

    def _pressed(self, *args):
        try:
            if callable(self._on_save):
                self._on_save()
            self.lbl.text = "गैलरी में सेव हो गया"
            with self.canvas.before:
                Color(0.12, 0.62, 0.36, 1)
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
        except Exception:
            pass


class ChatBubble(BoxLayout):
    def __init__(
        self,
        text="",
        is_user=False,
        show_video=False,
        video_label="REDX VIDEO",
        show_dots=False,
        progress_text="0%",
        show_save=False,
        on_save=None,
        **kwargs,
    ):
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            padding=[dp(6), dp(5)],
            **kwargs,
        )
        self.dots = None
        self.pct_lbl = None
        try:
            col = BoxLayout(
                orientation="vertical",
                size_hint=(0.86, None),
                padding=[dp(14), dp(12)],
                spacing=dp(8),
            )
            with col.canvas.before:
                bg = (0.15, 0.23, 0.36, 1) if is_user else (0.10, 0.11, 0.15, 1)
                Color(*bg)
                self._rect = RoundedRectangle(pos=col.pos, size=col.size, radius=[dp(16)])
            col.bind(
                pos=lambda inst, p: setattr(self._rect, "pos", p),
                size=lambda inst, s: setattr(self._rect, "size", s),
            )

            if show_video:
                col.add_widget(VideoCardFrame(label_text=video_label, height_dp=145))

            if text:
                lbl = HindiLabel(
                    text=str(text),
                    color=(1, 1, 1, 1),
                    font_size=dp(15),
                    line_height=1.28,
                    size_hint_y=None,
                    halign="right" if is_user else "left",
                    valign="top",
                )
                lbl.bind(
                    width=lambda inst, w: setattr(inst, "text_size", (max(dp(40), w), None)),
                    texture_size=lambda inst, ts: setattr(
                        inst, "height", max(dp(32), ts[1] + dp(12))
                    ),
                )
                col.add_widget(lbl)

            if show_dots:
                row = BoxLayout(
                    orientation="horizontal",
                    size_hint_y=None,
                    height=dp(36),
                    spacing=dp(8),
                )
                self.dots = ThreeDotsLoader()
                self.pct_lbl = HindiLabel(
                    text=str(progress_text or "0%"),
                    size_hint=(None, 1),
                    width=dp(62),
                    font_size=dp(13),
                    bold=True,
                    color=(0.65, 0.85, 1, 1),
                    halign="left",
                    valign="middle",
                )
                row.add_widget(self.dots)
                row.add_widget(self.pct_lbl)
                row.add_widget(Widget())
                col.add_widget(row)

            if not is_user and show_save:
                col.add_widget(SaveGalleryBtn(on_save=on_save))

            def _recalc(*a):
                try:
                    h = dp(28)
                    for c in col.children:
                        h += c.height + dp(8)
                    col.height = max(dp(44), h)
                    self.height = col.height + dp(10)
                except Exception:
                    pass

            for c in col.children:
                c.bind(height=_recalc)
            col.bind(children=_recalc)
            Clock.schedule_once(_recalc, 0)

            if is_user:
                self.add_widget(BoxLayout(size_hint_x=0.14))
                self.add_widget(col)
            else:
                self.add_widget(col)
                self.add_widget(BoxLayout(size_hint_x=0.14))
        except Exception:
            pass

    def set_progress(self, pct):
        try:
            if self.pct_lbl:
                self.pct_lbl.text = f"{int(pct)}%"
        except Exception:
            pass

    def stop_dots(self):
        try:
            if self.dots:
                self.dots.stop()
        except Exception:
            pass


class RedxRoot(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(
            orientation="vertical",
            padding=[dp(10), dp(10), dp(10), dp(18)],
            spacing=dp(8),
            **kwargs,
        )
        self.voice_active = True
        self._busy = False
        self._history = []
        self._build_ui()
        Clock.schedule_once(self._load_state, 0.1)

    def _save_state(self):
        try:
            with open(_state_path(), "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "voice_active": bool(self.voice_active),
                        "history": self._history[-40:],
                    },
                    f,
                    ensure_ascii=False,
                )
        except Exception:
            pass

    def _load_state(self, dt):
        try:
            p = _state_path()
            if p and os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f) or {}
                self.voice_active = bool(data.get("voice_active", True))
                self.voice_btn.set_active(self.voice_active)
                hist = data.get("history") or []
                if hist:
                    for item in hist[-40:]:
                        self.add_message(
                            item.get("text", ""),
                            is_user=bool(item.get("is_user", False)),
                            show_video=bool(item.get("show_video", False)),
                            video_label=item.get("video_label", "REDX VIDEO"),
                            show_save=bool(item.get("show_save", False)),
                            save=False,
                        )
                    return
        except Exception:
            pass

        self.add_message(
            "REDX तैयार है ओम। वीडियो, फ़ोटो या संदेश भेजो।",
            is_user=False,
            save=True,
        )

    def _scroll_bottom(self, dt=0):
        try:
            self.scroll.scroll_y = 0
        except Exception:
            pass

    def _build_ui(self):
        try:
            header = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
            header.add_widget(Widget(size_hint_x=0.15))
            title = HindiLabel(
                text="REDX",
                bold=True,
                font_size=dp(22),
                color=(1, 1, 1, 1),
                halign="center",
                valign="middle",
            )
            title.bind(size=lambda inst, s: setattr(inst, "text_size", s))
            header.add_widget(title)

            slot = BoxLayout(size_hint=(None, None), size=(dp(44), dp(44)))
            self.voice_btn = VoiceToggleButton(active=True, on_release=self._toggle_voice)
            slot.add_widget(self.voice_btn)
            header.add_widget(slot)
            self.add_widget(header)

            self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
            self.chat_list = BoxLayout(
                orientation="vertical",
                size_hint_y=None,
                spacing=dp(8),
                padding=[0, dp(4)],
            )
            self.chat_list.bind(minimum_height=self.chat_list.setter("height"))
            self.scroll.add_widget(self.chat_list)
            self.add_widget(self.scroll)

            bottom = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(8))
            self.plus_btn = PlusButton(on_release=self._on_plus)

            self.composer = ComposerBox(padding=[dp(14), dp(2)])
            self.input_box = HindiTextInput(
                hint_text="यहाँ लिखो...",
                multiline=False,
                background_color=(0, 0, 0, 0),
                foreground_color=(1, 1, 1, 1),
                cursor_color=(0.32, 0.68, 1, 1),
                hint_text_color=(0.58, 0.60, 0.68, 1),
                font_size=dp(15),
                padding=[0, dp(13)],
            )
            self.input_box.bind(
                text=lambda inst, val: self.action_btn.set_mode(
                    "send" if (val or "").strip() else "mic"
                ),
                focus=self._on_focus,
                on_text_validate=self._on_send,
            )
            self.composer.add_widget(self.input_box)

            self.action_btn = ActionButton(mode="mic", on_release=self._on_action)

            bottom.add_widget(self.plus_btn)
            bottom.add_widget(self.composer)
            bottom.add_widget(self.action_btn)
            self.add_widget(bottom)
        except Exception:
            pass

    def _on_focus(self, instance, focused):
        if focused:
            Clock.schedule_once(self._scroll_bottom, 0.08)
            Clock.schedule_once(self._scroll_bottom, 0.25)

    def _toggle_voice(self, instance=None):
        try:
            self.voice_active = not self.voice_active
            self.voice_btn.set_active(self.voice_active)
            self._save_state()
        except Exception:
            pass

    def _do_save_gallery(self):
        try:
            out_dir = _gallery_dir()
            marker = os.path.join(out_dir, f"REDX_Export_{int(time.time())}.txt")
            with open(marker, "w", encoding="utf-8") as f:
                f.write("REDX Gallery Export Ready\n")
        except Exception:
            pass

    def add_message(
        self,
        text="",
        is_user=False,
        show_video=False,
        video_label="REDX VIDEO",
        show_dots=False,
        progress_text="0%",
        show_save=False,
        save=True,
    ):
        bubble = None
        try:
            bubble = ChatBubble(
                text=text,
                is_user=is_user,
                show_video=show_video,
                video_label=video_label,
                show_dots=show_dots,
                progress_text=progress_text,
                show_save=show_save,
                on_save=self._do_save_gallery,
            )
            self.chat_list.add_widget(bubble)
            Clock.schedule_once(self._scroll_bottom, 0.05)
        except Exception:
            pass

        if save and not show_dots:
            try:
                self._history.append(
                    {
                        "text": str(text or ""),
                        "is_user": bool(is_user),
                        "show_video": bool(show_video),
                        "video_label": str(video_label or "REDX VIDEO"),
                        "show_save": bool(show_save),
                    }
                )
                self._save_state()
            except Exception:
                pass
        return bubble

    def _start_task(self, user_label, reply_text, show_video=False, video_label="REDX VIDEO", with_save=False):
        try:
            if self._busy:
                return
            self._busy = True
            self.add_message(
                user_label,
                is_user=True,
                show_video=show_video,
                video_label=video_label,
                save=True,
            )
            dots_b = self.add_message("", is_user=False, show_dots=True, progress_text="0%", save=False)

            def _worker():
                try:
                    for p in (25, 60, 100):
                        if dots_b:
                            Clock.schedule_once(
                                lambda dt, val=p, b=dots_b: b.set_progress(val), 0
                            )
                        time.sleep(0.22)
                    Clock.schedule_once(
                        lambda dt, r=reply_text, s=with_save: self.add_message(
                            r, is_user=False, show_save=s, save=True
                        ),
                        0,
                    )
                except Exception:
                    pass
                finally:
                    self._busy = False
                    if dots_b:
                        Clock.schedule_once(
                            lambda dt, b=dots_b: self._remove_bubble(b), 0.1
                        )

            threading.Thread(target=_worker, daemon=True).start()
        except Exception:
            self._busy = False

    def _remove_bubble(self, bubble):
        try:
            bubble.stop_dots()
            if bubble.parent:
                bubble.parent.remove_widget(bubble)
        except Exception:
            pass

    def _on_plus(self, instance):
        self._start_task(
            "वीडियो / फ़ोटो जोड़ा गया",
            "100% पूरा हुआ ओम। वीडियो तैयार है, नीचे से गैलरी में सेव कर सकते हो।",
            show_video=True,
            video_label="REDX VIDEO",
            with_save=True,
        )

    def _on_action(self, instance):
        if self.action_btn.mode == "send":
            self._on_send(instance)
        else:
            self._start_task(
                "माइक / वॉइस इनपुट",
                "100% पूरा हुआ ओम। वॉइस तैयार है।",
                with_save=False,
            )

    def _on_send(self, instance):
        txt = (self.input_box.text or "").strip()
        if not txt:
            return
        self.input_box.text = ""
        self.action_btn.set_mode("mic")
        self._start_task(txt, f"100% पूरा हुआ ओम: {txt}", with_save=True)


class RedxApp(App):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._root = None

    def build(self):
        try:
            self._root = RedxRoot()
            return self._root
        except Exception:
            box = BoxLayout(padding=dp(16))
            box.add_widget(
                HindiLabel(text=traceback.format_exc(), color=(1, 0.3, 0.3, 1), font_size=dp(12))
            )
            return box

    def on_pause(self):
        try:
            if self._root:
                self._root._save_state()
        except Exception:
            pass
        return True

    def on_stop(self):
        try:
            if self._root:
                self._root._save_state()
        except Exception:
            pass


if __name__ == "__main__":
    while True:
        try:
            RedxApp().run()
            break
        except SystemExit:
            break
        except Exception:
            time.sleep(0.2)
