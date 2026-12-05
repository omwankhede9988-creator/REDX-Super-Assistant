import math
import os
import threading
import time
import traceback
from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

from redx_bridge import RedxBridge
from redx_chip import RedxChip

try:
    from jnius import autoclass
    from android import activity as android_activity
    HAS_ANDROID = True
except Exception:
    autoclass = None
    android_activity = None
    HAS_ANDROID = False

Window.clearcolor = (0.045, 0.048, 0.062, 1)
Window.softinput_mode = "pan"


def _app_dir():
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


def _find_hindi_font():
    base = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "."
    cwd = os.getcwd()
    candidates = [
        os.path.join(base, "hindi.ttf"),
        os.path.join(base, "NotoSansDevanagari-Regular.ttf"),
        os.path.join(base, "NotoSansDevanagari-Bold.ttf"),
        os.path.join(base, "assets", "hindi.ttf"),
        os.path.join(base, "assets", "NotoSansDevanagari-Regular.ttf"),
        os.path.join(cwd, "hindi.ttf"),
        os.path.join(cwd, "NotoSansDevanagari-Regular.ttf"),
        "/system/fonts/NotoSansDevanagari-Regular.ttf",
        "/system/fonts/NotoSansDevanagariUI-Regular.ttf",
        "/system/fonts/NotoSerifDevanagari-Regular.ttf",
        "/system/fonts/DroidSansDevanagari-Regular.ttf",
        "/system/fonts/NotoSans-Regular.ttf",
    ]
    for p in candidates:
        try:
            if p and os.path.exists(p) and os.path.getsize(p) > 25000:
                return p
        except Exception:
            pass
    for font_dir in ("/system/fonts", "/product/fonts", "/system_ext/fonts"):
        if os.path.isdir(font_dir):
            try:
                for fn in sorted(os.listdir(font_dir)):
                    low = fn.lower()
                    if low.endswith(".ttf") and ("devanagari" in low or "hindi" in low or "marathi" in low):
                        fp = os.path.join(font_dir, fn)
                        if os.path.getsize(fp) > 25000:
                            return fp
            except Exception:
                pass
    return None


HINDI_FONT = _find_hindi_font()
FONT_READY = False
if HINDI_FONT:
    try:
        LabelBase.register(name="RedxHindi", fn_regular=HINDI_FONT)
        FONT_READY = True
    except Exception:
        FONT_READY = False


def _has_devanagari(text):
    for ch in str(text or ""):
        if 0x0900 <= ord(ch) <= 0x097F:
            return True
    return False


def _clean_ui_text(text, force_ascii=False):
    raw = str(text or "")
    if force_ascii:
        return "".join(ch for ch in raw if 32 <= ord(ch) < 128)
    cleaned = RedxChip.sanitize_text(raw)
    # यदि देवनागरी फ़ॉन्ट उपलब्ध नहीं है, तो डब्बा बनने से बचाने के लिए केवल सुरक्षित ASCII रखें
    if not FONT_READY and _has_devanagari(cleaned):
        ascii_only = "".join(ch for ch in cleaned if ch in ("\n", "\t") or (32 <= ord(ch) < 128))
        return ascii_only.strip() or "REDX"
    return cleaned


def make_label(text="", font_size=15, bold=False, color=(0.95, 0.96, 0.99, 1), halign="left", size_hint_y=None, height=None, force_ascii=False):
    shown = _clean_ui_text(text, force_ascii=force_ascii)
    kw = {
        "text": shown,
        "font_size": dp(font_size),
        "bold": bold,
        "color": color,
        "halign": halign,
        "valign": "middle",
        "size_hint_y": size_hint_y,
    }
    if height is not None:
        kw["height"] = height
    if FONT_READY and not force_ascii and _has_devanagari(shown):
        kw["font_name"] = "RedxHindi"
    lbl = Label(**kw)
    lbl.bind(size=lambda inst, s: setattr(inst, "text_size", (max(dp(40), s[0]), s[1] if size_hint_y is not None else None)))
    return lbl


