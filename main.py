import os
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.core.window import Window
from kivy.utils import platform
from kivy.clock import Clock

try:
    from jnius import autoclass
    from android.runnable import run_on_ui_thread
    HAS_JNIUS = True
except Exception:
    HAS_JNIUS = False


FALLBACK_HTML = """<!DOCTYPE html>
<html lang="hi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>REDX</title>
  <style>
    body {
      margin: 0; padding: 20px; background: #131314; color: #e3e3e3;
      font-family: sans-serif; line-height: 1.5;
    }
    h2 { color: #ff6b6b; margin-bottom: 10px; }
    .box { background: #1e1f20; padding: 14px; border-radius: 14px; }
  </style>
</head>
<body>
  <h2>REDX</h2>
  <div class="box">WebView चालू है। यदि पूरा UI नहीं दिख रहा है, तो buildozer.spec में html फ़ाइल शामिल करें।</div>
</body>
</html>"""


class RedxScreen(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=16, spacing=10, **kwargs)
        self.status_label = Label(
            text="REDX शुरू हो रहा है...",
            halign="center",
            valign="middle",
            text_size=(Window.width - 32, None),
        )
        self.add_widget(self.status_label)

        if platform == "android" and HAS_JNIUS:
            Clock.schedule_once(self._launch_webview, 0.5)
        else:
            self.status_label.text = "REDX Desktop/Preview मोड में तैयार है।"

    def _load_html(self):
        possible_paths = [
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html"),
            "index.html",
        ]
        for p in possible_paths:
            if p and os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        return f.read()
                except Exception:
                    pass
        return FALLBACK_HTML

    if HAS_JNIUS:
        @run_on_ui_thread
        def _launch_webview(self, *args):
            try:
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                WebView = autoclass("android.webkit.WebView")
                WebViewClient = autoclass("android.webkit.WebViewClient")
                WebChromeClient = autoclass("android.webkit.WebChromeClient")
                ActivityInfo = autoclass("android.content.pm.ActivityInfo")

                activity = PythonActivity.mActivity
                if activity is None:
                    self.status_label.text = "Android Activity उपलब्ध नहीं है।"
                    return

                activity.setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_PORTRAIT)

                wv = WebView(activity)
                settings = wv.getSettings()
                settings.setJavaScriptEnabled(True)
                settings.setDomStorageEnabled(True)
                settings.setAllowFileAccess(True)
                settings.setAllowContentAccess(True)
                settings.setMediaPlaybackRequiresUserGesture(False)

                wv.setWebViewClient(WebViewClient())
                wv.setWebChromeClient(WebChromeClient())

                html_content = self._load_html()
                wv.loadDataWithBaseURL(
                    "https://redx.local/",
                    html_content,
                    "text/html",
                    "UTF-8",
                    None,
                )
                activity.setContentView(wv)
            except Exception as err:
                self.status_label.text = f"WebView त्रुटि:\n{err}"


class REDXApp(App):
    def build(self):
        Window.clearcolor = (0.074, 0.074, 0.078, 1)
        return RedxScreen()


if __name__ == "__main__":
    try:
        REDXApp().run()
    except Exception as fatal_err:
        print("FATAL REDX ERROR:", fatal_err)

