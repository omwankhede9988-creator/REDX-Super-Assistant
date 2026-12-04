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

Window.clearcolor = (0.04, 0.04, 0.05, 1)
Window.softinput_mode = "pan"


def find_hindi_font():
    base_dir = os.path.dirname(os.path.abspath(__file__))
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
        if path and os.path.exists(path) and os.path.getsize(path) > 10000:
            return path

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
    # यदि देवनागरी .ttf फ़ाइल मौजूद नहीं है, तो डब्बे (□□□□) से बचाने के लिए साफ़ ASCII fallback
    try:
        s.encode("ascii")
        return s
    except UnicodeEncodeError:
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
        if ord(ch) < 128:
            out.append(ch)
        elif ch in trans:
            out.append(trans[ch])
        else:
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
        Label.text.fset(self, _safe_text(val))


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
    return os.path.splitext(path)[1].lower() in (
        ".jpg",
        ".jpeg",
        ".png",
        ".webp",
        ".bmp",
    )


def is_video_file(path):
    if not path:
        return False
    return os.path.splitext(path)[1].lower() in (
        ".mp4",
        ".mkv",
        ".mov",
        ".avi",
        ".webm",
        ".3gp",
        ".m4v",
    )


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
    """Gemini जैसा तीन डॉट (3 Dots) पल्सिंग एनीमेशन।"""

    def __init__(self, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(72), dp(28)), **kwargs)
        self.phase = 0.0
        self._ev = None
        self.bind(pos=self._redraw, size=self._redraw)
        self.start()

    def start(self):
        if self._ev is None:
            self._ev = Clock.schedule_interval(self._tick, 1.0 / 30.0)

    def stop(self):
        if self._ev is not None:
            self._ev.cancel()
            self._ev = None

    def _tick(self, dt):
        self.phase += dt * 7.0
        self._redraw()

    def _redraw(self, *args):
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


class VoiceToggleButton(ButtonBehavior, Widget):
    """स्टॉप और तुरंत दोबारा चालू (Resume) करने का बटन।"""

    def __init__(self, active=True, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(36), dp(36)), **kwargs)
        self.active = active
        self.bind(pos=self._redraw, size=self._redraw)
        Clock.schedule_once(lambda dt: self._redraw(), 0)

    def set_active(self, active):
        self.active = bool(active)
        self._redraw()

    def _redraw(self, *args):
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


class CleanVisualFrame(BoxLayout):
    """फ़ोटो और वीडियो को साफ़ बड़े विज़ुअल फ़्रेम में दिखाता है।"""

    def __init__(self, media_path, height_dp=200, **kwargs):
        super().__init__(
            orientation="vertical",
            size_hint_y=None,
            height=dp(height_dp),
            padding=[dp(6), dp(6)],
            **kwargs,
        )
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

    def _draw_tri(self, inst, *args):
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


class PremiumPlusButton(ButtonBehavior, Widget):
    def __init__(self, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(46), dp(46)), **kwargs)
        self.bind(pos=self._redraw, size=self._redraw)
        Clock.schedule_once(lambda dt: self._redraw(), 0)

    def _redraw(self, *args):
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


class CloseCircleButton(ButtonBehavior, Widget):
    def __init__(self, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(30), dp(30)), **kwargs)
        self.bind(pos=self._redraw, size=self._redraw)
        Clock.schedule_once(lambda dt: self._redraw(), 0)

    def _redraw(self, *args):
        self.canvas.clear()
        cx, cy = self.center_x, self.center_y
        d = dp(5)
        with self.canvas:
            Color(0.22, 0.22, 0.27, 1)
            Ellipse(pos=self.pos, size=self.size)
            Color(1, 0.55, 0.55, 1)
            Line(points=[cx - d, cy - d, cx + d, cy + d], width=dp(1.8))
            Line(points=[cx - d, cy + d, cx + d, cy - d], width=dp(1.8))


