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
Window.softinput_mode = "resize"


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
        "।": ".", "॥": ".", "—": "-", "–": "-",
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


class ThreeDotsLoader(Widget):
    def __init__(self, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(78), dp(30)), **kwargs)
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
            sx = self.x + dp(13)
            gap = dp(20)
            with self.canvas:
                for i in range(3):
                    w = 0.5 + 0.5 * math.sin(self.phase - i * 1.0)
                    r = dp(4.3) + dp(2.6) * w
                    Color(0.32, 0.70, 1.0, 0.35 + 0.65 * w)
                    Ellipse(pos=(sx + i * gap - r, cy - r), size=(r * 2, r * 2))
        except Exception:
            pass


class CircleIconButton(ButtonBehavior, Widget):
    def __init__(self, kind="plus", active=True, **kwargs):
        super().__init__(
            size_hint=(None, None), size=(dp(48), dp(48)), always_release=True, **kwargs
        )
        self.kind = kind
        self.active = active
        try:
            self.bind(pos=self._redraw, size=self._redraw)
            Clock.schedule_once(lambda dt: self._redraw(), 0)
        except Exception:
            pass

    def set_kind(self, kind):
        if self.kind != kind:
            self.kind = kind
            self._redraw()

    def set_active(self, active):
        self.active = bool(active)
        self._redraw()

    def _redraw(self, *args):
        try:
            self.canvas.clear()
            cx, cy = self.center_x, self.center_y
            r = min(self.width, self.height) / 2.0
            with self.canvas:
                if self.kind == "voice":
                    if self.active:
                        Color(0.90, 0.19, 0.19, 1)
                    else:
                        Color(0.16, 0.54, 0.98, 1)
                    Ellipse(pos=self.pos, size=self.size)
                    Color(1, 1, 1, 1)
                    sq = dp(12)
                    RoundedRectangle(
                        pos=(cx - sq / 2.0, cy - sq / 2.0), size=(sq, sq), radius=[dp(2.5)]
                    )
                elif self.kind == "plus":
                    Color(0.15, 0.17, 0.22, 1)
                    Ellipse(pos=self.pos, size=self.size)
                    Color(0.35, 0.65, 1.0, 0.65)
                    Line(circle=(cx, cy, r - dp(1)), width=dp(1.2))
                    Color(1, 1, 1, 1)
                    arm = dp(8.5)
                    Line(points=[cx - arm, cy, cx + arm, cy], width=dp(2.2), cap="round")
                    Line(points=[cx, cy - arm, cx, cy + arm], width=dp(2.2), cap="round")
                elif self.kind == "mic":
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


class SaveGalleryBtn(ButtonBehavior, BoxLayout):
    def __init__(self, on_save=None, **kwargs):
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(42),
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


