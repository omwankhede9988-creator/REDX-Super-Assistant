import hashlib
import json
import os
import re
from typing import Any, Dict, List, Optional


MAX_BEATS_PER_PACKAGE = 60
MAX_SCRIPT_CHARS = 32000

_LEAD_NAME_RE = re.compile(
    r"\b(?:redx|redex|redix|redux|a1\s*killu|a1killu)\b|रेडिक्स|रेडक्स",
    flags=re.IGNORECASE,
)


class RedxAnimationDirector:
    """
    REDX का उन्नत एनिमेशन डायरेक्टर मॉड्यूल:
    स्क्रिप्ट से बैकग्राउंड, कास्ट काउंट, सिंगल-स्पीकर टर्न-टेकिंग, नाम-रिपीट नियम,
    मोशन कर्व, बीजीएम/एसएफएक्स और टाइमलाइन/स्टोरीबोर्ड/SRT/वर्कर-जॉब तैयार करता है।
    """

    def __init__(self, base_wpm: float = 135.0):
        self.base_wpm = max(80.0, float(base_wpm or 135.0))

    def _heal_text(self, text: str) -> str:
        raw = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
        raw = re.sub(r"[ \t]+", " ", raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw)
        return raw.strip()[:MAX_SCRIPT_CHARS]

    def _split_script_beats(self, script_text: str) -> List[str]:
        raw = self._heal_text(script_text)
        if not raw:
            return []
        parts = [p.strip() for p in re.split(r"[\n।.!?]+", raw) if p.strip()]
        beats = parts or [raw]
        return beats[:MAX_BEATS_PER_PACKAGE]

    def _extract_speaker_and_line(self, text: str) -> tuple[str, str]:
        ln = str(text or "").strip()
        m = re.match(r"^([^\s:\-–—]{1,20}(?:\s+[^\s:\-–—]{1,20}){0,2})\s*[:\-–—]\s*(.+)$", ln)
        if not m:
            return "", ln
        cand = m.group(1).strip()
        blocked = ("सीन", "scene", "दृश्य", "पार्ट", "part", "संवाद", "dialogue", "मूड", "sfx", "bgm")
        if cand.lower() in blocked or re.match(r"^(सीन|scene|दृश्य|पार्ट|part)\s*\d+$", cand.lower()):
            return "", ln
        return cand, m.group(2).strip()

    def _detect_background_and_cast(self, text: str, explicit_names: List[str]) -> Dict[str, Any]:
        low = text.lower()
        is_childhood = any(k in low for k in ("बचपन", "छोटा था", "स्कूल के दिन", "फ्लैशबैक", "flashback", "childhood"))

        if is_childhood:
            bg_key, bg_label, outfit, sfx = (
                "flashback_childhood",
                "बचपन का यादगार बैकग्राउंड (हल्का विंटेज फ़िल्टर)",
                "childhood_core",
                "footsteps_corridor",
            )
        elif any(k in low for k in ("स्कूल", "क्लास", "school", "classroom")):
            bg_key, bg_label, outfit, sfx = (
                "school",
                "स्कूल / क्लासरूम बैकग्राउंड",
                "school_uniform",
                "footsteps_corridor",
            )
        elif any(k in low for k in ("खेत", "गाँव", "गांव", "farm", "field")):
            bg_key, bg_label, outfit, sfx = (
                "farm",
                "खेत / गाँव का खुला बैकग्राउंड",
                "farm_wear",
                "footsteps_soil_leaves",
            )
        elif any(k in low for k in ("बाज़ार", "बाजार", "market", "दुकान")):
            bg_key, bg_label, outfit, sfx = (
                "market",
                "बाज़ार / दुकान का बैकग्राउंड",
                "market_wear",
                "crowd_ambience_light",
            )
        elif any(k in low for k in ("सड़क", "रोड", "घूमने", "street", "road")):
            bg_key, bg_label, outfit, sfx = (
                "street",
                "सड़क / शहर का बैकग्राउंड",
                "street_wear",
                "footsteps_asphalt",
            )
        else:
            bg_key, bg_label, outfit, sfx = (
                "room",
                "कमरा / इनडोर बैकग्राउंड",
                "room_core",
                "footsteps_room",
            )

        speaker, _ = self._extract_speaker_and_line(text)
        cast_count = max(1, len(explicit_names)) if explicit_names else (2 if any(k in low for k in ("दोनों", "हम दोनों", "तू", "तुम", "उसने")) else 1)

        return {
            "location": bg_key,
            "background_label": bg_label,
            "outfit": outfit,
            "sfx": sfx,
            "is_childhood_flashback": is_childhood,
            "cast_count": cast_count,
            "active_speaker": speaker or "lead_locked",
            "max_simultaneous_speakers": 1,
            "overlap_allowed": False,
        }

    def _detect_motion_and_camera(self, text: str) -> Dict[str, str]:
        low = text.lower()
        if any(k in low for k in ("बाल", "हवा", "लहरा", "hair", "wind")):
            return {
                "motion_cue": "बालों और कपड़ों में हवा का स्मूथ बहाव + सिर का हल्का झुकाव",
                "camera_cue": "क्लोज़-अप से मीडियम पुल-बैक",
                "curve": "sine_wave_smooth",
            }
        if any(k in low for k in ("चल", "कदम", "भाग", "दौड़", "मुड़", "walk", "run", "turn")):
            return {
                "motion_cue": "कदमों की लयबद्ध चाल + शरीर का स्वाभाविक संतुलन",
                "camera_cue": "ट्रैकिंग शॉट (पात्र के साथ गति)",
                "curve": "ease_in_out_quint",
            }
        if any(k in low for k in ("हाथ", "इशारा", "चौंका", "झटका", "punch", "shock", "hit")):
            return {
                "motion_cue": "हाथों का सटीक इशारा + अचानक रिएक्शन और रिकवरी",
                "camera_cue": "सडन पुश-इन + क्विक रिएक्शन कट",
                "curve": "cubic_bezier_punch",
            }
        return {
            "motion_cue": "आँखों की हरकत, भौंहों का भाव, साँस का ठहराव और लिप-सिंक तालमेल",
            "camera_cue": "स्थिर मीडियम शॉट (हल्का ब्रीदिंग मोशन)",
            "curve": "ease_in_out_quad",
        }

    def _detect_mood_and_bgm(self, text: str) -> Dict[str, Any]:
        low = text.lower()
        if any(k in low for k in ("रोस्ट", "मज़ाक", "मजाक", "कॉमेडी", "joke", "funny", "पागल")):
            return {
                "mood": "तीखा कॉमिक / रोस्ट",
                "reaction": "गंभीर चेहरे के बीच तेज़ पंच और व्यंग्यपूर्ण रिएक्शन",
                "bgm": "हल्का सस्पेंस + कॉमिक पंच बीट",
                "punch": True,
            }
        if any(k in low for k in ("दर्द", "गम", "उदास", "आँसू", "सैड", "अकेला", "sad", "emotional")):
            return {
                "mood": "गहरा इमोशनल",
                "reaction": "धीमा ठहराव, नम आँखें और संजीदा मुद्रा",
                "bgm": "सॉफ्ट इमोशनल बैकग्राउंड ट्रैक",
                "punch": False,
            }
        if any(k in low for k in ("गुस्सा", "टकराव", "चैलेंज", "fight", "angry", "clash")):
            return {
                "mood": "हाई-वोल्टेज टकराव",
                "reaction": "कड़ी नज़र, तना हुआ मुद्रा भाव और तीखा संवाद",
                "bgm": "ड्राइविंग रिदम + इम्पैक्ट हिट",
                "punch": True,
            }
        return {
            "mood": "नैचुरल नरेटिव",
            "reaction": "संवाद के भाव के अनुसार स्वाभाविक मुद्रा बदलाव",
            "bgm": "सीन के अनुकूल हल्का एम्बिएंट बीजीएम",
            "punch": False,
        }

    def _apply_name_repeat_rule(self, beat: str, redix_seen_count: int) -> tuple[str, int]:
        if not _LEAD_NAME_RE.search(beat):
            return beat, redix_seen_count
        next_count = redix_seen_count + 1
        if next_count == 1:
            cleaned = _LEAD_NAME_RE.sub("", beat)
            cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,-–—")
            return (cleaned or beat), next_count
        return beat, next_count

    def build_animation_package(
        self,
        script_text: str,
        character_lock: Optional[Dict[str, Any]] = None,
        project_title: str = "REDX_Animation",
        part_number: int = 1,
        total_parts: int = 1,
    ) -> Dict[str, Any]:
        healed = self._heal_text(script_text)
        script_hash = hashlib.sha1(healed.encode("utf-8")).hexdigest()[:12]
        beats = self._split_script_beats(healed)

        lock = dict(character_lock or {})
        lock.setdefault("identity_lock", True)
        lock.setdefault("human_voice_style", True)
        lock.setdefault("name_repeat_rule", "skip_first_redix_allow_second_or_explicit")

        explicit_names: List[str] = []
        for b in beats:
            sp, _ = self._extract_speaker_and_line(b)
            if sp and sp not in explicit_names:
                explicit_names.append(sp)

        safe_total_parts = max(1, int(total_parts or 1))
        safe_part_num = max(1, min(safe_total_parts, int(part_number or 1)))

        cursor_ms = 0
        redix_seen = 0
        scenes: List[Dict[str, Any]] = []

        for idx, beat in enumerate(beats, start=1):
            spoken_beat, redix_seen = self._apply_name_repeat_rule(beat, redix_seen)
            words = max(1, len(spoken_beat.split()))
            duration_ms = max(2500, int((words / self.base_wpm) * 60000))
            start_ms = cursor_ms
            end_ms = start_ms + duration_ms
            cursor_ms = end_ms

            bg = self._detect_background_and_cast(spoken_beat, explicit_names)
            motion = self._detect_motion_and_camera(spoken_beat)
            mood = self._detect_mood_and_bgm(spoken_beat)

            scenes.append(
                {
                    "scene_number": idx,
                    "part_number": safe_part_num,
                    "total_parts": safe_total_parts,
                    "continuity_hash": script_hash,
                    "beat": spoken_beat[:4000],
                    "start_ms": start_ms,
                    "end_ms": end_ms,
                    "duration_ms": duration_ms,
                    "location": bg["location"],
                    "background_label": bg["background_label"],
                    "outfit": bg["outfit"],
                    "sfx": bg["sfx"],
                    "is_childhood_flashback": bg["is_childhood_flashback"],
                    "cast_count": bg["cast_count"],
                    "active_speaker": bg["active_speaker"],
                    "max_simultaneous_speakers": bg["max_simultaneous_speakers"],
                    "overlap_allowed": bg["overlap_allowed"],
                    "mood": mood["mood"],
                    "reaction": mood["reaction"],
                    "motion_cue": motion["motion_cue"],
                    "camera_cue": motion["camera_cue"],
                    "motion_curve": motion["curve"],
                    "bgm_cue": mood["bgm"],
                    "punch_hit": mood["punch"],
                    "character_lock": lock,
                }
            )

        total_seconds = round(cursor_ms / 1000.0, 2)
        return {
            "ok": True,
            "project_title": str(project_title or "REDX_Animation").strip() or "REDX_Animation",
            "script_hash": script_hash,
            "part_number": safe_part_num,
            "total_parts": safe_total_parts,
            "total_scenes": len(scenes),
            "total_duration_ms": cursor_ms,
            "total_duration_sec": total_seconds,
            "explicit_names": explicit_names,
            "character_lock": lock,
            "scenes": scenes,
        }

    def to_worker_job(self, package: Dict[str, Any], voice_key: str = "main_lead") -> Dict[str, Any]:
        scenes = list(package.get("scenes") or [])
        is_lead = voice_key == "main_lead"
        parts = [
            {
                "part": sc.get("scene_number", i + 1),
                "total_parts": len(scenes) or 1,
                "location": sc.get("location", "room"),
                "outfit": sc.get("outfit", "room_core"),
                "sfx": sc.get("sfx", "footsteps_room"),
                "cast_count": sc.get("cast_count", 1),
                "active_speaker": sc.get("active_speaker", "lead_locked"),
                "max_simultaneous_speakers": 1,
                "overlap_allowed": False,
                "voice_spec": {
                    "voice_key": voice_key,
                    "voice_engine": "user_clone" if is_lead else "natural_non_robotic_ai",
                    "voice_locked": is_lead,
                    "mood": sc.get("mood", "नैचुरल नरेटिव"),
                    "is_childhood_flashback": sc.get("is_childhood_flashback", False),
                },
                "text": sc.get("beat", ""),
            }
            for i, sc in enumerate(scenes)
        ]
        full_script = "\n".join(sc.get("beat", "") for sc in scenes)
        return {
            "project": package.get("project_title", "A1 Redix"),
            "script_hash": package.get("script_hash", ""),
            "voice_key": voice_key,
            "names": package.get("explicit_names", []),
            "script": full_script,
            "parts": parts,
            "packets": parts,
        }

    def _atomic_write_text(self, path: str, content: str) -> None:
        tmp_path = f"{path}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)

    def export_files(self, package: Dict[str, Any], out_dir: str = "redx_anim_out") -> Dict[str, str]:
        if not isinstance(package, dict) or not package.get("ok"):
            return {"error": "पैकेज उपलब्ध नहीं है।"}

        try:
            os.makedirs(out_dir, exist_ok=True)
            title = str(package.get("project_title") or "redx_animation").strip() or "redx_animation"
            safe_title = re.sub(r"[^\w\u0900-\u097F\-]+", "_", title).strip("_") or "redx_animation"

            json_path = os.path.join(out_dir, f"{safe_title}_director.json")
            srt_path = os.path.join(out_dir, f"{safe_title}_captions.srt")
            board_path = os.path.join(out_dir, f"{safe_title}_storyboard.txt")
            job_path = os.path.join(out_dir, "github_animation_job.json")

            self._atomic_write_text(json_path, json.dumps(package, ensure_ascii=False, indent=2))
            self._atomic_write_text(job_path, json.dumps(self.to_worker_job(package), ensure_ascii=False, indent=2))

            def _fmt_srt(ms: int) -> str:
                ms = max(0, int(ms))
                hrs = ms // 3600000
                mins = (ms % 3600000) // 60000
                secs = (ms % 60000) // 1000
                rem = ms % 1000
                return f"{hrs:02d}:{mins:02d}:{secs:02d},{rem:03d}"

            srt_lines: List[str] = []
            board_lines: List[str] = [
                f"प्रोजेक्ट: {title}",
                f"पार्ट: {package.get('part_number', 1)}/{package.get('total_parts', 1)} | कुल सीन: {package.get('total_scenes', 0)} | कुल समय: {package.get('total_duration_sec', 0)}s",
                "",
            ]

            for sc in package.get("scenes") or []:
                n = sc["scene_number"]
                s_tc = _fmt_srt(sc["start_ms"])
                e_tc = _fmt_srt(sc["end_ms"])
                srt_lines.append(f"{n}\n{s_tc} --> {e_tc}\n{sc['beat']}\n")
                board_lines.append(
                    f"[पार्ट {sc.get('part_number', 1)}/{sc.get('total_parts', 1)} | सीन {n}] ({sc['duration_ms']}ms) | "
                    f"बैकग्राउंड: {sc['background_label']} | कास्ट: {sc['cast_count']} (1 स्पीकर) | मूड: {sc['mood']}\n"
                    f"  संवाद/बीट: {sc['beat']}\n"
                    f"  हरकत: {sc['motion_cue']} ({sc['motion_curve']})\n"
                    f"  कैमरा: {sc['camera_cue']}\n"
                    f"  रिएक्शन: {sc['reaction']}\n"
                    f"  बीजीएम/एसएफएक्स: {sc['bgm_cue']} / {sc['sfx']}\n"
                )

            self._atomic_write_text(srt_path, "\n".join(srt_lines).strip() + ("\n" if srt_lines else ""))
            self._atomic_write_text(board_path, "\n".join(board_lines))

            return {
                "json_path": json_path,
                "srt_path": srt_path,
                "storyboard_path": board_path,
                "worker_job_path": job_path,
            }
        except Exception as exc:
            return {"error": f"एक्सपोर्ट त्रुटि: {exc}"}
