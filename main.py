from datetime import datetime
import time

from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle, Rotate
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import platform

try:
    from plyer import tts
except Exception:
    tts = None

try:
    from plyer import filechooser
except Exception:
    filechooser = None

try:
    from redx_engine import REDXCoreEngine
except Exception:
    REDXCoreEngine = None


Window.clearcolor = (0.01, 0.01, 0.015, 1)
Window.softinput_mode = "pan"


class SelectableTextBlock(TextInput):
    """Read-only text box that lets the user select text by hand and auto-sizes cleanly."""

    def __init__(self, **kwargs):
        super().__init__(
            readonly=True,
            multiline=True,
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            foreground_color=(0.97, 0.97, 0.98, 1),
            cursor_color=(1.0, 1.0, 1.0, 1),
            selection_color=(0.35, 0.35, 0.40, 0.55),
            padding=[dp(2), dp(2)],
            size_hint_y=None,
            **kwargs,
        )
        self.bind(width=self._recalc_height, text=self._recalc_height)

    def _recalc_height(self, *_):
        w = max(dp(40), self.width - dp(6))
        lines = self.text.split("\n") if self.text else [""]
        avg_chars = max(14, int(w / max(dp(7), self.font_size * 0.56)))
        total_lines = 0
        for ln in lines:
            total_lines += max(1, (len(ln) + avg_chars - 1) // avg_chars)
        line_h = self.font_size * 1.40
        self.height = max(dp(26), total_lines * line_h + dp(10))


class CircularSpinner(Widget):
    def __init__(self, size_dp=20, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(size_dp), dp(size_dp)), **kwargs)
        self._angle = 0.0
        self._ev = None

        with self.canvas.before:
            Color(0.25, 0.25, 0.28, 0.45)
            self._track = Line(circle=(0, 0, dp(size_dp) * 0.40, 0, 360), width=dp(2.0))

        with self.canvas:
            Color(1.0, 1.0, 1.0, 1.0)
            self._rot = Rotate(angle=0, origin=self.center)
            self._arc = Line(circle=(0, 0, dp(size_dp) * 0.40, 0, 95), width=dp(2.4))

        self.bind(pos=self._sync_geometry, size=self._sync_geometry)

    def _sync_geometry(self, *_):
        cx, cy = self.center
        rad = min(self.width, self.height) * 0.40
        self._track.circle = (cx, cy, rad, 0, 360)
        self._arc.circle = (cx, cy, rad, 0, 95)
        self._rot.origin = (cx, cy)

    def start(self):
        if self._ev is None:
            self._ev = Clock.schedule_interval(self._tick, 1 / 45.0)

    def stop(self):
        if self._ev is not None:
            self._ev.cancel()
            self._ev = None

    def _tick(self, dt):
        self._angle = (self._angle - dt * 360.0) % 360.0
        self._rot.angle = self._angle


