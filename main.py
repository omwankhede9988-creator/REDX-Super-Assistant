from kivy.app import App
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

BLACK = (0.05, 0.05, 0.06, 1)
DARK_CARD = (0.11, 0.11, 0.13, 1)
RED = (0.85, 0.10, 0.15, 1)
RED_DARK = (0.55, 0.05, 0.08, 1)
WHITE = (0.97, 0.97, 0.98, 1)
MUTED = (0.68, 0.68, 0.72, 1)


def set_bg(widget, rgba):
  with widget.canvas.before:
    Color(*rgba)
    rect = Rectangle(pos=widget.pos, size=widget.size)

  def _update(*args):
    rect.pos = widget.pos
    rect.size = widget.size

  widget.bind(pos=_update, size=_update)


class REDXSuperAssistantApp(App):

  def build(self):
    Window.clearcolor = BLACK
    self.active_mode = "General"

    root = BoxLayout(
        orientation="vertical", padding=16, spacing=12, size_hint=(1, 1)
    )
    set_bg(root, BLACK)

    # Top Header
    header = BoxLayout(
        orientation="vertical", size_hint_y=None, height=74, padding=12
    )
    set_bg(header, DARK_CARD)
    title = Label(
        text="REDX SUPER ASSISTANT",
        font_size="22sp",
        bold=True,
        color=WHITE,
        halign="left",
        valign="middle",
    )
    title.bind(size=lambda w, s: setattr(w, "text_size", s))
    self.sub_lbl = Label(
        text="Mode: General  |  Status: Ready",
        font_size="13sp",
        color=RED,
        halign="left",
        valign="middle",
    )
    self.sub_lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
    header.add_widget(title)
    header.add_widget(self.sub_lbl)
    root.add_widget(header)

    # Quick Creator Action Buttons
    actions = BoxLayout(size_hint_y=None, height=48, spacing=8)
    for label_txt, mode_name in [
        ("Voice Dub", "Voice Dubbing"),
        ("Gallery Edit", "Gallery Editor"),
        ("Animation", "Animation Studio"),
    ]:
      btn = Button(
          text=label_txt,
          font_size="13sp",
          bold=True,
          background_normal="",
          background_color=RED_DARK,
          color=WHITE,
      )
      btn.bind(on_release=lambda _, m=mode_name: self.select_mode(m))
      actions.add_widget(btn)
    root.add_widget(actions)

    # Scrollable Log / Output Area
    log_box = BoxLayout(orientation="vertical", padding=10)
    set_bg(log_box, DARK_CARD)
    scroll = ScrollView(do_scroll_x=False)
    self.log_label = Label(
        text=(
            "[b][color=#ff2a38]REDX ready.[/color][/b]\n"
            "Select a creator module above or type a command below."
        ),
        markup=True,
        font_size="14sp",
        color=WHITE,
        size_hint_y=None,
        halign="left",
        valign="top",
    )
    self.log_label.bind(
        width=lambda w, val: setattr(w, "text_size", (val, None)),
        texture_size=lambda w, val: setattr(w, "height", val[1] + 20),
    )
    scroll.add_widget(self.log_label)
    log_box.add_widget(scroll)
    root.add_widget(log_box)

    # Bottom Command Bar
    bar = BoxLayout(size_hint_y=None, height=48, spacing=8)
    self.cmd_input = TextInput(
        hint_text="Type command or script idea...",
        multiline=False,
        background_normal="",
        background_color=DARK_CARD,
        foreground_color=WHITE,
        hint_text_color=MUTED,
        cursor_color=RED,
        padding=[10, 12],
    )
    run_btn = Button(
        text="RUN",
        size_hint_x=None,
        width=84,
        bold=True,
        background_normal="",
        background_color=RED,
        color=WHITE,
    )
    run_btn.bind(on_release=self.run_command)
    self.cmd_input.bind(on_text_validate=self.run_command)

    bar.add_widget(self.cmd_input)
    bar.add_widget(run_btn)
    root.add_widget(bar)

    return root

  def append_log(self, line):
    self.log_label.text += f"\n{line}"

  def select_mode(self, mode_name):
    self.active_mode = mode_name
    self.sub_lbl.text = f"Mode: {mode_name}  |  Status: Active"
    self.append_log(
        f"[color=#ff2a38]▸ Switched to {mode_name}[/color] — module slot ready."
    )

  def run_command(self, *_):
    cmd = self.cmd_input.text.strip()
    if not cmd:
      return
    self.cmd_input.text = ""
    self.append_log(
        f"[b][color=#ffffff]You ({self.active_mode}):[/color][/b] {cmd}"
    )
    self.append_log(
        "[color=#b0b0b8]Queued for REDX pipeline. Connect your module"
        " handler next.[/color]"
    )


if __name__ == "__main__":
  REDXSuperAssistantApp().run()

