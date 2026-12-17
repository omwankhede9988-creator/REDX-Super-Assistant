import json
import math
import os
import random
import re
import shutil
import ssl
import subprocess
import threading
import time
import traceback
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Tuple
from urllib import request as urllib_request

from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.core.clipboard import Clipboard
from kivy.core.image import Image as CoreImage
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Fbo, Line, Rectangle, RoundedRectangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scatterlayout import ScatterLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import escape_markup

try:
    import certifi
except Exception:
    certifi = None

try:
    from redx_brain import RedxBrain as ExternalRedxBrain, VOICE_PROFILES, LockedCharacter
except Exception:
    try:
        from redx_brain import A1RedixBrain as ExternalRedxBrain, VOICE_PROFILES, LockedCharacter
    except Exception:
        ExternalRedxBrain = None
        VOICE_PROFILES = {
            "main_lead": {
                "label": "मेन लीड वॉइस",
                "language_code": "hi-IN",
                "voice_name": "hi-IN-Wavenet-D",
                "speaking_rate": 1.0,
                "pitch": 0.0,
            },
            "girl_sweet": {
                "label": "स्वीट फीमेल वॉइस",
                "language_code": "hi-IN",
                "voice_name": "hi-IN-Wavenet-A",
                "speaking_rate": 1.0,
                "pitch": 0.5,
            },
            "hero_deep": {
                "label": "डीप हीरो वॉइस",
                "language_code": "hi-IN",
                "voice_name": "hi-IN-Wavenet-B",
                "speaking_rate": 0.96,
                "pitch": -1.5,
            },
        }
        LockedCharacter = None

try:
    from redx_bridge import RedxBridge
except Exception:
    RedxBridge = None

try:
    from redx_chip import RedxChip
except Exception:
    class RedxChip:
        MAX_RENDER_CHARS = 32000
        MAX_INPUT_CHARS = 12000

        @classmethod
        def sanitize_text(cls, text, max_chars=None):
            s = "" if text is None else str(text)
            if max_chars is not None:
                s = s[: max(1, int(max_chars))]
            return re.sub(r"\n{3,}", "\n\n", s).strip()

        @classmethod
        def limit_input(cls, text):
            return cls.sanitize_text(text, max_chars=cls.MAX_INPUT_CHARS)

        @classmethod
        def clip_safe(cls, text, max_chars=None):
            limit = cls.MAX_RENDER_CHARS if max_chars is None else max(1, int(max_chars))
            s = "" if text is None else str(text)
            return s[:limit] if len(s) > limit else s

        @classmethod
        def clean_media_name(cls, raw_name, max_len=120):
            s = re.sub(r"[^A-Za-z0-9._-]", "_", str(raw_name or "")).strip("_")
            return s[: max(1, int(max_len))]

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
MAX_PHOTOS = 10
MAX_VIDEOS = 6
MAX_PREVIEW_FRAMES = 4
MAX_PHOTO_CACHE_BYTES = 24 * 1024 * 1024
MAX_MAIN_CHARACTERS = 3

Window.clearcolor = (0.015, 0.016, 0.022, 1)
Window.softinput_mode = "pan"


def _safe_call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except Exception:
        return None


def _has_media_ref(path):
    return bool(str(path or "").strip())


def _valid_file(path):
    try:
        p = str(path or "").strip()
        if not p:
            return False
        if p.startswith("content://"):
            return True
        if p.startswith("file://"):
            p = p[7:]
        return bool(os.path.isfile(p) and os.path.getsize(p) > 0)
    except Exception:
        return False


def _valid_local_image(path):
    try:
        p = str(path or "").strip()
        if not p or p.startswith("content://"):
            return False
        if p.startswith("file://"):
            p = p[7:]
        return bool(os.path.isfile(p) and os.path.getsize(p) > 0)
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


def _http_post_json(url: str, payload: dict, headers: dict = None, timeout: int = 12) -> dict:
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
        for env_fn in (".env", "redx.env", "keys.env", "assets/.env"):
            ep = os.path.join(root, env_fn)
            try:
                if os.path.isfile(ep):
                    with open(ep, "r", encoding="utf-8") as f:
                        for line in f:
                            ln = line.strip()
                            if not ln or ln.startswith("#") or "=" not in ln:
                                continue
                            k, v = ln.split("=", 1)
                            k_clean = k.strip().lower()
                            v_clean = v.strip().strip('"').strip("'")
                            if k_clean and v_clean:
                                bundle[k_clean] = v_clean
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
    tts_key = _pick(
        "GOOGLE_TTS_API_KEY", "GOOGLE_CLOUD_TTS_KEY", "TTS_API_KEY",
        secret_files=("google_tts_key.txt", "tts_key.txt"),
    ) or gemini_key

    vits_url = _pick("VITS_TTS_URL", "VITS_ENDPOINT", "REDX_VITS_URL", secret_files=("vits_url.txt",))
    vits_model = _pick("VITS_MODEL_PATH", "VITS_MODEL", secret_files=("vits_model.txt",))
    vits_speaker = _pick("VITS_SPEAKER", "VITS_SPEAKER_ID") or "0"

    openai_key = _pick("OPENAI_API_KEY", "OPENAI_KEY", secret_files=("openai_key.txt",))
    groq_key = _pick("GROQ_API_KEY", "GROQ_KEY", secret_files=("groq_key.txt",))
    openrouter_key = _pick("OPENROUTER_API_KEY", "OPENROUTER_KEY", secret_files=("openrouter_key.txt",))
    deepseek_key = _pick("DEEPSEEK_API_KEY", "DEEPSEEK_KEY", secret_files=("deepseek_key.txt",))
    anthropic_key = _pick("ANTHROPIC_API_KEY", "CLAUDE_API_KEY", secret_files=("claude_key.txt", "anthropic_key.txt"))
    eleven_key = _pick("ELEVENLABS_API_KEY", "ELEVEN_API_KEY", secret_files=("elevenlabs_key.txt",))
    stability_key = _pick("STABILITY_API_KEY", "DREAMSTUDIO_API_KEY", secret_files=("stability_key.txt",))
    fal_key = _pick("FAL_KEY", "FAL_API_KEY", secret_files=("fal_key.txt",))

    endpoint = _pick(
        "REDX_LLM_ENDPOINT", "GEMINI_ENDPOINT", "GOOGLE_API_ENDPOINT",
        secret_files=("server_endpoint.txt", "endpoint.txt"),
    )
    model = _pick("REDX_GEMINI_MODEL", "GEMINI_MODEL") or "gemini-2.5-flash"

    return {
        "api_key": gemini_key,
        "tts_api_key": tts_key,
        "vits_url": vits_url,
        "vits_model": vits_model,
        "vits_speaker": vits_speaker,
        "openai_key": openai_key,
        "groq_key": groq_key,
        "openrouter_key": openrouter_key,
        "deepseek_key": deepseek_key,
        "anthropic_key": anthropic_key,
        "elevenlabs_key": eleven_key,
        "stability_key": stability_key,
        "fal_key": fal_key,
        "endpoint": endpoint,
        "model": model,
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


# =====================================================================
# REDX AUTO-VOICE ROUTER + "वॉइस के कपड़े" (VOCAL WARDROBE) + LIP/MOTION
# =====================================================================

@dataclass
class VoiceWardrobeOutfit:
    code: str
    hindi_name: str
    pitch_shift: float
    rate_scale: float
    energy_level: float
    breath_gap_ms: int
    mouth_intensity: float
    default_motion: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ScriptLinePlan:
    index: int
    speaker_label: str
    voice_key: str
    wardrobe_code: str
    mood: str
    dialogue_text: str
    motion_tag: str = "stand"
    voice_sample_path: str = ""
    auto_matched: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


class MouthAndMotionSync:
    MOOD_MOTION_MAP = {
        "calm": "stand",
        "serious": "kneel",
        "comedy": "hop",
        "shout": "hop",
        "sad": "kneel",
        "storyteller": "walk",
    }

    @staticmethod
    def build_mouth_cues(text: str, intensity: float = 1.0) -> List[dict]:
        clean = re.sub(r"\s+", " ", str(text or "")).strip()
        if not clean:
            return [{"t_ms": 0, "shape": "closed", "openness": 0.0}]
        words = clean.split(" ")
        cues = []
        cursor_ms = 0
        for idx, w in enumerate(words[:80]):
            w_len = max(1, len(w))
            dur_ms = max(110, min(420, w_len * 45))
            if re.search(r"[आाओोऔौअएऐईऊू]", w):
                shape = "open_wide"
                openness = round(min(1.0, 0.85 * intensity), 2)
            elif re.search(r"[पबभमवफ]", w):
                shape = "bilabial_close"
                openness = round(min(0.45, 0.25 * intensity), 2)
            else:
                shape = "mid_speak"
                openness = round(min(0.8, 0.62 * intensity), 2)
            cues.append({
                "idx": idx,
                "word": w[:24],
                "t_ms": cursor_ms,
                "dur_ms": dur_ms,
                "shape": shape,
                "openness": openness,
            })
            cursor_ms += dur_ms + 35
        return cues

    def resolve_motion(self, text: str, mood: str, fallback_motion: str = "stand") -> str:
        low = (text or "").lower()
        if any(k in low for k in ("घुटनों", "घुटने", "kneel", "झुक")):
            return "kneel"
        if any(k in low for k in ("फुदक", "कूद", "hop", "jump", "उछल")):
            return "hop"
        if any(k in low for k in ("चल", "walk", "कदम", "आगे बढ़")):
            return "walk"
        return self.MOOD_MOTION_MAP.get(mood, fallback_motion)


class VocalWardrobeBank:
    def __init__(self):
        self.outfits: Dict[str, VoiceWardrobeOutfit] = {
            "signature_core": VoiceWardrobeOutfit(
                code="signature_core", hindi_name="सिग्नेचर कोर",
                pitch_shift=0.0, rate_scale=1.0, energy_level=1.0,
                breath_gap_ms=130, mouth_intensity=1.0, default_motion="stand",
            ),
            "royal_swag": VoiceWardrobeOutfit(
                code="royal_swag", hindi_name="रॉयल स्वैग",
                pitch_shift=-0.22, rate_scale=0.95, energy_level=1.15,
                breath_gap_ms=160, mouth_intensity=0.92, default_motion="walk",
            ),
            "street_punch": VoiceWardrobeOutfit(
                code="street_punch", hindi_name="स्ट्रीट पंच",
                pitch_shift=0.20, rate_scale=1.08, energy_level=1.22,
                breath_gap_ms=105, mouth_intensity=1.15, default_motion="hop",
            ),
            "deep_emotion": VoiceWardrobeOutfit(
                code="deep_emotion", hindi_name="डीप इमोशन",
                pitch_shift=-0.26, rate_scale=0.89, energy_level=0.84,
                breath_gap_ms=185, mouth_intensity=0.86, default_motion="kneel",
            ),
            "story_flow": VoiceWardrobeOutfit(
                code="story_flow", hindi_name="स्टोरी फ्लो",
                pitch_shift=-0.06, rate_scale=1.02, energy_level=1.05,
                breath_gap_ms=140, mouth_intensity=1.0, default_motion="walk",
            ),
        }

    def pick_wardrobe(self, text: str, mood: str, current_code: str = "signature_core") -> VoiceWardrobeOutfit:
        low = (text or "").lower()
        if any(k in low for k in ("स्वैग", "swag", "राजा", "रॉयल", "दमदार")):
            return self.outfits["royal_swag"]
        if any(k in low for k in ("रोस्ट", "पंच", "बवाल", "तेज़", "punch", "स्ट्रीट")):
            return self.outfits["street_punch"]
        if mood in ("sad", "serious") or any(k in low for k in ("सैड", "sad", "दर्द", "आंसू", "भावुक")):
            return self.outfits["deep_emotion"]
        if any(k in low for k in ("कहानी", "story", "किस्सा", "बकेटलिस्ट", "नॉट योर टाइप", "not your type")):
            return self.outfits["story_flow"]
        return self.outfits.get(current_code) or self.outfits["signature_core"]


class ScriptAutoVoiceRouter:
    ALIAS_MAP: List[Tuple[Tuple[str, ...], str]] = [
        (("not your type", "नॉट योर टाइप", "nyt"), "not_your_type"),
        (("rj bucketlist", "bucketlist", "बकेटलिस्ट", "बकेट लिस्ट", "आरजे"), "rj_bucketlist"),
        (("carryminati", "carry", "कैरी", "मिनाटी", "रोस्ट"), "carryminati"),
        (("salman", "सलमान", "भाईजान"), "salman_style"),
        (("srk", "shahrukh", "शाहरुख", "किंग खान"), "srk_style"),
        (("rdj", "आरडीजे", "downey", "आयरन मैन"), "rdj_style"),
        (("doctor", "डॉक्टर", "वैद्य"), "doctor_style"),
        (("redx", "रेडक्स", "main", "मेन", "हीरो"), "redx_main"),
    ]

    def __init__(self, storage_dir: str = "."):
        self.storage_dir = storage_dir
        os.makedirs(self.storage_dir, exist_ok=True)
        self.registry_path = os.path.join(self.storage_dir, "redx_custom_voices.json")
        self.custom_registry: Dict[str, dict] = self._load_registry()

    def _load_registry(self) -> Dict[str, dict]:
        try:
            if os.path.isfile(self.registry_path):
                with open(self.registry_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
        return {}

    def _save_registry(self) -> None:
        tmp = f"{self.registry_path}.tmp.{os.getpid()}"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.custom_registry, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.registry_path)

    def resolve_voice_for_speaker(self, speaker_hint: str, fallback_voice: str = "redx_main") -> Tuple[str, str, bool]:
        hint = (speaker_hint or "").strip().lower()
        if not hint:
            return fallback_voice, "", False
        for reg_name, cfg in self.custom_registry.items():
            if reg_name and reg_name in hint:
                return str(cfg.get("voice_key") or fallback_voice), str(cfg.get("sample_path") or ""), True
        for aliases, vkey in self.ALIAS_MAP:
            if any(al in hint for al in aliases):
                return vkey, "", True
        return fallback_voice, "", False


class RedxUltraVoiceEngine:
    VOICE_BASELINES = {
        "redx_main": {"pitch": 1.00, "rate": 1.00, "name": "REDX Main Lead"},
        "not_your_type": {"pitch": 1.06, "rate": 1.05, "name": "Not Your Type Style"},
        "rj_bucketlist": {"pitch": 0.96, "rate": 1.02, "name": "RJ Bucketlist Style"},
        "carryminati": {"pitch": 1.12, "rate": 1.14, "name": "CarryMinati Style"},
        "salman_style": {"pitch": 0.86, "rate": 0.94, "name": "Salman Style"},
        "srk_style": {"pitch": 1.03, "rate": 0.98, "name": "SRK Style"},
        "rdj_style": {"pitch": 0.92, "rate": 1.04, "name": "RDJ Style"},
        "doctor_style": {"pitch": 0.94, "rate": 0.95, "name": "Doctor Style"},
    }

    def __init__(self, storage_dir: str = "."):
        self.storage_dir = storage_dir
        os.makedirs(self.storage_dir, exist_ok=True)
        self.wardrobe = VocalWardrobeBank()
        self.sync_engine = MouthAndMotionSync()
        self.router = ScriptAutoVoiceRouter(storage_dir=storage_dir)
        self.active_voice_key = "redx_main"
        self.active_wardrobe_code = "signature_core"
        self.active_mood = "calm"
        self._last_pitch = 1.00
        self._last_rate = 1.00

    @staticmethod
    def _smooth_lerp(prev_val: float, target_val: float, alpha: float = 0.70) -> float:
        return round(prev_val + (target_val - prev_val) * alpha, 3)

    def detect_mood(self, text: str) -> str:
        t = (text or "").lower()
        if any(k in t for k in ("सैड", "sad", "रो", "आंसू", "दुख", "दर्द", "अकेला")):
            return "sad"
        if any(k in t for k in ("हंस", "हँस", "कॉमेडी", "comedy", "मज़ाक", "मजाक", "फनी", "जोक्स")):
            return "comedy"
        if any(k in t for k in ("चिल्ला", "गुस्सा", "रोस्ट", "shout", "बवाल", "क्या बकवास")):
            return "shout"
        if any(k in t for k in ("सीरियस", "serious", "गंभीर", "सच्चाई", "फैसला")):
            return "serious"
        return "calm"

    def plan_speech_params(self, text: str) -> dict:
        vkey, _, matched = self.router.resolve_voice_for_speaker(str(text or "")[:80], fallback_voice=self.active_voice_key)
        if vkey not in self.VOICE_BASELINES:
            vkey = "redx_main"
        mood = self.detect_mood(text)
        outfit = self.wardrobe.pick_wardrobe(text, mood, current_code=self.active_wardrobe_code)
        self.active_voice_key = vkey
        self.active_wardrobe_code = outfit.code
        self.active_mood = mood

        base = self.VOICE_BASELINES[vkey]
        target_pitch = max(0.55, min(1.55, base["pitch"] + outfit.pitch_shift))
        target_rate = max(0.65, min(1.45, base["rate"] * outfit.rate_scale))

        smooth_pitch = self._smooth_lerp(self._last_pitch, target_pitch)
        smooth_rate = self._smooth_lerp(self._last_rate, target_rate)
        self._last_pitch = smooth_pitch
        self._last_rate = smooth_rate

        motion = self.sync_engine.resolve_motion(text, mood, fallback_motion=outfit.default_motion)
        mouth_cues = self.sync_engine.build_mouth_cues(text, intensity=outfit.mouth_intensity)
        return {
            "voice_key": vkey,
            "voice_name": base["name"],
            "wardrobe_code": outfit.code,
            "wardrobe_name": outfit.hindi_name,
            "mood": mood,
            "pitch": smooth_pitch,
            "rate": smooth_rate,
            "motion": motion,
            "mouth_cues": mouth_cues,
            "auto_matched": matched,
        }


# =====================================================================
# BACKGROUND KEEPER (WAKE_LOCK + FOREGROUND / BACKGROUND SURVIVAL)
# =====================================================================

class RedxBackgroundKeeper:
    """Keeps CPU/service alive in background without crashing if service is absent."""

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
                wl = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "REDX:BackgroundWorker")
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


# =====================================================================
# TEXT & ANIMATION UTILITIES + TRAINED FAST BRAIN
# =====================================================================

