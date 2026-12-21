import hashlib
import json
import math
import os
import re
import shutil
import ssl
import sys
import threading
import time
import traceback
from typing import Dict, List
from urllib import request as urllib_request

from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import escape_markup

try:
    import certifi
except Exception:
    certifi = None

try:
    from redx_brain import RedxBrain as ExternalRedxBrain
except Exception:
    try:
        from redx_brain import A1RedixBrain as ExternalRedxBrain
    except Exception:
        ExternalRedxBrain = None

try:
    from redx_bridge import RedxBridge
except Exception:
    RedxBridge = None

try:
    from redx_animator import RedxAnimationDirector as ExternalAnimationDirector
except Exception:
    ExternalAnimationDirector = None

try:
    from animation_editor import AnimationEditor, SceneLine
except Exception:
    AnimationEditor = None
    SceneLine = None

try:
    from redx_story_renderer import render_story_video as external_render_story_video
except Exception:
    external_render_story_video = None

try:
    from jnius import autoclass, PythonJavaClass, java_method
    from android import activity as android_activity
    HAS_ANDROID = True
except Exception:
    autoclass = None
    PythonJavaClass = object
    android_activity = None
    HAS_ANDROID = False

    def java_method(*args, **kwargs):
        def _decorator(func):
            return func
        return _decorator

JOB_TIMEOUT_SEC = 86400.0
MAX_RENDER_CHARS = 36000
MAX_INPUT_CHARS = 64000
CHUNK_CHAR_LIMIT = 1400
MAX_SINGLE_LINE_DP = 1600
MIN_VALID_MP4_BYTES = 50000

GITHUB_REPO_SLUG = "omwankhede9988-creator/REDX-Super-Assistant"
GITHUB_RELEASE_TAG = "redx-latest"
GITHUB_VIDEO_ASSET = "redx_final.mp4"

DARK_BG = (0.0, 0.0, 0.0, 1.0)
SURFACE_BG = (0.016, 0.018, 0.024, 1.0)

TEXT_FIXES: Dict[str, str] = {
    "दलि के अंदर": "दिल के अंदर",
    "साँसे ज़दि": "साँसें ज़िंदा",
    "दन थक जाता": "दिन थक जाता",
    "जस इंसान": "जिस इंसान",
    "बना लय था": "बना लिया था",
    "बल तो": "बिल तो",
    "मलिता": "मिलता",
    "नकिल": "निकल",
    "सरिफ़": "सिर्फ़",
    "जसि": "जिसे",
    "कसी": "किसी",
    "हस्सा": "हिस्सा",
    "लए": "लिए",
}

VOICE_MODES = {
    "main_lead": "लीड वॉइस (क्लोन लॉक)",
    "hero_deep": "गंभीर पुरुष (नेचुरल AI)",
    "friend_energetic": "तेज़ / फ़नी (नेचुरल AI)",
    "girl_sweet": "कोमल भावुक (नेचुरल AI)",
    "elder_male": "बूढ़ा पुरुष (नेचुरल AI)",
    "elder_female": "बूढ़ी महिला (नेचुरल AI)",
    "narrator_calm": "शांत नैरेटर (नेचुरल AI)",
}

WARDROBE_MODES = {
    "signature_core": "सिग्नेचर कोर",
    "royal_swag": "रॉयल स्वैग",
    "street_punch": "स्ट्रीट पंच",
    "deep_emotion": "डीप इमोशन",
    "story_flow": "स्टोरी फ्लो",
}

Window.clearcolor = DARK_BG
Window.softinput_mode = "resize"


def _safe_call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except Exception:
        return None


def _is_comedy_script(text: str) -> bool:
    low = str(text or "").lower()
    return any(
        k in low
        for k in (
            "comedy", "funny", "roast", "joke", "jokes", "humor",
            "कॉमेडी", "मज़ाक", "मजाक", "जोक्स", "फनी", "रोस्ट",
        )
    )


def _clean_bridge_error(bridge) -> str:
    raw_err = str(getattr(bridge, "last_error", "") or "").strip()
    if not raw_err:
        return ""
    low = raw_err.lower()
    if "valid mp4" in low or "worker check" in low or "redx_final.mp4" in low:
        return ""
    return raw_err


def _valid_file(path):
    try:
        p = str(path or "").strip()
        if not p:
            return False
        if p.startswith("file://"):
            p = p[7:]
        return bool(os.path.isfile(p) and os.path.getsize(p) > 0)
    except Exception:
        return False


def _valid_mp4(path, min_bytes=MIN_VALID_MP4_BYTES):
    if not _valid_file(path):
        return False
    real_p = path[7:] if str(path).startswith("file://") else path
    try:
        if os.path.getsize(real_p) < int(min_bytes):
            return False
        with open(real_p, "rb") as f:
            return b"ftyp" in f.read(32)
    except Exception:
        return False


def _app_dir():
    try:
        app = App.get_running_app()
        if app and getattr(app, "user_data_dir", None):
            os.makedirs(app.user_data_dir, exist_ok=True)
            return app.user_data_dir
    except Exception:
        pass
    try:
        return os.path.dirname(os.path.abspath(__file__)) or "."
    except Exception:
        return "."


def _candidate_roots():
    roots = []
    for d in (
        _app_dir(),
        os.getcwd(),
        os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else ".",
        "/sdcard/REDX",
        "/sdcard/Download",
        ".",
    ):
        if d and d not in roots:
            roots.append(d)
    return roots


def _configure_ssl_environment():
    ca_candidates = []
    if certifi is not None:
        _safe_call(lambda: ca_candidates.append(certifi.where()))
    for env_k in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"):
        ev = str(os.environ.get(env_k) or "").strip()
        if ev:
            ca_candidates.append(ev)
    for p in (
        "/etc/ssl/certs/ca-certificates.crt",
        "/etc/ssl/certs/ca-bundle.crt",
        "/etc/pki/tls/certs/ca-bundle.crt",
        "/system/etc/security/cacerts",
    ):
        if os.path.exists(p):
            ca_candidates.append(p)

    for ca in ca_candidates:
        if ca and os.path.isfile(ca):
            os.environ.setdefault("SSL_CERT_FILE", ca)
            os.environ.setdefault("REQUESTS_CA_BUNDLE", ca)
            break
        if ca and os.path.isdir(ca):
            os.environ.setdefault("SSL_CERT_DIR", ca)
            break


def _build_ssl_context():
    _configure_ssl_environment()
    ca_file = ""
    ca_dir = ""
    if certifi is not None:
        c_path = _safe_call(certifi.where)
        if c_path and os.path.isfile(c_path):
            ca_file = c_path
    if not ca_file:
        for env_k in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"):
            ev = str(os.environ.get(env_k) or "").strip()
            if ev and os.path.isfile(ev):
                ca_file = ev
                break
    for d_cand in ("/system/etc/security/cacerts", "/etc/ssl/certs"):
        if os.path.isdir(d_cand):
            ca_dir = d_cand
            break

    try:
        ctx = ssl.create_default_context()
        if ca_file:
            ctx.load_verify_locations(cafile=ca_file)
        elif ca_dir:
            ctx.load_verify_locations(capath=ca_dir)
        return ctx
    except Exception:
        try:
            ctx2 = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx2.check_hostname = False
            ctx2.verify_mode = ssl.CERT_NONE
            return ctx2
        except Exception:
            return None


_SSL_CTX = _build_ssl_context()


def _http_post_json(url: str, payload: dict, headers: dict = None, timeout: int = 20) -> dict:
    req_headers = {"Content-Type": "application/json"}
    if isinstance(headers, dict):
        req_headers.update(headers)
    data_bytes = json.dumps(payload or {}, ensure_ascii=False).encode("utf-8")
    req = urllib_request.Request(url=url, data=data_bytes, headers=req_headers, method="POST")
    try:
        with urllib_request.urlopen(req, timeout=timeout, context=_SSL_CTX) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw else {}
    except Exception as e:
        if "CERTIFICATE_VERIFY_FAILED" in str(e) or "ssl" in str(e).lower():
            unverified = ssl._create_unverified_context()
            with urllib_request.urlopen(req, timeout=timeout, context=unverified) as resp2:
                raw2 = resp2.read().decode("utf-8", errors="replace")
                return json.loads(raw2) if raw2 else {}
        raise


def _http_get_json(url: str, headers: dict = None, timeout: int = 15) -> dict:
    req_headers = {"Accept": "application/vnd.github+json"}
    if isinstance(headers, dict):
        req_headers.update(headers)
    req = urllib_request.Request(url=url, headers=req_headers, method="GET")
    try:
        with urllib_request.urlopen(req, timeout=timeout, context=_SSL_CTX) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw else {}
    except Exception as e:
        if "CERTIFICATE_VERIFY_FAILED" in str(e) or "ssl" in str(e).lower():
            unverified = ssl._create_unverified_context()
            with urllib_request.urlopen(req, timeout=timeout, context=unverified) as resp2:
                raw2 = resp2.read().decode("utf-8", errors="replace")
                return json.loads(raw2) if raw2 else {}
        raise


def _read_secret_file(filename: str) -> str:
    for root in _candidate_roots():
        for rel in (
            os.path.join("assets", filename),
            os.path.join("secrets", filename),
            filename,
        ):
            p = os.path.join(root, rel)
            try:
                if os.path.isfile(p):
                    with open(p, "r", encoding="utf-8") as f:
                        val = f.read().strip()
                    if val:
                        return val
            except Exception:
                pass
    return ""


