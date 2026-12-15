import json
import os
import re
import time
from typing import Any, Dict, List, Optional


class CharacterProfile:
    def __init__(
        self,
        char_id: str,
        name: str,
        locked_photo_ref: str = "",
        appearance: str = "स्थिर चेहरा व पहचान",
        outfit: str = "तय पोशाक",
        voice_style: str = "स्वाभाविक व स्पष्ट टोन",
        default_mood: str = "स्वाभाविक",
    ):
        self.char_id = char_id
        self.name = name
        self.locked_photo_ref = locked_photo_ref
        self.appearance = appearance
        self.outfit = outfit
        self.voice_style = voice_style
        self.default_mood = default_mood

    def to_dict(self) -> Dict[str, Any]:
        return {
            "char_id": self.char_id,
            "name": self.name,
            "locked_photo_ref": self.locked_photo_ref,
            "appearance": self.appearance,
            "outfit": self.outfit,
            "voice_style": self.voice_style,
            "default_mood": self.default_mood,
        }


class MotionSpec:
    def __init__(
        self,
        face_expression: str,
        eye_brow_cue: str,
        hair_motion: str,
        hand_body_motion: str,
        easing_curve: str,
        anti_stiff_note: str,
    ):
        self.face_expression = face_expression
        self.eye_brow_cue = eye_brow_cue
        self.hair_motion = hair_motion
        self.hand_body_motion = hand_body_motion
        self.easing_curve = easing_curve
        self.anti_stiff_note = anti_stiff_note

    def to_dict(self) -> Dict[str, Any]:
        return {
            "face_expression": self.face_expression,
            "eye_brow_cue": self.eye_brow_cue,
            "hair_motion": self.hair_motion,
            "hand_body_motion": self.hand_body_motion,
            "easing_curve": self.easing_curve,
            "anti_stiff_note": self.anti_stiff_note,
        }


class SceneBeat:
    def __init__(
        self,
        index: int,
        text: str,
        speaker: str,
        category: str,
        mood: str,
        twist_flag: bool,
        pause_ms: int,
        duration_ms: int,
        bgm_cue: str,
        motion: MotionSpec,
    ):
        self.index = index
        self.text = text
        self.speaker = speaker
        self.category = category
        self.mood = mood
        self.twist_flag = twist_flag
        self.pause_ms = pause_ms
        self.duration_ms = duration_ms
        self.bgm_cue = bgm_cue
        self.motion = motion

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "text": self.text,
            "speaker": self.speaker,
            "category": self.category,
            "mood": self.mood,
            "twist_flag": self.twist_flag,
            "pause_ms": self.pause_ms,
            "duration_ms": self.duration_ms,
            "bgm_cue": self.bgm_cue,
            "motion": self.motion.to_dict(),
        }