def _strip_parrot_phrases(text: str) -> str:
    t = str(text or "").strip()
    t = re.sub(r"(?m)^\s*तुमने कहा\s*[:\-–]?\s*.*$", "", t)
    t = re.sub(r"तुमने कहा\s*[:\-–]?\s*[\"']?[^\"'\n]{0,120}[\"']?\s*[-–]?\s*", "", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def _normalize_hindi_text(text: str) -> str:
    t = str(text or "")
    t = t.replace("लिपसिंक", "लिप-सिंक")
    return re.sub(r"\n{3,}", "\n\n", t)


def _strip_markdown_noise(text):
    t = _strip_parrot_phrases(str(text or ""))
    t = re.sub(r"\[मीडिया:[^\]]*\]", "", t)
    t = re.sub(r"(?im)^attached media:.*$", "", t)
    t = re.sub(r"\*+", "", t)
    t = re.sub(r"(?m)^\s*#{1,6}\s*", "", t)
    t = re.sub(r"`{1,3}", "", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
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
    raw = re.sub(r"[^\u0020-\u007E\u0900-\u097F\n]", "", raw)
    return _normalize_hindi_text(raw)


def _is_explicit_animation_request(prompt: str) -> bool:
    q = str(prompt or "").strip().lower()
    if not q:
        return False
    anim_keywords = (
        "animation", "एनिमेशन", "एनिमेट", "animate", "animated",
        "scene", "सीन", "storyboard", "स्टोरीबोर्ड", "character", "किरदार", "पात्र",
        "lip-sync", "लिपसिंक", "लिप-सिंक", "2d", "3d", "cartoon", "कार्टून",
        "script", "स्क्रिप्ट", "story", "कहानी", "dialogue", "डायलॉग", "voiceover", "वॉइसओवर",
        "frame", "फ़्रेम", "फ्रेम", "रास्ते से", "नहा रहा", "नहा रही", "सड़क", "रोड", "bgm",
        "not your type", "नॉट योर टाइप", "bucketlist", "बकेटलिस्ट",
    )
    return any(k in q for k in anim_keywords)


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
        "hindi.ttf", "NotoSansDevanagari-Regular.ttf",
        "assets/hindi.ttf", "assets/NotoSansDevanagari-Regular.ttf",
        os.path.join(base, "hindi.ttf"), os.path.join(base, "NotoSansDevanagari-Regular.ttf"),
        os.path.join(app_d, "hindi.ttf"), os.path.join(app_d, "NotoSansDevanagari-Regular.ttf"),
        os.path.join(cwd, "hindi.ttf"), os.path.join(cwd, "NotoSansDevanagari-Regular.ttf"),
        "/system/fonts/NotoSansDevanagari-Regular.ttf",
        "/system/fonts/DroidSansDevanagari-Regular.ttf",
    ]
    return _find_first_font(candidates)


def _find_english_font():
    base = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "."
    cwd = os.getcwd()
    app_d = _app_dir()
    candidates = [
        "english.ttf", "NotoSans-Regular.ttf", "Roboto-Regular.ttf",
        os.path.join(base, "english.ttf"), os.path.join(base, "NotoSans-Regular.ttf"),
        os.path.join(app_d, "english.ttf"), os.path.join(app_d, "NotoSans-Regular.ttf"),
        os.path.join(cwd, "english.ttf"), os.path.join(cwd, "NotoSans-Regular.ttf"),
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

if HINDI_FONT_NAME == "RedxHindi" and ENGLISH_FONT_NAME == "Roboto":
    ENGLISH_FONT_NAME = "RedxHindi"
elif ENGLISH_FONT_NAME == "RedxEnglish" and HINDI_FONT_NAME == "Roboto":
    HINDI_FONT_NAME = "RedxEnglish"


def _analyze_script_elements(script_text: str) -> dict:
    low = str(script_text or "").lower()
    has_bath = any(k in low for k in ("नहा", "bath", "shower", "bucket", "बाल्टी", "पानी", "water"))
    has_road = any(k in low for k in ("रास्ते", "सड़क", "रोड", "road", "street", "चल", "walk", "गाड़ी", "गाड़ियां", "car", "traffic", "बिल्ली", "cat"))
    has_cat = any(k in low for k in ("बिल्ली", "cat", "kitten"))
    has_cars = any(k in low for k in ("गाड़ी", "गाड़ियां", "car", "cars", "bike", "बाइक", "रोड", "सड़क", "रास्ते"))
    return {
        "has_bath": has_bath,
        "has_road": has_road,
        "has_cat": has_cat,
        "has_cars": has_cars,
    }


def render_handdrawn_animation_frames(out_dir, title="REDX Scene", scenes=None, width=720, height=1280):
    os.makedirs(out_dir, exist_ok=True)
    scene_list = list(scenes or [])
    if not scene_list:
        scene_list = [
            f"{title} - दृश्य 1: हैंड-ड्रॉन स्टोरीटेलिंग ओपनिंग",
            f"{title} - दृश्य 2: मुख्य एक्शन व एक्सप्रेशन",
            f"{title} - दृश्य 3: क्लाइमेक्स व पंच",
        ]

    created_frames = []
    ink = (0.06, 0.06, 0.08, 1.0)
    sketch_gray = (0.24, 0.25, 0.29, 0.72)

    for idx, sc_text in enumerate(scene_list[:12], start=1):
        elem = _analyze_script_elements(f"{title} {sc_text}")
        paper_bg = (0.97, 0.95, 0.90, 1.0) if idx % 2 == 1 else (0.95, 0.93, 0.87, 1.0)
        accent_warm = (0.88, 0.24, 0.20, 1.0)
        accent_sky = (0.18, 0.52, 0.82, 1.0)

        fbo = Fbo(size=(width, height), with_stencilbuffer=False)
        with fbo:
            Color(*paper_bg)
            Rectangle(pos=(0, 0), size=(width, height))

            Color(*ink)
            Line(rectangle=(22, 22, width - 44, height - 44), width=3.5)
            Line(rectangle=(30, 30, width - 60, height - 60), width=1.4)

            if elem["has_bath"]:
                Color(0.84, 0.92, 0.97, 1.0)
                Rectangle(pos=(32, height * 0.42), size=(width - 64, height * 0.52))
                Color(*sketch_gray)
                for gx in range(70, width - 60, 90):
                    Line(points=[gx, height * 0.42, gx, height * 0.94], width=1.1)
                for gy in range(int(height * 0.46), int(height * 0.92), 85):
                    Line(points=[32, gy, width - 32, gy], width=1.1)

                Color(*accent_sky)
                for wx in (width * 0.36, width * 0.44, width * 0.52, width * 0.60):
                    Line(points=[wx, height * 0.78 - (idx % 3) * 14, wx - 6, height * 0.54], width=2.8)

                Color(0.28, 0.58, 0.86, 1.0)
                RoundedRectangle(pos=(width * 0.56, height * 0.44), size=(130, 110), radius=[12])
                Color(*ink)
                Line(rectangle=(width * 0.56, height * 0.44, 130, 110), width=3.2)
                Line(points=[width * 0.56, height * 0.55 + 110, width * 0.56 + 65, height * 0.55 + 155, width * 0.56 + 130, height * 0.55 + 110], width=2.4)

                cx, cy = width * 0.42, height * 0.56
            else:
                Color(0.88, 0.93, 0.98, 1.0)
                Rectangle(pos=(32, height * 0.56), size=(width - 64, height * 0.38))
                Color(0.32, 0.34, 0.39, 1.0)
                Rectangle(pos=(32, height * 0.42), size=(width - 64, height * 0.14))

                Color(0.98, 0.85, 0.25, 1.0)
                dash_shift = ((idx * 48) % 120)
                for dx in range(50 - dash_shift, width - 50, 120):
                    Line(points=[dx, height * 0.49, dx + 62, height * 0.49], width=4.0)

                if elem["has_cars"]:
                    car_x = 90 + ((idx * 130) % max(160, width - 260))
                    Color(*accent_warm)
                    RoundedRectangle(pos=(car_x, height * 0.445), size=(128, 52), radius=[14])
                    Color(*ink)
                    Line(rectangle=(car_x, height * 0.445, 128, 52), width=2.8)
                    Ellipse(pos=(car_x + 16, height * 0.432), size=(26, 26))
                    Ellipse(pos=(car_x + 86, height * 0.432), size=(26, 26))

                if elem["has_cat"]:
                    cat_x = width * 0.68
                    Color(0.94, 0.62, 0.22, 1.0)
                    Ellipse(pos=(cat_x, height * 0.44), size=(64, 42))
                    Ellipse(pos=(cat_x + 36, height * 0.475), size=(36, 36))
                    Color(*ink)
                    Line(points=[cat_x + 42, height * 0.505, cat_x + 38, height * 0.53, cat_x + 48, height * 0.51], width=2.2)
                    Line(points=[cat_x + 62, height * 0.51, cat_x + 68, height * 0.53, cat_x + 66, height * 0.505], width=2.2)

                cx, cy = width * 0.34, height * 0.55

            arm_lift = 28 if idx % 2 == 1 else -18
            hair_sway = 22 if idx % 2 == 1 else -16

            Color(*ink)
            Line(points=[cx - 18, cy + 165, cx - 55 + hair_sway, cy + 195, cx - 72 + hair_sway, cy + 160], width=3.5)
            Line(points=[cx + 12, cy + 170, cx + 38 + hair_sway, cy + 205, cx + 56 + hair_sway, cy + 175], width=3.2)

            Color(*accent_sky if not elem["has_bath"] else (0.95, 0.72, 0.56, 1.0))
            RoundedRectangle(pos=(cx - 38, cy + 48), size=(76, 84), radius=[18])
            Color(*ink)
            Line(rectangle=(cx - 38, cy + 48, 76, 84), width=3.2)

            Line(points=[cx - 38, cy + 118, cx - 88, cy + 110 + arm_lift], width=4.0)
            Line(points=[cx + 38, cy + 118, cx + 88, cy + 115 - arm_lift], width=4.0)

            Color(0.96, 0.76, 0.60, 1.0)
            Ellipse(pos=(cx - 34, cy + 126), size=(68, 68))
            Color(*ink)
            Line(circle=(cx, cy + 160, 34), width=3.2)
            Ellipse(pos=(cx - 14, cy + 162), size=(9, 11))
            Ellipse(pos=(cx + 6, cy + 162), size=(9, 11))
            mouth_y = cy + 149 if idx % 2 == 1 else cy + 141
            Line(points=[cx - 10, cy + 144, cx, mouth_y, cx + 11, cy + 144], width=3.0)

            leg_step = 24 if idx % 2 == 1 else -20
            Line(points=[cx - 18, cy + 48, cx - 26 + leg_step, cy - 28], width=4.2)
            Line(points=[cx + 18, cy + 48, cx + 26 - leg_step, cy - 28], width=4.2)

            Color(0.10, 0.11, 0.15, 0.94)
            RoundedRectangle(pos=(44, 52), size=(width - 88, 250), radius=[18])
            Color(*accent_warm)
            Line(rounded_rectangle=(44, 52, width - 88, 250, 18), width=2.4)

        safe_sc = _ui_safe_text(sc_text)[:170] or f"दृश्य {idx}"
        lbl_kw = {
            "text": f"REDX | SCENE {idx}/{len(scene_list)}\n{safe_sc}",
            "size": (width - 116, 226),
            "pos": (58, 64),
            "halign": "center",
            "valign": "middle",
            "color": (0.99, 0.98, 0.95, 1),
            "font_size": 28,
        }
        if HINDI_FONT_NAME != "Roboto":
            lbl_kw["font_name"] = HINDI_FONT_NAME
        lbl = Label(**lbl_kw)
        lbl.text_size = lbl.size
        lbl.texture_update()
        with fbo:
            Color(1, 1, 1, 1)
            Rectangle(texture=lbl.texture, pos=lbl.pos, size=lbl.size)

        fbo.draw()
        frame_path = os.path.join(out_dir, f"frame_{idx:03d}.png")
        fbo.texture.save(frame_path, flipped=False)
        if os.path.isfile(frame_path) and os.path.getsize(frame_path) > 0:
            created_frames.append(frame_path)

    return created_frames


def build_video_from_frames(frame_paths, out_mp4_path, fps=2):
    frames = [p for p in (frame_paths or []) if os.path.isfile(p) and os.path.getsize(p) > 0]
    if not frames:
        return ""

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        os.makedirs(os.path.dirname(os.path.abspath(out_mp4_path)), exist_ok=True)
        list_file = os.path.join(os.path.dirname(os.path.abspath(out_mp4_path)), "frames.txt")
        with open(list_file, "w", encoding="utf-8") as f:
            for p in frames:
                safe_p = p.replace("'", "'\\''")
                f.write(f"file '{safe_p}'\n")
                f.write(f"duration {max(0.25, 1.0 / max(1, int(fps)))}\n")
            f.write(f"file '{frames[-1].replace(chr(39), chr(39)+'\\'+chr(39)+chr(39))}'\n")

        cmd = [
            ffmpeg_bin, "-y", "-f", "concat", "-safe", "0", "-i", list_file,
            "-c:v", "libx264", "-pix_fmt", "yuv420p", out_mp4_path,
        ]
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=45)
            if os.path.isfile(out_mp4_path) and os.path.getsize(out_mp4_path) > 0:
                return out_mp4_path
        except Exception:
            pass

    return ""


class VitsEngine:
    def __init__(self, vits_url="", vits_model="", speaker_id="0", out_dir=None):
        self.vits_url = str(vits_url or "").strip()
        self.vits_model = str(vits_model or "").strip()
        self.speaker_id = str(speaker_id or "0").strip()
        self.out_dir = out_dir or os.path.join(_app_dir(), "vits_audio")
        self._active_sound = None
        self.enabled = bool(self.vits_url or self.vits_model)

    def synthesize_to_file(self, text: str) -> str:
        msg = " ".join(_ui_safe_text(text).split()).strip()[:800]
        if not msg:
            return ""
        os.makedirs(self.out_dir, exist_ok=True)
        out_wav = os.path.join(self.out_dir, f"vits_{int(time.time() * 1000)}_{random.randint(10, 99)}.wav")

        if self.vits_url:
            try:
                req_headers = {"Content-Type": "application/json", "Accept": "audio/wav, application/json"}
                payload = {"text": msg, "speaker_id": self.speaker_id, "lang": "hi"}
                data_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                req = urllib_request.Request(url=self.vits_url, data=data_bytes, headers=req_headers, method="POST")
                with urllib_request.urlopen(req, timeout=10, context=_SSL_CTX) as resp:
                    raw = resp.read()
                if raw and len(raw) > 256 and (raw[:4] == b"RIFF" or raw[:4] == b"OggS" or raw[:3] == b"ID3"):
                    with open(out_wav, "wb") as f:
                        f.write(raw)
                    return out_wav
            except Exception as e:
                _log_crash("VITS_HTTP", e)

        if self.vits_model and os.path.exists(self.vits_model):
            for cmd_base in ("vits", "piper", "tts"):
                bin_p = shutil.which(cmd_base)
                if bin_p:
                    try:
                        proc = subprocess.run(
                            [bin_p, "--model", self.vits_model, "--output_file", out_wav],
                            input=msg.encode("utf-8"),
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            timeout=15,
                        )
                        if proc.returncode == 0 and os.path.isfile(out_wav) and os.path.getsize(out_wav) > 256:
                            return out_wav
                    except Exception as e:
                        _log_crash("VITS_CLI", e)
        return ""

    def play_text(self, text: str, on_complete=None) -> bool:
        if not self.enabled:
            return False

        def _bg():
            wav_path = ""
            try:
                wav_path = self.synthesize_to_file(text)
            except Exception as e:
                _log_crash("VITS_BG", e)
                wav_path = ""

            def _start_play(dt):
                if not wav_path or not os.path.isfile(wav_path):
                    if callable(on_complete):
                        on_complete(False)
                    return
                try:
                    self.stop()
                    snd = SoundLoader.load(wav_path)
                    if snd is None:
                        if callable(on_complete):
                            on_complete(False)
                        return
                    self._active_sound = snd
                    if callable(on_complete):
                        snd.bind(on_stop=lambda inst: on_complete(True))
                    snd.play()
                except Exception as e2:
                    _log_crash("VITS_PLAY", e2)
                    if callable(on_complete):
                        on_complete(False)

            Clock.schedule_once(_start_play, 0)

        threading.Thread(target=_bg, daemon=True).start()
        return True

    def stop(self):
        try:
            if self._active_sound is not None:
                _safe_call(self._active_sound.stop)
                _safe_call(self._active_sound.unload)
                self._active_sound = None
        except Exception:
            pass


class RedxUnlimitedBrain:
    """Trained fast REDX brain with instant fallback, voice-wardrobe awareness, and clean replies."""

    KNOWLEDGE_RULES: List[Tuple[Tuple[str, ...], str]] = [
        (
            ("kam kya hai", "kaam kya hai", "tumhara kam", "tum kya karte", "who are you", "कौन हो", "क्या करते हो"),
            "मैं REDX हूँ—ओम का तेज़ AI साथी। बातचीत, स्क्रिप्ट, एनिमेशन डायरेक्शन, और ज़रूरी कामों में तुरंत साथ देता हूँ; पेमेंट ऐप्स को अपने-आप नहीं छूता।",
        ),
        (
            ("माइक", "mic", "बोलकर", "आवाज़", "voice"),
            "माइक अब परमिशन + लाइव स्पीच रिकग्निशन और फ़ॉलबैक दोनों के साथ तैयार है। बोलो, शब्द सीधा टाइप बॉक्स में आएगा।",
        ),
        (
            ("बैकग्राउंड", "background", "नोटिफिकेशन", "notification"),
            "बैकग्राउंड में WakeLock/हार्टबीट और सेशन सेव जुड़ गया है, और नोटिफिकेशन टैप करने पर ऐप सीधे मैसेज/रिस्पॉन्स दिखाता है।",
        ),
        (
            ("not your type", "नॉट योर टाइप", "rj bucketlist", "बकेटलिस्ट", "एनिमेशन", "स्क्रिप्ट"),
            "कहानी और एनिमेशन के लिए वॉइस राउटर + 'वॉइस के कपड़े' (टोनल स्टाइल) तैयार हैं। सीन, एक्सप्रेशन, मूवमेंट और BGM के साथ स्क्रिप्ट तुरंत बन जाएगी।",
        ),
    ]

    def __init__(self, cfg: dict, cast_mgr=None, ultra_voice: RedxUltraVoiceEngine = None):
        self.cfg = cfg or {}
        self.cast_mgr = cast_mgr
        self.ultra_voice = ultra_voice
        self.memory_file = os.path.join(_app_dir(), "redx_unlimited_memory.json")
        self.memory = self._load_memory()
        self._turn = int(self.memory.get("turn_count", 0) or 0)
        self._lock = threading.Lock()

    def _load_memory(self) -> dict:
        try:
            if os.path.isfile(self.memory_file):
                with open(self.memory_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
        return {"turn_count": 0, "history": [], "trained_notes": []}

    def _save_memory(self):
        try:
            parent = os.path.dirname(os.path.abspath(self.memory_file))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(self.memory_file, "w", encoding="utf-8") as f:
                json.dump(self.memory, f, ensure_ascii=False, indent=2)
        except Exception as e:
            _log_crash("SAVE_BRAIN_MEM", e)

    def learn_note(self, note: str):
        n = " ".join(str(note or "").split()).strip()
        if not n:
            return
        with self._lock:
            notes = list(self.memory.get("trained_notes") or [])
            if n not in notes:
                notes.append(n[:240])
            self.memory["trained_notes"] = notes[-25:]
            self._save_memory()

    def _system_prompt(self, animation_mode: bool) -> str:
        cast_info = ""
        if self.cast_mgr and isinstance(self.cast_mgr.state, dict):
            locked = [
                c.get("name") for c in (self.cast_mgr.state.get("locked_cast") or [])
                if isinstance(c, dict) and c.get("name")
            ]
            if locked:
                cast_info = f" लॉक किरदार: {', '.join(locked)}।"
        voice_info = ""
        if self.ultra_voice:
            voice_info = f" वॉइस: {self.ultra_voice.active_voice_key} | कपड़े: {self.ultra_voice.active_wardrobe_code}।"
        notes = list(self.memory.get("trained_notes") or [])[-5:]
        notes_info = f" ट्रेन किए गए नियम: {' | '.join(notes)}।" if notes else ""

        if animation_mode:
            return (
                "तुम REDX के हैंड-ड्रॉन स्टोरीटाइम एनिमेशन डायरेक्टर हो। "
                "यूज़र की स्क्रिप्ट या स्थिति (जैसे Not Your Type, RJ Bucketlist, सड़क/रास्ते पर चलना, गाड़ियाँ, बिल्ली/इंसान, या नहाते समय पानी/बाल्टी) के हिसाब से सीन-बाय-सीन हाथ से ड्रा किए हुए एनिमेशन का पूरा डायरेक्शन दो: "
                "किरदार के हाथ की मूवमेंट, बालों का हिलना, सड़क/बैकग्राउंड का माहौल, गाड़ियाँ/बिल्ली/इंसान, पानी/बाल्टी या एक्शन साउंड, और BGM। "
                "स्पष्ट, तेज़ और बोलने लायक हिंदी में जवाब दो; 'तुमने कहा' कभी मत दोहराओ।" + cast_info + voice_info + notes_info
            )
        return (
            "तुम REDX हो—ओम का तेज़, तीखा और बेबाक AI साथी। "
            "यूज़र जो भी सवाल या बातचीत करे, उसका सीधा, तेज़ और स्वाभाविक जवाब दो। "
            "सामान्य बातचीत में एनिमेशन का ज़िक्र बिल्कुल मत करो और 'तुमने कहा' मत दोहराओ। सरल और स्वाभाविक हिंदी में उत्तर दो।" + cast_info + voice_info + notes_info
        )

    def _call_gemini(self, prompt: str, animation_mode: bool) -> str:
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
        for h in list(self.memory.get("history") or [])[-8:]:
            if isinstance(h, dict) and h.get("role") and h.get("text"):
                contents.append({"role": h["role"], "parts": [{"text": h["text"]}]})
        contents.append({"role": "user", "parts": [{"text": prompt}]})

        payload = {
            "systemInstruction": {"parts": [{"text": self._system_prompt(animation_mode)}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.9 if animation_mode else 0.72, "maxOutputTokens": 2048},
        }
        data = _http_post_json(url, payload, timeout=10)
        cands = data.get("candidates") or []
        if cands:
            parts = ((cands[0].get("content") or {}).get("parts")) or []
            out = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict)).strip()
            if out and "CERTIFICATE_VERIFY_FAILED" not in out:
                return out
        return ""

    def _call_openai_compatible(self, url: str, key: str, model: str, prompt: str, animation_mode: bool, extra_headers: dict = None) -> str:
        if not key:
            return ""
        msgs = [{"role": "system", "content": self._system_prompt(animation_mode)}]
        for h in list(self.memory.get("history") or [])[-6:]:
            if isinstance(h, dict) and h.get("role") and h.get("text"):
                role_o = "assistant" if h["role"] == "model" else h["role"]
                msgs.append({"role": role_o, "content": h["text"]})
        msgs.append({"role": "user", "content": prompt})

        hdrs = {"Authorization": f"Bearer {key}"}
        if isinstance(extra_headers, dict):
            hdrs.update(extra_headers)
        data = _http_post_json(
            url,
            {"model": model, "messages": msgs, "temperature": 0.85 if animation_mode else 0.72},
            headers=hdrs,
            timeout=9,
        )
        choices = data.get("choices") or []
        if choices and isinstance(choices[0], dict):
            msg = choices[0].get("message") or {}
            out = str(msg.get("content") or "").strip()
            if out:
                return out
        return ""

    def _call_extra_providers(self, prompt: str, animation_mode: bool) -> str:
        providers = [
            ("https://api.groq.com/openai/v1/chat/completions", self.cfg.get("groq_key", ""), "llama-3.3-70b-versatile", None),
            ("https://openrouter.ai/api/v1/chat/completions", self.cfg.get("openrouter_key", ""), "openrouter/auto", {"HTTP-Referer": "https://redx.local", "X-Title": "REDX"}),
            ("https://api.openai.com/v1/chat/completions", self.cfg.get("openai_key", ""), "gpt-4o-mini", None),
            ("https://api.deepseek.com/chat/completions", self.cfg.get("deepseek_key", ""), "deepseek-chat", None),
        ]
        for url, key, mdl, hdrs in providers:
            try:
                res = self._call_openai_compatible(url, str(key or "").strip(), mdl, prompt, animation_mode, extra_headers=hdrs)
                if res:
                    return res
            except Exception:
                continue

        anth_key = str(self.cfg.get("anthropic_key") or "").strip()
        if anth_key:
            try:
                data = _http_post_json(
                    "https://api.anthropic.com/v1/messages",
                    {
                        "model": "claude-3-5-sonnet-20241022",
                        "max_tokens": 1500,
                        "system": self._system_prompt(animation_mode),
                        "messages": [{"role": "user", "content": prompt}],
                    },
                    headers={"x-api-key": anth_key, "anthropic-version": "2023-06-01"},
                    timeout=9,
                )
                blocks = data.get("content") or []
                out = "".join(str(b.get("text") or "") for b in blocks if isinstance(b, dict)).strip()
                if out:
                    return out
            except Exception:
                pass
        return ""

    def _build_handdrawn_animation_plan(self, prompt: str, media_name: str = "") -> str:
        subj = (prompt or "").strip() or (f"मीडिया {media_name}" if media_name else "स्टोरीटाइम दृश्य")
        elem = _analyze_script_elements(subj)

        voice_tag = ""
        if self.ultra_voice:
            plan = self.ultra_voice.plan_speech_params(subj)
            voice_tag = f"वॉइस: {plan['voice_name']} | कपड़े: {plan['wardrobe_name']} | मूवमेंट: {plan['motion']}\n"

        if elem["has_bath"]:
            bg_detail = "बाथरूम की टाइलें, पास रखी बाल्टी और गिरते पानी की धार साफ दिखे; पानी छपने की आवाज़ और हल्की बीजीएम बीट चले।"
            motion_detail = "नहाते समय हाथ से पानी उलीचने की मूवमेंट, बालों पर पानी गिरने से लटों का हिलना और चेहरे का ताज़ा भाव दिखे।"
        elif elem["has_road"]:
            bg_detail = "सड़क, किनारे की दीवार, दूर से गुज़रती गाड़ियाँ और कोने में बिल्ली या राहगीर दिखे; सड़क के शोर के साथ हल्का स्टोरीटाइम बीजीएम चले।"
            motion_detail = "रास्ते पर चलते हुए कदमों की चाल, झूलते हाथ, हवा में लहराते बाल और पलटकर देखने का भाव दिखे।"
        else:
            bg_detail = "कहानी के माहौल के हिसाब से साफ़ हैंड-ड्रॉन बैकग्राउंड, हल्की छाया और मूड के अनुसार बीजीएम चले।"
            motion_detail = "मुख्य किरदार के हाथ की मूवमेंट, बालों का हिलना, आँखों के भाव और शरीर की मुद्रा बदलती रहे।"

        return (
            f"स्क्रिप्ट दृश्य योजना: {subj[:180]}\n"
            f"{voice_tag}\n"
            f"1. सीन 1 (ओपनिंग हुक): {bg_detail}\n"
            f"2. सीन 2 (किरदार व मोशन): {motion_detail}\n"
            "3. सीन 3 (कैमरा व टाइमिंग): मुख्य लाइन पर क्लोज़-अप/पैन शॉट और साउंड क्यू के साथ फ्लो तेज़ रखो।\n"
            "4. सीन 4 (क्लाइमेक्स): आखिरी पंच के साथ दृश्य को दमदार मोड़ पर खत्म करो।"
        )

    def _build_natural_chat_reply(self, prompt: str, media_name: str = "", media_kind: str = "") -> str:
        with self._lock:
            self._turn += 1
            t_num = self._turn
        q = (prompt or "").strip()[:320]
        if media_name and not q:
            if media_kind == "video":
                return f"वीडियो {media_name} जुड़ गया है। बताओ इसमें क्या करना है?"
            return f"फ़ोटो {media_name} जुड़ गई है। बताओ इस फ़ोटो पर क्या काम करना है?"

        ql = q.lower()
        for keys, ans in self.KNOWLEDGE_RULES:
            if any(k in ql for k in keys):
                return ans

        if "?" in q or "क्या" in q or "कैसे" in q or "क्यों" in q or "कब" in q:
            return f"{q} — इसका सीधा जवाब यह है कि पहले मुख्य बात तय करो और तुरंत अगला कदम उठाओ। बताओ किस हिस्से पर आगे बढ़ना है?"

        replies = [
            f"समझ गया ओम: '{q}'। इसे नोट कर लिया है, आगे क्या करना है बताओ?",
            f"हाँ ओम, '{q}' पर काम शुरू है। बताओ अगला स्टेप क्या रखें?",
        ]
        return replies[t_num % len(replies)]

    def think(self, prompt: str, media_name: str = "", media_kind: str = "") -> str:
        clean_p = " ".join(str(prompt or "").split()).strip()[:4000]
        anim_mode = _is_explicit_animation_request(clean_p)

        if not clean_p and not media_name:
            return "REDX तैयार है। बताओ क्या बात करनी है या क्या बनाना है?"

        if clean_p.lower().startswith(("याद रखो ", "नोट करो ", "ट्रेन करो ")):
            self.learn_note(clean_p)

        api_out = ""
        try:
            api_out = self._call_gemini(clean_p or f"मीडिया {media_name} ({media_kind}) जुड़ा है।", animation_mode=anim_mode)
        except Exception as e:
            _log_crash("UNLIMITED_BRAIN_GEMINI", e)
            api_out = ""

        if not api_out:
            api_out = self._call_extra_providers(clean_p or f"मीडिया {media_name} ({media_kind}) जुड़ा है।", animation_mode=anim_mode)

        reply = _strip_parrot_phrases(api_out) if api_out else ""
        if not reply:
            if anim_mode:
                reply = self._build_handdrawn_animation_plan(clean_p, media_name=media_name)
            else:
                reply = self._build_natural_chat_reply(clean_p, media_name=media_name, media_kind=media_kind)

        reply = _ui_safe_text(_strip_parrot_phrases(reply))
        if not reply:
            reply = "REDX तैयार है। बताओ आगे क्या करना है?"

        with self._lock:
            self._turn += 1
            self.memory["turn_count"] = self._turn
            if clean_p:
                hist = list(self.memory.get("history") or [])
                hist.append({"role": "user", "text": clean_p[:1200]})
                hist.append({"role": "model", "text": reply[:2500]})
                self.memory["history"] = hist[-12:]
            self._save_memory()
        return reply


class CastAndStyleManager:
    def __init__(self, file_path=None):
        self.file_path = file_path or os.path.join(_app_dir(), "redx_cast_lock.json")
        self.state = self._load()

    def _default_state(self):
        return {
            "project": "REDX",
            "strict_continuity": True,
            "locked_cast": [
                {
                    "slot": 1,
                    "name": "मुख्य पात्र 1",
                    "outfit": "फिक्स पोशाक",
                    "look": "फिक्स चेहरा, बाल, हाथ-उंगलियां व हुलिया",
                    "voice": "main_lead",
                    "photo_ref": "",
                },
                {
                    "slot": 2,
                    "name": "पात्र 2",
                    "outfit": "फिक्स पोशाक",
                    "look": "फिक्स चेहरा, बाल, हाथ-उंगलियां व हुलिया",
                    "voice": "girl_sweet",
                    "photo_ref": "",
                },
                {
                    "slot": 3,
                    "name": "पात्र 3",
                    "outfit": "फिक्स पोशाक",
                    "look": "फिक्स चेहरा, बाल, हाथ-उंगलियां व हुलिया",
                    "voice": "hero_deep",
                    "photo_ref": "",
                },
            ],
            "last_script": "",
        }

    def _load(self):
        try:
            if os.path.exists(self.file_path):
                with open(self.file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and data.get("locked_cast"):
                    data["project"] = "REDX"
                    data["locked_cast"] = list(data["locked_cast"])[:MAX_MAIN_CHARACTERS]
                    data["strict_continuity"] = True
                    return data
        except Exception as e:
            _log_crash("LOAD_CAST_STATE", e)
        return self._default_state()

    def save(self):
        try:
            parent = os.path.dirname(os.path.abspath(self.file_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(self.file_path, "w", encoding="utf-8") as f:
                json.dump(self.state, f, ensure_ascii=False, indent=2)
        except Exception as e:
            _log_crash("SAVE_CAST_STATE", e)

    def lock_primary_photo(self, photo_ref: str):
        ref = str(photo_ref or "").strip()
        if not ref:
            return
        cast = self.state.get("locked_cast") or []
        if cast:
            cast[0]["photo_ref"] = ref
            self.state["strict_continuity"] = True
            self.save()

    def sync_from_text(self, text: str):
        raw = str(text or "").strip()
        if len(raw) >= 12 and _is_explicit_animation_request(raw):
            self.state["last_script"] = raw[:6000]
            self.save()


def _trim_cache_dir(dir_path, keep_latest=12):
    try:
        if not os.path.isdir(dir_path):
            return
        files = []
        for fn in os.listdir(dir_path):
            fp = os.path.join(dir_path, fn)
            if os.path.isfile(fp):
                files.append((os.path.getmtime(fp), fp))
        files.sort(key=lambda x: x[0], reverse=True)
        for _, old_fp in files[keep_latest:]:
            _safe_call(os.remove, old_fp)
    except Exception:
        pass


def _convert_image_to_standard_jpeg(src_path):
    if not _valid_local_image(src_path) or not (HAS_ANDROID and autoclass):
        return ""
    real_p = src_path[7:] if str(src_path).startswith("file://") else src_path
    try:
        BitmapFactory = autoclass("android.graphics.BitmapFactory")
        CompressFormat = autoclass("android.graphics.Bitmap$CompressFormat")
        FileOutputStream = autoclass("java.io.FileOutputStream")

        opts = BitmapFactory.Options()
        opts.inJustDecodeBounds = True
        BitmapFactory.decodeFile(real_p, opts)
        w = int(getattr(opts, "outWidth", 0) or 0)
        h = int(getattr(opts, "outHeight", 0) or 0)

        sample = 1
        while max(w // sample, h // sample) > 1024:
            sample *= 2

        dec_opts = BitmapFactory.Options()
        dec_opts.inSampleSize = max(1, sample)
        bmp = BitmapFactory.decodeFile(real_p, dec_opts)
        if bmp is None:
            return ""

        out_dir = os.path.join(_app_dir(), "media_thumbs")
        os.makedirs(out_dir, exist_ok=True)
        safe_base = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(real_p))[:16] or "photo"
        if not safe_base.lower().endswith(".jpg"):
            safe_base = f"{safe_base}.jpg"
        out_jpg = os.path.join(out_dir, f"std_{int(time.time() * 1000)}_{random.randint(10, 99)}_{safe_base}")
        fos = FileOutputStream(out_jpg)
        try:
            bmp.compress(CompressFormat.JPEG, 85, fos)
            fos.flush()
        finally:
            _safe_call(fos.close)
            _safe_call(bmp.recycle)

        _trim_cache_dir(out_dir, keep_latest=12)
        if _valid_local_image(out_jpg):
            return out_jpg
    except Exception as e:
        _log_crash("CONVERT_STD_JPEG", e)
    return ""


def _decode_android_bitmap_texture(image_path):
    if not _valid_local_image(image_path) or not (HAS_ANDROID and autoclass):
        return None
    real_p = image_path[7:] if str(image_path).startswith("file://") else image_path
    bmp = None
    try:
        BitmapFactory = autoclass("android.graphics.BitmapFactory")
        Bitmap = autoclass("android.graphics.Bitmap")
        ByteBuffer = autoclass("java.nio.ByteBuffer")

        opts = BitmapFactory.Options()
        opts.inJustDecodeBounds = True
        BitmapFactory.decodeFile(real_p, opts)
        w = int(getattr(opts, "outWidth", 0) or 0)
        h = int(getattr(opts, "outHeight", 0) or 0)
        sample = 1
        while max(w // sample, h // sample) > 960:
            sample *= 2

        dec_opts = BitmapFactory.Options()
        dec_opts.inSampleSize = max(1, sample)
        dec_opts.inPreferredConfig = Bitmap.Config.ARGB_8888
        raw_bmp = BitmapFactory.decodeFile(real_p, dec_opts)
        if raw_bmp is None:
            return None

        bw = int(raw_bmp.getWidth())
        bh = int(raw_bmp.getHeight())
        if bw <= 0 or bh <= 0:
            _safe_call(raw_bmp.recycle)
            return None

        if raw_bmp.getConfig() != Bitmap.Config.ARGB_8888:
            bmp = raw_bmp.copy(Bitmap.Config.ARGB_8888, False)
            _safe_call(raw_bmp.recycle)
        else:
            bmp = raw_bmp

        if bmp is None:
            return None

        byte_len = int(bmp.getByteCount())
        j_buf = ByteBuffer.allocate(byte_len)
        bmp.copyPixelsToBuffer(j_buf)
        py_bytes = bytes(j_buf.array())
        tex = Texture.create(size=(bw, bh), colorfmt="rgba", bufferfmt="ubyte")
        tex.blit_buffer(py_bytes, colorfmt="rgba", bufferfmt="ubyte")
        tex.flip_vertical()
        return tex
    except Exception as e:
        _log_crash("DECODE_BMP_TEX", e)
        return None
    finally:
        if bmp is not None:
            _safe_call(bmp.recycle)


def _find_cached_image_fallback(display_name=""):
    nm_low = str(display_name or "").strip().lower()
    for folder in (os.path.join(_app_dir(), "media_cache"), os.path.join(_app_dir(), "media_thumbs")):
        try:
            if not os.path.isdir(folder):
                continue
            cands = []
            for fn in os.listdir(folder):
                fp = os.path.join(folder, fn)
                if os.path.isfile(fp) and os.path.getsize(fp) > 0:
                    cands.append((os.path.getmtime(fp), fn.lower(), fp))
            cands.sort(key=lambda x: x[0], reverse=True)
            for _, fn_l, fp in cands:
                if nm_low and nm_low[:8] in fn_l:
                    return fp
            if cands:
                return cands[0][2]
        except Exception:
            pass
    return ""


def _load_texture_reliable(image_path, display_name=""):
    cand_paths = []
    for p in (image_path, _find_cached_image_fallback(display_name)):
        if _valid_local_image(p):
            rp = str(p)[7:] if str(p).startswith("file://") else str(p)
            if rp not in cand_paths:
                cand_paths.append(rp)

    for rp in cand_paths:
        try:
            c_img = CoreImage(rp, nocache=True)
            if c_img is not None and getattr(c_img, "texture", None) is not None:
                return c_img.texture
        except Exception:
            pass

        std_p = _convert_image_to_standard_jpeg(rp)
        if std_p and _valid_local_image(std_p):
            try:
                c_img2 = CoreImage(std_p, nocache=True)
                if c_img2 is not None and getattr(c_img2, "texture", None) is not None:
                    return c_img2.texture
            except Exception:
                pass
            bmp_tex = _decode_android_bitmap_texture(std_p)
            if bmp_tex is not None:
                return bmp_tex

        bmp_tex0 = _decode_android_bitmap_texture(rp)
        if bmp_tex0 is not None:
            return bmp_tex0
    return None


def _is_video_ref(path="", kind=""):
    if str(kind or "").lower() == "video":
        return True
    low = str(path or "").lower().split("?")[0]
    return any(low.endswith(ext) for ext in (".mp4", ".mov", ".mkv", ".avi", ".3gp", ".webm", ".m4v")) or "/video/" in low or "video%3a" in low


def _same_media_ref(a, b):
    sa = str(a or "").strip()
    sb = str(b or "").strip()
    if not sa or not sb:
        return False
    if sa == sb:
        return True
    try:
        if not sa.startswith("content://") and not sb.startswith("content://"):
            pa = sa[7:] if sa.startswith("file://") else sa
            pb = sb[7:] if sb.startswith("file://") else sb
            return os.path.abspath(pa) == os.path.abspath(pb)
    except Exception:
        pass
    return False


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
            perms.extend(["android.permission.READ_MEDIA_IMAGES", "android.permission.READ_MEDIA_VIDEO", "android.permission.POST_NOTIFICATIONS"])
        elif sdk >= 23:
            perms.append("android.permission.READ_EXTERNAL_STORAGE")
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


def _open_app_by_name_or_intent(query_text: str) -> str:
    if not (HAS_ANDROID and autoclass):
        return ""
    act = _get_android_activity()
    if not act:
        return ""
    low = str(query_text or "").lower()
    blocked_keywords = ("phonepe", "फोनपे", "gpay", "google pay", "paytm", "पेटीएम", "bhim", "upi", "bank", "बैंक", "wallet")
    if any(b in low for b in blocked_keywords):
        return "सुरक्षा के कारण पेमेंट या बैंकिंग ऐप्स अपने-आप नहीं खोली जाएंगी।"

    app_map = {
        "youtube": "com.google.android.youtube",
        "यूट्यूब": "com.google.android.youtube",
        "instagram": "com.instagram.android",
        "इंस्टाग्राम": "com.instagram.android",
        "whatsapp": "com.whatsapp",
        "व्हाट्सएप": "com.whatsapp",
        "camera": "android.media.action.IMAGE_CAPTURE",
        "कैमरा": "android.media.action.IMAGE_CAPTURE",
        "gallery": "android.intent.action.VIEW",
        "गैलरी": "android.intent.action.VIEW",
        "settings": "android.settings.SETTINGS",
        "सेटिंग": "android.settings.SETTINGS",
        "maps": "com.google.android.apps.maps",
        "मैप्स": "com.google.android.apps.maps",
    }

    try:
        Intent = autoclass("android.content.Intent")
        pm = act.getPackageManager()
        for key, target in app_map.items():
            if key in low:
                if target.startswith("android."):
                    intent = Intent(target)
                    intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    act.startActivity(intent)
                    return f"{key} खोल दिया गया है।"
                launch_intent = pm.getLaunchIntentForPackage(target)
                if launch_intent is not None:
                    launch_intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    act.startActivity(launch_intent)
                    return f"{key} खोल दिया गया है।"
    except Exception as e:
        _log_crash("OPEN_APP", e)
    return ""


def _make_java_byte_array(size=32768):
    if not (HAS_ANDROID and autoclass):
        return None
    try:
        Array = autoclass("java.lang.reflect.Array")
        Byte = autoclass("java.lang.Byte")
        return Array.newInstance(Byte.TYPE, int(size))
    except Exception:
        return None


def append_voice_to_input(text_input, spoken_text, separator=" "):
    spoken = _ui_safe_text(spoken_text).strip()
    if not spoken or text_input is None:
        return
    current = (text_input.text or "").strip()
    text_input.text = spoken if not current else f"{current}{separator}{spoken}"
    _safe_call(setattr, text_input, "cursor", (len(text_input.text), 0))


def _build_explicit_command_prompt(text):
    return " ".join(str(text or "").split()).strip()


def _to_mixed_markup(text):
    clean = _ui_safe_text(text)
    if not clean:
        return ""
    if HINDI_FONT_NAME == ENGLISH_FONT_NAME:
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
    widget.font_name = ENGLISH_FONT_NAME
    if HINDI_FONT_NAME != ENGLISH_FONT_NAME:
        widget.markup = True
        widget.text = _to_mixed_markup(clean)
    else:
        widget.markup = False
        widget.text = clean


def make_label(text="", font_size=15, bold=False, color=(0.95, 0.96, 0.99, 1), halign="left", size_hint_y=None, height=None):
    shown = _ui_safe_text(text)
    use_markup = FONT_READY and (HINDI_FONT_NAME != ENGLISH_FONT_NAME)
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
        kw["font_name"] = ENGLISH_FONT_NAME
    lbl = Label(**kw)
    lbl.bind(size=lambda inst, s: setattr(inst, "text_size", (max(dp(40), s[0]), s[1] if size_hint_y is not None else None)))
    return lbl


class PillButton(Button):
    def __init__(self, text="", width=None, height=38, bg=(0.14, 0.16, 0.22, 1), border=(0.30, 0.38, 0.52, 0.55), fg=(0.97, 0.98, 1.0, 1), font_size=13, radius=19, **kwargs):
        shown = _ui_safe_text(text)
        use_markup = FONT_READY and (HINDI_FONT_NAME != ENGLISH_FONT_NAME)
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
            kw["font_name"] = ENGLISH_FONT_NAME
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


def _friendly_media_name(raw_name, kind="photo", idx=1):
    k = "video" if str(kind or "").lower() == "video" else "photo"
    ext = ".mp4" if k == "video" else ".jpg"
    raw_s = str(raw_name or "").strip()
    if raw_s.startswith("content://"):
        raw_s = raw_s.split("/")[-1].split("?")[0]
    raw_s = re.sub(r"^(image|video)[:%3A]+", "", raw_s, flags=re.I)
    base_clean = _safe_call(RedxChip.clean_media_name, raw_s) or raw_s
    base_clean = re.sub(r"\.(jpg|jpeg|png|webp|mp4|mov|mkv|avi|3gp|webm|m4v)$", "", str(base_clean), flags=re.I).strip("._- ")
    if not base_clean or re.fullmatch(r"\d+", base_clean):
        return f"{k}{idx}{ext}" if idx > 1 else f"{k}{ext}"
    return f"{base_clean[:28]}{ext}"


def _format_bytes_human(num_bytes):
    try:
        b = int(num_bytes or 0)
        if b <= 0:
            return ""
        if b >= 1024 * 1024 * 1024:
            return f"{b / (1024 ** 3):.2f} GB"
        if b >= 1024 * 1024:
            return f"{b / (1024 ** 2):.1f} MB"
        return f"{max(1, b // 1024)} KB"
    except Exception:
        return ""


def _format_duration_human(duration_ms):
    try:
        ms = int(duration_ms or 0)
        if ms <= 0:
            return ""
        sec = max(1, int(round(ms / 1000.0)))
        mins, rem = divmod(sec, 60)
        hrs, rem_m = divmod(mins, 60)
        if hrs > 0:
            return f"{hrs}:{rem_m:02d}:{rem:02d}"
        return f"{mins}:{rem:02d}"
    except Exception:
        return ""


def _query_media_size_bytes(media_ref):
    ref_s = str(media_ref or "").strip()
    if not ref_s:
        return 0
    if ref_s.startswith("file://"):
        ref_s = ref_s[7:]
    if os.path.isfile(ref_s):
        return os.path.getsize(ref_s)
    if ref_s.startswith("content://") and HAS_ANDROID and autoclass:
        act = _get_android_activity()
        if act:
            cursor = None
            try:
                Uri = autoclass("android.net.Uri")
                OpenableColumns = autoclass("android.provider.OpenableColumns")
                cr = act.getContentResolver()
                u_obj = Uri.parse(ref_s)
                cursor = cr.query(u_obj, [OpenableColumns.SIZE], None, None, None)
                if cursor is not None and cursor.moveToFirst():
                    idx = cursor.getColumnIndex(OpenableColumns.SIZE)
                    if idx >= 0 and not cursor.isNull(idx):
                        val = int(cursor.getLong(idx) or 0)
                        if val > 0:
                            return val
            except Exception:
                pass
            finally:
                if cursor is not None:
                    _safe_call(cursor.close)
    return 0


def _materialize_media_to_cache(media_ref, kind="photo", display_name="", max_copy_bytes=MAX_PHOTO_CACHE_BYTES):
    ref_s = str(media_ref or "").strip()
    if not ref_s:
        return "", 0
    if ref_s.startswith("file://"):
        ref_s = ref_s[7:]
    if os.path.isfile(ref_s) and os.path.getsize(ref_s) > 0:
        return ref_s, os.path.getsize(ref_s)
    if not ref_s.startswith("content://"):
        return ref_s, 0

    k = "video" if str(kind or "").lower() == "video" else "photo"
    known_sz = _query_media_size_bytes(ref_s)
    if k == "video" or known_sz > max_copy_bytes:
        return ref_s, known_sz

    try:
        cache_dir = os.path.join(_app_dir(), "media_cache")
        os.makedirs(cache_dir, exist_ok=True)
        ext = ".jpg"
        safe_base = re.sub(r"[^A-Za-z0-9._-]", "_", str(display_name or k))[:20] or k
        if not safe_base.lower().endswith(ext):
            safe_base = f"{safe_base}{ext}"
        out_path = os.path.join(cache_dir, f"{int(time.time() * 1000)}_{random.randint(10, 99)}_{safe_base}")

        if HAS_ANDROID and autoclass:
            act = _get_android_activity()
            if act:
                Uri = autoclass("android.net.Uri")
                cr = act.getContentResolver()
                u_obj = Uri.parse(ref_s)
                in_stream = cr.openInputStream(u_obj)
                if in_stream:
                    j_buf = _make_java_byte_array(32768)
                    copied = 0
                    too_big = False
                    try:
                        FileOutputStream = autoclass("java.io.FileOutputStream")
                        fos = FileOutputStream(out_path)
                        try:
                            if j_buf is not None:
                                while True:
                                    n_read = in_stream.read(j_buf)
                                    if n_read is None or int(n_read) <= 0:
                                        break
                                    fos.write(j_buf, 0, int(n_read))
                                    copied += int(n_read)
                                    if copied > max_copy_bytes:
                                        too_big = True
                                        break
                            else:
                                while True:
                                    b_val = in_stream.read()
                                    if b_val is None or int(b_val) < 0:
                                        break
                                    fos.write(int(b_val))
                                    copied += 1
                                    if copied > max_copy_bytes:
                                        too_big = True
                                        break
                            fos.flush()
                        finally:
                            _safe_call(fos.close)
                    finally:
                        _safe_call(in_stream.close)
                    if too_big:
                        _safe_call(os.remove, out_path)
                        return ref_s, max(known_sz, copied)
                    _trim_cache_dir(cache_dir, keep_latest=12)
                    if os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
                        return out_path, os.path.getsize(out_path)
                    if os.path.exists(out_path):
                        _safe_call(os.remove, out_path)
    except Exception as e:
        _log_crash("MATERIALIZE_MEDIA", e)
    return ref_s, known_sz


def _attach_retriever_datasource(retriever, real_p, act):
    if real_p.startswith("content://"):
        if not act:
            return False
        Uri = autoclass("android.net.Uri")
        u_obj = Uri.parse(real_p)
        try:
            retriever.setDataSource(act.getApplicationContext(), u_obj)
            return True
        except Exception:
            pfd = None
            try:
                pfd = act.getContentResolver().openFileDescriptor(u_obj, "r")
                if pfd is not None:
                    retriever.setDataSource(pfd.getFileDescriptor())
                    return True
            finally:
                if pfd is not None:
                    _safe_call(pfd.close)
    elif os.path.isfile(real_p) and os.path.getsize(real_p) > 0:
        retriever.setDataSource(real_p)
        return True
    return False


def _extract_video_preview_frames(video_ref, display_name="video", max_frames=1):
    frames = []
    real_p = str(video_ref or "").strip()
    if real_p.startswith("file://"):
        real_p = real_p[7:]
    if not real_p or not (HAS_ANDROID and autoclass):
        return frames

    retriever = None
    try:
        MediaMetadataRetriever = autoclass("android.media.MediaMetadataRetriever")
        retriever = MediaMetadataRetriever()
        act = _get_android_activity()
        if not _attach_retriever_datasource(retriever, real_p, act):
            return frames

        thumb_dir = os.path.join(_app_dir(), "media_thumbs")
        os.makedirs(thumb_dir, exist_ok=True)
        safe_nm = re.sub(r"[^A-Za-z0-9._-]", "_", str(display_name or "vid"))[:16] or "vid"
        CompressFormat = autoclass("android.graphics.Bitmap$CompressFormat")
        FileOutputStream = autoclass("java.io.FileOutputStream")

        bmp = None
        try:
            if hasattr(retriever, "getScaledFrameAtTime"):
                bmp = retriever.getScaledFrameAtTime(0, MediaMetadataRetriever.OPTION_CLOSEST_SYNC, 480, 270)
            if bmp is None:
                bmp = retriever.getFrameAtTime(0, MediaMetadataRetriever.OPTION_CLOSEST_SYNC)
            if bmp is not None:
                frame_out = os.path.join(thumb_dir, f"vf_{int(time.time() * 1000)}_0_{safe_nm}.jpg")
                fos = FileOutputStream(frame_out)
                try:
                    bmp.compress(CompressFormat.JPEG, 78, fos)
                    fos.flush()
                finally:
                    _safe_call(fos.close)
                    _safe_call(bmp.recycle)
                if _valid_local_image(frame_out):
                    frames.append({"sec": 0, "path": frame_out})
        except Exception:
            if bmp is not None:
                _safe_call(bmp.recycle)
        _trim_cache_dir(thumb_dir, keep_latest=12)
    except Exception as e:
        _log_crash("EXTRACT_PREVIEW_FRAMES", e)
    finally:
        if retriever is not None:
            _safe_call(retriever.release)
    return frames


def _inspect_video_full_access(video_ref, display_name="video"):
    info = {
        "duration_ms": 0, "duration_label": "", "width": 0, "height": 0,
        "resolution_label": "", "thumb_path": "", "frame_paths": [], "second_frames": [],
    }
    real_p = str(video_ref or "").strip()
    if real_p.startswith("file://"):
        real_p = real_p[7:]
    if not real_p or not (HAS_ANDROID and autoclass):
        return info

    retriever = None
    try:
        MediaMetadataRetriever = autoclass("android.media.MediaMetadataRetriever")
        retriever = MediaMetadataRetriever()
        act = _get_android_activity()
        if not _attach_retriever_datasource(retriever, real_p, act):
            return info

        dur_raw = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)
        w_raw = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH)
        h_raw = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT)

        dur_ms = int(float(dur_raw)) if dur_raw else 0
        w_px = int(float(w_raw)) if w_raw else 0
        h_px = int(float(h_raw)) if h_raw else 0

        info["duration_ms"] = max(0, dur_ms)
        info["duration_label"] = _format_duration_human(dur_ms)
        info["width"] = max(0, w_px)
        info["height"] = max(0, h_px)
        if w_px > 0 and h_px > 0:
            info["resolution_label"] = f"{w_px}x{h_px}"
    except Exception as e:
        _log_crash("INSPECT_VIDEO", e)
    finally:
        if retriever is not None:
            _safe_call(retriever.release)

    sec_list = _extract_video_preview_frames(real_p, display_name=display_name, max_frames=1)
    if sec_list:
        info["second_frames"] = sec_list
        info["frame_paths"] = [item["path"] for item in sec_list if _valid_local_image(item.get("path"))]
        if info["frame_paths"]:
            info["thumb_path"] = info["frame_paths"][0]
    return info


def _save_file_to_android_gallery(src_path, media_kind="photo"):
    if not _valid_file(src_path) or str(src_path).startswith("content://"):
        return ""
    real_src = src_path[7:] if str(src_path).startswith("file://") else src_path
    is_vid = _is_video_ref(real_src, media_kind)
    ext = os.path.splitext(real_src)[1].lower() or (".mp4" if is_vid else ".jpg")
    base_nm = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(real_src)) or f"redx_out_{int(time.time())}{ext}"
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
                mime = "video/mp4" if is_vid else ("image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg"))

                if int(BuildVersion.SDK_INT) >= 29:
                    MediaCollection = MediaStore.Video.Media if is_vid else MediaStore.Images.Media
                    rel_dir = os.path.join(Environment.DIRECTORY_MOVIES if is_vid else Environment.DIRECTORY_PICTURES, "REDX")
                    cv = ContentValues()
                    cv.put(MediaStore.MediaColumns.DISPLAY_NAME, base_nm)
                    cv.put(MediaStore.MediaColumns.MIME_TYPE, mime)
                    cv.put(MediaStore.MediaColumns.RELATIVE_PATH, rel_dir)
                    cv.put(MediaStore.MediaColumns.IS_PENDING, 1)

                    target_uri = cr.insert(MediaCollection.EXTERNAL_CONTENT_URI, cv)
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
                    base_pub = Environment.getExternalStoragePublicDirectory(
                        Environment.DIRECTORY_MOVIES if is_vid else Environment.DIRECTORY_PICTURES
                    )
                    pub_dir = os.path.join(str(base_pub.getAbsolutePath()), "REDX")
                    os.makedirs(pub_dir, exist_ok=True)
                    dst_pub = os.path.join(pub_dir, base_nm)
                    with open(real_src, "rb") as f_in, open(dst_pub, "wb") as f_out:
                        while True:
                            chunk = f_in.read(524288)
                            if not chunk:
                                break
                            f_out.write(chunk)
                    if _valid_file(dst_pub):
                        try:
                            MediaScannerConnection = autoclass("android.media.MediaScannerConnection")
                            MediaScannerConnection.scanFile(act.getApplicationContext(), [dst_pub], [mime], None)
                        except Exception:
                            pass
                        return dst_pub
            except Exception as e:
                _log_crash("GALLERY_SAVE", e)

    try:
        out_dir = os.path.join(_app_dir(), "saved_media")
        os.makedirs(out_dir, exist_ok=True)
        dst = os.path.join(out_dir, base_nm)
        with open(real_src, "rb") as src_f, open(dst, "wb") as dst_f:
            while True:
                chunk = src_f.read(524288)
                if not chunk:
                    break
                dst_f.write(chunk)
        if _valid_file(dst):
            return dst
    except Exception as e:
        _log_crash("LOCAL_SAVE", e)
    return ""


