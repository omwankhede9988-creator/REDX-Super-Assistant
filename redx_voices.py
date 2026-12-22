import hashlib
import json
import os
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional


MAX_PACKET_TEXT_CHARS = 32000

LEAD_ALIASES = {
    "redx",
    "redex",
    "redix",
    "redux",
    "a1 redx",
    "a1 radix",
    "a1 killu",
    "a1killu",
    "रेडिक्स",
    "रेडक्स",
}

VOICE_KEY_ALIAS_MAP = {
    "main_lead": "redx_main",
    "hero_deep": "royal_swag",
    "friend_energetic": "street_punch",
    "girl_sweet": "story_flow",
    "girl_sharp": "street_punch",
    "narrator_calm": "story_flow",
    "elder_male": "elder_male",
    "elder_female": "elder_female",
    "redx_main": "redx_main",
    "story_flow": "story_flow",
    "street_punch": "street_punch",
    "deep_emotion": "deep_emotion",
    "royal_swag": "royal_swag",
}


def _is_redx_speaker(name: str) -> bool:
    cleaned = re.sub(r"\s+", " ", str(name or "").strip().lower())
    if not cleaned:
        return False
    if cleaned in LEAD_ALIASES:
        return True
    return any(tok in cleaned for tok in ("redx", "redex", "redix", "redux", "a1 killu", "a1killu", "रेडिक्स", "रेडक्स"))


def _extract_explicit_bg(text: str) -> str:
    m = re.search(r"(?:बैकग्राउंड|background|bg)\s*[:=\-]\s*([^\n,|]+)", str(text or ""), flags=re.IGNORECASE)
    if not m:
        return ""
    tag = re.sub(r"[^a-zA-Z0-9_\u0900-\u097F]+", "_", m.group(1).strip().lower()).strip("_")
    return tag[:32]


def _strip_bg_tag(text: str) -> str:
    cleaned = re.sub(
        r"\s*[\[(]?\s*(?:बैकग्राउंड|background|bg)\s*[:=\-]\s*[^\]\n,|)]+[\])]?\s*",
        " ",
        str(text or ""),
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def _is_comedy_tone(script_tone: str) -> bool:
    tone = str(script_tone or "serious").strip().lower()
    return any(k in tone for k in ("comedy", "funny", "roast", "humor", "कॉमेडी", "मज़ाक"))


def _now_str() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _atomic_write_json(path: str, payload: dict) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_path = f"{path}.tmp.{os.getpid()}"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, path)


def _read_json_safe(path: str) -> Optional[dict]:
    try:
        if path and os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return None


