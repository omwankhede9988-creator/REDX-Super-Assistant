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
    REDX का स्क्रिप्ट-टू-स्मूथ-वीडियो दिमाग:
    सिर्फ स्क्रिप्ट से हर सीन की स्मूथ हरकत (बाल लहराना, बालों में हाथ फेरना,
    भाव, रिएक्शन, टाइमिंग कर्व और बीजीएम) तैयार करता है।
    """

    def __init__(self, memory_path=None):
        self.memory_path = memory_path or "redx_brain_memory.json"
        self.locked_photo = ""
        self.characters = [
            CharacterLock("पात्र 1", "तय पोशाक", "तय चेहरा व हुलिया", "स्वाभाविक व स्पष्ट आवाज़"),
            CharacterLock("पात्र 2", "तय पोशाक", "तय चेहरा व हुलिया", "तुरंत बदलता भाव व लहज़ा"),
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
                    self.history = list(data.get("history") or [])[-30:]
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
                        "history": self.history[-30:],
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

    def _analyze_line(self, line_text: str, index: int = 1) -> dict:
        raw = str(line_text or "").strip()
        low = raw.lower()

        if any(k in low for k in ("बाल लहरा", "हवा", "लहरा", "wind", "hair")):
            motion_cue = "हवा के झोंके से बालों का स्मूथ लहराना और सिर का हल्का झुकाव"
            smooth_curve = "sine_wave_smooth (60fps ease-in-out)"
        elif any(k in low for k in ("बाल में हाथ", "हाथ फेर", "बालों में", "run hand", "touch hair")):
            motion_cue = "हाथ उठाकर स्मूथ तरीके से बालों में हाथ फेरना व उंगलियों की सहज चाल"
            smooth_curve = "cubic_bezier_smooth (slow_start_soft_end)"
        elif any(k in low for k in ("हाथ", "इशारा", "कदम", "चल", "मुड़", "hand", "walk", "turn")):
            motion_cue = "हाथ और शरीर की सहज, बिना झटके वाली स्मूथ हरकत"
            smooth_curve = "ease_in_out_quint"
        else:
            motion_cue = "स्वाभाविक श्वास, आँखों की झपक और चेहरे के भावों का स्मूथ बदलाव"
            smooth_curve = "ease_in_out_quad"

        if any(k in low for k in ("मुक्का", "चपटा", "मार", "टक्कर", "झटका", "गुस्सा", "रोस्ट", "punch", "hit")):
            emotion = "तीखा तेवर / झटका"
            reaction = "तेज़ रिएक्शन, पलक/भौंह का सटीक भाव और तुरंत स्थिर होना"
            bgm_cue = "इम्पैक्ट ट्रांज़िशन + संतुलित बैकग्राउंड"
        elif any(k in low for k in ("दर्द", "गम", "उदास", "आँसू", "सैड", "अकेला", "sad", "emotional")):
            emotion = "गहरा इमोशन / ठहराव"
            reaction = "धीमी नज़र, कोमल भाव और आवाज़ में स्वाभाविक ठहराव"
            bgm_cue = "सॉफ्ट इमोशनल बैकग्राउंड"
        elif any(k in low for k in ("मज़ाक", "मजाक", "हंसी", "कॉमेडी", "joke", "funny", "comedy")):
            emotion = "सहज मज़ाक / पलटाव"
            reaction = "बदलता भाव और स्वाभाविक टाइमिंग"
            bgm_cue = "हल्का लाइवली अंडरकरंट"
        else:
            emotion = "स्वाभाविक संवाद / सीन"
            reaction = "संवाद के साथ लिप-सिंक और सहज भाव"
            bgm_cue = "सीन के अनुकूल हल्का बैकग्राउंड"

        duration_ms = max(3500, min(9000, len(raw) * 90 + 2500))
        return {
            "line": raw,
            "speaker": "पात्र 1" if index % 2 == 1 else "पात्र 2",
            "emotion": emotion,
            "reaction": reaction,
            "motion_cue": motion_cue,
            "smooth_curve": smooth_curve,
            "bgm_cue": bgm_cue,
            "duration_ms": duration_ms,
        }

    def build_scene_plan(self, text: str) -> dict:
        raw = str(text or "").strip()
        lines = [ln.strip() for ln in re.split(r"[\n।.!?]+", raw) if ln.strip()]
        if not lines:
            lines = [raw or "शुरुआती दृश्य"]

        scenes = []
        total_ms = 0
        for idx, ln in enumerate(lines[:12], start=1):
            info = self._analyze_line(ln, index=idx)
            total_ms += info["duration_ms"]
            scenes.append(
                SceneBlock(
                    scene_number=idx,
                    beat=ln[:140],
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
            return "स्क्रिप्ट दो ओम, मैं उसी से स्मूथ वीडियो सीन और हरकतें तैयार करूँगा।"

        plan = self.build_scene_plan(raw)
        self.history.append({"script": raw[:600], "ts": int(time.time())})
        self._save_memory()

        first = plan["scenes"][0]
        return (
            f"स्क्रिप्ट से {len(plan['scenes'])} स्मूथ सीन तैयार किए गए हैं। "
            f"पहला मोशन: {first['motion_cue']} ({first['smooth_curve']}) | "
            f"भाव: {first['emotion']} | बीजीएम: {first['bgm_cue']}।"
        )