def _open_video_player_external(video_path, seek_ms=0, status_lbl=None):
    p = str(video_path or "").strip()
    if not p:
        if status_lbl:
            _apply_mixed_label_text(status_lbl, "वीडियो URI/पाथ खाली है।")
        return False
    if not (HAS_ANDROID and autoclass):
        if status_lbl:
            _apply_mixed_label_text(status_lbl, "बाहर का प्लेयर केवल Android पर चलता है।")
        return False
    act = _get_android_activity()
    if not act:
        if status_lbl:
            _apply_mixed_label_text(status_lbl, "Android Activity नहीं मिली।")
        return False
    try:
        Intent = autoclass("android.content.Intent")
        Uri = autoclass("android.net.Uri")
        if p.startswith("content://"):
            uri = Uri.parse(p)
        else:
            real_p = p[7:] if p.startswith("file://") else p
            File = autoclass("java.io.File")
            uri = Uri.fromFile(File(real_p))

        intent = Intent(Intent.ACTION_VIEW)
        intent.setDataAndType(uri, "video/*")
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK)
        if int(seek_ms or 0) > 0:
            _safe_call(intent.putExtra, "extra_position", int(seek_ms))
            _safe_call(intent.putExtra, "position", int(seek_ms))

        chooser = Intent.createChooser(intent, "वीडियो प्लेयर चुनें")
        _safe_call(chooser.addFlags, Intent.FLAG_ACTIVITY_NEW_TASK)
        act.startActivity(chooser)
        if status_lbl:
            _apply_mixed_label_text(status_lbl, "वीडियो प्लेयर खोला गया।")
        return True
    except Exception as e:
        _log_crash("OPEN_VIDEO_PLAYER", e)
        if status_lbl:
            _apply_mixed_label_text(status_lbl, f"प्लेयर नहीं खुल सका: {e}")
        return False


