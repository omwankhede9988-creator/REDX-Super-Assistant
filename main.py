import json
import math
import os
import re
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

Window.clearcolor = (0.04, 0.04, 0.06, 1)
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


def _state_file():
    return os.path.join(_app_dir(), "redx_state.json")


def _find_hindi_font():
    base = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "."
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
if HINDI_FONT:
    try:
        LabelBase.register(name="RedxHindi", fn_regular=HINDI_FONT)
    except Exception:
        pass


def _safe_text(val):
    s = "" if val is None else str(val)
    s = re.sub(r"\]*\]", "", s)
    s = s.replace("\ufffd", "").replace("□", "").replace("▯", "")
    cleaned = []
    for ch in s:
        code = ord(ch)
        if code < 128 or (0x0900 <= code <= 0x097F) or ch in "•—–…“”‘’":
            cleaned.append(ch)
    return "".join(cleaned)


def _copy_safe(text):
    clean = _safe_text(text).strip()
    if not clean:
        return False
    # बहुत बड़े टेक्स्ट पर क्लिपबोर्ड को सुरक्षित आकार में रखें ताकि ऐप बंद न हो
    payload = clean[:8000]
    try:
        Clipboard.copy(payload)
    except Exception:
        pass
    if HAS_ANDROID and autoclass:
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Context = autoclass("android.content.Context")
            ClipData = autoclass("android.content.ClipData")
            act = getattr(PythonActivity, "mActivity", None)
            if act:
                def _android_clip(dt):
                    try:
                        cm = act.getSystemService(Context.CLIPBOARD_SERVICE)
                        if cm:
                            clip = ClipData.newPlainText("REDX", payload)
                            cm.setPrimaryClip(clip)
                    except Exception:
                        pass
                Clock.schedule_once(_android_clip, 0.02)
        except Exception:
            pass
    return True


def make_label(text="", font_size=15, bold=False, color=(1, 1, 1, 1), halign="left", size_hint_y=None, height=None, force_ascii=False):
    raw = str(text or "")
    shown = raw if force_ascii else _safe_text(raw)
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
    if HINDI_FONT and not force_ascii:
        kw["font_name"] = "RedxHindi"
    lbl = Label(**kw)
    lbl.bind(size=lambda inst, s: setattr(inst, "text_size", (max(dp(40), s[0]), s[1] if size_hint_y is not None else None)))
    return lbl


def make_button(text="", width=None, height=38, bg=(0.16, 0.22, 0.32, 1), fg=(1, 1, 1, 1), font_size=13, force_ascii=False):
    raw = str(text or "")
    shown = raw if force_ascii else _safe_text(raw)
    kw = {
        "text": shown,
        "size_hint": (None, None) if width is not None else (1, None),
        "height": dp(height),
        "background_normal": "",
        "background_color": bg,
        "color": fg,
        "font_size": dp(font_size),
        "bold": True,
    }
    if width is not None:
        kw["width"] = dp(width)
    if HINDI_FONT and not force_ascii:
        kw["font_name"] = "RedxHindi"
    return Button(**kw)


class HindiSpeaker:
    def __init__(self):
        self._tts = None
        self._ready = False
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

    def speak(self, text):
        msg = " ".join(_safe_text(text).split()).strip()
        if not msg:
            return
        short_msg = msg[:450]
        if self._ready and self._tts is not None:
            try:
                TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
                self._tts.speak(short_msg, TextToSpeech.QUEUE_FLUSH, None, "redx_msg")
                return
            except Exception:
                try:
                    self._tts.speak(short_msg, 0, None)
                    return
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


class RoundedCard(BoxLayout):
    def __init__(self, bg_color=(0.11, 0.12, 0.16, 1), border_color=(0.24, 0.30, 0.42, 0.55), radius=16, **kwargs):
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


