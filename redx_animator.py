from dataclasses import asdict, dataclass
import json
import os
import re
from typing import Any, Dict, List


MAX_SCENES_PER_PLAN = 48
MAX_SCRIPT_CHARS = 32000

LEAD_ALIASES = {
    "redx",
    "redex",
    "redix",
    "redux",
    "a1 redx",
    "a1 radix",
    "a1 killu",
    "a1killu",
    "रेडिक्स",
    "रेडक्स",
}


def _is_redx_speaker(name: str) -> bool:
    cleaned = re.sub(r"\s+", " ", str(name or "").strip().lower())
    if not cleaned:
        return False
    if cleaned in LEAD_ALIASES:
        return True
    return any(
        tok in cleaned
        for tok in ("redx", "redex", "redix", "redux", "a1 killu", "a1killu", "रेडिक्स", "रेडक्स")
    )


def _extract_explicit_bg(text: str) -> str:
    m = re.search(r"(?:बैकग्राउंड|background|bg)\s*[:=\-]\s*([^\n,|]+)", str(text or ""), flags=re.IGNORECASE)
    if not m:
        return ""
    tag = re.sub(r"[^a-zA-Z0-9_\u0900-\u097F]+", "_", m.group(1).strip().lower()).strip("_")
    return tag[:32]