def _open_media_inner_viewer(media_path="", media_kind="", display_name="", thumb_path="", meta_label="", frame_paths=None, second_frames=None, on_lock_photo=None):
    is_vid = _is_video_ref(media_path, media_kind)
    raw_ref = str(media_path or "").strip()
    real_p = raw_ref[7:] if raw_ref.startswith("file://") else raw_ref
    play_target = raw_ref

    photo_candidate = ""
    if _valid_local_image(thumb_path):
        photo_candidate = thumb_path[7:] if str(thumb_path).startswith("file://") else thumb_path
    elif not is_vid and _valid_local_image(raw_ref):
        photo_candidate = real_p

    box = BoxLayout(orientation="vertical", spacing=dp(8), padding=[dp(8), dp(8)])
    with box.canvas.before:
        Color(0.02, 0.024, 0.036, 1)
        box_bg = Rectangle(pos=box.pos, size=box.size)
    box.bind(pos=lambda inst, p: setattr(box_bg, "pos", p), size=lambda inst, s: setattr(box_bg, "size", s))

    base_title = display_name or (os.path.basename(str(real_p).split("?")[0]) if real_p else ("वीडियो" if is_vid else "फ़ोटो"))
    hdr_txt = f"{base_title} | {meta_label}" if meta_label else base_title
    hdr = make_label(text=hdr_txt, font_size=12, bold=True, color=(1.0, 0.92, 0.92, 1), halign="center", size_hint_y=None, height=dp(30))
    box.add_widget(hdr)

    stage = FloatLayout(size_hint=(1, 1))
    with stage.canvas.before:
        Color(0.025, 0.030, 0.045, 1)
        stage_bg = Rectangle(pos=stage.pos, size=stage.size)
    stage.bind(pos=lambda inst, p: setattr(stage_bg, "pos", p), size=lambda inst, s: setattr(stage_bg, "size", s))

    scatter = ScatterLayout(
        size_hint=(None, None),
        do_rotation=False,
        do_translation=True,
        do_scale=True,
        scale_min=1.0,
        scale_max=8.0,
        auto_bring_to_front=False,
    )
    img_widget = Image(
        source="", texture=None, color=(1, 1, 1, 1), opacity=0,
        size_hint=(None, None), allow_stretch=True, keep_ratio=True,
    )
    scatter.add_widget(img_widget)
    stage.add_widget(scatter)

    def _reset_zoom_center(*args):
        sw, sh = stage.width, stage.height
        if sw <= 0 or sh <= 0:
            return
        scatter.scale = 1.0
        scatter.size = (sw, sh)
        scatter.pos = (stage.x, stage.y)
        img_widget.size = (sw, sh)
        img_widget.pos = (0, 0)

    stage.bind(pos=_reset_zoom_center, size=_reset_zoom_center)

    info_detail = (
        f"{base_title}\n{meta_label or 'पूरा वीडियो तैयार'}\nनीचे 'वीडियो प्ले करें' दबाकर पूरा वीडियो चलाएँ"
        if is_vid
        else f"{base_title}\nपिंच करके ज़ूम करें"
    )
    banner_lbl = make_label(
        text=info_detail, font_size=13, bold=True, color=(0.95, 0.88, 0.90, 1),
        halign="center", size_hint_y=None, height=dp(72), pos_hint={"center_x": 0.5, "center_y": 0.5},
    )
    banner_lbl.opacity = 1
    stage.add_widget(banner_lbl)

    selected_seek_ms = [0]

    def _set_stage_image(cand_path, sec_label="", seek_ms=0):
        selected_seek_ms[0] = int(seek_ms or 0)
        _reset_zoom_center()
        t = _load_texture_reliable(cand_path, display_name=base_title) if (cand_path or not is_vid) else None
        if t is not None:
            img_widget.texture = t
            img_widget.opacity = 1
            banner_lbl.opacity = 0
        else:
            img_widget.texture = None
            img_widget.opacity = 0
            banner_lbl.opacity = 1
        _apply_mixed_label_text(hdr, f"{base_title} | {sec_label}" if sec_label else hdr_txt)

    _set_stage_image(photo_candidate, seek_ms=0)
    Clock.schedule_once(lambda dt: _reset_zoom_center(), 0.05)
    box.add_widget(stage)

    status_lbl = make_label(text="", font_size=11, bold=True, color=(0.75, 0.92, 0.82, 1), halign="center", size_hint_y=None, height=dp(22))
    box.add_widget(status_lbl)

    pop = Popup(
        title="", separator_height=0, content=box,
        size_hint=(0.96, 0.88), background="", background_color=(0.02, 0.024, 0.036, 1),
    )

    btn_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
    if not is_vid:
        reset_z_btn = PillButton(
            text="Reset Zoom", width=96, height=38,
            bg=(0.14, 0.18, 0.28, 1), border=(0.45, 0.70, 0.98, 0.75), font_size=11, radius=16,
        )
        reset_z_btn.bind(on_release=lambda b: _reset_zoom_center())
        btn_row.add_widget(reset_z_btn)

        if callable(on_lock_photo) and _has_media_ref(photo_candidate or raw_ref):
            lock_btn = PillButton(
                text="किरदार लॉक", width=102, height=38,
                bg=(0.62, 0.09, 0.15, 1), border=(1.0, 0.28, 0.36, 0.80), font_size=11, radius=16,
            )
            lock_btn.bind(on_release=lambda b: (on_lock_photo(photo_candidate or raw_ref, base_title), _safe_call(pop.dismiss)))
            btn_row.add_widget(lock_btn)

    if is_vid and _has_media_ref(play_target):
        play_btn = PillButton(
            text="वीडियो प्ले करें", height=38,
            bg=(0.62, 0.09, 0.15, 1), border=(1.0, 0.28, 0.36, 0.80), font_size=12, radius=16,
        )
        play_btn.bind(on_release=lambda b: _open_video_player_external(play_target, selected_seek_ms[0], status_lbl=status_lbl))
        btn_row.add_widget(play_btn)

    close_btn = PillButton(
        text="बंद", height=38,
        bg=(0.25, 0.10, 0.15, 1), border=(0.95, 0.25, 0.35, 0.75), font_size=12, radius=16,
    )
    close_btn.bind(on_release=lambda b: _safe_call(pop.dismiss))
    btn_row.add_widget(close_btn)
    box.add_widget(btn_row)
    _safe_call(pop.open)


def _is_network_available(act=None):
    if not (HAS_ANDROID and autoclass):
        return True
    try:
        activity = act or _get_android_activity()
        if not activity:
            return True
        Context = autoclass("android.content.Context")
        cm = activity.getSystemService(Context.CONNECTIVITY_SERVICE)
        if not cm:
            return True
        BuildVersion = autoclass("android.os.Build$VERSION")
        if int(BuildVersion.SDK_INT) >= 23:
            net = cm.getActiveNetwork()
            if net is None:
                return False
            caps = cm.getNetworkCapabilities(net)
            return caps is not None
        info = cm.getActiveNetworkInfo()
        return bool(info and info.isConnected())
    except Exception:
        return True


