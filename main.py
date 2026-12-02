import os
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.core.window import Window
from kivy.utils import platform
from kivy.clock import Clock

try:
    from jnius import autoclass, PythonJavaClass, java_method
    from android.runnable import run_on_ui_thread
    HAS_JNIUS = True
except Exception:
    HAS_JNIUS = False


# अपना HTML कोड यहाँ या अलग index.html फ़ाइल से लोड करें
DEFAULT_HTML = """<!DOCTYPE html>
<html lang="hi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>REDX</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; transform: none !important; }
    html, body {
      width: 100%; height: 100%; background: #131314; color: #e3e3e3;
      font-family: sans-serif; display: flex; flex-direction: column; overflow: hidden;
    }
    .top { height: 56px; padding: 0 16px; display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid #282a2c; }
    .title { font-size: 20px; font-weight: 600; }
    .body { flex: 1; padding: 20px 16px; overflow-y: auto; display: flex; flex-direction: column; gap: 14px; }
    .hello { font-size: 26px; font-weight: 600; color: #ff6b6b; }
    .sub { font-size: 16px; color: #a8abb0; }
    .bar { padding: 10px 14px; background: #131314; border-top: 1px solid #282a2c; display: flex; gap: 8px; }
    .pill { flex: 1; background: #1e1f20; border: 1px solid #333537; border-radius: 24px; padding: 10px 14px; color: #e3e3e3; font-size: 15px; outline: none; }
    .btn { border: none; border-radius: 20px; padding: 0 16px; background: #e3e3e3; color: #131314; font-weight: 600; cursor: pointer; }
  </style>
</head>
<body>
  <div class="top"><span class="title">REDX</span></div>
  <div class="body">
    <div class="hello">नमस्ते ओम,</div>
    <div class="sub">REDX WebView तैयार है। अगला फीचर जोड़ने के लिए तैयार।</div>
    <div id="log" class="sub"></div>
  </div>
  <div class="bar">
    <input id="inp" class="pill" type="text" placeholder="REDX को निर्देश दें..." />
    <button class="btn" onclick="sendCmd()">भेजें</button>
  </div>
  <script>
    function sendCmd() {
      var el = document.getElementById('inp');
      var log = document.getElementById('log');
      if (!el.value.trim()) return;
      var p = document.createElement('div');
      p.textContent = 'आप: ' + el.value.trim();
      p.style.color = '#e3e3e3';
      log.appendChild(p);
      el.value = '';
    }
  </script>
</body>
</html>"""


class RedxRoot(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.webview = None
        if platform == "android" and HAS_JNIUS:
            Clock.schedule_once(self._init_android_webview, 0.2)
        else:
            self.add_widget(Label(text="REDX Running (Desktop/Preview Mode)"))

    def _get_html_content(self):
        html_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
        if os.path.exists(html_path):
            try:
                with open(html_path, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception:
                pass
        return DEFAULT_HTML

    if HAS_JNIUS:
        @run_on_ui_thread
        def _init_android_webview(self, *args):
            try:
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                WebView = autoclass("android.webkit.WebView")
                WebViewClient = autoclass("android.webkit.WebViewClient")
                WebChromeClient = autoclass("android.webkit.WebChromeClient")
                ActivityInfo = autoclass("android.content.pm.ActivityInfo")

                activity = PythonActivity.mActivity
                activity.setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_PORTRAIT)

                wv = WebView(activity)
                settings = wv.getSettings()
                settings.setJavaScriptEnabled(True)
                settings.setDomStorageEnabled(True)
                settings.setAllowFileAccess(True)
                wv.setWebViewClient(WebViewClient())
                wv.setWebChromeClient(WebChromeClient())

                html_data = self._get_html_content()
                wv.loadDataWithBaseURL(
                    "https://redx.local/",
                    html_data,
                    "text/html",
                    "UTF-8",
                    None,
                )

                activity.setContentView(wv)
                self.webview = wv
            except Exception as e:
                self.add_widget(Label(text=f"WebView Error: {e}"))


class REDXApp(App):
    def build(self):
        Window.clearcolor = (0.074, 0.074, 0.078, 1)
        return RedxRoot()


if __name__ == "__main__":
    REDXApp().run()