class RemoteAnimationBrain:
    """
    बाहर (GitHub / रिमोट रनर) चलने वाला भारी स्क्रिप्ट, कैरेक्टर-लॉक व मोशन प्लानर।
    फ़ोन के अंदर भारी प्रोसेसिंग डालने के बजाय यहाँ पूरा सीन-डेटा तैयार करता है।
    """

    def __init__(self, state_file: str = "redx_remote_state.json"):
        self.state_file = state_file
        self.locked_photo_ref = ""
        self.characters: List[CharacterProfile] = [
            CharacterProfile("c1", "मुख्य पात्र", "", "स्थिर चेहरा व पहचान", "तय पोशाक", "तीखा व स्वाभाविक", "गंभीर/स्वाभाविक"),
            CharacterProfile("c2", "दूसरा पात्र", "", "स्थिर चेहरा व पहचान", "तय पोशाक", "बदलता लहज़ा", "संवादात्मक"),
        ]
        self.session_notes: List[Dict[str, Any]] = []
        self._load_state()

    def _load_state(self) -> None:
        try:
            if self.state_file and os.path.exists(self.state_file):
                with open(self.state_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self.locked_photo_ref = str(data.get("locked_photo_ref") or "")
                    self.session_notes = list(data.get("session_notes") or [])[-100:]
                    chars = data.get("characters")
                    if isinstance(chars, list) and chars:
                        loaded = []
                        for idx, item in enumerate(chars, start=1):
                            if isinstance(item, dict):
                                loaded.append(
                                    CharacterProfile(
                                        char_id=str(item.get("char_id") or f"c{idx}"),
                                        name=str(item.get("name") or f"पात्र {idx}"),
                                        locked_photo_ref=str(item.get("locked_photo_ref") or self.locked_photo_ref),
                                        appearance=str(item.get("appearance") or "स्थिर चेहरा व पहचान"),
                                        outfit=str(item.get("outfit") or "तय पोशाक"),
                                        voice_style=str(item.get("voice_style") or "स्वाभाविक टोन"),
                                        default_mood=str(item.get("default_mood") or "स्वाभाविक"),
                                    )
                                )
                        if loaded:
                            self.characters = loaded
        except Exception:
            pass

    def _save_state(self) -> None:
        try:
            if not self.state_file:
                return
            parent = os.path.dirname(os.path.abspath(self.state_file))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "locked_photo_ref": self.locked_photo_ref,
                        "characters": [c.to_dict() for c in self.characters],
                        "session_notes": self.session_notes[-100:],
                        "saved_at": int(time.time()),
                    },
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
        except Exception:
            pass

    def lock_master_character(self, photo_ref: str, name: str = "मुख्य पात्र", outfit: str = "") -> Dict[str, Any]:
        ref = str(photo_ref or "").strip()
        if ref:
            self.locked_photo_ref = ref
            for c in self.characters:
                if not c.locked_photo_ref or c.name == name:
                    c.locked_photo_ref = ref
                if outfit and c.name == name:
                    c.outfit = outfit
            self._save_state()
        return {
            "ok": bool(self.locked_photo_ref),
            "locked_photo_ref": self.locked_photo_ref,
            "characters": [c.to_dict() for c in self.characters],
        }

    def _detect_category_and_mood(self, line: str) -> Dict[str, Any]:
        low = line.lower()
        twist = any(
            k in low
            for k in (
                "मोड़", "ट्विस्ट", "बदल", "अचानक", "लेकिन", "मजा नहीं", "मज़ा नहीं",
                "twist", "change", "suddenly", "पर ",
            )
        )

        if any(k in low for k in ("दर्द", "गम", "आँसू", "रोना", "अकेला", "टूट", "सैड", "इमोशन", "sad", "pain")):
            category = "emotional_drama"
            mood = "गहरा दर्द व संजीदगी"
            bgm_cue = "सॉफ्ट पियानो / इमोशनल अंडरटोन"
            face_expr = "भीगी आँखों जैसा संजीदा भाव, हल्की सिकुड़ी भौंहें"
            eye_brow = "आँखों में ठहराव, पलकों की धीमी झपक"
            pause_ms = 650
        elif any(k in low for k in ("हंसी", "मज़ाक", "मजाक", "कॉमेडी", "पागल", "रोस्ट", "joke", "funny", "comedy")):
            category = "comedy_roast"
            mood = "तीखा तंज़ व चुटीला पलटाव"
            bgm_cue = "पंच बीट + हल्का सस्पेंस"
            face_expr = "एक आँख में तीखापन या अधूरी मुस्कान, अचानक पलटता भाव"
            eye_brow = "एक भौंह का उठना और तेज़ नज़र"
            pause_ms = 350
        elif any(k in low for k in ("प्यार", "दिल", "याद", "साथ", "लव", "love", "heart", "miss")):
            category = "romance_bond"
            mood = "कोमल जुड़ाव व खामोश एहसास"
            bgm_cue = "धीमा मेलोडी बैकग्राउंड"
            face_expr = "नरम मुस्कान और स्थिर लेकिन जीवंत नज़र"
            eye_brow = "सहज भौंहें और हल्का सिर का झुकाव"
            pause_ms = 500
        elif any(k in low for k in ("गुस्सा", "चपटा", "मुक्का", "मार", "लड़ाई", "टक्कर", "angry", "punch")):
            category = "intense_clash"
            mood = "तीव्र गुस्सा व टक्कर"
            bgm_cue = "हैवी इम्पैक्ट ड्रम + लो-एंड पल्स"
            face_expr = "कसा हुआ जबड़ा, तीखी आँखें और तनाव"
            eye_brow = "तीखी और सख्त भौंहें"
            pause_ms = 300
        else:
            category = "story_narrative"
            mood = "स्वाभाविक कहानी प्रवाह"
            bgm_cue = "सीन के अनुसार हल्का एम्बिएंट"
            face_expr = "संवाद के साथ बदलते स्वाभाविक भाव"
            eye_brow = "स्वाभाविक आँख-भौंह तालमेल"
            pause_ms = 400

        return {
            "category": category,
            "mood": mood,
            "twist": twist,
            "bgm_cue": bgm_cue,
            "face_expr": face_expr,
            "eye_brow": eye_brow,
            "pause_ms": pause_ms,
        }

    def _detect_motion(self, line: str, mood_info: Dict[str, Any]) -> MotionSpec:
        low = line.lower()
        if any(k in low for k in ("बाल लहरा", "हवा", "लहरा", "wind", "hair")):
            hair_motion = "बालों की लटों का क्रमिक लहराव (सिर के केंद्र से सिरे तक तरंग)"
            hand_body = "हल्का कंधा व गर्दन का संतुलित झुकाव"
            easing = "sine_wave_continuous"
        elif any(k in low for k in ("बाल में हाथ", "हाथ फेर", "बालों में", "run hand", "touch hair")):
            hair_motion = "हाथ की उंगलियों के साथ बालों की दिशा में नरम बदलाव"
            hand_body = "हाथ का उठना, बालों से गुजरना और स्वाभाविक वापसी"
            easing = "cubic_bezier_0_22_1_0_36_1"
        elif any(k in low for k in ("हाथ", "इशारा", "चल", "कदम", "खड़ा", "बैठ", "hand", "walk", "stand", "sit")):
            hair_motion = "हरकत के झटके से बालों की हल्की प्रतिक्रिया"
            hand_body = "हाथ/मुद्रा और शरीर के वजन का सहज संतुलन"
            easing = "ease_in_out_quint"
        else:
            hair_motion = "सूक्ष्म श्वास व गति के साथ बालों में हल्की जीवंतता"
            hand_body = "संवाद की लय के साथ हल्की मुद्रा व कंधों की गति"
            easing = "ease_in_out_quad"

        return MotionSpec(
            face_expression=mood_info["face_expr"],
            eye_brow_cue=mood_info["eye_brow"],
            hair_motion=hair_motion,
            hand_body_motion=hand_body,
            easing_curve=easing,
            anti_stiff_note="स्थिर/कड़क चेहरे से बचाव: हर बीट में सूक्ष्म पलक, सिर और मुद्रा बदलाव",
        )

    def _split_lines(self, script_text: str) -> List[str]:
        cleaned = str(script_text or "").strip()
        if not cleaned:
            return []
        parts = [p.strip() for p in re.split(r"[\n।.!?]+", cleaned) if p.strip()]
        return parts or [cleaned]

    def process_script(self, script_text: str, max_beats: int = 30) -> Dict[str, Any]:
        lines = self._split_lines(script_text)
        if not lines:
            return {
                "ok": False,
                "error": "खाली या अस्पष्ट स्क्रिप्ट—कम से कम एक सार्थक वाक्य या दृश्य दें।",
                "beats": [],
            }

        beats: List[SceneBeat] = []
        total_ms = 0
        for idx, line in enumerate(lines[:max_beats], start=1):
            char = self.characters[(idx - 1) % len(self.characters)]
            info = self._detect_category_and_mood(line)
            motion = self._detect_motion(line, info)
            duration_ms = max(3500, min(10000, len(line) * 95 + 2600))
            total_ms += duration_ms + info["pause_ms"]

            beats.append(
                SceneBeat(
                    index=idx,
                    text=line,
                    speaker=char.name,
                    category=info["category"],
                    mood=info["mood"],
                    twist_flag=info["twist"],
                    pause_ms=info["pause_ms"],
                    duration_ms=duration_ms,
                    bgm_cue=info["bgm_cue"],
                    motion=motion,
                )
            )

        summary_record = {
            "ts": int(time.time()),
            "beat_count": len(beats),
            "locked_photo_ref": self.locked_photo_ref,
            "preview": beats[0].text[:120],
        }
        self.session_notes.append(summary_record)
        self._save_state()

        return {
            "ok": True,
            "locked_photo_ref": self.locked_photo_ref,
            "beat_count": len(beats),
            "estimated_seconds": round(total_ms / 1000.0, 2),
            "characters": [c.to_dict() for c in self.characters],
            "beats": [b.to_dict() for b in beats],
        }

    def export_backup(self, backup_path: str) -> Dict[str, Any]:
        try:
            parent = os.path.dirname(os.path.abspath(backup_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            payload = {
                "exported_at": int(time.time()),
                "locked_photo_ref": self.locked_photo_ref,
                "characters": [c.to_dict() for c in self.characters],
                "session_notes": self.session_notes[-100:],
            }
            with open(backup_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            return {"ok": True, "backup_path": backup_path}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def import_backup(self, backup_path: str) -> Dict[str, Any]:
        try:
            if not os.path.exists(backup_path):
                return {"ok": False, "error": "बैकअप फ़ाइल नहीं मिली।"}
            with open(backup_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return {"ok": False, "error": "अमान्य बैकअप डेटा।"}
            self.locked_photo_ref = str(data.get("locked_photo_ref") or self.locked_photo_ref)
            self.session_notes = list(data.get("session_notes") or [])[-100:]
            self._save_state()
            return {"ok": True, "locked_photo_ref": self.locked_photo_ref}
        except Exception as e:
            return {"ok": False, "error": str(e)}
