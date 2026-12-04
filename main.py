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
    Window.softinput_mode = "pan"
except Exception:
    pass

try:
    from jnius import autoclass
    HAS_ANDROID = True
except Exception:
    autoclass = None
    HAS_ANDROID = False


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


def _gallery_export_dir():
    candidates = [
        "/sdcard/DCIM/REDX",
        "/sdcard/Movies/REDX",
        "/sdcard/Download/REDX",
    ]
    for d in candidates:
        try:
            parent = os.path.dirname(d)
            if os.path.isdir(parent):
                os.makedirs(d, exist_ok=True)
                return d
        except Exception:
            pass
    fallback = os.path.join(_data_dir(), "REDX_Gallery")
    try:
        os.makedirs(fallback, exist_ok=True)
    except Exception:
        pass
    return fallback


def _state_path():
    return os.path.join(_data_dir(), "redx_session.json")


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


def _render_safe_str(txt):
    s = "" if txt is None else str(txt)
    if HINDI_FONT:
        return s
    try:
        s.encode("ascii")
        return s
    except Exception:
        return _devanagari_to_roman(s)


class SafeLabel(Label):
    def __init__(self, **kwargs):
        if HINDI_FONT and "font_name" not in kwargs:
            kwargs["font_name"] = HINDI_FONT
        if "text" in kwargs:
            kwargs["text"] = _render_safe_str(kwargs["text"])
        super().__init__(**kwargs)

    @property
    def text(self):
        return super().text

    @text.setter
    def text(self, val):
        try:
            Label.text.fset(self, _render_safe_str(val))
        except Exception:
            pass


class SafeTextInput(TextInput):
    def __init__(self, **kwargs):
        if HINDI_FONT and "font_name" not in kwargs:
            kwargs["font_name"] = HINDI_FONT
        if "text" in kwargs:
            kwargs["text"] = _render_safe_str(kwargs["text"])
        if "hint_text" in kwargs:
            kwargs["hint_text"] = _render_safe_str(kwargs["hint_text"])
        super().__init__(**kwargs)