class MessageCard(RoundedCard):
    def __init__(self, text="", is_user=False, image_path="", show_copy=False, **kwargs):
        bg = (0.16, 0.27, 0.47, 1) if is_user else (0.10, 0.11, 0.15, 1)
        bd = (0.30, 0.48, 0.78, 0.65) if is_user else (0.22, 0.26, 0.35, 0.55)
        super().__init__(
            bg_color=bg,
            border_color=bd,
            radius=16,
            orientation="vertical",
            size_hint_y=None,
            height=dp(44),
            padding=[dp(12), dp(9)],
            spacing=dp(6),
            **kwargs,
        )

        if image_path and os.path.exists(image_path):
            img = Image(
                source=image_path,
                size_hint_y=None,
                height=dp(150),
                allow_stretch=True,
                keep_ratio=True,
            )
            self.add_widget(img)

        clean = _safe_text(text).strip()
        if clean:
            lines_est = max(1, sum(max(1, math.ceil(len(ln) / 30.0)) for ln in clean.split("\n")))
            lbl_h = max(dp(24), dp(21) * lines_est + dp(6))
            lbl = make_label(
                text=clean,
                font_size=15,
                color=(1, 1, 1, 1),
                halign="right" if is_user else "left",
                size_hint_y=None,
                height=lbl_h,
            )
            lbl.bind(width=lambda inst, w: setattr(inst, "text_size", (max(dp(50), w - dp(4)), None)))

            def _update_lbl_h(inst, ts):
                try:
                    if ts and ts[1] > dp(10):
                        new_h = ts[1] + dp(6)
                        if abs(new_h - inst.height) > 1:
                            inst.height = new_h
                            self._recompute_height()
                except Exception:
                    pass

            lbl.bind(texture_size=_update_lbl_h)
            self.add_widget(lbl)

        if not is_user and show_copy and clean:
            copy_btn = make_button(text="Copy", width=74, height=32, bg=(0.16, 0.34, 0.62, 1), font_size=12, force_ascii=True)

            def _do_copy(btn):
                try:
                    _copy_safe(clean)
                    btn.text = "Copied"
                    btn.background_color = (0.12, 0.58, 0.35, 1)
                    Clock.schedule_once(lambda dt: (setattr(btn, "text", "Copy"), setattr(btn, "background_color", (0.16, 0.34, 0.62, 1))), 1.2)
                except Exception:
                    pass

            copy_btn.bind(on_release=_do_copy)
            btn_row = BoxLayout(size_hint_y=None, height=dp(32))
            btn_row.add_widget(copy_btn)
            btn_row.add_widget(BoxLayout())
            self.add_widget(btn_row)

        self._recompute_height()
        Clock.schedule_once(lambda dt: self._recompute_height(), 0.04)

    def _recompute_height(self, *args):
        if not self.children:
            self.height = dp(36)
            return
        total = dp(18) + dp(6) * (len(self.children) - 1)
        for ch in self.children:
            total += max(dp(18), float(ch.height or 0))
        self.height = max(dp(36), total)