def _is_call_active(act=None):
    if not (HAS_ANDROID and autoclass):
        return False
    try:
        activity = act or _get_android_activity()
        if not activity:
            return False
        Context = autoclass("android.content.Context")
        AudioManager = autoclass("android.media.AudioManager")
        am = activity.getSystemService(Context.AUDIO_SERVICE)
        if am:
            mode = int(am.getMode())
            if mode in (AudioManager.MODE_IN_CALL, AudioManager.MODE_IN_COMMUNICATION, AudioManager.MODE_RINGTONE):
                return True
        try:
            tm = activity.getSystemService(Context.TELEPHONY_SERVICE)
            if tm and hasattr(tm, "getCallState"):
                if int(tm.getCallState()) != 0:
                    return True
        except Exception:
            pass
    except Exception:
        pass
    return False


class AndroidNotificationHelper:
    CHANNEL_ID = "redx_live_alert_channel_v5"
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
                AudioAttributes = autoclass("android.media.AudioAttributes")
                RingtoneManager = autoclass("android.media.RingtoneManager")

                channel = NotificationChannel(self.CHANNEL_ID, "REDX लाइव व अलर्ट", NotificationManager.IMPORTANCE_HIGH)
                channel.setDescription("REDX बैकग्राउंड और नोटिफिकेशन रिस्पॉन्स")
                channel.enableVibration(True)
                try:
                    channel.setVibrationPattern([0, 260, 120, 300, 120, 360])
                except Exception:
                    pass
                try:
                    sound_uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
                    attrs = (
                        AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_NOTIFICATION)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build()
                    )
                    channel.setSound(sound_uri, attrs)
                except Exception:
                    pass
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
                if int(BuildVersion.SDK_INT) >= 26:
                    VibrationEffect = autoclass("android.os.VibrationEffect")
                    vib.vibrate(VibrationEffect.createWaveform([0, 260, 120, 300, 120, 360], -1))
                else:
                    vib.vibrate([0, 260, 120, 300, 120, 360], -1)
        except Exception:
            pass

        try:
            RingtoneManager = autoclass("android.media.RingtoneManager")
            uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION) or RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
            if uri is not None:
                rt = RingtoneManager.getRingtone(act.getApplicationContext(), uri)
                if rt is not None:
                    rt.play()
        except Exception:
            pass

    def show_ongoing_work(self, title="REDX", body="बैकग्राउंड में सक्रिय है..."):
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
            builder.setContentText(_ui_safe_text(body) or "बैकग्राउंड में सक्रिय है...")
            builder.setContentIntent(pi)
            builder.setOngoing(True)
            builder.setAutoCancel(False)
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

    def push_notification(self, title="REDX", body="काम पूरा हो गया है।", payload="", play_alert=True):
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
            safe_body = _ui_safe_text(body) or "काम पूरा हो गया है।"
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
        super().__init__(size_hint=(None, None), size=(dp(96), dp(36)), **kwargs)
        self._phase = 0.0
        self._dot_items = []
        with self.canvas:
            for _ in range(3):
                col = Color(1.0, 0.24, 0.34, 1.0)
                ell = Ellipse(pos=self.pos, size=(dp(10), dp(10)))
                self._dot_items.append((col, ell))
        self.bind(pos=self._update_dots, size=self._update_dots)
        self._ev = Clock.schedule_interval(self._tick, 0.03)

    def _update_dots(self, *args):
        self._tick(0)

    def _tick(self, dt):
        try:
            self._phase += 0.24
            base_x = self.x + dp(16)
            spacing = dp(24)
            base_y = self.y + dp(12)
            for idx, (col, ell) in enumerate(self._dot_items):
                norm = max(0.0, math.sin(self._phase - idx * 0.95))
                r = dp(9 + norm * 4)
                ell.pos = (base_x + idx * spacing + (dp(10) - r) * 0.5, base_y + norm * dp(8))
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


if HAS_ANDROID and autoclass:
    class _TtsInitListener(PythonJavaClass):
        __javainterfaces__ = ["android/speech/tts/TextToSpeech$OnInitListener"]
        __javacontext__ = "app"

        def __init__(self, on_ready):
            super().__init__()
            self._on_ready = on_ready

        @java_method("(I)V")
        def onInit(self, status):
            try:
                if callable(self._on_ready):
                    Clock.schedule_once(lambda dt, st=status: self._on_ready(st), 0)
            except Exception:
                pass

    class _TtsUtteranceListener(PythonJavaClass):
        __javainterfaces__ = ["android/speech/tts/UtteranceProgressListener"]
        __javacontext__ = "app"

        def __init__(self, callback):
            super().__init__()
            self._callback = callback

        @java_method("(Ljava/lang/String;)V")
        def onStart(self, utteranceId):
            pass

        @java_method("(Ljava/lang/String;)V")
        def onDone(self, utteranceId):
            try:
                if callable(self._callback):
                    Clock.schedule_once(lambda dt: self._callback(), 0)
            except Exception:
                pass

        @java_method("(Ljava/lang/String;)V")
        def onError(self, utteranceId):
            try:
                if callable(self._callback):
                    Clock.schedule_once(lambda dt: self._callback(), 0)
            except Exception:
                pass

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
    _TtsInitListener = None
    _TtsUtteranceListener = None
    _LiveRecognitionListener = None


class HindiSpeaker:
    def __init__(self, on_done_chunk=None, vits_engine=None, ultra_voice: RedxUltraVoiceEngine = None):
        self._tts = None
        self._ready = False
        self._initializing = False
        self._pending_msg = ""
        self._pending_auto_next = True
        self._on_done_chunk = on_done_chunk
        self._vits = vits_engine
        self._ultra_voice = ultra_voice
        self._timer = None
        self._listener = None
        self._init_listener = None
        self._lock = threading.Lock()
        self._utt_seq = 0
        self._stopped_by_user = False

    def _boost_media_volume_if_muted(self):
        if not (HAS_ANDROID and autoclass):
            return
        try:
            act = _get_android_activity()
            if not act:
                return
            Context = autoclass("android.content.Context")
            AudioManager = autoclass("android.media.AudioManager")
            am = act.getSystemService(Context.AUDIO_SERVICE)
            if am is not None:
                cur = int(am.getStreamVolume(AudioManager.STREAM_MUSIC))
                mx = int(am.getStreamMaxVolume(AudioManager.STREAM_MUSIC))
                if cur == 0 and mx > 0:
                    target = max(1, int(round(mx * 0.75)))
                    _safe_call(am.setStreamVolume, AudioManager.STREAM_MUSIC, target, 0)
        except Exception:
            pass

    def _apply_language(self, tts_obj):
        try:
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            Locale = autoclass("java.util.Locale")
            for loc in (Locale("hi", "IN"), Locale("hi"), Locale("en", "IN"), Locale.US, Locale.getDefault()):
                res = _safe_call(tts_obj.setLanguage, loc)
                if res not in (None, TextToSpeech.LANG_MISSING_DATA, TextToSpeech.LANG_NOT_SUPPORTED):
                    return True
        except Exception as e:
            _log_crash("TTS_SET_LANG", e)
        return False

    def _on_tts_ready(self, status):
        with self._lock:
            self._initializing = False
            try:
                TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
                if status == TextToSpeech.SUCCESS and self._tts is not None:
                    self._apply_language(self._tts)
                    _safe_call(self._tts.setSpeechRate, 1.02)
                    _safe_call(self._tts.setPitch, 1.0)
                    try:
                        AudioAttributes = autoclass("android.media.AudioAttributes")
                        attrs = (
                            AudioAttributes.Builder()
                            .setUsage(AudioAttributes.USAGE_MEDIA)
                            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                            .build()
                        )
                        _safe_call(self._tts.setAudioAttributes, attrs)
                    except Exception:
                        pass
                    if _TtsUtteranceListener is not None and callable(self._on_done_chunk):
                        try:
                            self._listener = _TtsUtteranceListener(self._on_done_chunk)
                            _safe_call(self._tts.setOnUtteranceProgressListener, self._listener)
                        except Exception:
                            self._listener = None
                    self._ready = True
                    if self._pending_msg and not self._stopped_by_user:
                        msg = self._pending_msg
                        auto_n = self._pending_auto_next
                        self._pending_msg = ""
                        Clock.schedule_once(lambda dt, m=msg, an=auto_n: self.speak_chunk(m, auto_next=an), 0.02)
                else:
                    self._ready = False
            except Exception as e:
                _log_crash("TTS_ON_INIT", e)
                self._ready = False

    def _setup(self):
        if not (HAS_ANDROID and autoclass):
            return
        if self._initializing or (self._tts is not None and self._ready):
            return
        try:
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            act = _get_android_activity()
            if not act:
                return
            self._initializing = True
            self._ready = False
            if _TtsInitListener is not None:
                self._init_listener = _TtsInitListener(self._on_tts_ready)
                try:
                    self._tts = TextToSpeech(act, self._init_listener)
                except Exception:
                    app_ctx = act.getApplicationContext() if hasattr(act, "getApplicationContext") else act
                    self._tts = TextToSpeech(app_ctx, self._init_listener)
            else:
                self._tts = TextToSpeech(act, None)
                self._initializing = False
                self._ready = True
        except Exception as e:
            _log_crash("TTS_SETUP", e)
            self._initializing = False
            self._tts = None
            self._ready = False

    def _dispatch_native_speak(self, tts_obj, msg):
        if self._ultra_voice is not None:
            plan = _safe_call(self._ultra_voice.plan_speech_params, msg)
            if isinstance(plan, dict):
                _safe_call(tts_obj.setPitch, float(plan.get("pitch", 1.0)))
                _safe_call(tts_obj.setSpeechRate, float(plan.get("rate", 1.0)))

        TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
        BuildVersion = autoclass("android.os.Build$VERSION")
        self._utt_seq += 1
        uid = f"redx_utt_{self._utt_seq}_{int(time.time() * 1000)}"
        q_mode = TextToSpeech.QUEUE_FLUSH
        if int(BuildVersion.SDK_INT) >= 21:
            try:
                tts_obj.speak(msg, q_mode, None, uid)
                return
            except Exception:
                pass
        try:
            HashMap = autoclass("java.util.HashMap")
            params = HashMap()
            params.put(TextToSpeech.Engine.KEY_PARAM_UTTERANCE_ID, uid)
            tts_obj.speak(msg, q_mode, params)
        except Exception:
            _safe_call(tts_obj.speak, msg, 0, None)

    def _speak_via_tts_now(self, msg):
        if self._stopped_by_user:
            return
        self._boost_media_volume_if_muted()
        if HAS_ANDROID and autoclass:
            if self._tts is None:
                self._setup()
            elif not self._ready and not self._initializing:
                self._setup()

            if (not self._ready) and (self._tts is not None or self._initializing):
                self._pending_msg = msg
                return

            if self._ready and self._tts is not None:
                try:
                    self._dispatch_native_speak(self._tts, msg)
                except Exception as e:
                    _log_crash("TTS_SPEAK", e)
                    self._ready = False
                    self._pending_msg = msg
                    self._setup()

    def speak_chunk(self, text, auto_next=True):
        with self._lock:
            self._stopped_by_user = False
            if self._timer:
                _safe_call(self._timer.cancel)
                self._timer = None
            if _is_call_active():
                return
            msg = " ".join(_ui_safe_text(text).split()).strip()[:1200]
            if not msg:
                return

            self._pending_auto_next = bool(auto_next)

            vits_used = False
            if self._vits is not None and getattr(self._vits, "enabled", False):
                def _on_vits_done(ok):
                    if self._stopped_by_user:
                        return
                    if not ok:
                        Clock.schedule_once(lambda dt, m=msg: self._speak_via_tts_now(m), 0)
                    elif auto_next and callable(self._on_done_chunk):
                        Clock.schedule_once(lambda dt: self._on_done_chunk(), 0.05)

                vits_used = bool(_safe_call(self._vits.play_text, msg, _on_vits_done))

            if not vits_used:
                self._speak_via_tts_now(msg)

            if auto_next and callable(self._on_done_chunk):
                est_seconds = max(3.2, min(16.0, len(msg) / 11.0))
                self._timer = Clock.schedule_once(lambda dt: self._on_done_chunk(), est_seconds)

    def stop(self):
        with self._lock:
            self._stopped_by_user = True
            self._pending_msg = ""
            self._utt_seq = 0
            if self._timer:
                _safe_call(self._timer.cancel)
                self._timer = None
            if self._vits is not None:
                _safe_call(self._vits.stop)
            tts_ref = self._tts
            if tts_ref is not None:
                _safe_call(tts_ref.stop)

    def shutdown(self):
        with self._lock:
            self._stopped_by_user = True
            self._pending_msg = ""
            self._ready = False
            self._initializing = False
            self._utt_seq = 0
            if self._timer:
                _safe_call(self._timer.cancel)
                self._timer = None
            if self._vits is not None:
                _safe_call(self._vits.stop)
            tts_ref = self._tts
            self._tts = None
            if tts_ref is not None:
                threading.Thread(
                    target=lambda t_obj=tts_ref: (_safe_call(t_obj.stop), _safe_call(t_obj.shutdown)),
                    daemon=True,
                ).start()


class RoundedCard(BoxLayout):
    def __init__(self, bg_color=(0.08, 0.09, 0.13, 1), border_color=(0.28, 0.36, 0.50, 0.50), radius=18, **kwargs):
        super().__init__(**kwargs)
        self._radius = dp(radius)
        with self.canvas.before:
            Color(*bg_color)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._radius])
            Color(*border_color)
            self._bd = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, self._radius), width=dp(1))
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *args):
        try:
            self._bg.pos = self.pos
            self._bg.size = self.size
            self._bd.rounded_rectangle = (self.x, self.y, self.width, self.height, self._radius)
        except Exception:
            pass


class CopyableBubbleLabel(Label):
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


class TappablePhotoCard(BoxLayout):
    def __init__(self, photo_path="", display_name="", size_label="", height_dp=220, on_lock_photo=None, **kwargs):
        super().__init__(orientation="vertical", size_hint=(1, None), height=dp(height_dp), padding=[dp(8), dp(8)], spacing=dp(4), **kwargs)
        self._photo_path = photo_path
        self._display_name = display_name
        self._size_label = size_label
        self._on_lock_photo = on_lock_photo
        self._touch_down_pos = None
        self._tex = None
        self._retries = 0

        with self.canvas.before:
            Color(0.07, 0.09, 0.14, 1)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(14)])
            Color(0.35, 0.65, 0.98, 0.78)
            self._bd = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(14)), width=dp(1.2))

        self._img_view = Image(
            source="", texture=None, color=(1, 1, 1, 1), opacity=0,
            size_hint=(1, 1), allow_stretch=True, keep_ratio=True,
        )
        self.add_widget(self._img_view)

        fallback_txt = display_name or (os.path.basename(str(photo_path).split("?")[0]) if photo_path else "फ़ोटो")
        self._fallback_lbl = make_label(
            text=f"फ़ाइल: {fallback_txt} (खोलने/लॉक करने के लिए टैप करें)", font_size=11, bold=True,
            color=(0.78, 0.86, 0.98, 1), halign="center", size_hint_y=None, height=dp(22),
        )
        self.add_widget(self._fallback_lbl)
        self.bind(pos=self._sync_all, size=self._sync_all)

        Clock.schedule_once(lambda dt: self._load_and_draw_photo(), 0.08)

    def _load_and_draw_photo(self, dt=0):
        try:
            if self._tex is None:
                self._tex = _load_texture_reliable(self._photo_path, display_name=self._display_name)
            if self._tex is not None:
                self._img_view.texture = self._tex
                self._img_view.opacity = 1
                self._fallback_lbl.opacity = 0
                self._fallback_lbl.height = dp(0)
            else:
                self._img_view.opacity = 0
                self._fallback_lbl.opacity = 1
                self._fallback_lbl.height = dp(22)
                if self._retries < 6:
                    self._retries += 1
                    Clock.schedule_once(self._load_and_draw_photo, 0.30)
            self._sync_all()
        except Exception as e:
            _log_crash("LOAD_PHOTO_CARD", e)

    def _sync_all(self, *args):
        try:
            self._bg.pos = self.pos
            self._bg.size = self.size
            self._bd.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(14))
        except Exception as e:
            _log_crash("PHOTO_CARD_SYNC", e)

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self._touch_down_pos = tuple(touch.pos)
        return super().on_touch_down(touch)

    def on_touch_up(self, touch):
        if self._touch_down_pos is not None and self.collide_point(*touch.pos):
            dx = abs(touch.x - self._touch_down_pos[0])
            dy = abs(touch.y - self._touch_down_pos[1])
            self._touch_down_pos = None
            if dx < dp(24) and dy < dp(24):
                _safe_call(
                    _open_media_inner_viewer, self._photo_path, "photo", self._display_name,
                    self._photo_path, self._size_label, None, None, self._on_lock_photo,
                )
                return True
        self._touch_down_pos = None
        return super().on_touch_up(touch)


class TappableVideoCard(BoxLayout):
    def __init__(self, video_path="", display_name="", size_label="", thumb_path="", duration_label="", resolution_label="", frame_paths=None, second_frames=None, height_dp=204, **kwargs):
        super().__init__(orientation="vertical", size_hint=(1, None), height=dp(height_dp), padding=[dp(8), dp(8)], spacing=dp(4), **kwargs)
        self._video_path = video_path
        self._thumb_path = thumb_path
        self._display_name = display_name
        self._size_label = size_label
        self._duration_label = duration_label
        self._resolution_label = resolution_label
        self._frame_paths = list(frame_paths or [])
        self._second_frames = list(second_frames or [])
        self._touch_down_pos = None
        self._tex = None
        self._grabbed_once = False

        meta_parts = [x for x in (duration_label, resolution_label, size_label) if x]
        self._meta_label = " | ".join(meta_parts)

        with self.canvas.before:
            Color(0.08, 0.08, 0.14, 1)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(14)])
            Color(0.95, 0.24, 0.34, 0.78)
            self._bd = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(14)), width=dp(1.2))

        self._vid_view = Image(
            source="", texture=None, color=(1, 1, 1, 1), opacity=0,
            size_hint=(1, 1), allow_stretch=True, keep_ratio=True,
        )
        self.add_widget(self._vid_view)

        base_nm = display_name or (os.path.basename(str(video_path).split("?")[0]) if video_path else "video.mp4")
        sub_txt = f"VIDEO | {base_nm} | {self._meta_label}" if self._meta_label else f"VIDEO | {base_nm}"
        self._name_lbl = make_label(
            text=sub_txt, font_size=11, bold=True, color=(1.0, 0.75, 0.78, 1),
            halign="center", size_hint_y=None, height=dp(24),
        )
        self.add_widget(self._name_lbl)
        self.bind(pos=self._sync_all, size=self._sync_all)
        Clock.schedule_once(lambda dt: self._load_and_draw_thumb(), 0.16)

    def _pick_thumb_candidate(self):
        cands = []
        if _valid_local_image(self._thumb_path):
            cands.append(self._thumb_path)
        for sf in self._second_frames:
            if isinstance(sf, dict) and _valid_local_image(sf.get("path", "")):
                cands.append(sf["path"])
        for fp in self._frame_paths:
            if _valid_local_image(fp):
                cands.append(fp)
        for c in cands:
            rp = c[7:] if str(c).startswith("file://") else c
            if _valid_local_image(rp):
                return rp
        return ""

    def _load_and_draw_thumb(self, dt=0):
        cand = self._pick_thumb_candidate()
        if cand:
            tex = _load_texture_reliable(cand, display_name=self._display_name)
            if tex is not None:
                self._tex = tex
                self._vid_view.texture = tex
                self._vid_view.opacity = 1
                self._sync_all()
                return

        if not self._grabbed_once and _has_media_ref(self._video_path):
            self._grabbed_once = True

            def _bg_one_frame(v_ref=self._video_path, v_nm=self._display_name):
                frames = _extract_video_preview_frames(v_ref, display_name=v_nm, max_frames=1)
                if frames and _valid_local_image(frames[0].get("path", "")):
                    f_path = frames[0]["path"]

                    def _apply_one(dt2, p=f_path):
                        self._thumb_path = p
                        self._frame_paths = [p]
                        tex = _load_texture_reliable(p, display_name=self._display_name)
                        if tex is not None:
                            self._tex = tex
                            self._vid_view.texture = tex
                            self._vid_view.opacity = 1
                        self._sync_all()

                    Clock.schedule_once(_apply_one, 0)

            threading.Thread(target=_bg_one_frame, daemon=True).start()
        self._sync_all()

    def _sync_all(self, *args):
        try:
            self._bg.pos = self.pos
            self._bg.size = self.size
            self._bd.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(14))
        except Exception as e:
            _log_crash("VIDEO_CARD_SYNC", e)

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self._touch_down_pos = tuple(touch.pos)
        return super().on_touch_down(touch)

    def on_touch_up(self, touch):
        if self._touch_down_pos is not None and self.collide_point(*touch.pos):
            dx = abs(touch.x - self._touch_down_pos[0])
            dy = abs(touch.y - self._touch_down_pos[1])
            self._touch_down_pos = None
            if dx < dp(24) and dy < dp(24):
                _safe_call(
                    _open_media_inner_viewer, self._video_path, "video", self._display_name,
                    self._pick_thumb_candidate() or self._thumb_path, self._meta_label,
                    self._frame_paths, self._second_frames, None,
                )
                return True
        self._touch_down_pos = None
        return super().on_touch_up(touch)


