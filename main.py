import traceback
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.tabbedpanel import TabbedPanel, TabbedPanelItem
from kivy.uix.textinput import TextInput
from kivy.utils import platform


class CrashScreen(BoxLayout):
    def __init__(self, error_text, **kwargs):
        super().__init__(orientation="vertical", padding=12, spacing=10, **kwargs)
        self.add_widget(
            Label(
                text="REDX Debug Error Log",
                size_hint_y=None,
                height=44,
                bold=True,
            )
        )
        scroll = ScrollView()
        box = TextInput(
            text=error_text,
            readonly=True,
            font_size="13sp",
            size_hint_y=None,
            height=900,
        )
        scroll.add_widget(box)
        self.add_widget(scroll)


class RedxMainUI(TabbedPanel):
    def __init__(self, **kwargs):
        super().__init__(do_default_tab=False, **kwargs)

        # Tab 1: Voice Dubbing
        dub_tab = TabbedPanelItem(text="Voice Dub")
        dub_layout = BoxLayout(orientation="vertical", padding=14, spacing=10)
        dub_layout.add_widget(
            Label(text="Video/Script Voice Dubbing", size_hint_y=None, height=36, bold=True)
        )
        self.script_input = TextInput(
            hint_text="Yahan script ya dubbing notes likhein...",
            size_hint_y=0.6,
        )
        dub_layout.add_widget(self.script_input)
        dub_btn = Button(text="Prepare Voice Dub", size_hint_y=None, height=48)
        dub_btn.bind(on_press=self.on_dub_action)
        dub_layout.add_widget(dub_btn)
        self.dub_status = Label(text="Ready", size_hint_y=None, height=32)
        dub_layout.add_widget(self.dub_status)
        dub_tab.add_widget(dub_layout)
        self.add_widget(dub_tab)

        # Tab 2: Gallery Video Edit
        edit_tab = TabbedPanelItem(text="Video Edit")
        edit_layout = BoxLayout(orientation="vertical", padding=14, spacing=10)
        edit_layout.add_widget(
            Label(text="Gallery Video Editor", size_hint_y=None, height=36, bold=True)
        )
        self.video_path_input = TextInput(
            hint_text="Gallery video path ya preset...",
            size_hint_y=None,
            height=46,
        )
        edit_layout.add_widget(self.video_path_input)
        edit_btn = Button(text="Queue Video Edit", size_hint_y=None, height=48)
        edit_btn.bind(on_press=self.on_edit_action)
        edit_layout.add_widget(edit_btn)
        self.edit_status = Label(text="Ready", size_hint_y=None, height=32)
        edit_layout.add_widget(self.edit_status)
        edit_tab.add_widget(edit_layout)
        self.add_widget(edit_tab)

        # Tab 3: Animation Video
        anim_tab = TabbedPanelItem(text="Animation")
        anim_layout = BoxLayout(orientation="vertical", padding=14, spacing=10)
        anim_layout.add_widget(
            Label(text="Story to Animation Scene", size_hint_y=None, height=36, bold=True)
        )
        self.anim_input = TextInput(
            hint_text="Scene / character prompt likhein...",
            size_hint_y=0.6,
        )
        anim_layout.add_widget(self.anim_input)
        anim_btn = Button(text="Generate Scene Plan", size_hint_y=None, height=48)
        anim_btn.bind(on_press=self.on_anim_action)
        anim_layout.add_widget(anim_btn)
        self.anim_status = Label(text="Ready", size_hint_y=None, height=32)
        anim_layout.add_widget(self.anim_status)
        anim_tab.add_widget(anim_layout)
        self.add_widget(anim_tab)

    def on_dub_action(self, instance):
        text = self.script_input.text.strip()
        self.dub_status.text = (
            f"Loaded {len(text)} chars for dubbing" if text else "Pehle script likhein"
        )

    def on_edit_action(self, instance):
        path = self.video_path_input.text.strip()
        self.edit_status.text = (
            f"Selected: {path}" if path else "Video path enter karein"
        )

    def on_anim_action(self, instance):
        prompt = self.anim_input.text.strip()
        self.anim_status.text = (
            f"Scene queued: {prompt[:30]}" if prompt else "Scene prompt likhein"
        )


class REDXApp(App):
    def build(self):
        self.title = "REDX"
        try:
            if platform == "android":
                from android.permissions import Permission, request_permissions

                request_permissions(
                    [
                        Permission.READ_EXTERNAL_STORAGE,
                        Permission.WRITE_EXTERNAL_STORAGE,
                        Permission.RECORD_AUDIO,
                    ]
                )
            return RedxMainUI()
        except Exception:
            return CrashScreen(traceback.format_exc())


if __name__ == "__main__":
    REDXApp().run()
