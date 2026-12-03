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
    candidates = [
        "/system/fonts/NotoSansDevanagari-Regular.ttf",
        "/system/fonts/NotoSansDevanagariUI-Regular.ttf",
        "/system/fonts/DroidSansDevanagari-Regular.ttf",
        "/system/fonts/NotoSerifDevanagari-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return "Roboto"


APP_FONT = find_hindi_font()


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
    )


class PremiumPlusButton(ButtonBehavior, Widget):
    """प्रीमियम गोल + बटन"""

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
    """खाली होने पर लाल MIC और टाइप करते ही नीला गोल सेंड एरो"""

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
                # नीला गोल सेंड एरो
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


class ThreeArrowsSpinner(Widget):
    """स्क्रिप्ट/वीडियो प्रोसेसिंग के नीचे घूमते हुए 3 एरो"""

    def __init__(self, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(44), dp(44)), **kwargs)
        self.angle = 0.0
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
        self.angle = (self.angle - 240.0 * dt) % 360.0
        self._redraw()

    def _redraw(self, *args):
        self.canvas.clear()
        cx, cy = self.center_x, self.center_y
        r = dp(13)

        with self.canvas:
            # 3 घूमते हुए आर्क + एरो हेड
            for i in range(3):
                start_deg = self.angle + i * 120.0
                end_deg = start_deg + 78.0
                Color(0.28 + i * 0.15, 0.62, 1.0, 1)
                Line(circle=(cx, cy, r, start_deg, end_deg), width=dp(2.2))

                # एरो हेड
                rad = math.radians(end_deg)
                hx = cx + r * math.cos(rad)
                hy = cy + r * math.sin(rad)
                tang = rad - math.pi / 2.0
                wing = dp(4.5)
                p1x = hx + wing * math.cos(tang + 2.4)
                p1y = hy + wing * math.sin(tang + 2.4)
                p2x = hx + wing * math.cos(tang - 2.4)
                p2y = hy + wing * math.sin(tang - 2.4)
                Line(points=[p1x, p1y, hx, hy, p2x, p2y], width=dp(1.8), joint="round")


class RoundedComposerBar(BoxLayout):
    """बिना पुराने डब्बे के, स्मूद राउंडेड इनपुट बार"""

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
    """इनपुट के ऊपर गोल/राउंडेड फोटो और वीडियो प्रीव्यू"""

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

        # गोल थंबनेल कंटेनर
        self.circle_box = BoxLayout(size_hint=(None, None), size=(dp(64), dp(64)))
        with self.circle_box.canvas.before:
            Color(0.18, 0.19, 0.24, 1)
            self._c_bg = Ellipse(pos=self.circle_box.pos, size=self.circle_box.size)
        self.circle_box.bind(
            pos=lambda inst, p: setattr(self._c_bg, "pos", p),
            size=lambda inst, s: setattr(self._c_bg, "size", s),
        )

        self.thumb = Image(
            allow_stretch=True,
            keep_ratio=True,
        )
        self.video_badge = Label(
            text="VIDEO",
            bold=True,
            font_size=dp(11),
            color=(0.45, 0.78, 1, 1),
        )
        self.circle_box.add_widget(self.thumb)

        self.info_lbl = Label(
            text="",
            font_name=APP_FONT,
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

    def show_path(self, path):
        if not path:
            self.hide()
            return
        name = os.path.basename(path)
        self.circle_box.clear_widgets()
        if is_image_file(path) and os.path.exists(path):
            self.thumb.source = path
            self.thumb.reload()
            self.circle_box.add_widget(self.thumb)
            self.info_lbl.text = f"फोटो: {name}"
        elif is_video_file(path):
            self.circle_box.add_widget(self.video_badge)
            self.info_lbl.text = f"वीडियो: {name}"
        else:
            self.circle_box.add_widget(self.video_badge)
            self.info_lbl.text = f"फ़ाइल: {name}"

        self.height = dp(78)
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
        media_path=None,
        show_spinner=False,
        **kwargs,
    ):
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            padding=[dp(6), dp(4)],
            **kwargs,
        )
        self.spinner = None

        col = BoxLayout(
            orientation="vertical",
            size_hint=(0.84, None),
            padding=[dp(12), dp(10)],
            spacing=dp(6),
        )
        with col.canvas.before:
            bg_color = (0.15, 0.23, 0.36, 1) if is_user else (0.10, 0.11, 0.14, 1)
            Color(*bg_color)
            self._rect = RoundedRectangle(pos=col.pos, size=col.size, radius=[dp(16)])
        col.bind(
            pos=lambda inst, p: setattr(self._rect, "pos", p),
            size=lambda inst, s: setattr(self._rect, "size", s),
        )

        # फोटो या वीडियो प्रीव्यू बबल के अंदर भी दिखेगा
        if media_path and is_image_file(media_path) and os.path.exists(media_path):
            img = Image(
                source=media_path,
                size_hint_y=None,
                height=dp(160),
                allow_stretch=True,
                keep_ratio=True,
            )
            col.add_widget(img)
        elif media_path and is_video_file(media_path):
            v_card = BoxLayout(
                orientation="horizontal",
                size_hint_y=None,
                height=dp(54),
                padding=[dp(10), dp(6)],
                spacing=dp(8),
            )
            with v_card.canvas.before:
                Color(0.16, 0.18, 0.24, 1)
                RoundedRectangle(pos=v_card.pos, size=v_card.size, radius=[dp(12)])
            v_lbl = Label(
                text=f"वीडियो: {os.path.basename(media_path)}",
                font_name=APP_FONT,
                font_size=dp(13),
                color=(0.75, 0.88, 1, 1),
                halign="left",
                valign="middle",
            )
            v_lbl.bind(size=lambda inst, s: setattr(inst, "text_size", s))
            v_card.add_widget(v_lbl)
            col.add_widget(v_card)

        bubble_lbl = Label(
            text=str(text),
            font_name=APP_FONT,
            color=(1, 1, 1, 1),
            font_size=dp(15),
            size_hint_y=None,
            halign="right" if is_user else "left",
            valign="middle",
        )
        bubble_lbl.bind(
            width=lambda inst, w: setattr(inst, "text_size", (max(dp(40), w), None)),
            texture_size=lambda inst, ts: setattr(inst, "height", max(dp(26), ts[1] + dp(4))),
        )
        col.add_widget(bubble_lbl)

        # स्क्रिप्ट/वीडियो के नीचे घूमते हुए 3 एरो
        if show_spinner:
            spin_row = BoxLayout(
                orientation="horizontal",
                size_hint_y=None,
                height=dp(48),
                spacing=dp(10),
            )
            self.spinner = ThreeArrowsSpinner()
            spin_txt = Label(
                text="बैकग्राउंड में काम चल रहा है...",
                font_name=APP_FONT,
                font_size=dp(13),
                color=(0.65, 0.82, 1, 1),
                halign="left",
                valign="middle",
            )
            spin_txt.bind(size=lambda inst, s: setattr(inst, "text_size", s))
            spin_row.add_widget(self.spinner)
            spin_row.add_widget(spin_txt)
            col.add_widget(spin_row)

        def _recalc(*a):
            h = dp(20)
            for c in col.children:
                h += c.height + dp(6)
            col.height = max(dp(44), h)
            self.height = col.height + dp(8)

        for c in col.children:
            c.bind(height=_recalc)
        col.bind(children=_recalc)
        Clock.schedule_once(_recalc, 0)

        if is_user:
            self.add_widget(BoxLayout(size_hint_x=0.16))
            self.add_widget(col)
        else:
            self.add_widget(col)
            self.add_widget(BoxLayout(size_hint_x=0.16))

    def stop_spinner(self):
        if self.spinner:
            self.spinner.stop()