class RoundedComposerBar(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(0.11, 0.12, 0.15, 1)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(23)])
            Color(0.25, 0.27, 0.34, 0.7)
            self._border = Line(
                rounded_rectangle=(self.x, self.y, self.width, self.height, dp(23)),
                width=dp(1.0),
            )
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *args):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._border.rounded_rectangle = (
            self.x,
            self.y,
            self.width,
            self.height,
            dp(23),
        )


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
            text="",
            font_size=dp(13),
            color=(0.92, 0.93, 0.97, 1),
            halign="left",
            valign="middle",
        )
        self.info_lbl.bind(size=lambda inst, s: setattr(inst, "text_size", s))

        self.close_btn = CloseCircleButton(on_release=lambda *a: self.on_clear_cb())

        self.add_widget(self.circle_box)
        self.add_widget(self.info_lbl)
        self.add_widget(self.close_btn)

    def _draw_play(self, *args):
        self.play_icon.canvas.clear()
        cx, cy = self.play_icon.center_x, self.play_icon.center_y
        with self.play_icon.canvas:
            Color(0.35, 0.72, 1.0, 1)
            Line(
                points=[
                    cx - dp(6),
                    cy - dp(8),
                    cx + dp(9),
                    cy,
                    cx - dp(6),
                    cy + dp(8),
                    cx - dp(6),
                    cy - dp(8),
                ],
                width=dp(2.0),
                joint="round",
                close=True,
            )

    def show_paths(self, paths):
        if not paths:
            self.hide()
            return
        first = paths[0]
        count = len(paths)
        self.circle_box.clear_widgets()
        if count > 1:
            self.info_lbl.text = f"{count} Media"
            holder = BoxLayout(size_hint=(1, 1))
            holder.add_widget(Widget())
            holder.add_widget(self.play_icon)
            holder.add_widget(Widget())
            self.circle_box.add_widget(holder)
            self._draw_play()
        elif is_image_file(first) and os.path.exists(first):
            self.thumb.source = first
            self.thumb.reload()
            self.circle_box.add_widget(self.thumb)
            self.info_lbl.text = "Photo"
        else:
            holder = BoxLayout(size_hint=(1, 1))
            holder.add_widget(Widget())
            holder.add_widget(self.play_icon)
            holder.add_widget(Widget())
            self.circle_box.add_widget(holder)
            self._draw_play()
            sz = format_size_label(first)
            self.info_lbl.text = f"Video {sz}".strip()

        self.height = dp(80)
        self.opacity = 1

    def hide(self):
        self.thumb.source = ""
        self.info_lbl.text = ""
        self.height = 0
        self.opacity = 0


