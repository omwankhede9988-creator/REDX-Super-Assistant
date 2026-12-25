[app]

title = REDX
package.name = redxstudio
package.domain = org.redx.studio
source.dir = .
source.include_exts = py,png,jpg,jpeg,webp,kv,atlas,json,mp3,wav,ogg,m4a,ttf,txt
source.include_patterns = assets/*.ttf,*.ttf,assets/redx_runtime.json,assets/voices/*,assets/characters/*,assets/backgrounds/*,redx_state/*.json,redx_runtime_secrets.json
source.exclude_dirs = tests,bin,.git,.github,__pycache__,.buildozer,redx_render_output,redx_voice_packets,redx_exports
version = 1.0.0

requirements = python3,kivy,pyjnius,android,openssl,certifi,charset-normalizer,idna,urllib3,requests

orientation = portrait
fullscreen = 0

android.presplash_color = #000000

android.permissions = INTERNET,POST_NOTIFICATIONS,RECORD_AUDIO,WAKE_LOCK,VIBRATE,FOREGROUND_SERVICE,FOREGROUND_SERVICE_MEDIA_PLAYBACK,READ_MEDIA_IMAGES,READ_MEDIA_VIDEO,READ_MEDIA_AUDIO,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE

p4a.bootstrap = sdl2
android.api = 33
android.minapi = 21
android.ndk = 25c
android.build_tools_version = 33.0.2
android.sdk_path = /home/runner/.buildozer/android/platform/android-sdk
android.accept_sdk_license = True
android.archs = arm64-v8a
p4a.branch = master

[buildozer]

log_level = 2
warn_on_root = 1