class RedxRoot(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=dp(10), spacing=dp(8), **kwargs)
        self.bridge = None
        self.selected_media_path = None
        self._build_ui()
        Clock.schedule_once(self._init_bridge_safe, 0.2)

    def _build_ui(self):
        # ऊपर सिर्फ REDX
        header = BoxLayout(size_hint_y=None, height=dp(42))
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
        self.add_widget(header)

        # चैट एरिया
        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.chat_list = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(6),
            padding=[0, dp(4)],
        )
        self.chat_list.bind(minimum_height=self.chat_list.setter("height"))
        self.scroll.add_widget(self.chat_list)
        self.add_widget(self.scroll)

        # इनपुट के ऊपर फोटो/वीडियो प्रीव्यू
        self.preview_strip = MediaPreviewStrip(on_clear_cb=self.clear_media)
        self.add_widget(self.preview_strip)

        # बॉटम बार: गोल + | राउंडेड इनपुट (टाइप करते ही कीबोर्ड के साथ ऊपर उठता है) | माइक या नीला सेंड एरो
        bottom = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))

        self.plus_btn = PremiumPlusButton(on_release=self.on_pick_media)

        self.composer = RoundedComposerBar(padding=[dp(14), dp(2)])
        self.input_box = TextInput(
            hint_text="REDX को स्क्रिप्ट या कमांड दें...",
            font_name=APP_FONT,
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

        self.add_message("REDX तैयार है। फोटो/वीडियो चुनें, लिखें या बोलें।", is_user=False, speak=True)

    def _on_input_focus(self, instance, focused):
        if focused:
            Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.15)

    def _update_action_btn(self):
        has_text = bool((self.input_box.text or "").strip())
        has_media = bool(self.selected_media_path)
        self.action_btn.set_mode("send" if (has_text or has_media) else "mic")

    def _on_text_change(self, instance, value):
        self._update_action_btn()

    def _on_action_btn(self, instance):
        if self.action_btn.mode == "send":
            self.on_send(instance)
        else:
            self.on_mic_click(instance)

    def _init_bridge_safe(self, dt):
        try:
            from redux_bridge import RedxAndroidBridge

            self.bridge = RedxAndroidBridge(self)
        except Exception:
            try:
                from redx_bridge import RedxAndroidBridge

                self.bridge = RedxAndroidBridge(self)
            except Exception as e:
                self.add_message(f"Bridge नोट: {e}", is_user=False)

    def speak_text(self, text):
        """जवाब को बोलकर सुनाने के लिए"""
        if not text:
            return
        if self.bridge and hasattr(self.bridge, "speak"):
            try:
                self.bridge.speak(str(text))
                return
            except Exception:
                pass
        # Android TTS फॉलबैक (यदि pyjnius उपलब्ध हो)
        try:
            from jnius import autoclass

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            Locale = autoclass("java.util.Locale")

            def _run_tts():
                try:
                    activity = PythonActivity.mActivity
                    tts = TextToSpeech(activity, None)
                    time.sleep(0.35)
                    tts.setLanguage(Locale("hi", "IN"))
                    tts.speak(str(text), TextToSpeech.QUEUE_FLUSH, None, "redx_utt")
                except Exception:
                    pass

            threading.Thread(target=_run_tts, daemon=True).start()
        except Exception:
            pass

    def add_message(self, text, is_user=False, media_path=None, show_spinner=False, speak=False):
        bubble = None
        try:
            bubble = ChatBubble(
                text=text,
                is_user=is_user,
                media_path=media_path,
                show_spinner=show_spinner,
            )
            self.chat_list.add_widget(bubble)
            Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.05)
        except Exception as e:
            err = Label(
                text=str(e),
                font_name=APP_FONT,
                size_hint_y=None,
                height=dp(40),
                color=(1, 0.4, 0.4, 1),
            )
            self.chat_list.add_widget(err)

        if not is_user and speak:
            self.speak_text(text)
        return bubble

    # गैलरी से मीडिया आने पर दोनों नामों से सपोर्ट
    def set_preview(self, file_path):
        self.selected_media_path = file_path
        if file_path:
            self.preview_strip.show_path(file_path)
        else:
            self.preview_strip.hide()
        self._update_action_btn()

    def on_media_picked(self, file_path):
        self.set_preview(file_path)

    def clear_media(self):
        self.selected_media_path = None
        self.preview_strip.hide()
        self._update_action_btn()

    def on_pick_media(self, instance):
        if self.bridge and hasattr(self.bridge, "pick_media"):
            try:
                self.bridge.pick_media()
                return
            except Exception as e:
                self.add_message(f"गैलरी त्रुटि: {e}", is_user=False)
                return
        self.add_message("गैलरी पिकर ब्रिज से जुड़ेगा।", is_user=False)

    def on_mic_click(self, instance):
        if self.bridge and hasattr(self.bridge, "start_voice_input"):
            try:
                self.bridge.start_voice_input()
                return
            except Exception as e:
                self.add_message(f"माइक त्रुटि: {e}", is_user=False)
                return
        self.add_message("माइक ब्रिज से जुड़ेगा।", is_user=False)

    def _run_background_task(self, text, media, status_bubble):
        try:
            if self.bridge and hasattr(self.bridge, "handle_command"):
                self.bridge.handle_command(text, media)
            else:
                time.sleep(1.2)
                Clock.schedule_once(
                    lambda dt: self.add_message(
                        "स्क्रिप्ट/कमांड बैकग्राउंड में प्रोसेस हो रही है।",
                        is_user=False,
                        speak=True,
                    ),
                    0,
                )
        except Exception:
            err_txt = f"त्रुटि:\n{traceback.format_exc()}"
            Clock.schedule_once(lambda dt: self.add_message(err_txt, is_user=False), 0)
        finally:
            if status_bubble:
                Clock.schedule_once(lambda dt: status_bubble.stop_spinner(), 0)

    def on_send(self, instance):
        text = (self.input_box.text or "").strip()
        media = self.selected_media_path
        if not text and not media:
            return

        self.input_box.text = ""
        self.clear_media()

        user_label = text if text else "मीडिया भेजा गया"
        self.add_message(user_label, is_user=True, media_path=media)

        # स्क्रिप्ट/कमांड के नीचे 3 घूमते हुए एरो के साथ बैकग्राउंड प्रोसेस
        status_bubble = self.add_message(
            f"स्क्रिप्ट/वीडियो तैयार हो रहा है: {user_label}",
            is_user=False,
            show_spinner=True,
            speak=True,
        )

        threading.Thread(
            target=self._run_background_task,
            args=(text, media, status_bubble),
            daemon=True,
        ).start()


class RedxApp(App):
    def build(self):
        try:
            return RedxRoot()
        except Exception:
            err_box = BoxLayout(padding=dp(16))
            err_box.add_widget(
                Label(
                    text=traceback.format_exc(),
                    color=(1, 0.3, 0.3, 1),
                    font_size=dp(12),
                )
            )
            return err_box


if __name__ == "__main__":
    RedxApp().run()
