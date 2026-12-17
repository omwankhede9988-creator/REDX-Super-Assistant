import json
import os
import re
from typing import Any, Dict, List, Optional


MAX_BEATS_PER_PACKAGE = 60
MAX_SCRIPT_CHARS = 32000


class RedxAnimationDirector:
    """
    REDX का हल्का एनिमेशन डायरेक्टर मॉड्यूल:
    स्क्रिप्ट को सीन, मोशन कर्व, रिएक्शन, बीजीएम और टाइमलाइन/स्टोरीबोर्ड/SRT फ़ाइलों में बदलता है।
    """

    def __init__(self, base_wpm: float = 135.0):
        self.base_wpm = max(80.0, float(base_wpm or 135.0))

    def _split_script_beats(self, script_text: str) -> List[str]:
        raw = str(script_text or "").strip()[:MAX_SCRIPT_CHARS]
        if not raw:
            return []
        parts = [p.strip() for p in re.split(r"[\n।.!?]+", raw) if p.strip()]
        beats = parts or [raw]
        return beats[:MAX_BEATS_PER_PACKAGE]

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
            "motion_cue": "आँखों की हरकत, भौंहों का भाव और लिप-सिंक का साफ तालमेल",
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

    def build_animation_package(
        self,
        script_text: str,
        character_lock: Optional[Dict[str, Any]] = None,
        project_title: str = "REDX_Animation",
        part_number: int = 1,
        total_parts: int = 1,
    ) -> Dict[str, Any]:
        beats = self._split_script_beats(script_text)
        lock = dict(character_lock or {})
        safe_total_parts = max(1, int(total_parts or 1))
        safe_part_num = max(1, min(safe_total_parts, int(part_number or 1)))

        cursor_ms = 0
        scenes: List[Dict[str, Any]] = []

        for idx, beat in enumerate(beats, start=1):
            words = max(1, len(beat.split()))
            duration_ms = max(2500, int((words / self.base_wpm) * 60000))
            start_ms = cursor_ms
            end_ms = start_ms + duration_ms
            cursor_ms = end_ms

            motion = self._detect_motion_and_camera(beat)
            mood = self._detect_mood_and_bgm(beat)

            scenes.append(
                {
                    "scene_number": idx,
                    "part_number": safe_part_num,
                    "total_parts": safe_total_parts,
                    "beat": beat[:4000],
                    "start_ms": start_ms,
                    "end_ms": end_ms,
                    "duration_ms": duration_ms,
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
            "part_number": safe_part_num,
            "total_parts": safe_total_parts,
            "total_scenes": len(scenes),
            "total_duration_ms": cursor_ms,
            "total_duration_sec": total_seconds,
            "character_lock": lock,
            "scenes": scenes,
        }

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

            with open(json_path, "w", encoding="utf-8") as jf:
                json.dump(package, jf, ensure_ascii=False, indent=2)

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
                    f"[पार्ट {sc.get('part_number', 1)}/{sc.get('total_parts', 1)} | सीन {n}] ({sc['duration_ms']}ms) | मूड: {sc['mood']}\n"
                    f"  संवाद/बीट: {sc['beat']}\n"
                    f"  हरकत: {sc['motion_cue']} ({sc['motion_curve']})\n"
                    f"  कैमरा: {sc['camera_cue']}\n"
                    f"  रिएक्शन: {sc['reaction']}\n"
                    f"  बीजीएम: {sc['bgm_cue']}\n"
                )

            with open(srt_path, "w", encoding="utf-8") as sf:
                sf.write("\n".join(srt_lines).strip() + ("\n" if srt_lines else ""))

            with open(board_path, "w", encoding="utf-8") as bf:
                bf.write("\n".join(board_lines))

            return {"json_path": json_path, "srt_path": srt_path, "storyboard_path": board_path}
        except Exception as exc:
            return {"error": f"एक्सपोर्ट त्रुटि: {exc}"}