class SideChatRow(BoxLayout):
    def __init__(self, card, is_user=False, **kwargs):
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=card.height,
            **kwargs,
        )
        if is_user:
            self.add_widget(BoxLayout(size_hint_x=0.18))
            card.size_hint_x = 0.82
            self.add_widget(card)
        else:
            card.size_hint_x = 0.82
            self.add_widget(card)
            self.add_widget(BoxLayout(size_hint_x=0.18))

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
        self._notes = []
        self._last_media = ""
        self._last_name = ""
        self._last_kind = ""
        self._pending_photo = ""
        self._req_media = 9201
        self._req_mic = 9202
        self.brain = RedxBrain() if RedxBrain else None
        self.speaker = HindiSpeaker()
        self._build()
        self._bind_system()
        self._load_state()
        self._push_message(
            "REDX तैयार है। एक तरफ़ आपकी चैट और दूसरी तरफ़ REDX का जवाब।",
            is_user=False,
            speak=False,
            show_copy=False,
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
            if k > dp(40):
                self.padding = [dp(10), dp(10), dp(10), max(dp(14), k + dp(12))]
            else:
                self.padding = [dp(10), dp(10), dp(10), dp(14)]
            Clock.schedule_once(self._scroll_end, 0.05)
        except Exception:
            pass

    def _scroll_end(self, dt=0):
        try:
            self.scroll.scroll_y = 0
        except Exception:
            pass

    def _load_state(self):
        p = _state_file()
        if not os.path.exists(p):
            return
        try:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f) or {}
            self._notes = list(data.get("notes") or [])[-400:]
        except Exception:
            pass

    def _save_state(self):
        try:
            with open(_state_file(), "w", encoding="utf-8") as f:
                json.dump({"notes": self._notes[-400:]}, f, ensure_ascii=False)
        except Exception:
            pass

    def _stop_speaking(self, btn=None):
        self.speaker.stop()

    def _build(self):
        top = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        title = make_label(text="REDX", font_size=22, bold=True, color=(1, 1, 1, 1), halign="left", size_hint_y=1, force_ascii=True)
        title.bind(size=lambda inst, s: setattr(inst, "text_size", s))
        stop_btn = make_button(text="Stop", width=82, height=36, bg=(0.78, 0.20, 0.22, 1), font_size=12, force_ascii=True)
        stop_btn.bind(on_release=self._stop_speaking)
        top.add_widget(title)
        top.add_widget(stop_btn)
        self.add_widget(top)

        self.preview_lbl = make_label(text="", font_size=12, color=(0.75, 0.88, 1, 1), halign="left", size_hint_y=None, height=0)
        self.preview_lbl.bind(size=lambda inst, s: setattr(inst, "text_size", s))
        self.add_widget(self.preview_lbl)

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
            bg_color=(0.10, 0.11, 0.15, 1),
            border_color=(0.28, 0.38, 0.56, 0.7),
            radius=22,
            orientation="horizontal",
            size_hint_y=None,
            height=dp(52),
            padding=[dp(8), dp(6)],
            spacing=dp(6),
        )

        plus_btn = make_button(text="+", width=38, height=38, bg=(0.18, 0.21, 0.29, 1), font_size=20, force_ascii=True)
        plus_btn.bind(on_release=self._pick_media)

        inp_kw = {
            "hint_text": _safe_text("यहाँ लिखें या पेस्ट करें..."),
            "multiline": True,
            "allow_copy": True,
            "background_color": (0, 0, 0, 0),
            "foreground_color": (1, 1, 1, 1),
            "hint_text_color": (0.60, 0.63, 0.72, 1),
            "cursor_color": (0.25, 0.70, 1, 1),
            "font_size": dp(15),
            "padding": [dp(6), dp(9)],
        }
        if HINDI_FONT:
            inp_kw["font_name"] = "RedxHindi"
        self.txt_input = TextInput(**inp_kw)
        self.txt_input.bind(text=self._on_text_change)

        mic_btn = make_button(text="Mic", width=50, height=38, bg=(0.20, 0.23, 0.31, 1), font_size=12, force_ascii=True)
        mic_btn.bind(on_release=self._start_mic)

        send_btn = make_button(text="Send", width=60, height=38, bg=(0.15, 0.54, 0.98, 1), font_size=13, force_ascii=True)
        send_btn.bind(on_release=self._send_text)

        composer.add_widget(plus_btn)
        composer.add_widget(self.txt_input)
        composer.add_widget(mic_btn)
        composer.add_widget(send_btn)
        self.add_widget(composer)

    def _on_text_change(self, instance, val):
        try:
            s = val or ""
            if "\n" in s:
                cleaned = " ".join(s.split()).strip()[:6000]
                self.txt_input.text = ""
                if cleaned or self._pending_photo:
                    self._handle_prompt(cleaned)
        except Exception:
            pass

    def _pick_media(self, btn=None):
        if not (HAS_ANDROID and autoclass):
            self._handle_prompt("मीडिया जोड़ा गया", media_name="REDX_सैंपल.mp4", media_kind="वीडियो")
            return
        try:
            Intent = autoclass("android.content.Intent")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            act = getattr(PythonActivity, "mActivity", None)
            if not act:
                return
            intent = Intent(Intent.ACTION_GET_CONTENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType("*/*")
            act.startActivityForResult(intent, self._req_media)
        except Exception:
            pass

    def _start_mic(self, btn=None):
        if not (HAS_ANDROID and autoclass):
            self._handle_prompt("आवाज़ से निर्देश")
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
            intent.putExtra(RecognizerIntent.EXTRA_PROMPT, "REDX में बोलें...")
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
            out_p = os.path.join(_app_dir(), f"redx_img_{int(time.time())}.jpg")
            buf = bytearray(65536)
            with open(out_p, "wb") as f:
                while True:
                    n = inp.read(buf)
                    if n is None or n <= 0:
                        break
                    f.write(buf[:n])
            inp.close()
            if os.path.exists(out_p) and os.path.getsize(out_p) > 0:
                return out_p
        except Exception:
            pass
        return ""

    def _on_result(self, req_code, res_code, intent):
        try:
            if req_code == self._req_media and intent:
                uri = intent.getData()
                if not uri:
                    return
                s = str(uri.toString())
                path = ""
                kind = "मीडिया"
                name = f"REDX_{int(time.time())}"
                if s.startswith("file://") and os.path.exists(s[7:]):
                    path = s[7:]
                    name = os.path.basename(path)
                try:
                    PythonActivity = autoclass("org.kivy.android.PythonActivity")
                    mime = str(PythonActivity.mActivity.getContentResolver().getType(uri) or "").lower()
                    if "video" in mime:
                        kind = "वीडियो"
                        name = f"{name}.mp4"
                    elif "image" in mime:
                        kind = "फ़ोटो"
                        if not path:
                            path = self._cache_photo(uri)
                        name = f"{name}.jpg"
                except Exception:
                    pass
                self._last_media = path
                self._last_name = name
                self._last_kind = kind
                if kind == "फ़ोटो" and path:
                    self._pending_photo = path
                    self.preview_lbl.text = _safe_text(f"फ़ोटो जुड़ी: {name}")
                    self.preview_lbl.height = dp(22)
                Clock.schedule_once(
                    lambda dt: self._handle_prompt(
                        f"{kind}: {name}",
                        image_path=(path if kind == "फ़ोटो" else ""),
                        media_path=path,
                        media_name=name,
                        media_kind=kind,
                    ),
                    0,
                )
            elif req_code == self._req_mic and res_code == -1 and intent:
                RecognizerIntent = autoclass("android.speech.RecognizerIntent")
                res = intent.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
                if res and res.size() > 0:
                    spoken = str(res.get(0) or "").strip()
                    if spoken:
                        Clock.schedule_once(lambda dt, sp=spoken: self._handle_prompt(sp), 0)
        except Exception:
            pass

    def _push_message(self, text="", is_user=False, image_path="", show_copy=True, speak=True):
        card = MessageCard(
            text=text,
            is_user=is_user,
            image_path=image_path,
            show_copy=show_copy,
        )
        row = SideChatRow(card=card, is_user=is_user)
        self.feed.add_widget(row)
        Clock.schedule_once(self._scroll_end, 0.05)
        if not is_user and speak and str(text or "").strip():
            self.speaker.speak(text)

    def _make_reply(self, prompt, media_path="", media_name="", media_kind=""):
        if self.brain and hasattr(self.brain, "process_request"):
            try:
                res = self.brain.process_request(
                    user_text=prompt,
                    media_path=media_path or self._last_media,
                    media_name=media_name or self._last_name,
                    media_kind=media_kind or self._last_kind,
                )
                if res and str(res).strip():
                    return _safe_text(res).strip()
            except Exception:
                pass
        return _safe_text(f"REDX प्लान तैयार है: {prompt}")

    def _handle_prompt(self, prompt, image_path="", media_path="", media_name="", media_kind=""):
        if self._busy:
            return
        self._busy = True
        clean = " ".join(str(prompt or "").split()).strip()[:6000]
        if clean:
            self._notes.append(clean)
            self._notes = self._notes[-400:]

        img = image_path or self._pending_photo
        self._pending_photo = ""
        self.preview_lbl.text = ""
        self.preview_lbl.height = dp(0)

        self._push_message(clean or "मीडिया", is_user=True, image_path=img, show_copy=False, speak=False)
        reply = self._make_reply(clean, media_path=media_path, media_name=media_name, media_kind=media_kind)

        def _done(dt):
            self._busy = False
            self._push_message(reply, is_user=False, show_copy=True, speak=True)
            self._save_state()

        threading.Thread(target=lambda: (time.sleep(0.15), Clock.schedule_once(_done, 0)), daemon=True).start()

    def _send_text(self, instance=None):
        raw = " ".join(str(self.txt_input.text or "").split()).strip()[:6000]
        if not raw and not self._pending_photo:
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
            self._screen._save_state()
            self._screen.speaker.stop()
        return True

    def on_stop(self):
        if self._screen:
            self._screen._save_state()
            self._screen.speaker.shutdown()


if __name__ == "__main__":
    RedxMainApp().run()
