from kivy.app import App
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

BG_BLACK = (0.04, 0.04, 0.05, 1)
CARD_DARK = (0.10, 0.10, 0.12, 1)
CARD_ALT = (0.15, 0.15, 0.18, 1)
ACCENT_RED = (0.88, 0.11, 0.16, 1)
RED_SOFT = (0.38, 0.05, 0.08, 1)
TEXT_WHITE = (0.98, 0.98, 0.99, 1)
TEXT_MUTED = (0.70, 0.72, 0.76, 1)
LINE_GRAY = (0.24, 0.25, 0.29, 1)


def apply_box_style(widget, bg, border=None, bw=1.2):
  with widget.canvas.before:
    Color(*bg)
    rect = Rectangle(pos=widget.pos, size=widget.size)
    border_line = None
    if border:
      Color(*border)
      border_line = Line(
          rectangle=(widget.x, widget.y, widget.width, widget.height), width=bw
      )

  def _sync(*_):
    rect.pos = widget.pos
    rect.size = widget.size
    if border_line is not None:
      border_line.rectangle = (widget.x, widget.y, widget.width, widget.height)

  widget.bind(pos=_sync, size=_sync)


class REDXProStudioApp(App):

  def build(self):
    Window.clearcolor = BG_BLACK
    self.active_module = "Animation"
    self.module_buttons = {}

    # हर काम का अपना अलग डेटा/स्टेट ताकि एक में गड़बड़ दूसरे को न छुए
    self.module_states = {
        "Animation": {
            "title": "ANIMATION MODULE (ISOLATED)",
            "hint": "Give story scene or animation prompt...",
            "last_input": "",
            "status": "Idle - Ready for scene prompt",
            "primary": "Build Scene Plan",
            "secondary": "Pass to Video Edit",
        },
        "Video Edit": {
            "title": "VIDEO EDIT MODULE (ISOLATED)",
            "hint": "Give cut, trim, pace, or scene edit instructions...",
            "last_input": "",
            "status": "Idle - Ready for edit instructions",
            "primary": "Prepare Edit Timeline",
            "secondary": "Pass to Thumbnail",
        },
        "Thumbnail": {
            "title": "THUMBNAIL MODULE (ISOLATED)",
            "hint": "Give bold hook text, mood, or title idea...",
            "last_input": "",
            "status": "Idle - Ready for thumbnail concept",
            "primary": "Draft Thumbnail Spec",
            "secondary": "Lock Style Preset",
        },
        "Voice Dub": {
            "title": "VOICE DUB MODULE (ISOLATED)",
            "hint": "Paste voiceover lines or dubbing script...",
            "last_input": "",
            "status": "Idle - Ready for voice script",
            "primary": "Prep Dub Cue Sheet",
            "secondary": "Sync With Video Edit",
        },
    }

    root = BoxLayout(orientation="vertical", padding=12, spacing=10)
    apply_box_style(root, BG_BLACK)

    # Top Header
    header = BoxLayout(
        orientation="vertical",
        size_hint_y=None,
        height=84,
        padding=[12, 8],
        spacing=2,
    )
    apply_box_style(header, CARD_DARK, border=ACCENT_RED, bw=1.5)

    brand_lbl = Label(
        text="REDX SUPER ASSISTANT",
        font_size="20sp",
        bold=True,
        color=TEXT_WHITE,
        size_hint_y=None,
        height=30,
        halign="left",
        valign="middle",
    )
    brand_lbl.bind(
        size=lambda w, s: setattr(w, "text_size", (w.width, w.height))
    )

    self.header_sub = Label(
        text="FAULT-GUARD: ON  |  MODULE: ANIMATION",
        font_size="12sp",
        bold=True,
        color=ACCENT_RED,
        size_hint_y=None,
        height=24,
        halign="left",
        valign="middle",
    )
    self.header_sub.bind(
        size=lambda w, s: setattr(w, "text_size", (w.width, w.height))
    )

    header.add_widget(brand_lbl)
    header.add_widget(self.header_sub)
    root.add_widget(header)

    # Separate Module Selector Bar
    mod_bar = BoxLayout(size_hint_y=None, height=44, spacing=6)
    for mod_name in ["Animation", "Video Edit", "Thumbnail", "Voice Dub"]:
      btn = Button(
          text=mod_name,
          font_size="12sp",
          bold=True,
          background_normal="",
          background_color=(
              ACCENT_RED if mod_name == self.active_module else CARD_ALT
          ),
          color=TEXT_WHITE,
      )
      btn.bind(on_release=lambda _, m=mod_name: self.switch_module(m))
      self.module_buttons[mod_name] = btn
      mod_bar.add_widget(btn)
    root.add_widget(mod_bar)

    # Dedicated Module Card
    mod_card = BoxLayout(
        orientation="vertical",
        size_hint_y=None,
        height=176,
        padding=10,
        spacing=6,
    )
    apply_box_style(mod_card, CARD_DARK, border=LINE_GRAY, bw=1)

    self.mod_title = Label(
        text="",
        font_size="13sp",
        bold=True,
        color=ACCENT_RED,
        size_hint_y=None,
        height=22,
        halign="left",
        valign="middle",
    )
    self.mod_title.bind(
        size=lambda w, s: setattr(w, "text_size", (w.width, w.height))
    )

    self.mod_state_lbl = Label(
        text="",
        font_size="13sp",
        color=TEXT_WHITE,
        size_hint_y=None,
        height=56,
        halign="left",
        valign="top",
    )
    self.mod_state_lbl.bind(
        size=lambda w, s: setattr(w, "text_size", (w.width, w.height))
    )

    btn_row = BoxLayout(size_hint_y=None, height=42, spacing=8)
    self.btn_primary = Button(
        text="Run",
        font_size="13sp",
        bold=True,
        background_normal="",
        background_color=ACCENT_RED,
        color=TEXT_WHITE,
    )
    self.btn_primary.bind(on_release=self.on_primary)

    self.btn_secondary = Button(
        text="Next",
        font_size="13sp",
        bold=True,
        background_normal="",
        background_color=RED_SOFT,
        color=TEXT_WHITE,
    )
    self.btn_secondary.bind(on_release=self.on_secondary)

    btn_row.add_widget(self.btn_primary)
    btn_row.add_widget(self.btn_secondary)

    mod_card.add_widget(self.mod_title)
    mod_card.add_widget(self.mod_state_lbl)
    mod_card.add_widget(btn_row)
    root.add_widget(mod_card)

    # Clean Output & Fault Log Console
    log_card = BoxLayout(
        orientation="vertical", padding=10, spacing=6, size_hint=(1, 1)
    )
    apply_box_style(log_card, CARD_DARK, border=LINE_GRAY, bw=1)

    log_hdr = Label(
        text="MODULE OUTPUT & SAFE LOG",
        font_size="12sp",
        bold=True,
        color=TEXT_MUTED,
        size_hint_y=None,
        height=20,
        halign="left",
        valign="middle",
    )
    log_hdr.bind(size=lambda w, s: setattr(w, "text_size", (w.width, w.height)))
    log_card.add_widget(log_hdr)

    scroll = ScrollView(do_scroll_x=False, size_hint=(1, 1))
    self.console_lbl = Label(
        text=(
            "[b][color=#ff2e3d]REDX ready.[/color][/b]\n"
            "[color=#e5e7eb]Pick a module, enter your raw material below, and"
            " run safely.[/color]"
        ),
        markup=True,
        font_size="13sp",
        line_height=1.35,
        color=TEXT_WHITE,
        size_hint_y=None,
        halign="left",
        valign="top",
    )
    self.console_lbl.bind(
        width=lambda w, val: setattr(w, "text_size", (max(val - 8, 10), None)),
        texture_size=lambda w, val: setattr(w, "height", val[1] + 20),
    )
    scroll.add_widget(self.console_lbl)
    log_card.add_widget(scroll)
    root.add_widget(log_card)

    # Bottom Input Bar
    in_bar = BoxLayout(size_hint_y=None, height=52, spacing=8)
    self.prompt_input = TextInput(
        hint_text="Enter your input here...",
        multiline=False,
        font_size="14sp",
        background_normal="",
        background_color=CARD_ALT,
        foreground_color=TEXT_WHITE,
        hint_text_color=TEXT_MUTED,
        cursor_color=ACCENT_RED,
        padding=[12, 14, 12, 10],
    )
    submit_btn = Button(
        text="SAVE",
        size_hint_x=None,
        width=84,
        font_size="13sp",
        bold=True,
        background_normal="",
        background_color=ACCENT_RED,
        color=TEXT_WHITE,
    )
    submit_btn.bind(on_release=self.save_input)
    self.prompt_input.bind(on_text_validate=self.save_input)

    in_bar.add_widget(self.prompt_input)
    in_bar.add_widget(submit_btn)
    root.add_widget(in_bar)

    self.switch_module("Animation", announce=False)
    return root

  def safe_log(self, msg):
    try:
      self.console_lbl.text += f"\n{msg}"
    except Exception as exc:
      self.console_lbl.text += f"\n[color=#ff2e3d]Log guard: {exc}[/color]"

  def refresh_module_view(self):
    state = self.module_states[self.active_module]
    self.header_sub.text = (
        f"FAULT-GUARD: ON  |  MODULE: {self.active_module.upper()}"
    )
    self.mod_title.text = state["title"]
    self.prompt_input.hint_text = state["hint"]
    self.btn_primary.text = state["primary"]
    self.btn_secondary.text = state["secondary"]
    saved = state["last_input"] if state["last_input"] else "None yet"
    self.mod_state_lbl.text = (
        f"Status: {state['status']}\nSaved Input: {saved}"
    )

  def switch_module(self, mod_name, announce=True):
    try:
      self.active_module = mod_name
      for name, btn in self.module_buttons.items():
        btn.background_color = ACCENT_RED if name == mod_name else CARD_ALT
      self.refresh_module_view()
      if announce:
        self.safe_log(
            f"[color=#ff2e3d]-> Module switched to {mod_name}[/color]"
        )
    except Exception as exc:
      self.safe_log(
          f"[color=#ff2e3d]Switch guard caught error: {exc}[/color]"
      )

  def save_input(self, *_):
    try:
      raw = self.prompt_input.text.strip()
      if not raw:
        self.safe_log(
            f"[color=#fbbf24][{self.active_module}] Empty input ignored —"
            " nothing broke.[/color]"
        )
        return
      state = self.module_states[self.active_module]
      state["last_input"] = raw
      state["status"] = "Input saved cleanly"
      self.prompt_input.text = ""
      self.refresh_module_view()
      self.safe_log(
          f"[b][color=#ffffff][{self.active_module}] Input Saved:[/color][/b]"
          f" {raw}"
      )
    except Exception as exc:
      self.safe_log(
          f"[color=#ff2e3d]Input guard caught error: {exc}[/color]"
      )

  def on_primary(self, *_):
    try:
      typed = self.prompt_input.text.strip()
      state = self.module_states[self.active_module]
      if typed:
        state["last_input"] = typed
        self.prompt_input.text = ""
      payload = state["last_input"]
      if not payload:
        self.safe_log(
            f"[color=#fbbf24][{self.active_module}] First give input, then"
            f" run {state['primary']}.[/color]"
        )
        return
      state["status"] = f"Prepared ({state['primary']})"
      self.refresh_module_view()
      self.safe_log(
          f"[b][color=#ff2e3d][{self.active_module}]"
          f" {state['primary']}:[/color][/b] Ready with '{payload}'"
      )
    except Exception as exc:
      self.safe_log(
          f"[color=#ff2e3d]Action guard caught error: {exc}[/color]"
      )

  def on_secondary(self, *_):
    try:
      state = self.module_states[self.active_module]
      self.safe_log(
          f"[color=#d1d5db][{self.active_module}] {state['secondary']}"
          " checked safely.[/color]"
      )
    except Exception as exc:
      self.safe_log(
          f"[color=#ff2e3d]Secondary guard caught error: {exc}[/color]"
      )


if __name__ == "__main__":
  REDXProStudioApp().run()