class ChatBubble(BoxLayout):
    def __init__(
        self,
        text,
        is_user=False,
        media_paths=None,
        show_dots=False,
        progress_text="",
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
            col.add_widget(CleanVisualFrame(p, height_dp=195))

        if text:
            bubble_lbl = HindiLabel(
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
                texture_size=lambda inst, ts: setattr(inst, "height", max(dp(32), ts[1] + dp(12))),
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
            self.pct_lbl = HindiLabel(
                text=progress_text or "0%",
                size_hint=(None, 1),
                width=dp(58),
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

        def _recalc(*a):
            h = dp(28)
            for c in col.children:
                h += c.height + dp(8)
            col.height = max(dp(44), h)
            self.height = col.height + dp(10)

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

    def set_progress(self, pct):
        if self.pct_lbl:
            self.pct_lbl.text = f"{int(pct)}%"

    def stop_dots(self):
        if self.dots:
            self.dots.stop()


class RedxRoot(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=dp(10), spacing=dp(8), **kwargs)
        self.bridge = None
        self.selected_media_paths = []
        self.is_voice_stopped = False
        self.last_spoken_reply = ""
        self._build_ui()
        Clock.schedule_once(self._init_bridge_safe, 0.2)

    def _build_ui(self):
        header = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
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

        right_slot = BoxLayout(size_hint=(None, None), size=(dp(40), dp(40)))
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

        bottom = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))

        self.plus_btn = PremiumPlusButton(on_release=self.on_pick_media)

        self.composer = RoundedComposerBar(padding=[dp(14), dp(2)])
        self.input_box = HindiTextInput(
            hint_text="REDX...",
            multiline=False,
            background_color=(0, 0, 0, 0),
            foreground_color=(1, 1, 1, 1),
            cursor_color=(0.3, 0.65, 1, 1),
            hint_text_color=(0.55, 0.56, 0.63, 1),
            font_size=dp(15),
            padding=[0, dp(12)],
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

        self.add_message(
            "मैं REDX हूँ ओम। तुम्हारे साथ हूँ—स्क्रिप्ट, वीडियो या बात, जो देना है दो।",
            is_user=False,
            speak=True,
        )

    def _on_input_focus(self, instance, focused):
        if focused:
            Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.15)

    def _update_action_btn(self):
        has_text = bool((self.input_box.text or "").strip())
        has_media = bool(self.selected_media_paths)
        self.action_btn.set_mode("send" if (has_text or has_media) else "mic")

    def _on_text_change(self, instance, value):
        self._update_action_btn()

    def _on_action_btn(self, instance):
        if self.action_btn.mode == "send":
            self.on_send(instance)
        else:
            self.on_mic_click(instance)

    def on_toggle_voice(self, instance=None):
        """स्टॉप करने पर चुप करेगा और दोबारा दबाते ही फिर से बोलना शुरू कर देगा।"""
        if not self.is_voice_stopped:
            self.is_voice_stopped = True
            self.voice_toggle_btn.set_active(False)
            if self.bridge and hasattr(self.bridge, "stop_speaking"):
                try:
                    self.bridge.stop_speaking()
                except Exception:
                    pass
        else:
            self.is_voice_stopped = False
            self.voice_toggle_btn.set_active(True)
            txt = self.last_spoken_reply
            if txt:
                self.speak_text(txt)

    def _init_bridge_safe(self, dt):
        for mod_name in ("redx_bridge", "redux_bridge"):
            try:
                mod = __import__(mod_name)
                for cls_name in ("RedxAndroidBridge", "ReduxAndroidBridge", "AndroidBridge", "Bridge"):
                    if hasattr(mod, cls_name):
                        cls = getattr(mod, cls_name)
                        try:
                            self.bridge = cls(self)
                        except TypeError:
                            self.bridge = cls()
                        return
            except Exception:
                pass

    def speak_text(self, text, force_unmute=False):
        if not text:
            return
        if force_unmute:
            self.is_voice_stopped = False
            self.voice_toggle_btn.set_active(True)
        if self.is_voice_stopped:
            return
        self.last_spoken_reply = str(text)
        if self.bridge and hasattr(self.bridge, "speak"):
            try:
                self.bridge.speak(str(text))
            except Exception:
                pass

    def add_message(
        self,
        text,
        is_user=False,
        media_path=None,
        media_paths=None,
        show_dots=False,
        progress_text="",
        speak=False,
    ):
        paths = list(media_paths) if media_paths else ([media_path] if media_path else [])
        bubble = None
        try:
            bubble = ChatBubble(
                text=text,
                is_user=is_user,
                media_paths=paths,
                show_dots=show_dots,
                progress_text=progress_text,
            )
            self.chat_list.add_widget(bubble)
            Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.05)
        except Exception:
            pass

        if not is_user and speak and text:
            # नए जवाब पर आवाज़ अपने आप एक्टिव रहे
            self.is_voice_stopped = False
            self.voice_toggle_btn.set_active(True)
            self.speak_text(text)
        return bubble

    def set_preview(self, file_path):
        if not file_path:
            self.clear_media()
            return
        if file_path not in self.selected_media_paths:
            self.selected_media_paths.append(file_path)
        self.preview_strip.show_paths(self.selected_media_paths)
        self._update_action_btn()

    def set_multi_preview(self, file_paths):
        valid = [p for p in (file_paths or []) if p]
        self.selected_media_paths = valid
        if valid:
            self.preview_strip.show_paths(valid)
        else:
            self.preview_strip.hide()
        self._update_action_btn()

    def clear_media(self):
        self.selected_media_paths = []
        self.preview_strip.hide()
        self._update_action_btn()

    def on_pick_media(self, instance):
        if self.bridge and hasattr(self.bridge, "pick_media"):
            try:
                self.bridge.pick_media()
                return
            except Exception:
                pass

    def on_mic_click(self, instance):
        if self.bridge and hasattr(self.bridge, "start_voice_input"):
            try:
                self.bridge.start_voice_input()
                return
            except Exception:
                pass

    def _run_background_task(self, text, media_list, status_bubble):
        try:
            for pct in (25, 60, 90):
                if status_bubble:
                    Clock.schedule_once(
                        lambda dt, p=pct: status_bubble.set_progress(p), 0
                    )
                time.sleep(0.18)

            if self.bridge and hasattr(self.bridge, "handle_command"):
                self.bridge.handle_command(text, media_list)
            else:
                reply = f"बात समझी ओम: {text or 'मीडिया'}"
                Clock.schedule_once(
                    lambda dt, r=reply: self.add_message(r, is_user=False, speak=True),
                    0,
                )
        except Exception:
            pass
        finally:
            if status_bubble:
                Clock.schedule_once(lambda dt: self._remove_bubble(status_bubble), 0.12)

    def _remove_bubble(self, bubble):
        try:
            bubble.stop_dots()
            if bubble.parent:
                bubble.parent.remove_widget(bubble)
        except Exception:
            pass

    def on_send(self, instance):
        text = (self.input_box.text or "").strip()
        media_list = list(self.selected_media_paths)
        if not text and not media_list:
            return

        self.input_box.text = ""
        self.clear_media()

        self.add_message(text if text else "", is_user=True, media_paths=media_list)

        status_bubble = self.add_message(
            "",
            is_user=False,
            show_dots=True,
            progress_text="0%",
            speak=False,
        )

        threading.Thread(
            target=self._run_background_task,
            args=(text, media_list, status_bubble),
            daemon=True,
        ).start()


class RedxApp(App):
    def build(self):
        try:
            return RedxRoot()
        except Exception:
            err_box = BoxLayout(padding=dp(16))
            err_box.add_widget(
                HindiLabel(
                    text=traceback.format_exc(),
                    color=(1, 0.3, 0.3, 1),
                    font_size=dp(12),
                )
            )
            return err_box


if __name__ == "__main__":
    RedxApp().run()
