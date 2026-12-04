import json
import math
import os
import shutil
import threading
import time
import traceback
from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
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
    from redx_brain import RedxBrain
except Exception:
    RedxBrain = None

try:
    from jnius import autoclass
    from android import activity as android_activity
    HAS_ANDROID = True
except Exception:
    autoclass = None
    android_activity = None
    HAS_ANDROID = False

Window.clearcolor = (0.04, 0.04, 0.05, 1)
Window.softinput_mode = "pan"


def _base_dir():
    try:
        return os.path.dirname(os.path.abspath(__file__)) or "."
    except Exception:
        return "."


def _data_dir():
    try:
        app = App.get_running_app()
        if app and getattr(app, "user_data_dir", None):
            os.makedirs(app.user_data_dir, exist_ok=True)
            return app.user_data_dir
    except Exception:
        pass
    return _base_dir()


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


def _find_hindi_font():
    base = _base_dir()
    candidates = [
        os.path.join(base, "hindi.ttf"),
        os.path.join(base, "NotoSansDevanagari-Regular.ttf"),
        os.path.join(base, "NotoSansDevanagari-Bold.ttf"),
        os.path.join(base, "assets", "hindi.ttf"),
        os.path.join(base, "assets", "NotoSansDevanagari-Regular.ttf"),
        "/system/fonts/NotoSansDevanagari-Regular.ttf",
        "/system/fonts/NotoSansDevanagariUI-Regular.ttf",
        "/system/fonts/NotoSerifDevanagari-Regular.ttf",
        "/system/fonts/DroidSansDevanagari-Regular.ttf",
    ]
    for p in candidates:
        try:
            if p and os.path.exists(p) and os.path.getsize(p) > 40000:
                return p
        except Exception:
            pass
    if os.path.isdir("/system/fonts"):
        try:
            for fn in sorted(os.listdir("/system/fonts")):
                low = fn.lower()
                if low.endswith(".ttf") and ("devanagari" in low or "hindi" in low):
                    fp = os.path.join("/system/fonts", fn)
                    if os.path.getsize(fp) > 40000:
                        return fp
        except Exception:
            pass
    return None


HINDI_FONT = _find_hindi_font()


def _dev_to_hinglish(s):
    table = {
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
        "।": ".", "॥": ".", "•": "-", "—": "-", "–": "-",
    }
    out = []
    for ch in s:
        code = ord(ch)
        if code < 128:
            out.append(ch)
        elif ch in table:
            out.append(table[ch])
        elif 0x0900 <= code <= 0x097F:
            out.append("")
        else:
            out.append(" ")
    return " ".join("".join(out).split())


def _safe_text(val):
    s = "" if val is None else str(val)
    s = s.replace("\ufffd", "").replace("□", "").replace("▯", "")
    if HINDI_FONT:
        return s
    try:
        s.encode("ascii")
        return s
    except Exception:
        return _dev_to_hinglish(s)


class SafeLabel(Label):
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


class SafeTextInput(TextInput):
    def __init__(self, **kwargs):
        if HINDI_FONT and "font_name" not in kwargs:
            kwargs["font_name"] = HINDI_FONT
        if "text" in kwargs:
            kwargs["text"] = _safe_text(kwargs["text"])
        if "hint_text" in kwargs:
            kwargs["hint_text"] = _safe_text(kwargs["hint_text"])
        super().__init__(**kwargs)


class HindiSpeaker:
    def __init__(self):
        self._tts = None
        self._ready = False
        self._init_android_tts()

    def _init_android_tts(self):
        if not (HAS_ANDROID and autoclass):
            return
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Locale = autoclass("java.util.Locale")
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            ctx = getattr(PythonActivity, "mActivity", None)
            if not ctx:
                return
            engine = TextToSpeech(ctx, None)
            try:
                engine.setLanguage(Locale("hi", "IN"))
            except Exception:
                pass
            self._tts = engine
            self._ready = True
        except Exception:
            self._tts = None
            self._ready = False

    def speak(self, text):
        clean = " ".join(_safe_text(text).split())
        if not clean:
            return
        spoken_txt = clean[:520]
        if self._ready and self._tts is not None:
            try:
                TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
                self._tts.speak(spoken_txt, TextToSpeech.QUEUE_FLUSH, None, "redx_utt")
                return
            except Exception:
                try:
                    self._tts.speak(spoken_txt, 0, None)
                    return
                except Exception:
                    pass
        if HAS_ANDROID and autoclass:
            try:
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                act = getattr(PythonActivity, "mActivity", None)
                if act:
                    def _toast():
                        try:
                            Toast = autoclass("android.widget.Toast")
                            Toast.makeText(act, spoken_txt[:140], Toast.LENGTH_SHORT).show()
                        except Exception:
                            pass
                    act.runOnUiThread(_toast)
            except Exception:
                pass

    def stop(self):
        if self._tts is not None:
            try:
                self._tts.stop()
            except Exception:
                pass

    def shutdown(self):
        if self._tts is not None:
            try:
                self._tts.stop()
                self._tts.shutdown()
            except Exception:
                pass
            self._tts = None
            self._ready = False


