import os
from datetime import datetime

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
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


Window.clearcolor = (0.02, 0.02, 0.025, 1)


class MessageCard(BoxLayout):
    def __init__(self, sender: str, body: str, is_user: bool = False, **kwargs):
        super().__init__(
            orientation="vertical",
            size_hint_y=None,
            padding=[dp(12), dp(10)],
            spacing=dp(4),
            **kwargs,
        )
        bg = (0.09, 0.10, 0.14, 1) if is_user else (0.055, 0.055, 0.065, 1)
        with self.canvas.before:
            Color(*bg)
            self._rect = Rectangle(pos=self.pos, size=self.size)

        self.bind(pos=self._sync_rect, size=self._sync_rect)

        head = Label(
            text=f"{sender}  •  {datetime.now().strftime('%H:%M')}",
            bold=True,
            font_size=dp(11),
            color=(0.45, 0.78, 1.0, 1) if is_user else (1.0, 0.25, 0.32, 1),
            halign="left",
            valign="top",
            size_hint_y=None,
            height=dp(16),
        )
        head.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))

        msg = Label(
            text=body,
            font_size=dp(13),
            color=(0.95, 0.96, 0.98, 1),
            halign="left",
            valign="top",
            size_hint_y=None,
        )
        msg.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
        msg.bind(texture_size=lambda inst, val: setattr(inst, "height", max(dp(22), val[1])))

        self.add_widget(head)
        self.add_widget(msg)
        self.bind(minimum_height=self.setter("height"))

    def _sync_rect(self, *_):
        self._rect.pos = self.pos
        self._rect.size = self.size


