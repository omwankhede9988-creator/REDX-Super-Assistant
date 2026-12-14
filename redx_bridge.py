from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional

try:
    from redx_brain import RedxAllInOneBrain, CharacterIdentity
except ImportError:
    RedxAllInOneBrain = None
    CharacterIdentity = None


@dataclass
class AnimationStep:
    step_no: int
    scene_id: int
    start_ms: int
    end_ms: int
    duration_ms: int
    emotion: str
    voice_plan: List[Dict[str, Any]]
    audio_plan: Dict[str, Any]
    visual_plan: Dict[str, Any]
    actions: List[str]
    character_lock: Dict[str, str]


class RedxBridge:
    """
    REDX दिमाग और आगे की एनिमेशन/एडिटिंग/आउटपुट पाइपलाइन के बीच का पुल।
    हर नई स्क्रिप्ट के हिसाब से लचीले ढंग से सीन प्लान को एनिमेशन/एडिटिंग स्टेप्स में बदलता है।
    """

    def __init__(
        self,
        brain: Optional[Any] = None,
        identity: Optional[Any] = None,
        base_wpm: float = 132.0,
    ):
        if brain is not None:
            self.brain = brain
        elif RedxAllInOneBrain is not None:
            ident = identity or (CharacterIdentity() if CharacterIdentity else None)
            self.brain = RedxAllInOneBrain(identity=ident, base_wpm=base_wpm)
        else:
            self.brain = None

    def build_animation_pipeline(self, script_text: str, custom_overrides: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if not self.brain:
            return {
                "ok": False,
                "ready_to_finish": False,
                "error": "redx_brain मॉड्यूल उपलब्ध नहीं है। पहले redx_brain.py में दिमाग वाला कोड रखें।",
                "steps": [],
            }

        plan = self.brain.think_and_plan(script_text)
        if not plan.get("ok"):
            return {
                "ok": False,
                "ready_to_finish": False,
                "error": plan.get("error", "प्लान तैयार नहीं हो सका।"),
                "steps": [],
            }

        overrides = custom_overrides or {}
        scenes: List[Dict[str, Any]] = plan.get("scenes", [])
        steps: List[AnimationStep] = []

        for idx, sc in enumerate(scenes, start=1):
            audio_dec = dict(sc.get("audio_decision", {}))
            visual_bg = dict(sc.get("visual_and_bg", {}))
            actions = list(sc.get("action_cues", []))
            char_lock = dict(sc.get("character_lock", {}))

            # ज़रूरत पड़ने पर किसी खास स्क्रिप्ट/सीन के लिए ताज़ा ओवरराइड लागू करने की खुली जगह
            if "force_clean_audio" in overrides and overrides["force_clean_audio"]:
                audio_dec["bgm_enabled"] = False
                audio_dec["song_enabled"] = False
                audio_dec["mode"] = "clean_voice_only"

            if "extra_actions" in overrides and isinstance(overrides["extra_actions"], list):
                for act in overrides["extra_actions"]:
                    if act and act not in actions:
                        actions.append(act)

            steps.append(
                AnimationStep(
                    step_no=idx,
                    scene_id=sc["scene_id"],
                    start_ms=sc["start_ms"],
                    end_ms=sc["end_ms"],
                    duration_ms=sc["duration_ms"],
                    emotion=sc["emotion"],
                    voice_plan=list(sc.get("voice_shifts", [])),
                    audio_plan=audio_dec,
                    visual_plan=visual_bg,
                    actions=actions,
                    character_lock=char_lock,
                )
            )

        # पूरा प्लान बनने के बाद ही अंतिम चरण के लिए तैयार माना जाएगा
        all_connected = len(steps) > 0 and all(
            steps[i].start_ms == steps[i - 1].end_ms for i in range(1, len(steps))
        )

        return {
            "ok": all_connected,
            "brand": plan.get("brand", "REDX"),
            "ready_to_finish": all_connected,
            "total_steps": len(steps),
            "total_duration_ms": plan.get("total_duration_ms", 0),
            "estimated_minutes": plan.get("estimated_minutes", 0.0),
            "steps": [asdict(st) for st in steps],
        }