def _read_key_bundle() -> dict:
    bundle = {}
    for root in _candidate_roots():
        for fn in (
            "redx_config.json", "secrets.json", "api_keys.json",
            "keys.json", "config.json", "assets/redx_config.json",
        ):
            p = os.path.join(root, fn)
            try:
                if os.path.isfile(p):
                    with open(p, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if isinstance(data, dict):
                        for k, v in data.items():
                            if isinstance(v, dict):
                                for sub_k, sub_v in v.items():
                                    if sub_v is not None and str(sub_v).strip():
                                        bundle[str(sub_k).strip().lower()] = str(sub_v).strip()
                            elif v is not None and str(v).strip():
                                bundle[str(k).strip().lower()] = str(v).strip()
            except Exception:
                pass
    return bundle


def _resolve_all_keys_config() -> dict:
    bundle = _read_key_bundle()

    def _pick(*names, secret_files=()):
        for nm in names:
            env_v = str(os.environ.get(nm) or "").strip()
            if env_v:
                return env_v
            b_v = str(bundle.get(nm.lower()) or "").strip()
            if b_v:
                return b_v
        for sf in secret_files:
            sv = _read_secret_file(sf)
            if sv:
                return sv
        return ""

    gemini_key = _pick(
        "GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_AI_API_KEY",
        "REDX_GEMINI_KEY", "GEMINI_KEY",
        secret_files=("gemini_key.txt", "google_api_key.txt", "api_key.txt"),
    )
    endpoint = _pick(
        "REDX_LLM_ENDPOINT", "GEMINI_ENDPOINT", "GOOGLE_API_ENDPOINT",
        secret_files=("server_endpoint.txt", "endpoint.txt"),
    )
    model = _pick("REDX_GEMINI_MODEL", "GEMINI_MODEL") or "gemini-2.5-flash"
    github_token = _pick(
        "REDX_GITHUB_TOKEN", "GITHUB_TOKEN", "GH_TOKEN",
        secret_files=("github_token.txt", "gh_token.txt"),
    )

    return {
        "api_key": gemini_key,
        "endpoint": endpoint,
        "model": model,
        "github_token": github_token,
    }


def _log_crash(tag="REDX", exc=None):
    try:
        tb = traceback.format_exc() if exc is None else "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        if not tb or tb.strip() == "NoneType: None":
            tb = str(exc or "Unknown error")
        entry = f"\n=== [{tag}] {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n{tb}\n"
        for d in (_app_dir(), "/sdcard/REDX", "/sdcard/Download", os.getcwd(), "."):
            if d:
                try:
                    os.makedirs(d, exist_ok=True)
                    with open(os.path.join(d, "redx_crash.log"), "a", encoding="utf-8") as f:
                        f.write(entry)
                except Exception:
                    pass
    except Exception:
        pass


def _install_global_excepthook():
    prev_hook = sys.excepthook

    def _hook(exc_type, exc_value, exc_tb):
        try:
            _log_crash("UNHANDLED_EXCEPTHOOK", exc_value)
        except Exception:
            pass
        if callable(prev_hook):
            _safe_call(prev_hook, exc_type, exc_value, exc_tb)

    sys.excepthook = _hook


_install_global_excepthook()


class RedxVoiceRouter:
    LEAD_ALIASES = {"redx", "redex", "redix", "redux", "a1 redx", "a1 radix", "रेडिक्स", "रेडक्स"}

    DEFAULT_CONFIG = {
        "lead_character": {
            "name": "REDX",
            "voice_mode": "user_clone",
            "samples": {
                "calm": "assets/voices/base_calm.m4a",
                "fast_funny": "assets/voices/lead_fast_funny.m4a",
                "laugh": "assets/voices/laugh_short.m4a",
                "serious_rough": "assets/voices/serious_rough.m4a",
            },
        },
        "supporting_characters": {
            "voice_mode": "natural_non_robotic_ai",
            "avoid_robotic_tts": True,
            "allow_per_character_profiles": True,
            "presets": {
                "default": {"style": "conversational_warm", "pitch_shift": 0.0, "pace": 1.0},
                "hero_deep": {"style": "deep_cinematic", "pitch_shift": -2.0, "pace": 0.94},
                "friend_energetic": {"style": "expressive_buddy", "pitch_shift": 1.5, "pace": 1.06},
                "girl_sweet": {"style": "warm_expressive", "pitch_shift": 3.0, "pace": 1.02},
                "elder_male": {"style": "textured_elder", "pitch_shift": -2.8, "pace": 0.90},
                "elder_female": {"style": "soft_elder_human", "pitch_shift": 1.2, "pace": 0.92},
                "narrator_calm": {"style": "documentary_human", "pitch_shift": -0.4, "pace": 0.98},
            },
        },
    }

    def __init__(self):
        self.repo_root = self._find_repo_root()
        self.voices_json_path = os.path.join(self.repo_root, "assets", "voices", "voices.json")
        self.config = self._load_config()
        self._npc_profiles: Dict[str, Dict] = {}

    def _find_repo_root(self) -> str:
        for root in _candidate_roots():
            cand = os.path.join(root, "assets", "voices", "voices.json")
            if os.path.isfile(cand):
                return root
        return _candidate_roots()[0] if _candidate_roots() else "."

    def _load_config(self) -> dict:
        cfg = json.loads(json.dumps(self.DEFAULT_CONFIG))
        if not os.path.isfile(self.voices_json_path):
            return cfg
        try:
            with open(self.voices_json_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                lead = loaded.get("lead_character")
                if isinstance(lead, dict):
                    cfg["lead_character"]["name"] = str(lead.get("name") or "REDX")
                    if isinstance(lead.get("samples"), dict):
                        cfg["lead_character"]["samples"].update(lead["samples"])
                supp = loaded.get("supporting_characters")
                if isinstance(supp, dict):
                    cfg["supporting_characters"].update(supp)
        except Exception as e:
            _log_crash("VOICES_JSON_LOAD", e)
        return cfg

    @classmethod
    def is_redx_speaker(cls, speaker: str) -> bool:
        cleaned = re.sub(r"\s+", " ", str(speaker or "").strip().lower())
        if not cleaned:
            return False
        if cleaned in cls.LEAD_ALIASES:
            return True
        return any(tok in cleaned for tok in ("redx", "redex", "redix", "redux", "रेडिक्स", "रेडक्स"))

    @staticmethod
    def detect_mood(text: str, voice_mode: str = "main_lead", allow_comedy: bool = False) -> str:
        low = str(text or "").lower()
        if allow_comedy and any(k in low for k in ("हाहा", "haha", "hehe", "हँसी", "हंसी", "lol", "😂")):
            return "laugh"
        if any(k in low for k in ("खतरा", "बदला", "सीरियस", "सख्त", "मर", "युद्ध", "धमकी", "serious", "rough")):
            return "serious_rough"
        if allow_comedy and any(k in low for k in ("मज़ाक", "मजाक", "फनी", "अरे भाई", "पागल", "रोस्ट", "funny", "fast")):
            return "fast_funny"
        if voice_mode == "hero_deep":
            return "serious_rough"
        if voice_mode == "friend_energetic" and allow_comedy:
            return "fast_funny"
        return "calm"

    def resolve_sample_path(self, mood: str) -> str:
        samples = (self.config.get("lead_character") or {}).get("samples") or {}
        ordered = [samples.get(mood), samples.get("calm")] + list(samples.values())
        for rel in ordered:
            if not rel:
                continue
            for root in [self.repo_root] + _candidate_roots():
                p = rel if os.path.isabs(rel) else os.path.join(root, rel)
                if _valid_file(p):
                    return p
        return ""

    def route_line(self, speaker: str, text: str, voice_mode: str = "main_lead", allow_comedy: bool = False) -> dict:
        mood = self.detect_mood(text, voice_mode=voice_mode, allow_comedy=allow_comedy)
        if self.is_redx_speaker(speaker):
            sample_path = self.resolve_sample_path(mood)
            return {
                "speaker": "REDX",
                "locked_to_user": True,
                "voice_mode": "user_clone",
                "mood": mood,
                "reference_sample": sample_path,
                "sample_ready": bool(sample_path),
            }

        clean_speaker = re.sub(r"\s+", " ", str(speaker or "NPC").strip()) or "NPC"
        key = clean_speaker.lower()
        if key not in self._npc_profiles:
            presets = (self.config.get("supporting_characters") or {}).get("presets") or self.DEFAULT_CONFIG["supporting_characters"]["presets"]
            preset_keys = list(presets.keys()) or ["default"]
            h = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16)
            preset_name = preset_keys[h % len(preset_keys)]
            base = dict(presets.get(preset_name, {"style": "conversational_warm", "pitch_shift": 0.0, "pace": 1.0}))
            base.update({
                "preset": preset_name,
                "avoid_robotic_tts": True,
                "humanize_jitter": True,
                "natural_breath": True,
            })
            self._npc_profiles[key] = base

        return {
            "speaker": clean_speaker,
            "locked_to_user": False,
            "voice_mode": "natural_non_robotic_ai",
            "mood": mood,
            "profile": self._npc_profiles[key],
        }


def _active_job_file_path():
    return os.path.join(_app_dir(), "redx_active_job.json")


def _save_active_job_state(payload: dict):
    try:
        path = _active_job_file_path()
        tmp = f"{path}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception as e:
        _log_crash("SAVE_ACTIVE_JOB", e)


def _load_active_job_state() -> dict:
    try:
        path = _active_job_file_path()
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def _clear_active_job_state():
    try:
        path = _active_job_file_path()
        if os.path.isfile(path):
            os.remove(path)
    except Exception:
        pass


def _get_android_activity():
    if not (HAS_ANDROID and autoclass):
        return None
    try:
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        act = getattr(PythonActivity, "mActivity", None)
        if act:
            return act
        return getattr(PythonActivity, "mSingleton", None)
    except Exception:
        return None


def _ensure_android_softinput_resize():
    if not (HAS_ANDROID and autoclass):
        return
    try:
        act = _get_android_activity()
        if not act:
            return
        WindowManagerLayoutParams = autoclass("android.view.WindowManager$LayoutParams")
        mode = WindowManagerLayoutParams.SOFT_INPUT_ADJUST_RESIZE | WindowManagerLayoutParams.SOFT_INPUT_STATE_UNCHANGED

        def _set_mode():
            win = act.getWindow()
            if win is not None:
                win.setSoftInputMode(mode)

        act.runOnUiThread(_set_mode)
    except Exception:
        pass


def _request_permissions_if_needed(act, include_audio=False):
    if not (HAS_ANDROID and autoclass and act):
        return
    try:
        BuildVersion = autoclass("android.os.Build$VERSION")
        sdk = int(BuildVersion.SDK_INT)
        perms = []
        if include_audio:
            perms.append("android.permission.RECORD_AUDIO")
        if sdk >= 33:
            perms.extend(["android.permission.POST_NOTIFICATIONS"])
        if not perms:
            return

        ContextCompat = autoclass("androidx.core.content.ContextCompat")
        ActivityCompat = autoclass("androidx.core.app.ActivityCompat")
        PkgManager = autoclass("android.content.pm.PackageManager")
        missing = []
        for p in perms:
            try:
                if ContextCompat.checkSelfPermission(act, p) != PkgManager.PERMISSION_GRANTED:
                    missing.append(p)
            except Exception:
                pass
        if missing:
            ActivityCompat.requestPermissions(act, missing, 9935)
    except Exception as e:
        _log_crash("REQ_PERMS", e)


class RedxBackgroundKeeper:
    def __init__(self):
        self._wake_lock = None
        self._bg_timer = None
        self._running = False

    def acquire_wake_lock(self):
        if not (HAS_ANDROID and autoclass):
            return
        try:
            if self._wake_lock is not None and self._wake_lock.isHeld():
                return
            act = _get_android_activity()
            if not act:
                return
            Context = autoclass("android.content.Context")
            PowerManager = autoclass("android.os.PowerManager")
            pm = act.getSystemService(Context.POWER_SERVICE)
            if pm is not None:
                wl = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "REDX:SequentialWorker")
                wl.setReferenceCounted(False)
                wl.acquire(10 * 60 * 1000)
                self._wake_lock = wl
        except Exception as e:
            _log_crash("WAKELOCK_ACQUIRE", e)

    def release_wake_lock(self):
        try:
            if self._wake_lock is not None and self._wake_lock.isHeld():
                _safe_call(self._wake_lock.release)
        except Exception:
            pass
        self._wake_lock = None

    def start_background_heartbeat(self, on_beat=None):
        self._running = True
        self.acquire_wake_lock()
        if self._bg_timer is not None:
            _safe_call(self._bg_timer.cancel)
            self._bg_timer = None

        def _beat(dt):
            if not self._running:
                return False
            self.acquire_wake_lock()
            if callable(on_beat):
                _safe_call(on_beat)
            return True

        self._bg_timer = Clock.schedule_interval(_beat, 15.0)

    def stop_background_heartbeat(self):
        self._running = False
        if self._bg_timer is not None:
            _safe_call(self._bg_timer.cancel)
            self._bg_timer = None
        self.release_wake_lock()


def _normalize_hindi_text(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"\[[^\]]*(?:NATURAL_AI|NATURAL_VOICE)[^\]]*\]", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\([^\)]*(?:NATURAL_AI|NATURAL_VOICE)[^\)]*\)", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\[\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}\]", "", t)
    for bad, good in TEXT_FIXES.items():
        t = t.replace(bad, good)
    t = t.replace("लिपसिंक", "लिप-सिंक")
    return re.sub(r"\n{3,}", "\n\n", t)


def _strip_markdown_noise(text):
    t = str(text or "")
    t = re.sub(r"\*+", "", t)
    t = re.sub(r"(?m)^\s*#{1,6}\s*", "", t)
    t = re.sub(r"`{1,3}", "", t)
    return _normalize_hindi_text(t).strip()


def _ui_safe_text(text):
    raw = _strip_markdown_noise(str(text or ""))
    for bad in (
        "\ufffd", "□", "▯", "☒", "✗", "✘", "×", "•", "↳", "—", "–",
        "\u200b", "\u200c", "\u200d", "\ufeff",
    ):
        if bad == "—":
            raw = raw.replace(bad, "-")
        elif bad == "•":
            raw = raw.replace(bad, "|")
        else:
            raw = raw.replace(bad, "")
    raw = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", raw)
    raw = re.sub(r"[^\u0020-\u007E\u0900-\u097F\n\t]", "", raw)
    raw = raw.replace("\t", "    ")
    return _normalize_hindi_text(raw)


def _clip_safe_text(text, max_chars=MAX_RENDER_CHARS):
    limit = max(1, int(max_chars))
    s = "" if text is None else str(text)
    if len(s) <= limit:
        return s
    return s[:limit] + "\n...[लंबी स्क्रिप्ट ट्रिम की गई]"


def _split_text_for_lines(text: str, chunk_chars: int = CHUNK_CHAR_LIMIT) -> List[str]:
    clean = _ui_safe_text(_clip_safe_text(text, MAX_RENDER_CHARS))
    if not clean:
        return ["REDX"]
    if len(clean) <= chunk_chars:
        return [clean]

    chunks = []
    buf = []
    cur_len = 0
    for line in clean.splitlines():
        if len(line) > chunk_chars:
            if buf:
                chunks.append("\n".join(buf))
                buf = []
                cur_len = 0
            for i in range(0, len(line), chunk_chars):
                chunks.append(line[i : i + chunk_chars])
            continue
        if cur_len + len(line) + 1 > chunk_chars and buf:
            chunks.append("\n".join(buf))
            buf = [line]
            cur_len = len(line)
        else:
            buf.append(line)
            cur_len += len(line) + 1
    if buf:
        chunks.append("\n".join(buf))
    return chunks or [clean]


def _find_first_font(candidates):
    for p in candidates:
        try:
            if p and os.path.exists(p) and os.path.getsize(p) > 25000:
                return p
        except Exception:
            pass
    return None


def _find_hindi_font():
    base = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "."
    cwd = os.getcwd()
    app_d = _app_dir()
    candidates = [
        "assets/hindi.ttf", "assets/NotoSansDevanagari-Regular.ttf",
        "hindi.ttf", "NotoSansDevanagari-Regular.ttf",
        os.path.join(base, "assets", "hindi.ttf"), os.path.join(base, "hindi.ttf"),
        os.path.join(app_d, "assets", "hindi.ttf"), os.path.join(app_d, "hindi.ttf"),
        os.path.join(cwd, "assets", "hindi.ttf"), os.path.join(cwd, "hindi.ttf"),
        "/system/fonts/NotoSansDevanagari-Regular.ttf",
        "/system/fonts/DroidSansDevanagari-Regular.ttf",
    ]
    return _find_first_font(candidates)


def _find_english_font():
    base = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "."
    cwd = os.getcwd()
    app_d = _app_dir()
    candidates = [
        "assets/english.ttf", "english.ttf", "NotoSans-Regular.ttf", "Roboto-Regular.ttf",
        os.path.join(base, "english.ttf"),
        os.path.join(app_d, "english.ttf"),
        os.path.join(cwd, "english.ttf"),
        "/system/fonts/Roboto-Regular.ttf",
        "/system/fonts/NotoSans-Regular.ttf",
    ]
    return _find_first_font(candidates)


HINDI_FONT = _safe_call(_find_hindi_font)
ENGLISH_FONT = _safe_call(_find_english_font)

HINDI_FONT_NAME = "Roboto"
ENGLISH_FONT_NAME = "Roboto"
FONT_READY = False

if HINDI_FONT:
    try:
        LabelBase.register(name="RedxHindi", fn_regular=HINDI_FONT)
        HINDI_FONT_NAME = "RedxHindi"
        FONT_READY = True
    except Exception:
        HINDI_FONT_NAME = "Roboto"

if ENGLISH_FONT:
    try:
        LabelBase.register(name="RedxEnglish", fn_regular=ENGLISH_FONT)
        ENGLISH_FONT_NAME = "RedxEnglish"
        FONT_READY = True
    except Exception:
        ENGLISH_FONT_NAME = "Roboto"

PRIMARY_FONT_NAME = HINDI_FONT_NAME if HINDI_FONT_NAME != "Roboto" else ENGLISH_FONT_NAME


def append_voice_to_input(text_input, spoken_text, separator=" "):
    spoken = _ui_safe_text(spoken_text).strip()
    if not spoken or text_input is None:
        return
    current = (text_input.text or "").strip()
    text_input.text = spoken if not current else f"{current}{separator}{spoken}"
    _safe_call(setattr, text_input, "cursor", (len(text_input.text), 0))


def _to_mixed_markup(text):
    clean = _ui_safe_text(text)
    if not clean:
        return ""
    if HINDI_FONT_NAME == "Roboto" or ENGLISH_FONT_NAME == "Roboto" or HINDI_FONT_NAME == ENGLISH_FONT_NAME:
        return escape_markup(clean)

    parts = []
    idx = 0
    n = len(clean)
    while idx < n:
        is_dev = "\u0900" <= clean[idx] <= "\u097F"
        end = idx + 1
        while end < n and (("\u0900" <= clean[end] <= "\u097F") == is_dev):
            end += 1
        chunk = escape_markup(clean[idx:end])
        font_tag = HINDI_FONT_NAME if is_dev else ENGLISH_FONT_NAME
        parts.append(f"[font={font_tag}]{chunk}[/font]")
        idx = end
    return "".join(parts)


def _apply_mixed_label_text(widget, text):
    clean = _ui_safe_text(text)
    if HINDI_FONT_NAME != "Roboto" and ENGLISH_FONT_NAME != "Roboto" and HINDI_FONT_NAME != ENGLISH_FONT_NAME:
        widget.font_name = ENGLISH_FONT_NAME
        widget.markup = True
        widget.text = _to_mixed_markup(clean)
    else:
        widget.font_name = PRIMARY_FONT_NAME
        widget.markup = False
        widget.text = clean


def make_label(text="", font_size=15, bold=False, color=(0.95, 0.96, 0.99, 1), halign="left", size_hint_y=None, height=None):
    shown = _ui_safe_text(text)
    use_markup = FONT_READY and (HINDI_FONT_NAME != "Roboto") and (ENGLISH_FONT_NAME != "Roboto") and (HINDI_FONT_NAME != ENGLISH_FONT_NAME)
    kw = {
        "text": _to_mixed_markup(shown) if use_markup else shown,
        "markup": use_markup,
        "font_size": dp(font_size),
        "bold": bold,
        "color": color,
        "halign": halign,
        "valign": "middle",
        "size_hint_y": size_hint_y,
    }
    if height is not None:
        kw["height"] = height
    if FONT_READY:
        kw["font_name"] = ENGLISH_FONT_NAME if use_markup else PRIMARY_FONT_NAME
    lbl = Label(**kw)
    lbl.bind(size=lambda inst, s: setattr(inst, "text_size", (max(dp(40), s[0]), s[1] if size_hint_y is not None else None)))
    return lbl