class PillButton(Button):
    def __init__(self, text="", width=None, height=38, bg=(0.14, 0.16, 0.22, 1), border=(0.30, 0.38, 0.52, 0.55), fg=(0.97, 0.98, 1.0, 1), font_size=13, radius=19, force_ascii=False, **kwargs):
        shown = _clean_ui_text(text, force_ascii=force_ascii)
        kw = {
            "text": shown,
            "size_hint": (None, None) if width is not None else (1, None),
            "height": dp(height),
            "background_normal": "",
            "background_down": "",
            "background_color": (0, 0, 0, 0),
            "color": fg,
            "font_size": dp(font_size),
            "bold": True,
        }
        if width is not None:
            kw["width"] = dp(width)
        if FONT_READY and not force_ascii and _has_devanagari(shown):
            kw["font_name"] = "RedxHindi"
        super().__init__(**kw, **kwargs)
        self._bg_col = list(bg)
        self._bd_col = list(border)
        self._rad = dp(radius)
        with self.canvas.before:
            Color(*self._bg_col)
            self._r_bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._rad])
            Color(*self._bd_col)
            self._r_bd = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, self._rad), width=dp(1))
        self.bind(pos=self._sync_pill, size=self._sync_pill)

    def _sync_pill(self, *args):
        try:
            self._r_bg.pos = self.pos
            self._r_bg.size = self.size
            self._r_bd.rounded_rectangle = (self.x, self.y, self.width, self.height, self._rad)
        except Exception:
            pass


class HindiSpeaker:
    def __init__(self, on_done_chunk=None):
        self._tts = None
        self._ready = False
        self._on_done_chunk = on_done_chunk
        self._timer = None
        self._setup()

    def _setup(self):
        if not (HAS_ANDROID and autoclass):
            return
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Locale = autoclass("java.util.Locale")
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            ctx = getattr(PythonActivity, "mActivity", None)
            if not ctx:
                return
            tts = TextToSpeech(ctx, None)
            try:
                tts.setLanguage(Locale("hi", "IN"))
            except Exception:
                pass
            self._tts = tts
            self._ready = True
        except Exception:
            self._tts = None
            self._ready = False

    def speak_chunk(self, text, auto_next=True):
        if self._timer:
            try:
                self._timer.cancel()
            except Exception:
                pass
            self._timer = None

        msg = " ".join(RedxChip.sanitize_text(text).split()).strip()
        if not msg:
            return
        if self._ready and self._tts is not None:
            try:
                TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
                self._tts.speak(msg[:240], TextToSpeech.QUEUE_FLUSH, None, "redx_chunk")
            except Exception:
                try:
                    self._tts.speak(msg[:240], 0, None)
                except Exception:
                    pass
        if auto_next and callable(self._on_done_chunk):
            delay = max(2.4, min(8.5, len(msg) * 0.095))
            self._timer = Clock.schedule_once(lambda dt: self._on_done_chunk(), delay)

    def stop(self):
        if self._timer:
            try:
                self._timer.cancel()
            except Exception:
                pass
            self._timer = None
        if self._tts is not None:
            try:
                self._tts.stop()
            except Exception:
                pass

    def shutdown(self):
        self.stop()
        if self._tts is not None:
            try:
                self._tts.stop()
                self._tts.shutdown()
            except Exception:
                pass
            self._tts = None
            self._ready = False


class RoundedCard(BoxLayout):
    def __init__(self, bg_color=(0.09, 0.10, 0.14, 1), border_color=(0.24, 0.30, 0.42, 0.45), radius=18, **kwargs):
        super().__init__(**kwargs)
        self._radius = dp(radius)
        with self.canvas.before:
            Color(*bg_color)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._radius])
            Color(*border_color)
            self._bd = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, self._radius), width=dp(1))
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *args):
        try:
            self._bg.pos = self.pos
            self._bg.size = self.size
            self._bd.rounded_rectangle = (self.x, self.y, self.width, self.height, self._radius)
        except Exception:
            pass


class CopyableBubbleLabel(Label):
    def __init__(self, copy_text="", **kwargs):
        super().__init__(**kwargs)
        self._copy_text = RedxChip.sanitize_text(copy_text)
        self._press_ts = 0.0

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self._press_ts = time.time()
        return super().on_touch_down(touch)

    def on_touch_up(self, touch):
        if self.collide_point(*touch.pos) and self._press_ts > 0:
            held = time.time() - self._press_ts
            self._press_ts = 0.0
            if held >= 0.45 and self._copy_text:
                try:
                    Clipboard.copy(self._copy_text)
                except Exception:
                    pass
                return True
        self._press_ts = 0.0
        return super().on_touch_up(touch)


