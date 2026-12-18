[app]

# (str) Title of your application
title = REDX

# (str) Package name
package.name = redxstudio

# (str) Package domain (needed for android/ios packaging)
package.domain = org.redx.studio

# (str) Source code where the main.py live
source.dir = .

# (list) Source files to include (let empty to include all the files)
source.include_exts = py,png,jpg,jpeg,kv,atlas,json,mp3,wav,ogg,ttf,txt,yml

# (list) List of inclusions using pattern matching
source.include_patterns = assets/*.ttf,*.ttf,assets/gemini_key.txt,assets/redx_runtime.json,redx_assets_pack/**,redx_state/github_build_manifest.json,redx_scene_plan.json,redx_latest_plan.json

# (list) Source files to exclude (let empty to not exclude anything)
source.exclude_dirs = tests,bin,.git,.github,__pycache__,.buildozer

# (str) Application versioning (method 1)
version = 1.0.0

# (list) Application requirements
requirements = python3,kivy,jnius,android,certifi,requests,urllib3,idna,charset-normalizer

# (str) Presplash of the application
#presplash.filename = %(source.dir)s/assets/presplash.png

# (str) Icon of the application
#icon.filename = %(source.dir)s/assets/icon.png

# (list) Supported orientations
orientation = portrait

# (bool) Indicate if the application should be fullscreen or not
fullscreen = 0

# (list) Permissions
android.permissions = INTERNET,POST_NOTIFICATIONS,RECORD_AUDIO,WAKE_LOCK,VIBRATE,FOREGROUND_SERVICE,FOREGROUND_SERVICE_MEDIA_PLAYBACK,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,READ_MEDIA_IMAGES,READ_MEDIA_VIDEO,READ_MEDIA_AUDIO

# (str) python-for-android bootstrap
p4a.bootstrap = sdl2

# (int) Target Android API, should be as high as possible.
android.api = 33

# (int) Minimum API required
android.minapi = 21

# (str) Android NDK version to use
android.ndk = 25c

# (str) Android SDK build tools version
android.build_tools_version = 33.0.2

# (bool) Accept SDK license automatically, or show the license in the terminal?
android.accept_sdk_license = True

# (list) Supported architectures for android build
android.archs = arm64-v8a

# (str) python-for-android branch to use, defaults to master
p4a.branch = master

[buildozer]

# (int) Log level (0 = error only, 1 = info, 2 = debug (with command output))
log_level = 2

# (bool) Display warning if buildozer is run as root
warn_on_root = 1
