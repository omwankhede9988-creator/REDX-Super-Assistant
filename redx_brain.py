import base64
import copy
import hashlib
import json
import os
import re
import ssl
import time
import urllib.error
import urllib.request

try:
    import certifi
except Exception:
    certifi = None

MAX_SCRIPT_INPUT_CHARS = 32000
DEFAULT_GITHUB_REPO = "omwankhede9988-creator/REDX-Super-Assistant"
DEFAULT_GITHUB_WORKFLOW = "build.yml"
DEFAULT_RELEASE_TAG = "redx-latest"
DEFAULT_VIDEO_ASSET = "redx_final.mp4"

LEAD_ALIASES = {
    "redx", "redex", "redix", "redux",
    "a1 redx", "a1 radix", "a1 killu", "a1killu",
    "रेडिक्स", "रेडक्स",
}

TEXT_FIXES = {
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

VOICE_PROFILES = {
    "main_lead": {
        "label": "REDX लीड वॉइस (यूज़र क्लोन | लॉक)",
        "tone_hint": "स्वाभाविक, जीवंत, बिना रोबोटिक ठहराव के",
        "voice_engine": "user_clone",
        "voice_locked": True,
        "avoid_robotic_tts": False,
        "pitch": 1.00,
        "rate": 1.00,
        "energy": 1.00,
        "breath_gap_ms": 180,
        "identity_lock": True,
        "voice_ref": "",
    },
    "hero_deep": {
        "label": "गंभीर पुरुष आवाज़ (नेचुरल AI)",
        "tone_hint": "गंभीर, ठहराव भरा, आत्मविश्वासी पुरुष अंदाज़",
        "voice_engine": "natural_non_robotic_ai",
        "voice_locked": False,
        "avoid_robotic_tts": True,
        "pitch": 0.88,
        "rate": 0.94,
        "energy": 1.06,
        "breath_gap_ms": 240,
        "identity_lock": True,
        "voice_ref": "",
    },
    "friend_energetic": {
        "label": "तेज़ व फ़नी पुरुष आवाज़ (नेचुरल AI)",
        "tone_hint": "याराना, फुर्तीला, कॉमिक टाइमिंग और पंच के साथ",
        "voice_engine": "natural_non_robotic_ai",
        "voice_locked": False,
        "avoid_robotic_tts": True,
        "pitch": 1.10,
        "rate": 1.12,
        "energy": 1.15,
        "breath_gap_ms": 120,
        "identity_lock": True,
        "voice_ref": "",
    },
    "girl_sweet": {
        "label": "कोमल व भावुक आवाज़ (नेचुरल AI)",
        "tone_hint": "कोमल, सच्ची और इमोशनल आवाज़",
        "voice_engine": "natural_non_robotic_ai",
        "voice_locked": False,
        "avoid_robotic_tts": True,
        "pitch": 1.14,
        "rate": 0.97,
        "energy": 0.92,
        "breath_gap_ms": 200,
        "identity_lock": True,
        "voice_ref": "",
    },
    "girl_sharp": {
        "label": "तीखी व बेबाक आवाज़ (नेचुरल AI)",
        "tone_hint": "स्पष्ट, तेज़ और आत्मविश्वासी अंदाज़",
        "voice_engine": "natural_non_robotic_ai",
        "voice_locked": False,
        "avoid_robotic_tts": True,
        "pitch": 1.12,
        "rate": 1.08,
        "energy": 1.12,
        "breath_gap_ms": 140,
        "identity_lock": True,
        "voice_ref": "",
    },
    "elder_male": {
        "label": "बूढ़ा पुरुष आवाज़ (नेचुरल AI)",
        "tone_hint": "अनुभवी, स्पष्ट बुज़ुर्ग अंदाज़",
        "voice_engine": "natural_non_robotic_ai",
        "voice_locked": False,
        "avoid_robotic_tts": True,
        "pitch": 0.82,
        "rate": 0.88,
        "energy": 0.86,
        "breath_gap_ms": 280,
        "identity_lock": True,
        "voice_ref": "",
    },
    "elder_female": {
        "label": "बूढ़ी महिला आवाज़ (नेचुरल AI)",
        "tone_hint": "धीमी और अनुभवी दादी/नानी अंदाज़",
        "voice_engine": "natural_non_robotic_ai",
        "voice_locked": False,
        "avoid_robotic_tts": True,
        "pitch": 0.98,
        "rate": 0.90,
        "energy": 0.88,
        "breath_gap_ms": 260,
        "identity_lock": True,
        "voice_ref": "",
    },
    "narrator_calm": {
        "label": "शांत नैरेटर आवाज़ (नेचुरल AI)",
        "tone_hint": "कहानीकार की तरह बहावदार, साँस के नैचुरल ठहराव के साथ",
        "voice_engine": "natural_non_robotic_ai",
        "voice_locked": False,
        "avoid_robotic_tts": True,
        "pitch": 0.96,
        "rate": 0.95,
        "energy": 0.90,
        "breath_gap_ms": 260,
        "identity_lock": True,
        "voice_ref": "",
    },
}

EMOTION_MODIFIERS = {
    "neutral": {"pitch_mul": 1.00, "rate_mul": 1.00, "energy_mul": 1.00, "gap_mul": 1.0},
    "whisper": {"pitch_mul": 0.96, "rate_mul": 0.86, "energy_mul": 0.65, "gap_mul": 1.3},
    "shout": {"pitch_mul": 1.08, "rate_mul": 1.12, "energy_mul": 1.35, "gap_mul": 0.8},
    "mumble": {"pitch_mul": 0.95, "rate_mul": 0.90, "energy_mul": 0.72, "gap_mul": 1.2},
    "emotional": {"pitch_mul": 0.97, "rate_mul": 0.90, "energy_mul": 0.85, "gap_mul": 1.35},
    "funny": {"pitch_mul": 1.05, "rate_mul": 1.08, "energy_mul": 1.18, "gap_mul": 0.9},
    "roast": {"pitch_mul": 1.03, "rate_mul": 1.06, "energy_mul": 1.22, "gap_mul": 0.95},
    "serious": {"pitch_mul": 0.94, "rate_mul": 0.93, "energy_mul": 1.02, "gap_mul": 1.15},
}


def _ssl_ctx():
    try:
        if certifi is not None:
            ca = certifi.where()
            if ca and os.path.isfile(ca):
                return ssl.create_default_context(cafile=ca)
        return ssl.create_default_context()
    except Exception:
        return ssl._create_unverified_context()


def _is_redx_speaker(name: str) -> bool:
    cleaned = re.sub(r"\s+", " ", str(name or "").strip().lower())
    if not cleaned:
        return False
    if cleaned in LEAD_ALIASES:
        return True
    return any(
        tok in cleaned
        for tok in ("redx", "redex", "redix", "redux", "a1 killu", "a1killu", "रेडिक्स", "रेडक्स")
    )


class LockedCharacter:
    def __init__(
        self,
        name: str = "",
        outfit: str = "फिक्स पोशाक (लोकेशन के हिसाब से अपडेट होगा)",
        look: str = "फिक्स चेहरा, बाल, हाथ-उंगलियां व हुलिया (बिल्कुल नहीं बदलेगा)",
        voice_key: str = "main_lead",
        photo_ref: str = "",
        gender_role: str = "auto",
        voice_ref: str = "",
        voice_locked: bool = False,
    ):
        self.name = str(name or "").strip()
        self.outfit = str(outfit or "फिक्स पोशाक (लोकेशन के हिसाब से अपडेट होगा)").strip()
        self.look = str(look or "फिक्स चेहरा, बाल, हाथ-उंगलियां व हुलिया (बिल्कुल नहीं बदलेगा)").strip()
        is_lead = _is_redx_speaker(self.name)
        self.voice_key = "main_lead" if is_lead else (voice_key if voice_key in VOICE_PROFILES else "narrator_calm")
        self.photo_ref = str(photo_ref or "").strip()
        self.gender_role = str(gender_role or "auto").strip()
        self.voice_ref = str(voice_ref or "").strip()
        self.voice_locked = True if is_lead else bool(voice_locked)

    def to_dict(self):
        return {
            "name": self.name,
            "outfit": self.outfit,
            "look": self.look,
            "voice_key": self.voice_key,
            "photo_ref": self.photo_ref,
            "gender_role": self.gender_role,
            "voice_ref": self.voice_ref,
            "voice_locked": self.voice_locked,
        }

    @classmethod
    def from_dict(cls, d: dict):
        d = d if isinstance(d, dict) else {}
        nm = str(d.get("name") or "").strip()
        vk = str(d.get("voice_key") or ("main_lead" if _is_redx_speaker(nm) else "narrator_calm"))
        return cls(
            name=nm,
            outfit=str(d.get("outfit") or "फिक्स पोशाक (लोकेशन के हिसाब से अपडेट होगा)"),
            look=str(d.get("look") or "फिक्स चेहरा, बाल, हाथ-उंगलियां व हुलिया (बिल्कुल नहीं बदलेगा)"),
            voice_key=vk if vk in VOICE_PROFILES else "narrator_calm",
            photo_ref=str(d.get("photo_ref") or ""),
            gender_role=str(d.get("gender_role") or "auto"),
            voice_ref=str(d.get("voice_ref") or ""),
            voice_locked=bool(d.get("voice_locked", _is_redx_speaker(nm))),
        )


def _extract_explicit_speaker_name(line_text: str) -> str:
    ln = str(line_text or "").strip()
    if not ln:
        return ""
    m = re.match(r"^([^\s:\-–—]{1,20}(?:\s+[^\s:\-–—]{1,20}){0,2})\s*[:\-–—]\s*(.+)$", ln)
    if not m:
        return ""
    cand = m.group(1).strip()
    blocked_prefixes = (
        "सीन", "scene", "दृश्य", "पार्ट", "part", "संवाद", "dialogue",
        "स्क्रिप्ट", "script", "मूड", "mood", "भाव", "ऑडियो", "audio", "bgm", "vgm", "sfx", "bg", "बैकग्राउंड",
    )
    if cand.lower() in blocked_prefixes or re.match(r"^(सीन|scene|दृश्य|पार्ट|part)\s*\d+$", cand.lower()):
        return ""
    return cand


def _detect_location_outfit_sfx(text: str) -> tuple:
    raw = str(text or "")
    low = raw.lower()

    explicit_bg = re.search(r"(?:बैकग्राउंड|background|bg)\s*[:=\-]\s*([^\n,|]+)", raw, flags=re.IGNORECASE)
    if explicit_bg:
        tag = re.sub(r"[^a-zA-Z0-9_\u0900-\u097F]+", "_", explicit_bg.group(1).strip().lower()).strip("_")[:28]
        if tag:
            return f"custom_{tag}", "script_locked_outfit", "ambient_custom"

    if any(k in low for k in ("बचपन", "छोटा था", "फ्लैशबैक", "flashback", "childhood")):
        return "flashback_childhood", "childhood_core", "footsteps_corridor"
    if any(k in low for k in ("स्कूल", "क्लास", "school")):
        return "school", "school_uniform", "footsteps_corridor"
    if any(k in low for k in ("खेत", "गाँव", "गांव", "farm", "बोरवेल", "कुआं")):
        return "farm", "farm_wear", "footsteps_soil_leaves"
    if any(k in low for k in ("बाज़ार", "बाजार", "market", "दुकान")):
        return "market", "market_wear", "crowd_ambience_light"
    if any(k in low for k in ("सड़क", "रोड", "घूमने", "street", "रात", "night")):
        return "street_night" if any(n in low for n in ("रात", "night")) else "street", "street_wear", "footsteps_asphalt"
    return "room", "room_core", "footsteps_room"


def _detect_line_voice_profile(line_text: str, fallback_voice: str = "main_lead", speaker_name: str = "") -> tuple:
    raw = str(line_text or "").strip()
    low = raw.lower()

    mood = "neutral"
    if any(m in low for m in ("चिल्ला", "चीख", "shout", "scream", "खबरदार")):
        mood = "shout"
    elif any(m in low for m in ("उम्म", "hmm", "hmmm", "बड़बड़ा", "मुंह में", "mumble")):
        mood = "mumble"
    elif any(m in low for m in ("बारीक", "धीमे", "फुसफुस", "whisper")):
        mood = "whisper"
    elif any(m in low for m in ("रोस्ट", "बेइज़्ज़ती", "धज्जियां", "roast", "ताने")):
        mood = "roast"
    elif any(m in low for m in ("दर्द", "दुख", "रोना", "रोने", "आंसू", "तन्हा", "अकेला", "धोखा", "टूटा", "रुला", "sad", "emotional", "भावुक")):
        mood = "emotional"
    elif any(m in low for m in ("हंस", "हँस", "मज़ाक", "मजाक", "कॉमेडी", "funny", "joke", "पंच", "बवाल")):
        mood = "funny"
    elif any(m in low for m in ("सीरियस", "गंभीर", "serious", "चेतावनी")):
        mood = "serious"

    if _is_redx_speaker(speaker_name):
        return "main_lead", mood

    elder_female_markers = ("दादी", "नानी", "बुढ़िया", "बूढ़ी", "grandmother")
    elder_male_markers = ("दादा", "नाना", "बूढ़ा", "बुज़ुर्ग", "grandfather")
    female_markers = ("लड़की", "लडकी", "girl", "woman", "महिला")
    male_deep_markers = ("हीरो", "hero", "गंभीर", "आवाज़ भारी")

    if any(m in low for m in elder_female_markers):
        return "elder_female", mood
    if any(m in low for m in elder_male_markers):
        return "elder_male", mood
    if any(m in low for m in female_markers):
        if mood in ("shout", "roast") or any(w in low for w in ("गुस्सा", "तेज़", "sharp")):
            return "girl_sharp", mood
        return "girl_sweet", mood
    if any(m in low for m in male_deep_markers):
        return "hero_deep", mood
    if mood in ("funny", "roast"):
        return "friend_energetic", mood
    if mood == "emotional":
        return "narrator_calm", mood
    if any(k in low for k in ("सीन", "scene", "कहानी", "रास्ते", "सड़क", "वक्त", "समय")):
        return "narrator_calm", mood

    return (fallback_voice if fallback_voice in VOICE_PROFILES else "main_lead"), mood


def heal_script_text(text: str) -> tuple[str, str]:
    src = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    src = re.sub(r"\[[^\]]*NATURAL_AI[^\]]*\]", "", src, flags=re.IGNORECASE)
    src = re.sub(r"\([^\)]*NATURAL_AI[^\)]*\)", "", src, flags=re.IGNORECASE)
    src = re.sub(r"\[\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}\]", "", src)
    for bad, good in TEXT_FIXES.items():
        src = src.replace(bad, good)
    src = re.sub(r"[ \t]+", " ", src)
    src = re.sub(r"\n{3,}", "\n\n", src)
    lines = [re.sub(r"([?!.।]){2,}", r"\1", ln.strip()) for ln in src.splitlines() if ln.strip()]
    cleaned = "\n".join(lines)
    digest = hashlib.sha1(cleaned.encode("utf-8")).hexdigest()[:12]
    return cleaned, digest


class A1RedixBrain:
    def __init__(
        self,
        memory_path=None,
        api_key: str = "",
        tts_api_key: str = "",
        model: str = "gemini-2.5-flash",
        endpoint: str = "",
        main_voice_key: str = "main_lead",
        audio_dir: str = "a1_redix_audio",
        github_repo: str = "",
        github_workflow: str = "",
        github_token: str = "",
        github_ref: str = "main",
        workflow_inputs: dict | None = None,
    ):
        self.project_name = "A1 Redix"
        self.memory_path = memory_path or "a1_redix_memory.json"
        self.audio_dir = str(audio_dir or "a1_redix_audio")
        self.tts_api_key = str(tts_api_key or os.environ.get("REDX_TTS_API_KEY") or "").strip()
        self.voice_profiles = copy.deepcopy(VOICE_PROFILES)
        self.main_voice_key = main_voice_key if main_voice_key in self.voice_profiles else "main_lead"
        self.api_key = str(api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
        self.model = str(model or os.environ.get("REDX_GEMINI_MODEL") or "gemini-2.5-flash").strip()
        self.endpoint = str(endpoint or os.environ.get("REDX_LLM_ENDPOINT") or "").strip()

        self.github_repo = str(github_repo or os.environ.get("REDX_GITHUB_REPO") or DEFAULT_GITHUB_REPO).strip()
        self.github_workflow = str(github_workflow or os.environ.get("REDX_GITHUB_WORKFLOW") or DEFAULT_GITHUB_WORKFLOW).strip()
        self.github_token = str(github_token or os.environ.get("REDX_GITHUB_TOKEN") or "").strip()
        self.github_ref = str(github_ref or os.environ.get("REDX_GITHUB_REF") or "main").strip()
        self.workflow_inputs = dict(workflow_inputs) if isinstance(workflow_inputs, dict) else {}

        self.locked_photo = ""
        self.active_script = ""
        self.pending_script = ""
        self.last_output_path = ""
        self.awaiting_confirm = False
        self.last_error = ""

        self.characters: list[LockedCharacter] = []
        self.voice_refs: dict[str, str] = {}
        self.voice_samples: dict[str, str] = {}
        self.history = []
        self._load_voices_json_defaults()
        self._load_memory()

        if not self.api_key:
            self.api_key = self._load_key("gemini_key.txt")
        if not self.github_token:
            self.github_token = self._load_key("github_token.txt")
        if not self.github_token:
            self.github_token = self._load_runtime_github_token()

    def _load_runtime_github_token(self) -> str:
        roots = [
            os.getcwd(),
            os.path.dirname(os.path.abspath(__file__)),
            os.path.dirname(os.path.abspath(self.memory_path)) if self.memory_path else ".",
        ]
        for r in roots:
            p = os.path.join(r, "redx_runtime_secrets.json")
            try:
                if os.path.isfile(p):
                    with open(p, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if isinstance(data, dict) and data.get("github_token"):
                        return str(data["github_token"]).strip()
            except Exception:
                pass
        return ""

    def _load_key(self, filename: str) -> str:
        paths = [
            os.path.join(os.getcwd(), "assets", filename),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", filename),
            os.path.join("assets", filename),
        ]
        for p in paths:
            try:
                if p and os.path.isfile(p):
                    with open(p, "r", encoding="utf-8") as f:
                        val = f.read().strip()
                    if val:
                        return val
            except Exception:
                pass
        return ""

    def _resolve_sample_path(self, raw_path: str, roots: list[str]) -> str:
        p = str(raw_path or "").strip()
        if not p:
            return ""
        if os.path.isabs(p) and os.path.isfile(p):
            return p
        for root in roots:
            cand = os.path.join(root, p)
            if os.path.isfile(cand):
                return cand
        return ""

    def _load_voices_json_defaults(self):
        roots = [
            os.getcwd(),
            os.path.dirname(os.path.abspath(__file__)),
            os.path.dirname(os.path.abspath(self.memory_path)) if self.memory_path else ".",
        ]
        for root in roots:
            p = os.path.join(root, "assets", "voices", "voices.json")
            if not os.path.isfile(p):
                continue
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    return
                samples = {}
                for container_key in ("lead_character", "lead", "redx"):
                    cont = data.get(container_key)
                    if isinstance(cont, dict) and isinstance(cont.get("samples"), dict):
                        samples.update(cont["samples"])
                if isinstance(data.get("samples"), dict):
                    samples.update(data["samples"])

                resolved_samples = {}
                for k, v in samples.items():
                    fp = self._resolve_sample_path(v, roots)
                    if fp:
                        resolved_samples[str(k)] = fp
                self.voice_samples.update(resolved_samples)

                calm = resolved_samples.get("calm") or resolved_samples.get("base_calm") or ""
                if calm:
                    self.voice_refs.setdefault("main_lead", calm)
                    self.voice_profiles["main_lead"]["voice_ref"] = calm
                return
            except Exception:
                return

    def _load_memory(self):
        try:
            if self.memory_path and os.path.exists(self.memory_path):
                with open(self.memory_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self.locked_photo = str(data.get("locked_photo") or "")
                    self.active_script = str(data.get("active_script") or "")
                    self.pending_script = str(data.get("pending_script") or "")
                    self.last_output_path = str(data.get("last_output_path") or "")
                    self.awaiting_confirm = bool(data.get("awaiting_confirm", False))
                    self.voice_refs.update(dict(data.get("voice_refs") or {}))
                    for vk, ref in self.voice_refs.items():
                        if vk in self.voice_profiles and ref:
                            self.voice_profiles[vk]["voice_ref"] = ref
                    self.history = list(data.get("history") or [])
                    raw_chars = list(data.get("characters") or [])
                    self.characters = [
                        LockedCharacter.from_dict(c)
                        for c in raw_chars
                        if str((c or {}).get("name") or "").strip()
                    ]
        except Exception:
            pass

    def _save_memory(self):
        try:
            if not self.memory_path:
                return
            parent = os.path.dirname(os.path.abspath(self.memory_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            tmp_path = f"{self.memory_path}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "project": self.project_name,
                        "locked_photo": self.locked_photo,
                        "active_script": self.active_script,
                        "pending_script": self.pending_script,
                        "last_output_path": self.last_output_path,
                        "awaiting_confirm": self.awaiting_confirm,
                        "voice_refs": self.voice_refs,
                        "characters": [c.to_dict() for c in self.characters if c.name],
                        "history": self.history[-30:],
                        "updated_at": int(time.time()),
                    },
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
            os.replace(tmp_path, self.memory_path)
        except Exception:
            pass

    def bind_voice_reference(self, voice_key: str, audio_path: str):
        vk = str(voice_key or "").strip()
        ap = str(audio_path or "").strip()
        if vk in self.voice_profiles and ap:
            self.voice_refs[vk] = ap
            self.voice_profiles[vk]["voice_ref"] = ap
            self._save_memory()

    def set_explicit_name(self, name: str, voice_key: str = "main_lead", gender_role: str = "auto"):
        clean_name = str(name or "").strip()
        if not clean_name:
            return
        is_lead = _is_redx_speaker(clean_name)
        vk = "main_lead" if is_lead else (voice_key if voice_key in self.voice_profiles else "narrator_calm")
        for ch in self.characters:
            if ch.name == clean_name:
                ch.voice_key = vk
                ch.voice_locked = is_lead
                if gender_role != "auto":
                    ch.gender_role = gender_role
                if vk in self.voice_refs:
                    ch.voice_ref = self.voice_refs[vk]
                self._save_memory()
                return
        self.characters.append(
            LockedCharacter(
                name=clean_name,
                voice_key=vk,
                photo_ref=self.locked_photo,
                gender_role=gender_role,
                voice_ref=self.voice_refs.get(vk, ""),
                voice_locked=is_lead,
            )
        )
        self._save_memory()

    def lock_photo(self, photo_path: str):
        p = str(photo_path or "").strip()
        if p:
            self.locked_photo = p
            for ch in self.characters:
                ch.photo_ref = p
            self._save_memory()

    def set_voice_profile(self, voice_key: str, char_index: int = 0, allow_lead_override: bool = False):
        if voice_key not in self.voice_profiles:
            return
        if int(char_index) == 0:
            self.main_voice_key = voice_key if allow_lead_override else "main_lead"
        if self.characters:
            idx = max(0, min(len(self.characters) - 1, int(char_index)))
            ch = self.characters[idx]
            if _is_redx_speaker(ch.name) and not allow_lead_override:
                ch.voice_key = "main_lead"
            else:
                ch.voice_key = voice_key
        self._save_memory()

    def _compute_emotion_voice_spec(self, voice_key: str, mood: str) -> dict:
        base = self.voice_profiles.get(voice_key, self.voice_profiles["main_lead"])
        mod = EMOTION_MODIFIERS.get(mood, EMOTION_MODIFIERS["neutral"])
        sample_ref = self.voice_refs.get(voice_key) or base.get("voice_ref", "")
        if voice_key == "main_lead" and self.voice_samples:
            if mood in ("funny", "roast") and self.voice_samples.get("lead_fast_funny"):
                sample_ref = self.voice_samples["lead_fast_funny"]
            elif mood in ("serious", "shout") and self.voice_samples.get("serious_rough"):
                sample_ref = self.voice_samples["serious_rough"]
        return {
            "voice_key": voice_key,
            "voice_engine": base.get("voice_engine", "natural_non_robotic_ai"),
            "voice_locked": bool(base.get("voice_locked", False)),
            "avoid_robotic_tts": bool(base.get("avoid_robotic_tts", True)),
            "voice_ref": sample_ref,
            "voice_samples": self.voice_samples if voice_key == "main_lead" else {},
            "mood": mood,
            "identity_lock": True,
            "pitch": round(base["pitch"] * mod["pitch_mul"], 3),
            "rate": round(base["rate"] * mod["rate_mul"], 3),
            "energy": round(base["energy"] * mod["energy_mul"], 3),
            "breath_gap_ms": int(base["breath_gap_ms"] * mod["gap_mul"]),
        }

    def process_part(self, part_num: int, total_parts: int, chunk: str, profile_key: str = "") -> str:
        explicit_name = _extract_explicit_speaker_name(chunk)
        vk = profile_key if profile_key in self.voice_profiles else self.main_voice_key
        detected_vk, mood = _detect_line_voice_profile(chunk, fallback_voice=vk, speaker_name=explicit_name)
        spec = self._compute_emotion_voice_spec(detected_vk, mood)
        prof = self.voice_profiles.get(detected_vk, self.voice_profiles["main_lead"])
        loc, outfit, sfx = _detect_location_outfit_sfx(chunk)
        if explicit_name:
            self.set_explicit_name(explicit_name, voice_key=detected_vk)
        name_part = f" | नाम: {explicit_name}" if explicit_name else ""
        return (
            f"Part {part_num}/{total_parts}{name_part} [{loc}/{outfit}/{sfx}] | {prof['label']} "
            f"(pitch={spec['pitch']}, rate={spec['rate']}, gap={spec['breath_gap_ms']}ms, mood={mood}): "
            f"{str(chunk or '').strip()[:180]}"
        )

    def synthesize_part(self, part_num: int, total_parts: int, chunk: str, profile_key: str = "") -> str:
        return self.process_part(part_num, total_parts, chunk, profile_key)

    def build_sequential_chunks(self, script_text: str, max_chars: int = 900) -> list[dict]:
        healed, script_hash = heal_script_text(script_text)
        lines = [ln.strip() for ln in healed.splitlines() if ln.strip()]
        if not lines:
            return []
        chunks = []
        buf = []
        cur_len = 0
        for ln in lines:
            if buf and (cur_len + len(ln) + 1 > max_chars):
                chunks.append("\n".join(buf))
                buf = [ln]
                cur_len = len(ln)
            else:
                buf.append(ln)
                cur_len += len(ln) + 1
        if buf:
            chunks.append("\n".join(buf))

        out = []
        total = len(chunks)
        for i, ch_txt in enumerate(chunks, start=1):
            spk = _extract_explicit_speaker_name(ch_txt.splitlines()[0]) if ch_txt.splitlines() else ""
            vk, mood = _detect_line_voice_profile(ch_txt, fallback_voice=self.main_voice_key, speaker_name=spk)
            loc, outfit, sfx = _detect_location_outfit_sfx(ch_txt)
            out.append({
                "part": i,
                "total_parts": total,
                "continuity_hash": script_hash,
                "stitch_ready": True,
                "speaker": spk or "REDX",
                "location": loc,
                "outfit": outfit,
                "sfx": sfx,
                "voice_spec": self._compute_emotion_voice_spec(vk, mood),
                "text": ch_txt,
            })
        return out

    def download_latest_release_video(
        self,
        tag: str = DEFAULT_RELEASE_TAG,
        asset_name: str = DEFAULT_VIDEO_ASSET,
        out_dir: str = "",
        on_progress=None,
    ) -> str:
        if not self.github_repo:
            return ""
        headers = {"Accept": "application/vnd.github+json"}
        if self.github_token:
            headers["Authorization"] = f"Bearer {self.github_token}"
        url = f"https://api.github.com/repos/{self.github_repo}/releases/tags/{tag}"
        try:
            req = urllib.request.Request(url, headers=headers, method="GET")
            with urllib.request.urlopen(req, timeout=15, context=_ssl_ctx()) as resp:
                rel = json.loads(resp.read().decode("utf-8", errors="replace"))
            assets = (rel or {}).get("assets") or []
            dl_url = ""
            for a in assets:
                if str(a.get("name") or "") == asset_name:
                    dl_url = str(a.get("browser_download_url") or "")
                    break
            if not dl_url:
                return ""
            target_dir = out_dir or (os.path.dirname(os.path.abspath(self.memory_path)) if self.memory_path else ".")
            os.makedirs(target_dir, exist_ok=True)
            dst = os.path.join(target_dir, asset_name)
            dl_headers = {"Accept": "application/octet-stream"}
            if self.github_token:
                dl_headers["Authorization"] = f"Bearer {self.github_token}"
            dl_req = urllib.request.Request(dl_url, headers=dl_headers, method="GET")
            tmp_dst = f"{dst}.tmp"
            with urllib.request.urlopen(dl_req, timeout=60, context=_ssl_ctx()) as resp:
                total = int(resp.headers.get("Content-Length") or 0)
                done = 0
                with open(tmp_dst, "wb") as f:
                    while True:
                        chunk = resp.read(262144)
                        if not chunk:
                            break
                        f.write(chunk)
                        done += len(chunk)
                        if callable(on_progress) and total > 0:
                            on_progress(min(1.0, done / total), "Release वीडियो डाउनलोड हो रही है")
            if os.path.isfile(tmp_dst) and os.path.getsize(tmp_dst) > 0:
                os.replace(tmp_dst, dst)
                self.last_output_path = dst
                self._save_memory()
                return dst
        except Exception as exc:
            self.last_error = f"Release download error: {exc}"
        return ""

    def _push_job_file_to_github(self, job_payload: dict, remote_path: str = "github_animation_job.json") -> bool:
        if not (self.github_repo and self.github_token):
            return False
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self.github_token}",
            "Content-Type": "application/json",
        }
        api_url = f"https://api.github.com/repos/{self.github_repo}/contents/{remote_path}"
        sha = ""
        try:
            get_req = urllib.request.Request(f"{api_url}?ref={self.github_ref}", headers=headers, method="GET")
            with urllib.request.urlopen(get_req, timeout=10, context=_ssl_ctx()) as resp:
                existing = json.loads(resp.read().decode("utf-8", errors="replace"))
                if isinstance(existing, dict):
                    sha = str(existing.get("sha") or "")
        except Exception:
            sha = ""

        encoded = base64.b64encode(json.dumps(job_payload, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii")
        body = {
            "message": f"REDX job {job_payload.get('script_hash', '')}",
            "content": encoded,
            "branch": self.github_ref,
        }
        if sha:
            body["sha"] = sha
        put_req = urllib.request.Request(
            api_url,
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="PUT",
        )
        with urllib.request.urlopen(put_req, timeout=15, context=_ssl_ctx()) as resp:
            return resp.status in (200, 201)

    def dispatch_github_animation(
        self,
        script_text: str,
        voice_key: str = "main_lead",
        part_minutes: int = 1,
        workflow_file: str = "",
        skip_apk: str = "true",
    ) -> dict:
        safe_script, script_hash = heal_script_text(script_text)
        safe_script = safe_script[:MAX_SCRIPT_INPUT_CHARS]
        vk = voice_key if voice_key in self.voice_profiles else self.main_voice_key
        prof = self.voice_profiles.get(vk, self.voice_profiles["main_lead"])
        parts_plan = self.build_sequential_chunks(safe_script)

        job_payload = {
            "project": self.project_name,
            "ref": self.github_ref,
            "voice_key": vk,
            "voice_spec": prof,
            "voice_refs": self.voice_refs,
            "voice_samples": self.voice_samples,
            "locked_photo": self.locked_photo,
            "characters": [c.to_dict() for c in self.characters if c.name],
            "names": [c.name for c in self.characters if c.name],
            "script_hash": script_hash,
            "total_parts": len(parts_plan) or 1,
            "parts": parts_plan,
            "script": safe_script,
            "created_at": int(time.time()),
        }
        queue_dir = os.path.dirname(os.path.abspath(self.memory_path)) if self.memory_path else "."
        os.makedirs(queue_dir, exist_ok=True)
        queue_file = os.path.join(queue_dir, "github_animation_job.json")
        try:
            tmp_q = f"{queue_file}.tmp"
            with open(tmp_q, "w", encoding="utf-8") as f:
                json.dump(job_payload, f, ensure_ascii=False, indent=2)
            os.replace(tmp_q, queue_file)
        except Exception:
            pass

        token = str(self.github_token or self._load_runtime_github_token() or "").strip()
        wf = str(workflow_file or self.github_workflow or DEFAULT_GITHUB_WORKFLOW).strip()
        if not (self.github_repo and token):
            self.last_error = "GitHub Token सेट नहीं है (Menu से डालें)"
            return {"ok": False, "error": self.last_error}

        try:
            self._push_job_file_to_github(job_payload)
        except Exception as exc:
            self.last_error = f"GitHub push error: {exc}"

        url = f"https://api.github.com/repos/{self.github_repo}/actions/workflows/{wf}/dispatches"
        inputs = {
            "part_minutes": str(int(part_minutes or 1)),
            "clean_cache": "false",
            "script_text": safe_script[:3900],
            "skip_apk": str(skip_apk or "true"),
        }
        if self.workflow_inputs:
            inputs.update({str(k): str(v) for k, v in self.workflow_inputs.items()})
        payload = {"ref": self.github_ref, "inputs": inputs}
        req = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15, context=_ssl_ctx()) as resp:
                code = int(getattr(resp, "status", 204) or 204)
                if code in (200, 201, 204):
                    self.last_error = ""
                    return {"ok": True, "code": code, "message": f"GitHub Workflow ट्रिगर हो गया ({code})."}
                self.last_error = f"GitHub dispatch status: {code}"
                return {"ok": False, "error": self.last_error}
        except Exception as exc:
            self.last_error = f"GitHub dispatch error: {exc}"
            return {"ok": False, "error": self.last_error}

    def _is_casual_chat(self, low: str) -> bool:
        casual = {
            "hi", "hii", "hiii", "hello", "hey", "namaste", "नमस्ते", "हाय", "हेलो",
            "kaise ho", "kya haal", "कैसे हो", "क्या हाल", "how are you",
        }
        return low in casual

    def _explicit_animation_intent(self, low: str) -> bool:
        return any(
            k in low
            for k in (
                "एनिमेशन", "animation", "स्क्रिप्ट", "script", "सीन", "scene",
                "कहानी", "story", "फ़नी", "फनी", "funny", "दर्दनाक", "emotional", "sad",
                "bgm", "vgm", "github",
            )
        )

    def _looks_like_script(self, raw: str) -> bool:
        low = raw.lower()
        return ("\n" in raw and len(raw.strip()) >= 20) or any(
            k in low for k in ("सीन 1", "scene 1", "संवाद:", "dialogue:", "स्क्रिप्ट:", "script:")
        )

    def _build_smooth_animation_direction(self, script_text: str, mood: str) -> str:
        if mood in ("emotional", "whisper"):
            motion_note = "धीमा, साँस के साथ बहता हुआ कैमरा पैन, आँखों और कंधों का हल्का झुकना, और संवेदनशील बैकग्राउंड म्यूज़िक।"
        elif mood in ("funny", "roast", "shout"):
            motion_note = "तेज़ और चुलबुली मोशन टाइमिंग, अचानक ज़ूम-इन/रिएक्शन कट, और पंच के हिसाब से SFX व BGM।"
        else:
            motion_note = "स्मूथ ईज़-इन/ईज़-आउट मोशन, साफ एक्सप्रेशन बदलाव, और कहानी के उतार-चढ़ाव के साथ संतुलित BGM।"

        lines = [ln.strip() for ln in str(script_text or "").splitlines() if ln.strip()]
        scene_lines = []
        for idx, ln in enumerate(lines[:6], start=1):
            explicit_name = _extract_explicit_speaker_name(ln)
            if explicit_name:
                self.set_explicit_name(explicit_name)
            v_key, l_mood = _detect_line_voice_profile(ln, fallback_voice=self.main_voice_key, speaker_name=explicit_name)
            spec = self._compute_emotion_voice_spec(v_key, l_mood)
            prof = self.voice_profiles.get(v_key, self.voice_profiles["main_lead"])
            loc, outfit, sfx = _detect_location_outfit_sfx(ln)
            name_tag = f" | नाम: {explicit_name}" if explicit_name else ""
            scene_lines.append(
                f"• दृश्य {idx}{name_tag} [{loc}/{outfit}/{sfx}] [{prof['label']} | gap={spec['breath_gap_ms']}ms | मूड: {l_mood}]: {ln[:110]}"
            )

        scenes_block = "\n".join(scene_lines) if scene_lines else f"• मुख्य दृश्य: {script_text[:140]}"
        return (
            f"स्मूथ एनिमेशन डायरेक्शन ({mood}):\n"
            f"{scenes_block}\n"
            f"• मोशन व BGM/VGM: {motion_note}"
        )

    def _activate_animation(self, script_text: str) -> str:
        healed_script, script_hash = heal_script_text(script_text)
        safe_script = healed_script[:MAX_SCRIPT_INPUT_CHARS]
        self.active_script = safe_script
        self.pending_script = ""
        self.awaiting_confirm = False

        main_voice, mood = _detect_line_voice_profile(safe_script, fallback_voice=self.main_voice_key, speaker_name="REDX")
        gh_res = self.dispatch_github_animation(safe_script, main_voice)
        gh_msg = gh_res.get("message") or gh_res.get("error") or ""

        llm_text = self._call_llm(
            f"A1 Redix प्रोजेक्ट के लिए इस स्क्रिप्ट पर स्वाभाविक, जीवंत और बिना बनावटी AI झलक के "
            f"स्मूथ एनिमेशन और BGM/VGM डायरेक्शन दो. "
            f"स्क्रिप्ट में कोई नाम न हो या छूट जाए तो अपने-आप कोई नाम मत गढ़ो—केवल तभी नाम लो जब साफ़ दिया गया हो. "
            f"कपड़े लोकेशन के हिसाब से बदलें पर पात्र का चेहरा और आवाज़ पहचान फिक्स रखें:\n{safe_script[:8000]}",
            animation_active=True,
        )

        direction_block = self._build_smooth_animation_direction(safe_script, mood)
        spec = self._compute_emotion_voice_spec(main_voice, mood)
        prof = self.voice_profiles.get(main_voice, self.voice_profiles["main_lead"])
        status = f"प्रोफ़ाइल: {prof['label']} (pitch={spec['pitch']}, rate={spec['rate']}, hash={script_hash}) | {gh_msg}"
        parts = [p for p in (llm_text, direction_block, status) if p]
        self._save_memory()
        return "\n\n".join(parts)

    def _build_prompt(self, animation_active: bool) -> str:
        if not animation_active:
            return (
                "तुम A1 Redix का तेज़ और समझदार दिमाग हो। यूज़र जो भी बात या सवाल करे, उसका सीधा, "
                "स्वाभाविक और बेबाक जवाब दो—बिना रटे-रटाए वाक्यों या 'तुमने कहा' दोहराए। "
                "जब तक यूज़र खुद एनिमेशन, कहानी या स्क्रिप्ट न कहे, तब तक एनिमेशन की बात मत करो।"
            )
        return (
            "तुम A1 Redix के एनिमेशन डायरेक्टर हो। हर भाव (फ़नी, दर्दनाक, रोस्ट, चिल्लाना या शांत) के हिसाब से स्मूथ मोशन, "
            "कैमरा, एक्सप्रेशन और BGM/VGM का स्पष्ट डायरेक्शन दो, और पात्रों की आवाज़ पहचान व हुलिया फिक्स रखो। "
            "महत्वपूर्ण: यदि स्क्रिप्ट में नाम छूट जाए या न दिया जाए, तो अपने-आप कोई नाम मत लो; "
            "जब साफ़ या नया नाम दिया जाए तभी नाम लो।"
        )

    def _call_llm(self, prompt: str, animation_active: bool) -> str:
        self.last_error = ""
        if not self.api_key and not self.endpoint:
            self.last_error = "Gemini API key या endpoint सेट नहीं है।"
            return ""

        contents = []
        for item in self.history[-12:]:
            u = str(item.get("input") or "").strip()
            a = str(item.get("reply") or "").strip()
            if u:
                contents.append({"role": "user", "parts": [{"text": u[:1500]}]})
            if a:
                contents.append({"role": "model", "parts": [{"text": a[:2000]}]})
        contents.append({"role": "user", "parts": [{"text": prompt}]})

        payload = {
            "systemInstruction": {"parts": [{"text": self._build_prompt(animation_active)}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.85 if animation_active else 0.78},
        }

        if self.endpoint:
            url = self.endpoint
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            body = json.dumps({"prompt": prompt, "model": self.model, "history": contents}, ensure_ascii=False).encode("utf-8")
        else:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
            headers = {"Content-Type": "application/json"}
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=14, context=_ssl_ctx()) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            if isinstance(data, dict):
                if isinstance(data.get("reply"), str) and data["reply"].strip():
                    return data["reply"].strip()
                if isinstance(data.get("text"), str) and data["text"].strip():
                    return data["text"].strip()
                cands = data.get("candidates") or []
                if cands:
                    parts = ((cands[0].get("content") or {}).get("parts")) or []
                    txt = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict) and p.get("text")).strip()
                    if txt:
                        return txt
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, Exception) as exc:
            self.last_error = str(exc)
            return ""
        return ""

    def _dynamic_fallback(self, raw: str, low: str) -> str:
        if self._is_casual_chat(low):
            if any(g in low for g in ("नमस्ते", "namaste", "hello", "hi", "hii", "hiii", "hey", "हाय", "हेलो")):
                return "हाय ओम! बोलो, आज किस चीज़ पर काम या बात करनी है?"
            return "सब ठीक चल रहा है ओम। तुम्हारे दिमाग में क्या चल रहा है, बताओ?"

        if any(p in low for p in ("naam kya", "नाम क्या", "who are you", "what is your name", "कौन हो")):
            return "मैं A1 Redix का दिमाग हूँ—तेज़, बेबाक, और तुम्हारे हर सीन व आइडिया के साथ चलने के लिए तैयार।"

        if "?" in raw or any(w in low for w in ("क्या", "कैसे", "क्यों", "कब", "कहाँ", "किस")):
            return (
                f"'{raw[:160]}' को लेकर सीधा फोकस यह रखो कि पहले नतीजा क्या चाहिए यह तय हो, फिर तुरंत अगला कदम उठाया जाए। "
                f"बताओ, इसे किस तरह आगे बढ़ाना है?"
            )

        v_key, mood = _detect_line_voice_profile(raw, fallback_voice=self.main_voice_key)
        if mood in ("emotional", "whisper"):
            return f"'{raw[:160]}' की गहराई समझ आ रही है। इसे हल्के ठहराव और सच्चे भाव के साथ संभालना सही रहेगा—आगे क्या करना है?"
        if mood in ("funny", "roast", "shout"):
            return f"'{raw[:160]}' सुनकर पूरा कॉमिक अंदाज़ बन रहा है! टाइमिंग और पंच सही बैठा दें तो मज़ा आ जाएगा—आगे क्या जोड़ना है?"
        return f"'{raw[:160]}' नोट हो गया है ({self.voice_profiles.get(v_key, {}).get('label', 'लीड वॉइस')})। बताओ, इसमें अगला कदम क्या रखना है?"

    def reply(self, text: str) -> str:
        raw = str(text or "").strip()[:MAX_SCRIPT_INPUT_CHARS]
        low = raw.lower()
        if not raw:
            return "बोलो ओम, क्या कहना या बनाना है?"

        explicit_name = _extract_explicit_speaker_name(raw)
        if explicit_name:
            self.set_explicit_name(explicit_name)

        if self.awaiting_confirm and self.pending_script and low in {
            "ok", "okay", "हाँ", "हां", "han", "haan", "yes",
            "बनाओ", "banao", "करो", "karo", "शुरू करो", "shuru karo",
        }:
            ans = self._activate_animation(self.pending_script)
            self.history.append({"input": raw[:1500], "reply": ans[:2500], "animation": True, "ts": int(time.time())})
            self._save_memory()
            return ans

        if self._explicit_animation_intent(low) or (not self._is_casual_chat(low) and self._looks_like_script(raw)):
            src = raw if (self._looks_like_script(raw) or len(raw) > 25) else (self.pending_script or self.active_script or raw)
            ans = self._activate_animation(src)
            self.history.append({"input": raw[:1500], "reply": ans[:2500], "animation": True, "ts": int(time.time())})
            self._save_memory()
            return ans

        self.awaiting_confirm = False
        llm_ans = self._call_llm(raw, animation_active=False)
        ans = llm_ans or self._dynamic_fallback(raw, low)
        self.history.append({"input": raw[:1500], "reply": ans[:2500], "animation": False, "ts": int(time.time())})
        self._save_memory()
        return ans


RedxBrain = A1RedixBrain