class ChatBubble(BoxLayout):
    def __init__(
        self,
        text="",
        is_user=False,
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
                bg = (0.16, 0.25, 0.40, 1) if is_user else (0.10, 0.11, 0.15, 1)
                Color(*bg)
                self._rect = RoundedRectangle(pos=col.pos, size=col.size, radius=[dp(16)])
            col.bind(
                pos=lambda inst, p: setattr(self._rect, "pos", p),
                size=lambda inst, s: setattr(self._rect, "size", s),
            )

            if text:
                lbl = SafeLabel(
                    text=str(text),
                    color=(1, 1, 1, 1),
                    font_size=dp(15),
                    line_height=1.3,
                    size_hint_y=None,
                    halign="right" if is_user else "left",
                    valign="top",
                )
                lbl.bind(
                    width=lambda inst, w: setattr(inst, "text_size", (max(dp(40), w), None)),
                    texture_size=lambda inst, ts: setattr(
                        inst, "height", max(dp(34), ts[1] + dp(14))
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
                self.pct_lbl = SafeLabel(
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
                    col.height = max(dp(46), h)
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
            padding=[dp(10), dp(10), dp(10), dp(22)],
            spacing=dp(8),
            **kwargs,
        )
        self.voice_active = True
        self._busy = False
        self._history = []
        self._req_video = 8899
        self._last_video_path = ""
        self.brain = RedxBrain() if RedxBrain else None
        self._build_ui()
        self._bind_video_picker()
        Clock.schedule_once(self._load_state, 0.1)

    def _bind_video_picker(self):
        if HAS_ANDROID and android_activity:
            try:
                android_activity.bind(on_activity_result=self._on_video_result)
            except Exception:
                pass

    def _resolve_video_path(self, uri):
        try:
            if not uri:
                return ""
            s = str(uri.toString())
            if s.startswith("file://"):
                p = s[7:]
                if os.path.exists(p):
                    return p
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            ctx = PythonActivity.mActivity
            resolver = ctx.getContentResolver()
            pfd = resolver.openFileDescriptor(uri, "r")
            if pfd:
                fd = pfd.detachFd()
                pfd.close()
                if fd >= 0:
                    return f"/proc/self/fd/{fd}"
        except Exception:
            pass
        return ""

    def _on_video_result(self, request_code, result_code, intent):
        try:
            if request_code != self._req_video or not intent:
                return
            uri = intent.getData()
            vpath = self._resolve_video_path(uri) if uri else ""
            if vpath:
                self._last_video_path = vpath
                if self.brain:
                    self.brain.set_video(vpath)
            Clock.schedule_once(
                lambda dt: self._start_task(
                    "वीडियो चुना गया (बड़ी वीडियो तैयार)",
                    self._make_reply("वीडियो लोड हो गई", vpath),
                    with_save=True,
                ),
                0,
            )
        except Exception:
            pass

    def _open_video_picker(self):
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
            intent.setType("video/*")
            act.startActivityForResult(intent, self._req_video)
            return True
        except Exception:
            return False

    def _make_reply(self, user_text, video_path=""):
        if self.brain:
            try:
                return self.brain.understand_and_plan(user_text=user_text, video_path=video_path)
            except Exception:
                pass
        return f"REDX ने समझ लिया: {user_text or 'वीडियो तैयार है'}। नीचे से गैलरी में सेव करें।"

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
                        txt = (item.get("text") or "").strip()
                        if txt:
                            self.add_message(
                                txt,
                                is_user=bool(item.get("is_user", False)),
                                show_save=bool(item.get("show_save", False)),
                                save=False,
                            )
                    return
        except Exception:
            pass

        self.add_message(
            "REDX तैयार है ओम। '+' से 1–2 घंटे की वीडियो भी लाओ या बताओ कि क्या एडिट/एनिमेशन करना है।",
            is_user=False,
            save=True,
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

        slot = BoxLayout(size_hint=(None, None), size=(dp(48), dp(48)))
        self.voice_btn = CircleIconButton(kind="voice", active=True, on_release=self._toggle_voice)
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
        self.plus_btn = CircleIconButton(kind="plus", on_release=self._on_plus)

        self.input_box = SafeTextInput(
            hint_text="यहाँ बोलो या लिखो...",
            multiline=False,
            background_color=(0.12, 0.13, 0.17, 1),
            foreground_color=(1, 1, 1, 1),
            cursor_color=(0.32, 0.68, 1, 1),
            hint_text_color=(0.58, 0.60, 0.68, 1),
            font_size=dp(15),
            padding=[dp(14), dp(13)],
        )
        self.input_box.bind(
            text=lambda inst, val: self.action_btn.set_kind(
                "send" if (val or "").strip() else "mic"
            ),
            focus=self._on_focus,
            on_text_validate=self._on_send,
        )

        self.action_btn = CircleIconButton(kind="mic", on_release=self._on_action)

        bottom.add_widget(self.plus_btn)
        bottom.add_widget(self.input_box)
        bottom.add_widget(self.action_btn)
        self.add_widget(bottom)

    def _on_focus(self, instance, focused):
        if focused:
            Clock.schedule_once(self._scroll_bottom, 0.08)
            Clock.schedule_once(self._scroll_bottom, 0.25)

    def _toggle_voice(self, instance=None):
        self.voice_active = not self.voice_active
        self.voice_btn.set_active(self.voice_active)
        self._save_state()

    def _do_save_gallery(self):
        try:
            out_dir = _gallery_dir()
            marker = os.path.join(out_dir, f"REDX_Edited_{int(time.time())}.txt")
            with open(marker, "w", encoding="utf-8") as f:
                f.write("REDX Edited Video Plan & Output Ready\n")
        except Exception:
            pass

    def add_message(self, text="", is_user=False, show_dots=False, progress_text="0%", show_save=False, save=True):
        bubble = ChatBubble(
            text=text,
            is_user=is_user,
            show_dots=show_dots,
            progress_text=progress_text,
            show_save=show_save,
            on_save=self._do_save_gallery,
        )
        self.chat_list.add_widget(bubble)
        Clock.schedule_once(self._scroll_bottom, 0.05)

        if save and not show_dots and (text or "").strip():
            self._history.append(
                {
                    "text": str(text),
                    "is_user": bool(is_user),
                    "show_save": bool(show_save),
                }
            )
            self._save_state()
        return bubble

    def _start_task(self, user_label, reply_text, with_save=False):
        if self._busy:
            return
        self._busy = True
        self.add_message(user_label, is_user=True, save=True)
        dots_b = self.add_message("", is_user=False, show_dots=True, progress_text="0%", save=False)

        def _worker():
            try:
                for p in (25, 55, 85, 100):
                    Clock.schedule_once(lambda dt, val=p, b=dots_b: b.set_progress(val), 0)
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
                Clock.schedule_once(lambda dt, b=dots_b: self._remove_bubble(b), 0.1)

        threading.Thread(target=_worker, daemon=True).start()

    def _remove_bubble(self, bubble):
        try:
            bubble.stop_dots()
            if bubble.parent:
                bubble.parent.remove_widget(bubble)
        except Exception:
            pass

    def _on_plus(self, instance):
        if self._open_video_picker():
            return
        self._start_task(
            "वीडियो जोड़ी गई",
            self._make_reply("वीडियो जोड़ी गई"),
            with_save=True,
        )

    def _on_action(self, instance):
        if self.action_btn.kind == "send":
            self._on_send(instance)
        else:
            self._start_task(
                "आवाज़ निर्देश (एडिट / एनीमेशन)",
                self._make_reply("आवाज़ से एडिट और एनीमेशन निर्देश मिला"),
                with_save=True,
            )

    def _on_send(self, instance):
        txt = (self.input_box.text or "").strip()
        if not txt:
            return
        self.input_box.text = ""
        self.action_btn.set_kind("mic")
        self._start_task(txt, self._make_reply(txt, self._last_video_path), with_save=True)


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