class REDXCleanCanvas(BoxLayout):
    REQUEST_GALLERY = 7001

    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=[dp(14), dp(12)], spacing=dp(10), **kwargs)

        self.voice_enabled = True
        self.gallery_items = []
        self.channel_or_email = "creator@example.com"
        self._last_gallery_ts = 0.0
        self._busy_timeout_ev = None
        self.last_bot_text = ""
        self.engine = REDXCoreEngine(on_notify=self._on_notify) if REDXCoreEngine else None

        self._build_header()
        self._build_stream()
        self._build_composer()

        if platform == "android":
            self._bind_activity()

        self._post_bot(
            "एवंत रेडडी तैयार है।\n"
            "• 'hi' या कोई भी बात लिखो या भेजो।\n"
            "• '+' से गैलरी की फ़ोटो/वीडियो चुनें — स्पिनर तुरंत रुककर प्रीव्यू दिखेगा।\n"
            "• ऊपर STOP/PLAY से आवाज़ रोकें या चालू करें।\n"
            "• नीचे COPY से आखिरी जवाब कॉपी करें या टेक्स्ट को हाथ से सिलेक्ट करें।",
            speak=False,
        )

    def _build_header(self):
        bar = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))

        brand = Label(
            text="एवंत रेडडी",
            bold=True,
            font_size=dp(20),
            color=(1.0, 1.0, 1.0, 1.0),
            halign="left",
            valign="middle",
        )
        brand.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))

        self.header_spinner = CircularSpinner(size_dp=20)
        self.header_spinner.pos_hint = {"center_y": 0.5}
        self.header_spinner.opacity = 0

        self.audio_btn = Button(
            text="STOP",
            size_hint=(None, None),
            size=(dp(76), dp(32)),
            pos_hint={"center_y": 0.5},
            background_normal="",
            background_color=(0.10, 0.10, 0.12, 1),
            color=(1.0, 1.0, 1.0, 1),
            font_size=dp(11),
            bold=True,
        )
        self.audio_btn.bind(on_press=self._toggle_play_stop)

        bar.add_widget(brand)
        bar.add_widget(self.header_spinner)
        bar.add_widget(self.audio_btn)
        self.add_widget(bar)

    def _set_busy(self, busy: bool, auto_stop_sec: float = 2.5):
        if self._busy_timeout_ev is not None:
            self._busy_timeout_ev.cancel()
            self._busy_timeout_ev = None

        if busy:
            self.header_spinner.opacity = 1
            self.header_spinner.start()
            if auto_stop_sec and auto_stop_sec > 0:
                self._busy_timeout_ev = Clock.schedule_once(lambda *_: self._set_busy(False), auto_stop_sec)
        else:
            self.header_spinner.stop()
            self.header_spinner.opacity = 0

    def _build_stream(self):
        self.scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        self.stream = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(14),
            padding=[dp(2), dp(6)],
        )
        self.stream.bind(minimum_height=self.stream.setter("height"))
        self.scroll.add_widget(self.stream)
        self.add_widget(self.scroll)

    def _build_composer(self):
        box = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(6))

        plus_btn = Button(
            text="+",
            size_hint=(None, None),
            size=(dp(38), dp(42)),
            pos_hint={"center_y": 0.5},
            background_normal="",
            background_color=(0.10, 0.10, 0.12, 1),
            color=(1.0, 1.0, 1.0, 1),
            font_size=dp(20),
            bold=True,
        )
        plus_btn.bind(on_press=self._open_gallery)

        mic_btn = Button(
            text="MIC",
            size_hint=(None, None),
            size=(dp(44), dp(42)),
            pos_hint={"center_y": 0.5},
            background_normal="",
            background_color=(0.10, 0.10, 0.12, 1),
            color=(0.95, 0.95, 0.97, 1),
            font_size=dp(10.5),
            bold=True,
        )
        mic_btn.bind(on_press=self._on_mic)

        self.copy_btn = Button(
            text="COPY",
            size_hint=(None, None),
            size=(dp(48), dp(42)),
            pos_hint={"center_y": 0.5},
            background_normal="",
            background_color=(0.10, 0.10, 0.12, 1),
            color=(1.0, 1.0, 1.0, 1),
            font_size=dp(10),
            bold=True,
        )
        self.copy_btn.bind(on_press=self._copy_last_reply)

        self.input_field = TextInput(
            hint_text="यहाँ लिखें या भेजें...",
            multiline=False,
            background_normal="",
            background_active="",
            background_color=(0.08, 0.08, 0.10, 1),
            foreground_color=(1.0, 1.0, 1.0, 1),
            hint_text_color=(0.55, 0.55, 0.60, 1),
            cursor_color=(1.0, 1.0, 1.0, 1),
            padding=[dp(10), dp(14)],
            font_size=dp(13),
            size_hint_y=None,
            height=dp(44),
            pos_hint={"center_y": 0.5},
        )
        self.input_field.bind(on_text_validate=lambda *_: self._on_send())
        self.input_field.bind(focus=self._on_input_focus)

        send_btn = Button(
            text="SEND",
            size_hint=(None, None),
            size=(dp(56), dp(42)),
            pos_hint={"center_y": 0.5},
            background_normal="",
            background_color=(0.92, 0.92, 0.95, 1),
            color=(0.02, 0.02, 0.03, 1),
            font_size=dp(10.5),
            bold=True,
        )
        send_btn.bind(on_press=self._on_send)

        box.add_widget(plus_btn)
        box.add_widget(mic_btn)
        box.add_widget(self.copy_btn)
        box.add_widget(self.input_field)
        box.add_widget(send_btn)
        self.add_widget(box)

    def _on_input_focus(self, _inst, focused):
        if focused:
            Window.softinput_mode = "pan"
            Clock.schedule_once(lambda *_: setattr(self.scroll, "scroll_y", 0), 0.15)

    def _stop_tts(self):
        if tts is None:
            return
        try:
            if hasattr(tts, "stop"):
                tts.stop()
        except Exception:
            pass

    def _toggle_play_stop(self, *_):
        if self.voice_enabled:
            self.voice_enabled = False
            self._stop_tts()
            self.audio_btn.text = "PLAY"
            self.audio_btn.color = (0.75, 0.95, 0.80, 1)
        else:
            self.voice_enabled = True
            self.audio_btn.text = "STOP"
            self.audio_btn.color = (1.0, 1.0, 1.0, 1)
            if self.last_bot_text:
                self._speak(self.last_bot_text)

    def _speak(self, text: str):
        if not self.voice_enabled or tts is None:
            return
        try:
            self._stop_tts()
            tts.speak(text[:260])
        except Exception:
            pass

    def _copy_last_reply(self, *_):
        target = self.last_bot_text or self.input_field.text
        if not target:
            return
        try:
            Clipboard.copy(target)
            orig = self.copy_btn.text
            self.copy_btn.text = "COPIED"
            Clock.schedule_once(lambda *_: setattr(self.copy_btn, "text", orig), 1.2)
        except Exception:
            pass

    def _open_gallery(self, *_):
        now = time.monotonic()
        if now - self._last_gallery_ts < 1.0:
            return
        self._last_gallery_ts = now

        self._set_busy(True, auto_stop_sec=2.5)

        if platform == "android":
            try:
                from android import mActivity
                from jnius import autoclass

                Intent = autoclass("android.content.Intent")
                intent = Intent(Intent.ACTION_GET_CONTENT)
                intent.setType("*/*")
                intent.putExtra(Intent.EXTRA_MIME_TYPES, ["image/*", "video/*"])
                intent.addCategory(Intent.CATEGORY_OPENABLE)
                mActivity.startActivityForResult(intent, self.REQUEST_GALLERY)
                self._post_bot("गैलरी खोली जा रही है...", speak=False)
                return
            except Exception as exc:
                self._set_busy(False)
                self._post_bot(f"गैलरी त्रुटि: {exc}", speak=False)

        if filechooser is not None:
            try:
                filechooser.open_file(on_selection=self._on_file_picked)
                return
            except Exception:
                pass

        self._set_busy(False)
        self._post_bot("गैलरी पिकर उपलब्ध नहीं है।", speak=False)

    def _bind_activity(self):
        try:
            from android import activity

            activity.bind(on_activity_result=self._on_activity_result)
        except Exception:
            pass

    def _resolve_android_uri_to_file(self, uri_str: str):
        if platform != "android":
            return uri_str
        try:
            from android import mActivity
            from jnius import autoclass

            Uri = autoclass("android.net.Uri")
            parsed = Uri.parse(uri_str)
            scheme = parsed.getScheme()
            if scheme == "file":
                return parsed.getPath()
            if scheme == "content":
                cr = mActivity.getContentResolver()
                cache_dir = mActivity.getCacheDir().getAbsolutePath()
                ext = ".jpg"
                mime = cr.getType(parsed) or ""
                if "png" in mime:
                    ext = ".png"
                elif "webp" in mime:
                    ext = ".webp"
                elif "video" in mime:
                    ext = ".mp4"

                out_path = f"{cache_dir}/avant_preview_{int(time.time() * 1000)}{ext}"
                ins = cr.openInputStream(parsed)
                if ins is None:
                    return None
                FileOutputStream = autoclass("java.io.FileOutputStream")
                fos = FileOutputStream(out_path)
                buf = bytearray(8192)
                while True:
                    n = ins.read(buf)
                    if n == -1:
                        break
                    fos.write(buf, 0, n)
                fos.flush()
                fos.close()
                ins.close()
                return out_path
        except Exception:
            return None
        return uri_str

    def _on_activity_result(self, request_code, result_code, intent):
        self._set_busy(False)
        if request_code != self.REQUEST_GALLERY or intent is None:
            return
        try:
            uri = intent.getData()
            if uri is not None:
                raw_uri = uri.toString()
                local_path = self._resolve_android_uri_to_file(raw_uri)
                chosen = local_path or raw_uri
                self.gallery_items.append(chosen)
                self._post_media_preview(chosen, raw_uri)
                self._post_bot("मीडिया जुड़ गया है। 'edit', 'dub', या 'thumbnail' लिखें।", speak=True)
        except Exception as exc:
            self._post_bot(f"मीडिया नहीं पढ़ा जा सका: {exc}", speak=False)

    def _on_file_picked(self, selection):
        self._set_busy(False)
        if not selection:
            return
        chosen = selection[0]
        self.gallery_items.append(chosen)
        self._post_media_preview(chosen, chosen)
        self._post_bot("मीडिया जुड़ गया है। 'edit', 'dub', या 'thumbnail' लिखें।", speak=True)

    def _post_media_preview(self, local_or_path: str, raw_label: str):
        is_video = any(local_or_path.lower().endswith(ext) for ext in (".mp4", ".mkv", ".mov", ".avi", ".webm"))
        card = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            padding=[dp(10), dp(10)],
            spacing=dp(8),
        )
        with card.canvas.before:
            Color(0.05, 0.05, 0.07, 1)
            bg = Rectangle(pos=card.pos, size=card.size)
            Color(0.26, 0.26, 0.30, 0.8)
            border = Line(rectangle=(card.x, card.y, card.width, card.height), width=dp(1))

        def _sync_card(inst, *_):
            bg.pos = inst.pos
            bg.size = inst.size
            border.rectangle = (inst.x, inst.y, inst.width, inst.height)

        card.bind(pos=_sync_card, size=_sync_card)

        lbl = Label(
            text=f"चुना गया मीडिया  •  {datetime.now().strftime('%H:%M')}\n{raw_label}",
            font_size=dp(12),
            color=(0.90, 0.90, 0.94, 1),
            halign="left",
            valign="top",
            size_hint_y=None,
        )
        lbl.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
        lbl.bind(texture_size=lambda inst, val: setattr(inst, "height", max(dp(28), val[1] + dp(6))))
        card.add_widget(lbl)

        if not is_video:
            img = Image(
                source=local_or_path,
                size_hint_y=None,
                height=dp(220),
                allow_stretch=True,
                keep_ratio=True,
            )
            card.add_widget(img)
        else:
            vid_note = Label(
                text="[वीडियो एडिटिंग के लिए तैयार]",
                bold=True,
                font_size=dp(12),
                color=(1.0, 1.0, 1.0, 1),
                halign="left",
                valign="middle",
                size_hint_y=None,
                height=dp(36),
            )
            vid_note.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
            card.add_widget(vid_note)

        card.bind(minimum_height=card.setter("height"))
        self.stream.add_widget(card)
        Clock.schedule_once(lambda *_: setattr(self.scroll, "scroll_y", 0), 0.05)

    def _on_mic(self, *_):
        self._post_bot("हाँ कहो क्या है?", speak=True)

    def _on_send(self, *_):
        text = self.input_field.text.strip()
        if not text:
            return
        self.input_field.text = ""
        self._post_user(text)

        low = text.lower().strip(" .!?")
        if low in ("hi", "hii", "hiii", "hello", "hey", "hai", "haay", "हाय", "हेलो"):
            self._post_bot("हाँ कहो क्या है?", speak=True)
            return

        if any(k in low for k in ("naam kya hai", "tumhara naam", "your name", "who are you", "kaun ho", "नाम क्या है", "तुम्हारा नाम")):
            self._post_bot("मैं एवंत रेडडी हूँ — तुम्हारा क्रिएटर असिस्टेंट।", speak=True)
            return

        if "@" in text and " " not in text:
            self.channel_or_email = text
            self._post_bot(f"टारगेट सेट हो गया: {text}", speak=True)
            return

        if "thumb" in low or "थंबनेल" in text:
            self._start_job(
                "thumbnail",
                {"title": text, "style": "3D High-Contrast Black & White"},
                f"थंबनेल पैक शुरू: {text}",
            )
        elif "dub" in low or "voice" in low or "डब" in text or "आवाज" in text:
            self._start_job("voice_dubbing", {"note": text}, "वॉइस डबिंग शुरू हो गई है।")
        elif "edit" in low or "cut" in low or "video" in low or "stream" in low or "एडिट" in text or "वीडियो" in text:
            src = self.gallery_items[-1] if self.gallery_items else "/sdcard/DCIM/stream_2hr.mp4"
            bp = (
                self.engine.build_video_edit_blueprint(source_path=src)
                if self.engine
                else {"source_path": src, "total_blocks": 1}
            )
            self._start_job("long_video_edit", bp, f"वीडियो एडिटिंग शुरू: {src}")
        else:
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            is_explicit_script = low.startswith("script:") or low.startswith("animate:") or text.startswith("स्क्रिप्ट:")
            has_dialogue_colon = ":" in text and not low.startswith(
                ("kya ", "kyun ", "kaise ", "kab ", "kahan ", "what ", "why ", "how ")
            )
            if is_explicit_script or len(lines) >= 2 or has_dialogue_colon or len(text) >= 80:
                self._process_script_and_animate(text)
            else:
                self._post_bot(
                    f"मैंने सुना: '{text}'। एनिमेशन के लिए 'script:' के साथ या 2+ लाइनों में स्क्रिप्ट भेजें।",
                    speak=True,
                )

    def _process_script_and_animate(self, script_text: str):
        clean_script = script_text
        for prefix in ("script:", "animate:", "स्क्रिप्ट:"):
            if clean_script.lower().startswith(prefix):
                clean_script = clean_script[len(prefix) :].strip()

        if self.engine:
            plan = self.engine.parse_script_to_animation(script_text=clean_script)
            preview_lines = []
            for sc in plan["scenes"][:8]:
                preview_lines.append(
                    f"Line {sc['scene_number']} -> [{sc['speaker']}] ({sc['emotion']})\n"
                    f"   Action: {sc['animation_action']} | Camera: {sc['camera_style']}"
                )
            if plan["total_scenes"] > 8:
                preview_lines.append(f"... +{plan['total_scenes'] - 8} more scenes mapped.")

            breakdown = "\n".join(preview_lines)
            self._post_bot(
                f"Script Mapped ({plan['total_scenes']} scenes, ~{plan['estimated_minutes']} min):\n{breakdown}",
                speak=False,
            )
            self._start_job(
                "animation",
                plan,
                f"एनिमेशन जॉब चल रहा है ({plan['total_scenes']} सीन)।",
            )
        else:
            lines = [ln.strip() for ln in clean_script.splitlines() if ln.strip()]
            self._post_bot(f"स्क्रिप्ट मैप हो गई ({len(lines)} लाइन)। एनिमेशन शुरू।", speak=True)

    def _start_job(self, job_type: str, payload: dict, start_msg: str):
        self._set_busy(True, auto_stop_sec=1.5)
        if self.engine:
            job = self.engine.start_background_job(
                job_type=job_type,
                channel_or_email=self.channel_or_email,
                payload=payload,
            )
            self._post_bot(f"{start_msg} [{job.job_id}]", speak=True)
        else:
            self._post_bot(start_msg, speak=True)

    def _on_notify(self, message: str, job):
        Clock.schedule_once(lambda *_: self._post_bot(f"पूरा हुआ [{job.job_id}]: {job.summary}", speak=True), 0)

    def _post_user(self, text: str):
        self._add_entry("आप", text, color=(0.75, 0.85, 1.0, 1))

    def _post_bot(self, text: str, speak: bool = True):
        self.last_bot_text = text
        self._add_entry("एवंत रेडडी", text, color=(1.0, 1.0, 1.0, 1))
        if speak:
            self._speak(text)

    def _add_entry(self, who: str, text: str, color):
        block = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4))

        lbl_who = Label(
            text=f"{who}  •  {datetime.now().strftime('%H:%M')}",
            bold=True,
            font_size=dp(11),
            color=color,
            halign="left",
            valign="middle",
            size_hint_y=None,
            height=dp(18),
        )
        lbl_who.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))

        body_box = SelectableTextBlock(text=text, font_size=dp(13.5))

        block.add_widget(lbl_who)
        block.add_widget(body_box)
        block.bind(minimum_height=block.setter("height"))

        self.stream.add_widget(block)
        Clock.schedule_once(lambda *_: setattr(self.scroll, "scroll_y", 0), 0.05)


class REDXApp(App):
    def build(self):
        self.title = "एवंत रेडडी"
        return REDXCleanCanvas()


if __name__ == "__main__":
    REDXApp().run()
