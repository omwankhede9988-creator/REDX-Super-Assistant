from dataclasses import dataclass, asdict
from datetime import datetime
import json
import os
import re
from typing import Any, Dict, List, Optional

from redx_brain import RedxBrain, MainCharacterStrictLock
from redx_animator import RedxAnimator


@dataclass
class BridgeRunReport:
    ok: bool
    project_name: str
    generated_at: str
    total_scenes: int
    estimated_minutes: float
    target_minutes_range: List[int]
    main_character_lock: Dict[str, str]
    exported_files: Dict[str, str]
    warnings: List[str]
    follow_up_question: str


class RedxBridge:
    """
    REDX का मास्टर ब्रिज (redx_bridge.py):
    - RedxBrain और RedxAnimator को जोड़ता है।
    - मुख्य पात्र (कपड़े, चेहरा, हुलिया, बाल, आवाज़) के लॉक को हर स्तर पर सुरक्षित रखता है।
    - 10-20 मिनट सीन प्लान, मल्टी-पास सुधार, पात्रों की बोलने की टाइमिंग और बीजीएम-रिएक्शन का समन्वय करता है।
    - JSON, Storyboard TXT, SRT टाइमलाइन और Summary रिपोर्ट एक्सपोर्ट/डाउनलोड करता है।
    """

    def __init__(
        self,
        output_dir: str = "redx_exports",
        base_wpm: float = 132.0,
        external_endpoint: str = "",
        external_api_key: str = "",
        main_character: Optional[MainCharacterStrictLock] = None,
    ):
        self.output_dir = output_dir
        self.brain = RedxBrain(
            main_character=main_character or MainCharacterStrictLock(),
            base_wpm=base_wpm,
            external_endpoint=external_endpoint,
            external_api_key=external_api_key,
        )
        self.animator = RedxAnimator(output_dir=output_dir)
        self.last_plan: Optional[Dict[str, Any]] = None
        self.last_timeline: Optional[Dict[str, Any]] = None
        self.last_export: Optional[Dict[str, Any]] = None
        self.run_history: List[Dict[str, Any]] = []

    def set_main_character_lock(
        self,
        name: Optional[str] = None,
        voice_lock: Optional[str] = None,
        face_lock: Optional[str] = None,
        look_lock: Optional[str] = None,
        hair_lock: Optional[str] = None,
        outfit_lock: Optional[str] = None,
        anti_ai_tag: Optional[str] = None,
    ) -> Dict[str, str]:
        mc = self.brain.main_character
        if name is not None and name.strip():
            mc.name = name.strip()
        if voice_lock is not None and voice_lock.strip():
            mc.voice_lock = voice_lock.strip()
        if face_lock is not None and face_lock.strip():
            mc.face_lock = face_lock.strip()
        if look_lock is not None and look_lock.strip():
            mc.look_lock = look_lock.strip()
        if hair_lock is not None and hair_lock.strip():
            mc.hair_lock = hair_lock.strip()
        if outfit_lock is not None and outfit_lock.strip():
            mc.outfit_lock = outfit_lock.strip()
        if anti_ai_tag is not None and anti_ai_tag.strip():
            mc.anti_ai_tag = anti_ai_tag.strip()
        return asdict(mc)

    def configure_external_hook(self, endpoint: str = "", api_key: str = "") -> Dict[str, bool]:
        self.brain.external_endpoint = str(endpoint or "").strip()
        self.brain.external_api_key = str(api_key or "").strip()
        return {
            "endpoint_configured": bool(self.brain.external_endpoint),
            "api_key_configured": bool(self.brain.external_api_key),
        }

    def chat(self, text: str) -> str:
        return self.brain.answer_directly(text)

    def _safe_name(self, project_name: str) -> str:
        cleaned = re.sub(r"[^\w\u0900-\u097F\-]+", "_", str(project_name or "redx_episode").strip())
        return cleaned.strip("_") or "redx_episode"

    def _validate_plan_and_timeline(
        self, plan: Dict[str, Any], timeline: Dict[str, Any]
    ) -> List[str]:
        warnings: List[str] = []
        scenes = list(plan.get("scenes") or [])
        frames = list(timeline.get("frames") or [])

        if not scenes:
            warnings.append("प्लान में कोई सीन नहीं बना।")
        if len(scenes) != len(frames):
            warnings.append("सीन और एनिमेशन फ़्रेम की संख्या में अंतर है।")

        est_min = float(plan.get("estimated_minutes", 0.0))
        if est_min < 10.0:
            warnings.append(
                f"वर्तमान अनुमानित समय {est_min} मिनट है (10–20 मिनट लक्ष्य के लिए स्क्रिप्ट/सीन विस्तार बढ़ाया जा सकता है)।"
            )
        elif est_min > 20.0:
            warnings.append(
                f"वर्तमान अनुमानित समय {est_min} मिनट है (20 मिनट सीमा के भीतर रखने के लिए सीन संक्षिप्त किए जा सकते हैं)।"
            )

        expected_lock = asdict(self.brain.main_character)
        for idx, sc in enumerate(scenes, start=1):
            sc_lock = dict(sc.get("main_character_lock") or {})
            for key, val in expected_lock.items():
                if sc_lock.get(key) != val:
                    warnings.append(f"सीन {idx} में मुख्य पात्र लॉक ('{key}') में अंतर मिला; मूल लॉक लागू किया गया।")
                    sc_lock[key] = val
            sc["main_character_lock"] = sc_lock

        return warnings

    def _write_srt_file(self, timeline: Dict[str, Any], srt_path: str) -> str:
        frames = list(timeline.get("frames") or [])
        blocks: List[str] = []
        for idx, fr in enumerate(frames, start=1):
            tc = str(fr.get("timecode") or "00:00:00,000 --> 00:00:03,200")
            speakers = ", ".join(fr.get("active_speakers") or ["मुख्य पात्र"])
            emotion = str(fr.get("emotion") or "")
            seg = str(fr.get("script_segment") or "").strip()
            blocks.append(f"{idx}\n{tc}\n[{speakers} | {emotion}] {seg}\n")
        with open(srt_path, "w", encoding="utf-8") as sf:
            sf.write("\n".join(blocks).strip() + ("\n" if blocks else ""))
        return srt_path

    def _write_summary_file(
        self,
        project_name: str,
        plan: Dict[str, Any],
        timeline: Dict[str, Any],
        warnings: List[str],
        summary_path: str,
    ) -> str:
        lock_info = plan.get("main_character_lock") or {}
        lines: List[str] = [
            f"REDX प्रोजेक्ट रिपोर्ट: {project_name}",
            f"तैयार समय: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"कुल सीन/फ़्रेम: {timeline.get('total_frames', 0)} | अनुमानित अवधि: {plan.get('estimated_minutes', 0.0)} मिनट",
            f"मल्टी-पास सुधार राउंड: {plan.get('improvement_passes', 1)}",
            "",
            "--- मुख्य पात्र लॉक ---",
        ]
        for k, v in lock_info.items():
            lines.append(f"- {k}: {v}")

        lines.append("")
        lines.append("--- सीन व बीजीएम/रिएक्शन झलक ---")
        for fr in list(timeline.get("frames") or [])[:25]:
            lines.append(
                f"सीन {fr.get('scene_id')} [{fr.get('timecode')}] | "
                f"भाव: {fr.get('emotion')} | रिएक्शन: {fr.get('reaction_mode')} | "
                f"बोलने वाले: {', '.join(fr.get('active_speakers') or [])}"
            )
            lines.append(f"   बीजीएम/रिएक्शन: {fr.get('bgm_behavior')}")

        if warnings:
            lines.append("")
            lines.append("--- नोट / चेतावनियाँ ---")
            for w in warnings:
                lines.append(f"* {w}")

        with open(summary_path, "w", encoding="utf-8") as out:
            out.write("\n".join(lines))
        return summary_path

    def expand_script_for_duration(self, script_text: str, target_minutes: float = 15.0) -> str:
        """
        दी गई स्क्रिप्ट को लक्ष्य समय (10–20 मिनट के दायरे में) के हिसाब से सीन-दर-सीन विस्तारित करने के लिए
        संरचित स्क्रिप्ट टेक्स्ट तैयार करता है, ताकि think_and_plan() को विस्तृत सीन मिल सकें।
        """
        raw = re.sub(r"\s+", " ", str(script_text or "").strip())
        if not raw:
            return ""
        clamped_min = max(10.0, min(20.0, float(target_minutes)))
        target_words = int(clamped_min * self.brain.base_wpm)
        current_words = len(raw.split())

        if current_words >= target_words:
            return raw

        sentences = [s.strip() for s in re.split(r"(?<=[।.!?])\s+", raw) if s.strip()]
        if not sentences:
            sentences = [raw]

        beats = [
            "मुख्य पात्र स्थिति को परखता है और अगला कदम सोचता है।",
            "माहौल में अचानक बदलाव आता है और रिएक्शन तेज़ होता है।",
            "बीजीएम और संवाद के तालमेल से सीन में नया मोड़ बनता है।",
            "मुख्य पात्र अपने तय अंदाज़ में स्थिति का सामना करता है।",
        ]

        expanded_parts: List[str] = list(sentences)
        idx = 0
        while len(" ".join(expanded_parts).split()) < target_words:
            base_s = sentences[idx % len(sentences)]
            beat_s = beats[idx % len(beats)]
            expanded_parts.append(f"{base_s} {beat_s}")
            idx += 1
            if idx > 400:
                break

        return " ".join(expanded_parts)

    def run_all(
        self,
        script_text: str,
        project_name: str = "redx_episode",
        passes: int = 2,
        target_minutes: Optional[float] = None,
    ) -> Dict[str, Any]:
        working_script = str(script_text or "").strip()
        if not working_script:
            return {"ok": False, "error": "स्क्रिप्ट खाली है।"}

        if target_minutes is not None:
            working_script = self.expand_script_for_duration(working_script, target_minutes=target_minutes)

        plan = self.brain.think_and_plan(working_script, passes=passes)
        if not plan.get("ok"):
            return plan

        timeline = self.animator.build_timeline(plan)
        if not timeline.get("ok"):
            return timeline

        warnings = self._validate_plan_and_timeline(plan, timeline)
        exported = self.animator.export_package(plan, project_name=project_name)
        if not exported.get("ok"):
            return exported

        os.makedirs(self.output_dir, exist_ok=True)
        safe_base = self._safe_name(project_name)
        srt_path = self._write_srt_file(
            timeline, os.path.join(self.output_dir, f"{safe_base}_timeline.srt")
        )
        summary_path = self._write_summary_file(
            project_name,
            plan,
            timeline,
            warnings,
            os.path.join(self.output_dir, f"{safe_base}_report.txt"),
        )

        files_map = {
            "json_timeline": str(exported.get("json_file", "")),
            "storyboard_txt": str(exported.get("storyboard_file", "")),
            "srt_subtitles": srt_path,
            "summary_report": summary_path,
        }

        report = BridgeRunReport(
            ok=True,
            project_name=project_name,
            generated_at=datetime.now().isoformat(timespec="seconds"),
            total_scenes=int(timeline.get("total_frames", 0)),
            estimated_minutes=float(plan.get("estimated_minutes", 0.0)),
            target_minutes_range=list(plan.get("target_minutes_range") or [10, 20]),
            main_character_lock=dict(plan.get("main_character_lock") or {}),
            exported_files=files_map,
            warnings=warnings,
            follow_up_question=str(plan.get("follow_up_question") or ""),
        )

        self.last_plan = plan
        self.last_timeline = timeline
        self.last_export = asdict(report)
        self.run_history.append(
            {
                "project_name": project_name,
                "generated_at": report.generated_at,
                "total_scenes": report.total_scenes,
                "estimated_minutes": report.estimated_minutes,
            }
        )
        self.run_history = self.run_history[-20:]

        return {
            "ok": True,
            "report": asdict(report),
            "plan": plan,
            "timeline": timeline,
            "export": {
                **exported,
                "srt_file": srt_path,
                "report_file": summary_path,
            },
        }
