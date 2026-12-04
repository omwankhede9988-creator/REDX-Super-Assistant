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
from kivy.graphics import Color, Rectangle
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


def _gallery_dir():
    for path in ("/sdcard/DCIM/REDX", "/sdcard/Movies/REDX", "/sdcard/Download/REDX"):
        try:
            if os.path.isdir(os.path.dirname(path)):
                os.makedirs(path, exist_ok=True)
                return path
        except Exception:
            pass
    fallback = os.path.join(_app_dir(), "REDX_Gallery")
    try:
        os.makedirs(fallback, exist_ok=True)
    except Exception:
        pass
    return fallback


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


def make_label(text="", font_size=15, bold=False, color=(1, 1, 1, 1), halign="left", size_hint_y=None, height=None):
    kw = {
        "text": _safe_text(text),
        "font_size": dp(font_size),
        "bold": bold,
        "color": color,
        "halign": halign,
        "valign": "middle",
        "size_hint_y": size_hint_y,
    }
    if height is not None:
        kw["height"] = height
    if HINDI_FONT:
        kw["font_name"] = HINDI_FONT
    lbl = Label(**kw)
    lbl.bind(size=lambda inst, s: setattr(inst, "text_size", (max(dp(40), s[0]), s[1] if size_hint_y is not None else None)))
    return lbl


