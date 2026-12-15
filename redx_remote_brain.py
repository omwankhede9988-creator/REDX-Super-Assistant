import hashlib
import json
import os
import re
import time
from typing import Any, Dict, List, Optional


class CharacterIdentity:
    """
    एक बार तय होने के बाद कैरेक्टर की शक्ल, कपड़े, बाल, आवाज़ की पहचान
    और हर मूड में आवाज़ कैसे ढलेगी—यह सब संभालता है।
    """

    def __init__(
        self,
        char_id: str,
        name: str,
        role: str = "मुख्य किरदार",
        locked_photo_ref: str = "",
        face_lock: str = "एक ही चेहरा व मूल पहचान (बदलेगा नहीं)",
        outfit_lock: str = "तय पोशाक व रंग-संयोजन",
        hair_lock: str = "स्वाभाविक बाल—हवा व हरकत के साथ लहराने/बदलने योग्य",
        voice_base: str = "किरदार की अपनी मूल आवाज़ (ब्रांड सिग्नेचर वॉइस)",
    ):
        self.char_id = char_id
        self.name = name
        self.role = role
        self.locked_photo_ref = locked_photo_ref
        self.face_lock = face_lock
        self.outfit_lock = outfit_lock
        self.hair_lock = hair_lock
        self.voice_base = voice_base
        self.identity_hash = self._make_hash()

    def _make_hash(self) -> str:
        payload = f"{self.char_id}|{self.name}|{self.locked_photo_ref}|{self.face_lock}|{self.outfit_lock}|{self.voice_base}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    def update_lock(
        self,
        photo_ref: Optional[str] = None,
        outfit: Optional[str] = None,
        hair: Optional[str] = None,
        voice: Optional[str] = None,
    ) -> None:
        if photo_ref and str(photo_ref).strip():
            self.locked_photo_ref = str(photo_ref).strip()
        if outfit and str(outfit).strip():
            self.outfit_lock = str(outfit).strip()
        if hair and str(hair).strip():
            self.hair_lock = str(hair).strip()
        if voice and str(voice).strip():
            self.voice_base = str(voice).strip()
        self.identity_hash = self._make_hash()

    def build_voice_direction(self, mood_tag: str, intensity: str) -> Dict[str, str]:
        """
        वही किरदार—गुस्से, नाराज़गी, मज़ाक, चिल्लाने या दर्द में अपनी आवाज़ कैसे बदलेगा।
        """
        if mood_tag == "angry_shout":
            return {
                "base_identity": self.voice_base,
                "delivery": "तीखी, ऊँची और दबाव भरी आवाज़, शब्दों पर कड़ा ज़ोर",
                "pitch_shift": "+12% से +18% (तनाव के अनुसार)",
                "pace": "तेज़ व कट-टू-कट",
            }
        if mood_tag == "annoyed_upset":
            return {
                "base_identity": self.voice_base,
                "delivery": "नाराज़गी व बेरुखी भरी टोन, बीच में हल्का ठहराव",
                "pitch_shift": "+4% से +8%",
                "pace": "असमान व तल्ख़",
            }
        if mood_tag == "comedy_banter":
            return {
                "base_identity": self.voice_base,
                "delivery": "चुलबुली, तीखी व चुटीली टाइमिंग, पंच से ठीक पहले हल्का विराम",
                "pitch_shift": "+6% से +14% (पंच पर उतार-चढ़ाव)",
                "pace": "जीवंत व लयबद्ध",
            }
        if mood_tag == "sad_heartbreak":
            return {
                "base_identity": self.voice_base,
                "delivery": "भीगी, धीमी और भीतर तक चुभती हुई आवाज़",
                "pitch_shift": "-8% से -3%",
                "pace": "धीमी व ठहरी हुई",
            }
        if mood_tag == "romantic_warm":
            return {
                "base_identity": self.voice_base,
                "delivery": "नरम, शांत और गहराई भरी आवाज़",
                "pitch_shift": "-4% से +2%",
                "pace": "सहज व मधुर",
            }
        return {
            "base_identity": self.voice_base,
            "delivery": "स्वाभाविक व स्पष्ट कहानी-कथन",
            "pitch_shift": "0% (मूल संतुलन)",
            "pace": "संतुलित",
            "intensity_note": intensity,
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "char_id": self.char_id,
            "name": self.name,
            "role": self.role,
            "locked_photo_ref": self.locked_photo_ref,
            "face_lock": self.face_lock,
            "outfit_lock": self.outfit_lock,
            "hair_lock": self.hair_lock,
            "voice_base": self.voice_base,
            "identity_hash": self.identity_hash,
        }


