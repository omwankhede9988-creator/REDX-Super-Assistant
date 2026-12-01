from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label


class REDXSuperAssistantApp(App):

  def build(self):
    layout = BoxLayout(orientation="vertical", padding=24, spacing=12)
    title_label = Label(
        text="REDX Super Assistant", font_size="26sp", bold=True
    )
    status_label = Label(
        text="App is running successfully!", font_size="18sp"
    )
    layout.add_widget(title_label)
    layout.add_widget(status_label)
    return layout


if __name__ == "__main__":
  REDXSuperAssistantApp().run()

