import json
import os
import re
import time


class CharacterLock:
    def __init__(self, name="मुख्य पात्र", outfit="", look="", voice_style=""):
        self.name = name
        self.outfit = outfit
        self.look = look
        self.voice_style = voice_style

    def to_dict(self):
        return {
            "name": self.name,
            "outfit": self.outfit,
            "look": self.look,
            "voice_style": self.voice_style,
        }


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

    def to_dict(self):
        return {
            "scene_number": self.scene_number,
            "beat": self.beat,
            "speaker": self.speaker,
            "emotion": self.emotion,
            "reaction": self.reaction,
            "motion_cue": self.motion_cue,
            "smooth_curve": self.smooth_curve,
            "bgm_cue": self.bgm_cue,
            "duration_ms": self.duration_ms,
        }


class RedxBrain:
    """
    REDX का स्मार्ट कोर दिमाग:
    संदर्भ, मोड़/ट्विस्ट, किरदार के रिएक्शन, स्मूथ हरकतें और बीजीएम को जोड़कर काम करता है।
    """

    def __init__(self, memory_path=None):
        self.memory_path = memory_path or "redx_brain_memory.json"
        self.locked_photo = ""
        self.characters = [
            CharacterLock("पात्र 1", "तय पोशाक", "तय चेहरा व हुलिया", "स्वाभाविक व स्पष्ट आवाज़"),
            CharacterLock("पात्र 2", "तय पोशाक", "तय चेहरा व हुलिया", "तीखा व बदलता भाव"),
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
                        "characters": [c.to_dict() for c in self.characters],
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
            self._save_memory()

    def _understand_beat(self, line_text: str, index: int = 1) -> dict:
        raw = str(line_text or "").strip()
        low = raw.lower()

        # नियम 1: मोड़/बदलाव की पहचान
        twist = any(
            k in low
            for k in (
                "मजा नहीं", "मज़ा नहीं", "बदल", "चेंज", "मोड़", "ट्विस्ट",
                "twist", "change", "नया", "खुद से", "फिर वही",
            )
        )

        # नियम 2: स्मूथ हरकत (बाल, हाथ, शरीर, भाव)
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

        # भाव, रिएक्शन व बीजीएम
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
        return {
            "beat": raw,
            "speaker": "पात्र 1" if index % 2 == 1 else "पात्र 2",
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
            total_ms += info["duration_ms"]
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
                    duration_ms=info["duration_ms"],
                ).to_dict()
            )

        est_minutes = max(10.0, min(20.0, round(total_ms / 60000.0 + 10.0, 1)))
        return {
            "ok": True,
            "estimated_minutes": est_minutes,
            "scenes": scenes,
        }

    def reply(self, text: str) -> str:
        raw = str(text or "").strip()
        if not raw:
            return "स्क्रिप्ट या सीन दो ओम, मैं उसी के हिसाब से भाव, हरकत और बीजीएम सेट करता हूँ।"

        first_info = self._understand_beat(raw, index=1)
        plan = self.build_scene_plan(raw)
        recent = [str(h.get("input") or "").strip() for h in self.history[-5:]]
        is_repeat = raw in recent

        self.history.append({"input": raw[:600], "emotion": first_info["emotion"], "ts": int(time.time())})
        self._save_memory()

        if first_info["twist"] or is_repeat:
            return (
                f"नई दिशा और फ्रेश मोड़ के साथ तैयार: \"{raw}\"। "
                f"भाव: {first_info['emotion']} | आवाज़: {first_info['voice_tone']} | "
                f"हरकत: {first_info['motion_cue']} ({first_info['smooth_curve']}) | "
                f"रिएक्शन: {first_info['reaction']} | बीजीएम: {first_info['bgm_cue']} | "
                f"कुल सीन: {len(plan['scenes'])}।"
            )

        return (
            f"\"{raw}\" के लिए समझ बन गई—भाव: {first_info['emotion']} | "
            f"आवाज़: {first_info['voice_tone']} | हरकत: {first_info['motion_cue']} "
            f"({first_info['smooth_curve']}) | रिएक्शन: {first_info['reaction']} | "
            f"बीजीएम: {first_info['bgm_cue']} | कुल सीन: {len(plan['scenes'])}।"
        )