class SceneVisualAndMotion:
    """
    सीन का बैकग्राउंड, ख्यालों/सपनों (dream/thought shift) का तुरंत बदलना,
    चेहरे के भाव, आँख-भौंह, बाल लहराना/हाथ फेरना, कैमरा और बीजीएम।
    """

    def __init__(
        self,
        scene_mode: str,
        background_shift: str,
        lighting_and_color: str,
        face_expression: str,
        eyes_and_brows: str,
        hair_motion: str,
        hand_and_body_motion: str,
        camera_move: str,
        bgm_cue: str,
        anti_stiff_guard: str,
    ):
        self.scene_mode = scene_mode
        self.background_shift = background_shift
        self.lighting_and_color = lighting_and_color
        self.face_expression = face_expression
        self.eyes_and_brows = eyes_and_brows
        self.hair_motion = hair_motion
        self.hand_and_body_motion = hand_and_body_motion
        self.camera_move = camera_move
        self.bgm_cue = bgm_cue
        self.anti_stiff_guard = anti_stiff_guard

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_mode": self.scene_mode,
            "background_shift": self.background_shift,
            "lighting_and_color": self.lighting_and_color,
            "face_expression": self.face_expression,
            "eyes_and_brows": self.eyes_and_brows,
            "hair_motion": self.hair_motion,
            "hand_and_body_motion": self.hand_and_body_motion,
            "camera_move": self.camera_move,
            "bgm_cue": self.bgm_cue,
            "anti_stiff_guard": self.anti_stiff_guard,
        }


class DirectedBeat:
    def __init__(
        self,
        beat_index: int,
        line: str,
        character: CharacterIdentity,
        genre: str,
        mood_tag: str,
        mood_label: str,
        intensity: str,
        twist: bool,
        pause_ms: int,
        duration_ms: int,
        voice_direction: Dict[str, str],
        visual_motion: SceneVisualAndMotion,
    ):
        self.beat_index = beat_index
        self.line = line
        self.character = character
        self.genre = genre
        self.mood_tag = mood_tag
        self.mood_label = mood_label
        self.intensity = intensity
        self.twist = twist
        self.pause_ms = pause_ms
        self.duration_ms = duration_ms
        self.voice_direction = voice_direction
        self.visual_motion = visual_motion

    def to_dict(self) -> Dict[str, Any]:
        return {
            "beat_index": self.beat_index,
            "line": self.line,
            "character_id": self.character.char_id,
            "character_name": self.character.name,
            "character_hash": self.character.identity_hash,
            "genre": self.genre,
            "mood_tag": self.mood_tag,
            "mood_label": self.mood_label,
            "intensity": self.intensity,
            "twist": self.twist,
            "pause_ms": self.pause_ms,
            "duration_ms": self.duration_ms,
            "voice_direction": self.voice_direction,
            "visual_motion": self.visual_motion.to_dict(),
        }