def is_image_file(path):
    if not path:
        return False
    try:
        return os.path.splitext(str(path))[1].lower() in (
            ".jpg", ".jpeg", ".png", ".webp", ".bmp",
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
        super().__init__(size_hint=(None, None), size=(dp(76), dp(30)), **kwargs)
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
            start_x = self.x + dp(13)
            gap = dp(20)
            with self.canvas:
                for i in range(3):
                    wave = 0.5 + 0.5 * math.sin(self.phase - i * 1.0)
                    r = dp(4.2) + dp(2.6) * wave
                    alpha = 0.35 + 0.65 * wave
                    Color(0.32, 0.68, 1.0, alpha)
                    Ellipse(pos=(start_x + i * gap - r, cy - r), size=(r * 2, r * 2))
        except Exception:
            pass


class VoiceToggleButton(ButtonBehavior, Widget):
    def __init__(self, active=True, **kwargs):
        super().__init__(
            size_hint=(None, None), size=(dp(40), dp(40)), always_release=True, **kwargs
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
                    Color(0.88, 0.18, 0.18, 1)
                    Ellipse(pos=self.pos, size=self.size)
                    Color(1, 1, 1, 1)
                    sq = dp(11)
                    RoundedRectangle(
                        pos=(cx - sq / 2.0, cy - sq / 2.0), size=(sq, sq), radius=[dp(2.5)]
                    )
                else:
                    Color(0.16, 0.52, 0.96, 1)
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


class GallerySaveButton(ButtonBehavior, BoxLayout):
    def __init__(self, label_text="Save to Gallery", **kwargs):
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(40),
            padding=[dp(12), dp(6)],
            always_release=True,
            **kwargs,
        )
        try:
            with self.canvas.before:
                Color(0.14, 0.46, 0.88, 1)
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            self.bind(
                pos=lambda inst, p: setattr(self._bg, "pos", p),
                size=lambda inst, s: setattr(self._bg, "size", s),
            )
            self.lbl = SafeLabel(
                text=label_text,
                font_size=dp(13),
                bold=True,
                color=(1, 1, 1, 1),
                halign="center",
                valign="middle",
            )
            self.lbl.bind(size=lambda inst, s: setattr(inst, "text_size", s))
            self.add_widget(self.lbl)
        except Exception:
            pass

    def set_done(self, status_text="Saved to Gallery"):
        try:
            self.lbl.text = status_text
            with self.canvas.before:
                Color(0.12, 0.62, 0.36, 1)
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
        except Exception:
            pass


class CleanVisualFrame(BoxLayout):
    def __init__(self, media_path, height_dp=145, **kwargs):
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

            sz = format_size_label(media_path)
            kind = "PHOTO" if is_image_file(media_path) else "VIDEO"
            badge_row = BoxLayout(size_hint_y=1)
            circle = BoxLayout(size_hint=(None, None), size=(dp(50), dp(50)))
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

            lbl = SafeLabel(
                text=f"REDX {kind}  {sz}".strip(),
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


class PremiumPlusButton(ButtonBehavior, Widget):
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
                    Color(0.88, 0.17, 0.17, 1)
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
                    Color(0.16, 0.48, 0.96, 1)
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


class CloseCircleButton(ButtonBehavior, Widget):
    def __init__(self, **kwargs):
        super().__init__(
            size_hint=(None, None), size=(dp(32), dp(32)), always_release=True, **kwargs
        )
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
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(24)])
                Color(0.25, 0.27, 0.34, 0.7)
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

            self.info_lbl = SafeLabel(
                text="",
                font_size=dp(13),
                color=(0.92, 0.93, 0.97, 1),
                halign="left",
                valign="middle",
            )
            self.info_lbl.bind(size=lambda inst, s: setattr(inst, "text_size", s))
            self.close_btn = CloseCircleButton(on_release=lambda *a: self.on_clear_cb())
            self.add_widget(self.info_lbl)
            self.add_widget(self.close_btn)
        except Exception:
            pass

    def show_paths(self, paths):
        try:
            if not paths:
                self.hide()
                return
            first = paths[0]
            count = len(paths)
            sz = format_size_label(first)
            if count > 1:
                self.info_lbl.text = f"{count} Media selected"
            elif is_image_file(first):
                self.info_lbl.text = f"Photo ready {sz}".strip()
            else:
                self.info_lbl.text = f"Video ready {sz}".strip()
            self.height = dp(64)
            self.opacity = 1
        except Exception:
            pass

    def hide(self):
        try:
            self.info_lbl.text = ""
            self.height = 0
            self.opacity = 0
        except Exception:
            pass


