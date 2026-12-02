import os
import threading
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

try:
    from plyer import tts
except Exception:
    tts = None

try:
    from redx_engine import REDXCoreEngine
except Exception:
    REDXCoreEngine = None


Window.clearcolor = (0.05, 0.05, 0.07, 1)


class REDXStudioUI(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=dp(12), spacing=dp(10), **kwargs)

        self.voice_enabled = True
        self.attached_media_path = ""
        self.channel_or_email = "creator@example.com"

        self.engine = None
        if REDXCoreEngine is not None:
            self.engine = REDXCoreEngine(on_notify=self._on_engine_notify)

        self._build_top_bar()
        self._build_chat_area()
        self._build_action_strip()
        self._build_input_bar()

        self._append_message(
            "REDX",
            "REDX Studio Ready.\n"
            "- Paste script for full line-by-line character & animation plan.\n"
            "- Attach video (+) for long/gallery edit blueprint.\n"
            "- Background jobs alert you automatically when finished."
        )

    def _build_top_bar(self):
        top = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))

        title_lbl = Label(
            text="REDX",
            bold=True,
            font_size=dp(20),
            color=(1, 0.22, 0.28, 1),
            halign="left",
            valign="middle",
            size_hint_x=0.45,
        )
        title_lbl.bind(size=self._sync_text_size)

        self.status_lbl = Label(
            text="READY",
            font_size=dp(12),
            color=(0.65, 0.85, 0.70, 1),
            halign="center",
            valign="middle",
            size_hint_x=0.25,
        )
        self.status_lbl.bind(size=self._sync_text_size)

        self.voice_btn = Button(
            text="VOICE ON",
            size_hint_x=0.30,
            background_normal="",
            background_color=(0.16, 0.55, 0.32, 1),
            color=(1, 1, 1, 1),
            bold=True,
        )
        self.voice_btn.bind(on_press=self._toggle_voice)

        top.add_widget(title_lbl)
        top.add_widget(self.status_lbl)
        top.add_widget(self.voice_btn)
        self.add_widget(top)

    def _build_chat_area(self):
        self.scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        self.chat_box = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(10),
            padding=(dp(4), dp(4)),
        )
        self.chat_box.bind(minimum_height=self.chat_box.setter("height"))
        self.scroll.add_widget(self.chat_box)
        self.add_widget(self.scroll)

    def _build_action_strip(self):
        strip = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))

        anim_btn = Button(
            text="ANIMATION PLAN",
            background_normal="",
            background_color=(0.14, 0.16, 0.24, 1),
            color=(0.95, 0.95, 1, 1),
            font_size=dp(11),
            bold=True,
        )
        anim_btn.bind(on_press=lambda *_: self._run_animation_job())

        edit_btn = Button(
            text="VIDEO EDIT PLAN",
            background_normal="",
            background_color=(0.14, 0.16, 0.24, 1),
            color=(0.95, 0.95, 1, 1),
            font_size=dp(11),
            bold=True,
        )
        edit_btn.bind(on_press=lambda *_: self._run_video_edit_job())

        thumb_btn = Button(
            text="THUMBNAIL",
            background_normal="",
            background_color=(0.14, 0.16, 0.24, 1),
            color=(0.95, 0.95, 1, 1),
            font_size=dp(11),
            bold=True,
        )
        thumb_btn.bind(on_press=lambda *_: self._run_thumbnail_job())

        strip.add_widget(anim_btn)
        strip.add_widget(edit_btn)
        strip.add_widget(thumb_btn)
        self.add_widget(strip)

    def _build_input_bar(self):
        bar = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(6))

        plus_btn = Button(
            text="+",
            size_hint_x=None,
            width=dp(44),
            background_normal="",
            background_color=(0.18, 0.18, 0.24, 1),
            color=(1, 1, 1, 1),
            font_size=dp(18),
            bold=True,
        )
        plus_btn.bind(on_press=self._on_attach_press)

        mic_btn = Button(
            text="MIC",
            size_hint_x=None,
            width=dp(54),
            background_normal="",
            background_color=(0.22, 0.22, 0.30, 1),
            color=(1, 1, 1, 1),
            font_size=dp(12),
            bold=True,
        )
        mic_btn.bind(on_press=self._on_mic_press)

        self.input_box = TextInput(
            hint_text="Enter script, channel/email, or prompt...",
            multiline=False,
            background_normal="",
            background_color=(0.11, 0.12, 0.16, 1),
            foreground_color=(1, 1, 1, 1),
            hint_text_color=(0.55, 0.58, 0.65, 1),
            padding=[dp(10), dp(14)],
        )
        self.input_box.bind(on_text_validate=lambda *_: self._on_send_press())

        send_btn = Button(
            text="SEND",
            size_hint_x=None,
            width=dp(68),
            background_normal="",
            background_color=(0.85, 0.18, 0.24, 1),
            color=(1, 1, 1, 1),
            font_size=dp(12),
            bold=True,
        )
        send_btn.bind(on_press=self._on_send_press)

        bar.add_widget(plus_btn)
        bar.add_widget(mic_btn)
        bar.add_widget(self.input_box)
        bar.add_widget(send_btn)
        self.add_widget(bar)

    def _sync_text_size(self, instance, value):
        instance.text_size = (value[0], None)

    def _toggle_voice(self, *_):
        self.voice_enabled = not self.voice_enabled
        if self.voice_enabled:
            self.voice_btn.text = "VOICE ON"
            self.voice_btn.background_color = (0.16, 0.55, 0.32, 1)
        else:
            self.voice_btn.text = "VOICE OFF"
            self.voice_btn.background_color = (0.35, 0.35, 0.40, 1)

    def _speak(self, text: str):
        if not self.voice_enabled or tts is None:
            return
        try:
            tts.speak(text[:240])
        except Exception:
            pass

    def _on_attach_press(self, *_):
        sample_candidates = [
            "/sdcard/DCIM/Camera",
            "/sdcard/Download",
            os.getcwd(),
        ]
        found_file = ""
        for folder in sample_candidates:
            if os.path.isdir(folder):
                for fname in sorted(os.listdir(folder)):
                    if fname.lower().endswith((".mp4", ".mkv", ".mov", ".txt", ".json")):
                        found_file = os.path.join(folder, fname)
                        break
            if found_file:
                break

        if found_file:
            self.attached_media_path = found_file
            self._append_message("YOU", f"Attached: {found_file}")
        else:
            self.attached_media_path = "/sdcard/DCIM/long_session.mp4"
            self._append_message(
                "REDX",
                f"No file found on scan; set target path: {self.attached_media_path}"
            )

    def _on_mic_press(self, *_):
        self.status_lbl.text = "MIC READY"
        self._append_message(
            "REDX",
            "Mic trigger ready. Type or dictate your script/command and press SEND."
        )

    def _on_send_press(self, *_):
        text = self.input_box.text.strip()
        if not text:
            return
        self.input_box.text = ""

        if "@" in text and " " not in text:
            self.channel_or_email = text
            self._append_message("YOU", f"Channel/Email set: {text}")
            self._append_message("REDX", f"Active target updated to {text}.")
            return

        self._append_message("YOU", text)
        self._run_animation_job(custom_script=text)

    def _run_animation_job(self, custom_script: str = ""):
        script = custom_script.strip() or self.input_box.text.strip()
        if not script:
            script = (
                "Lead: Every single week we drop a full animation episode.\n"
                "Roaster: Others take months, you turn long scripts into action.\n"
                "Narrator: Scene by scene, character by character, built to scale."
            )

        self.status_lbl.text = "ANIMATING"
        if self.engine is None:
            lines = [ln.strip() for ln in script.splitlines() if ln.strip()]
            self._append_message("REDX", f"Planned {len(lines)} animation beats.")
            self.status_lbl.text = "READY"
            return

        plan = self.engine.parse_script_to_animation(script_text=script)
        job = self.engine.start_background_job(
            job_type="animation",
            channel_or_email=self.channel_or_email,
            payload=plan,
            simulated_steps=3,
            step_delay_sec=0.3,
        )
        self._append_message(
            "REDX",
            f"Background animation job started ({job.job_id}): "
            f"{plan['total_scenes']} scenes, ~{plan['estimated_minutes']} min."
        )

    def _run_video_edit_job(self, *_):
        src = self.attached_media_path or "/sdcard/DCIM/stream_2hr.mp4"
        self.status_lbl.text = "EDITING"
        if self.engine is None:
            self._append_message("REDX", f"Edit queued for {src}.")
            self.status_lbl.text = "READY"
            return

        blueprint = self.engine.build_video_edit_blueprint(
            source_path=src,
            source_duration_minutes=120.0,
            target_mode="highlights_and_shorts",
            include_memes_and_trollface=True,
        )
        job = self.engine.start_background_job(
            job_type="long_video_edit",
            channel_or_email=self.channel_or_email,
            payload=blueprint,
            simulated_steps=3,
            step_delay_sec=0.3,
        )
        self._append_message(
            "REDX",
            f"Background video edit job started ({job.job_id}): "
            f"{blueprint['total_blocks']} blocks for {src}."
        )

    def _run_thumbnail_job(self, *_):
        self.status_lbl.text = "THUMBNAIL"
        if self.engine is None:
            self._append_message("REDX", "Thumbnail job started.")
            self.status_lbl.text = "READY"
            return

        job = self.engine.start_background_job(
            job_type="thumbnail",
            channel_or_email=self.channel_or_email,
            payload={"title": "High-Contrast Thumbnail Pack"},
            simulated_steps=2,
            step_delay_sec=0.3,
        )
        self._append_message("REDX", f"Background thumbnail job started ({job.job_id}).")

    def _on_engine_notify(self, message: str, job):
        Clock.schedule_once(lambda *_: self._handle_ui_alert(message, job), 0)

    def _handle_ui_alert(self, message: str, job):
        self.status_lbl.text = "READY"
        safe_msg = (
            f"Job {job.job_id} ({job.job_type}) status: {job.status.upper()}\n"
            f"{job.summary}"
        )
        self._append_message("REDX ALERT", safe_msg)
        self._speak(f"{job.job_type} job completed.")

    def _append_message(self, sender: str, body: str):
        stamp = datetime.now().strftime("%H:%M")
        card = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            padding=dp(10),
            spacing=dp(4),
        )

        header = Label(
            text=f"{sender}  [{stamp}]",
            bold=True,
            font_size=dp(12),
            color=(1, 0.32, 0.36, 1) if "REDX" in sender else (0.55, 0.80, 1, 1),
            halign="left",
            valign="top",
            size_hint_y=None,
            height=dp(18),
        )
        header.bind(size=self._sync_text_size)

        content = Label(
            text=body,
            font_size=dp(13),
            color=(0.93, 0.94, 0.97, 1),
            halign="left",
            valign="top",
            size_hint_y=None,
        )
        content.bind(size=self._sync_text_size)
        content.bind(texture_size=lambda inst, val: setattr(inst, "height", max(dp(24), val[1])))

        card.add_widget(header)
        card.add_widget(content)
        card.bind(minimum_height=card.setter("height"))

        self.chat_box.add_widget(card)
        Clock.schedule_once(lambda *_: setattr(self.scroll, "scroll_y", 0), 0.05)


class REDXApp(App):
    def build(self):
        self.title = "REDX"
        return REDXStudioUI()


if __name__ == "__main__":
    REDXApp().run()
