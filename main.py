from kivy.app import App
from kivy.core.window import Window
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import platform

BG = (0.04, 0.04, 0.06, 1)
PANEL = (0.09, 0.09, 0.12, 1)
INPUT_BG = (0.14, 0.14, 0.18, 1)
RED = (0.88, 0.12, 0.18, 1)
WHITE = (0.97, 0.97, 0.99, 1)
MUTED = (0.66, 0.68, 0.74, 1)
BORDER = (0.20, 0.21, 0.26, 1)


def card_bg(widget, bg, border=None, radius=14, bw=1.0):
  with widget.canvas.before:
    Color(*bg)
    rect = RoundedRectangle(
        pos=widget.pos, size=widget.size, radius=[radius] * 4
    )
    line = None
    if border:
      Color(*border)
      line = Line(
          rounded_rectangle=(
              widget.x,
              widget.y,
              widget.width,
              widget.height,
              radius,
          ),
          width=bw,
      )

  def _sync(*_):
    rect.pos = widget.pos
    rect.size = widget.size
    if line is not None:
      line.rounded_rectangle = (
          widget.x,
          widget.y,
          widget.width,
          widget.height,
          radius,
      )

  widget.bind(pos=_sync, size=_sync)


class REDXAssistantApp(App):

  def build(self):
    Window.clearcolor = BG
    self.attached_video = None
    self.speak_enabled = True
    self._tts = None
    self._init_tts()

    root = BoxLayout(orientation="vertical", padding=14, spacing=12)
    card_bg(root, BG, radius=0)

    # Top Clean Bar
    top = BoxLayout(
        orientation="horizontal",
        size_hint_y=None,
        height=64,
        padding=[14, 10],
        spacing=10,
    )
    card_bg(top, PANEL, border=BORDER, radius=14)

    title_box = BoxLayout(orientation="vertical", spacing=2)
    t_lbl = Label(
        text="REDX",
        font_size="21sp",
        bold=True,
        color=WHITE,
        halign="left",
        valign="middle",
    )
    t_lbl.bind(size=lambda w, s: setattr(w, "text_size", (w.width, w.height)))

    self.sub_lbl = Label(
        text="Ready  •  Voice & Media Assistant",
        font_size="12sp",
        color=MUTED,
        halign="left",
        valign="middle",
    )
    self.sub_lbl.bind(
        size=lambda w, s: setattr(w, "text_size", (w.width, w.height))
    )

    title_box.add_widget(t_lbl)
    title_box.add_widget(self.sub_lbl)

    self.voice_btn = Button(
        text="VOICE ON",
        size_hint=(None, None),
        size=(88, 34),
        pos_hint={"center_y": 0.5},
        font_size="11sp",
        bold=True,
        background_normal="",
        background_color=RED,
        color=WHITE,
    )
    self.voice_btn.bind(on_release=self.toggle_voice)

    top.add_widget(title_box)
    top.add_widget(self.voice_btn)
    root.add_widget(top)

    # Main Clean Assistant Conversation Area
    chat_box = BoxLayout(
        orientation="vertical", padding=12, spacing=8, size_hint=(1, 1)
    )
    card_bg(chat_box, PANEL, border=BORDER, radius=16)

    scroll = ScrollView(do_scroll_x=False, size_hint=(1, 1))
    self.chat_lbl = Label(
        text=(
            "[b][color=#ff3342]REDX[/color][/b]\n"
            "नमस्ते ओम। मैं तैयार हूँ—नीचे [b]+[/b] से वीडियो जोड़ो, [b]MIC[/b]"
            " से बोलो या लिखकर बताओ कि थंबनेल, वीडियो या एडिट में क्या करना"
            " है।"
        ),
        markup=True,
        font_size="14sp",
        line_height=1.42,
        color=WHITE,
        size_hint_y=None,
        halign="left",
        valign="top",
    )
    self.chat_lbl.bind(
        width=lambda w, val: setattr(w, "text_size", (max(val - 6, 10), None)),
        texture_size=lambda w, val: setattr(w, "height", val[1] + 24),
    )
    scroll.add_widget(self.chat_lbl)
    chat_box.add_widget(scroll)
    root.add_widget(chat_box)

    # Bottom Composer: [+] [MIC] [Input] [SEND]
    bar = BoxLayout(size_hint_y=None, height=54, spacing=8)

    plus_btn = Button(
        text="+",
        size_hint_x=None,
        width=48,
        font_size="22sp",
        bold=True,
        background_normal="",
        background_color=INPUT_BG,
        color=WHITE,
    )
    plus_btn.bind(on_release=self.on_plus_add)

    mic_btn = Button(
        text="MIC",
        size_hint_x=None,
        width=58,
        font_size="12sp",
        bold=True,
        background_normal="",
        background_color=INPUT_BG,
        color=WHITE,
    )
    mic_btn.bind(on_release=self.on_mic)

    self.msg_input = TextInput(
        hint_text="कुछ बोलो या लिखो...",
        multiline=False,
        font_size="14sp",
        background_normal="",
        background_color=INPUT_BG,
        foreground_color=WHITE,
        hint_text_color=MUTED,
        cursor_color=RED,
        padding=[12, 15, 12, 10],
    )

    send_btn = Button(
        text="SEND",
        size_hint_x=None,
        width=72,
        font_size="12sp",
        bold=True,
        background_normal="",
        background_color=RED,
        color=WHITE,
    )
    send_btn.bind(on_release=self.on_send)
    self.msg_input.bind(on_text_validate=self.on_send)

    bar.add_widget(plus_btn)
    bar.add_widget(mic_btn)
    bar.add_widget(self.msg_input)
    bar.add_widget(send_btn)
    root.add_widget(bar)

    return root

  def _init_tts(self):
    if platform != "android":
      return
    try:
      from jnius import autoclass

      PythonActivity = autoclass("org.kivy.android.PythonActivity")
      TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
      Locale = autoclass("java.util.Locale")

      activity = PythonActivity.mActivity
      tts = TextToSpeech(activity, None)
      tts.setLanguage(Locale("hi", "IN"))
      self._tts = tts
    except Exception:
      self._tts = None

  def speak(self, text):
    if not self.speak_enabled or not self._tts:
      return
    try:
      from jnius import autoclass

      TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
      self._tts.speak(text, TextToSpeech.QUEUE_FLUSH, None, "redx_utt")
    except Exception:
      pass

  def toggle_voice(self, *_):
    self.speak_enabled = not self.speak_enabled
    if self.speak_enabled:
      self.voice_btn.text = "VOICE ON"
      self.voice_btn.background_color = RED
      self.reply("वॉइस जवाब चालू कर दिया है।")
    else:
      self.voice_btn.text = "VOICE OFF"
      self.voice_btn.background_color = INPUT_BG
      self.chat_lbl.text += (
          "\n\n[b][color=#ff3342]REDX[/color][/b]\nवॉइस जवाब बंद कर दिया है।"
      )

  def reply(self, message):
    self.chat_lbl.text += f"\n\n[b][color=#ff3342]REDX[/color][/b]\n{message}"
    self.speak(message)

  def on_plus_add(self, *_):
    try:
      from plyer import filechooser

      filechooser.open_file(on_selection=self._on_file_selected)
    except Exception:
      self.attached_video = "Gallery_Video_Selected.mp4"
      self.sub_lbl.text = "Ready  •  Video Attached"
      self.reply(
          "वीडियो स्लॉट तैयार है। बताओ इस वीडियो में क्या एडिटिंग, वॉइस या"
          " थंबनेल चाहिए?"
      )

  def _on_file_selected(self, selection):
    if selection:
      self.attached_video = selection[0]
      name = selection[0].split("/")[-1]
      self.sub_lbl.text = f"Attached: {name[:20]}"
      self.reply(
          f"{name} जुड़ गया है। अब बताओ—इसे एडिट करना है, वॉइस डब करनी है,"
          " या थंबनेल बनाना है?"
      )

  def on_mic(self, *_):
    if platform == "android":
      try:
        from jnius import autoclass, cast

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        RecognizerIntent = autoclass("android.speech.RecognizerIntent")
        Intent = autoclass("android.content.Intent")

        intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
        intent.putExtra(
            RecognizerIntent.EXTRA_LANGUAGE_MODEL,
            RecognizerIntent.LANGUAGE_MODEL_FREE_FORM,
        )
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "hi-IN")
        intent.putExtra(
            RecognizerIntent.EXTRA_PROMPT, "REDX को बताओ क्या बनाना है..."
        )

        activity = cast("android.app.Activity", PythonActivity.mActivity)
        activity.startActivityForResult(intent, 9001)
        self.reply("सुन रहा हूँ... बोलकर अपनी कमांड दो।")
        return
      except Exception:
        pass

    self.reply(
        "माइक तैयार है—अभी टेक्स्ट बॉक्स में बोलकर या लिखकर कमांड भेजो।"
    )

  def _understand_and_respond(self, text):
    low = text.lower()
    if any(
        k in low or k in text
        for k in ["thumbnail", "थंबनेल", "thumb", "पोस्टर"]
    ):
      return (
          f"समझ गया—'{text}' के हिसाब से थंबनेल का प्लान तैयार है। बोल्ड"
          " हेडिंग, हाई-कंट्रास्ट लुक और मुख्य फोकस तय कर लिया गया है।"
      )
    if any(
        k in low or k in text
        for k in ["edit", "एडिट", "कट", "trim", "वीडियो", "video"]
    ):
      vid_note = (
          f" ({self.attached_video.split('/')[-1]})"
          if self.attached_video
          else ""
      )
      return (
          f"समझ गया{vid_note}—'{text}' के अनुसार वीडियो एडिटिंग और पेसिंग"
          " का निर्देश नोट कर लिया है।"
      )
    if any(
        k in low or k in text
        for k in ["animation", "एनिमेशन", "script", "स्क्रिप्ट", "story"]
    ):
      return (
          f"समझ गया—'{text}' की स्क्रिप्ट/सीन के लिए एनीमेशन फ्लो और"
          " सीन-दर-सीन डायरेक्शन तैयार किया जा रहा है।"
      )
    if any(
        k in low or k in text
        for k in ["voice", "वॉइस", "आवाज", "आवाज़", "dub", "bgm", "म्यूजिक"]
    ):
      return (
          f"समझ गया—'{text}' के लिए फिक्स्ड आवाज़ और बैकग्राउंड BGM संतुलन"
          " का सेटअप नोट कर लिया है।"
      )
    return (
        f"मैंने तुम्हारी बात समझ ली: '{text}'। बताओ इसे थंबनेल, एनीमेशन"
        " स्क्रिप्ट, वीडियो एडिट, या वॉइस/BGM में से किस रूप में आगे बढ़ाना है?"
    )

  def on_send(self, *_):
    text = self.msg_input.text.strip()
    if not text:
      return
    self.msg_input.text = ""
    self.chat_lbl.text += f"\n\n[b][color=#ffffff]तुम[/color][/b]\n{text}"
    ans = self._understand_and_respond(text)
    self.reply(ans)


if __name__ == "__main__":
  REDXAssistantApp().run()
