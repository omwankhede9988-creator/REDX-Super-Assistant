import os
import traceback
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.core.window import Window
from kivy.utils import platform
from kivy.clock import Clock

try:
    from jnius import autoclass
    from android.runnable import run_on_ui_thread
    HAS_JNIUS = True
except Exception as e:
    HAS_JNIUS = False
    JNIUS_ERR = traceback.format_exc()


class DebugRoot(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=12, spacing=8, **kwargs)
        self.scroll = ScrollView()
        self.err_label = Label(
            text="",
            size_hint_y=None,
            halign="left",
            valign="top",
            font_size="13sp",
        )
        self.err_label.bind(
            texture_size=lambda inst, val: setattr(inst, "height", val[1] + 20),
            width=lambda inst, val: setattr(inst, "text_size", (val, None)),
        )
        self.scroll.add_widget(self.err_label)
        self.add_widget(self.scroll)

        if platform == "android":
            Clock.schedule_once(self._start_webview, 0.2)
        else:
            self.err_label.text = "Non-Android mode"

    def show_error(self, msg):
        self.err_label.text += msg + "\n\n"

    def _get_html(self):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        return "<h1>REDX</h1><p>index.html not found</p>"

    def _start_webview(self, *args):
        if not HAS_JNIUS:
            self.show_error("JNIUS import failed:\n" + JNIUS_ERR)
            return
        self._open_on_ui()

    if HAS_JNIUS:
        @run_on_ui_thread
        def _open_on_ui(self):
            try:
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                WebView = autoclass("android.webkit.WebView")
                WebViewClient = autoclass("android.webkit.WebViewClient")
                ActivityInfo = autoclass("android.content.pm.ActivityInfo")
                Color = autoclass("android.graphics.Color")

                act = PythonActivity.mActivity
                act.setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_PORTRAIT)

                wv = WebView(act)
                wv.setBackgroundColor(Color.parseColor("#131314"))
                wv.getSettings().setJavaScriptEnabled(True)
                wv.getSettings().setDomStorageEnabled(True)
                wv.setWebViewClient(WebViewClient())

                html_str = self._get_html()
                wv.loadDataWithBaseURL("https://redx.local/", html_str, "text/html", "UTF-8", None)
                act.setContentView(wv)
            except Exception:
                tb = traceback.format_exc()
                Clock.schedule_once(lambda dt: self.show_error(tb), 0)


class REDXApp(App):
    def build(self):
        Window.clearcolor = (0.0745, 0.0745, 0.0784, 1)
        return DebugRoot()


if __name__ == "__main__":
    REDXApp().run()