class PillButton(Button):
    def __init__(self, text="", width=None, height=38, bg=(0.10, 0.11, 0.15, 1), border=(0.30, 0.38, 0.52, 0.55), fg=(0.97, 0.98, 1.0, 1), font_size=13, radius=19, **kwargs):
        shown = _ui_safe_text(text)
        use_markup = FONT_READY and (HINDI_FONT_NAME != "Roboto") and (ENGLISH_FONT_NAME != "Roboto") and (HINDI_FONT_NAME != ENGLISH_FONT_NAME)
        kw = {
            "text": _to_mixed_markup(shown) if use_markup else shown,
            "markup": use_markup,
            "size_hint": (None, None) if width is not None else (1, None),
            "height": dp(height),
            "background_normal": "",
            "background_down": "",
            "background_color": (0, 0, 0, 0),
            "color": fg,
            "font_size": dp(font_size),
            "bold": True,
        }
        if width is not None:
            kw["width"] = dp(width)
        if FONT_READY:
            kw["font_name"] = ENGLISH_FONT_NAME if use_markup else PRIMARY_FONT_NAME
        super().__init__(**kw, **kwargs)
        self._bg_col = list(bg)
        self._bd_col = list(border)
        self._rad = dp(radius)
        with self.canvas.before:
            Color(*self._bg_col)
            self._r_bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._rad])
            Color(*self._bd_col)
            self._r_bd = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, self._rad), width=dp(1))
        self.bind(pos=self._sync_pill, size=self._sync_pill)

    def set_label(self, new_text):
        _apply_mixed_label_text(self, new_text)

    def _sync_pill(self, *args):
        try:
            self._r_bg.pos = self.pos
            self._r_bg.size = self.size
            self._r_bd.rounded_rectangle = (self.x, self.y, self.width, self.height, self._rad)
        except Exception:
            pass


def _save_file_to_android_gallery(src_path, media_kind="video"):
    if not _valid_mp4(src_path):
        return ""
    real_src = src_path[7:] if str(src_path).startswith("file://") else src_path
    ext = os.path.splitext(real_src)[1].lower() or ".mp4"
    base_nm = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(real_src)) or f"redx_part_{int(time.time())}{ext}"
    if not base_nm.lower().endswith(ext):
        base_nm = f"{base_nm}{ext}"

    if HAS_ANDROID and autoclass:
        act = _get_android_activity()
        if act:
            try:
                BuildVersion = autoclass("android.os.Build$VERSION")
                ContentValues = autoclass("android.content.ContentValues")
                MediaStore = autoclass("android.provider.MediaStore")
                Environment = autoclass("android.os.Environment")

                cr = act.getContentResolver()
                mime = "video/mp4" if ext == ".mp4" else "application/octet-stream"

                if int(BuildVersion.SDK_INT) >= 29:
                    rel_dir = os.path.join(Environment.DIRECTORY_MOVIES, "REDX")
                    cv = ContentValues()
                    cv.put(MediaStore.MediaColumns.DISPLAY_NAME, base_nm)
                    cv.put(MediaStore.MediaColumns.MIME_TYPE, mime)
                    cv.put(MediaStore.MediaColumns.RELATIVE_PATH, rel_dir)
                    cv.put(MediaStore.MediaColumns.IS_PENDING, 1)

                    target_uri = cr.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, cv)
                    if target_uri:
                        out_stream = cr.openOutputStream(target_uri)
                        if out_stream:
                            try:
                                with open(real_src, "rb") as f_in:
                                    while True:
                                        chunk = f_in.read(524288)
                                        if not chunk:
                                            break
                                        out_stream.write(chunk)
                                out_stream.flush()
                            finally:
                                _safe_call(out_stream.close)
                        cv.clear()
                        cv.put(MediaStore.MediaColumns.IS_PENDING, 0)
                        cr.update(target_uri, cv, None, None)
                        return str(target_uri.toString())
                else:
                    base_pub = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MOVIES)
                    pub_dir = os.path.join(str(base_pub.getAbsolutePath()), "REDX")
                    os.makedirs(pub_dir, exist_ok=True)
                    dst_pub = os.path.join(pub_dir, base_nm)
                    with open(real_src, "rb") as f_in, open(dst_pub, "wb") as f_out:
                        while True:
                            chunk = f_in.read(524288)
                            if not chunk:
                                break
                            f_out.write(chunk)
                    if _valid_mp4(dst_pub):
                        return dst_pub
            except Exception as e:
                _log_crash("GALLERY_SAVE", e)

    try:
        out_dir = os.path.join(_app_dir(), "saved_outputs")
        os.makedirs(out_dir, exist_ok=True)
        dst = os.path.join(out_dir, base_nm)
        shutil.copy2(real_src, dst)
        if _valid_mp4(dst):
            return dst
    except Exception as e:
        _log_crash("LOCAL_SAVE", e)
    return ""


class AndroidNotificationHelper:
    CHANNEL_ID = "redx_strong_work_channel_v12"
    ONGOING_ID = 8080
    NOTIF_ID = 8081

    def __init__(self):
        self._channel_ready = False
        self._notif_seq = self.NOTIF_ID

    def _get_activity(self):
        return _get_android_activity()

    def _ensure_channel(self, act, nm):
        if self._channel_ready:
            return
        try:
            BuildVersion = autoclass("android.os.Build$VERSION")
            if int(BuildVersion.SDK_INT) >= 26:
                NotificationChannel = autoclass("android.app.NotificationChannel")
                NotificationManager = autoclass("android.app.NotificationManager")
                channel = NotificationChannel(
                    self.CHANNEL_ID,
                    "REDX एनिमेशन व प्रोग्रेस",
                    NotificationManager.IMPORTANCE_HIGH,
                )
                channel.setDescription("1% से 99% तक ऊपर टिकी प्रोग्रेस और 100% पर अलर्ट")
                channel.enableVibration(True)
                nm.createNotificationChannel(channel)
            self._channel_ready = True
        except Exception:
            pass

    def consume_opened_notification_payload(self):
        act = self._get_activity()
        if not act:
            return ""
        try:
            intent = act.getIntent()
            if intent is None:
                return ""
            opened = bool(intent.getBooleanExtra("redx_from_notif", False))
            payload = str(intent.getStringExtra("redx_notif_payload") or "").strip()
            if opened or payload:
                intent.removeExtra("redx_from_notif")
                intent.removeExtra("redx_notif_payload")
                return payload or "नोटिफिकेशन से REDX खोला गया।"
        except Exception:
            pass
        return ""

    def _build_open_pending_intent(self, act, req_id, payload_str):
        Intent = autoclass("android.content.Intent")
        PendingIntent = autoclass("android.app.PendingIntent")
        BuildVersion = autoclass("android.os.Build$VERSION")

        open_intent = Intent(act, act.getClass())
        open_intent.setAction(Intent.ACTION_MAIN)
        open_intent.addCategory(Intent.CATEGORY_LAUNCHER)
        open_intent.setFlags(
            Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP
        )
        open_intent.putExtra("redx_from_notif", True)
        open_intent.putExtra("redx_notif_payload", str(payload_str or "REDX"))

        pi_flags = PendingIntent.FLAG_UPDATE_CURRENT
        if int(BuildVersion.SDK_INT) >= 23:
            pi_flags |= PendingIntent.FLAG_IMMUTABLE
        return PendingIntent.getActivity(act, int(req_id), open_intent, pi_flags)

    def _play_completion_sound_and_vibrate(self, act):
        try:
            Context = autoclass("android.content.Context")
            BuildVersion = autoclass("android.os.Build$VERSION")
            vib = act.getSystemService(Context.VIBRATOR_SERVICE)
            if vib is not None:
                pattern = [0, 450, 120, 450, 120, 650]
                if int(BuildVersion.SDK_INT) >= 26:
                    VibrationEffect = autoclass("android.os.VibrationEffect")
                    vib.vibrate(VibrationEffect.createWaveform(pattern, -1))
                else:
                    vib.vibrate(pattern, -1)
        except Exception:
            pass

        try:
            RingtoneManager = autoclass("android.media.RingtoneManager")
            uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM) or RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
            if uri is not None:
                rt = RingtoneManager.getRingtone(act.getApplicationContext(), uri)
                if rt is not None:
                    rt.play()
        except Exception:
            pass

    def show_ongoing_work(self, title="REDX", body="आपका एनिमेशन बन रहा है...", percent: int = -1):
        act = self._get_activity()
        if not act:
            return
        try:
            Context = autoclass("android.content.Context")
            BuildVersion = autoclass("android.os.Build$VERSION")
            Notification = autoclass("android.app.Notification")
            nm = act.getSystemService(Context.NOTIFICATION_SERVICE)
            if not nm:
                return
            self._ensure_channel(act, nm)
            pi = self._build_open_pending_intent(act, self.ONGOING_ID, body)
            icon_id = getattr(act.getApplicationInfo(), "icon", 0) or 17301659
            builder = Notification.Builder(act, self.CHANNEL_ID) if int(BuildVersion.SDK_INT) >= 26 else Notification.Builder(act)
            builder.setSmallIcon(icon_id)
            builder.setContentTitle(_ui_safe_text(title) or "REDX")
            builder.setContentText(_ui_safe_text(body) or "आपका एनिमेशन बन रहा है...")
            builder.setContentIntent(pi)
            builder.setOngoing(True)
            builder.setAutoCancel(False)
            if hasattr(builder, "setCategory"):
                builder.setCategory(Notification.CATEGORY_PROGRESS)
            if 0 <= int(percent) < 100 and hasattr(builder, "setProgress"):
                builder.setProgress(100, int(percent), False)
            if hasattr(builder, "setOnlyAlertOnce"):
                builder.setOnlyAlertOnce(True)
            notif = builder.build() if hasattr(builder, "build") else builder.getNotification()
            nm.notify(self.ONGOING_ID, notif)
        except Exception:
            pass

    def clear_ongoing_work(self):
        act = self._get_activity()
        if not act:
            return
        try:
            Context = autoclass("android.content.Context")
            nm = act.getSystemService(Context.NOTIFICATION_SERVICE)
            if nm:
                nm.cancel(self.ONGOING_ID)
        except Exception:
            pass

    def push_notification(self, title="REDX", body="एनिमेशन 100% तैयार है।", payload="", play_alert=True):
        self.clear_ongoing_work()
        act = self._get_activity()
        if not act:
            return
        try:
            Context = autoclass("android.content.Context")
            BuildVersion = autoclass("android.os.Build$VERSION")
            Notification = autoclass("android.app.Notification")
            nm = act.getSystemService(Context.NOTIFICATION_SERVICE)
            if not nm:
                return
            self._ensure_channel(act, nm)
            self._notif_seq += 1
            nid = int(self._notif_seq)
            pi = self._build_open_pending_intent(act, nid, payload or body or "REDX")
            icon_id = getattr(act.getApplicationInfo(), "icon", 0) or 17301659
            builder = Notification.Builder(act, self.CHANNEL_ID) if int(BuildVersion.SDK_INT) >= 26 else Notification.Builder(act)
            safe_title = _ui_safe_text(title) or "REDX"
            safe_body = _ui_safe_text(body) or "एनिमेशन 100% तैयार है।"
            builder.setSmallIcon(icon_id)
            builder.setContentTitle(safe_title)
            builder.setContentText(safe_body)
            builder.setStyle(Notification.BigTextStyle().bigText(safe_body))
            builder.setContentIntent(pi)
            builder.setAutoCancel(True)
            notif = builder.build() if hasattr(builder, "build") else builder.getNotification()
            nm.notify(nid, notif)
            if play_alert:
                self._play_completion_sound_and_vibrate(act)
        except Exception:
            pass


class FloatingDots(FloatLayout):
    def __init__(self, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(76), dp(32)), **kwargs)
        self._phase = 0.0
        self._dot_items = []
        with self.canvas:
            for _ in range(3):
                col = Color(1.0, 0.24, 0.34, 1.0)
                ell = Ellipse(pos=self.pos, size=(dp(9), dp(9)))
                self._dot_items.append((col, ell))
        self.bind(pos=self._update_dots, size=self._update_dots)
        self._ev = Clock.schedule_interval(self._tick, 0.05)

    def _update_dots(self, *args):
        self._tick(0)

    def _tick(self, dt):
        try:
            self._phase += 0.24
            base_x = self.x + dp(10)
            spacing = dp(19)
            base_y = self.y + dp(10)
            for idx, (col, ell) in enumerate(self._dot_items):
                norm = max(0.0, math.sin(self._phase - idx * 0.95))
                r = dp(8 + norm * 3.5)
                ell.pos = (base_x + idx * spacing + (dp(9) - r) * 0.5, base_y + norm * dp(6))
                ell.size = (r, r)
                col.rgba = (1.0, 0.22 + 0.35 * norm, 0.32 + 0.35 * norm, 0.38 + 0.62 * norm)
        except Exception:
            pass

    def stop_spin(self):
        if getattr(self, "_ev", None):
            _safe_call(self._ev.cancel)
            self._ev = None

    def on_parent(self, widget, parent):
        if parent is None:
            self.stop_spin()