class ThreeDotsLoader(Widget):
    def __init__(self, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(76), dp(28)), **kwargs)
        self.phase = 0.0
        self._ev = None
        try:
            self._ev = Clock.schedule_interval(self._tick, 1.0 / 30.0)
            self.bind(pos=self._redraw, size=self._redraw)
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
            self.phase += (dt or 0.033) * 8.5
            self._redraw()
        except Exception:
            pass

    def _redraw(self, *args):
        try:
            self.canvas.clear()
            cy = self.center_y
            sx = self.x + dp(12)
            gap = dp(20)
            with self.canvas:
                for i in range(3):
                    w = 0.5 + 0.5 * math.sin(self.phase - i * 1.0)
                    r = dp(4.2) + dp(2.5) * w
                    Color(0.32, 0.70, 1.0, 0.35 + 0.65 * w)
                    Ellipse(pos=(sx + i * gap - r, cy - r), size=(r * 2, r * 2))
        except Exception:
            pass


class VoiceHeaderBtn(ButtonBehavior, Widget):
    def __init__(self, active=True, **kwargs):
        super().__init__(
            size_hint=(None, None), size=(dp(44), dp(44)), always_release=True, **kwargs
        )
        self.active = active
        try:
            self.bind(pos=self._redraw, size=self._redraw)
            Clock.schedule_once(lambda dt: self._redraw(), 0)
        except Exception:
            pass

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
                else:
                    Color(0.16, 0.54, 0.98, 1)
                Ellipse(pos=self.pos, size=self.size)
                Color(1, 1, 1, 1)
                sq = dp(11)
                RoundedRectangle(
                    pos=(cx - sq / 2.0, cy - sq / 2.0), size=(sq, sq), radius=[dp(2.5)]
                )
        except Exception:
            pass


class ComposerIconBtn(ButtonBehavior, Widget):
    def __init__(self, kind="plus", **kwargs):
        super().__init__(
            size_hint=(None, None), size=(dp(40), dp(40)), always_release=True, **kwargs
        )
        self.kind = kind
        try:
            self.bind(pos=self._redraw, size=self._redraw)
            Clock.schedule_once(lambda dt: self._redraw(), 0)
        except Exception:
            pass

    def set_kind(self, kind):
        if self.kind != kind:
            self.kind = kind
            self._redraw()

    def _redraw(self, *args):
        try:
            self.canvas.clear()
            cx, cy = self.center_x, self.center_y
            with self.canvas:
                if self.kind == "plus":
                    Color(0.16, 0.18, 0.24, 1)
                    Ellipse(pos=(cx - dp(17), cy - dp(17)), size=(dp(34), dp(34)))
                    Color(1, 1, 1, 0.95)
                    arm = dp(7.5)
                    Line(points=[cx - arm, cy, cx + arm, cy], width=dp(2.0), cap="round")
                    Line(points=[cx, cy - arm, cx, cy + arm], width=dp(2.0), cap="round")
                elif self.kind == "mic":
                    Color(0.16, 0.18, 0.24, 1)
                    Ellipse(pos=(cx - dp(17), cy - dp(17)), size=(dp(34), dp(34)))
                    Color(1, 1, 1, 0.95)
                    mw, mh = dp(7), dp(11)
                    RoundedRectangle(
                        pos=(cx - mw / 2.0, cy - dp(1.2)), size=(mw, mh), radius=[dp(3.5)]
                    )
                    Line(circle=(cx, cy + dp(1.8), dp(7), 180, 360), width=dp(1.5))
                    Line(points=[cx, cy - dp(5), cx, cy - dp(8.5)], width=dp(1.5))
                else:
                    Color(0.16, 0.56, 1.0, 1)
                    Ellipse(pos=(cx - dp(17), cy - dp(17)), size=(dp(34), dp(34)))
                    Color(1, 1, 1, 1)
                    Line(
                        points=[
                            cx - dp(5.5), cy - dp(4.5),
                            cx + dp(6.8), cy,
                            cx - dp(5.5), cy + dp(4.5),
                            cx - dp(2.8), cy,
                            cx - dp(5.5), cy - dp(4.5),
                        ],
                        width=dp(2.0),
                        joint="round",
                        close=True,
                    )
        except Exception:
            pass


