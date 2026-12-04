import json
import math
import os
import threading
import time
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Rectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

Window.clearcolor = (0.04, 0.04, 0.05, 1)
Window.softinput_mode = "resize"


def _data_dir():
    try:
        app = App.get_running_app()
        if app and getattr(app, "user_data_dir", None):
            os.makedirs(app.user_data_dir, exist_ok=True)
            return app.user_data_dir
    except Exception:
        pass
    return os.path.dirname(os.path.abspath(__file__)) or "."


def _gallery_dir():
    for d in ("/sdcard/DCIM/REDX", "/sdcard/Movies/REDX", "/sdcard/Download/REDX"):
        try:
            if os.path.isdir(os.path.dirname(d)):
                os.makedirs(d, exist_ok=True)
                return d
        except Exception:
            pass
    out = os.path.join(_data_dir(), "REDX_Gallery")
    os.makedirs(out, exist_ok=True)
    return out


def _state_path():
    return os.path.join(_data_dir(), "redx_state.json")


class ThreeDotsLoader(Widget):
    def __init__(self, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(76), dp(30)), **kwargs)
        self.phase = 0.0
        self._ev = Clock.schedule_interval(self._tick, 1.0 / 30.0)
        self.bind(pos=self._redraw, size=self._redraw)

    def stop(self):
        if self._ev is not None:
            self._ev.cancel()
            self._ev = None

    def _tick(self, dt):
        self.phase += (dt or 0.033) * 8.0
        self._redraw()

    def _redraw(self, *args):
        self.canvas.clear()
        cy = self.center_y
        sx = self.x + dp(13)
        gap = dp(20)
        with self.canvas:
            for i in range(3):
                w = 0.5 + 0.5 * math.sin(self.phase - i * 1.0)
                r = dp(4.2) + dp(2.5) * w
                Color(0.32, 0.68, 1.0, 0.35 + 0.65 * w)
                Ellipse(pos=(sx + i * gap - r, cy - r), size=(r * 2, r * 2))


