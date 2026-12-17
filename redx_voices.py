import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional


MAX_PACKET_TEXT_CHARS = 32000


def _now_str() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _atomic_write_json(path: str, payload: dict) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_path = f"{path}.tmp.{os.getpid()}"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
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
    wardrobe_code: str
    mood: str
    raw_text: str
    smooth_text: str
    pitch: float
    rate: float
    pause_before_ms: int
    pause_after_ms: int
    motion_tag: str
    mouth_cues: List[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class MouthAndMotionSync:
    """हल्के माउथ/विज़ेम और मोशन क्यूज़ (बिना फ़ोन पर भारी रेंडरिंग के)."""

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

    def pick_wardrobe(self, text: str, mood: str, current_code: str = "signature_core") -> VoiceWardrobeOutfit:
        low = (text or "").lower()
        if any(k in low for k in ("स्वैग", "swag", "राजा", "रॉयल", "दमदार")):
            return self.outfits["royal_swag"]
        if any(k in low for k in ("रोस्ट", "पंच", "बवाल", "तेज़", "punch", "स्ट्रीट")):
            return self.outfits["street_punch"]
        if mood in ("sad", "serious") or any(k in low for k in ("सैड", "sad", "दर्द", "आंसू", "भावुक")):
            return self.outfits["deep_emotion"]
        if any(k in low for k in ("कहानी", "story", "किस्सा")):
            return self.outfits["story_flow"]
        return self.outfits.get(current_code) or self.outfits["signature_core"]


class RedxUltraVoiceEngine:
    """
    REDX के लिए हल्का डायलॉग, मोशन और स्टेट कंट्रोलर।
    भारी रेंडरिंग और लोकल TTS से मुक्त; केवल साफ़ नाम आने पर ही नाम लेता है।
    """

    VOICE_BASELINES = {
        "redx_main": {"pitch": 1.00, "rate": 1.00, "name": "REDX Lead"},
        "story_flow": {"pitch": 0.98, "rate": 1.01, "name": "Story Flow"},
        "street_punch": {"pitch": 1.10, "rate": 1.12, "name": "Street Punch"},
        "deep_emotion": {"pitch": 0.90, "rate": 0.92, "name": "Deep Emotion"},
        "royal_swag": {"pitch": 0.88, "rate": 0.95, "name": "Royal Swag"},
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
        self._last_pitch = 1.00
        self._last_rate = 1.00

        self.main_lock = CharacterLockSpec(
            character_id="CHAR_LOCK",
            name="",
            voice_key="redx_main",
            voice_fingerprint=hashlib.sha256(b"REDX_LOCK_V3").hexdigest()[:16].upper(),
            wardrobe_code="signature_core",
            outfit_set="REDX_LOCKED_OUTFIT",
            appearance_lock="REDX_LOCKED_BODY_FACE",
            locked=True,
        )
        self._load_state()

    def _load_state(self) -> None:
        data = _read_json_safe(self.state_path)
        if not data:
            return
        vk = str(data.get("active_voice_key") or "redx_main")
        if vk in self.VOICE_BASELINES:
            self.active_voice_key = vk
        wc = str(data.get("active_wardrobe_code") or "signature_core")
        if wc in self.wardrobe.outfits:
            self.active_wardrobe_code = wc
        self.active_mood = str(data.get("active_mood") or "calm")
        self._last_pitch = float(data.get("last_pitch") or 1.0)
        self._last_rate = float(data.get("last_rate") or 1.0)
        if isinstance(data.get("main_lock"), dict):
            ml = data["main_lock"]
            self.main_lock.name = str(ml.get("name") or "").strip()
            self.main_lock.outfit_set = str(ml.get("outfit_set") or self.main_lock.outfit_set)
            self.main_lock.appearance_lock = str(ml.get("appearance_lock") or self.main_lock.appearance_lock)
            self.main_lock.wardrobe_code = str(ml.get("wardrobe_code") or self.active_wardrobe_code)

    def save_state(self) -> None:
        _atomic_write_json(
            self.state_path,
            {
                "active_voice_key": self.active_voice_key,
                "active_wardrobe_code": self.active_wardrobe_code,
                "active_mood": self.active_mood,
                "last_pitch": self._last_pitch,
                "last_rate": self._last_rate,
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

    def detect_voice_key(self, text: str) -> str:
        t = (text or "").lower()
        if any(k in t for k in ("रोस्ट", "पंच", "बवाल", "तेज़", "punch")):
            return "street_punch"
        if any(k in t for k in ("सैड", "sad", "दर्द", "आंसू", "भावुक")):
            return "deep_emotion"
        if any(k in t for k in ("स्वैग", "swag", "रॉयल", "दमदार")):
            return "royal_swag"
        if any(k in t for k in ("कहानी", "story", "किस्सा")):
            return "story_flow"
        return self.active_voice_key

    def build_smooth_packet(
        self,
        text: str,
        speaker_id: str = "",
        speaker_name: str = "",
        part_number: int = 1,
        total_parts: int = 1,
        force_voice: Optional[str] = None,
        force_mood: Optional[str] = None,
    ) -> SmoothDialoguePacket:
        clean = re.sub(r"\s+", " ", str(text or "")).strip()[:MAX_PACKET_TEXT_CHARS]
        explicit_nm = str(speaker_name or "").strip()
        if explicit_nm:
            self.main_lock.name = explicit_nm
        resolved_name = explicit_nm or self.main_lock.name

        vkey = force_voice if (force_voice in self.VOICE_BASELINES) else self.detect_voice_key(clean)
        mood = force_mood if (force_mood in MouthAndMotionSync.MOOD_MOTION_MAP) else self.detect_mood(clean)
        outfit = self.wardrobe.pick_wardrobe(clean, mood, current_code=self.active_wardrobe_code)

        self.active_voice_key = vkey
        self.active_wardrobe_code = outfit.code
        self.active_mood = mood
        self.main_lock.wardrobe_code = outfit.code

        base = self.VOICE_BASELINES.get(vkey, self.VOICE_BASELINES["redx_main"])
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

        pkt = SmoothDialoguePacket(
            packet_id=f"PKT_P{safe_part}_{int(time.time() * 1000)}",
            part_number=safe_part,
            total_parts=safe_total,
            speaker_id=str(speaker_id or "").strip(),
            speaker_name=resolved_name,
            voice_key=vkey,
            wardrobe_code=outfit.code,
            mood=mood,
            raw_text=clean,
            smooth_text=smooth_text,
            pitch=smooth_pitch,
            rate=smooth_rate,
            pause_before_ms=75,
            pause_after_ms=outfit.breath_gap_ms,
            motion_tag=motion,
            mouth_cues=mouth_cues,
        )
        self.save_state()
        return pkt

    def dispatch_packet(self, pkt: SmoothDialoguePacket) -> dict:
        self.save_state()
        return {
            "ok": True,
            "packet": pkt.to_dict(),
        }