class AnimationPreviewCard(BoxLayout):
    def __init__(self, video_path="", on_download=None, **kwargs):
        super().__init__(
            orientation="vertical",
            size_hint_x=1,
            size_hint_y=None,
            height=dp(236),
            padding=[dp(10), dp(10)],
            spacing=dp(8),
            **kwargs,
        )
        self.video_path = video_path
        self._on_download = on_download
        self._frames = self._discover_frames()
        self._frame_idx = 0
        self._playing = True

        with self.canvas.before:
            Color(0.02, 0.025, 0.04, 1.0)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(14)])
            Color(0.95, 0.25, 0.35, 0.55)
            self._bd = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(14)), width=dp(1))
        self.bind(pos=self._sync_card, size=self._sync_card)

        self.stage = FloatLayout(size_hint_y=None, height=dp(156))
        with self.stage.canvas.before:
            Color(0.0, 0.0, 0.0, 1.0)
            self._st_bg = Rectangle(pos=self.stage.pos, size=self.stage.size)
        self.stage.bind(
            pos=lambda *_: setattr(self._st_bg, "pos", self.stage.pos),
            size=lambda *_: setattr(self._st_bg, "size", self.stage.size),
        )

        has_frames = bool(self._frames)
        self.img_view = KivyImage(
            source=self._frames[0] if has_frames else "",
            allow_stretch=True,
            keep_ratio=True,
            opacity=1.0 if has_frames else 0.0,
            size_hint=(1, 1),
            pos_hint={"x": 0, "y": 0},
        )
        self.stage.add_widget(self.img_view)

        self.info_lbl = make_label(
            text="REDX 2D एनिमेशन 100% तैयार | नीचे से गैलरी में डाउनलोड करें",
            font_size=13,
            bold=True,
            color=(0.94, 0.96, 1.0, 1),
            halign="center",
            size_hint=(0.92, None),
            height=dp(36),
        )
        self.info_lbl.pos_hint = {"center_x": 0.5, "center_y": 0.5}
        if not has_frames:
            self.stage.add_widget(self.info_lbl)

        self.add_widget(self.stage)

        btn_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
        if has_frames:
            self.play_btn = PillButton(
                text="Pause", width=76, height=38,
                bg=(0.14, 0.16, 0.24, 1), border=(0.45, 0.65, 0.98, 0.7), font_size=12, radius=18,
            )
            self.play_btn.bind(on_release=self._toggle_play)
            btn_row.add_widget(self.play_btn)
            self._anim_ev = Clock.schedule_interval(self._next_frame, 0.22)
        else:
            self._anim_ev = None

        self.dl_btn = PillButton(
            text="गैलरी में डाउनलोड",
            height=38,
            bg=(0.12, 0.34, 0.23, 1),
            border=(0.30, 0.88, 0.58, 0.75),
            font_size=13,
            radius=18,
        )
        self.dl_btn.bind(on_release=self._do_save)
        btn_row.add_widget(self.dl_btn)
        self.add_widget(btn_row)

    def _toggle_play(self, btn=None):
        self._playing = not self._playing
        if hasattr(self, "play_btn"):
            self.play_btn.set_label("Pause" if self._playing else "Play")

    def _next_frame(self, dt):
        if not self._playing or not self._frames:
            return
        self._frame_idx = (self._frame_idx + 1) % len(self._frames)
        self.img_view.source = self._frames[self._frame_idx]
        self.img_view.reload()

    def on_parent(self, widget, parent):
        if parent is None and getattr(self, "_anim_ev", None):
            _safe_call(self._anim_ev.cancel)
            self._anim_ev = None

    def _discover_frames(self) -> List[str]:
        frames = []
        for root in _candidate_roots():
            for rel_dir in ("redx_render_output/frames", "output/frames"):
                d = os.path.join(root, rel_dir)
                if os.path.isdir(d):
                    for fn in sorted(os.listdir(d)):
                        if fn.lower().endswith((".png", ".jpg", ".jpeg")):
                            p = os.path.join(d, fn)
                            if _valid_file(p) and p not in frames:
                                frames.append(p)
        return frames[:16]

    def _sync_card(self, *args):
        try:
            self._bg.pos = self.pos
            self._bg.size = self.size
            self._bd.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(14))
        except Exception:
            pass

    def _do_save(self, btn=None):
        if _valid_mp4(self.video_path) and callable(self._on_download):
            saved = self._on_download("", self.video_path)
            if saved:
                self.dl_btn.set_label("गैलरी में सेव (100%)")


if HAS_ANDROID and autoclass:
    class _LiveRecognitionListener(PythonJavaClass):
        __javainterfaces__ = ["android/speech/RecognitionListener"]
        __javacontext__ = "app"

        def __init__(self, on_result_cb, on_error_cb):
            super().__init__()
            self._on_result_cb = on_result_cb
            self._on_error_cb = on_error_cb
            self._last_partial = ""

        @java_method("(Landroid/os/Bundle;)V")
        def onReadyForSpeech(self, params):
            pass

        @java_method("()V")
        def onBeginningOfSpeech(self):
            pass

        @java_method("(F)V")
        def onRmsChanged(self, rmsdB):
            pass

        @java_method("([B)V")
        def onBufferReceived(self, buffer):
            pass

        @java_method("()V")
        def onEndOfSpeech(self):
            pass

        @java_method("(I)V")
        def onError(self, error):
            try:
                if self._last_partial and callable(self._on_result_cb):
                    p = self._last_partial
                    self._last_partial = ""
                    Clock.schedule_once(lambda dt, txt=p: self._on_result_cb(txt), 0)
                    return
                if callable(self._on_error_cb):
                    Clock.schedule_once(lambda dt, err=error: self._on_error_cb(err), 0)
            except Exception:
                pass

        @java_method("(Landroid/os/Bundle;)V")
        def onResults(self, results):
            try:
                SpeechRecognizer = autoclass("android.speech.SpeechRecognizer")
                matches = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION) if results else None
                if matches is not None and int(matches.size()) > 0:
                    txt = str(matches.get(0) or "").strip()
                    self._last_partial = ""
                    if txt and callable(self._on_result_cb):
                        Clock.schedule_once(lambda dt, t=txt: self._on_result_cb(t), 0)
            except Exception as e:
                _log_crash("LIVE_RECOG_RESULTS", e)

        @java_method("(Landroid/os/Bundle;)V")
        def onPartialResults(self, partialResults):
            try:
                SpeechRecognizer = autoclass("android.speech.SpeechRecognizer")
                matches = partialResults.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION) if partialResults else None
                if matches is not None and int(matches.size()) > 0:
                    txt = str(matches.get(0) or "").strip()
                    if txt:
                        self._last_partial = txt
            except Exception:
                pass

        @java_method("(ILandroid/os/Bundle;)V")
        def onEvent(self, eventType, params):
            pass
else:
    _LiveRecognitionListener = None


class RedxSequentialBrain:
    def __init__(self, cfg: dict):
        self.cfg = cfg or {}
        self.memory_file = os.path.join(_app_dir(), "redx_sequential_state.json")
        self.state = self._load_state()
        self._lock = threading.Lock()
        self.director = ExternalAnimationDirector() if callable(ExternalAnimationDirector) else None
        self.voice_router = RedxVoiceRouter()
        self.editor = None
        if callable(AnimationEditor):
            try:
                self.editor = AnimationEditor(repo_root=self.voice_router.repo_root)
            except Exception as e:
                _log_crash("ANIM_EDITOR_INIT", e)
                self.editor = None
        self.last_rendered_video = ""

    def _load_state(self) -> dict:
        try:
            if os.path.isfile(self.memory_file):
                with open(self.memory_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
        return {
            "turn_count": 0,
            "current_part": 0,
            "total_parts": 0,
            "continuity_hash": "",
            "stitch_ready": False,
            "last_character": "",
            "voice_mode": "main_lead",
            "wardrobe_mode": "signature_core",
            "animation_mode": "not_your_type_2d",
            "history": [],
        }

    def reset_state(self):
        with self._lock:
            self.state = {
                "turn_count": 0,
                "current_part": 0,
                "total_parts": 0,
                "continuity_hash": "",
                "stitch_ready": False,
                "last_character": "",
                "voice_mode": self.state.get("voice_mode", "main_lead"),
                "wardrobe_mode": self.state.get("wardrobe_mode", "signature_core"),
                "animation_mode": self.state.get("animation_mode", "not_your_type_2d"),
                "history": [],
            }
        self.save_state()

    def save_state(self):
        with self._lock:
            try:
                parent = os.path.dirname(os.path.abspath(self.memory_file))
                if parent:
                    os.makedirs(parent, exist_ok=True)
                tmp = f"{self.memory_file}.tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(self.state, f, ensure_ascii=False, indent=2)
                os.replace(tmp, self.memory_file)
            except Exception as e:
                _log_crash("SAVE_SEQ_STATE", e)

    def _detect_location_outfit_sfx(self, text: str) -> tuple:
        raw = str(text or "")
        m = re.search(r"(?:बैकग्राउंड|background|bg)\s*[:=\-]\s*([^\n,|]+)", raw, flags=re.IGNORECASE)
        if m:
            tag = re.sub(r"[^a-zA-Z0-9_\u0900-\u097F]+", "_", m.group(1).strip().lower()).strip("_")[:32]
            if tag:
                return f"custom_{tag}", "custom_lock", "footsteps_room"
        low = raw.lower()
        if any(k in low for k in ("बचपन", "छोटा था", "फ्लैशबैक", "flashback", "childhood")):
            return "flashback_childhood", "childhood_core", "footsteps_corridor"
        if any(k in low for k in ("स्कूल", "क्लास", "school")):
            return "school", "school_uniform", "footsteps_corridor"
        if any(k in low for k in ("खेत", "गाँव", "गांव", "farm")):
            return "farm", "farm_wear", "footsteps_soil_leaves"
        if any(k in low for k in ("बाज़ार", "बाजार", "market")):
            return "market", "market_wear", "crowd_ambience_light"
        if any(k in low for k in ("सड़क", "रोड", "घूमने", "street", "रात", "night")):
            loc = "street_night" if any(n in low for n in ("रात", "night")) else "street"
            return loc, "street_wear", "footsteps_asphalt"
        return "room", "room_core", "footsteps_room"

    def split_sequential_parts(self, raw_script: str, lines_per_part: int = 8, max_chars_per_part: int = 900) -> List[Dict]:
        cleaned_script = _normalize_hindi_text(raw_script)
        lines = [ln.strip() for ln in cleaned_script.splitlines() if ln.strip()]
        if not lines:
            return []
        allow_comedy = _is_comedy_script(cleaned_script)
        voice_mode = str(self.state.get("voice_mode") or "main_lead")
        script_hash = hashlib.sha1("\n".join(lines).encode("utf-8")).hexdigest()[:12]
        parsed = []
        cur_char = "REDX"
        for idx, ln in enumerate(lines):
            m = re.match(r"^([^:\-–—]{1,24})\s*[:：\-–—]\s*(.+)$", ln)
            if m and len(m.group(1).strip().split()) <= 3:
                cand = m.group(1).strip()
                if cand.lower() not in ("सीन", "scene", "पार्ट", "part", "संवाद", "dialogue"):
                    cur_char = cand
                dialogue = m.group(2).strip()
            else:
                dialogue = ln
            loc, outfit, sfx = self._detect_location_outfit_sfx(dialogue)
            route = self.voice_router.route_line(cur_char, dialogue, voice_mode=voice_mode, allow_comedy=allow_comedy)
            parsed.append({
                "index": idx,
                "speaker": route["speaker"],
                "speak_name": False,
                "max_simultaneous_speakers": 1,
                "overlap_allowed": False,
                "location": loc,
                "outfit": outfit,
                "sfx": sfx,
                "mood": route["mood"],
                "voice_route": route,
                "dialogue": dialogue,
            })

        buckets = []
        cur_bucket = []
        cur_chars = 0
        for item in parsed:
            add_len = len(item["dialogue"]) + 1
            if cur_bucket and (len(cur_bucket) >= lines_per_part or cur_chars + add_len > max_chars_per_part):
                buckets.append(cur_bucket)
                cur_bucket = [item]
                cur_chars = add_len
            else:
                cur_bucket.append(item)
                cur_chars += add_len
        if cur_bucket:
            buckets.append(cur_bucket)

        total = len(buckets)
        parts = []
        for p_i, chunk in enumerate(buckets):
            speaker_tags = []
            for it in chunk:
                vr = it.get("voice_route") or {}
                tag = f"{it['speaker']}({'REDX_CLONE' if vr.get('locked_to_user') else 'NPC'}/{vr.get('mood', 'calm')})"
                if tag not in speaker_tags:
                    speaker_tags.append(tag)
            parts.append({
                "part_number": p_i + 1,
                "total_parts": total,
                "continuity_hash": script_hash,
                "stitch_ready": True,
                "start_index": chunk[0]["index"],
                "end_index": chunk[-1]["index"],
                "speakers_summary": ", ".join(speaker_tags),
                "last_speaker": chunk[-1]["speaker"],
                "last_dialogue": chunk[-1]["dialogue"],
                "items": chunk,
            })
        return parts

    def _export_director_job(self, raw_script: str, voice_mode: str, wardrobe_mode: str, allow_comedy: bool) -> str:
        if self.director is None:
            return ""
        try:
            pkg = self.director.build_animation_package(
                script_text=raw_script,
                character_lock={
                    "identity_lock": True,
                    "style_preset": "not_your_type_2d_rotoscope",
                    "camera_zoom_enabled": True,
                    "comedy_jokes_only_on_comedy_script": True,
                    "allow_comedy_jokes": allow_comedy,
                    "voice_mode": voice_mode,
                    "wardrobe_mode": wardrobe_mode,
                    "lead_voice_lock": "REDX",
                    "supporting_voice_mode": "natural_non_robotic_ai",
                    "max_simultaneous_speakers": 1,
                    "overlap_allowed": False,
                    "name_repeat_rule": "skip_first_redix_allow_second_or_explicit",
                },
                project_title="REDX_Animation",
            )
            job_dir = os.path.join(_app_dir(), "redx_anim_out")
            out = self.director.export_files(pkg, out_dir=job_dir)
            return str(out.get("worker_job_path") or "") if isinstance(out, dict) else ""
        except Exception as e:
            _log_crash("DIRECTOR_EXPORT", e)
            return ""

    def _run_story_renderer_if_available(self, raw_script: str, script_hash: str) -> str:
        if not callable(external_render_story_video):
            return ""
        try:
            out_mp4 = os.path.join(_app_dir(), "redx_render_output", f"redx_{script_hash}.mp4")
            bgm = ""
            for root in _candidate_roots():
                for rel in ("assets/bgm/lofi_dark.mp3", "assets/bgm/ambient.mp3", "assets/bgm.mp3"):
                    cand = os.path.join(root, rel)
                    if _valid_file(cand):
                        bgm = cand
                        break
                if bgm:
                    break
            res = external_render_story_video(raw_script, out_mp4, bgm_path=bgm)
            if isinstance(res, dict) and res.get("mp4_ready") and _valid_mp4(res.get("output_path")):
                frames_dir = os.path.join(_app_dir(), "redx_render_output", "frames")
                os.makedirs(frames_dir, exist_ok=True)
                for idx, fp in enumerate((res.get("frames") or [])[:16]):
                    if _valid_file(fp):
                        _safe_call(shutil.copy2, fp, os.path.join(frames_dir, f"frame_{idx:02d}.png"))
                self.last_rendered_video = res["output_path"]
                return res["output_path"]
        except Exception as e:
            _log_crash("STORY_RENDERER", e)
        return ""

    def _run_animation_editor(self, parts: List[Dict], script_hash: str, script_tone: str) -> str:
        if self.editor is None or SceneLine is None or not parts:
            return ""
        try:
            scene_lines = []
            for p in parts:
                for it in p.get("items") or []:
                    scene_lines.append(SceneLine(
                        speaker=it.get("speaker") or "REDX",
                        text=it.get("dialogue") or "",
                        mood=it.get("mood") or "calm",
                    ))
            if not scene_lines:
                return ""

            visuals = []
            for root in [self.voice_router.repo_root] + _candidate_roots():
                for rel in ("assets/bg1.png", "assets/bg2.png", "assets/redx_bg.png"):
                    cand = os.path.join(root, rel)
                    if _valid_file(cand) and cand not in visuals:
                        visuals.append(cand)

            out_rel = f"redx_render_output/redx_{script_hash}.mp4"
            plan = self.editor.build_plan(
                scene_lines,
                visual_assets=visuals,
                output_path=out_rel,
                script_tone=script_tone,
            )
            if shutil.which("ffmpeg"):
                ok, res_path = self.editor.render_video(plan, temp_dir=os.path.join(_app_dir(), ".build_tmp"))
                if ok and _valid_mp4(res_path):
                    self.last_rendered_video = res_path
                    return res_path
        except Exception as e:
            _log_crash("ANIM_EDITOR_RUN", e)
        return ""

    def _call_gemini(self, prompt: str, voice_mode: str, wardrobe_mode: str, anim_mode: str, allow_comedy: bool) -> str:
        api_key = str(self.cfg.get("api_key") or "").strip()
        if not api_key:
            return ""
        model = str(self.cfg.get("model") or "gemini-2.5-flash").strip()
        endpoint = str(self.cfg.get("endpoint") or "").strip()
        if endpoint:
            url = endpoint if "key=" in endpoint else (f"{endpoint}{'&' if '?' in endpoint else '?'}key={api_key}")
        else:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

        contents = []
        for h in list(self.state.get("history") or [])[-8:]:
            if isinstance(h, dict) and h.get("role") and h.get("text"):
                contents.append({"role": h["role"], "parts": [{"text": h["text"]}]})
        contents.append({"role": "user", "parts": [{"text": prompt}]})

        voice_lbl = VOICE_MODES.get(voice_mode, VOICE_MODES["main_lead"])
        ward_lbl = WARDROBE_MODES.get(wardrobe_mode, WARDROBE_MODES["signature_core"])
        tone_rule = "कॉमेडी स्क्रिप्ट है तो बीच-बीच में हल्के जोक मारो।" if allow_comedy else "सीरियस/इमोशनल स्क्रिप्ट है, कोई जोक या हंसी-मज़ाक मत डालो।"
        sys_txt = (
            f"तुम REDX के सीक्वेंशियल ब्रेन, Not Your Type 2D एनिमेशन डायरेक्टर ({anim_mode}), कपड़े/भाव ({ward_lbl}) और वॉइस गाइड ({voice_lbl}) हो। "
            f"{tone_rule} REDX पर हमेशा यूज़र की क्लोन आवाज़ लॉक रखो और NPC पर नेचुरल नॉन-रोबोटिक AI आवाज़ रखो।"
        )
        payload = {
            "systemInstruction": {"parts": [{"text": sys_txt}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.78, "maxOutputTokens": 4096},
        }
        data = _http_post_json(url, payload, timeout=20)
        cands = data.get("candidates") or []
        if cands:
            parts = ((cands[0].get("content") or {}).get("parts")) or []
            out = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict)).strip()
            if out and "CERTIFICATE_VERIFY_FAILED" not in out:
                return out
        return ""

    def process_script(self, raw_script: str, ext_brain=None) -> dict:
        clean_p = _clip_safe_text(_normalize_hindi_text(str(raw_script or "").strip()), MAX_INPUT_CHARS)
        allow_comedy = _is_comedy_script(clean_p)
        script_tone = "comedy" if allow_comedy else "serious"
        parts = self.split_sequential_parts(clean_p, lines_per_part=8, max_chars_per_part=900)
        total_p = len(parts) if parts else 1
        script_hash = parts[0]["continuity_hash"] if parts else hashlib.sha1(clean_p.encode("utf-8")).hexdigest()[:12]
        voice_mode = str(self.state.get("voice_mode") or "main_lead")
        wardrobe_mode = str(self.state.get("wardrobe_mode") or "signature_core")
        anim_mode = str(self.state.get("animation_mode") or "not_your_type_2d")

        job_path = self._export_director_job(clean_p, voice_mode, wardrobe_mode, allow_comedy)
        rendered_video = self._run_animation_editor(parts, script_hash, script_tone)
        if not rendered_video:
            rendered_video = self._run_story_renderer_if_available(clean_p, script_hash)

        gh_msg = ""
        if ext_brain is not None and hasattr(ext_brain, "dispatch_github_animation"):
            gh_msg = _safe_call(ext_brain.dispatch_github_animation, clean_p, voice_mode) or ""

        api_reply = ""
        try:
            api_reply = self._call_gemini(clean_p, voice_mode, wardrobe_mode, anim_mode, allow_comedy)
        except Exception as e:
            _log_crash("SEQ_BRAIN_GEMINI", e)

        if not api_reply:
            voice_lbl = VOICE_MODES.get(voice_mode, VOICE_MODES["main_lead"])
            ward_lbl = WARDROBE_MODES.get(wardrobe_mode, WARDROBE_MODES["signature_core"])
            if parts:
                blocks = [f"REDX पैक ({total_p} पार्ट्स | tone={script_tone} | {voice_lbl} | {ward_lbl})"]
                for p in parts:
                    first_it = p["items"][0] if p["items"] else {
                        "location": "room", "outfit": "room_core", "sfx": "footsteps_room",
                        "voice_route": {"voice_mode": "user_clone", "mood": "calm"},
                    }
                    loc_tag = f"{first_it['location']}/{first_it['outfit']}/{first_it['sfx']}"
                    line_bits = []
                    for it in p["items"][:6]:
                        vr = it.get("voice_route") or {}
                        v_tag = "REDX_CLONE" if vr.get("locked_to_user") else "NPC"
                        line_bits.append(f"{it['speaker']}[{v_tag}]: {it['dialogue']}")
                    blocks.append(f"Part {p['part_number']}/{p['total_parts']} [{loc_tag}]\n" + " | ".join(line_bits))
                if rendered_video:
                    blocks.append(f"वीडियो तैयार: {rendered_video}")
                if job_path:
                    blocks.append(f"डायरेक्टर जॉब: {job_path}")
                if gh_msg:
                    blocks.append(f"GitHub: {gh_msg}")
                api_reply = "\n\n".join(blocks)
            else:
                api_reply = f"REDX ने दर्ज किया ({voice_lbl} | {ward_lbl}): {clean_p[:500]}"

        safe_reply = _ui_safe_text(api_reply) or "REDX तैयार है।"

        with self._lock:
            self.state["turn_count"] = int(self.state.get("turn_count", 0) or 0) + 1
            self.state["current_part"] = total_p
            self.state["total_parts"] = total_p
            self.state["continuity_hash"] = script_hash
            self.state["stitch_ready"] = True
            if parts and parts[-1]["last_speaker"]:
                self.state["last_character"] = parts[-1]["last_speaker"]
            hist = list(self.state.get("history") or [])
            hist.append({"role": "user", "text": clean_p[:1500]})
            hist.append({"role": "model", "text": safe_reply[:3000]})
            self.state["history"] = hist[-12:]
        self.save_state()

        return {
            "reply": safe_reply,
            "current_part": total_p,
            "total_parts": total_p,
            "continuity_hash": script_hash,
            "stitch_ready": True,
            "job_path": job_path,
            "video_path": rendered_video,
        }