class MessageCard(BoxLayout):
    def __init__(
        self, text="", is_user=False, image_path="", media_kind="", media_name="",
        attachments=None, show_caption=False, allow_download=False, on_download=None,
        on_more_media=None, on_lock_photo=None, **kwargs,
    ):
        super().__init__(
            orientation="vertical", size_hint_y=None, height=dp(34),
            padding=[dp(4), dp(2)], spacing=dp(6), **kwargs,
        )

        items = list(attachments or [])
        if not items and (image_path or media_name):
            items.append({
                "kind": "video" if media_kind == "video" else "photo",
                "name": media_name or (os.path.basename(str(image_path).split("?")[0]) if image_path else "photo.jpg"),
                "path": image_path, "size_label": "", "thumb_path": "",
                "duration_label": "", "resolution_label": "", "frame_paths": [], "second_frames": [],
            })

        primary_media_path = ""
        primary_media_kind = ""
        has_visual = False

        for it in items:
            kind = "video" if it.get("kind") == "video" else "photo"
            p = str(it.get("path") or "").strip()
            nm = str(it.get("name") or "").strip()
            sz_lbl = str(it.get("size_label") or "").strip()
            th_p = str(it.get("thumb_path") or "").strip()
            dur_lbl = str(it.get("duration_label") or "").strip()
            res_lbl = str(it.get("resolution_label") or "").strip()
            f_paths = list(it.get("frame_paths") or [])
            s_frames = list(it.get("second_frames") or [])
            if not primary_media_path and p:
                primary_media_path = p
                primary_media_kind = kind

            if kind == "photo" and (p or th_p or nm):
                effective_photo = p if _has_media_ref(p) else th_p
                self.add_widget(TappablePhotoCard(
                    photo_path=effective_photo, display_name=nm, size_label=sz_lbl,
                    height_dp=220, on_lock_photo=on_lock_photo,
                ))
                has_visual = True
            elif kind == "video" and (p or nm):
                self.add_widget(TappableVideoCard(
                    video_path=p, display_name=nm, size_label=sz_lbl, thumb_path=th_p,
                    duration_label=dur_lbl, resolution_label=res_lbl, frame_paths=f_paths,
                    second_frames=s_frames, height_dp=204,
                ))
                has_visual = True

        clean = _ui_safe_text(_safe_call(RedxChip.clip_safe, text, RedxChip.MAX_RENDER_CHARS) or text)
        if not clean and not has_visual:
            clean = "REDX"

        if clean and (bool(show_caption) or not has_visual):
            lines_est = max(1, sum(max(1, math.ceil(len(ln) / 26.0)) for ln in clean.split("\n")))
            box_h = max(dp(26), dp(23) * lines_est + dp(8))
            use_markup = FONT_READY and (HINDI_FONT_NAME != ENGLISH_FONT_NAME)
            lbl_kw = {
                "text": _to_mixed_markup(clean) if use_markup else clean,
                "markup": use_markup,
                "copy_text": clean,
                "font_size": dp(15.5),
                "bold": not is_user,
                "color": (0.76, 0.90, 1.0, 1) if is_user else (0.98, 0.96, 0.96, 1),
                "halign": "right" if is_user else "left",
                "valign": "top",
                "size_hint_y": None,
                "height": box_h,
            }
            if FONT_READY:
                lbl_kw["font_name"] = ENGLISH_FONT_NAME
            txt_lbl = CopyableBubbleLabel(**lbl_kw)
            txt_lbl.bind(size=lambda inst, s: setattr(inst, "text_size", (max(dp(40), s[0]), None)))
            txt_lbl.bind(texture_size=lambda inst, ts: (setattr(inst, "height", max(dp(26), ts[1] + dp(6))), self._recompute_height()))
            self.add_widget(txt_lbl)

        can_download = (
            (not is_user)
            and bool(allow_download)
            and callable(on_download)
            and _valid_file(primary_media_path)
            and not str(primary_media_path).startswith("content://")
        )
        if can_download:
            dl_btn = PillButton(
                text="डाउनलोड / Gallery में सेव", width=168, height=34,
                bg=(0.13, 0.24, 0.42, 1), border=(0.35, 0.65, 0.98, 0.65), font_size=11, radius=17,
            )

            def _do_dl(btn):
                try:
                    saved = on_download(clean, primary_media_path, primary_media_kind)
                    btn.set_label("Saved" if saved else "डाउनलोड / Gallery में सेव")
                except Exception:
                    pass

            dl_btn.bind(on_release=_do_dl)
            row_dl = BoxLayout(size_hint_y=None, height=dp(34))
            row_dl.add_widget(dl_btn)
            row_dl.add_widget(BoxLayout())
            self.add_widget(row_dl)

        self._recompute_height()

    def _recompute_height(self, *args):
        if not self.children:
            self.height = dp(30)
            return
        total = dp(4) + dp(6) * (len(self.children) - 1)
        for ch in self.children:
            total += max(dp(20), float(ch.height or 0))
        self.height = max(dp(30), total)


class ThinkingRow(BoxLayout):
    def __init__(self, work_label="REDX लोड हो रहा है...", **kwargs):
        super().__init__(orientation="horizontal", size_hint_y=None, height=dp(38), padding=[dp(10), dp(2)], spacing=dp(6), **kwargs)
        self.dots = FloatingDots()
        self.add_widget(self.dots)
        self.lbl = make_label(text=work_label, font_size=12, bold=True, color=(1.0, 0.72, 0.76, 1), size_hint_y=None, height=dp(34))
        self.add_widget(self.lbl)
        self.add_widget(BoxLayout())

    def cleanup(self):
        _safe_call(self.dots.stop_spin)


class SideChatRow(BoxLayout):
    def __init__(self, card, is_user=False, **kwargs):
        super().__init__(orientation="horizontal", size_hint_y=None, height=card.height, **kwargs)
        card.size_hint_x = 0.82
        if is_user:
            self.add_widget(BoxLayout(size_hint_x=0.18))
            self.add_widget(card)
        else:
            self.add_widget(card)
            self.add_widget(BoxLayout(size_hint_x=0.18))
        card.bind(height=lambda inst, val: setattr(self, "height", val))


class AttachmentChipCard(RoundedCard):
    def __init__(self, item, on_remove, **kwargs):
        super().__init__(
            bg_color=(0.08, 0.11, 0.18, 1), border_color=(0.85, 0.22, 0.30, 0.65),
            radius=12, orientation="horizontal", size_hint=(None, None),
            size=(dp(142), dp(62)), padding=[dp(6), dp(5)], spacing=dp(4), **kwargs,
        )
        kind = "video" if item.get("kind") == "video" else "photo"
        sz_lbl = item.get("size_label", "")
        dur_lbl = item.get("duration_label", "")
        nm = item.get("name", "")
        prefix = "Photo" if kind == "photo" else "Video"
        extra = " | ".join([x for x in (dur_lbl, sz_lbl) if x])
        chip_txt = f"{prefix} | {extra}" if extra else f"{prefix}\n{nm[:12]}"
        lbl_col = (0.45, 0.78, 1.0, 1) if kind == "photo" else (1.0, 0.32, 0.40, 1)
        play_lbl = make_label(text=chip_txt, font_size=10, bold=True, color=lbl_col, size_hint_y=None, height=dp(48))
        play_lbl.size_hint_x = None
        play_lbl.width = dp(86)
        self.add_widget(play_lbl)
        self.add_widget(BoxLayout())

        rm_btn = PillButton(
            text="हटाएँ", width=36, height=26,
            bg=(0.65, 0.10, 0.16, 1), border=(1.0, 0.35, 0.42, 0.80), font_size=10, radius=13,
        )
        rm_btn.bind(on_release=lambda b: on_remove(item))
        self.add_widget(rm_btn)


class _FallbackBridge:
    is_paused = False
    last_output_path = ""
    def set_app_foreground(self, f): pass
    def is_app_foreground(self): return True
    def set_media(self, **kw): pass
    def clear_media(self): pass
    def has_saveable_media(self, **kw): return True
    def prepare_speech(self, t): return ""
    def next_speech_chunk(self): return ""
    def stop_speech(self): self.is_paused = True
    def resume_speech(self): self.is_paused = False; return ""
    def ask(self, text): return ""
    def ask_brain(self, **kw): return ""
    def download_media_or_script(self, **kw): return ""
    def save_notes(self): pass


class _FallbackSpeaker:
    def speak_chunk(self, *a, **kw): pass
    def stop(self): pass
    def shutdown(self): pass