class MessageCard(RoundedCard):
    def __init__(self, text="", is_user=False, image_path="", media_kind="", media_name="", show_caption=True, on_download=None, **kwargs):
        bg = (0.14, 0.25, 0.45, 1) if is_user else (0.09, 0.10, 0.14, 1)
        bd = (0.32, 0.52, 0.85, 0.55) if is_user else (0.22, 0.26, 0.36, 0.45)
        super().__init__(
            bg_color=bg,
            border_color=bd,
            radius=18,
            orientation="vertical",
            size_hint_y=None,
            height=dp(44),
            padding=[dp(13), dp(10)],
            spacing=dp(6),
            **kwargs,
        )

        has_visual = False
        if image_path and os.path.exists(image_path):
            img = Image(
                source=image_path,
                size_hint_y=None,
                height=dp(190),
                allow_stretch=True,
                keep_ratio=True,
            )
            self.add_widget(img)
            has_visual = True
        elif media_kind in ("वीडियो", "फ़ोटो") and media_name:
            med_box = RoundedCard(
                bg_color=(0.07, 0.08, 0.12, 1),
                border_color=(0.30, 0.45, 0.72, 0.55),
                radius=12,
                orientation="vertical",
                size_hint_y=None,
                height=dp(64),
                padding=[dp(10), dp(8)],
                spacing=dp(2),
            )
            tag_str = "VIDEO" if media_kind == "वीडियो" else "PHOTO"
            safe_mname = _clean_ui_text(RedxChip.clean_media_name(media_name), force_ascii=True)
            med_box.add_widget(make_label(text=tag_str, font_size=11, bold=True, color=(0.55, 0.80, 1.0, 1), height=dp(18), force_ascii=True))
            med_box.add_widget(make_label(text=safe_mname, font_size=13, color=(0.95, 0.96, 1.0, 1), height=dp(22), force_ascii=True))
            self.add_widget(med_box)
            has_visual = True

        clean = _clean_ui_text(RedxChip.clip_safe(text, RedxChip.MAX_RENDER_CHARS), force_ascii=False)
        if not clean and not has_visual:
            clean = "Message"

        if clean and (show_caption or not has_visual):
            lines_est = max(1, sum(max(1, math.ceil(len(ln) / 26.0)) for ln in clean.split("\n")))
            box_h = max(dp(30), dp(23) * lines_est + dp(14))
            lbl_kw = {
                "text": clean,
                "copy_text": clean,
                "font_size": dp(15),
                "color": (0.97, 0.98, 1.0, 1),
                "halign": "left",
                "valign": "top",
                "size_hint_y": None,
                "height": box_h,
            }
            if FONT_READY and _has_devanagari(clean):
                lbl_kw["font_name"] = "RedxHindi"
            txt_lbl = CopyableBubbleLabel(**lbl_kw)
            txt_lbl.bind(size=lambda inst, s: setattr(inst, "text_size", (max(dp(40), s[0]), None)))
            txt_lbl.bind(texture_size=lambda inst, ts: (setattr(inst, "height", max(dp(30), ts[1] + dp(8))), self._recompute_height()))
            self.add_widget(txt_lbl)

        if not is_user and callable(on_download):
            dl_btn = PillButton(
                text="Download",
                width=94,
                height=30,
                bg=(0.13, 0.24, 0.42, 1),
                border=(0.35, 0.65, 0.98, 0.60),
                font_size=11,
                radius=15,
                force_ascii=True,
            )

            def _do_dl(btn):
                try:
                    on_download(clean)
                    btn.text = "Saved"
                except Exception:
                    pass

            dl_btn.bind(on_release=_do_dl)
            row_dl = BoxLayout(size_hint_y=None, height=dp(30))
            row_dl.add_widget(dl_btn)
            row_dl.add_widget(BoxLayout())
            self.add_widget(row_dl)

        self._recompute_height()

    def _recompute_height(self, *args):
        if not self.children:
            self.height = dp(38)
            return
        total = dp(20) + dp(6) * (len(self.children) - 1)
        for ch in self.children:
            total += max(dp(20), float(ch.height or 0))
        self.height = max(dp(38), total)