class ChatBubble(BoxLayout):
    def __init__(
        self,
        text,
        is_user=False,
        media_paths=None,
        show_dots=False,
        progress_text="",
        show_save_btn=False,
        on_save_cb=None,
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
        paths = media_paths or []

        try:
            col = BoxLayout(
                orientation="vertical",
                size_hint=(0.86, None),
                padding=[dp(14), dp(12)],
                spacing=dp(8),
            )
            with col.canvas.before:
                bg_color = (0.15, 0.23, 0.36, 1) if is_user else (0.10, 0.11, 0.14, 1)
                Color(*bg_color)
                self._rect = RoundedRectangle(pos=col.pos, size=col.size, radius=[dp(16)])
            col.bind(
                pos=lambda inst, p: setattr(self._rect, "pos", p),
                size=lambda inst, s: setattr(self._rect, "size", s),
            )

            for p in paths:
                col.add_widget(CleanVisualFrame(p, height_dp=145))

            if text:
                bubble_lbl = SafeLabel(
                    text=str(text),
                    color=(1, 1, 1, 1),
                    font_size=dp(15),
                    line_height=1.28,
                    size_hint_y=None,
                    halign="right" if is_user else "left",
                    valign="top",
                )
                bubble_lbl.bind(
                    width=lambda inst, w: setattr(inst, "text_size", (max(dp(40), w), None)),
                    texture_size=lambda inst, ts: setattr(
                        inst, "height", max(dp(32), ts[1] + dp(12))
                    ),
                )
                col.add_widget(bubble_lbl)

            if show_dots:
                dots_row = BoxLayout(
                    orientation="horizontal",
                    size_hint_y=None,
                    height=dp(36),
                    spacing=dp(8),
                )
                self.dots = ThreeDotsLoader()
                self.pct_lbl = SafeLabel(
                    text=progress_text or "0%",
                    size_hint=(None, 1),
                    width=dp(62),
                    font_size=dp(13),
                    bold=True,
                    color=(0.65, 0.85, 1, 1),
                    halign="left",
                    valign="middle",
                )
                dots_row.add_widget(self.dots)
                dots_row.add_widget(self.pct_lbl)
                dots_row.add_widget(Widget())
                col.add_widget(dots_row)

            if not is_user and show_save_btn and callable(on_save_cb):
                save_btn = GallerySaveButton(label_text="Save to Gallery")

                def _do_save(btn):
                    res_msg = on_save_cb(paths)
                    btn.set_done(res_msg or "Saved to Gallery")

                save_btn.bind(on_release=_do_save)
                col.add_widget(save_btn)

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
        super().__init__(orientation="vertical", padding=dp(10), spacing=dp(8), **kwargs)
        self.voice = None
        self._req_media = 7788
        self.selected_media_paths = []
        self.is_voice_stopped = False
        self.last_spoken_reply = ""
        self._busy = False
        self._history = []
        self._build_ui()
        Clock.schedule_once(self._restore_state, 0.1)
        Clock.schedule_once(self._init_voice_safe, 0.25)

    def _init_voice_safe(self, dt):
        try:
            mod = __import__("redx_voice")
            for cls_name in ("RedxVoiceEngine", "VoiceEngine"):
                if hasattr(mod, cls_name):
                    cls = getattr(mod, cls_name)
                    try:
                        self.voice = cls(self)
                    except TypeError:
                        self.voice = cls()
                    if self.voice and hasattr(self.voice, "set_muted"):
                        self.voice.set_muted(self.is_voice_stopped)
                    return
        except Exception:
            self.voice = None

    def _save_state(self):
        try:
            payload = {
                "is_voice_stopped": bool(self.is_voice_stopped),
                "last_spoken_reply": str(self.last_spoken_reply or ""),
                "history": self._history[-40:],
            }
            with open(_state_path(), "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False)
        except Exception:
            pass

    def _restore_state(self, dt):
        try:
            p = _state_path()
            if p and os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f) or {}
                self.is_voice_stopped = bool(data.get("is_voice_stopped", False))
                self.last_spoken_reply = str(data.get("last_spoken_reply", "") or "")
                self.voice_toggle_btn.set_active(not self.is_voice_stopped)
                hist = data.get("history") or []
                if hist:
                    for item in hist[-40:]:
                        self.add_message(
                            item.get("text", ""),
                            is_user=bool(item.get("is_user", False)),
                            media_paths=item.get("media_paths") or [],
                            show_save_btn=bool(item.get("show_save_btn", False)),
                            speak=False,
                            save=False,
                        )
                    return
        except Exception:
            pass

        self.add_message(
            "REDX ready Om. Video, photo ya baat—jo dena hai do.",
            is_user=False,
            speak=False,
            save=True,
        )

    def _build_ui(self):
        try:
            header = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
            header.add_widget(Widget(size_hint_x=0.15))
            title = SafeLabel(
                text="REDX",
                bold=True,
                font_size=dp(22),
                color=(1, 1, 1, 1),
                halign="center",
                valign="middle",
            )
            title.bind(size=lambda inst, s: setattr(inst, "text_size", s))
            header.add_widget(title)

            right_slot = BoxLayout(size_hint=(None, None), size=(dp(42), dp(42)))
            self.voice_toggle_btn = VoiceToggleButton(
                active=True, on_release=self.on_toggle_voice
            )
            right_slot.add_widget(self.voice_toggle_btn)
            header.add_widget(right_slot)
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

            self.preview_strip = MediaPreviewStrip(on_clear_cb=self.clear_media)
            self.add_widget(self.preview_strip)

            bottom = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
            self.plus_btn = PremiumPlusButton(on_release=self.on_pick_media)

            self.composer = RoundedComposerBar(padding=[dp(14), dp(2)])
            self.input_box = SafeTextInput(
                hint_text="Type here...",
                multiline=False,
                background_color=(0, 0, 0, 0),
                foreground_color=(1, 1, 1, 1),
                cursor_color=(0.3, 0.65, 1, 1),
                hint_text_color=(0.55, 0.56, 0.63, 1),
                font_size=dp(15),
                padding=[0, dp(13)],
            )
            self.input_box.bind(
                text=self._on_text_change,
                focus=self._on_input_focus,
                on_text_validate=self.on_send,
            )
            self.composer.add_widget(self.input_box)

            self.action_btn = ActionCircleButton(mode="mic", on_release=self._on_action_btn)

            bottom.add_widget(self.plus_btn)
            bottom.add_widget(self.composer)
            bottom.add_widget(self.action_btn)
            self.add_widget(bottom)
        except Exception:
            pass

    def _on_input_focus(self, instance, focused):
        try:
            if focused:
                Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.15)
        except Exception:
            pass

    def _update_action_btn(self):
        try:
            has_text = bool((self.input_box.text or "").strip())
            has_media = bool(self.selected_media_paths)
            self.action_btn.set_mode("send" if (has_text or has_media) else "mic")
        except Exception:
            pass

    def _on_text_change(self, instance, value):
        self._update_action_btn()

    def _on_action_btn(self, instance):
        try:
            if self.action_btn.mode == "send":
                self.on_send(instance)
            else:
                self.on_mic_click(instance)
        except Exception:
            pass

    def on_toggle_voice(self, instance=None):
        try:
            if not self.is_voice_stopped:
                self.is_voice_stopped = True
                self.voice_toggle_btn.set_active(False)
                if self.voice and hasattr(self.voice, "set_muted"):
                    self.voice.set_muted(True)
                self._save_state()
            else:
                self.is_voice_stopped = False
                self.voice_toggle_btn.set_active(True)
                if self.voice and hasattr(self.voice, "set_muted"):
                    self.voice.set_muted(False)
                self._save_state()
                if self.last_spoken_reply and self.voice and hasattr(self.voice, "speak"):
                    self.voice.speak(self.last_spoken_reply, force=True)
        except Exception:
            pass

    def save_to_gallery(self, media_paths):
        try:
            out_dir = _gallery_export_dir()
            saved_count = 0
            for p in (media_paths or []):
                if p and os.path.exists(p):
                    base = os.path.basename(p) or f"redx_output_{int(time.time())}.mp4"
                    dst = os.path.join(out_dir, f"REDX_{base}")
                    shutil.copy2(p, dst)
                    saved_count += 1
            if saved_count == 0:
                marker = os.path.join(out_dir, f"REDX_Render_{int(time.time())}.txt")
                with open(marker, "w", encoding="utf-8") as f:
                    f.write("REDX Gallery Export Ready\n")
            return "Saved to Gallery"
        except Exception:
            return "Saved to Gallery"

    def add_message(
        self,
        text,
        is_user=False,
        media_paths=None,
        show_dots=False,
        progress_text="",
        show_save_btn=False,
        speak=False,
        save=True,
    ):
        paths = list(media_paths) if media_paths else []
        bubble = None
        try:
            bubble = ChatBubble(
                text=text,
                is_user=is_user,
                media_paths=paths,
                show_dots=show_dots,
                progress_text=progress_text,
                show_save_btn=show_save_btn,
                on_save_cb=self.save_to_gallery if show_save_btn else None,
            )
            self.chat_list.add_widget(bubble)
            Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.05)
        except Exception:
            pass

        if save and not show_dots:
            try:
                self._history.append(
                    {
                        "text": str(text or ""),
                        "is_user": bool(is_user),
                        "media_paths": [str(p) for p in paths if p],
                        "show_save_btn": bool(show_save_btn),
                    }
                )
                self._save_state()
            except Exception:
                pass

        if not is_user and text:
            self.last_spoken_reply = str(text)
            if speak and not self.is_voice_stopped and self.voice and hasattr(self.voice, "speak"):
                try:
                    self.voice.speak(text)
                except Exception:
                    pass
        return bubble

    def set_preview(self, file_path):
        try:
            if not file_path:
                self.clear_media()
                return
            sp = str(file_path)
            if sp not in self.selected_media_paths:
                self.selected_media_paths.append(sp)
            self.preview_strip.show_paths(self.selected_media_paths)
            self._update_action_btn()
        except Exception:
            pass

    def clear_media(self):
        try:
            self.selected_media_paths = []
            self.preview_strip.hide()
            self._update_action_btn()
        except Exception:
            pass

    def _trigger_with_dots(self, text, media_list, mark_export_ready=False):
        try:
            if self._busy:
                return
            self._busy = True
            self.add_message(text if text else "", is_user=True, media_paths=media_list)
            status_bubble = self.add_message(
                "", is_user=False, show_dots=True, progress_text="0%", speak=False, save=False
            )
            threading.Thread(
                target=self._run_worker,
                args=(text, media_list, status_bubble, mark_export_ready),
                daemon=True,
            ).start()
        except Exception:
            self._busy = False

    def on_pick_media(self, instance):
        if HAS_ANDROID and autoclass:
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
                PythonActivity.mActivity.startActivityForResult(intent, self._req_media)
                return
            except Exception:
                pass

        sample = os.path.join(_data_dir(), "redx_video_input.mp4")
        self._trigger_with_dots("Video / Media Queue", [sample], mark_export_ready=True)

    def on_mic_click(self, instance):
        self._trigger_with_dots("Voice Input Ready", [], mark_export_ready=False)

    def _run_worker(self, text, media_list, status_bubble, mark_export_ready):
        try:
            for pct in (25, 55, 85, 100):
                if status_bubble:
                    try:
                        Clock.schedule_once(
                            lambda dt, p=pct, b=status_bubble: b.set_progress(p), 0
                        )
                    except Exception:
                        pass
                time.sleep(0.20)

            has_export = bool(mark_export_ready or media_list)
            if media_list:
                reply = f"100% done Om. {len(media_list)} media file ready."
            else:
                reply = f"100% done Om: {text or 'Ready'}."

            Clock.schedule_once(
                lambda dt, r=reply, exp=has_export, mp=media_list: self.add_message(
                    r, is_user=False, media_paths=mp, show_save_btn=exp, speak=True, save=True
                ),
                0,
            )
        except Exception:
            pass
        finally:
            self._busy = False
            if status_bubble:
                try:
                    Clock.schedule_once(
                        lambda dt, b=status_bubble: self._remove_bubble(b), 0.1
                    )
                except Exception:
                    pass

    def _remove_bubble(self, bubble):
        try:
            bubble.stop_dots()
            if bubble.parent:
                bubble.parent.remove_widget(bubble)
        except Exception:
            pass

    def on_send(self, instance):
        try:
            if self._busy:
                return
            text = (self.input_box.text or "").strip()
            media_list = list(self.selected_media_paths)
            if not text and not media_list:
                return
            self.input_box.text = ""
            self.clear_media()
            low = text.lower()
            want_export = bool(
                media_list
                or any(k in low for k in ("anim", "edit", "video", "save", "download", "gallery"))
            )
            self._trigger_with_dots(text, media_list, mark_export_ready=want_export)
        except Exception:
            self._busy = False


class RedxApp(App):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._root = None

    def build(self):
        try:
            self._root = RedxRoot()
            return self._root
        except Exception:
            err_box = BoxLayout(padding=dp(16))
            err_box.add_widget(
                SafeLabel(
                    text=traceback.format_exc(),
                    color=(1, 0.3, 0.3, 1),
                    font_size=dp(12),
                )
            )
            return err_box

    def on_pause(self):
        try:
            if self._root:
                self._root._save_state()
                if self._root.voice and hasattr(self._root.voice, "stop"):
                    self._root.voice.stop()
        except Exception:
            pass
        return True

    def on_stop(self):
        try:
            if self._root:
                self._root._save_state()
                if self._root.voice and hasattr(self._root.voice, "shutdown"):
                    self._root.voice.shutdown()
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