def _strip_bg_tag(text: str) -> str:
    cleaned = re.sub(
        r"\s*[\[(]?\s*(?:बैकग्राउंड|background|bg)\s*[:=\-]\s*[^\]\n,|)]+[\])]?\s*",
        " ",
        str(text or ""),
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def _infer_location_auto(text: str, fallback: str = "room") -> str:
    low = str(text or "").lower()
    if any(k in low for k in ("बचपन", "छोटा था", "फ्लैशबैक", "flashback", "childhood")):
        return "flashback_childhood"
    if any(k in low for k in ("स्कूल", "क्लास", "school", "classroom")):
        return "school"
    if any(k in low for k in ("खेत", "गाँव", "गांव", "farm", "field", "बोरवेल", "कुआं")):
        return "farm"
    if any(k in low for k in ("बाज़ार", "बाजार", "market", "दुकान")):
        return "market"
    if any(k in low for k in ("सड़क", "रोड", "घूमने", "street", "रात", "night")):
        return "street_night" if any(n in low for n in ("रात", "night")) else "street"
    if any(k in low for k in ("कमरा", "रूम", "room", "घर")):
        return "room"
    return fallback or "room"


def _is_comedy_tone(script_tone: str) -> bool:
    tone = str(script_tone or "serious").strip().lower()
    return any(k in tone for k in ("comedy", "funny", "roast", "humor", "कॉमेडी", "मज़ाक"))


def _enforce_emotion_by_tone(emotion: str, script_tone: str) -> str:
    emo = str(emotion or "शांत / सहज संवाद").strip()
    if _is_comedy_tone(script_tone):
        return emo
    low = emo.lower()
    if any(k in low for k in ("roast", "funny", "laugh", "joke", "कॉमेडी", "हंसी", "मज़ाक")):
        return "भावुक / गंभीर संवाद"
    return emo


def _smooth_motion_spec(emotion: str, script_tone: str = "serious") -> Dict[str, Any]:
    emo = _enforce_emotion_by_tone(emotion, script_tone).lower()
    if _is_comedy_tone(script_tone) and any(k in emo for k in ("roast", "funny", "shout", "कॉमेडी", "चिल्ला", "laugh")):
        return {
            "style_preset": "not_your_type_2d_rotoscope",
            "motion_curve": "anticipation_snap_ease",
            "camera_rig": "dynamic_handheld_zoom",
            "fps_target": 24,
            "secondary_motion": ["hair_lag", "brow_snap", "shoulder_impulse"],
            "anti_ai_flat": True,
        }
    if any(k in emo for k in ("emotional", "whisper", "sad", "दर्द", "रोना", "भावुक", "गंभीर")):
        return {
            "style_preset": "not_your_type_2d_rotoscope",
            "motion_curve": "breath_ease_in_out",
            "camera_rig": "slow_parallax_drift",
            "fps_target": 24,
            "secondary_motion": ["chest_breath", "eye_blink_soft", "rim_fade"],
            "anti_ai_flat": True,
        }
    return {
        "style_preset": "not_your_type_2d_rotoscope",
        "motion_curve": "cubic_bezier_storytime",
        "camera_rig": "subtle_parallax_pan",
        "fps_target": 24,
        "secondary_motion": ["hair_breeze", "micro_head_tilt", "lip_ease"],
        "anti_ai_flat": True,
    }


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
    voice_bindings: List[Dict[str, Any]]
    emotion: str
    reaction_mode: str
    bgm_behavior: str
    audio_mode: str
    bgm_enabled: bool
    punch_cue: bool
    location_key: str
    explicit_bg: str
    bg_selection_mode: str
    visual_mode: str
    transition_rule: str
    motion_spec: Dict[str, Any]
    action_cues: List[str]
    character_lock: Dict[str, Any]
    script_segment: str


class RedxAnimator:
    """
    REDX टाइमलाइन, वॉइस-लॉक कॉन्ट्रैक्ट, स्मूथ मोशन डायरेक्शन और
    GitHub Actions रेंडर मेनिफ़ेस्ट एक्सपोर्ट मॉड्यूल।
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
        base = dict(fallback or {})
        if isinstance(plan, dict):
            for key in ("cast_lock", "main_character_lock", "character_lock"):
                val = plan.get(key)
                if isinstance(val, dict) and val:
                    base.update(val)
                    break
        base.setdefault("lead_character", "REDX")
        base.setdefault("lead_voice_profile", "main_lead")
        base.setdefault("lead_voice_engine", "user_clone")
        base.setdefault("lead_voice_locked", True)
        base.setdefault("npc_voice_engine", "natural_non_robotic_ai")
        base.setdefault("avoid_robotic_tts", True)
        base.setdefault("anti_ai_flat", True)
        return base

    def _build_voice_bindings(self, speakers: List[str], base_lock: Dict[str, Any]) -> List[Dict[str, Any]]:
        bindings: List[Dict[str, Any]] = []
        lead_ref = str(base_lock.get("lead_voice_ref") or "assets/voices/voices.json")
        for spk in speakers:
            is_lead = _is_redx_speaker(spk)
            if is_lead:
                bindings.append({
                    "speaker": spk,
                    "voice_key": "main_lead",
                    "voice_engine": "user_clone",
                    "voice_locked": True,
                    "avoid_robotic_tts": False,
                    "voice_ref": lead_ref,
                })
            else:
                bindings.append({
                    "speaker": spk,
                    "voice_key": "natural_npc",
                    "voice_engine": "natural_non_robotic_ai",
                    "voice_locked": False,
                    "avoid_robotic_tts": True,
                    "voice_ref": "",
                })
        return bindings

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

        script_tone = str(brain_plan.get("script_tone") or brain_plan.get("tone") or "serious").strip().lower()
        comedy_allowed = _is_comedy_tone(script_tone)

        raw_scenes: List[Dict[str, Any]] = list(brain_plan.get("scenes") or [])[:MAX_SCENES_PER_PLAN]
        base_lock: Dict[str, Any] = self._extract_lock(brain_plan)
        frames: List[AnimatedSceneFrame] = []
        cursor_ms = 0
        current_loc = "room"
        total_parts = max(1, int(brain_plan.get("total_parts") or 1))

        for idx, sc in enumerate(raw_scenes, start=1):
            if not isinstance(sc, dict):
                continue
            audio_dec = dict(sc.get("audio_decision") or sc.get("audio_track_spec") or {})
            vis_bg = dict(sc.get("visual_and_bg") or sc.get("visual_frame_spec") or {})
            scene_lock = self._extract_lock(sc, fallback=base_lock)

            raw_seg = str(sc.get("script_segment") or "").strip()[:4000]
            explicit_bg = str(sc.get("explicit_bg") or vis_bg.get("explicit_bg") or _extract_explicit_bg(raw_seg)).strip()
            clean_seg = _strip_bg_tag(raw_seg) or raw_seg

            if explicit_bg:
                loc_key = f"custom_{explicit_bg}"
                bg_mode = "script_directed"
            else:
                loc_key = str(sc.get("location") or vis_bg.get("location") or _infer_location_auto(clean_seg, current_loc)).strip()
                bg_mode = "auto_selected"
            current_loc = loc_key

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

            speakers = [str(s).strip() for s in (sc.get("active_speakers") or ["REDX"]) if str(s).strip()]
            if not speakers:
                speakers = ["REDX"]

            raw_emotion = str(sc.get("emotion") or sc.get("mood") or "शांत / सहज संवाद")
            emotion = _enforce_emotion_by_tone(raw_emotion, script_tone)
            motion_spec = _smooth_motion_spec(emotion, script_tone)
            bindings = self._build_voice_bindings(speakers, scene_lock)

            audio_mode = str(audio_dec.get("mode") or sc.get("voice_style") or "locked_voice_sync")
            if any(b.get("voice_locked") for b in bindings):
                audio_mode = f"{audio_mode}_redx_clone_locked"

            punch_cue = bool(audio_dec.get("punch_cue", False)) if comedy_allowed else False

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
                    voice_bindings=bindings,
                    emotion=emotion,
                    reaction_mode=str(sc.get("reaction_mode") or "cinema_beat_a"),
                    bgm_behavior=str(
                        sc.get("bgm_active_behavior")
                        or sc.get("background_shift")
                        or "बीजीएम/माहौल के साथ स्वाभाविक हरकत व रिएक्शन"
                    ),
                    audio_mode=audio_mode,
                    bgm_enabled=bool(audio_dec.get("bgm_enabled", False)),
                    punch_cue=punch_cue,
                    location_key=loc_key,
                    explicit_bg=explicit_bg,
                    bg_selection_mode=bg_mode,
                    visual_mode=str(vis_bg.get("background_mode") or f"{bg_mode}:{loc_key}"),
                    transition_rule=str(vis_bg.get("transition_rule") or "सीन/स्थान बदलने पर ही बदलाव"),
                    motion_spec=motion_spec,
                    action_cues=[str(c).strip() for c in cues if str(c).strip()][:8],
                    character_lock=scene_lock,
                    script_segment=clean_seg,
                )
            )

        total_dur_ms = int(brain_plan.get("total_duration_ms") or cursor_ms)
        est_min = float(brain_plan.get("estimated_minutes") or 0.0)
        if est_min <= 0.0 and total_dur_ms > 0:
            est_min = round(total_dur_ms / 60000.0, 2)

        return {
            "ok": True,
            "brand": str(brain_plan.get("brand") or "REDX"),
            "script_tone": script_tone,
            "comedy_jokes_allowed": comedy_allowed,
            "style_preset": "not_your_type_2d_rotoscope",
            "render_target": "github_actions",
            "release_tag": "redx-latest",
            "final_video_asset": "redx_final.mp4",
            "total_frames": len(frames),
            "total_parts": total_parts,
            "total_duration_ms": total_dur_ms,
            "estimated_minutes": est_min,
            "cast_lock": base_lock,
            "main_character_lock": base_lock,
            "frames": [asdict(f) for f in frames],
        }

    def build_render_contract(self, brain_plan: Dict[str, Any], project_name: str = "redx_episode") -> Dict[str, Any]:
        timeline = self.build_timeline(brain_plan)
        if not timeline.get("ok"):
            return timeline
        return {
            "ok": True,
            "project_name": project_name,
            "repo": "omwankhede9988-creator/REDX-Super-Assistant",
            "workflow": "build.yml",
            "release_tag": "redx-latest",
            "output_dir": self.output_dir,
            "output_asset": "redx_final.mp4",
            "style_preset": "not_your_type_2d_rotoscope",
            "tone_policy": {
                "script_tone": timeline.get("script_tone", "serious"),
                "comedy_jokes_only_on_comedy_script": True,
                "comedy_jokes_allowed": timeline.get("comedy_jokes_allowed", False),
            },
            "voice_policy": {
                "redx_lead": "user_clone_locked",
                "other_characters": "natural_non_robotic_ai",
            },
            "visual_policy": {
                "background": "explicit_bg_first_else_auto",
                "animation": "smooth_non_robotic_non_flat",
            },
            "timeline": timeline,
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
            manifest_path = os.path.join(self.output_dir, "render_manifest.json")

            contract = self.build_render_contract(brain_plan, project_name=project_name)

            with open(json_path, "w", encoding="utf-8") as jf:
                json.dump(timeline, jf, ensure_ascii=False, indent=2)

            with open(manifest_path, "w", encoding="utf-8") as mf:
                json.dump(contract, mf, ensure_ascii=False, indent=2)

            lines: List[str] = [
                f"REDX एनिमेशन टाइमलाइन: {project_name}",
                f"टोन: {timeline.get('script_tone')} | कॉमेडी जोक: {timeline.get('comedy_jokes_allowed')}",
                f"कुल सीन: {timeline['total_frames']} | कुल पार्ट्स: {timeline['total_parts']} | अनुमानित समय: {timeline['estimated_minutes']} मिनट",
                f"आउटपुट कॉन्ट्रैक्ट: {timeline['release_tag']} -> {timeline['final_video_asset']}",
                f"मुख्य पात्र लॉक: {json.dumps(timeline['cast_lock'], ensure_ascii=False)}",
                "-" * 50,
            ]
            for fr in timeline["frames"]:
                lines.append(
                    f"पार्ट {fr['part_number']}/{fr['total_parts']} | सीन {fr['scene_id']} [{fr['timecode']}] | BG: {fr['location_key']} ({fr['bg_selection_mode']}) | भाव: {fr['emotion']}"
                )
                lines.append(f"बोलने वाले ({fr['speaker_mode']}): {', '.join(fr['active_speakers'])}")
                lines.append(f"मोशन: {fr['motion_spec'].get('motion_curve')} | बीजीएम/रिएक्शन: {fr['bgm_behavior']} | ऑडियो: {fr['audio_mode']}")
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
                "manifest_file": manifest_path,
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
        script_tone: str = "serious",
    ) -> Dict[str, Any]:
        raw = str(script_text or "").strip()[:MAX_SCRIPT_CHARS]
        segments = [ln.strip() for ln in re.split(r"[\n।.!?]+", raw) if ln.strip()] or [raw or "मुख्य सीन"]
        segments = segments[:MAX_SCENES_PER_PLAN]

        safe_total_parts = max(1, int(total_parts or 1))
        safe_part_num = max(1, min(safe_total_parts, int(part_number or 1)))

        scenes: List[Dict[str, Any]] = []
        cursor = 0
        current_loc = "room"
        for idx, seg in enumerate(segments, start=1):
            explicit_bg = _extract_explicit_bg(seg)
            clean_seg = _strip_bg_tag(seg) or seg
            loc = f"custom_{explicit_bg}" if explicit_bg else _infer_location_auto(clean_seg, current_loc)
            current_loc = loc

            speaker = "REDX"
            m = re.match(r"^([^:\-–—]{1,24})\s*[:：\-–—]\s*(.+)$", clean_seg)
            if m and len(m.group(1).strip().split()) <= 3:
                cand_speaker = m.group(1).strip()
                if cand_speaker.lower() not in ("सीन", "scene", "पार्ट", "part", "संवाद", "dialogue"):
                    speaker = cand_speaker
                    clean_seg = m.group(2).strip() or clean_seg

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
                "active_speakers": [speaker],
                "location": loc,
                "explicit_bg": explicit_bg,
                "emotion": "कॉमेडी / स्वाभाविक रिएक्शन" if _is_comedy_tone(script_tone) else "भावुक / सहज रिएक्शन",
                "realistic_actions": ["चेहरे के भाव व लिप-सिंक", "स्मूथ कैमरा व हेयर मोशन"],
                "visual_frame_spec": {"background_mode": f"{'script_directed' if explicit_bg else 'auto_selected'}:{loc}", "location": loc, "explicit_bg": explicit_bg},
                "audio_track_spec": {"mode": "locked_voice_sync", "bgm_enabled": False},
                "script_segment": clean_seg,
            })

        est_min = round(cursor / 60000.0, 2) if cursor > 0 else 10.0
        plan = {
            "ok": True,
            "brand": "REDX",
            "script_tone": script_tone,
            "project_name": project_name,
            "total_parts": safe_total_parts,
            "estimated_minutes": est_min,
            "total_duration_ms": cursor,
            "cast_lock": {
                "lead_character": "REDX",
                "lead_voice_profile": "main_lead",
                "lead_voice_engine": "user_clone",
                "lead_voice_locked": True,
                "npc_voice_engine": "natural_non_robotic_ai",
                "avoid_robotic_tts": True,
            },
            "scenes": scenes,
        }
        return self.build_timeline(plan)
