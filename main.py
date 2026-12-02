import os
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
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
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>REDX</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    html, body {
      width: 100%; height: 100%; background: #131314; color: #e3e3e3;
      font-family: sans-serif; display: flex; flex-direction: column; justify-content: center;
      padding: 20px;
    }
    .card { background: #1e1f20; border-radius: 18px; padding: 18px; }
    h2 { font-size: 22px; margin-bottom: 8px; }
    p { font-size: 15px; color: #9aa0a6; line-height: 1.5; }
  </style>
</head>
<body>
  <div class="card">
    <h2>REDX</h2>
    <p>index.html लोड नहीं हो सकी। कृपया रिपॉजिटरी में index.html फ़ाइल जांचें।</p>
  </div>
</body>
</html>"""


class RedxScreen(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.launched = False
        if platform == "android" and HAS_JNIUS:
            Clock.schedule_once(self._launch_webview, 0.1)
        else:
            self.add_widget(Label(text="REDX Ready"))

    def _load_html(self):
        candidates = [
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html"),
            "index.html",
        ]
        for path in candidates:
            if path and os.path.exists(path):
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        content = f.read()
                        if content.strip():
                            return content
                except Exception:
                    pass
        return FALLBACK_HTML

    if HAS_JNIUS:
        @run_on_ui_thread
        def _launch_webview(self, *args):
            if self.launched:
                return
            self.launched = True
            try:
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                WebView = autoclass("android.webkit.WebView")
                WebViewClient = autoclass("android.webkit.WebViewClient")
                WebChromeClient = autoclass("android.webkit.WebChromeClient")
                ActivityInfo = autoclass("android.content.pm.ActivityInfo")
                Color = autoclass("android.graphics.Color")

                activity = PythonActivity.mActivity
                if activity is None:
                    return

                activity.setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_PORTRAIT)

                wv = WebView(activity)
                wv.setBackgroundColor(Color.parseColor("#131314"))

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
            except Exception:
                pass


class REDXApp(App):
    def build(self):
        Window.clearcolor = (0.0745, 0.0745, 0.0784, 1)
        return RedxScreen()


if __name__ == "__main__":
    try:
        REDXApp().run()
    except Exception:
        pass