class SideChatRow(BoxLayout):
    def __init__(self, card, is_user=False, **kwargs):
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=card.height,
            **kwargs,
        )
        if is_user:
            self.add_widget(BoxLayout(size_hint_x=0.14))
            card.size_hint_x = 0.86
            self.add_widget(card)
        else:
            card.size_hint_x = 0.86
            self.add_widget(card)
            self.add_widget(BoxLayout(size_hint_x=0.14))

        card.bind(height=lambda inst, val: setattr(self, "height", val))


class RedxScreen(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(
            orientation="vertical",
            padding=[dp(10), dp(10), dp(10), dp(14)],
            spacing=dp(8),
            **kwargs,
        )
        self._busy = False
        self._pending_photo = ""
        self._pending_photo_name = ""
        self._pending_video_path = ""
        self._pending_video_name = ""
        self._req_media = 9931
        self._req_mic = 9932
        self.bridge = RedxBridge(app_dir=_app_dir())
        self.speaker = HindiSpeaker(on_done_chunk=self._auto_continue_speech)
        self._build()
        self._bind_system()
        self._push_message(
            "REDX ready. Type, paste, attach photo/video, or speak.",
            is_user=False,
            speak=False,
        )

    def _bind_system(self):
        try:
            Window.bind(keyboard_height=self._on_kb)
        except Exception:
            pass
        if HAS_ANDROID and android_activity:
            try:
                android_activity.bind(on_activity_result=self._on_result)
            except Exception:
                pass

    def _on_kb(self, win, kh):
        try:
            k = float(kh or 0)
            if k > dp(35):
                self.padding = [dp(10), dp(10), dp(10), max(dp(18), k + dp(18))]
            else:
                self.padding = [dp(10), dp(10), dp(10), dp(14)]
            Clock.schedule_once(self._scroll_end, 0.08)
        except Exception:
            pass

    def _scroll_end(self, dt=0):
        try:
            self.scroll.scroll_y = 0
        except Exception:
            pass

    def _auto_continue_speech(self):
        if self.bridge.is_paused:
            return
        nxt = self.bridge.next_speech_chunk()
        if nxt:
            self.speaker.speak_chunk(nxt, auto_next=True)

    def _toggle_stop_resume(self, btn=None):
        if not self.bridge.is_paused:
            self.speaker.stop()
            self.bridge.stop_speech()
            self.stop_btn.text = "Resume"
        else:
            nxt = self.bridge.resume_speech()
            self.stop_btn.text = "Stop"
            if nxt:
                self.speaker.speak_chunk(nxt, auto_next=True)

    def _download_item(self, text_val):
        try:
            self.bridge.download_media_or_script(text=text_val)
        except Exception:
            pass

    def _clear_pending_media(self, btn=None):
        self._pending_photo = ""
        self._pending_photo_name = ""
        self._pending_video_path = ""
        self._pending_video_name = ""
        self.bridge.clear_media()
        self.attach_img.source = ""
        self.attach_img.opacity = 0
        self.attach_img.width = dp(0)
        self.attach_lbl.text = ""
        self.attach_box.height = dp(0)
        self.attach_box.opacity = 0

    def _show_pending_attachment(self, kind="photo", name="", path=""):
        self.attach_box.opacity = 1
        self.attach_box.height = dp(68)
        safe_n = _clean_ui_text(name or "media", force_ascii=True)
        if kind == "photo" and path and os.path.exists(path):
            self.attach_img.source = path
            self.attach_img.reload()
            self.attach_img.opacity = 1
            self.attach_img.width = dp(52)
            self.attach_lbl.text = f"Photo: {safe_n}"
        elif kind == "photo":
            self.attach_img.source = ""
            self.attach_img.opacity = 0
            self.attach_img.width = dp(0)
            self.attach_lbl.text = f"Photo: {safe_n}"
        else:
            self.attach_img.source = ""
            self.attach_img.opacity = 0
            self.attach_img.width = dp(0)
            self.attach_lbl.text = f"Video: {safe_n}"

    def _build(self):
        top = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        title = make_label(text="REDX", font_size=22, bold=True, color=(1, 1, 1, 1), halign="left", size_hint_y=1, force_ascii=True)
        title.bind(size=lambda inst, s: setattr(inst, "text_size", s))
        self.stop_btn = PillButton(
            text="Stop",
            width=82,
            height=34,
            bg=(0.68, 0.16, 0.20, 1),
            border=(0.95, 0.35, 0.40, 0.55),
            font_size=12,
            radius=17,
            force_ascii=True,
        )
        self.stop_btn.bind(on_release=self._toggle_stop_resume)
        top.add_widget(title)
        top.add_widget(self.stop_btn)
        self.add_widget(top)

        # चुनी हुई फ़ोटो/वीडियो का प्रीव्यू व डिलीट (x) बॉक्स — सीधे चैट में नहीं जाएगा
        self.attach_box = RoundedCard(
            bg_color=(0.08, 0.11, 0.17, 1),
            border_color=(0.30, 0.52, 0.85, 0.65),
            radius=14,
            orientation="horizontal",
            size_hint_y=None,
            height=dp(0),
            padding=[dp(8), dp(6)],
            spacing=dp(8),
        )
        self.attach_box.opacity = 0
        self.attach_img = Image(size_hint=(None, None), width=dp(0), height=dp(52), allow_stretch=True, keep_ratio=True)
        self.attach_img.opacity = 0
        self.attach_lbl = make_label(text="", font_size=12, color=(0.82, 0.90, 1.0, 1), halign="left", size_hint_y=1, force_ascii=True)
        self.attach_lbl.bind(size=lambda inst, s: setattr(inst, "text_size", s))
        del_btn = PillButton(
            text="x",
            width=34,
            height=34,
            bg=(0.55, 0.14, 0.18, 1),
            border=(0.95, 0.38, 0.42, 0.65),
            font_size=14,
            radius=17,
            force_ascii=True,
        )
        del_btn.bind(on_release=self._clear_pending_media)
        self.attach_box.add_widget(self.attach_img)
        self.attach_box.add_widget(self.attach_lbl)
        self.attach_box.add_widget(del_btn)
        self.add_widget(self.attach_box)

        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.feed = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(10),
            padding=[0, dp(4)],
        )
        self.feed.bind(minimum_height=self.feed.setter("height"))
        self.scroll.add_widget(self.feed)
        self.add_widget(self.scroll)

        composer = RoundedCard(
            bg_color=(0.09, 0.10, 0.14, 1),
            border_color=(0.28, 0.38, 0.56, 0.55),
            radius=24,
            orientation="horizontal",
            size_hint_y=None,
            height=dp(52),
            padding=[dp(8), dp(6)],
            spacing=dp(6),
        )

        plus_btn = PillButton(
            text="+",
            width=38,
            height=38,
            bg=(0.14, 0.16, 0.22, 1),
            border=(0.30, 0.38, 0.52, 0.55),
            font_size=19,
            radius=19,
            force_ascii=True,
        )
        plus_btn.bind(on_release=self._pick_media)

        inp_kw = {
            "hint_text": "Type or paste...",
            "multiline": True,
            "allow_copy": True,
            "background_color": (0, 0, 0, 0),
            "foreground_color": (0.97, 0.98, 1.0, 1),
            "hint_text_color": (0.58, 0.62, 0.72, 1),
            "cursor_color": (0.30, 0.72, 1.0, 1),
            "font_size": dp(15),
            "padding": [dp(6), dp(9)],
        }
        if FONT_READY:
            inp_kw["font_name"] = "RedxHindi"
        self.txt_input = TextInput(**inp_kw)
        self.txt_input.bind(text=self._on_text_change)
        self.txt_input.bind(focus=lambda inst, f: Clock.schedule_once(self._scroll_end, 0.18) if f else None)

        mic_btn = PillButton(
            text="Mic",
            width=48,
            height=38,
            bg=(0.14, 0.16, 0.22, 1),
            border=(0.30, 0.38, 0.52, 0.55),
            font_size=12,
            radius=19,
            force_ascii=True,
        )
        mic_btn.bind(on_release=self._start_mic)

        send_btn = PillButton(
            text="Send",
            width=60,
            height=38,
            bg=(0.14, 0.48, 0.92, 1),
            border=(0.36, 0.68, 1.0, 0.65),
            font_size=12,
            radius=19,
            force_ascii=True,
        )
        send_btn.bind(on_release=self._send_text)

        composer.add_widget(plus_btn)
        composer.add_widget(self.txt_input)
        composer.add_widget(mic_btn)
        composer.add_widget(send_btn)
        self.add_widget(composer)

    def _on_text_change(self, instance, val):
        try:
            s = val or ""
            if len(s) > RedxChip.MAX_INPUT_CHARS:
                clipped = RedxChip.clip_safe(s, RedxChip.MAX_INPUT_CHARS)
                if instance.text != clipped:
                    Clock.schedule_once(lambda dt, c=clipped: setattr(instance, "text", c), 0)
                return
            if "\n" in s and len(s) < 220 and s.count("\n") == 1:
                cleaned = " ".join(RedxChip.clip_safe(s, RedxChip.MAX_INPUT_CHARS).split()).strip()
                instance.text = ""
                if cleaned or self._pending_photo or self._pending_video_path:
                    self._handle_prompt(cleaned)
        except Exception:
            pass

    def _pick_media(self, btn=None):
        if not (HAS_ANDROID and autoclass):
            self._attach_photo_preview("sample.jpg", "")
            return
        try:
            Intent = autoclass("android.content.Intent")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            act = getattr(PythonActivity, "mActivity", None)
            if not act:
                return
            intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType("*/*")
            intent.putExtra(Intent.EXTRA_MIME_TYPES, ["image/*", "video/*"])
            try:
                intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            except Exception:
                pass
            try:
                act.startActivityForResult(intent, self._req_media)
            except Exception:
                fb = Intent(Intent.ACTION_GET_CONTENT)
                fb.addCategory(Intent.CATEGORY_OPENABLE)
                fb.setType("*/*")
                act.startActivityForResult(fb, self._req_media)
        except Exception:
            pass

    def _start_mic(self, btn=None):
        self.speaker.stop()
        self.bridge.stop_speech()
        self.stop_btn.text = "Resume"

        if not (HAS_ANDROID and autoclass):
            self._handle_prompt("Voice command")
            return
        try:
            Intent = autoclass("android.content.Intent")
            RecognizerIntent = autoclass("android.speech.RecognizerIntent")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            act = getattr(PythonActivity, "mActivity", None)
            if not act:
                return
            intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "hi-IN")
            intent.putExtra(RecognizerIntent.EXTRA_PROMPT, "REDX...")
            act.startActivityForResult(intent, self._req_mic)
        except Exception:
            pass

    def _cache_photo(self, uri):
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            ctx = PythonActivity.mActivity
            inp = ctx.getContentResolver().openInputStream(uri)
            if not inp:
                return ""
            out_p = os.path.join(_app_dir(), f"{int(time.time())}.jpg")
            j_buf = autoclass("[B")(65536)
            with open(out_p, "wb") as f:
                while True:
                    n = inp.read(j_buf)
                    if n is None or n <= 0:
                        break
                    f.write(bytes(j_buf[:n]))
            inp.close()
            if os.path.exists(out_p) and os.path.getsize(out_p) > 0:
                return out_p
        except Exception:
            pass
        return ""

    def _attach_photo_preview(self, name, path):
        clean_n = RedxChip.clean_media_name(name, ext=".jpg")
        self._pending_photo = path
        self._pending_photo_name = clean_n
        self._pending_video_path = ""
        self._pending_video_name = ""
        self.bridge.set_media(path=path, name=clean_n, kind="फ़ोटो")
        self._show_pending_attachment(kind="photo", name=clean_n, path=path)

    def _attach_video_preview(self, name, path):
        clean_n = RedxChip.clean_media_name(name, ext=".mp4")
        self._pending_video_path = path
        self._pending_video_name = clean_n
        self._pending_photo = ""
        self._pending_photo_name = ""
        self.bridge.set_media(path=path, name=clean_n, kind="वीडियो")
        self._show_pending_attachment(kind="video", name=clean_n, path=path)

    def _on_result(self, req_code, res_code, intent):
        try:
            if req_code == self._req_media and res_code == -1 and intent:
                uri = intent.getData()
                if not uri:
                    return
                s = str(uri.toString())
                path = ""
                kind = "मीडिया"
                ext = ""
                raw_label = str(int(time.time()))
                if s.startswith("file://") and os.path.exists(s[7:]):
                    path = s[7:]
                    raw_label = os.path.basename(path)
                try:
                    PythonActivity = autoclass("org.kivy.android.PythonActivity")
                    mime = str(PythonActivity.mActivity.getContentResolver().getType(uri) or "").lower()
                    if "video" in mime:
                        kind = "वीडियो"
                        ext = ".mp4"
                    elif "image" in mime:
                        kind = "फ़ोटो"
                        ext = ".jpg"
                        if not path:
                            path = self._cache_photo(uri)
                except Exception:
                    pass
                name = RedxChip.clean_media_name(raw_label, ext=ext)
                if kind == "फ़ोटो":
                    Clock.schedule_once(lambda dt, n=name, p=path: self._attach_photo_preview(n, p), 0)
                else:
                    Clock.schedule_once(lambda dt, n=name, p=path: self._attach_video_preview(n, p), 0)
            elif req_code == self._req_mic and res_code == -1 and intent:
                RecognizerIntent = autoclass("android.speech.RecognizerIntent")
                res = intent.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
                if res and res.size() > 0:
                    spoken = RedxChip.clip_safe(str(res.get(0) or ""), 2000).strip()
                    if spoken:
                        Clock.schedule_once(lambda dt, sp=spoken: self._handle_prompt(sp), 0)
        except Exception:
            pass

    def _push_message(self, text="", is_user=False, image_path="", media_kind="", media_name="", show_caption=True, speak=True):
        card = MessageCard(
            text=text,
            is_user=is_user,
            image_path=image_path,
            media_kind=media_kind,
            media_name=media_name,
            show_caption=show_caption,
            on_download=(None if is_user else self._download_item),
        )
        row = SideChatRow(card=card, is_user=is_user)
        self.feed.add_widget(row)
        Clock.schedule_once(self._scroll_end, 0.08)
        if not is_user and speak and str(text or "").strip():
            self.stop_btn.text = "Stop"
            first_chunk = self.bridge.prepare_speech(text)
            if first_chunk:
                self.speaker.speak_chunk(first_chunk, auto_next=True)

    def _handle_prompt(self, prompt, image_path="", media_path="", media_name="", media_kind=""):
        if self._busy:
            return
        self._busy = True
        clean = " ".join(RedxChip.clip_safe(prompt, RedxChip.MAX_RENDER_CHARS).split()).strip()
        img = image_path or self._pending_photo
        vid_p = media_path or self._pending_video_path
        m_kind = media_kind or ("फ़ोटो" if img else ("वीडियो" if vid_p else ""))
        m_name = media_name or (self._pending_photo_name if img else self._pending_video_name)

        self._pending_photo = ""
        self._pending_photo_name = ""
        self._pending_video_path = ""
        self._pending_video_name = ""
        self.attach_img.source = ""
        self.attach_img.opacity = 0
        self.attach_img.width = dp(0)
        self.attach_lbl.text = ""
        self.attach_box.height = dp(0)
        self.attach_box.opacity = 0

        if clean or img or vid_p:
            self._push_message(
                clean or (m_name if m_name else "Media"),
                is_user=True,
                image_path=img,
                media_kind=m_kind,
                media_name=m_name,
                show_caption=bool(clean) or (not bool(img and os.path.exists(img)) and m_kind != "वीडियो"),
                speak=False,
            )
        reply = self.bridge.ask_brain(
            prompt=clean,
            media_path=vid_p or img,
            media_name=m_name,
            media_kind=m_kind,
        )

        def _done(dt):
            self._busy = False
            self._push_message(reply, is_user=False, speak=True)

        threading.Thread(target=lambda: (time.sleep(0.15), Clock.schedule_once(_done, 0)), daemon=True).start()

    def _send_text(self, instance=None):
        raw = RedxChip.clip_safe(self.txt_input.text or "", RedxChip.MAX_INPUT_CHARS).strip()
        if not raw and not self._pending_photo and not self._pending_video_path:
            return
        self.txt_input.text = ""
        self._handle_prompt(raw)


class RedxMainApp(App):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._screen = None

    def build(self):
        try:
            self._screen = RedxScreen()
            return self._screen
        except Exception:
            box = BoxLayout(padding=dp(14))
            box.add_widget(Label(text=traceback.format_exc(), color=(1, 0.35, 0.35, 1), font_size=dp(12)))
            return box

    def on_pause(self):
        if self._screen:
            self._screen.bridge.save_notes()
            self._screen.speaker.stop()
        return True

    def on_stop(self):
        if self._screen:
            self._screen.bridge.save_notes()
            self._screen.speaker.shutdown()


if __name__ == "__main__":
    RedxMainApp().run()
