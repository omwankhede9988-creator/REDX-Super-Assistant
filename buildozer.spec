[app]

# (str) Title of your application
title = REDX Super Assistant

# (str) Package name
package.name = redxassistant

# (str) Package domain (needed for android/ios packaging)
package.domain = org.omredx.assistant

# (str) Source code where the main.py live
source.dir = .

# (list) Source files to include (let empty to include all the files)
source.include_exts = py,png,jpg,kv,atlas,json,txt

# (str) Application versioning (method 1)
version = 0.1

# (list) Application requirements
# comma separated e.g. requirements = sqlite3,kivy
requirements = python3,kivy,charset-normalizer<3.5

# (list) Gradle dependencies to add
android.gradle_dependencies = androidx.core:core:1.12.0

# (str) Supported orientations
# valid options are: landscape, portrait, portrait-reverse or landscape-reverse
orientation = portrait

# (list) Permissions
# (See https://python-for-android.readthedocs.io/en/latest/permission/)
android.permissions = INTERNET,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE

# (int) Target Android API, should be as high as possible.
android.api = 34

# (int) Minimum API your APK / APB will support.
android.minapi = 21

# (str) Android NDK version to use
android.ndk = 28c

# (bool) Indicate if the APK should be signed release version
release = False

# (list) The Android archs to build for, choices: armeabi-v7a, arm64-v8a, x86, x86_64
android.archs = arm64-v8a

# (bool) enables Android auto backup feature (Android API >= 23)
android.allow_backup = True

# (bool) If True, then skip trying to update the Android SDK
android.skip_update = False

# (bool) If True, then automatically accept SDK license
android.accept_sdk_license = True

[buildozer]

# (int) Log level (0 = error only, 1 = info, 2 = debug (with command output))
log_level = 2

# (int) Display warning if buildozer is run as root (0 = False, 1 = True)
warn_on_root = 1

# (str) Path to build artifact storage, relative to `./bin`
#bin.dir = ./bin

