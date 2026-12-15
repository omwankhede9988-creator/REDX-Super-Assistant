import json
import os
import re
import time


class CharacterLock:
    def __init__(self, name="मुख्य पात्र", outfit="", look="", voice_style="", photo_ref=""):
        self.name = name
        self.outfit = outfit
        self.look = look
        self.voice_style = voice_style
        self.photo_ref = photo_ref

    def to_dict(self):
        return {
            "name": self.name,
            "outfit": self.outfit,
            "look": self.look,
            "voice_style": self.voice_style,
            "photo_ref": self.photo_ref,
        }

    @classmethod
    def from_dict(cls, d: dict):
        d = d if isinstance(d, dict) else {}
        return cls(
            name=str(d.get("name") or "मुख्य पात्र"),
            outfit=str(d.get("outfit") or "तय पोशाक (बदलेगी नहीं)"),
            look=str(d.get("look") or "तय चेहरा व हुलिया (बदलेगा नहीं)"),
            voice_style=str(d.get("voice_style") or "तय आवाज़ व पिच (बदलेगी नहीं)"),
            photo_ref=str(d.get("photo_ref") or ""),
        )


class SceneBlock:
    def __init__(
        self,
        scene_number,
        beat,
        speaker,
        emotion,
        reaction,
        motion_cue,
        smooth_curve,
        bgm_cue,
        duration_ms=4500,
        start_ms=0,
        end_ms=4500,
        voice_tone="स्पष्ट व स्वाभाविक आवाज़",
    ):
        self.scene_number = scene_number
        self.beat = beat
        self.speaker = speaker
        self.emotion = emotion
        self.reaction = reaction
        self.motion_cue = motion_cue
        self.smooth_curve = smooth_curve
        self.bgm_cue = bgm_cue
        self.duration_ms = duration_ms
        self.start_ms = start_ms
        self.end_ms = end_ms
        self.voice_tone = voice_tone

    def _format_tc(self):
        s_sec = max(0, int(self.start_ms) // 1000)
        e_sec = max(s_sec, int(self.end_ms) // 1000)
        return f"{s_sec // 60:02d}:{s_sec % 60:02d} - {e_sec // 60:02d}:{e_sec % 60:02d}"

    def to_dict(self):
        return {
            "scene_number": self.scene_number,
            "scene_id": self.scene_number,
            "beat": self.beat,
            "script_segment": self.beat,
            "speaker": self.speaker,
            "speaker_mode": "solo_lead",
            "active_speakers": [self.speaker],
            "emotion": self.emotion,
            "category": self.emotion,
            "reaction": self.reaction,
            "reaction_style": self.reaction,
            "motion_cue": self.motion_cue,
            "action_cues": [self.motion_cue, self.reaction],
            "smooth_curve": self.smooth_curve,
            "bgm_cue": self.bgm_cue,
            "bgm_reaction": self.bgm_cue,
            "bgm_active_behavior": f"{self.bgm_cue} | {self.reaction}",
            "voice_tone": self.voice_tone,
            "duration_ms": self.duration_ms,
            "start_ms": self.start_ms,
            "end_ms": self.end_ms,
            "timecode": self._format_tc(),
            "audio_decision": {
                "mode": "locked_voice_sync",
                "bgm_enabled": True,
                "punch_cue": "झटका" in self.emotion or "टकराव" in self.emotion,
            },
            "visual_and_bg": {
                "background_mode": "सीन के अनुसार माहौल",
                "transition_rule": "सीन/स्थान बदलने पर ही बदलाव",
            },
        }


class RedxBrain:
    """
    REDX का कोर दिमाग:
    संदर्भ, मोड़/ट्विस्ट, किरदार के रिएक्शन, स्मूथ हरकतें और बीजीएम को जोड़कर काम करता है।
    """

    def __init__(self, memory_path=None):
        self.memory_path = memory_path or "redx_brain_memory.json"
        self.locked_photo = ""
        self.characters = [
            CharacterLock("पात्र 1", "तय पोशाक (बदलेगी नहीं)", "तय चेहरा व हुलिया (बदलेगा नहीं)", "स्वाभाविक व स्पष्ट आवाज़"),
            CharacterLock("पात्र 2", "तय पोशाक (बदलेगी नहीं)", "तय चेहरा व हुलिया (बदलेगा नहीं)", "तीखा व बदलता भाव"),
        ]
        self.history = []
        self._load_memory()

    def _load_memory(self):
        try:
            if self.memory_path and os.path.exists(self.memory_path):
                with open(self.memory_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self.locked_photo = str(data.get("locked_photo") or "")
                    self.history = list(data.get("history") or [])[-40:]
                    raw_chars = list(data.get("characters") or [])[:3]
                    if raw_chars:
                        self.characters = [CharacterLock.from_dict(c) for c in raw_chars]
        except Exception:
            pass

    def _save_memory(self):
        try:
            if not self.memory_path:
                return
            parent = os.path.dirname(os.path.abspath(self.memory_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(self.memory_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "locked_photo": self.locked_photo,
                        "characters": [c.to_dict() for c in self.characters[:3]],
                        "history": self.history[-40:],
                        "updated_at": int(time.time()),
                    },
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
        except Exception:
            pass

    def lock_photo(self, photo_path: str):
        p = str(photo_path or "").strip()
        if p:
            self.locked_photo = p
            if self.characters:
                self.characters[0].photo_ref = p
            self._save_memory()

    def _understand_beat(self, line_text: str, index: int = 1) -> dict:
        raw = str(line_text or "").strip()
        low = raw.lower()

        twist = any(
            k in low
            for k in (
                "मजा नहीं", "मज़ा नहीं", "बदल", "चेंज", "मोड़", "ट्विस्ट",
                "twist", "change", "नया", "खुद से", "फिर वही",
            )
        )

        if any(k in low for k in ("बाल लहरा", "हवा", "लहरा", "hair", "wind")):
            motion_cue = "बालों का स्मूथ लहराव व सिर की हल्की गति"
            smooth_curve = "sine_wave_smooth"
        elif any(k in low for k in ("बाल में हाथ", "हाथ फेर", "बालों में", "run hand", "touch hair")):
            motion_cue = "बालों में हाथ फेरने की सहज व बिना झटके वाली चाल"
            smooth_curve = "cubic_bezier_smooth"
        elif any(k in low for k in ("हाथ", "इशारा", "कदम", "चल", "मुड़", "hand", "walk", "turn")):
            motion_cue = "हाथ और शरीर की स्मूथ मूवमेंट"
            smooth_curve = "ease_in_out_quint"
        else:
            motion_cue = "चेहरे के भाव, आँखों की गति और लिप-सिंक का सहज तालमेल"
            smooth_curve = "ease_in_out_quad"

        if any(k in low for k in ("मुक्का", "चपटा", "मार", "टक्कर", "झटका", "गुस्सा", "रोस्ट", "punch", "hit")):
            emotion = "तीखा टकराव व झटका"
            reaction = "अचानक रिएक्शन, तीखा भाव और तुरंत रिकवरी"
            bgm_cue = "इम्पैक्ट बीट + बैकग्राउंड"
            voice_tone = "तीखी व कसी आवाज़"
        elif any(k in low for k in ("दर्द", "गम", "उदास", "आँसू", "सैड", "अकेला", "sad", "emotional", "इमोशन")):
            emotion = "गहरा इमोशन"
            reaction = "संजीदा भाव और शब्दों में स्वाभाविक ठहराव"
            bgm_cue = "सॉफ्ट इमोशनल बैकग्राउंड"
            voice_tone = "धीमी व भावुक आवाज़"
        elif any(k in low for k in ("मज़ाक", "मजाक", "हंसी", "कॉमेडी", "joke", "funny", "comedy", "पागल")):
            emotion = "अचानक पलटने वाला मज़ाक"
            reaction = "गंभीर चेहरे के बीच तीखा या मज़ेदार पलटाव"
            bgm_cue = "हल्का सस्पेंस व कॉमिक पंच"
            voice_tone = "चुटीली व स्वाभाविक आवाज़"
        else:
            emotion = "स्वाभाविक सीन"
            reaction = "संवाद के अनुसार भाव और मुद्रा में बदलाव"
            bgm_cue = "सीन के अनुसार हल्का बैकग्राउंड"
            voice_tone = "स्पष्ट व स्वाभाविक आवाज़"

        duration_ms = max(3500, min(9000, len(raw) * 90 + 2500))
        char_names = [c.name for c in self.characters[:3]] or ["पात्र 1", "पात्र 2"]
        speaker_name = char_names[(index - 1) % len(char_names)]

        return {
            "beat": raw,
            "speaker": speaker_name,
            "emotion": emotion,
            "reaction": reaction,
            "motion_cue": motion_cue,
            "smooth_curve": smooth_curve,
            "bgm_cue": bgm_cue,
            "voice_tone": voice_tone,
            "twist": twist,
            "duration_ms": duration_ms,
        }

    def build_scene_plan(self, text: str) -> dict:
        raw = str(text or "").strip()
        beats = [b.strip() for b in re.split(r"[\n।.!?]+", raw) if b.strip()]
        if not beats:
            beats = [raw or "शुरुआती दृश्य"]

        scenes = []
        total_ms = 0
        for idx, b in enumerate(beats[:12], start=1):
            info = self._understand_beat(b, index=idx)
            st_ms = total_ms
            dur_ms = info["duration_ms"]
            en_ms = st_ms + dur_ms
            total_ms = en_ms
            scenes.append(
                SceneBlock(
                    scene_number=idx,
                    beat=info["beat"][:140],
                    speaker=info["speaker"],
                    emotion=info["emotion"],
                    reaction=info["reaction"],
                    motion_cue=info["motion_cue"],
                    smooth_curve=info["smooth_curve"],
                    bgm_cue=info["bgm_cue"],
                    duration_ms=dur_ms,
                    start_ms=st_ms,
                    end_ms=en_ms,
                    voice_tone=info["voice_tone"],
                ).to_dict()
            )

        est_minutes = max(10.0, min(20.0, round(total_ms / 60000.0 + 10.0, 1)))
        cast_lock = {
            "locked_photo": self.locked_photo,
            "characters": [c.to_dict() for c in self.characters[:3]],
        }
        return {
            "ok": True,
            "brand": "REDX",
            "estimated_minutes": est_minutes,
            "total_duration_ms": total_ms,
            "cast_lock": cast_lock,
            "main_character_lock": cast_lock,
            "scenes": scenes,
        }

    def _is_question_like(self, text: str) -> bool:
        t = str(text or "").strip().lower()
        if "?" in t or "？" in t:
            return True
        q_tokens = (
            "क्या", "कैसे", "क्यों", "कब", "कौन", "कहाँ", "कितना", "कितने",
            "बताओ", "बताइए", "समझाओ", "kya", "kaise", "kyun", "kyu", "kab",
            "kaun", "kahan", "kitna", "batao", "samjhao",
        )
        return any(tok in t for tok in q_tokens)

    def reply(self, text: str) -> str:
        raw = str(text or "").strip()
        if not raw:
            return "स्क्रिप्ट या सीन दो ओम, उसी हिसाब से आगे बढ़ाते हैं।"

        first_info = self._understand_beat(raw, index=1)
        plan = self.build_scene_plan(raw)
        scene_count = len(plan.get("scenes") or [])
        recent = [str(h.get("input") or "").strip() for h in self.history[-5:]]
        is_repeat = raw in recent

        self.history.append({"input": raw[:600], "emotion": first_info["emotion"], "ts": int(time.time())})
        self._save_memory()

        has_lock = bool(self.locked_photo)
        lock_note = "लॉक फ़ोटो के पात्र को कायम रखते हुए" if has_lock else "मुख्य पात्र के हुलिए और कपड़ों को एक जैसा रखते हुए"

        if first_info["twist"] or is_repeat:
            variants = [
                f"पुराना अंदाज़ छोड़कर नया मोड़ लेते हैं। {lock_note} '{first_info['reaction']}' और '{first_info['bgm_cue']}' के साथ {scene_count} सीन का नया फ्लो तैयार है।",
                f"इस बार सीन का रुख बदला है—{lock_note} '{first_info['voice_tone']}' और '{first_info['motion_cue']}' पर फोकस रखा है। अब बताओ, अगला सीन किस तरफ ले जाना है?",
            ]
            return variants[len(self.history) % len(variants)]

        if self._is_question_like(raw) and len(raw) < 120:
            return (
                f"सीधी बात यह है कि '{raw}' के लिए {lock_note} सीन को '{first_info['emotion']}' के हिसाब से रखा गया है, "
                f"जिसमें आवाज़ '{first_info['voice_tone']}' और हरकत '{first_info['motion_cue']}' रहेगी। "
                f"चाहो तो इसे और गहरा या ज़्यादा मज़ेदार मोड़ दे सकते हैं।"
            )

        if "अगला सीन तैयार करें" in raw and has_lock:
            return (
                f"लॉक किए गए पात्र के साथ अगला सीन '{first_info['emotion']}' में सेट है—"
                f"आवाज़ '{first_info['voice_tone']}', {first_info['motion_cue']} और {first_info['bgm_cue']} के साथ। "
                f"स्क्रिप्ट की अगली लाइन दोगे तो सीन और साफ़ बैठ जाएगा।"
            )

        templates = [
            f"इस हिस्से को '{first_info['emotion']}' के साथ {lock_note} ढाला गया है। {first_info['reaction']} होगा और {first_info['motion_cue']} जुड़ेगा ({scene_count} सीन तैयार)।",
            f"स्क्रिप्ट का यह हिस्सा '{first_info['voice_tone']}' और '{first_info['bgm_cue']}' के साथ जमेगा। {lock_note} {first_info['reaction']} रखा गया है।",
            f"सीन तैयार है: {first_info['motion_cue']} के साथ '{first_info['emotion']}' का असर रहेगा और माहौल {lock_note} संतुलित रहेगा।",
        ]
        return templates[len(self.history) % len(templates)]
