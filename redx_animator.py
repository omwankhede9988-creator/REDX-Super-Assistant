from dataclasses import dataclass, asdict
import json
import os
import re
from typing import Any, Dict, List


@dataclass
class AnimatedSceneFrame:
    scene_id: int
    start_ms: int
    duration_ms: int
    end_ms: int
    timecode: str
    speaker_mode: str
    active_speakers: List[str]
    emotion: str
    reaction_mode: str
    bgm_behavior: str
    audio_mode: str
    bgm_enabled: bool
    punch_cue: bool
    visual_mode: str
    transition_rule: str
    action_cues: List[str]
    main_character_lock: Dict[str, str]
    script_segment: str


class RedxAnimator:
    """
    REDX का एनिमेशन टाइमलाइन और एक्सपोर्ट/डाउनलोड मॉड्यूल।
    """

    def __init__(self, output_dir: str = "redx_exports"):
        self.output_dir = output_dir

    def _safe_filename(self, title: str) -> str:
        clean = re.sub(r"[^\w\u0900-\u097F\-]+", "_", str(title or "redx_episode").strip())
        clean = clean.strip("_") or "redx_episode"
        return clean[:50]

    def build_timeline(self, brain_plan: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(brain_plan, dict) or not brain_plan.get("ok"):
            return {
                "ok": False,
                "error": brain_plan.get("error", "सीन प्लान उपलब्ध नहीं है।") if isinstance(brain_plan, dict) else "सीन प्लान उपलब्ध नहीं है।",
                "frames": [],
            }

        raw_scenes: List[Dict[str, Any]] = list(brain_plan.get("scenes") or [])
        base_lock: Dict[str, str] = dict(brain_plan.get("main_character_lock") or {})
        frames: List[AnimatedSceneFrame] = []

        for idx, sc in enumerate(raw_scenes, start=1):
            audio_dec = dict(sc.get("audio_decision") or {})
            vis_bg = dict(sc.get("visual_and_bg") or {})
            scene_lock = dict(sc.get("main_character_lock") or base_lock)

            frames.append(
                AnimatedSceneFrame(
                    scene_id=int(sc.get("scene_id", idx)),
                    start_ms=int(sc.get("start_ms", 0)),
                    duration_ms=int(sc.get("duration_ms", 3200)),
                    end_ms=int(sc.get("end_ms", 3200)),
                    timecode=str(sc.get("timecode", "")),
                    speaker_mode=str(sc.get("speaker_mode", "solo_lead")),
                    active_speakers=list(sc.get("active_speakers") or ["मुख्य पात्र"]),
                    emotion=str(sc.get("emotion", "शांत / सहज संवाद")),
                    reaction_mode=str(sc.get("reaction_mode", "cinema_beat_a")),
                    bgm_behavior=str(sc.get("bgm_active_behavior", "बीजीएम/माहौल के साथ स्वाभाविक हरकत व रिएक्शन")),
                    audio_mode=str(audio_dec.get("mode", "clean_voice_only")),
                    bgm_enabled=bool(audio_dec.get("bgm_enabled", False)),
                    punch_cue=bool(audio_dec.get("punch_cue", False)),
                    visual_mode=str(vis_bg.get("background_mode", "कहानी के संदर्भ के अनुसार बैकग्राउंड")),
                    transition_rule=str(vis_bg.get("transition_rule", "सीन/स्थान बदलने पर ही बदलाव")),
                    action_cues=list(sc.get("action_cues") or []),
                    main_character_lock=scene_lock,
                    script_segment=str(sc.get("script_segment", "")),
                )
            )

        return {
            "ok": True,
            "brand": brain_plan.get("brand", "REDX"),
            "total_frames": len(frames),
            "total_duration_ms": int(brain_plan.get("total_duration_ms", 0)),
            "estimated_minutes": float(brain_plan.get("estimated_minutes", 0.0)),
            "main_character_lock": base_lock,
            "frames": [asdict(f) for f in frames],
        }

    def export_package(self, brain_plan: Dict[str, Any], project_name: str = "redx_episode") -> Dict[str, Any]:
        timeline = self.build_timeline(brain_plan)
        if not timeline.get("ok"):
            return timeline

        os.makedirs(self.output_dir, exist_ok=True)
        base_name = self._safe_filename(project_name)
        json_path = os.path.join(self.output_dir, f"{base_name}_timeline.json")
        txt_path = os.path.join(self.output_dir, f"{base_name}_storyboard.txt")

        with open(json_path, "w", encoding="utf-8") as jf:
            json.dump(timeline, jf, ensure_ascii=False, indent=2)

        lines: List[str] = [
            f"REDX एनिमेशन टाइमलाइन: {project_name}",
            f"कुल सीन: {timeline['total_frames']} | अनुमानित समय: {timeline['estimated_minutes']} मिनट",
            f"मुख्य पात्र लॉक: {json.dumps(timeline['main_character_lock'], ensure_ascii=False)}",
            "-" * 50,
        ]
        for fr in timeline["frames"]:
            lines.append(f"सीन {fr['scene_id']} [{fr['timecode']}] | भाव: {fr['emotion']} | रिएक्शन: {fr['reaction_mode']}")
            lines.append(f"बोलने वाले ({fr['speaker_mode']}): {', '.join(fr['active_speakers'])}")
            lines.append(f"बीजीएम/रिएक्शन: {fr['bgm_behavior']} | ऑडियो: {fr['audio_mode']}")
            lines.append(f"संवाद: {fr['script_segment']}")
            lines.append("-" * 50)

        with open(txt_path, "w", encoding="utf-8") as tf:
            tf.write("\n".join(lines))

        return {
            "ok": True,
            "json_file": json_path,
            "storyboard_file": txt_path,
            "total_frames": timeline["total_frames"],
            "estimated_minutes": timeline["estimated_minutes"],
        }