class RedxBrandDirectorEngine:
    """
    GitHub पर चलने वाला RedX ब्रांड एनिमेशन-डायरेक्टर इंजन।
    स्क्रिप्ट की हर पंक्ति को जीवंत सीन, बैकग्राउंड/ख्याल बदलाव,
    रिएक्शन, बाल/हाथ की हरकत, वॉइस-टोन और बैकअप/रिस्टोर में बदलता है।
    """

    def __init__(self, state_file: str = "redx_brand_state.json"):
        self.state_file = state_file
        self.master_photo_ref: str = ""
        self.characters: List[CharacterIdentity] = [
            CharacterIdentity("char_1", "मुख्य किरदार (RedX)", "लीड / कहानीकार"),
            CharacterIdentity("char_2", "दूसरा किरदार", "सह-पात्र / प्रतिवाद"),
            CharacterIdentity("char_3", "तीसरा किरदार", "सहायक / माहौल"),
        ]
        self.projects_log: List[Dict[str, Any]] = []
        self.load_state()

    def _parse_characters(self, raw_chars: Any, fallback_photo: str = "") -> List[CharacterIdentity]:
        loaded: List[CharacterIdentity] = []
        if isinstance(raw_chars, list) and raw_chars:
            for i, item in enumerate(raw_chars[:3], start=1):
                if isinstance(item, dict):
                    loaded.append(
                        CharacterIdentity(
                            char_id=str(item.get("char_id") or f"char_{i}"),
                            name=str(item.get("name") or f"किरदार {i}"),
                            role=str(item.get("role") or "पात्र"),
                            locked_photo_ref=str(item.get("locked_photo_ref") or fallback_photo),
                            face_lock=str(item.get("face_lock") or "एक ही चेहरा व मूल पहचान"),
                            outfit_lock=str(item.get("outfit_lock") or "तय पोशाक व रंग-संयोजन"),
                            hair_lock=str(item.get("hair_lock") or "स्वाभाविक बाल"),
                            voice_base=str(item.get("voice_base") or "किरदार की अपनी मूल आवाज़"),
                        )
                    )
        return loaded

    def load_state(self) -> None:
        try:
            if self.state_file and os.path.exists(self.state_file):
                with open(self.state_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self.master_photo_ref = str(data.get("master_photo_ref") or "")
                    self.projects_log = list(data.get("projects_log") or [])[-300:]
                    loaded = self._parse_characters(data.get("characters"), self.master_photo_ref)
                    if loaded:
                        self.characters = loaded
        except Exception:
            pass

    def save_state(self) -> None:
        try:
            if not self.state_file:
                return
            parent = os.path.dirname(os.path.abspath(self.state_file))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "updated_at": int(time.time()),
                        "master_photo_ref": self.master_photo_ref,
                        "characters": [c.to_dict() for c in self.characters[:3]],
                        "projects_log": self.projects_log[-300:],
                    },
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
        except Exception:
            pass

    def lock_character(
        self,
        char_id: str,
        photo_ref: Optional[str] = None,
        outfit: Optional[str] = None,
        hair: Optional[str] = None,
        voice: Optional[str] = None,
    ) -> Dict[str, Any]:
        if photo_ref and str(photo_ref).strip():
            self.master_photo_ref = str(photo_ref).strip()

        target = None
        for c in self.characters:
            if c.char_id == char_id or c.name == char_id:
                target = c
                break
        if target is None and self.characters:
            target = self.characters[0]

        if target:
            target.update_lock(
                photo_ref=photo_ref or self.master_photo_ref,
                outfit=outfit,
                hair=hair,
                voice=voice,
            )
            self.save_state()
            return {"ok": True, "character": target.to_dict()}
        return {"ok": False, "error": "किरदार नहीं मिला।"}

    def _detect_scene_and_mood(self, line: str) -> Dict[str, Any]:
        low = line.lower()
        twist = any(
            k in low
            for k in (
                "मोड़", "ट्विस्ट", "बदल", "अचानक", "लेकिन", "पर ", "मजा नहीं", "मज़ा नहीं",
                "ख्याल", "सपना", "याद", "फ्लैशबैक", "twist", "dream", "suddenly", "but ",
            )
        )

        if any(k in low for k in ("ख्याल", "सपना", "सोच में", "खो गया", "खो गई", "यादों में", "फ्लैशबैक", "dream", "imagination")):
            scene_mode = "dream_or_thought_shift"
            bg_shift = "तुरंत बैकग्राउंड शिफ़्ट: असल जगह से ख्यालों/यादों की दुनिया में सहज बदलाव"
            lighting = "सॉफ्ट ग्लो, गहरा कॉन्ट्रास्ट व ड्रीम-टोन"
            camera = "स्मूथ जूम-इन व सिनेमैटिक पैन"
        elif any(k in low for k in ("चिल्ला", "गुस्सा", "आग", "टक्कर", "मार", "चपटा", "मुक्का", "shout", "scream", "angry", "fight")):
            scene_mode = "high_impact_clash"
            bg_shift = "तीव्र बदलाव: तेज़ बैकग्राउंड शिफ़्ट व हाई-कॉन्ट्रास्ट फोकस"
            lighting = "तीव्र हाईलाइट व गहरी परछाइयाँ"
            camera = "तेज़ पुश-इन व डायनामिक एंगल"
        else:
            scene_mode = "live_story_scene"
            bg_shift = "सीन के मूड के अनुसार स्वाभाविक बैकग्राउंड बदलाव"
            lighting = "संतुलित व जीवंत प्रकाश"
            camera = "स्वाभाविक मीडियम/क्लोज़-अप फ्रेमिंग"

        if any(k in low for k in ("चिल्ला", "गुस्सा", "आग", "टक्कर", "मार", "चपटा", "मुक्का", "shout", "scream", "angry")):
            return {
                "genre": "intense_action_emotion",
                "mood_tag": "angry_shout",
                "mood_label": "तीव्र गुस्सा / चिल्लाहट / टक्कर",
                "intensity": "अत्यधिक तीव्र",
                "pause_ms": 300,
                "bgm": "हैवी इम्पैक्ट ड्रम + टेंशन पल्स",
                "expression": "कड़ा व जीवंत भाव, भावनाओं का पूरा उभार",
                "brows_eyes": "तीखी भौंहें, तनी हुई नज़र व तेज़ पलक-प्रतिक्रिया",
                "scene_mode": scene_mode,
                "bg_shift": bg_shift,
                "lighting": lighting,
                "camera": camera,
                "twist": twist,
            }

        if any(k in low for k in ("नाराज़", "नाराज", "रूठ", "चिढ़", "बेरुख", "upset", "annoyed")):
            return {
                "genre": "upset_reaction",
                "mood_tag": "annoyed_upset",
                "mood_label": "नाराज़गी / रूठना / तल्ख़ी",
                "intensity": "उच्च",
                "pause_ms": 450,
                "bgm": "हल्का ड्रामेटिक अंडरटोन",
                "expression": "नाराज़ व ठहरा हुआ भाव, मुँह व जबड़े में सूक्ष्म खिंचाव",
                "brows_eyes": "भौंहों का सख्त झुकाव व साइड-लुक नज़र",
                "scene_mode": scene_mode,
                "bg_shift": bg_shift,
                "lighting": lighting,
                "camera": camera,
                "twist": twist,
            }

        if any(k in low for k in ("कॉमेडी", "हंसी", "मज़ाक", "मजाक", "रोस्ट", "पागल", "चुटकुला", "funny", "comedy", "roast", "joke")):
            return {
                "genre": "comedy_and_roast",
                "mood_tag": "comedy_banter",
                "mood_label": "कॉमेडी / मज़ाक / तीखा तंज़",
                "intensity": "तेज़ व चुटीला",
                "pause_ms": 350,
                "bgm": "पंच बीट + हल्का सस्पेंस ड्रॉप",
                "expression": "चुटीली मुस्कान या तीखा व्यंग्य, अचानक बदलता भाव",
                "brows_eyes": "भौंहों का चपल उठना व तेज़ नज़र",
                "scene_mode": scene_mode,
                "bg_shift": bg_shift,
                "lighting": lighting,
                "camera": camera,
                "twist": twist,
            }

        if any(k in low for k in ("दर्द", "दुख", "गम", "आँसू", "रोना", "अकेला", "टूट", "संघर्ष", "सैड", "sad", "pain", "cry")):
            return {
                "genre": "pain_and_struggle",
                "mood_tag": "sad_heartbreak",
                "mood_label": "गहरा दर्द / आँसू / संघर्ष",
                "intensity": "गहरा व संवेदनशील",
                "pause_ms": 650,
                "bgm": "धीमा इमोशनल म्यूज़िक + गहरा ठहराव",
                "expression": "भीगी आँखों जैसा संजीदा भाव, दिल छू लेने वाली गंभीरता",
                "brows_eyes": "हल्की सिकुड़ी भौंहें व नम/स्थिर नज़र",
                "scene_mode": scene_mode,
                "bg_shift": bg_shift,
                "lighting": lighting,
                "camera": camera,
                "twist": twist,
            }

        if any(k in low for k in ("प्यार", "दिल", "याद", "साथ", "मोहब्बत", "लव", "love", "heart", "miss")):
            return {
                "genre": "love_and_memory",
                "mood_tag": "romantic_warm",
                "mood_label": "प्यार / यादें / गहरा एहसास",
                "intensity": "कोमल व गहरा",
                "pause_ms": 500,
                "bgm": "धीमा मेलोडी साउंडट्रैक",
                "expression": "नरम व भावुक मुस्कान, खामोश एहसास",
                "brows_eyes": "सहज भौंहें व नरम नज़र",
                "scene_mode": scene_mode,
                "bg_shift": bg_shift,
                "lighting": lighting,
                "camera": camera,
                "twist": twist,
            }

        return {
            "genre": "life_narrative",
            "mood_tag": "natural_story",
            "mood_label": "स्वाभाविक कहानी व संवाद",
            "intensity": "संतुलित",
            "pause_ms": 400,
            "bgm": "सीन के अनुरूप हल्का एम्बिएंट",
            "expression": "संवाद के साथ बदलते स्वाभाविक भाव",
            "brows_eyes": "स्वाभाविक आँख-भौंह तालमेल",
            "scene_mode": scene_mode,
            "bg_shift": bg_shift,
            "lighting": lighting,
            "camera": camera,
            "twist": twist,
        }

    def _detect_hair_and_body(self, line: str) -> Dict[str, str]:
        low = line.lower()
        if any(k in low for k in ("बाल लहरा", "लहरा", "हवा", "wind", "hair wave")):
            return {
                "hair_motion": "बालों की लटों का क्रमिक व तरंगित लहराव (जड़ से सिरे तक)",
                "hand_body": "लहराव के साथ सिर, गर्दन व कंधों का सहज संतुलन",
            }
        if any(k in low for k in ("बाल में हाथ", "हाथ फेर", "बालों में", "run hand", "touch hair")):
            return {
                "hair_motion": "हाथ की उंगलियों के साथ बालों की दिशा में नरम व स्पष्ट बदलाव",
                "hand_body": "हाथ का उठना, बालों से गुजरना व स्वाभाविक मुद्रा में लौटना",
            }
        if any(k in low for k in ("हाथ", "इशारा", "चल", "कदम", "खड़ा", "बैठ", "hand", "walk", "stand", "sit")):
            return {
                "hair_motion": "हरकत व गति के साथ बालों में स्वाभाविक अनुक्रिया",
                "hand_body": "हाथों की मुद्रा, शरीर के झुकाव व कदमों में सहज प्रवाह",
            }
        return {
            "hair_motion": "श्वास व हल्की सिर-गति के साथ बालों में सूक्ष्म जीवंतता",
            "hand_body": "संवाद की लय के साथ हाथ व शरीर की हल्की स्वाभाविक गति",
        }

    def _split_lines(self, script_text: str) -> List[str]:
        cleaned = str(script_text or "").strip()
        if not cleaned:
            return []
        parts = [p.strip() for p in re.split(r"[\n।.!?]+", cleaned) if p.strip()]
        return parts or [cleaned]

    def direct_script(self, script_text: str, max_beats: int = 80) -> Dict[str, Any]:
        lines = self._split_lines(script_text)
        if not lines:
            return {
                "ok": False,
                "error": "कृपया कहानी या स्क्रिप्ट की कम से कम एक लाइन दें।",
                "beats": [],
            }

        beats: List[DirectedBeat] = []
        total_ms = 0

        for idx, line in enumerate(lines[:max_beats], start=1):
            char = self.characters[(idx - 1) % len(self.characters)]
            info = self._detect_scene_and_mood(line)
            motion = self._detect_hair_and_body(line)
            voice_dir = char.build_voice_direction(info["mood_tag"], info["intensity"])
            duration_ms = max(3500, min(12000, len(line) * 100 + 2600))
            total_ms += duration_ms + info["pause_ms"]

            visual = SceneVisualAndMotion(
                scene_mode=info["scene_mode"],
                background_shift=info["bg_shift"],
                lighting_and_color=info["lighting"],
                face_expression=info["expression"],
                eyes_and_brows=info["brows_eyes"],
                hair_motion=motion["hair_motion"],
                hand_and_body_motion=motion["hand_body"],
                camera_move=info["camera"],
                bgm_cue=info["bgm"],
                anti_stiff_guard="कड़े/स्थिर चेहरे से बचाव: हर बीट में सूक्ष्म पलक, सिर व मुद्रा बदलाव",
            )

            beats.append(
                DirectedBeat(
                    beat_index=idx,
                    line=line,
                    character=char,
                    genre=info["genre"],
                    mood_tag=info["mood_tag"],
                    mood_label=info["mood_label"],
                    intensity=info["intensity"],
                    twist=info["twist"],
                    pause_ms=info["pause_ms"],
                    duration_ms=duration_ms,
                    voice_direction=voice_dir,
                    visual_motion=visual,
                )
            )

        self.projects_log.append(
            {
                "ts": int(time.time()),
                "beat_count": len(beats),
                "master_photo_ref": self.master_photo_ref,
                "lead_line": beats[0].line[:120],
            }
        )
        self.save_state()

        return {
            "ok": True,
            "engine": "RedxBrandDirectorEngine",
            "master_photo_ref": self.master_photo_ref,
            "beat_count": len(beats),
            "estimated_seconds": round(total_ms / 1000.0, 2),
            "characters": [c.to_dict() for c in self.characters[:3]],
            "beats": [b.to_dict() for b in beats],
        }

    def reply(self, text: str) -> str:
        raw = str(text or "").strip()
        if not raw:
            return "सीन या स्क्रिप्ट दो ओम, मैं मूड, रिएक्शन, बाल/हाथ की हरकत और बीजीएम के साथ डायरेक्शन तैयार करता हूँ।"
        res = self.direct_script(raw, max_beats=12)
        if not res.get("ok") or not res.get("beats"):
            return str(res.get("error") or "डायरेक्शन तैयार नहीं हो सका।")
        first = res["beats"][0]
        vm = first.get("visual_motion") or {}
        return (
            f"डायरेक्शन तैयार: \"{first.get('line')}\" | मूड: {first.get('mood_label')} | "
            f"हरकत: {vm.get('hair_motion')} व {vm.get('hand_and_body_motion')} | "
            f"बीजीएम: {vm.get('bgm_cue')} | कुल बीट्स: {res.get('beat_count')}।"
        )

    def backup_to_json(self, file_path: str) -> Dict[str, Any]:
        try:
            parent = os.path.dirname(os.path.abspath(file_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            data = {
                "exported_at": int(time.time()),
                "master_photo_ref": self.master_photo_ref,
                "characters": [c.to_dict() for c in self.characters[:3]],
                "projects_log": self.projects_log[-300:],
            }
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return {"ok": True, "file_path": file_path}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def restore_from_json(self, file_path: str) -> Dict[str, Any]:
        try:
            if not os.path.exists(file_path):
                return {"ok": False, "error": "बैकअप फ़ाइल नहीं मिली।"}
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return {"ok": False, "error": "अमान्य बैकअप फ़ाइल।"}
            self.master_photo_ref = str(data.get("master_photo_ref") or self.master_photo_ref)
            self.projects_log = list(data.get("projects_log") or [])[-300:]
            loaded = self._parse_characters(data.get("characters"), self.master_photo_ref)
            if loaded:
                self.characters = loaded
            self.save_state()
            return {"ok": True, "master_photo_ref": self.master_photo_ref, "characters": [c.to_dict() for c in self.characters]}
        except Exception as e:
            return {"ok": False, "error": str(e)}