class PasteChipBtn(ButtonBehavior, BoxLayout):
    def __init__(self, on_paste=None, **kwargs):
        super().__init__(
            orientation="horizontal",
            size_hint=(None, None),
            size=(dp(60), dp(34)),
            padding=[dp(4), dp(2)],
            always_release=True,
            **kwargs,
        )
        self._on_paste = on_paste
        try:
            with self.canvas.before:
                Color(0.18, 0.24, 0.36, 1)
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            self.bind(
                pos=lambda inst, p: setattr(self._bg, "pos", p),
                size=lambda inst, s: setattr(self._bg, "size", s),
            )
            lbl = Label(
                text="Paste",
                font_size=dp(12),
                bold=True,
                color=(0.88, 0.95, 1, 1),
                halign="center",
                valign="middle",
            )
            lbl.bind(size=lambda inst, s: setattr(inst, "text_size", s))
            self.add_widget(lbl)
            self.bind(on_release=self._fire)
        except Exception:
            pass

    def _fire(self, *args):
        if callable(self._on_paste):
            self._on_paste()


class UnifiedComposerCard(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        try:
            with self.canvas.before:
                Color(0.11, 0.12, 0.16, 1)
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(24)])
                Color(0.32, 0.44, 0.66, 0.75)
                self._bd = Line(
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
            self._bd.rounded_rectangle = (
                self.x, self.y, self.width, self.height, dp(24)
            )
        except Exception:
            pass


class SaveGalleryBtn(ButtonBehavior, BoxLayout):
    def __init__(self, on_save=None, **kwargs):
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(38),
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
            self.lbl = SafeLabel(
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


class CopyReplyBtn(ButtonBehavior, BoxLayout):
    def __init__(self, text_to_copy="", on_copied=None, **kwargs):
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(36),
            padding=[dp(12), dp(6)],
            always_release=True,
            **kwargs,
        )
        self._text_to_copy = text_to_copy or ""
        self._on_copied = on_copied
        try:
            with self.canvas.before:
                Color(0.18, 0.24, 0.34, 1)
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            self.bind(
                pos=lambda inst, p: setattr(self._bg, "pos", p),
                size=lambda inst, s: setattr(self._bg, "size", s),
            )
            self.lbl = SafeLabel(
                text="कॉपी करें",
                font_size=dp(13),
                bold=True,
                color=(0.88, 0.95, 1, 1),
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
            if callable(self._on_copied):
                self._on_copied(self._text_to_copy)
            self.lbl.text = "कॉपी हो गया"
            with self.canvas.before:
                Color(0.16, 0.45, 0.32, 1)
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
        except Exception:
            pass


class ChatBubble(BoxLayout):
    def __init__(
        self,
        text="",
        is_user=False,
        photo_path="",
        show_dots=False,
        progress_text="0%",
        show_save=False,
        on_save=None,
        on_copy=None,
        **kwargs,
    ):
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(70),
            padding=[dp(6), dp(5)],
            **kwargs,
        )
        self.dots = None
        self.pct_lbl = None

        try:
            col = BoxLayout(
                orientation="vertical",
                size_hint=(0.86, None),
                height=dp(60),
                padding=[dp(14), dp(12)],
                spacing=dp(8),
            )
            with col.canvas.before:
                bg = (0.16, 0.25, 0.40, 1) if is_user else (0.10, 0.11, 0.15, 1)
                Color(*bg)
                self._rect = RoundedRectangle(pos=col.pos, size=col.size, radius=[dp(16)])
            col.bind(
                pos=lambda inst, p: setattr(self._rect, "pos", p),
                size=lambda inst, s: setattr(self._rect, "size", s),
            )

            if photo_path and os.path.exists(photo_path):
                img = Image(
                    source=photo_path,
                    size_hint_y=None,
                    height=dp(150),
                    allow_stretch=True,
                    keep_ratio=True,
                )
                col.add_widget(img)

            clean_txt = _safe_text(text)
            if clean_txt:
                est_lines = max(
                    1,
                    sum(max(1, math.ceil(len(line) / 28.0)) for line in clean_txt.split("\n")),
                )
                lbl = SafeLabel(
                    text=clean_txt,
                    color=(1, 1, 1, 1),
                    font_size=dp(15),
                    line_height=1.28,
                    size_hint_y=None,
                    height=max(dp(36), dp(22) * est_lines + dp(12)),
                    halign="right" if is_user else "left",
                    valign="top",
                )
                lbl.bind(width=lambda inst, w: setattr(inst, "text_size", (max(dp(60), w), None)))

                def _sync_lbl_h(inst, ts):
                    try:
                        if ts and ts[1] > dp(10):
                            inst.height = max(inst.height, ts[1] + dp(12))
                    except Exception:
                        pass

                lbl.bind(texture_size=_sync_lbl_h)
                col.add_widget(lbl)

            if show_dots:
                row = BoxLayout(
                    orientation="horizontal",
                    size_hint_y=None,
                    height=dp(34),
                    spacing=dp(8),
                )
                self.dots = ThreeDotsLoader()
                self.pct_lbl = SafeLabel(
                    text=str(progress_text or "0%"),
                    size_hint=(None, 1),
                    width=dp(60),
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
                col.add_widget(CopyReplyBtn(text_to_copy=clean_txt, on_copied=on_copy))
                col.add_widget(SaveGalleryBtn(on_save=on_save))

            def _recalc(*a):
                try:
                    h = dp(24)
                    for c in col.children:
                        h += max(dp(24), float(c.height or 0)) + dp(8)
                    col.height = max(dp(52), h)
                    self.height = col.height + dp(10)
                except Exception:
                    pass

            for c in col.children:
                c.bind(height=_recalc)
            col.bind(children=_recalc)
            _recalc()
            Clock.schedule_once(_recalc, 0.05)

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
            padding=[dp(10), dp(10), dp(10), dp(20)],
            spacing=dp(8),
            **kwargs,
        )
        self.voice_active = True
        self._busy = False
        self._history = []
        self._notes = []
        self._req_media = 10101
        self._req_speech = 10102
        self._last_media_path = ""
        self._last_media_name = ""
        self._last_media_kind = ""
        self._pending_photo_path = ""
        self.brain = RedxBrain() if RedxBrain else None
        self.speaker = HindiSpeaker()
        self._build_ui()
        self._bind_events()
        self._show_vip_home()

    def _bind_events(self):
        try:
            Window.bind(keyboard_height=self._on_keyboard_height)
        except Exception:
            pass
        if HAS_ANDROID and android_activity:
            try:
                android_activity.bind(on_activity_result=self._on_activity_result)
            except Exception:
                pass

    def _on_keyboard_height(self, win, kh):
        try:
            kb_dp = float(kh or 0)
            if kb_dp > dp(40):
                self.padding = [dp(10), dp(10), dp(10), max(dp(20), kb_dp + dp(14))]
            else:
                self.padding = [dp(10), dp(10), dp(10), dp(20)]
            Clock.schedule_once(self._scroll_bottom, 0.05)
        except Exception:
            pass

    def _read_clipboard(self):
        try:
            clip = Clipboard.paste()
            if clip and str(clip).strip():
                return str(clip).strip()
        except Exception:
            pass
        if HAS_ANDROID and autoclass:
            try:
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                Context = autoclass("android.content.Context")
                act = getattr(PythonActivity, "mActivity", None)
                if act:
                    cm = act.getSystemService(Context.CLIPBOARD_SERVICE)
                    if cm and cm.hasPrimaryClip():
                        item = cm.getPrimaryClip().getItemAt(0)
                        if item:
                            cs = item.coerceToText(act)
                            if cs and str(cs).strip():
                                return str(cs).strip()
            except Exception:
                pass
        return ""

    def _copy_to_clipboard(self, txt):
        clean = _safe_text(txt or "").strip()
        if not clean:
            return
        try:
            Clipboard.copy(clean)
        except Exception:
            pass
        if HAS_ANDROID and autoclass:
            try:
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                Context = autoclass("android.content.Context")
                ClipData = autoclass("android.content.ClipData")
                act = getattr(PythonActivity, "mActivity", None)
                if act:
                    def _do_copy():
                        try:
                            cm = act.getSystemService(Context.CLIPBOARD_SERVICE)
                            if cm:
                                clip = ClipData.newPlainText("REDX", clean)
                                cm.setPrimaryClip(clip)
                        except Exception:
                            pass
                    act.runOnUiThread(_do_copy)
            except Exception:
                pass

    def _on_paste_clicked(self):
        pasted = self._read_clipboard()
        if not pasted:
            if self.speaker and self.voice_active:
                self.speaker.speak("क्लिपबोर्ड खाली है, पहले टेक्स्ट कॉपी करें")
            return
        current = (self.input_box.text or "").strip()
        combined = f"{current} {pasted}".strip() if current else pasted
        self.input_box.text = combined
        self.input_box.focus = True
        self.action_btn.set_kind("send")

    def _cache_uri_to_file(self, uri, ext=".jpg"):
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            ctx = PythonActivity.mActivity
            resolver = ctx.getContentResolver()
            inp = resolver.openInputStream(uri)
            if not inp:
                return ""
            out_path = os.path.join(_data_dir(), f"redx_picked_{int(time.time())}{ext}")
            buf = bytearray(65536)
            with open(out_path, "wb") as out_f:
                while True:
                    n = inp.read(buf)
                    if n is None or n <= 0:
                        break
                    out_f.write(buf[:n])
            inp.close()
            if os.path.exists(out_path) and os.path.getsize(out_path) > 0:
                return out_path
        except Exception:
            pass
        return ""

    def _extract_media(self, uri):
        mpath = ""
        mname = "REDX_Media"
        mkind = "Media"
        try:
            if not uri:
                return "", mname, mkind
            s = str(uri.toString())
            if s.startswith("file://"):
                p = s[7:]
                if os.path.exists(p):
                    mpath = p
                    mname = os.path.basename(p) or mname
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            ctx = PythonActivity.mActivity
            resolver = ctx.getContentResolver()
            mime = resolver.getType(uri)
            if mime:
                m_low = str(mime).lower()
                if "video" in m_low:
                    mkind = "Video"
                elif "image" in m_low:
                    mkind = "Photo"
            ext = ".mp4" if mkind == "Video" else (".jpg" if mkind == "Photo" else "")
            if mkind == "Photo" and not mpath:
                cached = self._cache_uri_to_file(uri, ext=".jpg")
                if cached:
                    mpath = cached
            if not mpath:
                pfd = resolver.openFileDescriptor(uri, "r")
                if pfd:
                    fd = pfd.detachFd()
                    pfd.close()
                    if fd >= 0:
                        mpath = f"/proc/self/fd/{fd}"
            if not mname or mname == "REDX_Media":
                mname = f"REDX_{mkind}_{int(time.time())}{ext}"
        except Exception:
            pass
        return mpath, mname, mkind

    def _set_top_photo_bar(self, photo_path, caption=""):
        self.attach_bar.clear_widgets()
        if photo_path and os.path.exists(photo_path):
            self.attach_bar.height = dp(64)
            thumb = Image(
                source=photo_path,
                size_hint=(None, None),
                size=(dp(52), dp(52)),
                allow_stretch=True,
                keep_ratio=True,
            )
            lbl = SafeLabel(
                text=caption or "फ़ोटो जुड़ गई है। लिखें या बोलें।",
                font_size=dp(12),
                color=(0.82, 0.90, 1, 1),
                halign="left",
                valign="middle",
            )
            lbl.bind(size=lambda inst, s: setattr(inst, "text_size", s))
            self.attach_bar.add_widget(thumb)
            self.attach_bar.add_widget(lbl)
        else:
            self.attach_bar.height = dp(0)

    def _on_activity_result(self, request_code, result_code, intent):
        try:
            if request_code == self._req_media and intent:
                uri = intent.getData()
                mp, mn, mk = self._extract_media(uri)
                self._last_media_path = mp
                self._last_media_name = mn
                self._last_media_kind = mk
                if self.brain and hasattr(self.brain, "set_media"):
                    try:
                        self.brain.set_media(path=mp, name=mn, kind=mk)
                    except Exception:
                        pass
                if mk == "Photo" and mp and os.path.exists(mp):
                    self._pending_photo_path = mp
                    Clock.schedule_once(
                        lambda dt, p=mp, n=mn: self._set_top_photo_bar(p, f"फ़ोटो: {n}"),
                        0,
                    )
                Clock.schedule_once(
                    lambda dt, p=mp, n=mn, k=mk: self._run_video_process(
                        f"{k}: {n}",
                        self._build_reply("मीडिया तैयार करें", p, n, k),
                        photo_path=(p if k == "Photo" else ""),
                    ),
                    0,
                )
            elif request_code == self._req_speech and result_code == -1 and intent:
                RecognizerIntent = autoclass("android.speech.RecognizerIntent")
                matches = intent.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
                spoken = ""
                if matches and matches.size() > 0:
                    spoken = str(matches.get(0) or "").strip()
                if spoken:
                    Clock.schedule_once(
                        lambda dt, sp=spoken: self._handle_spoken_text(sp),
                        0,
                    )
        except Exception:
            pass

    def _handle_spoken_text(self, spoken):
        clean_spoken = " ".join((spoken or "").split())
        if not clean_spoken:
            return
        self._notes.append(clean_spoken)
        self._notes = self._notes[-120:]
        p_path = self._pending_photo_path
        self._pending_photo_path = ""
        self._set_top_photo_bar("")
        if self._is_video_request(clean_spoken) or p_path:
            self._run_video_process(
                clean_spoken,
                self._build_reply(
                    clean_spoken,
                    p_path,
                    self._last_media_name,
                    "Photo" if p_path else self._last_media_kind,
                ),
                photo_path=p_path,
            )
        else:
            self.add_message(clean_spoken, is_user=True, save=True)
            self.add_message(
                self._build_reply(clean_spoken),
                is_user=False,
                show_save=True,
                save=True,
                speak=True,
            )

    def _open_media_picker(self):
        if not (HAS_ANDROID and autoclass):
            return False
        try:
            Intent = autoclass("android.content.Intent")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            act = getattr(PythonActivity, "mActivity", None)
            if not act:
                return False
            intent = Intent(Intent.ACTION_GET_CONTENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType("*/*")
            act.startActivityForResult(intent, self._req_media)
            return True
        except Exception:
            return False

    def _open_hindi_mic(self):
        if not (HAS_ANDROID and autoclass):
            return False
        try:
            Intent = autoclass("android.content.Intent")
            RecognizerIntent = autoclass("android.speech.RecognizerIntent")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            act = getattr(PythonActivity, "mActivity", None)
            if not act:
                return False
            intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            intent.putExtra(
                RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                RecognizerIntent.LANGUAGE_MODEL_FREE_FORM,
            )
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "hi-IN")
            intent.putExtra(RecognizerIntent.EXTRA_PROMPT, "REDX में बोलो...")
            act.startActivityForResult(intent, self._req_speech)
            return True
        except Exception:
            return False

    def _build_reply(self, user_text, mpath="", mname="", mkind=""):
        if self.brain and hasattr(self.brain, "process_request"):
            try:
                out = self.brain.process_request(
                    user_text=user_text,
                    media_path=mpath or self._last_media_path,
                    media_name=mname or self._last_media_name,
                    media_kind=mkind or self._last_media_kind,
                )
                if out and str(out).strip():
                    return _safe_text(out).strip()
            except Exception:
                pass
        return _safe_text(f"REDX तैयार है: {user_text or 'कहानी व मीडिया प्लान'}")

    def _save_all_data(self):
        try:
            with open(_state_path(), "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "voice_active": bool(self.voice_active),
                        "notes": self._notes[-120:],
                        "history": self._history[-120:],
                    },
                    f,
                    ensure_ascii=False,
                )
            out_dir = _gallery_dir()
            if self._last_media_path and os.path.exists(self._last_media_path):
                ext = ".mp4" if "video" in (self._last_media_kind or "").lower() else ".jpg"
                base = self._last_media_name or f"REDX_{int(time.time())}{ext}"
                dst = os.path.join(out_dir, f"REDX_{base}")
                shutil.copy2(self._last_media_path, dst)
            else:
                marker = os.path.join(out_dir, f"REDX_Save_{int(time.time())}.txt")
                with open(marker, "w", encoding="utf-8") as mf:
                    mf.write("REDX स्टूडियो सेव तैयार\n")
        except Exception:
            pass

    def _show_vip_home(self):
        try:
            p = _state_path()
            if p and os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f) or {}
                self.voice_active = bool(data.get("voice_active", True))
                self.voice_btn.set_active(self.voice_active)
                self._notes = list(data.get("notes") or [])[-120:]
        except Exception:
            pass

        self.add_message(
            "REDX स्टूडियो तैयार है। '+' से फ़ोटो/वीडियो लाओ, 'Paste' से स्क्रिप्ट डालो, या बोलकर/लिखकर अपनी कहानी बताओ।",
            is_user=False,
            show_save=False,
            save=False,
            speak=False,
        )

    def _scroll_bottom(self, dt=0):
        try:
            self.scroll.scroll_y = 0
        except Exception:
            pass

    def _build_ui(self):
        header = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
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

        slot = BoxLayout(size_hint=(None, None), size=(dp(46), dp(46)))
        self.voice_btn = VoiceHeaderBtn(active=True, on_release=self._on_voice_header)
        slot.add_widget(self.voice_btn)
        header.add_widget(slot)
        self.add_widget(header)

        self.attach_bar = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(0),
            padding=[dp(8), dp(4)],
            spacing=dp(8),
        )
        self.add_widget(self.attach_bar)

        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.chat_list = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(10),
            padding=[0, dp(6)],
        )
        self.chat_list.bind(minimum_height=self.chat_list.setter("height"))
        self.scroll.add_widget(self.chat_list)
        self.add_widget(self.scroll)

        self.composer = UnifiedComposerCard(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(54),
            padding=[dp(8), dp(6)],
            spacing=dp(6),
        )
        self.plus_btn = ComposerIconBtn(kind="plus", on_release=self._on_plus)
        self.input_box = SafeTextInput(
            hint_text="स्क्रिप्ट लिखें या बोलें...",
            multiline=True,
            allow_copy=True,
            background_color=(0, 0, 0, 0),
            foreground_color=(1, 1, 1, 1),
            cursor_color=(0.24, 0.68, 1.0, 1),
            hint_text_color=(0.56, 0.59, 0.67, 1),
            font_size=dp(15),
            padding=[dp(6), dp(10)],
        )
        self.input_box.bind(
            text=self._on_input_text,
            focus=self._on_focus,
        )
        self.paste_btn = PasteChipBtn(on_paste=self._on_paste_clicked)
        self.action_btn = ComposerIconBtn(kind="mic", on_release=self._on_action)

        self.composer.add_widget(self.plus_btn)
        self.composer.add_widget(self.input_box)
        self.composer.add_widget(self.paste_btn)
        self.composer.add_widget(self.action_btn)
        self.add_widget(self.composer)

    def _on_input_text(self, instance, val):
        s = val or ""
        if "\n" in s:
            cleaned = " ".join(s.split()).strip()
            self.input_box.text = ""
            self.action_btn.set_kind("mic")
            if cleaned or self._pending_photo_path:
                self._submit_text_or_photo(cleaned)
            return
        self.action_btn.set_kind("send" if s.strip() else "mic")

    def _on_focus(self, instance, focused):
        if focused:
            Clock.schedule_once(self._scroll_bottom, 0.06)
            Clock.schedule_once(self._scroll_bottom, 0.22)

    def _on_voice_header(self, instance=None):
        if self.speaker:
            self.speaker.stop()
        self.voice_active = not self.voice_active
        self.voice_btn.set_active(self.voice_active)
        if self.voice_active and self.speaker:
            self.speaker.speak("REDX आवाज़ चालू है")
        self._save_all_data()

    def add_message(
        self,
        text="",
        is_user=False,
        photo_path="",
        show_dots=False,
        progress_text="0%",
        show_save=False,
        save=True,
        speak=False,
    ):
        bubble = ChatBubble(
            text=text,
            is_user=is_user,
            photo_path=photo_path,
            show_dots=show_dots,
            progress_text=progress_text,
            show_save=show_save,
            on_save=self._save_all_data,
            on_copy=self._copy_to_clipboard,
        )
        self.chat_list.add_widget(bubble)
        Clock.schedule_once(self._scroll_bottom, 0.05)

        clean_t = _safe_text(text)
        if not is_user and speak and clean_t.strip() and self.voice_active and self.speaker:
            self.speaker.speak(clean_t)

        if save and not show_dots and (clean_t.strip() or (photo_path and os.path.exists(photo_path))):
            self._history.append(
                {
                    "text": clean_t,
                    "is_user": bool(is_user),
                    "photo_path": str(photo_path or ""),
                    "show_save": bool(show_save),
                }
            )
            self._save_all_data()
        return bubble

    def _run_video_process(self, user_label, reply_text, photo_path=""):
        if self._busy:
            return
        self._busy = True
        self.add_message(user_label, is_user=True, photo_path=photo_path, save=True)
        dots_b = self.add_message("", is_user=False, show_dots=True, progress_text="0%", save=False)

        def _worker():
            try:
                for p in (30, 65, 100):
                    Clock.schedule_once(lambda dt, val=p, b=dots_b: b.set_progress(val), 0)
                    time.sleep(0.22)
                Clock.schedule_once(
                    lambda dt, r=reply_text: self.add_message(
                        r, is_user=False, show_save=True, save=True, speak=True
                    ),
                    0,
                )
            except Exception:
                pass
            finally:
                self._busy = False
                Clock.schedule_once(lambda dt, b=dots_b: self._remove_bubble(b), 0.1)

        threading.Thread(target=_worker, daemon=True).start()

    def _remove_bubble(self, bubble):
        try:
            bubble.stop_dots()
            if bubble.parent:
                bubble.parent.remove_widget(bubble)
        except Exception:
            pass

    def _is_video_request(self, txt):
        low = (txt or "").lower()
        return any(
            k in low
            for k in (
                "video", "वीडियो", "photo", "फ़ोटो", "फोटो", "edit", "एडिट",
                "cut", "काट", "trim", "anim", "एनीमेशन", "reel", "short",
                "dub", "voice", "bgm", "script", "स्क्रिप्ट", "बनाओ", "कहानी",
            )
        )

    def _on_plus(self, instance):
        if self._open_media_picker():
            return
        self._run_video_process(
            "मीडिया जोड़ा गया",
            self._build_reply("वीडियो / फ़ोटो तैयार करें", "", "REDX_मीडिया.mp4", "Video"),
        )

    def _on_action(self, instance):
        if self.action_btn.kind == "send":
            self._on_send(instance)
        else:
            if self._open_hindi_mic():
                return
            self._run_video_process(
                "आवाज़ से निर्देश",
                self._build_reply("आवाज़ से एडिट / एनीमेशन निर्देश"),
            )

    def _submit_text_or_photo(self, txt):
        if txt:
            self._notes.append(txt)
            self._notes = self._notes[-120:]

        p_path = self._pending_photo_path
        self._pending_photo_path = ""
        self._set_top_photo_bar("")

        if self._is_video_request(txt) or p_path:
            self._run_video_process(
                txt or "फ़ोटो निर्देश",
                self._build_reply(
                    txt or "फ़ोटो एडिट / एनीमेशन",
                    p_path,
                    self._last_media_name,
                    "Photo" if p_path else self._last_media_kind,
                ),
                photo_path=p_path,
            )
        else:
            self.add_message(txt, is_user=True, save=True)
            self.add_message(
                self._build_reply(txt),
                is_user=False,
                show_save=True,
                save=True,
                speak=True,
            )

    def _on_send(self, instance):
        raw = self.input_box.text or ""
        txt = " ".join(raw.split())
        if not txt and not self._pending_photo_path:
            return
        self.input_box.text = ""
        self.action_btn.set_kind("mic")
        self._submit_text_or_photo(txt)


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
                SafeLabel(text=traceback.format_exc(), color=(1, 0.3, 0.3, 1), font_size=dp(12))
            )
            return box

    def on_pause(self):
        try:
            if self._root:
                self._root._save_all_data()
                if self._root.speaker:
                    self._root.speaker.stop()
        except Exception:
            pass
        return True

    def on_stop(self):
        try:
            if self._root:
                self._root._save_all_data()
                if self._root.speaker:
                    self._root.speaker.shutdown()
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