def make_button(text="", width=None, height=42, bg=(0.18, 0.24, 0.36, 1), fg=(1, 1, 1, 1), font_size=13):
    kw = {
        "text": _safe_text(text),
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
    if HINDI_FONT:
        kw["font_name"] = HINDI_FONT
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


class MessageCard(BoxLayout):
    def __init__(
        self,
        text="",
        is_user=False,
        image_path="",
        on_save=None,
        on_copy=None,
        show_actions=False,
        **kwargs,
    ):
        super().__init__(
            orientation="vertical",
            size_hint_y=None,
            height=dp(64),
            padding=[dp(12), dp(10)],
            spacing=dp(8),
            **kwargs,
        )
        bg = (0.15, 0.25, 0.42, 1) if is_user else (0.11, 0.12, 0.16, 1)
        with self.canvas.before:
            Color(*bg)
            self._rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(
            pos=lambda inst, p: setattr(self._rect, "pos", p),
            size=lambda inst, s: setattr(self._rect, "size", s),
        )

        total_h = dp(22)

        if image_path and os.path.exists(image_path):
            img_h = dp(155)
            img = Image(
                source=image_path,
                size_hint_y=None,
                height=img_h,
                allow_stretch=True,
                keep_ratio=True,
            )
            self.add_widget(img)
            total_h += img_h + dp(8)

        clean = _safe_text(text).strip()
        if clean:
            lines_est = max(1, sum(max(1, math.ceil(len(ln) / 28.0)) for ln in clean.split("\n")))
            lbl_h = max(dp(34), dp(22) * lines_est + dp(10))
            lbl = make_label(
                text=clean,
                font_size=15,
                color=(1, 1, 1, 1),
                halign="right" if is_user else "left",
                size_hint_y=None,
                height=lbl_h,
            )
            lbl.bind(width=lambda inst, w: setattr(inst, "text_size", (max(dp(50), w - dp(6)), None)))

            def _update_lbl_h(inst, ts):
                try:
                    if ts and ts[1] > dp(12):
                        new_h = max(inst.height, ts[1] + dp(10))
                        if abs(new_h - inst.height) > 1:
                            inst.height = new_h
                            self._recompute_height(total_h)
                except Exception:
                    pass

            lbl.bind(texture_size=_update_lbl_h)
            self.add_widget(lbl)
            self._text_lbl = lbl
        else:
            self._text_lbl = None

        if not is_user and show_actions:
            copy_btn = make_button(text="कॉपी करें", height=36, bg=(0.18, 0.25, 0.36, 1), font_size=13)

            def _do_copy(btn):
                if callable(on_copy):
                    on_copy(clean)
                btn.text = _safe_text("कॉपी हो गया")
                btn.background_color = (0.14, 0.52, 0.34, 1)

            copy_btn.bind(on_release=_do_copy)
            self.add_widget(copy_btn)

            save_btn = make_button(text="गैलरी में सेव करें", height=38, bg=(0.14, 0.48, 0.92, 1), font_size=13)

            def _do_save(btn):
                if callable(on_save):
                    on_save()
                btn.text = _safe_text("गैलरी में सेव हो गया")
                btn.background_color = (0.12, 0.62, 0.36, 1)

            save_btn.bind(on_release=_do_save)
            self.add_widget(save_btn)

        self._base_h = total_h
        self._recompute_height()
        Clock.schedule_once(lambda dt: self._recompute_height(), 0.05)

    def _recompute_height(self, *args):
        h = dp(20)
        for ch in self.children:
            h += max(dp(20), float(ch.height or 0)) + dp(8)
        self.height = max(dp(54), h)


class RedxScreen(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(
            orientation="vertical",
            padding=[dp(8), dp(8), dp(8), dp(14)],
            spacing=dp(8),
            **kwargs,
        )
        self.voice_enabled = True
        self._busy = False
        self._notes = []
        self._last_media = ""
        self._last_name = ""
        self._last_kind = ""
        self._pending_photo = ""
        self._req_media = 8101
        self._req_mic = 8102
        self.brain = RedxBrain() if RedxBrain else None
        self.speaker = HindiSpeaker()
        self._build()
        self._bind_system()
        self._load_state()
        self._push_message(
            "REDX तैयार है। '+' से फ़ोटो/वीडियो चुनें, 'पेस्ट' दबाएँ, या लिख/बोल कर स्क्रिप्ट दें।",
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
            if k > dp(40):
                self.padding = [dp(8), dp(8), dp(8), max(dp(14), k + dp(12))]
            else:
                self.padding = [dp(8), dp(8), dp(8), dp(14)]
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
            self.voice_enabled = bool(data.get("voice_enabled", True))
            self._notes = list(data.get("notes") or [])[-150:]
            self._sync_voice_btn()
        except Exception:
            pass

    def _save_state(self):
        try:
            with open(_state_file(), "w", encoding="utf-8") as f:
                json.dump(
                    {"voice_enabled": self.voice_enabled, "notes": self._notes[-150:]},
                    f,
                    ensure_ascii=False,
                )
            gdir = _gallery_dir()
            if self._last_media and os.path.exists(self._last_media):
                base = self._last_name or f"REDX_{int(time.time())}"
                shutil.copy2(self._last_media, os.path.join(gdir, f"REDX_{base}"))
            else:
                out_txt = os.path.join(gdir, f"REDX_Script_{int(time.time())}.txt")
                with open(out_txt, "w", encoding="utf-8") as tf:
                    tf.write("\n".join(self._notes[-30:]) or "REDX सेव तैयार")
        except Exception:
            pass

    def _sync_voice_btn(self):
        if self.voice_enabled:
            self.voice_btn.text = _safe_text("बोलना: चालू")
            self.voice_btn.background_color = (0.82, 0.22, 0.22, 1)
        else:
            self.voice_btn.text = _safe_text("बोलना: बंद")
            self.voice_btn.background_color = (0.20, 0.48, 0.88, 1)

    def _toggle_voice(self, btn):
        self.speaker.stop()
        self.voice_enabled = not self.voice_enabled
        self._sync_voice_btn()
        if self.voice_enabled:
            self.speaker.speak("REDX हिंदी आवाज़ चालू है")
        self._save_state()

    def _build(self):
        top = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        title = make_label(text="REDX", font_size=21, bold=True, color=(1, 1, 1, 1), halign="left", size_hint_y=1)
        title.bind(size=lambda inst, s: setattr(inst, "text_size", s))
        self.voice_btn = make_button(text="बोलना: चालू", width=116, height=42, bg=(0.82, 0.22, 0.22, 1))
        self.voice_btn.bind(on_release=self._toggle_voice)
        top.add_widget(title)
        top.add_widget(self.voice_btn)
        self.add_widget(top)

        self.preview_lbl = make_label(text="", font_size=12, color=(0.75, 0.88, 1, 1), halign="left", size_hint_y=None, height=0)
        self.preview_lbl.bind(size=lambda inst, s: setattr(inst, "text_size", s))
        self.add_widget(self.preview_lbl)

        self.scroll = ScrollView(do_scroll_x=False)
        self.feed = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(8),
            padding=[0, dp(4)],
        )
        self.feed.bind(minimum_height=self.feed.setter("height"))
        self.scroll.add_widget(self.feed)
        self.add_widget(self.scroll)

        bar = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        plus_btn = make_button(text="+", width=42, height=46, bg=(0.20, 0.22, 0.28, 1), font_size=20)
        plus_btn.bind(on_release=self._pick_media)

        inp_kw = {
            "hint_text": _safe_text("लिखें, पेस्ट करें या बोलें..."),
            "multiline": False,
            "background_color": (0.12, 0.13, 0.17, 1),
            "foreground_color": (1, 1, 1, 1),
            "hint_text_color": (0.62, 0.65, 0.72, 1),
            "cursor_color": (0.25, 0.70, 1, 1),
            "font_size": dp(15),
            "padding": [dp(10), dp(12)],
        }
        if HINDI_FONT:
            inp_kw["font_name"] = HINDI_FONT
        self.txt_input = TextInput(**inp_kw)
        self.txt_input.bind(on_text_validate=self._send_text)

        paste_btn = make_button(text="पेस्ट", width=58, height=46, bg=(0.20, 0.26, 0.38, 1))
        paste_btn.bind(on_release=self._paste_text)

        mic_btn = make_button(text="माइक", width=56, height=46, bg=(0.22, 0.24, 0.30, 1))
        mic_btn.bind(on_release=self._start_mic)

        send_btn = make_button(text="भेजें", width=62, height=46, bg=(0.15, 0.54, 0.98, 1))
        send_btn.bind(on_release=self._send_text)

        bar.add_widget(plus_btn)
        bar.add_widget(self.txt_input)
        bar.add_widget(paste_btn)
        bar.add_widget(mic_btn)
        bar.add_widget(send_btn)
        self.add_widget(bar)

    def _copy_text(self, txt):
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
                    def _do_clip():
                        try:
                            cm = act.getSystemService(Context.CLIPBOARD_SERVICE)
                            if cm:
                                cm.setPrimaryClip(ClipData.newPlainText("REDX", clean))
                        except Exception:
                            pass
                    act.runOnUiThread(_do_clip)
            except Exception:
                pass

    def _paste_text(self, btn=None):
        pasted = ""
        try:
            pasted = str(Clipboard.paste() or "").strip()
        except Exception:
            pasted = ""
        if not pasted and HAS_ANDROID and autoclass:
            try:
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                Context = autoclass("android.content.Context")
                act = getattr(PythonActivity, "mActivity", None)
                if act:
                    cm = act.getSystemService(Context.CLIPBOARD_SERVICE)
                    if cm and cm.hasPrimaryClip():
                        item = cm.getPrimaryClip().getItemAt(0)
                        if item:
                            pasted = str(item.coerceToText(act) or "").strip()
            except Exception:
                pass
        if pasted:
            existing = (self.txt_input.text or "").strip()
            merged = f"{existing} {pasted}".strip() if existing else pasted
            self.txt_input.text = _safe_text(merged)
            self.txt_input.focus = True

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
                    self.preview_lbl.height = dp(24)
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

    def _push_message(self, text="", is_user=False, image_path="", show_actions=False, speak=True):
        card = MessageCard(
            text=text,
            is_user=is_user,
            image_path=image_path,
            on_save=self._save_state,
            on_copy=self._copy_text,
            show_actions=show_actions,
        )
        self.feed.add_widget(card)
        Clock.schedule_once(self._scroll_end, 0.05)
        if not is_user and speak and self.voice_enabled and str(text or "").strip():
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
        clean = " ".join(str(prompt or "").split()).strip()
        if clean:
            self._notes.append(clean)
            self._notes = self._notes[-150:]

        img = image_path or self._pending_photo
        self._pending_photo = ""
        self.preview_lbl.text = ""
        self.preview_lbl.height = dp(0)

        self._push_message(clean or "मीडिया", is_user=True, image_path=img, speak=False)
        reply = self._make_reply(clean, media_path=media_path, media_name=media_name, media_kind=media_kind)

        def _done(dt):
            self._busy = False
            self._push_message(reply, is_user=False, show_actions=True, speak=True)
            self._save_state()

        threading.Thread(target=lambda: (time.sleep(0.15), Clock.schedule_once(_done, 0)), daemon=True).start()

    def _send_text(self, instance=None):
        raw = " ".join(str(self.txt_input.text or "").split()).strip()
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