@dataclass
class VoiceWardrobeOutfit:
    """भाव/डिलीवरी स्टाइल लेयर (बिना किसी भारी ऑडियो रेंडरिंग के)."""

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
class CharacterLockSpec:
    character_id: str
    name: str
    voice_key: str
    voice_fingerprint: str
    wardrobe_code: str
    outfit_set: str
    appearance_lock: str
    voice_ref_path: str = ""
    voice_engine: str = "user_clone"
    voice_locked: bool = True
    avoid_robotic_tts: bool = False
    identity_lock: bool = True
    mouth_style: str = "expressive_natural"
    motion_capabilities: List[str] = field(
        default_factory=lambda: ["stand", "walk", "run", "kneel", "hop", "gesture", "react"]
    )
    locked: bool = True

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class SmoothDialoguePacket:
    packet_id: str
    part_number: int
    total_parts: int
    speaker_id: str
    speaker_name: str
    voice_key: str
    voice_engine: str
    voice_locked: bool
    avoid_robotic_tts: bool
    voice_ref_path: str
    identity_lock: bool
    voice_identity_hash: str
    delivery_style: str
    wardrobe_code: str
    location_tag: str
    explicit_bg: str
    bg_selection_mode: str
    outfit_desc: str
    mood: str
    raw_text: str
    smooth_text: str
    pitch: float
    rate: float
    pause_before_ms: int
    pause_after_ms: int
    motion_tag: str
    sfx_cues: List[str] = field(default_factory=list)
    mouth_cues: List[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class MouthAndMotionSync:
    """हल्के माउथ/विज़ेम, लोकेशन-SFX और मोशन क्यूज़ (बिना फ़ोन पर भारी रेंडरिंग के)."""

    MOOD_MOTION_MAP = {
        "calm": "stand",
        "serious": "kneel",
        "comedy": "hop",
        "roast": "gesture",
        "shout": "hop",
        "whisper": "stand",
        "mumble": "stand",
        "sad": "kneel",
        "storyteller": "walk",
    }

    LOCATION_OUTFIT_MAP = {
        "school": "स्कूल यूनिफॉर्म (लोकेशन लॉक)",
        "farm": "खेत/गाँव की पोशाक",
        "market": "बाज़ार कैज़ुअल पोशाक",
        "street": "बाहर घूमने का आउटफिट",
        "street_night": "नाइट स्ट्रीट जैकेट (लोकेशन लॉक)",
        "flashback_childhood": "बचपन/फ़्लैशबैक पोशाक",
        "room": "कमरे/घर की पोशाक",
    }

    @staticmethod
    def detect_location(text: str, current_location: str = "room") -> tuple[str, str]:
        raw = str(text or "")
        explicit_bg = _extract_explicit_bg(raw)
        if explicit_bg:
            return f"custom_{explicit_bg}", explicit_bg

        low = raw.lower()
        if any(k in low for k in ("बचपन", "छोटा था", "फ्लैशबैक", "flashback", "childhood")):
            return "flashback_childhood", ""
        if any(k in low for k in ("स्कूल", "क्लास", "school", "classroom")):
            return "school", ""
        if any(k in low for k in ("खेत", "फसल", "गाँव", "गांव", "farm", "field", "बोरवेल")):
            return "farm", ""
        if any(k in low for k in ("बाज़ार", "बाजार", "market", "दुकान")):
            return "market", ""
        if any(k in low for k in ("सड़क", "रोड", "घूमने", "बाहर", "street", "रात", "night")):
            return "street_night" if any(n in low for n in ("रात", "night")) else "street", ""
        if any(k in low for k in ("कमरा", "रूम", "room", "घर")):
            return "room", ""
        return (current_location or "room"), ""

    @staticmethod
    def detect_delivery_style(text: str, comedy_allowed: bool = False) -> str:
        low = (text or "").lower()
        if "!" in low or any(k in low for k in ("चिल्ला", "shout", "खबरदार", "भागो")):
            return "shout_locked"
        if any(k in low for k in ("उम्म", "hmm", "हम्म", "मुँह", "मूँह", "बड़बड़ा", "mumble")):
            return "mumble_locked"
        if any(k in low for k in ("फुसफुस", "धीमे", "whisper")):
            return "whisper_locked"
        if any(k in low for k in ("रो", "आंसू", "दर्द", "सिसक", "cry")):
            return "pain_locked"
        if comedy_allowed and any(k in low for k in ("रोस्ट", "roast", "ताने", "धज्जियां")):
            return "roast_locked"
        if comedy_allowed and any(k in low for k in ("हंस", "हँस", "पंच", "joke")):
            return "comic_locked"
        return "natural_locked"

    @staticmethod
    def detect_sfx(text: str, location: str, comedy_allowed: bool = False) -> List[str]:
        low = (text or "").lower()
        base_loc = "street" if location == "street_night" else location
        sfx = [f"footsteps_{base_loc}"]
        if any(k in low for k in ("दौड़", "भाग", "run", "sprint")):
            sfx.append("fast_footsteps")
        if any(k in low for k in ("दरवाज़ा", "gate", "door")):
            sfx.append("door_creak_close")
        if any(k in low for k in ("ट्रेन", "station", "train")):
            sfx.append("distant_train_horn")
        if comedy_allowed and any(k in low for k in ("थप्पड़", "चांटा", "slap")):
            sfx.append("comic_slap_pop")
        return sfx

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
            cues.append(
                {
                    "idx": idx,
                    "word": w[:24],
                    "t_ms": cursor_ms,
                    "dur_ms": dur_ms,
                    "shape": shape,
                    "openness": openness,
                }
            )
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
    """डिलीवरी/मूड वॉर्डरोब प्रोफ़ाइल्स."""

    def __init__(self):
        self.outfits: Dict[str, VoiceWardrobeOutfit] = {
            "signature_core": VoiceWardrobeOutfit(
                code="signature_core",
                hindi_name="सिग्नेचर कोर (स्मूथ बैलेंस)",
                pitch_shift=0.0,
                rate_scale=1.0,
                energy_level=1.0,
                breath_gap_ms=130,
                mouth_intensity=1.0,
                default_motion="stand",
            ),
            "royal_swag": VoiceWardrobeOutfit(
                code="royal_swag",
                hindi_name="रॉयल स्वैग (ठहरा हुआ)",
                pitch_shift=-0.25,
                rate_scale=0.95,
                energy_level=1.15,
                breath_gap_ms=165,
                mouth_intensity=0.92,
                default_motion="walk",
            ),
            "street_punch": VoiceWardrobeOutfit(
                code="street_punch",
                hindi_name="स्ट्रीट पंच (तेज़ व बेबाक)",
                pitch_shift=0.22,
                rate_scale=1.10,
                energy_level=1.25,
                breath_gap_ms=105,
                mouth_intensity=1.15,
                default_motion="hop",
            ),
            "deep_emotion": VoiceWardrobeOutfit(
                code="deep_emotion",
                hindi_name="डीप इमोशन (धीमा व संवेदनशील)",
                pitch_shift=-0.30,
                rate_scale=0.88,
                energy_level=0.82,
                breath_gap_ms=190,
                mouth_intensity=0.85,
                default_motion="kneel",
            ),
            "story_flow": VoiceWardrobeOutfit(
                code="story_flow",
                hindi_name="स्टोरी फ्लो (कहानी का बहाव)",
                pitch_shift=-0.08,
                rate_scale=1.02,
                energy_level=1.05,
                breath_gap_ms=145,
                mouth_intensity=1.0,
                default_motion="walk",
            ),
        }

    def pick_wardrobe(
        self, text: str, mood: str, current_code: str = "signature_core", comedy_allowed: bool = False
    ) -> VoiceWardrobeOutfit:
        low = (text or "").lower()
        if any(k in low for k in ("स्वैग", "swag", "राजा", "रॉयल", "दमदार")):
            return self.outfits["royal_swag"]
        if comedy_allowed and (
            mood in ("roast", "shout", "comedy")
            or any(k in low for k in ("रोस्ट", "पंच", "बवाल", "तेज़", "punch", "स्ट्रीट"))
        ):
            return self.outfits["street_punch"]
        if mood in ("sad", "serious", "whisper") or any(k in low for k in ("सैड", "sad", "दर्द", "आंसू", "भावुक")):
            return self.outfits["deep_emotion"]
        if any(k in low for k in ("कहानी", "story", "किस्सा")):
            return self.outfits["story_flow"]
        return self.outfits.get(current_code) or self.outfits["signature_core"]


class RedxUltraVoiceEngine:
    """
    REDX के लिए हल्का डायलॉग, मोशन और स्टेट कंट्रोलर।
    REDX की आवाज़ क्लोन सैंपल पर लॉक रहती है, बाकी पात्रों के लिए नेचुरल non-robotic AI वॉइस कॉन्ट्रैक्ट।
    """

    VOICE_BASELINES = {
        "redx_main": {"pitch": 1.00, "rate": 1.00, "name": "REDX Lead (Clone Locked)"},
        "story_flow": {"pitch": 0.98, "rate": 1.01, "name": "Story Flow (Natural AI)"},
        "street_punch": {"pitch": 1.10, "rate": 1.12, "name": "Street Punch (Natural AI)"},
        "deep_emotion": {"pitch": 0.90, "rate": 0.92, "name": "Deep Emotion (Natural AI)"},
        "royal_swag": {"pitch": 0.88, "rate": 0.95, "name": "Royal Swag (Natural AI)"},
        "elder_male": {"pitch": 0.82, "rate": 0.88, "name": "Elder Male (Natural AI)"},
        "elder_female": {"pitch": 0.98, "rate": 0.90, "name": "Elder Female (Natural AI)"},
    }

    def __init__(self, storage_dir: str = "."):
        self.storage_dir = str(storage_dir or ".")
        os.makedirs(self.storage_dir, exist_ok=True)
        self.state_path = os.path.join(self.storage_dir, "redx_ultra_voice_state.json")
        self.export_dir = os.path.join(self.storage_dir, "redx_voice_packets")
        os.makedirs(self.export_dir, exist_ok=True)

        self.wardrobe = VocalWardrobeBank()
        self.sync_engine = MouthAndMotionSync()
        self.active_voice_key = "redx_main"
        self.active_wardrobe_code = "signature_core"
        self.active_mood = "calm"
        self.active_location = "room"
        self._last_pitch = 1.00
        self._last_rate = 1.00
        self.voice_refs: Dict[str, str] = {}

        self.main_lock = CharacterLockSpec(
            character_id="CHAR_LOCK",
            name="",
            voice_key="redx_main",
            voice_fingerprint=hashlib.sha256(b"REDX_LOCK_V3").hexdigest()[:16].upper(),
            wardrobe_code="signature_core",
            outfit_set="REDX_LOCKED_OUTFIT",
            appearance_lock="REDX_LOCKED_BODY_FACE",
            voice_ref_path="",
            voice_engine="user_clone",
            voice_locked=True,
            avoid_robotic_tts=False,
            identity_lock=True,
            locked=True,
        )
        self._load_voices_json_defaults()
        self._load_state()

    def _load_voices_json_defaults(self) -> None:
        roots = [
            os.path.abspath(self.storage_dir),
            os.path.abspath(os.path.dirname(__file__)),
            os.getcwd(),
        ]
        for root in roots:
            p = os.path.join(root, "assets", "voices", "voices.json")
            data = _read_json_safe(p)
            if not data:
                continue
            samples: Dict[str, str] = {}
            for key in ("lead_character", "lead", "redx"):
                cont = data.get(key)
                if isinstance(cont, dict) and isinstance(cont.get("samples"), dict):
                    samples.update(cont["samples"])
            if isinstance(data.get("samples"), dict):
                samples.update(data["samples"])
            for sample_key, rel_path in samples.items():
                if not rel_path:
                    continue
                cand = rel_path if os.path.isabs(str(rel_path)) else os.path.join(root, str(rel_path))
                if os.path.isfile(cand):
                    self.voice_refs.setdefault(f"redx_{sample_key}", cand)
            calm = samples.get("calm") or samples.get("base_calm") or ""
            if calm:
                cand = calm if os.path.isabs(calm) else os.path.join(root, calm)
                if os.path.isfile(cand):
                    self.voice_refs.setdefault("redx_main", cand)
                    self.main_lock.voice_ref_path = cand
            return

    @staticmethod
    def normalize_voice_key(voice_key: str) -> str:
        k = str(voice_key or "").strip()
        mapped = VOICE_KEY_ALIAS_MAP.get(k, "redx_main")
        return mapped if mapped in RedxUltraVoiceEngine.VOICE_BASELINES else "redx_main"

    def bind_voice_reference(self, voice_key: str, audio_path: str) -> None:
        vk = self.normalize_voice_key(voice_key)
        ap = str(audio_path or "").strip()
        if ap:
            self.voice_refs[vk] = ap
            if vk == "redx_main":
                self.main_lock.voice_ref_path = ap
            self.save_state()

    def _load_state(self) -> None:
        data = _read_json_safe(self.state_path)
        if not data:
            return
        self.active_voice_key = self.normalize_voice_key(str(data.get("active_voice_key") or "redx_main"))
        wc = str(data.get("active_wardrobe_code") or "signature_core")
        if wc in self.wardrobe.outfits:
            self.active_wardrobe_code = wc
        self.active_mood = str(data.get("active_mood") or "calm")
        self.active_location = str(data.get("active_location") or "room")
        self._last_pitch = float(data.get("last_pitch") or 1.0)
        self._last_rate = float(data.get("last_rate") or 1.0)
        if isinstance(data.get("voice_refs"), dict):
            for k, v in data["voice_refs"].items():
                if str(v or "").strip():
                    self.voice_refs[self.normalize_voice_key(k)] = str(v)
        if isinstance(data.get("main_lock"), dict):
            ml = data["main_lock"]
            self.main_lock.name = str(ml.get("name") or "").strip()
            self.main_lock.outfit_set = str(ml.get("outfit_set") or self.main_lock.outfit_set)
            self.main_lock.appearance_lock = str(ml.get("appearance_lock") or self.main_lock.appearance_lock)
            self.main_lock.wardrobe_code = str(ml.get("wardrobe_code") or self.active_wardrobe_code)
            self.main_lock.voice_ref_path = str(
                ml.get("voice_ref_path") or self.voice_refs.get("redx_main", "")
            )
            self.main_lock.voice_engine = "user_clone"
            self.main_lock.voice_locked = True
            self.main_lock.avoid_robotic_tts = False
            self.main_lock.identity_lock = bool(ml.get("identity_lock", True))
            if ml.get("voice_fingerprint"):
                self.main_lock.voice_fingerprint = str(ml["voice_fingerprint"])

    def save_state(self) -> None:
        _atomic_write_json(
            self.state_path,
            {
                "active_voice_key": self.active_voice_key,
                "active_wardrobe_code": self.active_wardrobe_code,
                "active_mood": self.active_mood,
                "active_location": self.active_location,
                "last_pitch": self._last_pitch,
                "last_rate": self._last_rate,
                "voice_refs": self.voice_refs,
                "main_lock": self.main_lock.to_dict(),
                "updated_at": _now_str(),
            },
        )

    def set_explicit_speaker_name(self, new_name: str) -> None:
        clean_nm = str(new_name or "").strip()
        if clean_nm:
            self.main_lock.name = clean_nm
            self.save_state()

    @staticmethod
    def _smooth_lerp(prev_val: float, target_val: float, alpha: float = 0.65) -> float:
        return round(prev_val + (target_val - prev_val) * alpha, 3)

    def detect_mood(self, text: str, script_tone: str = "serious") -> str:
        t = (text or "").lower()
        comedy_allowed = _is_comedy_tone(script_tone)
        if any(k in t for k in ("सैड", "sad", "रो", "आंसू", "दुख", "दर्द", "अकेला")):
            return "sad"
        if any(k in t for k in ("फुसफुस", "whisper")):
            return "whisper"
        if any(k in t for k in ("उम्म", "hmm", "हम्म", "बड़बड़ा", "mumble")):
            return "mumble"
        if comedy_allowed and any(k in t for k in ("रोस्ट", "roast", "ताने", "धज्जियां")):
            return "roast"
        if comedy_allowed and any(k in t for k in ("हंस", "हँस", "कॉमेडी", "comedy", "मज़ाक", "मजाक", "फनी", "जोक्स")):
            return "comedy"
        if any(k in t for k in ("चिल्ला", "गुस्सा", "shout", "बवाल", "क्या बकवास")):
            return "shout"
        if any(k in t for k in ("सीरियस", "serious", "गंभीर", "सच्चाई", "फैसला")):
            return "serious"
        return "calm"

    def detect_voice_key(self, text: str, is_lead: bool = True, comedy_allowed: bool = False) -> str:
        if is_lead:
            return "redx_main"
        t = (text or "").lower()
        if any(k in t for k in ("दादी", "नानी", "बुढ़िया", "बूढ़ी")):
            return "elder_female"
        if any(k in t for k in ("दादा", "नाना", "बूढ़ा", "बुज़ुर्ग")):
            return "elder_male"
        if comedy_allowed and any(k in t for k in ("रोस्ट", "पंच", "बवाल", "तेज़", "punch")):
            return "street_punch"
        if any(k in t for k in ("सैड", "sad", "दर्द", "आंसू", "भावुक")):
            return "deep_emotion"
        if any(k in t for k in ("स्वैग", "swag", "रॉयल", "दमदार")):
            return "royal_swag"
        if any(k in t for k in ("कहानी", "story", "किस्सा")):
            return "story_flow"
        return "story_flow"

    def build_smooth_packet(
        self,
        text: str,
        speaker_id: str = "",
        speaker_name: str = "",
        part_number: int = 1,
        total_parts: int = 1,
        force_voice: Optional[str] = None,
        force_mood: Optional[str] = None,
        allow_lead_override: bool = False,
        script_tone: str = "serious",
    ) -> SmoothDialoguePacket:
        comedy_allowed = _is_comedy_tone(script_tone)
        raw_clean = re.sub(r"\s+", " ", str(text or "")).strip()[:MAX_PACKET_TEXT_CHARS]
        explicit_bg = _extract_explicit_bg(raw_clean)
        clean = _strip_bg_tag(raw_clean) or raw_clean

        explicit_nm = str(speaker_name or "").strip()
        if explicit_nm:
            self.main_lock.name = explicit_nm
        resolved_name = explicit_nm or self.main_lock.name or "REDX"
        is_lead = _is_redx_speaker(resolved_name) or (not explicit_nm and not force_voice)

        if is_lead and not allow_lead_override:
            vkey = "redx_main"
        else:
            vkey = (
                self.normalize_voice_key(force_voice)
                if force_voice
                else self.detect_voice_key(clean, is_lead=is_lead, comedy_allowed=comedy_allowed)
            )

        voice_locked = bool(vkey == "redx_main" and not allow_lead_override)
        voice_engine = "user_clone" if voice_locked else "natural_non_robotic_ai"
        avoid_robotic_tts = not voice_locked

        mood = (
            force_mood
            if (force_mood in MouthAndMotionSync.MOOD_MOTION_MAP)
            else self.detect_mood(clean, script_tone=script_tone)
        )
        if not comedy_allowed and mood in {"comedy", "roast"}:
            mood = "serious"

        delivery = self.sync_engine.detect_delivery_style(clean, comedy_allowed=comedy_allowed)
        location, parsed_bg = self.sync_engine.detect_location(raw_clean, current_location=self.active_location)
        final_explicit_bg = explicit_bg or parsed_bg
        bg_mode = "script_directed" if final_explicit_bg else "auto_selected"

        outfit_desc = self.sync_engine.LOCATION_OUTFIT_MAP.get(location, self.main_lock.outfit_set)
        sfx_cues = self.sync_engine.detect_sfx(clean, location, comedy_allowed=comedy_allowed)
        outfit = self.wardrobe.pick_wardrobe(
            clean, mood, current_code=self.active_wardrobe_code, comedy_allowed=comedy_allowed
        )

        self.active_voice_key = vkey
        self.active_wardrobe_code = outfit.code
        self.active_mood = mood
        self.active_location = location

        base = self.VOICE_BASELINES.get(vkey, self.VOICE_BASELINES["redx_main"])
        if voice_locked:
            target_pitch = 1.00
            target_rate = 1.00
        else:
            target_pitch = max(0.55, min(1.55, base["pitch"] + outfit.pitch_shift))
            target_rate = max(0.65, min(1.45, base["rate"] * outfit.rate_scale))

        smooth_pitch = self._smooth_lerp(self._last_pitch, target_pitch, alpha=0.70)
        smooth_rate = self._smooth_lerp(self._last_rate, target_rate, alpha=0.70)
        self._last_pitch = smooth_pitch
        self._last_rate = smooth_rate

        smooth_text = re.sub(r"([।,.!?])", r"\1 ", clean)
        smooth_text = re.sub(r"\s+", " ", smooth_text).strip()
        motion = self.sync_engine.resolve_motion(clean, mood, fallback_motion=outfit.default_motion)
        mouth_cues = self.sync_engine.build_mouth_cues(smooth_text, intensity=outfit.mouth_intensity)

        safe_total = max(1, int(total_parts or 1))
        safe_part = max(1, min(safe_total, int(part_number or 1)))
        mood_sample = self.voice_refs.get(f"redx_{mood}") if voice_locked else ""
        voice_ref = mood_sample or self.voice_refs.get(vkey) or (self.main_lock.voice_ref_path if voice_locked else "")
        id_hash = hashlib.sha1(
            f"{self.main_lock.voice_fingerprint}|{resolved_name}|{vkey}|{voice_engine}|{voice_ref}".encode("utf-8")
        ).hexdigest()[:12]

        pkt = SmoothDialoguePacket(
            packet_id=f"PKT_P{safe_part}_{int(time.time() * 1000)}",
            part_number=safe_part,
            total_parts=safe_total,
            speaker_id=str(speaker_id or "").strip(),
            speaker_name=resolved_name,
            voice_key=vkey,
            voice_engine=voice_engine,
            voice_locked=voice_locked,
            avoid_robotic_tts=avoid_robotic_tts,
            voice_ref_path=voice_ref,
            identity_lock=True,
            voice_identity_hash=id_hash,
            delivery_style=delivery,
            wardrobe_code=outfit.code,
            location_tag=location,
            explicit_bg=final_explicit_bg,
            bg_selection_mode=bg_mode,
            outfit_desc=outfit_desc,
            mood=mood,
            raw_text=clean,
            smooth_text=smooth_text,
            pitch=smooth_pitch,
            rate=smooth_rate,
            pause_before_ms=75,
            pause_after_ms=outfit.breath_gap_ms,
            motion_tag=motion,
            sfx_cues=sfx_cues,
            mouth_cues=mouth_cues,
        )
        self.save_state()
        return pkt

    def dispatch_packet(self, pkt: SmoothDialoguePacket, job_queue_path: Optional[str] = None) -> dict:
        payload = pkt.to_dict()
        out_file = os.path.join(self.export_dir, f"{pkt.packet_id}.json")
        try:
            _atomic_write_json(out_file, payload)
        except Exception:
            out_file = ""

        if job_queue_path:
            existing = _read_json_safe(job_queue_path) or {}
            packets = list(existing.get("packets") or [])
            packets.append(payload)
            existing["packets"] = packets[-120:]
            existing["updated_at"] = int(time.time())
            try:
                _atomic_write_json(job_queue_path, existing)
            except Exception:
                pass

        self.save_state()
        return {
            "ok": True,
            "packet_path": out_file,
            "packet": payload,
        }
