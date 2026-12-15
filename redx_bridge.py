from dataclasses import asdict, dataclass, is_dataclass
from datetime import datetime
import json
import os
import re
from typing import Any, Dict, List, Optional

try:
    from redx_animator import RedxAnimator
except Exception:
    try:
        from redx_animator import RedxAnimatorPipeline as RedxAnimator  # type: ignore
    except Exception:
        RedxAnimator = None  # type: ignore

try:
    from redx_brain import RedxBrain, CharacterLock
except Exception:
    RedxBrain = None  # type: ignore
    CharacterLock = None  # type: ignore


class _DefaultCharacterLock:
    def __init__(
        self,
        name: str = "मुख्य पात्र",
        outfit: str = "तय पोशाक (बदलेगी नहीं)",
        look: str = "तय चेहरा व हुलिया (बदलेगा नहीं)",
        voice_style: str = "स्पष्ट व स्वाभाविक आवाज़",
        photo_ref: str = "",
    ):
        self.name = name
        self.outfit = outfit
        self.look = look
        self.voice_style = voice_style
        self.photo_ref = photo_ref

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "outfit": self.outfit,
            "look": self.look,
            "voice_style": self.voice_style,
            "photo_ref": self.photo_ref,
        }


@dataclass
class BridgeRunReport:
    ok: bool
    project_name: str
    generated_at: str
    total_scenes: int
    estimated_minutes: float
    target_minutes_range: List[int]
    main_character_lock: Dict[str, Any]
    exported_files: Dict[str, str]
    warnings: List[str]
    follow_up_question: str