class RedxScreen(FloatLayout):
    def __init__(self, fresh_start=False, **kwargs):
        super().__init__(**kwargs)
        self._busy = False
        self._job_gen = 0
        self._job_timeout_ev = None
        self._thinking_row = None
        self._pending_media = []
        self._req_media = 9931
        self._req_mic = 9932
        self._speaking_active = False
        self._speech_paused = False
        self._speech_chunks = []
        self._speech_idx = 0
        self._last_spoken_chunk = ""
        self._retry_timer = None
        self._queued_job = None
        self._active_session_id = f"chat_{int(time.time() * 1000)}"
        self._google_cfg = _resolve_all_keys_config()

        self.ultra_voice = RedxUltraVoiceEngine(storage_dir=_app_dir())
        self.cast_mgr = CastAndStyleManager()
        self.unlimited_brain = RedxUnlimitedBrain(self._google_cfg, cast_mgr=self.cast_mgr, ultra_voice=self.ultra_voice)
        self.vits_engine = VitsEngine(
            vits_url=self._google_cfg.get("vits_url", ""),
            vits_model=self._google_cfg.get("vits_model", ""),
            speaker_id=self._google_cfg.get("vits_speaker", "0"),
        )
        self.bg_keeper = RedxBackgroundKeeper()
        self._speech_recognizer = None
        self._recog_listener = None
        self._mic_listening = False

        self.brain = None
        self.bridge = _FallbackBridge()
        self.speaker = HindiSpeaker(
            on_done_chunk=self._auto_continue_speech,
            vits_engine=self.vits_engine,
            ultra_voice=self.ultra_voice,
        )
        self.notif = AndroidNotificationHelper()

        self._sessions_file = os.path.join(_app_dir(), "redx_sessions.json")
        self._backup_file = os.path.join(_app_dir(), "redx_full_backup.json")
        self._sessions = self._load_sessions()

        self._build()
        self._bind_system()

        if fresh_start:
            self._start_new_chat()
        else:
            start_id = self._sessions[0]["id"] if self._sessions else f"chat_{int(time.time())}"
            self._load_session_into_feed(start_id)

        Clock.schedule_once(lambda dt: self._init_runtime_services(), 0.12)
        Clock.schedule_once(lambda dt: self._consume_notification_entry(), 0.35)

    def _init_runtime_services(self):
        try:
            if self.cast_mgr is None:
                self.cast_mgr = CastAndStyleManager()
        except Exception as e:
            _log_crash("CAST_INIT", e)

        try:
            if callable(ExternalRedxBrain):
                cfg = self._google_cfg
                init_attempts = [
                    lambda: ExternalRedxBrain(
                        memory_path=os.path.join(_app_dir(), "redx_memory.json"),
                        api_key=cfg["api_key"],
                        tts_api_key=cfg["tts_api_key"],
                        model=cfg["model"],
                        endpoint=cfg["endpoint"],
                        audio_dir=os.path.join(_app_dir(), "redx_audio"),
                        cast_state=self.cast_mgr.state if self.cast_mgr else None,
                    ),
                    lambda: ExternalRedxBrain(
                        memory_path=os.path.join(_app_dir(), "redx_memory.json"),
                        api_key=cfg["api_key"],
                        tts_api_key=cfg["tts_api_key"],
                        model=cfg["model"],
                        endpoint=cfg["endpoint"],
                        audio_dir=os.path.join(_app_dir(), "redx_audio"),
                    ),
                    lambda: ExternalRedxBrain(
                        memory_path=os.path.join(_app_dir(), "redx_memory.json"),
                        api_key=cfg["api_key"],
                        model=cfg["model"],
                        endpoint=cfg["endpoint"],
                    ),
                    lambda: ExternalRedxBrain(),
                ]
                for attempt in init_attempts:
                    try:
                        b_obj = attempt()
                        if b_obj is not None:
                            self.brain = b_obj
                            break
                    except TypeError:
                        continue
        except Exception as e:
            _log_crash("BRAIN_INIT", e)
            self.brain = None

        if self.brain is not None:
            for attr, val in (
                ("api_key", self._google_cfg["api_key"]),
                ("gemini_api_key", self._google_cfg["api_key"]),
                ("tts_api_key", self._google_cfg["tts_api_key"]),
                ("google_tts_key", self._google_cfg["tts_api_key"]),
                ("vits_url", self._google_cfg["vits_url"]),
                ("vits_model", self._google_cfg["vits_model"]),
                ("openai_key", self._google_cfg["openai_key"]),
                ("groq_key", self._google_cfg["groq_key"]),
                ("openrouter_key", self._google_cfg["openrouter_key"]),
                ("model", self._google_cfg["model"]),
                ("endpoint", self._google_cfg["endpoint"]),
                ("ssl_context", _SSL_CTX),
            ):
                if val and hasattr(self.brain, attr) and not getattr(self.brain, attr):
                    _safe_call(setattr, self.brain, attr, val)

        try:
            if callable(RedxBridge):
                bridge_attempts = [
                    lambda: RedxBridge(
                        brain=self.brain,
                        cast_mgr=self.cast_mgr,
                        memory_path=os.path.join(_app_dir(), "redx_bridge_state.json"),
                        media_dir=os.path.join(_app_dir(), "redx_media"),
                        audio_dir=os.path.join(_app_dir(), "redx_audio"),
                    ),
                    lambda: RedxBridge(
                        brain=self.brain,
                        memory_path=os.path.join(_app_dir(), "redx_bridge_state.json"),
                        media_dir=os.path.join(_app_dir(), "redx_media"),
                        audio_dir=os.path.join(_app_dir(), "redx_audio"),
                    ),
                    lambda: RedxBridge(self.brain),
                    lambda: RedxBridge(),
                ]
                for b_attempt in bridge_attempts:
                    try:
                        br_obj = b_attempt()
                        if br_obj is not None:
                            self.bridge = br_obj
                            break
                    except TypeError:
                        continue
        except Exception as e:
            _log_crash("BRIDGE_INIT", e)
            self.bridge = _FallbackBridge()

        if self.bridge is not None and self.brain is not None and getattr(self.bridge, "brain", None) is None:
            _safe_call(setattr, self.bridge, "brain", self.brain)

        try:
            if not isinstance(self.speaker, HindiSpeaker):
                self.speaker = HindiSpeaker(
                    on_done_chunk=self._auto_continue_speech,
                    vits_engine=self.vits_engine,
                    ultra_voice=self.ultra_voice,
                )
            _safe_call(self.speaker._setup)
        except Exception as e:
            _log_crash("SPEAKER_INIT", e)
            self.speaker = _FallbackSpeaker()

    def _lock_photo_character(self, photo_ref, display_name=""):
        if not photo_ref:
            return
        if self.cast_mgr is not None:
            _safe_call(self.cast_mgr.lock_primary_photo, photo_ref)
        if self.brain is not None and hasattr(self.brain, "lock_photo"):
            _safe_call(self.brain.lock_photo, photo_ref)
        if self.bridge is not None and hasattr(self.bridge, "lock_photo"):
            _safe_call(self.bridge.lock_photo, photo_ref)
        self._export_json_backup(silent=True)
        self._push_message(
            f"फ़ोटो ({display_name or 'photo.jpg'}) लॉक हो गई।",
            is_user=False, speak=True, allow_download=False,
        )

    def _export_json_backup(self, silent=False):
        try:
            payload = {
                "app": "REDX",
                "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "cast_lock": self.cast_mgr.state if self.cast_mgr else {},
                "sessions": self._sessions[:12],
            }
            with open(self._backup_file, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            if not silent:
                self._push_message(f"JSON बैकअप सेव हो गया है ({self._backup_file})।", is_user=False, speak=True, allow_download=False)
            return self._backup_file
        except Exception as e:
            _log_crash("EXPORT_JSON_BACKUP", e)
            if not silent:
                self._push_message("JSON बैकअप सेव करने में दिक्कत आई।", is_user=False, speak=False, allow_download=False)
            return ""

    def _restore_json_backup(self):
        try:
            if not os.path.isfile(self._backup_file):
                self._push_message("कोई सेव किया हुआ JSON बैकअप नहीं मिला।", is_user=False, speak=False, allow_download=False)
                return
            with open(self._backup_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                if isinstance(data.get("cast_lock"), dict) and self.cast_mgr is not None:
                    self.cast_mgr.state = data["cast_lock"]
                    self.cast_mgr.save()
                if isinstance(data.get("sessions"), list) and data["sessions"]:
                    self._sessions = data["sessions"][:12]
                    self._save_sessions()
                    self._load_session_into_feed(self._sessions[0]["id"])
                self._push_message("JSON बैकअप रिस्टोर हो गया है।", is_user=False, speak=True, allow_download=False)
        except Exception as e:
            _log_crash("RESTORE_JSON_BACKUP", e)
            self._push_message("JSON बैकअप रिस्टोर करने में दिक्कत आई।", is_user=False, speak=False, allow_download=False)

    def _split_speech_chunks(self, text):
        clean = " ".join(_ui_safe_text(text).split()).strip()
        if not clean:
            return []
        parts = re.split(r"(?<=[।.!?])\s+", clean)
        chunks = []
        for p in parts:
            p = p.strip()
            if not p:
                continue
            if len(p) <= 220:
                chunks.append(p)
            else:
                for i in range(0, len(p), 220):
                    sub = p[i:i + 220].strip()
                    if sub:
                        chunks.append(sub)
        return chunks or [clean[:1200]]

    def _start_speech_from_text(self, text):
        try:
            if _is_call_active():
                return
            if self.ultra_voice is not None:
                _safe_call(self.ultra_voice.plan_speech_params, text)
            chunks = self._split_speech_chunks(text)
            if not chunks:
                return
            self._speech_chunks = chunks
            self._speech_idx = 0
            self._speech_paused = False
            self._speaking_active = True
            _safe_call(setattr, self.bridge, "is_paused", False)
            if hasattr(self, "stop_btn") and self.stop_btn is not None:
                self.stop_btn.set_label("Stop")
            first = self._speech_chunks[0]
            self._last_spoken_chunk = first
            self._speech_idx = 1
            if self.speaker is not None:
                self.speaker.speak_chunk(first, auto_next=True)
        except Exception as e:
            _log_crash("START_SPEECH", e)

    def _consume_notification_entry(self):
        payload = _safe_call(self.notif.consume_opened_notification_payload) or ""
        if payload:
            self._push_message(
                f"नोटिफिकेशन: {payload}" if not payload.startswith("नोटिफिकेशन") else payload,
                is_user=False, speak=False, allow_download=False,
            )

    def _clear_job_timeout(self):
        if self._job_timeout_ev is not None:
            _safe_call(self._job_timeout_ev.cancel)
            self._job_timeout_ev = None

    def _force_reset_busy(self, msg="दोबारा भेजें।"):
        self._clear_job_timeout()
        self._queued_job = None
        if self._retry_timer is not None:
            _safe_call(self._retry_timer.cancel)
            self._retry_timer = None
        _safe_call(self.notif.clear_ongoing_work)
        _safe_call(self._hide_thinking)
        self._busy = False
        if msg:
            _safe_call(self._push_message, msg, is_user=False, speak=False, allow_download=False)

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
                            for m in list(s.get("messages") or [])[-24:]:
                                if isinstance(m, dict):
                                    clean_atts = []
                                    for a in list(m.get("attachments") or [])[:16]:
                                        if isinstance(a, dict) and _has_media_ref(a.get("path", "")):
                                            ak = "video" if a.get("kind") == "video" else "photo"
                                            th = str(a.get("thumb_path") or "").strip()
                                            clean_atts.append({
                                                "kind": ak,
                                                "name": _friendly_media_name(a.get("name", ""), ak),
                                                "path": a.get("path", ""),
                                                "size_bytes": int(a.get("size_bytes", 0) or 0),
                                                "size_label": str(a.get("size_label", "") or ""),
                                                "thumb_path": th if _valid_local_image(th) else "",
                                                "duration_label": str(a.get("duration_label") or ""),
                                                "resolution_label": str(a.get("resolution_label") or ""),
                                                "frame_paths": [fp for fp in list(a.get("frame_paths") or [])[:MAX_PREVIEW_FRAMES] if _valid_local_image(fp)],
                                                "second_frames": [
                                                    sf for sf in list(a.get("second_frames") or [])[:MAX_PREVIEW_FRAMES]
                                                    if isinstance(sf, dict) and _valid_local_image(sf.get("path", ""))
                                                ],
                                            })
                                    ip = m.get("image_path", "") if _has_media_ref(m.get("image_path", "")) else ""
                                    mk = "video" if m.get("media_kind") == "video" else ("photo" if m.get("media_kind") == "photo" else "")
                                    is_u = bool(m.get("is_user", False))
                                    msgs.append({
                                        "text": _ui_safe_text(m.get("text", ""))[:2000],
                                        "is_user": is_u,
                                        "image_path": ip,
                                        "media_kind": mk,
                                        "media_name": _friendly_media_name(m.get("media_name", ""), mk or "photo"),
                                        "attachments": clean_atts,
                                        "show_caption": bool(m.get("show_caption", False)),
                                        "allow_download": False if is_u else bool(m.get("allow_download", False)),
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
        return [{
            "id": f"chat_{int(time.time())}",
            "title": "नई चैट",
            "lines": [],
            "messages": [{"text": "REDX तैयार है।", "is_user": False}],
        }]

    def _save_sessions(self):
        try:
            trimmed = []
            for s in self._sessions[:12]:
                trimmed.append({
                    "id": s.get("id"),
                    "title": _ui_safe_text(s.get("title") or "चैट")[:26],
                    "lines": list(s.get("lines") or [])[-20:],
                    "messages": list(s.get("messages") or [])[-24:],
                })
            tmp_file = f"{self._sessions_file}.tmp"
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(trimmed, f, ensure_ascii=False)
            os.replace(tmp_file, self._sessions_file)
        except Exception as e:
            _log_crash("SAVE_SESSIONS", e)

    def _get_current_session(self):
        for s in self._sessions:
            if s.get("id") == self._active_session_id:
                return s
        s = {"id": self._active_session_id, "title": "नई चैट", "lines": [], "messages": []}
        self._sessions.insert(0, s)
        return s

    def _record_session_message(self, text="", is_user=False, image_path="", media_kind="", media_name="", attachments=None, show_caption=False, allow_download=False):
        s = self._get_current_session()
        clean_t = _ui_safe_text(text)[:2000]
        if is_user and clean_t:
            s["title"] = clean_t[:26]
            lines = list(s.get("lines") or [])
            if clean_t not in lines:
                lines.append(clean_t[:60])
            s["lines"] = lines[-20:]

        safe_atts = []
        for a in list(attachments or [])[:16]:
            if isinstance(a, dict) and _has_media_ref(a.get("path", "")):
                ak = "video" if a.get("kind") == "video" else "photo"
                th = str(a.get("thumb_path") or "").strip()
                safe_atts.append({
                    "kind": ak,
                    "name": _friendly_media_name(a.get("name", ""), ak),
                    "path": a.get("path", ""),
                    "size_bytes": int(a.get("size_bytes", 0) or 0),
                    "size_label": str(a.get("size_label", "") or ""),
                    "thumb_path": th if _valid_local_image(th) else "",
                    "duration_label": str(a.get("duration_label") or ""),
                    "resolution_label": str(a.get("resolution_label") or ""),
                    "frame_paths": [fp for fp in list(a.get("frame_paths") or [])[:MAX_PREVIEW_FRAMES] if _valid_local_image(fp)],
                    "second_frames": [
                        sf for sf in list(a.get("second_frames") or [])[:MAX_PREVIEW_FRAMES]
                        if isinstance(sf, dict) and _valid_local_image(sf.get("path", ""))
                    ],
                })

        mk = "video" if media_kind == "video" else ("photo" if media_kind == "photo" else "")
        s.setdefault("messages", []).append({
            "text": clean_t,
            "is_user": bool(is_user),
            "image_path": image_path if _has_media_ref(image_path) else "",
            "media_kind": mk,
            "media_name": _friendly_media_name(media_name, mk or "photo"),
            "attachments": safe_atts,
            "show_caption": bool(show_caption),
            "allow_download": False if is_user else bool(allow_download),
        })
        s["messages"] = s["messages"][-24:]
        self._save_sessions()

    def _load_session_into_feed(self, session_id, focus_line=""):
        self._active_session_id = session_id
        self.feed.clear_widgets()
        s = self._get_current_session()
        msgs = s.get("messages") or [{"text": "REDX तैयार है।", "is_user": False}]
        for m in msgs:
            is_u = bool(m.get("is_user", False))
            self._push_message(
                text=m.get("text", ""), is_user=is_u, image_path=m.get("image_path", ""),
                media_kind=m.get("media_kind", ""), media_name=m.get("media_name", ""),
                attachments=m.get("attachments"), show_caption=bool(m.get("show_caption", False)),
                speak=False, allow_download=(False if is_u else bool(m.get("allow_download", False))),
                persist=False,
            )
        if focus_line:
            self.txt_input.text = focus_line
            _safe_call(setattr, self.txt_input, "cursor", (len(self.txt_input.text), 0))
        Clock.schedule_once(self._scroll_end, 0.08)

    def _start_new_chat(self):
        new_id = f"chat_{int(time.time() * 1000)}"
        self._active_session_id = new_id
        self._sessions.insert(0, {
            "id": new_id, "title": "नई चैट", "lines": [],
            "messages": [{"text": "REDX तैयार है।", "is_user": False}],
        })
        self._sessions = self._sessions[:12]
        self._save_sessions()
        self._load_session_into_feed(new_id)

    def _delete_session(self, target_id):
        remaining = [s for s in self._sessions if s.get("id") != target_id]
        if not remaining:
            remaining = [{
                "id": f"chat_{int(time.time() * 1000)}", "title": "नई चैट", "lines": [],
                "messages": [{"text": "REDX तैयार है।", "is_user": False}],
            }]
        self._sessions = remaining[:12]
        self._save_sessions()
        if self._active_session_id == target_id:
            self._load_session_into_feed(self._sessions[0]["id"])

    def _open_history_drawer(self, btn=None):
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=[dp(10), dp(10)])
        new_b = PillButton(text="+ नई चैट", height=38, bg=(0.55, 0.11, 0.17, 1), border=(1.0, 0.30, 0.38, 0.75), font_size=12, radius=16)

        io_row = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(8))
        bak_b = PillButton(text="JSON Backup", height=34, bg=(0.12, 0.20, 0.32, 1), border=(0.40, 0.65, 0.95, 0.65), font_size=11, radius=14)
        bak_b.bind(on_release=lambda b: (self._export_json_backup(silent=False), _safe_call(pop.dismiss)))
        res_b = PillButton(text="JSON Restore", height=34, bg=(0.14, 0.24, 0.18, 1), border=(0.35, 0.80, 0.50, 0.65), font_size=11, radius=14)
        res_b.bind(on_release=lambda b: (self._restore_json_backup(), _safe_call(pop.dismiss)))
        io_row.add_widget(bak_b)
        io_row.add_widget(res_b)

        list_scroll = ScrollView(do_scroll_x=False, bar_width=dp(2))
        list_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        list_box.bind(minimum_height=list_box.setter("height"))

        pop = Popup(title="REDX | सेव बातचीत व बैकअप", content=box, size_hint=(0.90, 0.78), background_color=(0.05, 0.06, 0.09, 1))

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

                saved_lines = list(s.get("lines") or [])[-4:]
                for ln in saved_lines:
                    ln_btn = PillButton(
                        text=f"-> {ln}", height=30,
                        bg=(0.08, 0.09, 0.13, 1), border=(0.28, 0.34, 0.46, 0.45), font_size=11, radius=12,
                    )
                    ln_btn.bind(on_release=lambda b, target_id=sid, line_txt=ln: (self._load_session_into_feed(target_id, focus_line=line_txt), _safe_call(pop.dismiss)))
                    row_wrap.add_widget(ln_btn)

                row_wrap.height = dp(36) + (dp(34) * len(saved_lines))
                list_box.add_widget(row_wrap)

        new_b.bind(on_release=lambda b: (self._start_new_chat(), _safe_call(pop.dismiss)))
        box.add_widget(new_b)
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
                            is_user=False, speak=True, allow_download=False,
                        ),
                        0.08,
                    )
        except Exception:
            pass

    def _on_kb(self, win, kh):
        try:
            k = float(kh or 0)
            self.main_col.padding = [dp(10), dp(10), dp(10), max(dp(18), k + dp(18))] if k > dp(35) else [dp(10), dp(10), dp(10), dp(14)]
            Clock.schedule_once(self._scroll_end, 0.08)
        except Exception:
            pass

    def _scroll_end(self, dt=0):
        _safe_call(self.feed.do_layout)
        _safe_call(setattr, self.scroll, "scroll_y", 0)

    def _show_thinking(self, work_label="REDX लोड हो रहा है..."):
        self._hide_thinking()
        row = ThinkingRow(work_label=work_label)
        self._thinking_row = row
        self.feed.add_widget(row)
        _safe_call(self.notif.show_ongoing_work, "REDX", work_label)
        Clock.schedule_once(self._scroll_end, 0.06)

    def _hide_thinking(self):
        if self._thinking_row is not None:
            _safe_call(self._thinking_row.cleanup)
            _safe_call(self.feed.remove_widget, self._thinking_row)
            self._thinking_row = None

    def _auto_continue_speech(self):
        try:
            if _is_call_active():
                self._speaking_active = False
                _safe_call(self.speaker.stop)
                return
            if not self._speaking_active or self._speech_paused or getattr(self.bridge, "is_paused", False):
                return
            if self._speech_idx < len(self._speech_chunks):
                nxt = self._speech_chunks[self._speech_idx]
                self._speech_idx += 1
                self._last_spoken_chunk = nxt
                _safe_call(self.speaker.speak_chunk, nxt, auto_next=True)
                return
            self._speaking_active = False
        except Exception as e:
            _log_crash("AUTO_SPEECH", e)

    def _toggle_stop_resume(self, btn=None):
        try:
            if self._busy:
                self._job_gen += 1
                self._force_reset_busy("रोक दिया गया।")
                if hasattr(self, "stop_btn") and self.stop_btn is not None:
                    self.stop_btn.set_label("Stop")
                return

            bridge_paused = bool(getattr(self.bridge, "is_paused", False))
            if not self._speech_paused and not bridge_paused:
                self._speech_paused = True
                self._speaking_active = False
                _safe_call(self.speaker.stop)
                _safe_call(self.bridge.stop_speech)
                if self._speech_idx > 0:
                    self._speech_idx -= 1
                if hasattr(self, "stop_btn") and self.stop_btn is not None:
                    self.stop_btn.set_label("Resume")
            else:
                self._speech_paused = False
                _safe_call(setattr, self.bridge, "is_paused", False)
                if hasattr(self, "stop_btn") and self.stop_btn is not None:
                    self.stop_btn.set_label("Stop")
                if self._speech_chunks:
                    if self._speech_idx < 0:
                        self._speech_idx = 0
                    if self._speech_idx >= len(self._speech_chunks):
                        self._speech_idx = len(self._speech_chunks) - 1
                    nxt = self._speech_chunks[self._speech_idx]
                    self._speech_idx += 1
                    self._last_spoken_chunk = nxt
                    self._speaking_active = True
                    _safe_call(self.speaker.speak_chunk, nxt, auto_next=True)
                    return
                nxt = self._last_spoken_chunk or ""
                if nxt and not _is_call_active():
                    self._speaking_active = True
                    _safe_call(self.speaker.speak_chunk, nxt, auto_next=True)
        except Exception as e:
            _log_crash("TOGGLE_STOP_RESUME", e)

    def _download_item(self, text_val, media_path="", media_kind=""):
        if not _valid_file(media_path) or str(media_path).startswith("content://"):
            return ""
        saved_path = _safe_call(
            self.bridge.download_media_or_script,
            text=text_val, media_path=media_path, media_kind=media_kind,
        ) or ""
        if not saved_path and _valid_file(media_path):
            saved_path = _save_file_to_android_gallery(media_path, media_kind=media_kind)
        if saved_path:
            self._push_message("गैलरी में सेव हो गया।", is_user=False, speak=True, allow_download=False)
        return saved_path

    def _sync_bridge_media(self):
        try:
            atts_copy = list(self._pending_media)
            if not atts_copy:
                _safe_call(self.bridge.clear_media)
                return
            first = atts_copy[0]
            f_kind = "video" if first.get("kind") == "video" else "photo"
            f_path = first.get("path", "")
            if f_kind == "photo" and _valid_local_image(f_path):
                if self.brain is not None and hasattr(self.brain, "lock_photo"):
                    _safe_call(self.brain.lock_photo, f_path)
                if self.cast_mgr is not None:
                    _safe_call(self.cast_mgr.lock_primary_photo, f_path)
                if self.bridge is not None and hasattr(self.bridge, "lock_photo"):
                    _safe_call(self.bridge.lock_photo, f_path)
            try:
                self.bridge.set_media(
                    path=f_path, name=first.get("name", ""), kind=f_kind,
                    thumb_path=first.get("thumb_path", ""), attachments=atts_copy,
                )
            except TypeError:
                _safe_call(self.bridge.set_media, path=f_path, name=first.get("name", ""), kind=f_kind)
        except Exception as e:
            _log_crash("SYNC_BRIDGE_MEDIA", e)

    def _refresh_attach_tray(self):
        try:
            self.attach_list.clear_widgets()
            if not self._pending_media:
                self.attach_tray.height = dp(0)
                self.attach_tray.opacity = 0
                self._sync_bridge_media()
                return
            self.attach_tray.opacity = 1
            self.attach_tray.height = dp(70)
            for it in self._pending_media:
                self.attach_list.add_widget(AttachmentChipCard(item=it, on_remove=self._remove_single_attachment))
            self._sync_bridge_media()
        except Exception as e:
            _log_crash("REFRESH_ATTACH_TRAY", e)

    def _remove_single_attachment(self, target_item):
        self._pending_media = [x for x in self._pending_media if x is not target_item]
        self._refresh_attach_tray()

    def _add_attachment_item(self, kind, raw_name, path, size_bytes=0):
        try:
            if not _has_media_ref(path):
                return
            norm_kind = "video" if str(kind or "").lower() == "video" else "photo"
            photo_count = sum(1 for x in self._pending_media if x.get("kind") == "photo")
            video_count = sum(1 for x in self._pending_media if x.get("kind") == "video")

            if norm_kind == "video":
                while video_count >= MAX_VIDEOS:
                    for idx_rm, existing in enumerate(self._pending_media):
                        if existing.get("kind") == "video":
                            self._pending_media.pop(idx_rm)
                            video_count -= 1
                            break
            else:
                while photo_count >= MAX_PHOTOS:
                    for idx_rm, existing in enumerate(self._pending_media):
                        if existing.get("kind") == "photo":
                            self._pending_media.pop(idx_rm)
                            photo_count -= 1
                            break

            idx = len(self._pending_media) + 1
            clean_n = _friendly_media_name(raw_name, kind=norm_kind, idx=idx)
            final_path = str(path).strip()
            final_size = int(size_bytes or 0)
            thumb_p = final_path if (norm_kind == "photo" and _valid_local_image(final_path)) else ""

            item_entry = {
                "kind": norm_kind, "name": clean_n, "path": final_path,
                "size_bytes": final_size, "size_label": _format_bytes_human(final_size),
                "thumb_path": thumb_p, "duration_ms": 0, "duration_label": "",
                "width": 0, "height": 0, "resolution_label": "",
                "frame_paths": [], "second_frames": [],
            }
            self._pending_media.append(item_entry)
            self._refresh_attach_tray()

            def _bg_prepare(entry_ref=item_entry, v_ref=final_path, v_name=clean_n, v_kind=norm_kind):
                try:
                    mat_p, mat_sz = _materialize_media_to_cache(v_ref, kind=v_kind, display_name=v_name)
                    v_info = _inspect_video_full_access(mat_p or v_ref, display_name=v_name) if v_kind == "video" else {}

                    def _apply_bg(dt):
                        try:
                            if entry_ref not in self._pending_media:
                                return
                            if _has_media_ref(mat_p):
                                entry_ref["path"] = mat_p
                            sz_val = mat_sz or entry_ref.get("size_bytes", 0) or _query_media_size_bytes(entry_ref["path"])
                            entry_ref["size_bytes"] = sz_val
                            entry_ref["size_label"] = _format_bytes_human(sz_val)
                            if v_kind == "photo" and _valid_local_image(entry_ref["path"]):
                                entry_ref["thumb_path"] = entry_ref["path"]
                            elif v_kind == "video" and v_info:
                                entry_ref["duration_ms"] = v_info.get("duration_ms", 0)
                                entry_ref["duration_label"] = v_info.get("duration_label", "")
                                entry_ref["width"] = v_info.get("width", 0)
                                entry_ref["height"] = v_info.get("height", 0)
                                entry_ref["resolution_label"] = v_info.get("resolution_label", "")
                                entry_ref["frame_paths"] = list(v_info.get("frame_paths") or [])
                                entry_ref["second_frames"] = list(v_info.get("second_frames") or [])
                                if _valid_local_image(v_info.get("thumb_path", "")):
                                    entry_ref["thumb_path"] = v_info["thumb_path"]
                            self._refresh_attach_tray()
                        except Exception as e2:
                            _log_crash("APPLY_BG_MEDIA", e2)

                    Clock.schedule_once(_apply_bg, 0)
                except Exception as e:
                    _log_crash("BG_PREPARE_MEDIA", e)

            threading.Thread(target=_bg_prepare, daemon=True).start()
        except Exception as e:
            _log_crash("ADD_ATTACHMENT_ITEM", e)

    def _build(self):
        self.main_col = BoxLayout(
            orientation="vertical", size_hint=(1, 1), pos_hint={"x": 0, "y": 0},
            padding=[dp(10), dp(10), dp(10), dp(14)], spacing=dp(8),
        )
        top = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        menu_btn = PillButton(
            text="Menu", width=58, height=34,
            bg=(0.11, 0.12, 0.16, 1), border=(0.85, 0.22, 0.30, 0.60), font_size=12, radius=17,
        )
        menu_btn.bind(on_release=self._open_history_drawer)

        title = make_label(text="REDX", font_size=22, bold=True, color=(1.0, 0.96, 0.96, 1), halign="left", size_hint_y=1)
        title.bind(size=lambda inst, s: setattr(inst, "text_size", s))

        self.stop_btn = PillButton(
            text="Stop", width=76, height=34,
            bg=(0.62, 0.09, 0.15, 1), border=(1.0, 0.28, 0.36, 0.75), font_size=12, radius=17,
        )
        self.stop_btn.bind(on_release=self._toggle_stop_resume)

        top.add_widget(menu_btn)
        top.add_widget(title)
        top.add_widget(self.stop_btn)
        self.main_col.add_widget(top)

        self.attach_tray = ScrollView(do_scroll_x=True, do_scroll_y=False, size_hint_y=None, height=dp(0), bar_width=dp(2))
        self.attach_tray.opacity = 0
        self.attach_list = BoxLayout(orientation="horizontal", size_hint=(None, None), height=dp(64), spacing=dp(8), padding=[dp(2), dp(2)])
        self.attach_list.bind(minimum_width=self.attach_list.setter("width"))
        self.attach_tray.add_widget(self.attach_list)
        self.main_col.add_widget(self.attach_tray)

        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.feed = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12), padding=[0, dp(4)])
        self.feed.bind(minimum_height=self.feed.setter("height"))
        self.scroll.add_widget(self.feed)
        self.main_col.add_widget(self.scroll)

        composer = RoundedCard(
            bg_color=(0.08, 0.09, 0.13, 1), border_color=(0.85, 0.22, 0.30, 0.55),
            radius=24, orientation="horizontal", size_hint_y=None, height=dp(52),
            padding=[dp(8), dp(6)], spacing=dp(6),
        )
        self.plus_btn = PillButton(
            text="+", width=40, height=38,
            bg=(0.24, 0.09, 0.14, 1), border=(1.0, 0.28, 0.36, 0.80), font_size=20, radius=19,
        )
        self.plus_btn.bind(on_release=self._pick_media)

        input_font = HINDI_FONT_NAME if HINDI_FONT_NAME != "Roboto" else ENGLISH_FONT_NAME
        input_hint = "यहाँ लिखें..." if input_font == "RedxHindi" else "Type here..."
        inp_kw = {
            "hint_text": input_hint, "multiline": True, "allow_copy": True,
            "background_color": (0, 0, 0, 0), "foreground_color": (0.98, 0.99, 1.0, 1),
            "hint_text_color": (0.58, 0.62, 0.72, 1), "cursor_color": (1.0, 0.28, 0.36, 1),
            "font_size": dp(15), "padding": [dp(6), dp(9)],
        }
        if FONT_READY:
            inp_kw["font_name"] = input_font
        self.txt_input = TextInput(**inp_kw)
        self.txt_input.bind(focus=lambda inst, f: Clock.schedule_once(self._scroll_end, 0.18) if f else None)

        self.mic_btn = PillButton(
            text="Mic", width=48, height=38,
            bg=(0.11, 0.12, 0.17, 1), border=(0.35, 0.42, 0.56, 0.55), font_size=12, radius=19,
        )
        self.mic_btn.bind(on_release=self._start_mic)

        send_btn = PillButton(
            text="Send", width=60, height=38,
            bg=(0.62, 0.09, 0.15, 1), border=(1.0, 0.28, 0.36, 0.75), font_size=12, radius=19,
        )
        send_btn.bind(on_release=self._send_text)

        composer.add_widget(self.plus_btn)
        composer.add_widget(self.txt_input)
        composer.add_widget(self.mic_btn)
        composer.add_widget(send_btn)
        self.main_col.add_widget(composer)
        self.add_widget(self.main_col)

        self.down_btn = PillButton(
            text="Down", width=54, height=34,
            bg=(0.12, 0.13, 0.18, 0.95), border=(0.90, 0.25, 0.34, 0.75),
            font_size=11, radius=17, pos_hint={"right": 0.96, "y": 0.11},
        )
        self.down_btn.bind(on_release=lambda b: self._scroll_end(0))
        self.add_widget(self.down_btn)

    def _pick_media(self, btn=None):
        try:
            if not (HAS_ANDROID and autoclass):
                self._push_message("डेस्कटॉप मोड में गैलरी नहीं खुलती।", is_user=False, speak=False, allow_download=False)
                return
            act = _get_android_activity()
            if not act:
                self._push_message("Android Activity नहीं मिली।", is_user=False, speak=False, allow_download=False)
                return

            _request_permissions_if_needed(act, include_audio=False)

            Intent = autoclass("android.content.Intent")
            picker_intent = Intent(Intent.ACTION_GET_CONTENT)
            picker_intent.addCategory(Intent.CATEGORY_OPENABLE)
            picker_intent.setType("*/*")
            _safe_call(picker_intent.putExtra, Intent.EXTRA_MIME_TYPES, ["image/*", "video/*"])
            _safe_call(picker_intent.putExtra, Intent.EXTRA_ALLOW_MULTIPLE, True)
            _safe_call(picker_intent.addFlags, Intent.FLAG_GRANT_READ_URI_PERMISSION)

            try:
                chooser = Intent.createChooser(picker_intent, "फ़ोटो या वीडियो चुनें")
                act.startActivityForResult(chooser, int(self._req_media))
            except Exception:
                act.startActivityForResult(picker_intent, int(self._req_media))
        except Exception as e:
            _log_crash("PICK_MEDIA", e)
            self._push_message(f"गैलरी खोलने में समस्या: {e}", is_user=False, speak=False, allow_download=False)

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
            self._speaking_active = False
            self._speech_paused = False
            _safe_call(self.speaker.stop)
            _safe_call(self.bridge.stop_speech)
            if hasattr(self, "stop_btn") and self.stop_btn is not None:
                self.stop_btn.set_label("Stop")
            if _is_call_active():
                return
            if not (HAS_ANDROID and autoclass):
                append_voice_to_input(self.txt_input, "REDX आवाज")
                return
            act = _get_android_activity()
            if not act:
                self._push_message("माइक चलाने के लिए Activity उपलब्ध नहीं है।", is_user=False, speak=False, allow_download=False)
                return

            _request_permissions_if_needed(act, include_audio=True)

            # First try live SpeechRecognizer on Android main looper
            try:
                SpeechRecognizer = autoclass("android.speech.SpeechRecognizer")
                RecognizerIntent = autoclass("android.speech.RecognizerIntent")
                Intent = autoclass("android.content.Intent")
                Looper = autoclass("android.os.Looper")
                Handler = autoclass("android.os.Handler")

                if SpeechRecognizer.isRecognitionAvailable(act) and _LiveRecognitionListener is not None:
                    def _on_live_text(spoken_txt):
                        self._mic_listening = False
                        if hasattr(self, "mic_btn"):
                            self.mic_btn.set_label("Mic")
                        append_voice_to_input(self.txt_input, spoken_txt)

                    def _on_live_err(err_code):
                        self._mic_listening = False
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
                    self._mic_listening = True
                    if hasattr(self, "mic_btn"):
                        self.mic_btn.set_label("...")
                    main_h.post(lambda: _safe_call(sr_ref.startListening, ri_ref))
                    Clock.schedule_once(lambda dt: (setattr(self, "_mic_listening", False), self.mic_btn.set_label("Mic")), 8.0)
                    return
            except Exception as e_sr:
                _log_crash("LIVE_SR_INIT", e_sr)

            if not self._launch_mic_intent_fallback(act):
                self._push_message("इस डिवाइस पर वॉइस रिकग्निशन सर्विस उपलब्ध नहीं मिली।", is_user=False, speak=False, allow_download=False)
        except Exception as e:
            _log_crash("START_MIC", e)

    def _safe_uri_to_str(self, uri):
        if uri is None:
            return ""
        try:
            s_val = _safe_call(uri.toString)
            if s_val:
                return str(s_val)
        except Exception:
            pass
        try:
            return str(uri)
        except Exception:
            return ""

    def _extract_uris_from_intent(self, intent):
        uris = []
        if intent is None:
            return uris
        try:
            clip = _safe_call(intent.getClipData)
            if clip is not None:
                cnt = int(_safe_call(clip.getItemCount) or 0)
                for i in range(min(MAX_PHOTOS + MAX_VIDEOS, cnt)):
                    try:
                        it = _safe_call(clip.getItemAt, i)
                        u = _safe_call(it.getUri) if it is not None else None
                        s_u = self._safe_uri_to_str(u)
                        if s_u and s_u not in uris:
                            uris.append(s_u)
                    except Exception as e_item:
                        _log_crash("CLIP_ITEM", e_item)
        except Exception as e_clip:
            _log_crash("CLIP_DATA", e_clip)
        if not uris:
            try:
                u = _safe_call(intent.getData)
                s_u = self._safe_uri_to_str(u)
                if s_u:
                    uris.append(s_u)
            except Exception as e_data:
                _log_crash("INTENT_DATA", e_data)
        return uris

    def _detect_picked_kind(self, uri_str):
        low_s = str(uri_str or "").lower()
        if any(ext in low_s for ext in (".mp4", ".mov", ".mkv", ".avi", ".3gp", ".webm", ".m4v")) or "/video/" in low_s or "video%3a" in low_s:
            return "video"
        if HAS_ANDROID and autoclass and str(uri_str).startswith("content://"):
            act = _get_android_activity()
            if act:
                try:
                    Uri = autoclass("android.net.Uri")
                    cr = _safe_call(act.getContentResolver)
                    u_obj = _safe_call(Uri.parse, str(uri_str))
                    mime = _safe_call(cr.getType, u_obj) if (cr is not None and u_obj is not None) else ""
                    if mime and str(mime).lower().startswith("video/"):
                        return "video"
                except Exception:
                    pass
        return "photo"

    def _process_picked_uris_deferred(self, uri_strs, dt=0):
        try:
            added = 0
            for u_str in list(uri_strs or [])[: MAX_PHOTOS + MAX_VIDEOS]:
                s_val = str(u_str or "").strip()
                if not _has_media_ref(s_val):
                    continue
                kind = self._detect_picked_kind(s_val)
                raw_nm = s_val.split("/")[-1].split("?")[0]
                self._add_attachment_item(kind, raw_nm, s_val, size_bytes=0)
                added += 1
            if added == 0:
                self._push_message("चुनी गई फ़ाइल नहीं जुड़ सकी।", is_user=False, speak=False, allow_download=False)
        except Exception as e:
            _log_crash("PROCESS_URIS", e)

    def _on_result(self, *args):
        try:
            r_code = int((args[0] if len(args) > 0 else 0) or 0)
            s_code = int((args[1] if len(args) > 1 else 0) or 0)
            intent = args[2] if len(args) > 2 else None
        except Exception as e_arg:
            _log_crash("ON_RESULT_ARGS", e_arg)
            return

        try:
            if r_code == self._req_media and s_code == -1 and intent is not None:
                uri_strs = self._extract_uris_from_intent(intent)
                if uri_strs:
                    copied_list = [str(x) for x in uri_strs]
                    Clock.schedule_once(lambda dt, lst=copied_list: self._process_picked_uris_deferred(lst), 0.16)
                else:
                    Clock.schedule_once(
                        lambda dt: self._push_message("कोई फ़ोटो या वीडियो नहीं मिला।", is_user=False, speak=False, allow_download=False),
                        0.16,
                    )
            elif r_code == self._req_mic and s_code == -1 and intent is not None and HAS_ANDROID and autoclass:
                RecognizerIntent = autoclass("android.speech.RecognizerIntent")
                res = _safe_call(intent.getStringArrayListExtra, RecognizerIntent.EXTRA_RESULTS)
                if res is not None and int(_safe_call(res.size) or 0) > 0:
                    spoken = (_safe_call(RedxChip.clip_safe, str(res.get(0) or ""), 2000) or "").strip()
                    if spoken:
                        Clock.schedule_once(lambda dt, sp=spoken: append_voice_to_input(self.txt_input, sp), 0.08)
        except Exception as e:
            _log_crash("ON_RESULT", e)

    def _is_created_animation_edit_or_thumbnail(self, reply_text, input_media_path="", output_media_path="", media_kind=""):
        if not output_media_path or str(output_media_path).startswith("content://") or not _valid_file(output_media_path):
            return False
        if input_media_path and _same_media_ref(output_media_path, input_media_path):
            return False
        for a in list(self._pending_media or []):
            if _same_media_ref(output_media_path, a.get("path", "")):
                return False
        try:
            if hasattr(self.bridge, "has_saveable_media") and not self.bridge.has_saveable_media(media_path=output_media_path, media_kind=media_kind):
                return False
        except Exception:
            return False

        t = str(reply_text or "").lower()
        target_words = ["animation", "एनिमेशन", "video", "वीडियो", "thumbnail", "थंबनेल", "thumb", "फ़्रेम", "फ्रेम", "frame"]
        action_words = ["बन गया", "बन गई", "बना दिया", "बना दी", "एडिट", "edit", "edited", "तैयार", "generated", "rendered"]
        return any(k in t for k in target_words) and any(w in t for w in action_words)

    def _push_message(self, text="", is_user=False, image_path="", media_kind="", media_name="", attachments=None, show_caption=False, speak=True, allow_download=False, persist=True):
        try:
            safe_dl = False if is_user else bool(allow_download)
            card = MessageCard(
                text=text, is_user=is_user, image_path=image_path,
                media_kind=media_kind, media_name=media_name, attachments=attachments,
                show_caption=show_caption, allow_download=safe_dl,
                on_download=(self._download_item if safe_dl else None),
                on_more_media=None, on_lock_photo=self._lock_photo_character,
            )
            row = SideChatRow(card=card, is_user=is_user)
            self.feed.add_widget(row)
            _safe_call(self.feed.do_layout)
            Clock.schedule_once(self._scroll_end, 0.06)

            if persist:
                self._record_session_message(
                    text=text, is_user=is_user, image_path=image_path,
                    media_kind=media_kind, media_name=media_name, attachments=attachments,
                    show_caption=show_caption, allow_download=safe_dl,
                )

            if not is_user and speak and str(text or "").strip() and not _is_call_active():
                self._start_speech_from_text(text)
        except Exception as e:
            _log_crash("PUSH_MESSAGE", e)

    def _generate_animation_output_main(self, prompt_text, reply_text, gen):
        try:
            if gen != self._job_gen:
                return
            render_root = os.path.join(_app_dir(), "redx_renders", f"job_{int(time.time() * 1000)}_{gen}")
            lines = [ln.strip() for ln in str(reply_text or "").splitlines() if len(ln.strip()) >= 6]
            scenes = lines[:6] if lines else [prompt_text or "REDX दृश्य"]
            frames = render_handdrawn_animation_frames(render_root, title=prompt_text or "REDX", scenes=scenes, width=720, height=1280)
            out_file = ""
            if frames:
                mp4_target = os.path.join(render_root, "redx_animation.mp4")
                out_file = build_video_from_frames(frames, mp4_target, fps=2)
                if not out_file:
                    out_file = frames[0]
            if _valid_file(out_file) and self.bridge is not None:
                _safe_call(setattr, self.bridge, "last_output_path", out_file)
        except Exception as e:
            _log_crash("GEN_ANIM_OUTPUT", e)

    def _run_job_thread(self, job):
        try:
            self._job_gen += 1
            gen = self._job_gen
            self._busy = True
            work_lbl = str(job.get("work_label") or "REDX लोड हो रहा है...")
            _safe_call(self._show_thinking, work_lbl)
            self._clear_job_timeout()
            self._job_timeout_ev = Clock.schedule_once(
                lambda dt, g=gen: self._force_reset_busy("दोबारा भेजें।") if self._job_gen == g and self._busy else None,
                JOB_TIMEOUT_SEC,
            )

            brain_prompt = str(job.get("brain_prompt") or "")[:4000]
            m_path = str(job.get("m_path") or "")
            m_name = str(job.get("m_name") or "")
            m_kind = str(job.get("m_kind") or "")
            atts_snap = list(job.get("attachments") or [])
            has_text = bool(brain_prompt.strip())
            want_media_gen = _is_explicit_animation_request(brain_prompt)

            def _worker():
                try:
                    if has_text and self.ultra_voice is not None:
                        _safe_call(self.ultra_voice.plan_speech_params, brain_prompt)
                    if self.cast_mgr is not None and has_text:
                        _safe_call(self.cast_mgr.sync_from_text, brain_prompt)
                    if m_path and m_kind == "photo":
                        if self.brain is not None and hasattr(self.brain, "lock_photo"):
                            _safe_call(self.brain.lock_photo, m_path)
                        if self.cast_mgr is not None:
                            _safe_call(self.cast_mgr.lock_primary_photo, m_path)
                        if self.bridge is not None and hasattr(self.bridge, "lock_photo"):
                            _safe_call(self.bridge.lock_photo, m_path)

                    reply_text = ""
                    low_p = brain_prompt.lower()
                    if any(k in low_p for k in ("open ", "खोलो", "खोल दो", "चालू करो", "launch")):
                        app_msg = _open_app_by_name_or_intent(brain_prompt)
                        if app_msg:
                            reply_text = app_msg

                    if not reply_text and (has_text or m_path):
                        prompt_for_engine = brain_prompt if has_text else f"मीडिया ({m_name or m_kind}) भेजा गया है।"
                        if self.unlimited_brain is not None:
                            try:
                                reply_text = self.unlimited_brain.think(
                                    brain_prompt if has_text else "",
                                    media_name=m_name,
                                    media_kind=m_kind,
                                )
                            except Exception as e:
                                _log_crash("UNLIMITED_BRAIN", e)

                        if not reply_text and self.bridge is not None and hasattr(self.bridge, "ask"):
                            try:
                                cand_b = self.bridge.ask(prompt_for_engine)
                                if isinstance(cand_b, str) and cand_b.strip() and "CERTIFICATE_VERIFY_FAILED" not in cand_b:
                                    reply_text = cand_b.strip()
                            except Exception as e:
                                _log_crash("BRIDGE_ASK", e)

                        if not reply_text and self.brain is not None and hasattr(self.brain, "reply"):
                            try:
                                cand_r = self.brain.reply(prompt_for_engine)
                                if isinstance(cand_r, str) and cand_r.strip() and "CERTIFICATE_VERIFY_FAILED" not in cand_r:
                                    reply_text = cand_r.strip()
                            except Exception as e:
                                _log_crash("BRAIN_REPLY", e)

                        reply_text = _strip_parrot_phrases(reply_text)
                        if not reply_text:
                            reply_text = "REDX तैयार है। बताओ आगे क्या करना है?"

                    if want_media_gen:
                        reply_text = f"{reply_text}\n\nहैंड-ड्रॉन एनिमेशन फ़्रेम तैयार कर दिए गए हैं।"
                        Clock.schedule_once(lambda dt, p=brain_prompt, r=reply_text, g=gen: self._generate_animation_output_main(p, r, g), 0.05)

                    def _on_main(dt, r=reply_text, mp=m_path, mk=m_kind, jb=job, g=gen):
                        try:
                            self._finish_prompt(r, mp, mk, jb, g)
                        except Exception as e:
                            _log_crash("ON_MAIN_FINISH", e)
                            self._force_reset_busy("जवाब तैयार है।")

                    Clock.schedule_once(_on_main, 0.22 if want_media_gen else 0)
                except Exception as e_w:
                    _log_crash("WORKER_FATAL", e_w)
                    Clock.schedule_once(lambda dt, g=gen: self._force_reset_busy("जवाब तैयार है।") if self._job_gen == g else None, 0)

            threading.Thread(target=_worker, daemon=True).start()
        except Exception as e:
            _log_crash("RUN_JOB_THREAD", e)
            self._force_reset_busy("दोबारा भेजें।")

    def _handle_prompt(self, prompt):
        try:
            if self._busy:
                return
            clipped = _safe_call(RedxChip.clip_safe, prompt, RedxChip.MAX_RENDER_CHARS)
            clean = " ".join((clipped if clipped is not None else str(prompt or "")).split()).strip()
            atts = list(self._pending_media)
            self._pending_media = []
            self._refresh_attach_tray()

            first_att = atts[0] if atts else {}
            img = first_att.get("path", "") if first_att.get("kind") == "photo" else ""
            m_kind = "video" if first_att.get("kind") == "video" else ("photo" if first_att.get("kind") == "photo" else "")
            m_name = first_att.get("name", "")
            m_path = first_att.get("path", "")
            m_thumb = first_att.get("thumb_path", "") if m_kind == "video" else ""

            if clean or atts:
                self._push_message(
                    clean, is_user=True, image_path=img, media_kind=m_kind,
                    media_name=m_name, attachments=atts, show_caption=bool(clean),
                    speak=False, allow_download=False,
                )

            brain_prompt = _build_explicit_command_prompt(clean) if clean else ""
            work_lbl = f"{m_name} लोड हो रहा है..." if m_name else "REDX लोड हो रहा है..."

            job = {
                "brain_prompt": brain_prompt, "m_path": m_path, "m_name": m_name,
                "m_kind": m_kind, "m_thumb": m_thumb, "attachments": atts,
                "work_label": work_lbl, "retries": 0,
            }
            self._run_job_thread(job)
        except Exception as e:
            _log_crash("HANDLE_PROMPT", e)
            self._force_reset_busy("दोबारा भेजें।")

    def _finish_prompt(self, reply, media_path="", media_kind="", job=None, gen=None):
        try:
            if gen is not None and gen != self._job_gen:
                return
            self._clear_job_timeout()
            _safe_call(self._hide_thinking)
            _safe_call(self.notif.clear_ongoing_work)
            self._busy = False

            safe_reply = _ui_safe_text(reply) or "REDX तैयार है।"
            if len(safe_reply) > 4000:
                safe_reply = safe_reply[:4000]

            out_path = ""
            try:
                for attr in ("last_output_path", "output_media_path", "generated_media_path"):
                    cand = getattr(self.bridge, attr, "") if hasattr(self.bridge, attr) else ""
                    if _valid_file(cand) and not str(cand).startswith("content://") and not _same_media_ref(cand, media_path):
                        out_path = cand
                        break
            except Exception:
                out_path = ""

            can_dl = False
            try:
                can_dl = self._is_created_animation_edit_or_thumbnail(
                    safe_reply, input_media_path=media_path, output_media_path=out_path, media_kind=media_kind,
                )
            except Exception:
                can_dl = False

            shown_media = out_path if can_dl else ""
            shown_kind = ("video" if _is_video_ref(shown_media) else "photo") if shown_media else ""
            if shown_media and self.bridge is not None:
                _safe_call(setattr, self.bridge, "last_output_path", "")

            _safe_call(
                self._push_message, safe_reply, is_user=False, image_path=shown_media,
                media_kind=shown_kind, media_name=(os.path.basename(shown_media) if shown_media else ""),
                show_caption=bool(shown_media), speak=True, allow_download=can_dl,
            )
            _safe_call(
                self.notif.push_notification, title="REDX",
                body="एनिमेशन/मीडिया तैयार हो गया है!" if can_dl else safe_reply[:120],
                payload=safe_reply[:160], play_alert=True,
            )
        except Exception as e:
            _log_crash("FINISH_PROMPT", e)
            self._force_reset_busy("जवाब तैयार है।")

    def _send_text(self, instance=None):
        try:
            clipped = _safe_call(RedxChip.clip_safe, self.txt_input.text or "", RedxChip.MAX_INPUT_CHARS)
            raw = (clipped if clipped is not None else str(self.txt_input.text or "")).strip()
            if not raw and not self._pending_media:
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
        if self._screen:
            _safe_call(self._screen.bg_keeper.stop_background_heartbeat)
            _safe_call(self._screen.bridge.set_app_foreground, True)
            _safe_call(self._screen.speaker._setup)
            Clock.schedule_once(self._screen._scroll_end, 0.12)
            Clock.schedule_once(lambda dt: self._screen._consume_notification_entry(), 0.25)

    def on_resume(self):
        if self._screen:
            _safe_call(self._screen.bg_keeper.stop_background_heartbeat)
            _safe_call(self._screen.bridge.set_app_foreground, True)
            _safe_call(self._screen.speaker._setup)
            Clock.schedule_once(self._screen._consume_notification_entry(), 0.15)
            Clock.schedule_once(self._screen._scroll_end, 0.1)

    def on_pause(self):
        if self._screen:
            _safe_call(self._screen.bridge.set_app_foreground, False)
            _safe_call(self._screen._save_sessions)
            _safe_call(self._screen.bridge.save_notes)
            _safe_call(self._screen.bg_keeper.start_background_heartbeat, self._screen._save_sessions)
            _safe_call(self._screen.notif.show_ongoing_work, "REDX", "बैकग्राउंड में सक्रिय है...")
        return True

    def on_stop(self):
        if self._screen:
            _safe_call(self._screen.bg_keeper.stop_background_heartbeat)
            _safe_call(self._screen.bridge.set_app_foreground, False)
            _safe_call(self._screen._save_sessions)
            _safe_call(self._screen.bridge.save_notes)
            if not getattr(self._screen, "_busy", False):
                self._screen._speaking_active = False
                _safe_call(self._screen.speaker.shutdown)


if __name__ == "__main__":
    RedxMainApp().run()
