from dataclasses import asdict, dataclass
import json
import os
import re
from typing import Any, Dict, List


MAX_SCENES_PER_PLAN = 48
MAX_SCRIPT_CHARS = 32000


@dataclass
class AnimatedSceneFrame:
    scene_id: int
    part_number: int
    total_parts: int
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
    character_lock: Dict[str, Any]
    script_segment: str


class RedxAnimator:
    """
    REDX का हल्का एनिमेशन टाइमलाइन और स्टोरीबोर्ड/JSON एक्सपोर्ट मॉड्यूल।
    (बिना भारी फ़्रेम/वीडियो रेंडरिंग के)
    """

    def __init__(self, output_dir: str = "redx_exports"):
        self.output_dir = str(output_dir or "redx_exports")

    def _safe_filename(self, title: str) -> str:
        clean = re.sub(r"[^\w\u0900-\u097F\-]+", "_", str(title or "redx_episode").strip())
        clean = clean.strip("_") or "redx_episode"
        return clean[:50]

    def _format_timecode(self, start_ms: int, end_ms: int) -> str:
        s_sec = max(0, int(start_ms) // 1000)
        e_sec = max(s_sec, int(end_ms) // 1000)
        return f"{s_sec // 60:02d}:{s_sec % 60:02d} - {e_sec // 60:02d}:{e_sec % 60:02d}"

    def _extract_lock(self, plan: Dict[str, Any], fallback: Dict[str, Any] = None) -> Dict[str, Any]:
        if not isinstance(plan, dict):
            return dict(fallback or {})
        for key in ("cast_lock", "main_character_lock", "character_lock"):
            val = plan.get(key)
            if isinstance(val, dict) and val:
                return dict(val)
        return dict(fallback or {})

    def build_timeline(self, brain_plan: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(brain_plan, dict) or not brain_plan.get("ok"):
            err_msg = (
                brain_plan.get("error", "सीन प्लान उपलब्ध नहीं है।")
                if isinstance(brain_plan, dict)
                else "सीन प्लान उपलब्ध नहीं है।"
            )
            return {
                "ok": False,
                "error": err_msg,
                "frames": [],
            }

        raw_scenes: List[Dict[str, Any]] = list(brain_plan.get("scenes") or [])[:MAX_SCENES_PER_PLAN]
        base_lock: Dict[str, Any] = self._extract_lock(brain_plan)
        frames: List[AnimatedSceneFrame] = []
        cursor_ms = 0
        total_parts = max(1, int(brain_plan.get("total_parts") or 1))

        for idx, sc in enumerate(raw_scenes, start=1):
            if not isinstance(sc, dict):
                continue
            audio_dec = dict(sc.get("audio_decision") or sc.get("audio_track_spec") or {})
            vis_bg = dict(sc.get("visual_and_bg") or sc.get("visual_frame_spec") or {})
            scene_lock = self._extract_lock(sc, fallback=base_lock)

            dur_ms = int(sc.get("duration_ms") or 10000)
            if dur_ms <= 0:
                dur_ms = 10000
            st_ms = int(sc.get("start_ms", cursor_ms))
            en_ms = int(sc.get("end_ms", st_ms + dur_ms))
            if en_ms < st_ms:
                en_ms = st_ms + dur_ms
            cursor_ms = en_ms

            tc = str(sc.get("timecode") or "").strip() or self._format_timecode(st_ms, en_ms)
            cues = list(sc.get("action_cues") or sc.get("realistic_actions") or [])
            part_num = max(1, min(total_parts, int(sc.get("part_number") or 1)))

            speakers = [str(s).strip() for s in (sc.get("active_speakers") or ["मुख्य पात्र"]) if str(s).strip()]
            if not speakers:
                speakers = ["मुख्य पात्र"]

            frames.append(
                AnimatedSceneFrame(
                    scene_id=int(sc.get("scene_id", idx)),
                    part_number=part_num,
                    total_parts=total_parts,
                    start_ms=st_ms,
                    duration_ms=dur_ms,
                    end_ms=en_ms,
                    timecode=tc,
                    speaker_mode=str(sc.get("speaker_mode") or audio_dec.get("mode") or "solo_lead"),
                    active_speakers=speakers,
                    emotion=str(sc.get("emotion") or sc.get("mood") or "शांत / सहज संवाद"),
                    reaction_mode=str(sc.get("reaction_mode") or "cinema_beat_a"),
                    bgm_behavior=str(
                        sc.get("bgm_active_behavior")
                        or sc.get("background_shift")
                        or "बीजीएम/माहौल के साथ स्वाभाविक हरकत व रिएक्शन"
                    ),
                    audio_mode=str(audio_dec.get("mode") or sc.get("voice_style") or "clean_voice_only"),
                    bgm_enabled=bool(audio_dec.get("bgm_enabled", False)),
                    punch_cue=bool(audio_dec.get("punch_cue", False)),
                    visual_mode=str(vis_bg.get("background_mode") or "कहानी के संदर्भ के अनुसार बैकग्राउंड"),
                    transition_rule=str(vis_bg.get("transition_rule") or "सीन/स्थान बदलने पर ही बदलाव"),
                    action_cues=[str(c).strip() for c in cues if str(c).strip()][:8],
                    character_lock=scene_lock,
                    script_segment=str(sc.get("script_segment") or "").strip()[:4000],
                )
            )

        total_dur_ms = int(brain_plan.get("total_duration_ms") or cursor_ms)
        est_min = float(brain_plan.get("estimated_minutes") or 0.0)
        if est_min <= 0.0 and total_dur_ms > 0:
            est_min = round(total_dur_ms / 60000.0, 2)

        return {
            "ok": True,
            "brand": str(brain_plan.get("brand") or "REDX"),
            "total_frames": len(frames),
            "total_parts": total_parts,
            "total_duration_ms": total_dur_ms,
            "estimated_minutes": est_min,
            "cast_lock": base_lock,
            "main_character_lock": base_lock,
            "frames": [asdict(f) for f in frames],
        }

    def export_package(self, brain_plan: Dict[str, Any], project_name: str = "redx_episode") -> Dict[str, Any]:
        timeline = self.build_timeline(brain_plan)
        if not timeline.get("ok"):
            return timeline

        try:
            os.makedirs(self.output_dir, exist_ok=True)
            base_name = self._safe_filename(project_name)
            json_path = os.path.join(self.output_dir, f"{base_name}_timeline.json")
            txt_path = os.path.join(self.output_dir, f"{base_name}_storyboard.txt")

            with open(json_path, "w", encoding="utf-8") as jf:
                json.dump(timeline, jf, ensure_ascii=False, indent=2)

            lines: List[str] = [
                f"REDX एनिमेशन टाइमलाइन: {project_name}",
                f"कुल सीन: {timeline['total_frames']} | कुल पार्ट्स: {timeline['total_parts']} | अनुमानित समय: {timeline['estimated_minutes']} मिनट",
                f"मुख्य पात्र लॉक: {json.dumps(timeline['cast_lock'], ensure_ascii=False)}",
                "-" * 50,
            ]
            for fr in timeline["frames"]:
                lines.append(
                    f"पार्ट {fr['part_number']}/{fr['total_parts']} | सीन {fr['scene_id']} [{fr['timecode']}] | भाव: {fr['emotion']} | रिएक्शन: {fr['reaction_mode']}"
                )
                lines.append(f"बोलने वाले ({fr['speaker_mode']}): {', '.join(fr['active_speakers'])}")
                lines.append(f"बीजीएम/रिएक्शन: {fr['bgm_behavior']} | ऑडियो: {fr['audio_mode']}")
                if fr["action_cues"]:
                    lines.append(f"हरकत/रिएक्शन: {' / '.join(fr['action_cues'])}")
                lines.append(f"संवाद: {fr['script_segment']}")
                lines.append("-" * 50)

            with open(txt_path, "w", encoding="utf-8") as tf:
                tf.write("\n".join(lines))

            return {
                "ok": True,
                "json_file": json_path,
                "storyboard_file": txt_path,
                "total_frames": timeline["total_frames"],
                "total_parts": timeline["total_parts"],
                "estimated_minutes": timeline["estimated_minutes"],
            }
        except Exception as exc:
            return {
                "ok": False,
                "error": f"एक्सपोर्ट त्रुटि: {exc}",
                "frames": [],
            }


class RedxAnimatorPipeline(RedxAnimator):
    """
    `main.py` और लंबी स्क्रिप्ट के साथ तालमेल के लिए हल्का सीक्वेंशियल प्लानर।
    """

    def render_plan(
        self,
        script_text: str,
        project_name: str = "redx_episode",
        part_number: int = 1,
        total_parts: int = 1,
    ) -> Dict[str, Any]:
        raw = str(script_text or "").strip()[:MAX_SCRIPT_CHARS]
        segments = [ln.strip() for ln in re.split(r"[\n।.!?]+", raw) if ln.strip()] or [raw or "मुख्य सीन"]
        segments = segments[:MAX_SCENES_PER_PLAN]

        safe_total_parts = max(1, int(total_parts or 1))
        safe_part_num = max(1, min(safe_total_parts, int(part_number or 1)))

        scenes: List[Dict[str, Any]] = []
        cursor = 0
        for idx, seg in enumerate(segments, start=1):
            dur = 15000
            st = cursor
            en = st + dur
            cursor = en
            scenes.append({
                "scene_id": idx,
                "part_number": safe_part_num,
                "total_parts": safe_total_parts,
                "start_ms": st,
                "duration_ms": dur,
                "end_ms": en,
                "timecode": self._format_timecode(st, en),
                "emotion": "स्वाभाविक रिएक्शन",
                "realistic_actions": ["चेहरे के भाव व लिप-सिंक"],
                "visual_frame_spec": {"background_mode": "सीन के अनुसार माहौल"},
                "audio_track_spec": {"mode": "locked_voice_sync", "bgm_enabled": False},
                "script_segment": seg,
            })

        est_min = round(cursor / 60000.0, 2) if cursor > 0 else 10.0
        plan = {
            "ok": True,
            "brand": "REDX",
            "project_name": project_name,
            "total_parts": safe_total_parts,
            "estimated_minutes": est_min,
            "total_duration_ms": cursor,
            "scenes": scenes,
        }
        return self.build_timeline(plan)