class RedxBridge:
    """
    REDX का मास्टर ब्रिज (redx_bridge.py):
    - main.py, RedxBrain और RedxAnimator को एक साथ जोड़ता है।
    - मुख्य पात्र (कपड़े, चेहरा, हुलिया, आवाज़, फ़ोटो लॉक) सुरक्षित रखता है।
    - 10–20 मिनट सीन प्लान, स्पीच चंक्स और एक्सपोर्ट फ़ाइलें संभालता है।
    """

    def __init__(
        self,
        output_dir: str = "redx_exports",
        base_wpm: float = 132.0,
        external_endpoint: str = "",
        external_api_key: str = "",
        main_character: Optional[Any] = None,
        app_dir: Optional[str] = None,
    ):
        base_dir = str(app_dir or os.getcwd() or ".")
        self.app_dir = base_dir
        self.output_dir = output_dir if os.path.isabs(output_dir) else os.path.join(base_dir, output_dir)
        self.base_wpm = float(base_wpm or 132.0)
        self.external_endpoint = str(external_endpoint or "").strip()
        self.external_api_key = str(external_api_key or "").strip()

        default_char = main_character or (
            CharacterLock("मुख्य पात्र", "तय पोशाक (बदलेगी नहीं)", "तय चेहरा व हुलिया (बदलेगा नहीं)", "स्पष्ट व स्वाभाविक आवाज़")
            if callable(CharacterLock)
            else _DefaultCharacterLock()
        )

        if callable(RedxBrain):
            try:
                self.brain = RedxBrain(memory_path=os.path.join(base_dir, "redx_brain_memory.json"))
            except TypeError:
                self.brain = RedxBrain()
            if hasattr(self.brain, "characters") and isinstance(self.brain.characters, list) and self.brain.characters:
                self.brain.characters[0] = default_char
        else:
            self.brain = None

        if callable(RedxAnimator):
            try:
                self.animator = RedxAnimator(output_dir=self.output_dir)
            except TypeError:
                try:
                    self.animator = RedxAnimator()
                except Exception:
                    self.animator = None
        else:
            self.animator = None

        self.last_plan: Optional[Dict[str, Any]] = None
        self.last_timeline: Optional[Dict[str, Any]] = None
        self.last_export: Optional[Dict[str, Any]] = None
        self.run_history: List[Dict[str, Any]] = []

        # main.py द्वारा इस्तेमाल होने वाली मीडिया, स्पीच और ऐप स्टेट
        self.current_media: Dict[str, Any] = {}
        self.attachments: List[Dict[str, Any]] = []
        self.last_output_path: str = ""
        self._app_foreground: bool = True
        self.is_paused: bool = False
        self._speech_chunks: List[str] = []
        self._speech_idx: int = 0
        self._notes_file = os.path.join(base_dir, "redx_bridge_notes.json")

    def set_app_foreground(self, fg: bool) -> None:
        self._app_foreground = bool(fg)

    def is_app_foreground(self) -> bool:
        return bool(self._app_foreground)

    def set_media(
        self,
        path: str = "",
        name: str = "",
        kind: str = "photo",
        thumb_path: str = "",
        attachments: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        self.attachments = list(attachments or [])
        self.current_media = {
            "path": str(path or "").strip(),
            "name": str(name or "").strip(),
            "kind": "video" if str(kind or "").lower() == "video" else "photo",
            "thumb_path": str(thumb_path or "").strip(),
        }
        if self.current_media["kind"] == "photo" and self.current_media["path"]:
            self.set_main_character_lock(photo_ref=self.current_media["path"])

    def clear_media(self) -> None:
        self.current_media = {}
        self.attachments = []

    def has_saveable_media(self, media_path: str = "", media_kind: str = "") -> bool:
        p = str(media_path or self.last_output_path or "").strip()
        return bool(p and not p.startswith("content://") and os.path.isfile(p) and os.path.getsize(p) > 0)

    def download_media_or_script(self, text: str = "", media_path: str = "", media_kind: str = "") -> str:
        p = str(media_path or self.last_output_path or "").strip()
        if p and os.path.isfile(p) and os.path.getsize(p) > 0:
            return p
        if text:
            try:
                os.makedirs(self.output_dir, exist_ok=True)
                out_txt = os.path.join(self.output_dir, f"redx_note_{int(datetime.now().timestamp())}.txt")
                with open(out_txt, "w", encoding="utf-8") as f:
                    f.write(str(text))
                return out_txt
            except Exception:
                return ""
        return ""

    def prepare_speech(self, text: str) -> str:
        clean = " ".join(str(text or "").split()).strip()
        if not clean:
            self._speech_chunks = []
            self._speech_idx = 0
            return ""
        parts = [s.strip() for s in re.split(r"(?<=[।.!?])\s+", clean) if s.strip()]
        self._speech_chunks = parts or [clean[:240]]
        self._speech_idx = 1
        return self._speech_chunks[0]

    def next_speech_chunk(self) -> str:
        if self.is_paused or self._speech_idx >= len(self._speech_chunks):
            return ""
        chunk = self._speech_chunks[self._speech_idx]
        self._speech_idx += 1
        return chunk

    def stop_speech(self) -> None:
        self.is_paused = True

    def resume_speech(self) -> str:
        self.is_paused = False
        if 0 < self._speech_idx <= len(self._speech_chunks):
            return self._speech_chunks[self._speech_idx - 1]
        return self._speech_chunks[0] if self._speech_chunks else ""

    def save_notes(self) -> None:
        try:
            parent = os.path.dirname(os.path.abspath(self._notes_file))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(self._notes_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "updated_at": datetime.now().isoformat(timespec="seconds"),
                        "run_history": self.run_history[-20:],
                        "main_character_lock": self._get_character_lock_dict(),
                    },
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
        except Exception:
            pass

    def _get_character_lock_dict(self) -> Dict[str, Any]:
        if self.brain is None:
            return {}
        mc = getattr(self.brain, "main_character", None)
        if mc is None and getattr(self.brain, "characters", None):
            mc = self.brain.characters[0]
        if mc is None:
            return {}
        if isinstance(mc, dict):
            return dict(mc)
        if hasattr(mc, "to_dict"):
            return dict(mc.to_dict())
        if is_dataclass(mc):
            return asdict(mc)
        return dict(getattr(mc, "__dict__", {}))

    def set_main_character_lock(
        self,
        name: Optional[str] = None,
        voice_lock: Optional[str] = None,
        face_lock: Optional[str] = None,
        look_lock: Optional[str] = None,
        hair_lock: Optional[str] = None,
        outfit_lock: Optional[str] = None,
        anti_ai_tag: Optional[str] = None,
        photo_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        if self.brain is None:
            return {}
        if photo_ref and hasattr(self.brain, "lock_photo"):
            try:
                self.brain.lock_photo(str(photo_ref).strip())
            except Exception:
                pass

        mc = getattr(self.brain, "main_character", None)
        if mc is None and getattr(self.brain, "characters", None):
            mc = self.brain.characters[0]

        if mc is not None:
            updates = {
                "name": name,
                "voice_lock": voice_lock,
                "voice_style": voice_lock,
                "face_lock": face_lock,
                "look_lock": look_lock,
                "look": look_lock,
                "hair_lock": hair_lock,
                "outfit_lock": outfit_lock,
                "outfit": outfit_lock,
                "anti_ai_tag": anti_ai_tag,
                "photo_ref": photo_ref,
            }
            for attr, val in updates.items():
                if val is not None and str(val).strip():
                    if isinstance(mc, dict):
                        mc[attr] = str(val).strip()
                    elif hasattr(mc, attr):
                        setattr(mc, attr, str(val).strip())
        return self._get_character_lock_dict()

    def configure_external_hook(self, endpoint: str = "", api_key: str = "") -> Dict[str, bool]:
        ep = str(endpoint or "").strip()
        key = str(api_key or "").strip()
        self.external_endpoint = ep
        self.external_api_key = key
        if self.brain is not None:
            setattr(self.brain, "external_endpoint", ep)
            setattr(self.brain, "external_api_key", key)
        return {
            "endpoint_configured": bool(ep),
            "api_key_configured": bool(key),
        }

    def chat(self, text: str) -> str:
        if self.brain is not None:
            if hasattr(self.brain, "answer_directly"):
                return str(self.brain.answer_directly(text) or "")
            if hasattr(self.brain, "reply"):
                return str(self.brain.reply(text) or "")
        return str(text or "")

    def ask_brain(
        self,
        prompt: str = "",
        media_path: str = "",
        media_name: str = "",
        media_kind: str = "",
        thumb_path: str = "",
        attachments: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        if media_path or attachments:
            self.set_media(
                path=media_path,
                name=media_name,
                kind=media_kind or "photo",
                thumb_path=thumb_path,
                attachments=attachments,
            )
        p = str(prompt or "").strip()
        if not p:
            return ""
        return self.chat(p)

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
        if frames and len(scenes) != len(frames):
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

        expected_lock = self._get_character_lock_dict()
        if expected_lock:
            for idx, sc in enumerate(scenes, start=1):
                sc_lock = dict(sc.get("main_character_lock") or sc.get("cast_lock") or {})
                for key, val in expected_lock.items():
                    if val and sc_lock.get(key) != val:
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
        lock_info = plan.get("main_character_lock") or self._get_character_lock_dict()
        lines: List[str] = [
            f"REDX प्रोजेक्ट रिपोर्ट: {project_name}",
            f"तैयार समय: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"कुल सीन/फ़्रेम: {timeline.get('total_frames', 0)} | अनुमानित अवधि: {plan.get('estimated_minutes', 0.0)} मिनट",
            f"मल्टी-पास सुधार राउंड: {plan.get('improvement_passes', 1)}",
            "",
            "--- मुख्य पात्र लॉक ---",
        ]
        if isinstance(lock_info, dict):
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
        raw = re.sub(r"\s+", " ", str(script_text or "").strip())
        if not raw:
            return ""
        wpm = float(getattr(self.brain, "base_wpm", self.base_wpm) or 132.0)
        clamped_min = max(10.0, min(20.0, float(target_minutes)))
        target_words = int(clamped_min * wpm)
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

    def _build_plan(self, script_text: str, passes: int = 2) -> Dict[str, Any]:
        if self.brain is None:
            return {"ok": False, "error": "RedxBrain उपलब्ध नहीं है।"}
        if hasattr(self.brain, "think_and_plan"):
            try:
                return self.brain.think_and_plan(script_text, passes=passes)
            except TypeError:
                return self.brain.think_and_plan(script_text)
        if hasattr(self.brain, "build_scene_plan"):
            plan = self.brain.build_scene_plan(script_text)
            if isinstance(plan, dict):
                plan.setdefault("improvement_passes", passes)
                plan.setdefault("main_character_lock", self._get_character_lock_dict())
            return plan
        return {"ok": False, "error": "प्लान बनाने का मेथड नहीं मिला।"}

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

        plan = self._build_plan(working_script, passes=passes)
        if not plan.get("ok"):
            return plan

        if self.animator is not None and hasattr(self.animator, "build_timeline"):
            timeline = self.animator.build_timeline(plan)
        else:
            scenes = list(plan.get("scenes") or [])
            timeline = {
                "ok": True,
                "total_frames": len(scenes),
                "frames": scenes,
            }

        if not timeline.get("ok"):
            return timeline

        warnings = self._validate_plan_and_timeline(plan, timeline)
        os.makedirs(self.output_dir, exist_ok=True)
        safe_base = self._safe_name(project_name)

        if self.animator is not None and hasattr(self.animator, "export_package"):
            exported = self.animator.export_package(plan, project_name=project_name)
            if not exported.get("ok"):
                return exported
        else:
            json_file = os.path.join(self.output_dir, f"{safe_base}_plan.json")
            with open(json_file, "w", encoding="utf-8") as jf:
                json.dump({"plan": plan, "timeline": timeline}, jf, ensure_ascii=False, indent=2)
            exported = {"ok": True, "json_file": json_file, "storyboard_file": ""}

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
            main_character_lock=dict(plan.get("main_character_lock") or self._get_character_lock_dict()),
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