class REDXStudio(BoxLayout):
    REQUEST_GALLERY = 7001

    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=dp(10), spacing=dp(8), **kwargs)

        self.voice_enabled = True
        self.gallery_items = []
        self.channel_or_email = "creator@example.com"
        self.engine = REDXCoreEngine(on_notify=self._on_notify) if REDXCoreEngine else None

        self._build_top()
        self._build_feed()
        self._build_three_core_buttons()
        self._build_bottom_bar()

        if platform == "android":
            self._bind_activity_result()

        self._bot_say("REDX तैयार है। हाय बोलो या अपनी स्क्रिप्ट/वीडियो भेजकर काम शुरू करो।", speak=False)

    def _build_top(self):
        row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))

        title = Label(
            text="REDX",
            bold=True,
            font_size=dp(21),
            color=(1.0, 0.24, 0.30, 1),
            halign="left",
            valign="middle",
            size_hint_x=0.35,
        )
        title.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))

        self.status_lbl = Label(
            text="READY",
            bold=True,
            font_size=dp(11),
            color=(0.45, 0.85, 0.62, 1),
            halign="center",
            valign="middle",
            size_hint_x=0.35,
        )
        self.status_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))

        self.voice_btn = Button(
            text="VOICE ON",
            size_hint_x=0.30,
            background_normal="",
            background_color=(0.12, 0.52, 0.30, 1),
            color=(1, 1, 1, 1),
            bold=True,
            font_size=dp(11),
        )
        self.voice_btn.bind(on_press=self._toggle_voice)

        row.add_widget(title)
        row.add_widget(self.status_lbl)
        row.add_widget(self.voice_btn)
        self.add_widget(row)

    def _build_feed(self):
        self.scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        self.feed_box = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(8),
            padding=[dp(2), dp(4)],
        )
        self.feed_box.bind(minimum_height=self.feed_box.setter("height"))
        self.scroll.add_widget(self.feed_box)
        self.add_widget(self.scroll)

    def _build_three_core_buttons(self):
        # सिर्फ 3 मुख्य फीचर: एनिमेशन, वॉइस डबिंग, प्रोफेशनल एडिटिंग
        bar = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))

        btn_anim = Button(
            text="ANIMATION",
            background_normal="",
            background_color=(0.10, 0.11, 0.15, 1),
            color=(1, 1, 1, 1),
            bold=True,
            font_size=dp(11),
        )
        btn_anim.bind(on_press=lambda *_: self._run_animation())

        btn_dub = Button(
            text="VOICE DUBBING",
            background_normal="",
            background_color=(0.10, 0.11, 0.15, 1),
            color=(1, 1, 1, 1),
            bold=True,
            font_size=dp(11),
        )
        btn_dub.bind(on_press=lambda *_: self._run_dubbing())

        btn_edit = Button(
            text="PRO EDITING",
            background_normal="",
            background_color=(0.10, 0.11, 0.15, 1),
            color=(1, 1, 1, 1),
            bold=True,
            font_size=dp(11),
        )
        btn_edit.bind(on_press=lambda *_: self._run_pro_editing())

        bar.add_widget(btn_anim)
        bar.add_widget(btn_dub)
        bar.add_widget(btn_edit)
        self.add_widget(bar)

    def _build_bottom_bar(self):
        row = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(6))

        plus_btn = Button(
            text="+",
            size_hint_x=None,
            width=dp(44),
            background_normal="",
            background_color=(0.13, 0.14, 0.19, 1),
            color=(1, 1, 1, 1),
            font_size=dp(20),
            bold=True,
        )
        plus_btn.bind(on_press=self._open_gallery)

        mic_btn = Button(
            text="MIC",
            size_hint_x=None,
            width=dp(52),
            background_normal="",
            background_color=(0.15, 0.16, 0.22, 1),
            color=(1, 1, 1, 1),
            font_size=dp(11),
            bold=True,
        )
        mic_btn.bind(on_press=self._on_mic)

        self.input_box = TextInput(
            hint_text="Say hi, paste script, or type command...",
            multiline=False,
            background_normal="",
            background_color=(0.07, 0.075, 0.095, 1),
            foreground_color=(1, 1, 1, 1),
            hint_text_color=(0.50, 0.53, 0.60, 1),
            padding=[dp(10), dp(14)],
            font_size=dp(13),
        )
        self.input_box.bind(on_text_validate=lambda *_: self._on_send())

        send_btn = Button(
            text="SEND",
            size_hint_x=None,
            width=dp(68),
            background_normal="",
            background_color=(0.86, 0.18, 0.25, 1),
            color=(1, 1, 1, 1),
            font_size=dp(11),
            bold=True,
        )
        send_btn.bind(on_press=self._on_send)

        row.add_widget(plus_btn)
        row.add_widget(mic_btn)
        row.add_widget(self.input_box)
        row.add_widget(send_btn)
        self.add_widget(row)

    def _toggle_voice(self, *_):
        self.voice_enabled = not self.voice_enabled
        if self.voice_enabled:
            self.voice_btn.text = "VOICE ON"
            self.voice_btn.background_color = (0.12, 0.52, 0.30, 1)
        else:
            self.voice_btn.text = "VOICE OFF"
            self.voice_btn.background_color = (0.28, 0.28, 0.32, 1)

    def _speak(self, text: str):
        if not self.voice_enabled or tts is None:
            return
        try:
            tts.speak(text)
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
                chooser = Intent.createChooser(intent, "Gallery: Photo / Video")
                mActivity.startActivityForResult(chooser, self.REQUEST_GALLERY)
                self._bot_say("गैलरी खोली जा रही है...", speak=False)
                return
            except Exception as exc:
                self._bot_say(f"गैलरी खोलने में त्रुटि: {exc}", speak=False)

        if filechooser is not None:
            try:
                filechooser.open_file(on_selection=self._on_file_selected)
                return
            except Exception:
                pass

        self._bot_say("गैलरी पिकर उपलब्ध नहीं है।", speak=False)

    def _bind_activity_result(self):
        try:
            from android import activity

            activity.bind(on_activity_result=self._on_activity_result)
        except Exception:
            pass

    def _on_activity_result(self, request_code, result_code, intent):
        if request_code != self.REQUEST_GALLERY or intent is None:
            return
        uri = intent.getData()
        if uri is not None:
            path_str = uri.toString()
            self.gallery_items.append(path_str)
            self._user_say(f"Gallery selected: {path_str}")
            self._bot_say("फोटो/वीडियो जुड़ गया। PRO EDITING या VOICE DUBBING चलाओ।", speak=True)

    def _on_file_selected(self, selection):
        if not selection:
            return
        self.gallery_items.extend(selection)
        self._user_say(f"Gallery selected: {selection[0]}")
        self._bot_say("फोटो/वीडियो जुड़ गया। PRO EDITING या VOICE DUBBING चलाओ।", speak=True)

    def _on_mic(self, *_):
        self.status_lbl.text = "MIC READY"
        self._bot_say("हाँ कहो क्या है?", speak=True)

    def _on_send(self, *_):
        text = self.input_box.text.strip()
        if not text:
            return
        self.input_box.text = ""
        self._user_say(text)

        cleaned = text.lower().strip(" .!?")
        if cleaned in ("hi", "hii", "hiii", "hello", "hey", "हाय", "हैलो", "नमस्ते"):
            self._bot_say("हाँ कहो क्या है?", speak=True)
            return

        if "@" in text and " " not in text:
            self.channel_or_email = text
            self._bot_say(f"चैनल/ईमेल सेट हो गया: {text}", speak=True)
            return

        if "\n" in text or ":" in text or "anim" in cleaned or "एनिमेशन" in text:
            self._run_animation(script_text=text)
        elif "dub" in cleaned or "voice" in cleaned or "आवाज" in text or "डब" in text:
            self._run_dubbing(note=text)
        elif "edit" in cleaned or "cut" in cleaned or "video" in cleaned or "एडिट" in text:
            self._run_pro_editing(note=text)
        else:
            self._bot_say("हाँ कहो क्या है? स्क्रिप्ट दो, वॉइस डबिंग करो या प्रो एडिटिंग चलाओ।", speak=True)

    def _run_animation(self, script_text: str = ""):
        script = script_text.strip() or (
            "Hero: हर हफ्ते एनिमेशन आएगा और स्क्रिप्ट जितनी लंबी होगी उतना बड़ा धमाका होगा!\n"
            "Narrator: हर लाइन और हर कैरेक्टर के हिसाब से सीन तैयार किया जा रहा है।"
        )
        self.status_lbl.text = "ANIMATION"
        if self.engine:
            plan = self.engine.parse_script_to_animation(script_text=script)
            job = self.engine.start_background_job(
                job_type="animation",
                channel_or_email=self.channel_or_email,
                payload=plan,
            )
            self._bot_say(
                f"एनिमेशन काम शुरू ({job.job_id}): {plan['total_scenes']} सीन, ~{plan['estimated_minutes']} मिनट।",
                speak=True,
            )
        else:
            self._bot_say("एनिमेशन प्लान शुरू हो गया।", speak=True)
            self.status_lbl.text = "READY"

    def _run_dubbing(self, note: str = ""):
        self.status_lbl.text = "VOICE DUBBING"
        target = self.gallery_items[-1] if self.gallery_items else "script_voice_track"
        if self.engine:
            job = self.engine.start_background_job(
                job_type="voice_dubbing",
                channel_or_email=self.channel_or_email,
                payload={"target": target, "note": note},
            )
            self._bot_say(f"वॉइस डबिंग काम शुरू ({job.job_id})।", speak=True)
        else:
            self._bot_say("वॉइस डबिंग शुरू हो गई।", speak=True)
            self.status_lbl.text = "READY"

    def _run_pro_editing(self, note: str = ""):
        self.status_lbl.text = "PRO EDITING"
        src = self.gallery_items[-1] if self.gallery_items else "/sdcard/DCIM/stream_2hr.mp4"
        if self.engine:
            bp = self.engine.build_video_edit_blueprint(
                source_path=src,
                source_duration_minutes=120.0,
                target_mode="full_edit_plus_shorts",
                include_memes_and_trollface=True,
            )
            job = self.engine.start_background_job(
                job_type="long_video_edit",
                channel_or_email=self.channel_or_email,
                payload=bp,
            )
            self._bot_say(
                f"प्रो एडिटिंग काम शुरू ({job.job_id}): {bp['total_blocks']} ब्लॉक (कट्स, मीम्स और ट्रोल फेस सहित)।",
                speak=True,
            )
        else:
            self._bot_say("प्रो एडिटिंग शुरू हो गई।", speak=True)
            self.status_lbl.text = "READY"

    def _on_notify(self, message: str, job):
        Clock.schedule_once(lambda *_: self._finish_job_ui(job), 0)

    def _finish_job_ui(self, job):
        self.status_lbl.text = "READY"
        self._bot_say(f"पूरा हुआ [{job.job_id}]: {job.summary}", speak=True)

    def _user_say(self, text: str):
        self.feed_box.add_widget(MessageCard("YOU", text, is_user=True))
        Clock.schedule_once(lambda *_: setattr(self.scroll, "scroll_y", 0), 0.05)

    def _bot_say(self, text: str, speak: bool = True):
        self.feed_box.add_widget(MessageCard("REDX", text, is_user=False))
        Clock.schedule_once(lambda *_: setattr(self.scroll, "scroll_y", 0), 0.05)
        if speak:
            self._speak(text)


class REDXApp(App):
    def build(self):
        self.title = "REDX"
        return REDXStudio()


if __name__ == "__main__":
    REDXApp().run()

