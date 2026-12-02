from datetime import datetime

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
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


# Clean Gemini-style deep black canvas
Window.clearcolor = (0.015, 0.015, 0.02, 1)


class REDXCleanCanvas(BoxLayout):
    REQUEST_GALLERY = 7001

    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=[dp(14), dp(12)], spacing=dp(10), **kwargs)

        self.voice_enabled = True
        self.gallery_items = []
        self.channel_or_email = "creator@example.com"
        self.engine = REDXCoreEngine(on_notify=self._on_notify) if REDXCoreEngine else None

        self._build_header()
        self._build_stream()
        self._build_composer()

        if platform == "android":
            self._bind_activity()

        self._post_bot(
            "REDX Ready.\n"
            "• Say 'hi' anytime.\n"
            "• Paste any script: I will map every single line to its character, emotion & animation action.\n"
            "• Type 'thumbnail' for high-contrast thumbnail pack, 'dub' for voice dubbing, or 'edit' for pro video editing.\n"
            "• Tap '+' to pick photos/videos from Gallery.",
            speak=False,
        )

    def _build_header(self):
        bar = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))

        brand = Label(
            text="REDX",
            bold=True,
            font_size=dp(20),
            color=(1.0, 0.25, 0.30, 1),
            halign="left",
            valign="middle",
        )
        brand.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))

        self.voice_toggle = Button(
            text="VOICE ON",
            size_hint=(None, None),
            size=(dp(88), dp(32)),
            pos_hint={"center_y": 0.5},
            background_normal="",
            background_color=(0.09, 0.10, 0.13, 1),
            color=(0.45, 0.90, 0.65, 1),
            font_size=dp(11),
            bold=True,
        )
        self.voice_toggle.bind(on_press=self._toggle_voice)

        bar.add_widget(brand)
        bar.add_widget(self.voice_toggle)
        self.add_widget(bar)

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
        box = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))

        plus_btn = Button(
            text="+",
            size_hint=(None, None),
            size=(dp(42), dp(42)),
            pos_hint={"center_y": 0.5},
            background_normal="",
            background_color=(0.08, 0.08, 0.11, 1),
            color=(0.95, 0.96, 0.98, 1),
            font_size=dp(20),
            bold=True,
        )
        plus_btn.bind(on_press=self._open_gallery)

        mic_btn = Button(
            text="MIC",
            size_hint=(None, None),
            size=(dp(48), dp(42)),
            pos_hint={"center_y": 0.5},
            background_normal="",
            background_color=(0.08, 0.08, 0.11, 1),
            color=(0.85, 0.87, 0.92, 1),
            font_size=dp(11),
            bold=True,
        )
        mic_btn.bind(on_press=self._on_mic)

        self.input_field = TextInput(
            hint_text="Ask REDX, paste script, thumbnail, dub or edit...",
            multiline=False,
            background_normal="",
            background_color=(0.06, 0.06, 0.08, 1),
            foreground_color=(0.96, 0.97, 0.99, 1),
            hint_text_color=(0.45, 0.48, 0.55, 1),
            padding=[dp(12), dp(12)],
            font_size=dp(13),
        )
        self.input_field.bind(on_text_validate=lambda *_: self._on_send())

        send_btn = Button(
            text="SEND",
            size_hint=(None, None),
            size=(dp(64), dp(42)),
            pos_hint={"center_y": 0.5},
            background_normal="",
            background_color=(0.85, 0.18, 0.25, 1),
            color=(1, 1, 1, 1),
            font_size=dp(11),
            bold=True,
        )
        send_btn.bind(on_press=self._on_send)

        box.add_widget(plus_btn)
        box.add_widget(mic_btn)
        box.add_widget(self.input_field)
        box.add_widget(send_btn)
        self.add_widget(box)

    def _toggle_voice(self, *_):
        self.voice_enabled = not self.voice_enabled
        if self.voice_enabled:
            self.voice_toggle.text = "VOICE ON"
            self.voice_toggle.color = (0.45, 0.90, 0.65, 1)
        else:
            self.voice_toggle.text = "VOICE OFF"
            self.voice_toggle.color = (0.60, 0.62, 0.68, 1)

    def _speak(self, text: str):
        if not self.voice_enabled or tts is None:
            return
        try:
            tts.speak(text[:220])
        except Exception:
            pass

    def _open_gallery(self, *_):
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
                self._post_bot("Opening gallery...", speak=False)
                return
            except Exception as exc:
                self._post_bot(f"Gallery error: {exc}", speak=False)

        if filechooser is not None:
            try:
                filechooser.open_file(on_selection=self._on_file_picked)
                return
            except Exception:
                pass

        self._post_bot("Gallery picker unavailable.", speak=False)

    def _bind_activity(self):
        try:
            from android import activity

            activity.bind(on_activity_result=self._on_activity_result)
        except Exception:
            pass

    def _on_activity_result(self, request_code, result_code, intent):
        if request_code != self.REQUEST_GALLERY or intent is None:
            return
        try:
            uri = intent.getData()
            if uri is not None:
                val = uri.toString()
                self.gallery_items.append(val)
                self._post_user(f"Selected: {val}")
                self._post_bot("Media attached. Say 'edit', 'dub', or 'thumbnail'.", speak=True)
        except Exception as exc:
            self._post_bot(f"Could not read media: {exc}", speak=False)

    def _on_file_picked(self, selection):
        if not selection:
            return
        self.gallery_items.extend(selection)
        self._post_user(f"Selected: {selection[0]}")
        self._post_bot("Media attached. Say 'edit', 'dub', or 'thumbnail'.", speak=True)

    def _on_mic(self, *_):
        self._post_bot("Haan kaho kya hai?", speak=True)

    def _on_send(self, *_):
        text = self.input_field.text.strip()
        if not text:
            return
        self.input_field.text = ""
        self._post_user(text)

        low = text.lower().strip(" .!?")
        if low in ("hi", "hii", "hiii", "hello", "hey", "hai", "haay"):
            self._post_bot("Haan kaho kya hai?", speak=True)
            return

        if "@" in text and " " not in text:
            self.channel_or_email = text
            self._post_bot(f"Target set: {text}", speak=True)
            return

        if "thumb" in low:
            self._start_job(
                "thumbnail",
                {"title": text, "style": "3D High-Contrast Neon & Matte Black"},
                f"Pro thumbnail pack started for: {text}",
            )
        elif "dub" in low or "voice" in low:
            self._start_job("voice_dubbing", {"note": text}, "Pro voice dubbing started.")
        elif "edit" in low or "cut" in low or "video" in low or "stream" in low:
            src = self.gallery_items[-1] if self.gallery_items else "/sdcard/DCIM/stream_2hr.mp4"
            bp = (
                self.engine.build_video_edit_blueprint(source_path=src)
                if self.engine
                else {"source_path": src, "total_blocks": 1}
            )
            self._start_job("long_video_edit", bp, f"Pro editing started for {src}.")
        else:
            self._process_script_and_animate(text)

    def _process_script_and_animate(self, script_text: str):
        if self.engine:
            plan = self.engine.parse_script_to_animation(script_text=script_text)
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
                f"High-impact animation job running ({plan['total_scenes']} scenes).",
            )
        else:
            lines = [ln.strip() for ln in script_text.splitlines() if ln.strip()]
            self._post_bot(f"Script mapped ({len(lines)} lines). Animation started.", speak=True)

    def _start_job(self, job_type: str, payload: dict, start_msg: str):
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
        Clock.schedule_once(lambda *_: self._post_bot(f"Completed [{job.job_id}]: {job.summary}", speak=True), 0)

    def _post_user(self, text: str):
        self._add_entry("You", text, color=(0.50, 0.80, 1.0, 1))

    def _post_bot(self, text: str, speak: bool = True):
        self._add_entry("REDX", text, color=(1.0, 0.28, 0.34, 1))
        if speak:
            self._speak(text)

    def _add_entry(self, who: str, text: str, color):
        block = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(3))

        lbl_who = Label(
            text=f"{who}  •  {datetime.now().strftime('%H:%M')}",
            bold=True,
            font_size=dp(11),
            color=color,
            halign="left",
            valign="top",
            size_hint_y=None,
            height=dp(16),
        )
        lbl_who.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))

        lbl_body = Label(
            text=text,
            font_size=dp(13.5),
            color=(0.95, 0.96, 0.98, 1),
            halign="left",
            valign="top",
            size_hint_y=None,
        )
        lbl_body.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
        lbl_body.bind(texture_size=lambda inst, val: setattr(inst, "height", max(dp(22), val[1])))

        block.add_widget(lbl_who)
        block.add_widget(lbl_body)
        block.bind(minimum_height=block.setter("height"))

        self.stream.add_widget(block)
        Clock.schedule_once(lambda *_: setattr(self.scroll, "scroll_y", 0), 0.05)


class REDXApp(App):
    def build(self):
        self.title = "REDX"
        return REDXCleanCanvas()


if __name__ == "__main__":
    REDXApp().run()
