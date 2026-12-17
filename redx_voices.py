import hashlib
import json
import os
import re
import time
import wave
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Tuple

try:
    from jnius import autoclass
    HAS_ANDROID_TTS = True
except Exception:
    autoclass = None
    HAS_ANDROID_TTS = False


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
    """Represents 'वॉइस के कपड़े' — tonal texture & delivery layer over core voice."""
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
    """
    Generates lightweight mouth/viseme cues and body motion cues so voice,
    mouth movement, and actions (walk, kneel, hop) stay aligned without heavy
    phone-side rendering overhead.
    """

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
    """
    'वॉइस के कपड़े' — smooth tonal outfits that change delivery feel without
    breaking the character's core identity.
    """

    def __init__(self):
        self.outfits: Dict[str, VoiceWardrobeOutfit] = {
            "signature_core": VoiceWardrobeOutfit(
                code="signature_core",
                hindi_name="सिग्नेचर कोर (एकदम मक्खन बैलेंस)",
                pitch_shift=0.0,
                rate_scale=1.0,
                energy_level=1.0,
                breath_gap_ms=130,
                mouth_intensity=1.0,
                default_motion="stand",
            ),
            "royal_swag": VoiceWardrobeOutfit(
                code="royal_swag",
                hindi_name="रॉयल स्वैग (भारी और ठहरा हुआ)",
                pitch_shift=-0.25,
                rate_scale=0.95,
                energy_level=1.15,
                breath_gap_ms=165,
                mouth_intensity=0.92,
                default_motion="walk",
            ),
            "street_punch": VoiceWardrobeOutfit(
                code="street_punch",
                hindi_name="स्ट्रीट पंच (तेज़, बेबाक और धारदार)",
                pitch_shift=0.22,
                rate_scale=1.10,
                energy_level=1.25,
                breath_gap_ms=105,
                mouth_intensity=1.15,
                default_motion="hop",
            ),
            "deep_emotion": VoiceWardrobeOutfit(
                code="deep_emotion",
                hindi_name="डीप इमोशन (धीमा, संवेदनशील और गहरा)",
                pitch_shift=-0.30,
                rate_scale=0.88,
                energy_level=0.82,
                breath_gap_ms=190,
                mouth_intensity=0.85,
                default_motion="kneel",
            ),
            "story_flow": VoiceWardrobeOutfit(
                code="story_flow",
                hindi_name="स्टोरी फ्लो (कहानी और सस्पेंस वाला बहाव)",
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
        if any(k in low for k in ("कहानी", "story", "किस्सा", "बकेटलिस्ट", "नॉट योर टाइप")):
            return self.outfits["story_flow"]
        return self.outfits.get(current_code) or self.outfits["signature_core"]


class RedxUltraVoiceEngine:
    """
    Lightweight, high-continuity voice & animation cue controller for REDX.
    Designed so heavy batch generation can run on GitHub while the phone app
    receives clean, instant, smooth dialogue & sync packets.
    """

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
        self._tts = None

        self.main_lock = CharacterLockSpec(
            character_id="CHAR_MAIN",
            name="REDX Main Hero",
            voice_key="redx_main",
            voice_fingerprint=hashlib.sha256(b"REDX_MAIN_LOCK_V2").hexdigest()[:16].upper(),
            wardrobe_code="signature_core",
            outfit_set="REDX_LOCKED_OUTFIT",
            appearance_lock="REDX_LOCKED_BODY_FACE",
            locked=True,
        )
        self._load_state()
        self._init_tts()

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

    def _init_tts(self) -> None:
        if not (HAS_ANDROID_TTS and autoclass):
            return
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            act = getattr(PythonActivity, "mActivity", None) or getattr(PythonActivity, "mSingleton", None)
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            if act is not None:
                self._tts = TextToSpeech(act, None)
        except Exception:
            self._tts = None

    @staticmethod
    def _smooth_lerp(prev_val: float, target_val: float, alpha: float = 0.65) -> float:
        # Blend gently so pitch/rate transitions feel butter-smooth instead of jarring jumps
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
        rules = [
            (("not your type", "नॉट योर टाइप"), "not_your_type"),
            (("bucketlist", "बकेटलिस्ट", "बकेट लिस्ट", "आरजे"), "rj_bucketlist"),
            (("carry", "कैरी", "मिनाटी"), "carryminati"),
            (("सलमान", "salman"), "salman_style"),
            (("शाहरुख", "srk", "shahrukh"), "srk_style"),
            (("rdj", "आरडीजे", "आयरन मैन"), "rdj_style"),
            (("डॉक्टर", "doctor"), "doctor_style"),
        ]
        for keys, vk in rules:
            if any(k in t for k in keys):
                return vk
        return self.active_voice_key

    def build_smooth_packet(
        self,
        text: str,
        speaker_id: str = "CHAR_MAIN",
        speaker_name: str = "REDX Main Hero",
        force_voice: Optional[str] = None,
        force_mood: Optional[str] = None,
    ) -> SmoothDialoguePacket:
        clean = re.sub(r"\s+", " ", str(text or "")).strip()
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

        pkt = SmoothDialoguePacket(
            packet_id=f"PKT_{int(time.time() * 1000)}",
            speaker_id=speaker_id,
            speaker_name=speaker_name,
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

    def dispatch_packet(self, pkt: SmoothDialoguePacket, write_wav: bool = False) -> dict:
        spoken = False
        if self._tts is not None and HAS_ANDROID_TTS and autoclass:
            try:
                Locale = autoclass("java.util.Locale")
                TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
                self._tts.setLanguage(Locale("hi", "IN"))
                self._tts.setPitch(float(pkt.pitch))
                self._tts.setSpeechRate(float(pkt.rate))
                self._tts.speak(pkt.smooth_text, TextToSpeech.QUEUE_FLUSH, None, pkt.packet_id)
                spoken = True
            except Exception:
                spoken = False

        wav_path = ""
        if write_wav:
            wav_path = os.path.join(self.export_dir, f"{pkt.packet_id}.wav")
            try:
                sr = 16000
                dur = max(0.25, min(3.5, len(pkt.smooth_text or "ok") * 0.035))
                with wave.open(wav_path, "w") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(sr)
                    wf.writeframes(b"\x00\x00" * int(sr * dur))
            except Exception:
                wav_path = ""

        return {
            "packet": pkt.to_dict(),
            "tts_spoken": spoken,
            "wav_path": wav_path,
        }