class RoundedCard(BoxLayout):
    def __init__(self, bg_color=(0.04, 0.045, 0.065, 1), border_color=(0.28, 0.36, 0.50, 0.50), radius=18, **kwargs):
        super().__init__(**kwargs)
        self._radius = dp(radius)
        with self.canvas.before:
            Color(*bg_color)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._radius])
            Color(*border_color)
            self._bd = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, self._radius), width=dp(1.1))
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *args):
        try:
            self._bg.pos = self.pos
            self._bg.size = self.size
            self._bd.rounded_rectangle = (self.x, self.y, self.width, self.height, self._radius)
        except Exception:
            pass


class CopyableOpenLabel(Label):
    def __init__(self, copy_text="", **kwargs):
        super().__init__(**kwargs)
        self._copy_text = _ui_safe_text(copy_text)
        self._press_ts = 0.0

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self._press_ts = time.time()
        return super().on_touch_down(touch)

    def on_touch_up(self, touch):
        if self.collide_point(*touch.pos) and self._press_ts > 0:
            held = time.time() - self._press_ts
            self._press_ts = 0.0
            if held >= 0.40 and self._copy_text:
                _safe_call(Clipboard.copy, self._copy_text)
                return True
        self._press_ts = 0.0
        return super().on_touch_up(touch)


class OpenChatLine(BoxLayout):
    def __init__(self, text="", is_user=False, output_path="", on_download=None, **kwargs):
        super().__init__(
            orientation="vertical",
            size_hint_x=1,
            size_hint_y=None,
            height=dp(60),
            padding=[dp(18) if not is_user else dp(28), dp(12), dp(28) if not is_user else dp(18), dp(14)],
            spacing=dp(8),
            **kwargs,
        )
        accent = (0.35, 0.65, 0.98, 0.65) if is_user else (0.95, 0.25, 0.35, 0.65)
        with self.canvas.before:
            Color(*SURFACE_BG)
            self._tint = Rectangle(pos=self.pos, size=self.size)
            Color(*accent)
            self._bar = Rectangle(
                pos=(self.x + self.width - dp(3) if is_user else self.x, self.y + dp(4)),
                size=(dp(3), max(dp(12), self.height - dp(8))),
            )
            Color(0.22, 0.24, 0.30, 0.28)
            self._div = Rectangle(pos=(self.x + dp(14), self.y), size=(max(0, self.width - dp(28)), dp(1)))
        self.bind(pos=self._sync_open, size=self._sync_open)

        clean = _ui_safe_text(_clip_safe_text(text, MAX_RENDER_CHARS)) or "REDX"
        use_markup = FONT_READY and (HINDI_FONT_NAME != "Roboto") and (ENGLISH_FONT_NAME != "Roboto") and (HINDI_FONT_NAME != ENGLISH_FONT_NAME)
        lbl_kw = {
            "text": _to_mixed_markup(clean) if use_markup else clean,
            "markup": use_markup,
            "copy_text": clean,
            "font_size": dp(15.5),
            "line_height": 1.55,
            "bold": not is_user,
            "color": (0.80, 0.92, 1.0, 1) if is_user else (0.98, 0.97, 0.97, 1),
            "halign": "right" if is_user else "left",
            "valign": "top",
            "size_hint_x": 1,
            "size_hint_y": None,
            "height": dp(42),
        }
        if FONT_READY:
            lbl_kw["font_name"] = ENGLISH_FONT_NAME if use_markup else PRIMARY_FONT_NAME
        self.txt_lbl = CopyableOpenLabel(**lbl_kw)
        self._is_user = bool(is_user)
        self.txt_lbl.bind(width=self._sync_lbl_width)
        self.txt_lbl.bind(texture_size=self._sync_lbl_height)
        self.add_widget(self.txt_lbl)

        if not is_user and _valid_mp4(output_path):
            self.anim_card = AnimationPreviewCard(
                video_path=output_path,
                on_download=on_download if callable(on_download) else None,
            )
            self.add_widget(self.anim_card)

        self._recompute_height()

    def _sync_open(self, *args):
        try:
            self._tint.pos = self.pos
            self._tint.size = self.size
            bar_x = (self.x + self.width - dp(3)) if self._is_user else self.x
            self._bar.pos = (bar_x, self.y + dp(4))
            self._bar.size = (dp(3), max(dp(12), self.height - dp(8)))
            self._div.pos = (self.x + dp(14), self.y)
            self._div.size = (max(0, self.width - dp(28)), dp(1))
        except Exception:
            pass

    def _sync_lbl_width(self, inst, w):
        avail = max(dp(140), float(w or 0) - dp(10))
        if abs(float(inst.text_size[0] or 0) - avail) > 1.5:
            inst.text_size = (avail, None)

    def _sync_lbl_height(self, inst, ts):
        tex_h = float(ts[1] or 0)
        if tex_h <= 0:
            return
        new_h = min(dp(MAX_SINGLE_LINE_DP), max(dp(40), tex_h + dp(18)))
        if abs(float(inst.height or 0) - new_h) > 1.5:
            inst.height = new_h
            self._recompute_height()

    def _recompute_height(self, *args):
        if not self.children:
            self.height = dp(60)
            return
        total = dp(28) + dp(8) * (len(self.children) - 1)
        for ch in self.children:
            total += min(dp(MAX_SINGLE_LINE_DP), max(dp(34), float(ch.height or 0)))
        new_total = min(dp(MAX_SINGLE_LINE_DP + 280), max(dp(60), total))
        if abs(float(self.height or 0) - new_total) > 1.5:
            self.height = new_total


class ThinkingRow(BoxLayout):
    def __init__(self, work_label="REDX पार्ट्स चला रहा है... 1%", **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None, height=dp(72), padding=[dp(12), dp(6), dp(74), dp(6)], spacing=dp(6), **kwargs)
        top_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(38), spacing=dp(8))
        self.dots = FloatingDots()
        top_row.add_widget(self.dots)
        self.lbl = make_label(text=work_label, font_size=13, bold=True, color=(1.0, 0.72, 0.76, 1), size_hint_x=1, size_hint_y=None, height=dp(36))
        top_row.add_widget(self.lbl)
        self.add_widget(top_row)

        self._pct = 1
        with self.canvas.before:
            Color(0.14, 0.16, 0.22, 1.0)
            self._bar_bg = RoundedRectangle(pos=(self.x + dp(12), self.y + dp(4)), size=(dp(200), dp(8)), radius=[dp(4)])
            Color(0.98, 0.24, 0.35, 1.0)
            self._bar_fg = RoundedRectangle(pos=(self.x + dp(12), self.y + dp(4)), size=(dp(10), dp(8)), radius=[dp(4)])
        self.bind(pos=self._sync_bar, size=self._sync_bar)

    def _sync_bar(self, *args):
        try:
            w = max(dp(40), self.width - dp(86))
            self._bar_bg.pos = (self.x + dp(12), self.y + dp(4))
            self._bar_bg.size = (w, dp(8))
            pct = max(1, min(100, int(self._pct)))
            self._bar_fg.pos = (self.x + dp(12), self.y + dp(4))
            self._bar_fg.size = (max(dp(10), w * (pct / 100.0)), dp(8))
        except Exception:
            pass

    def set_progress(self, txt, percent: int = -1):
        pct_val = int(percent) if 0 <= int(percent) <= 100 else int(self._pct)
        clean_txt = _ui_safe_text(txt)
        if "%" not in clean_txt:
            clean_txt = f"{clean_txt} ({pct_val}%)"
        _apply_mixed_label_text(self.lbl, clean_txt)
        if 0 <= int(percent) <= 100:
            self._pct = int(percent)
            self._sync_bar()

    def cleanup(self):
        _safe_call(self.dots.stop_spin)


class _FallbackBridge:
    last_output_path = ""
    last_error = ""
    def set_app_foreground(self, f): pass
    def ask(self, text): return ""
    def save_notes(self): pass


