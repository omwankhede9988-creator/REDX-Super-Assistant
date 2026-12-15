from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional

try:
    from redx_bridge import RedxBridge
except ImportError:
    RedxBridge = None


@dataclass
class RenderedScenePackage:
    step_no: int
    scene_id: int
    start_ms: int
    end_ms: int
    duration_ms: int
    emotion: str
    reaction_mode: str
    voice_cues: List[Dict[str, Any]]
    audio_track_spec: Dict[str, Any]
    visual_frame_spec: Dict[str, Any]
    realistic_actions: List[str]
    character_identity: Dict[str, str]
    status: str = "ready"


class RedxAnimatorPipeline:
    """
    REDX ब्रिज के स्टेप्स से एनिमेशन व एडिटिंग पैकेज तैयार करने वाला चरण।
    पूरी प्रक्रिया खत्म होने पर ही final_ready=True देता है ताकि बीच के अधूरे टुकड़े न जाएं
    और अंतिम नोटिफिकेशन/डाउनलोड सही समय पर ट्रिगर हो सके।
    """

    def __init__(self, bridge: Optional[Any] = None):
        self.bridge = bridge or (RedxBridge() if RedxBridge else None)

    def render_plan(
        self,
        script_text: str,
        custom_overrides: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not self.bridge:
            return {
                "ok": False,
                "final_ready": False,
                "error": "redx_bridge मॉड्यूल उपलब्ध नहीं है। पहले redx_bridge.py रखें।",
                "packages": [],
            }

        built = self.bridge.build_animation_pipeline(script_text, custom_overrides=custom_overrides)
        if not built.get("ok"):
            return {
                "ok": False,
                "final_ready": False,
                "error": built.get("error", "ब्रिज पाइपलाइन तैयार नहीं हो सकी।"),
                "packages": [],
            }

        steps: List[Dict[str, Any]] = built.get("steps", [])
        packages: List[RenderedScenePackage] = []

        for st in steps:
            visual_info = dict(st.get("visual_plan", {}))
            audio_info = dict(st.get("audio_plan", {}))
            reaction_mode = str(st.get("reaction_mode") or "natural_expressive_reaction")

            visual_frame_spec = {
                "background_mode": visual_info.get("background_mode", "प्राकृतिक बैकग्राउंड"),
                "transition_rule": visual_info.get("transition_rule", "सहज बदलाव"),
                "duration_ms": st.get("duration_ms", 0),
                "duration_sec": visual_info.get("page_duration_sec", 0.0),
                "reaction_mode": reaction_mode,
                "no_ai_label": True,
            }

            audio_track_spec = {
                "mode": audio_info.get("mode", "clean_voice_only"),
                "bgm_enabled": bool(audio_info.get("bgm_enabled", False)),
                "song_enabled": bool(audio_info.get("song_enabled", False)),
                "punch_cue": bool(audio_info.get("punch_cue", False)),
                "reason": audio_info.get("reason", ""),
            }

            packages.append(
                RenderedScenePackage(
                    step_no=st["step_no"],
                    scene_id=st["scene_id"],
                    start_ms=st["start_ms"],
                    end_ms=st["end_ms"],
                    duration_ms=st["duration_ms"],
                    emotion=st["emotion"],
                    reaction_mode=reaction_mode,
                    voice_cues=list(st.get("voice_plan", [])),
                    audio_track_spec=audio_track_spec,
                    visual_frame_spec=visual_frame_spec,
                    realistic_actions=list(st.get("actions", [])),
                    character_identity=dict(st.get("character_lock", {})),
                    status="ready",
                )
            )

        all_ready = len(packages) > 0 and all(p.status == "ready" for p in packages)

        return {
            "ok": all_ready,
            "brand": built.get("brand", "REDX"),
            "final_ready": all_ready,
            "total_packages": len(packages),
            "total_duration_ms": built.get("total_duration_ms", 0),
            "estimated_minutes": built.get("estimated_minutes", 0.0),
            "target_minutes_range": built.get("target_minutes_range", [10, 20]),
            "creative_direction": built.get("creative_direction", {}),
            "follow_up_question": built.get("follow_up_question", ""),
            "packages": [asdict(p) for p in packages],
        }
