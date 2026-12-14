[app]

title = REDX
package.name = redxstudio
package.domain = org.redx.studio
source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas,json,mp3,wav,ogg,ttf,txt,yml,html,css,js
source.include_patterns = assets/*.ttf,*.ttf,assets/gemini_key.txt,redx_assets_pack/**
source.exclude_dirs = tests,bin,.git,.github,__pycache__,.buildozer
version = 1.0.0
requirements = python3,kivy,jnius,android
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,POST_NOTIFICATIONS,RECORD_AUDIO,WAKE_LOCK,VIBRATE,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,READ_MEDIA_IMAGES,READ_MEDIA_VIDEO,READ_MEDIA_AUDIO,READ_SMS,SEND_SMS
android.api = 33
android.minapi = 21
android.ndk = 25c
android.build_tools_version = 33.0.2
android.accept_sdk_license = True
android.archs = arm64-v8a
p4a.branch = master

[buildozer]

log_level = 1
warn_on_root = 1