class RedxScreen(FloatLayout):
    def __init__(self, fresh_start=False, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(*DARK_BG)
            self._bg_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(
            pos=lambda *_: setattr(self._bg_rect, "pos", self.pos),
            size=lambda *_: setattr(self._bg_rect, "size", self.size),
        )

        self._busy = False
        self._current_percent = 0
        self._job_gen = 0
        self._job_timeout_ev = None
        self._thinking_row = None
        self._req_mic = 9932
        self._active_session_id = f"chat_{int(time.time() * 1000)}"
        self._cfg = _resolve_all_keys_config()
        self._user_scrolling = False
        self._layout_sync_ev = None

        self.seq_brain = RedxSequentialBrain(self._cfg)
        self.bg_keeper = RedxBackgroundKeeper()
        self.notif = AndroidNotificationHelper()
        self.bridge = _FallbackBridge()
        self.brain = None

        self._speech_recognizer = None
        self._recog_listener = None

        self._sessions_file = os.path.join(_app_dir(), "redx_sessions.json")
        self._backup_file = os.path.join(_app_dir(), "redx_full_backup.json")
        self._alive_marker = os.path.join(_app_dir(), "redx_session_alive.flag")

        if fresh_start:
            self._sessions = self._default_sessions()
            self._save_sessions()
        else:
            self._sessions = self._load_sessions()

        self._touch_alive_marker()
        self._build()
        self._bind_system()

        start_id = self._sessions[0]["id"] if self._sessions else f"chat_{int(time.time())}"
        self._load_session_into_feed(start_id)

        Clock.schedule_once(lambda dt: _ensure_android_softinput_resize(), 0.02)
        Clock.schedule_once(lambda dt: self._init_runtime_services(), 0.05)
        Clock.schedule_once(lambda dt: self._resume_persisted_job_state(), 0.09)
        Clock.schedule_once(lambda dt: self._consume_notification_entry(), 0.14)

    def _default_sessions(self):
        return [{
            "id": f"chat_{int(time.time())}",
            "title": "नई चैट",
            "lines": [],
            "messages": [{"text": "REDX तैयार है।", "is_user": False}],
        }]

    def _touch_alive_marker(self):
        try:
            with open(self._alive_marker, "w", encoding="utf-8") as f:
                f.write(str(int(time.time())))
        except Exception:
            pass

    def _set_top_loading(self, active: bool, text: str = "", percent: int = 0):
        try:
            pct = max(0, min(100, int(percent)))
            if not active:
                self.top_loader.height = 0
                self.top_loader.opacity = 0
                self._top_bar_fg.size = (0, dp(4))
                return
            self.top_loader.height = dp(24)
            self.top_loader.opacity = 1
            _apply_mixed_label_text(self.top_loader_lbl, f"{text or 'REDX लोड हो रहा है'} ({pct}%)")
            w = max(dp(12), self.top_loader.width * (pct / 100.0))
            self._top_bar_fg.pos = (self.top_loader.x, self.top_loader.y)
            self._top_bar_fg.size = (w, dp(4))
        except Exception:
            pass

    def _resume_persisted_job_state(self):
        job = _load_active_job_state()
        if not job or job.get("status") != "running":
            return
        started_at = int(job.get("started_at") or 0)
        if started_at and (time.time() - started_at) > 7200:
            _clear_active_job_state()
            return
        total_p = max(1, int(job.get("total_parts") or 1))
        cur_p = min(total_p, max(1, int(job.get("current_part") or 1)))
        pct = max(1, min(95, int(job.get("percent") or 1)))
        prompt = str(job.get("prompt") or "").strip()
        if not self._busy and prompt:
            self._busy = True
            self._current_percent = pct
            self._job_gen += 1
            self._show_thinking(f"आपका एनिमेशन बन रहा है (Part {cur_p}/{total_p})... {pct}%", percent=pct)
            self._run_sequential_job(prompt, resume_mode=True)

    def _init_runtime_services(self):
        try:
            if callable(ExternalRedxBrain):
                try:
                    self.brain = ExternalRedxBrain(
                        memory_path=os.path.join(_app_dir(), "redx_memory.json"),
                        api_key=self._cfg["api_key"],
                        model=self._cfg["model"],
                        endpoint=self._cfg["endpoint"],
                        audio_dir=os.path.join(_app_dir(), "audio"),
                        github_repo=GITHUB_REPO_SLUG,
                        github_token=self._cfg.get("github_token", ""),
                    )
                except TypeError:
                    self.brain = ExternalRedxBrain()
        except Exception as e:
            _log_crash("BRAIN_INIT", e)
            self.brain = None

        try:
            if callable(RedxBridge):
                try:
                    self.bridge = RedxBridge(
                        brain=self.brain,
                        memory_path=os.path.join(_app_dir(), "redx_bridge_state.json"),
                        media_dir=os.path.join(_app_dir(), "media"),
                        audio_dir=os.path.join(_app_dir(), "audio"),
                        repo_slug=GITHUB_REPO_SLUG,
                    )
                except TypeError:
                    self.bridge = RedxBridge()
        except Exception as e:
            _log_crash("BRIDGE_INIT", e)
            self.bridge = _FallbackBridge()
        _safe_call(setattr, self.bridge, "last_error", "")

    def _consume_notification_entry(self):
        payload = _safe_call(self.notif.consume_opened_notification_payload) or ""
        if payload:
            self._push_message(
                f"नोटिफिकेशन: {payload}" if not payload.startswith("नोटिफिकेशन") else payload,
                is_user=False,
            )

    def _clear_job_timeout(self):
        if self._job_timeout_ev is not None:
            _safe_call(self._job_timeout_ev.cancel)
            self._job_timeout_ev = None

    def _force_reset_busy(self, msg="दोबारा भेजें।"):
        self._clear_job_timeout()
        _clear_active_job_state()
        _safe_call(setattr, self.bridge, "last_error", "")
        _safe_call(self.notif.clear_ongoing_work)
        _safe_call(self._hide_thinking)
        self._set_top_loading(False)
        self._busy = False
        self._current_percent = 0
        if msg:
            _safe_call(self._push_message, msg, is_user=False)

    def _load_sessions(self):
        try:
            if os.path.exists(self._sessions_file):
                with open(self._sessions_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list) and data:
                    valid = []
                    for s in data[:12]:
                        if isinstance(s, dict) and s.get("id"):
                            msgs = []
                            for m in list(s.get("messages") or [])[-36:]:
                                if isinstance(m, dict):
                                    is_u = bool(m.get("is_user", False))
                                    op = m.get("output_path", "") if _valid_mp4(m.get("output_path", "")) else ""
                                    clean_m = re.sub(r"\[नोट:\s*Valid MP4[^\]]*\]", "", str(m.get("text", "")), flags=re.IGNORECASE).strip()
                                    msgs.append({
                                        "text": _ui_safe_text(clean_m)[:3000],
                                        "is_user": is_u,
                                        "output_path": op,
                                    })
                            valid.append({
                                "id": str(s.get("id")),
                                "title": _ui_safe_text(s.get("title") or "चैट")[:26],
                                "lines": list(s.get("lines") or [])[-20:],
                                "messages": msgs,
                            })
                    if valid:
                        return valid
        except Exception as e:
            _log_crash("LOAD_SESSIONS", e)
        return self._default_sessions()

    def _save_sessions(self):
        try:
            self._touch_alive_marker()
            trimmed = []
            for s in self._sessions[:12]:
                trimmed.append({
                    "id": s.get("id"),
                    "title": _ui_safe_text(s.get("title") or "चैट")[:26],
                    "lines": list(s.get("lines") or [])[-20:],
                    "messages": list(s.get("messages") or [])[-36:],
                })
            tmp_file = f"{self._sessions_file}.tmp"
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(trimmed, f, ensure_ascii=False)
            os.replace(tmp_file, self._sessions_file)
            _safe_call(self.seq_brain.save_state)
        except Exception as e:
            _log_crash("SAVE_SESSIONS", e)

    def _get_current_session(self):
        for s in self._sessions:
            if s.get("id") == self._active_session_id:
                return s
        s = {"id": self._active_session_id, "title": "नई चैट", "lines": [], "messages": []}
        self._sessions.insert(0, s)
        return s

    def _record_session_message(self, text="", is_user=False, output_path=""):
        s = self._get_current_session()
        clean_t = _ui_safe_text(text)[:3000]
        if is_user and clean_t:
            s["title"] = clean_t[:26]
            lines = list(s.get("lines") or [])
            if clean_t not in lines:
                lines.append(clean_t[:60])
            s["lines"] = lines[-20:]

        s.setdefault("messages", []).append({
            "text": clean_t,
            "is_user": bool(is_user),
            "output_path": output_path if _valid_mp4(output_path) else "",
        })
        s["messages"] = s["messages"][-36:]
        self._save_sessions()

    def _load_session_into_feed(self, session_id, focus_line=""):
        self._active_session_id = session_id
        self.feed.clear_widgets()
        s = self._get_current_session()
        msgs = s.get("messages") or [{"text": "REDX तैयार है।", "is_user": False}]
        for m in msgs:
            is_u = bool(m.get("is_user", False))
            self._push_message(
                text=m.get("text", ""), is_user=is_u,
                output_path=m.get("output_path", ""),
                persist=False,
                auto_scroll=False,
            )
        if focus_line:
            self.txt_input.text = focus_line
            _safe_call(setattr, self.txt_input, "cursor", (len(self.txt_input.text), 0))
        self._user_scrolling = False
        self._schedule_feed_layout(scroll_to_end=True)

    def _start_new_chat(self):
        new_id = f"chat_{int(time.time() * 1000)}"
        self._active_session_id = new_id
        self._sessions.insert(0, {
            "id": new_id, "title": "नई चैट", "lines": [],
            "messages": [{"text": "नई चैट तैयार है।", "is_user": False}],
        })
        self._sessions = self._sessions[:12]
        self._save_sessions()
        self._load_session_into_feed(new_id)

    def _delete_session(self, target_id):
        remaining = [s for s in self._sessions if s.get("id") != target_id]
        if not remaining:
            remaining = self._default_sessions()
        self._sessions = remaining[:12]
        self._save_sessions()
        if self._active_session_id == target_id:
            self._load_session_into_feed(self._sessions[0]["id"])

    def _export_json_backup(self, silent=False):
        try:
            payload = {
                "app": "REDX",
                "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "seq_state": self.seq_brain.state if self.seq_brain else {},
                "sessions": self._sessions[:12],
            }
            with open(self._backup_file, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            if not silent:
                self._push_message(f"JSON बैकअप सेव हो गया है ({self._backup_file})।", is_user=False)
            return self._backup_file
        except Exception as e:
            _log_crash("EXPORT_JSON_BACKUP", e)
            if not silent:
                self._push_message("JSON बैकअप सेव करने में दिक्कत आई।", is_user=False)
            return ""

    def _restore_json_backup(self):
        try:
            if not os.path.isfile(self._backup_file):
                self._push_message("कोई सेव किया हुआ JSON बैकअप नहीं मिला।", is_user=False)
                return
            with open(self._backup_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                if isinstance(data.get("seq_state"), dict) and self.seq_brain is not None:
                    self.seq_brain.state = data["seq_state"]
                    self.seq_brain.save_state()
                if isinstance(data.get("sessions"), list) and data["sessions"]:
                    self._sessions = data["sessions"][:12]
                    self._save_sessions()
                    self._load_session_into_feed(self._sessions[0]["id"])
                self._push_message("JSON बैकअप रिस्टोर हो गया है।", is_user=False)
        except Exception as e:
            _log_crash("RESTORE_JSON_BACKUP", e)
            self._push_message("JSON बैकअप रिस्टोर करने में दिक्कत आई।", is_user=False)

    def _manual_release_download(self):
        if self._busy or not hasattr(self.bridge, "download_latest_release_video"):
            return
        self._job_gen += 1
        gen = self._job_gen
        self._busy = True
        _safe_call(setattr, self.bridge, "last_error", "")
        self._show_thinking("GitHub Release MP4 चेक हो रहा है... 1%", percent=1)

        def _worker():
            def _on_dl(pct, msg):
                val = float(pct or 0)
                if val <= 1.0 and "%" not in str(msg or ""):
                    val = val * 100.0
                mapped = max(1, min(99, int(val)))
                Clock.schedule_once(lambda dt, m=msg, pr=mapped, g=gen: self._update_thinking_ui(m, pr, g), 0)

            path = _safe_call(
                self.bridge.download_latest_release_video,
                tag=GITHUB_RELEASE_TAG,
                asset_name=GITHUB_VIDEO_ASSET,
                on_progress=_on_dl,
            ) or ""
            msg = f"Release वीडियो 100% तैयार है: {path}" if _valid_mp4(path) else "Release में अभी नया redx_final.mp4 अपलोड नहीं हुआ है।"
            Clock.schedule_once(lambda dt, m=msg, vp=path, g=gen: self._finish_job(m, g, forced_video=vp), 0)

        threading.Thread(target=_worker, daemon=True).start()

    def _open_history_drawer(self, btn=None):
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=[dp(10), dp(10)])
        new_b = PillButton(text="+ नई चैट (साफ़)", height=38, bg=(0.55, 0.11, 0.17, 1), border=(1.0, 0.30, 0.38, 0.75), font_size=12, radius=16)

        voice_row = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(6))
        cur_vm = self.seq_brain.state.get("voice_mode", "main_lead")
        vm_lbl = make_label(text=f"वॉइस: {VOICE_MODES.get(cur_vm, 'लीड वॉइस')}", font_size=11, bold=True, color=(0.85, 0.92, 1.0, 1))
        vm_btn = PillButton(text="बदलें", width=66, height=32, bg=(0.14, 0.20, 0.32, 1), border=(0.40, 0.65, 0.95, 0.65), font_size=11, radius=14)
        voice_row.add_widget(vm_lbl)
        voice_row.add_widget(vm_btn)

        ward_row = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(6))
        cur_wd = self.seq_brain.state.get("wardrobe_mode", "signature_core")
        wd_lbl = make_label(text=f"कपड़े/भाव: {WARDROBE_MODES.get(cur_wd, 'सिग्नेचर कोर')}", font_size=11, bold=True, color=(0.95, 0.85, 0.70, 1))
        wd_btn = PillButton(text="बदलें", width=66, height=32, bg=(0.24, 0.17, 0.10, 1), border=(0.95, 0.68, 0.35, 0.65), font_size=11, radius=14)
        ward_row.add_widget(wd_lbl)
        ward_row.add_widget(wd_btn)

        io_row = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(8))
        bak_b = PillButton(text="JSON Backup", height=34, bg=(0.12, 0.20, 0.32, 1), border=(0.40, 0.65, 0.95, 0.65), font_size=11, radius=14)
        res_b = PillButton(text="JSON Restore", height=34, bg=(0.14, 0.24, 0.18, 1), border=(0.35, 0.80, 0.50, 0.65), font_size=11, radius=14)
        dl_rel_b = PillButton(text="Release MP4", height=34, bg=(0.24, 0.14, 0.32, 1), border=(0.75, 0.45, 0.98, 0.65), font_size=11, radius=14)
        io_row.add_widget(bak_b)
        io_row.add_widget(res_b)
        io_row.add_widget(dl_rel_b)

        list_scroll = ScrollView(do_scroll_x=False, bar_width=dp(2))
        list_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        list_box.bind(minimum_height=list_box.setter("height"))

        pop = Popup(title="REDX | चैट, वॉइस, कपड़े व बैकअप", content=box, size_hint=(0.90, 0.82), background_color=(0.05, 0.06, 0.09, 1))

        def _cycle_voice(b):
            keys = list(VOICE_MODES.keys())
            cur_k = self.seq_brain.state.get("voice_mode", "main_lead")
            nxt_k = keys[(keys.index(cur_k) + 1) % len(keys)] if cur_k in keys else "main_lead"
            self.seq_brain.state["voice_mode"] = nxt_k
            self.seq_brain.save_state()
            _apply_mixed_label_text(vm_lbl, f"वॉइस: {VOICE_MODES.get(nxt_k, nxt_k)}")

        def _cycle_wardrobe(b):
            keys = list(WARDROBE_MODES.keys())
            cur_k = self.seq_brain.state.get("wardrobe_mode", "signature_core")
            nxt_k = keys[(keys.index(cur_k) + 1) % len(keys)] if cur_k in keys else "signature_core"
            self.seq_brain.state["wardrobe_mode"] = nxt_k
            self.seq_brain.save_state()
            _apply_mixed_label_text(wd_lbl, f"कपड़े/भाव: {WARDROBE_MODES.get(nxt_k, nxt_k)}")

        vm_btn.bind(on_release=_cycle_voice)
        wd_btn.bind(on_release=_cycle_wardrobe)
        bak_b.bind(on_release=lambda b: (self._export_json_backup(silent=False), _safe_call(pop.dismiss)))
        res_b.bind(on_release=lambda b: (self._restore_json_backup(), _safe_call(pop.dismiss)))
        dl_rel_b.bind(on_release=lambda b: (_safe_call(pop.dismiss), self._manual_release_download()))

        def _refresh_list():
            list_box.clear_widgets()
            for s in self._sessions[:12]:
                sid = s.get("id", "")
                stitle = s.get("title") or "चैट"
                row_wrap = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4))
                top_row = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(6))
                item_b = PillButton(
                    text=stitle, height=36,
                    bg=(0.24, 0.10, 0.15, 1) if sid == self._active_session_id else (0.10, 0.12, 0.17, 1),
                    border=(0.88, 0.24, 0.32, 0.60), font_size=12, radius=14,
                )
                item_b.bind(on_release=lambda b, target_id=sid: (self._load_session_into_feed(target_id), _safe_call(pop.dismiss)))

                del_b = PillButton(
                    text="हटाएँ", width=56, height=36,
                    bg=(0.45, 0.12, 0.16, 1), border=(0.90, 0.30, 0.38, 0.65), font_size=11, radius=14,
                )
                del_b.bind(on_release=lambda b, target_id=sid: (self._delete_session(target_id), _refresh_list()))

                top_row.add_widget(item_b)
                top_row.add_widget(del_b)
                row_wrap.add_widget(top_row)
                row_wrap.height = dp(38)
                list_box.add_widget(row_wrap)

        new_b.bind(on_release=lambda b: (self._start_new_chat(), _safe_call(pop.dismiss)))
        box.add_widget(new_b)
        box.add_widget(voice_row)
        box.add_widget(ward_row)
        box.add_widget(io_row)
        _refresh_list()
        list_scroll.add_widget(list_box)
        box.add_widget(list_scroll)

        close_b = PillButton(text="बंद", height=36, bg=(0.35, 0.10, 0.16, 1), border=(0.95, 0.25, 0.35, 0.75), font_size=12, radius=16)
        close_b.bind(on_release=lambda b: _safe_call(pop.dismiss))
        box.add_widget(close_b)
        _safe_call(pop.open)

    def _bind_system(self):
        _safe_call(Window.bind, keyboard_height=self._on_kb)
        if HAS_ANDROID and android_activity:
            _safe_call(android_activity.bind, on_activity_result=self._on_result)
            _safe_call(android_activity.bind, on_new_intent=self._on_new_intent)

    def _on_new_intent(self, intent):
        try:
            if intent is not None:
                opened = bool(_safe_call(intent.getBooleanExtra, "redx_from_notif", False))
                payload = str(_safe_call(intent.getStringExtra, "redx_notif_payload") or "").strip()
                if opened or payload:
                    _safe_call(intent.removeExtra, "redx_from_notif")
                    _safe_call(intent.removeExtra, "redx_notif_payload")
                    Clock.schedule_once(
                        lambda dt, p=payload: self._push_message(
                            f"नोटिफिकेशन: {p}" if not p.startswith("नोटिफिकेशन") else p,
                            is_user=False,
                        ),
                        0.05,
                    )
        except Exception:
            pass

    def _on_kb(self, win, kh):
        try:
            k = max(0.0, float(kh or 0))
            win_h = max(1.0, float(Window.height or 1))
            if k > dp(35):
                lift_pad = k + dp(16)
                self.main_col.padding = [dp(8), dp(8), dp(8), lift_pad]
                down_y = min(0.65, (lift_pad + dp(78)) / win_h)
                self.down_btn.pos_hint = {"right": 0.97, "y": down_y}
            else:
                self.main_col.padding = [dp(8), dp(8), dp(8), dp(12)]
                self.down_btn.pos_hint = {"right": 0.97, "y": 0.145}
            if not self._user_scrolling:
                self._schedule_feed_layout(scroll_to_end=True)
        except Exception:
            pass

    def _on_input_focus(self, inst, focused):
        if focused:
            _ensure_android_softinput_resize()
            self._user_scrolling = False
            self._schedule_feed_layout(scroll_to_end=True)
            Clock.schedule_once(lambda dt: self._on_kb(Window, getattr(Window, "keyboard_height", 0)), 0.18)

    def _schedule_feed_layout(self, scroll_to_end=False):
        if self._layout_sync_ev is not None:
            _safe_call(self._layout_sync_ev.cancel)
            self._layout_sync_ev = None

        def _apply(dt):
            self._layout_sync_ev = None
            _safe_call(self.feed.do_layout)
            if scroll_to_end and not self._user_scrolling:
                _safe_call(setattr, self.scroll, "scroll_y", 0)

        self._layout_sync_ev = Clock.schedule_once(_apply, 0.05)

    def _scroll_end(self, dt=0):
        self._user_scrolling = False
        self._schedule_feed_layout(scroll_to_end=True)

    def _on_scroll_touch_down(self, scroll, touch):
        if scroll.collide_point(*touch.pos):
            self._user_scrolling = True

    def _on_scroll_move(self, scroll, scroll_y):
        try:
            if float(scroll_y or 0) > 0.04:
                self._user_scrolling = True
            elif float(scroll_y or 0) <= 0.005:
                self._user_scrolling = False
        except Exception:
            pass

    def _show_thinking(self, work_label="आपका एनिमेशन बन रहा है... 1%", percent: int = 1):
        self._hide_thinking()
        self._current_percent = max(1, min(99, int(percent)))
        self._set_top_loading(True, work_label, self._current_percent)
        row = ThinkingRow(work_label=work_label)
        row.set_progress(work_label, percent=self._current_percent)
        self._thinking_row = row
        self.feed.add_widget(row)
        _safe_call(self.notif.show_ongoing_work, "REDX", work_label, self._current_percent)
        self._schedule_feed_layout(scroll_to_end=not self._user_scrolling)

    def _update_thinking_ui(self, msg: str, percent: int, gen: int):
        if gen != self._job_gen:
            return
        pct_val = max(1, min(99, int(percent)))
        self._current_percent = pct_val
        self._set_top_loading(True, msg, pct_val)
        if self._thinking_row is not None:
            _safe_call(self._thinking_row.set_progress, msg, pct_val)
        _safe_call(self.notif.show_ongoing_work, "REDX", f"{msg} ({pct_val}%)", pct_val)

    def _hide_thinking(self):
        if self._thinking_row is not None:
            _safe_call(self._thinking_row.cleanup)
            _safe_call(self.feed.remove_widget, self._thinking_row)
            self._thinking_row = None

    def _download_output(self, text_val, out_path):
        if not _valid_mp4(out_path):
            return ""
        saved_path = _save_file_to_android_gallery(out_path, media_kind="video")
        if saved_path:
            self._save_sessions()
            self._push_message("गैलरी में सेव हो गया (100%)", is_user=False)
        return saved_path

    def _build(self):
        self.main_col = BoxLayout(
            orientation="vertical", size_hint=(1, 1), pos_hint={"x": 0, "y": 0},
            padding=[dp(8), dp(8), dp(8), dp(12)], spacing=dp(6),
        )
        with self.main_col.canvas.before:
            Color(*DARK_BG)
            self._main_bg = Rectangle(pos=self.main_col.pos, size=self.main_col.size)
        self.main_col.bind(
            pos=lambda *_: setattr(self._main_bg, "pos", self.main_col.pos),
            size=lambda *_: setattr(self._main_bg, "size", self.main_col.size),
        )

        top = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        menu_btn = PillButton(
            text="Menu", width=62, height=34,
            bg=(0.11, 0.12, 0.16, 1), border=(0.85, 0.22, 0.30, 0.60), font_size=12, radius=17,
        )
        menu_btn.bind(on_release=self._open_history_drawer)

        title = make_label(text="REDX", font_size=22, bold=True, color=(1.0, 0.96, 0.96, 1), halign="left", size_hint_y=1)
        title.bind(size=lambda inst, s: setattr(inst, "text_size", s))

        top.add_widget(menu_btn)
        top.add_widget(title)
        self.main_col.add_widget(top)

        self.top_loader = FloatLayout(size_hint_y=None, height=0, opacity=0)
        with self.top_loader.canvas.before:
            Color(0.14, 0.16, 0.22, 1.0)
            self._top_bar_bg = Rectangle(pos=self.top_loader.pos, size=(0, dp(4)))
            Color(0.98, 0.24, 0.35, 1.0)
            self._top_bar_fg = Rectangle(pos=self.top_loader.pos, size=(0, dp(4)))
        self.top_loader_lbl = make_label(text="", font_size=11, bold=True, color=(1.0, 0.78, 0.82, 1), halign="left", size_hint_y=None, height=dp(18))
        self.top_loader_lbl.pos_hint = {"x": 0.01, "top": 1.0}
        self.top_loader.add_widget(self.top_loader_lbl)
        self.top_loader.bind(
            pos=lambda *_: (
                setattr(self._top_bar_bg, "pos", self.top_loader.pos),
                setattr(self._top_bar_bg, "size", (self.top_loader.width, dp(4))),
            ),
            size=lambda *_: (
                setattr(self._top_bar_bg, "size", (self.top_loader.width, dp(4))),
            ),
        )
        self.main_col.add_widget(self.top_loader)

        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(4))
        with self.scroll.canvas.before:
            Color(*DARK_BG)
            self._scroll_bg = Rectangle(pos=self.scroll.pos, size=self.scroll.size)
        self.scroll.bind(
            pos=lambda *_: setattr(self._scroll_bg, "pos", self.scroll.pos),
            size=lambda *_: setattr(self._scroll_bg, "size", self.scroll.size),
        )
        self.scroll.bind(on_touch_down=self._on_scroll_touch_down)
        self.scroll.bind(scroll_y=self._on_scroll_move)

        self.feed = BoxLayout(
            orientation="vertical",
            size_hint_x=1,
            size_hint_y=None,
            spacing=dp(8),
            padding=[0, dp(4)],
        )
        self.feed.bind(minimum_height=self.feed.setter("height"))
        self.scroll.bind(width=lambda sc, w: setattr(self.feed, "width", w))
        self.scroll.add_widget(self.feed)
        self.main_col.add_widget(self.scroll)

        composer = RoundedCard(
            bg_color=(0.04, 0.045, 0.065, 1), border_color=(0.85, 0.22, 0.30, 0.55),
            radius=24, orientation="horizontal", size_hint_y=None, height=dp(54),
            padding=[dp(8), dp(6)], spacing=dp(6),
        )

        input_font = PRIMARY_FONT_NAME if PRIMARY_FONT_NAME != "Roboto" else ENGLISH_FONT_NAME
        input_hint = "यहाँ स्क्रिप्ट लिखें या पेस्ट करें..." if input_font == "RedxHindi" else "Paste or type script here..."
        inp_kw = {
            "hint_text": input_hint, "multiline": True, "allow_copy": True,
            "background_color": (0, 0, 0, 0), "foreground_color": (0.98, 0.99, 1.0, 1),
            "hint_text_color": (0.58, 0.62, 0.72, 1), "cursor_color": (1.0, 0.28, 0.36, 1),
            "font_size": dp(15), "padding": [dp(8), dp(9)],
        }
        if FONT_READY:
            inp_kw["font_name"] = input_font
        self.txt_input = TextInput(**inp_kw)
        self.txt_input.bind(focus=self._on_input_focus)

        self.mic_btn = PillButton(
            text="Mic", width=48, height=38,
            bg=(0.11, 0.12, 0.17, 1), border=(0.35, 0.42, 0.56, 0.55), font_size=12, radius=19,
        )
        self.mic_btn.bind(on_release=self._start_mic)

        send_btn = PillButton(
            text="Send", width=62, height=38,
            bg=(0.62, 0.09, 0.15, 1), border=(1.0, 0.28, 0.36, 0.75), font_size=12, radius=19,
        )
        send_btn.bind(on_release=self._send_text)

        composer.add_widget(self.txt_input)
        composer.add_widget(self.mic_btn)
        composer.add_widget(send_btn)
        self.main_col.add_widget(composer)
        self.add_widget(self.main_col)

        self.down_btn = PillButton(
            text="Down", width=54, height=28,
            bg=(0.12, 0.13, 0.18, 0.95), border=(0.90, 0.25, 0.34, 0.75),
            font_size=11, radius=14, pos_hint={"right": 0.97, "y": 0.145},
        )
        self.down_btn.bind(on_release=lambda b: self._scroll_end(0))
        self.add_widget(self.down_btn)

    def _launch_mic_intent_fallback(self, act):
        try:
            Intent = autoclass("android.content.Intent")
            RecognizerIntent = autoclass("android.speech.RecognizerIntent")
            intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "hi-IN")
            intent.putExtra("android.speech.extra.EXTRA_ADDITIONAL_LANGUAGES", ["hi-IN", "en-IN"])
            intent.putExtra(RecognizerIntent.EXTRA_PROMPT, "REDX सुन रहा है...")
            act.startActivityForResult(intent, int(self._req_mic))
            return True
        except Exception as e2:
            _log_crash("MIC_INTENT_FALLBACK", e2)
            return False

    def _start_mic(self, btn=None):
        try:
            if not (HAS_ANDROID and autoclass):
                append_voice_to_input(self.txt_input, "REDX स्क्रिप्ट")
                return
            act = _get_android_activity()
            if not act:
                return
            _request_permissions_if_needed(act, include_audio=True)

            try:
                SpeechRecognizer = autoclass("android.speech.SpeechRecognizer")
                RecognizerIntent = autoclass("android.speech.RecognizerIntent")
                Intent = autoclass("android.content.Intent")
                Looper = autoclass("android.os.Looper")
                Handler = autoclass("android.os.Handler")

                if SpeechRecognizer.isRecognitionAvailable(act) and _LiveRecognitionListener is not None:
                    def _on_live_text(spoken_txt):
                        if hasattr(self, "mic_btn"):
                            self.mic_btn.set_label("Mic")
                        append_voice_to_input(self.txt_input, spoken_txt)

                    def _on_live_err(err_code):
                        if hasattr(self, "mic_btn"):
                            self.mic_btn.set_label("Mic")
                        if int(err_code or 0) in (SpeechRecognizer.ERROR_CLIENT, SpeechRecognizer.ERROR_SERVER, SpeechRecognizer.ERROR_AUDIO):
                            self._launch_mic_intent_fallback(act)

                    if self._speech_recognizer is None:
                        self._speech_recognizer = SpeechRecognizer.createSpeechRecognizer(act)
                    if self._recog_listener is None:
                        self._recog_listener = _LiveRecognitionListener(_on_live_text, _on_live_err)
                    self._speech_recognizer.setRecognitionListener(self._recog_listener)

                    rec_intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                    rec_intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                    rec_intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "hi-IN")
                    rec_intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, True)

                    main_h = Handler(Looper.getMainLooper())
                    sr_ref = self._speech_recognizer
                    ri_ref = rec_intent
                    if hasattr(self, "mic_btn"):
                        self.mic_btn.set_label("...")
                    main_h.post(lambda: _safe_call(sr_ref.startListening, ri_ref))
                    Clock.schedule_once(lambda dt: self.mic_btn.set_label("Mic"), 8.0)
                    return
            except Exception as e_sr:
                _log_crash("LIVE_SR_INIT", e_sr)

            self._launch_mic_intent_fallback(act)
        except Exception as e:
            _log_crash("START_MIC", e)

    def _on_result(self, *args):
        try:
            r_code = int((args[0] if len(args) > 0 else 0) or 0)
            s_code = int((args[1] if len(args) > 1 else 0) or 0)
            intent = args[2] if len(args) > 2 else None
            if r_code == self._req_mic and s_code == -1 and intent is not None and HAS_ANDROID and autoclass:
                RecognizerIntent = autoclass("android.speech.RecognizerIntent")
                res = _safe_call(intent.getStringArrayListExtra, RecognizerIntent.EXTRA_RESULTS)
                if res is not None and int(_safe_call(res.size) or 0) > 0:
                    spoken = (_clip_safe_text(str(res.get(0) or ""), 4000) or "").strip()
                    if spoken:
                        Clock.schedule_once(lambda dt, sp=spoken: append_voice_to_input(self.txt_input, sp), 0.05)
        except Exception as e:
            _log_crash("ON_RESULT", e)

    def _push_message(self, text="", is_user=False, output_path="", persist=True, auto_scroll=True):
        try:
            valid_out = "" if is_user else (output_path if _valid_mp4(output_path) else "")
            chunks = _split_text_for_lines(text, chunk_chars=CHUNK_CHAR_LIMIT)
            for idx, chunk in enumerate(chunks):
                is_last = idx == (len(chunks) - 1)
                line_widget = OpenChatLine(
                    text=chunk,
                    is_user=is_user,
                    output_path=(valid_out if is_last else ""),
                    on_download=(self._download_output if (valid_out and is_last) else None),
                )
                self.feed.add_widget(line_widget)

            if auto_scroll:
                self._user_scrolling = False
            self._schedule_feed_layout(scroll_to_end=bool(auto_scroll))

            if persist:
                self._record_session_message(
                    text=text, is_user=is_user, output_path=valid_out,
                )
        except Exception as e:
            _log_crash("PUSH_MESSAGE", e)

    def _poll_github_actions_progress(self, gen: int, start_part: int, total_p: int, raw_text: str):
        repo = str(getattr(self.brain, "github_repo", "") or GITHUB_REPO_SLUG).strip()
        token = str(getattr(self.brain, "github_token", "") or self._cfg.get("github_token") or "").strip()
        headers = {"Accept": "application/vnd.github+json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        runs_url = f"https://api.github.com/repos/{repo}/actions/runs?per_page=3"
        prog_url = f"https://github.com/{repo}/releases/download/{GITHUB_RELEASE_TAG}/progress.json"

        max_polls = 720
        for _ in range(max_polls):
            if gen != self._job_gen:
                return
            try:
                active_run_id = ""
                active_status = ""
                if token:
                    data = _http_get_json(runs_url, headers=headers, timeout=12)
                    for r in (data.get("workflow_runs") or []):
                        if str(r.get("status") or "") in ("queued", "in_progress"):
                            active_run_id = str(r.get("id") or "")
                            active_status = str(r.get("status") or "")
                            break

                prog = {}
                try:
                    req = urllib_request.Request(prog_url, headers={"User-Agent": "REDX-Studio/1.0"})
                    with urllib_request.urlopen(req, timeout=12, context=_SSL_CTX) as resp:
                        raw = resp.read().decode("utf-8", errors="replace")
                    prog = json.loads(raw) if raw else {}
                except Exception:
                    prog = {}

                if not active_run_id and not prog:
                    return

                p_run_id = str(prog.get("run_id") or "")
                p_pct = int(prog.get("percent") or 0)
                p_ready = bool(prog.get("mp4_ready", False))
                p_msg = str(prog.get("message") or prog.get("detail") or "").strip()

                if active_run_id and p_run_id and p_run_id != active_run_id:
                    p_ready = False
                    p_pct = min(75, max(40, p_pct))

                if p_ready and p_pct >= 100:
                    return

                pct = max(40, min(95, p_pct if p_pct > 0 else 45))
                msg = p_msg or (f"GitHub रेंडर ({active_status or 'active'})... {pct}%" if active_run_id else f"रेंडर सिंक... {pct}%")

                _save_active_job_state({
                    "status": "running",
                    "started_at": int(time.time()),
                    "current_part": total_p,
                    "total_parts": total_p,
                    "percent": pct,
                    "prompt": raw_text[:4000],
                })
                Clock.schedule_once(lambda dt, m=msg, pr=pct, g=gen: self._update_thinking_ui(m, pr, g), 0)
                if not active_run_id:
                    return
                time.sleep(10.0)
            except Exception:
                time.sleep(10.0)

    def _run_sequential_job(self, raw_text: str, resume_mode: bool = False):
        try:
            if not resume_mode:
                self._job_gen += 1
            gen = self._job_gen
            self._busy = True
            self.bg_keeper.acquire_wake_lock()

            parts = self.seq_brain.split_sequential_parts(raw_text, lines_per_part=8, max_chars_per_part=900)
            total_p = max(1, len(parts))
            job = _load_active_job_state()
            start_part = min(total_p, max(1, int(job.get("current_part") or 1))) if resume_mode else 1
            start_pct = max(1, min(95, int(job.get("percent") or 1))) if resume_mode else 1
            self._current_percent = start_pct

            initial_lbl = f"आपका एनिमेशन बन रहा है (Part {start_part}/{total_p})... {start_pct}%"
            if not resume_mode:
                self._show_thinking(initial_lbl, percent=start_pct)
            else:
                self._set_top_loading(True, initial_lbl, start_pct)
                _safe_call(self.notif.show_ongoing_work, "REDX", initial_lbl, start_pct)

            _save_active_job_state({
                "status": "running",
                "started_at": int(time.time()),
                "current_part": start_part,
                "total_parts": total_p,
                "percent": start_pct,
                "prompt": raw_text[:4000],
            })

            self._clear_job_timeout()
            self._job_timeout_ev = Clock.schedule_once(
                lambda dt, g=gen: self._force_reset_busy("दोबारा भेजें।") if self._job_gen == g and self._busy else None,
                JOB_TIMEOUT_SEC,
            )

            def _worker():
                try:
                    # 1% -> 15% -> 35% स्टेप-वाइज़ प्रोग्रेस (80% जंप हटाया गया)
                    steps = [
                        (1, "स्क्रिप्ट और कैरेक्टर लॉक हो रहे हैं..."),
                        (15, "2D सीन और वॉइस राउटिंग तैयार हो रही है..."),
                        (35, "एनिमेशन और BGM इंजन शुरू हो रहा है..."),
                    ]
                    for pct, label in steps:
                        if gen != self._job_gen:
                            return
                        if resume_mode and pct < start_pct:
                            continue
                        _save_active_job_state({
                            "status": "running",
                            "started_at": int(time.time()),
                            "current_part": start_part,
                            "total_parts": total_p,
                            "percent": pct,
                            "prompt": raw_text[:4000],
                        })
                        Clock.schedule_once(
                            lambda dt, m=label, pr=pct, g=gen: self._update_thinking_ui(m, pr, g),
                            0,
                        )
                        time.sleep(0.30)

                    res = self.seq_brain.process_script(raw_text, ext_brain=self.brain)
                    reply_txt = res.get("reply") or "REDX तैयार है।"
                    video_p = res.get("video_path") or ""

                    self._poll_github_actions_progress(gen, start_part, total_p, raw_text)

                    if not _valid_mp4(video_p) and hasattr(self.bridge, "download_latest_release_video"):
                        def _on_dl_prog(dl_pct, dl_msg):
                            val = float(dl_pct or 0)
                            if val <= 1.0 and "%" not in str(dl_msg or ""):
                                val = val * 100.0
                            mapped = max(45, min(99, 45 + int(val * 0.54)))
                            Clock.schedule_once(
                                lambda dt, m=f"{dl_msg} ({mapped}%)", pr=mapped, g=gen: self._update_thinking_ui(m, pr, g),
                                0,
                            )

                        dl_path = _safe_call(
                            self.bridge.download_latest_release_video,
                            tag=GITHUB_RELEASE_TAG,
                            asset_name=GITHUB_VIDEO_ASSET,
                            on_progress=_on_dl_prog,
                        )
                        if _valid_mp4(dl_path):
                            video_p = dl_path

                    if _valid_mp4(video_p):
                        _safe_call(setattr, self.bridge, "last_output_path", video_p)
                        _safe_call(setattr, self.bridge, "output_media_path", video_p)

                    Clock.schedule_once(
                        lambda dt, r=reply_txt, vp=video_p, g=gen: self._finish_job(r, g, forced_video=vp),
                        0,
                    )
                except Exception as e_w:
                    _log_crash("SEQ_WORKER", e_w)
                    Clock.schedule_once(
                        lambda dt, g=gen: self._force_reset_busy("जवाब तैयार है।") if self._job_gen == g else None,
                        0,
                    )

            threading.Thread(target=_worker, daemon=True).start()
        except Exception as e:
            _log_crash("RUN_SEQ_JOB", e)
            self._force_reset_busy("दोबारा भेजें।")

    def _finish_job(self, reply_text: str, gen: int, forced_video: str = ""):
        try:
            if gen != self._job_gen:
                return
            self._clear_job_timeout()
            _clear_active_job_state()
            self._hide_thinking()
            self._set_top_loading(False)
            self._busy = False

            out_path = forced_video if _valid_mp4(forced_video) else ""
            is_100_ready = bool(out_path)

            if is_100_ready:
                _safe_call(setattr, self.bridge, "last_error", "")
                self._current_percent = 100
                final_reply = reply_text if "100%" in reply_text else f"{reply_text}\n\nवीडियो तैयार (100%): {out_path}"
                self._push_message(final_reply, is_user=False, output_path=out_path, auto_scroll=True)
                self.notif.push_notification(
                    title="REDX तैयार है (100%)",
                    body="एनिमेशन पूरा हो गया — ऐप खोलकर 1-क्लिक में गैलरी में डाउनलोड करें।",
                    payload=out_path,
                    play_alert=True,
                )
            else:
                self._current_percent = 0
                err_txt = _clean_bridge_error(self.bridge)
                final_reply = reply_text
                if err_txt:
                    final_reply = f"{final_reply}\n\n[नोट: {err_txt}]"
                else:
                    final_reply = f"{final_reply}\n\n[नोट: GitHub रेंडर क्यू में है — पूरा होते ही 100% अलर्ट और डाउनलोड कार्ड दिखेगा।]"
                self._push_message(final_reply, is_user=False, output_path="", auto_scroll=True)
                _safe_call(self.notif.clear_ongoing_work)
            self._save_sessions()
        except Exception as e:
            _log_crash("FINISH_JOB", e)
            self._force_reset_busy("जवाब तैयार है।")

    def _handle_prompt(self, prompt: str):
        if self._busy:
            return
        clean = _clip_safe_text(_normalize_hindi_text(str(prompt or "").strip()), MAX_RENDER_CHARS)
        if not clean:
            return
        _clear_active_job_state()
        _safe_call(setattr, self.bridge, "last_error", "")
        self._user_scrolling = False
        self._push_message(clean, is_user=True, auto_scroll=True)
        self._run_sequential_job(clean)

    def _send_text(self, instance=None):
        try:
            raw = (_clip_safe_text(self.txt_input.text or "", MAX_INPUT_CHARS)).strip()
            if not raw:
                return
            self.txt_input.text = ""
            self._handle_prompt(raw)
        except Exception as e:
            _log_crash("SEND_TEXT", e)
            self._force_reset_busy("दोबारा भेजें।")


class RedxMainApp(App):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._screen = None

    def build(self):
        try:
            self._screen = RedxScreen(fresh_start=False)
            return self._screen
        except Exception as e:
            _log_crash("APP_BUILD", e)
            box = BoxLayout(padding=dp(14))
            box.add_widget(Label(text=traceback.format_exc(), color=(1, 0.35, 0.35, 1), font_size=dp(12)))
            return box

    def on_start(self):
        _ensure_android_softinput_resize()
        if self._screen:
            _safe_call(self._screen._touch_alive_marker)
            _safe_call(self._screen.bg_keeper.stop_background_heartbeat)
            _safe_call(self._screen.bridge.set_app_foreground, True)
            Clock.schedule_once(self._screen._scroll_end, 0.06)
            Clock.schedule_once(lambda dt: self._screen._consume_notification_entry(), 0.12)

    def on_resume(self):
        _ensure_android_softinput_resize()
        if self._screen:
            _safe_call(self._screen._touch_alive_marker)
            _safe_call(self._screen.bg_keeper.stop_background_heartbeat)
            _safe_call(self._screen.bridge.set_app_foreground, True)
            if not getattr(self._screen.feed, "children", None):
                start_id = self._screen._sessions[0]["id"] if self._screen._sessions else self._screen._active_session_id
                _safe_call(self._screen._load_session_into_feed, start_id)
            Clock.schedule_once(lambda dt: self._screen._resume_persisted_job_state(), 0.05)
            Clock.schedule_once(lambda dt: self._screen._consume_notification_entry(), 0.10)
            Clock.schedule_once(self._screen._scroll_end, 0.12)

    def on_pause(self):
        if self._screen:
            _safe_call(self._screen.bridge.set_app_foreground, False)
            _safe_call(self._screen._save_sessions)
            _safe_call(self._screen.bridge.save_notes)
            _safe_call(self._screen.bg_keeper.start_background_heartbeat, self._screen._save_sessions)
            if getattr(self._screen, "_busy", False):
                pct = max(1, min(99, int(getattr(self._screen, "_current_percent", 1) or 1)))
                _safe_call(self._screen.notif.show_ongoing_work, "REDX", f"एनिमेशन बन रहा है... ऊपर देखें ({pct}%)", pct)
        return True

    def on_stop(self):
        if self._screen:
            _safe_call(self._screen.bridge.set_app_foreground, False)
            _safe_call(self._screen._save_sessions)
            _safe_call(self._screen.bridge.save_notes)
            if not getattr(self._screen, "_busy", False):
                _safe_call(self._screen.bg_keeper.stop_background_heartbeat)
                _safe_call(self._screen.notif.clear_ongoing_work)


if __name__ == "__main__":
    RedxMainApp().run()