class CircleIconButton(ButtonBehavior, Widget):
    def __init__(self, kind="plus", active=True, **kwargs):
        super().__init__(
            size_hint=(None, None), size=(dp(48), dp(48)), always_release=True, **kwargs
        )
        self.kind = kind
        self.active = active
        self.bind(pos=self._redraw, size=self._redraw)
        Clock.schedule_once(lambda dt: self._redraw(), 0)

    def set_kind(self, kind):
        if self.kind != kind:
            self.kind = kind
            self._redraw()

    def set_active(self, active):
        self.active = bool(active)
        self._redraw()

    def _redraw(self, *args):
        self.canvas.clear()
        cx, cy = self.center_x, self.center_y
        with self.canvas:
            if self.kind == "voice":
                if self.active:
                    Color(0.90, 0.19, 0.19, 1)
                else:
                    Color(0.16, 0.54, 0.98, 1)
                Ellipse(pos=self.pos, size=self.size)
                Color(1, 1, 1, 1)
                sq = dp(12)
                Rectangle(pos=(cx - sq / 2.0, cy - sq / 2.0), size=(sq, sq))
            elif self.kind == "plus":
                Color(0.16, 0.18, 0.24, 1)
                Ellipse(pos=self.pos, size=self.size)
                Color(1, 1, 1, 1)
                w, h = dp(16), dp(3)
                Rectangle(pos=(cx - w / 2.0, cy - h / 2.0), size=(w, h))
                Rectangle(pos=(cx - h / 2.0, cy - w / 2.0), size=(h, w))
            elif self.kind == "mic":
                Color(0.90, 0.18, 0.18, 1)
                Ellipse(pos=self.pos, size=self.size)
                Color(1, 1, 1, 1)
                mw, mh = dp(10), dp(14)
                Rectangle(pos=(cx - mw / 2.0, cy - mh / 2.0), size=(mw, mh))
            else:
                Color(0.16, 0.52, 0.98, 1)
                Ellipse(pos=self.pos, size=self.size)
                Color(1, 1, 1, 1)
                s = dp(12)
                Rectangle(pos=(cx - s / 2.0, cy - s / 2.0), size=(s, s))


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
        with self.canvas.before:
            Color(0.14, 0.48, 0.92, 1)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(
            pos=lambda inst, p: setattr(self._bg, "pos", p),
            size=lambda inst, s: setattr(self._bg, "size", s),
        )
        self.lbl = Label(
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

    def _pressed(self, *args):
        if callable(self._on_save):
            self._on_save()
        self.lbl.text = "गैलरी में सेव हो गया"
        with self.canvas.before:
            Color(0.12, 0.62, 0.36, 1)
            self._bg = Rectangle(pos=self.pos, size=self.size)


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

        col = BoxLayout(
            orientation="vertical",
            size_hint=(0.86, None),
            padding=[dp(14), dp(12)],
            spacing=dp(8),
        )
        with col.canvas.before:
            bg = (0.15, 0.23, 0.36, 1) if is_user else (0.10, 0.11, 0.15, 1)
            Color(*bg)
            self._rect = Rectangle(pos=col.pos, size=col.size)
        col.bind(
            pos=lambda inst, p: setattr(self._rect, "pos", p),
            size=lambda inst, s: setattr(self._rect, "size", s),
        )

        if text:
            lbl = Label(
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
            self.pct_lbl = Label(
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
            h = dp(28)
            for c in col.children:
                h += c.height + dp(8)
            col.height = max(dp(46), h)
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
        super().__init__(
            orientation="vertical",
            padding=[dp(10), dp(10), dp(10), dp(22)],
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
        header = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        header.add_widget(Widget(size_hint_x=0.15))
        title = Label(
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

        self.input_box = TextInput(
            hint_text="Type here...",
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
            Clock.schedule_once(self._scroll_bottom, 0.1)

    def _toggle_voice(self, instance=None):
        self.voice_active = not self.voice_active
        self.voice_btn.set_active(self.voice_active)
        self._save_state()

    def _do_save_gallery(self):
        try:
            out_dir = _gallery_dir()
            marker = os.path.join(out_dir, f"REDX_Export_{int(time.time())}.txt")
            with open(marker, "w", encoding="utf-8") as f:
                f.write("REDX Gallery Export Ready\n")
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
                for p in (25, 60, 100):
                    Clock.schedule_once(lambda dt, val=p, b=dots_b: b.set_progress(val), 0)
                    time.sleep(0.22)
                Clock.schedule_once(
                    lambda dt, r=reply_text, s=with_save: self.add_message(
                        r, is_user=False, show_save=s, save=True
                    ),
                    0,
                )
            finally:
                self._busy = False
                Clock.schedule_once(lambda dt, b=dots_b: self._remove_bubble(b), 0.1)

        threading.Thread(target=_worker, daemon=True).start()

    def _remove_bubble(self, bubble):
        bubble.stop_dots()
        if bubble.parent:
            bubble.parent.remove_widget(bubble)

    def _on_plus(self, instance):
        self._start_task(
            "वीडियो / फ़ोटो जोड़ा गया",
            "100% पूरा हुआ ओम। गैलरी में सेव करें बटन से सेव कर सकते हो।",
            with_save=True,
        )

    def _on_action(self, instance):
        if self.action_btn.kind == "send":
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
        self.action_btn.set_kind("mic")
        self._start_task(txt, f"100% पूरा हुआ ओम: {txt}", with_save=True)


class RedxApp(App):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._root = None

    def build(self):
        self._root = RedxRoot()
        return self._root

    def on_pause(self):
        if self._root:
            self._root._save_state()
        return True

    def on_stop(self):
        if self._root:
            self._root._save_state()


if __name__ == "__main__":
    while True:
        try:
            RedxApp().run()
            break
        except SystemExit:
            break
        except Exception:
            time.sleep(0.2)
