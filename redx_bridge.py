from dataclasses import dataclass, asdict
import json
import os
import re
import time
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
    reaction_mode: str
    voice_plan: List[Dict[str, Any]]
    audio_plan: Dict[str, Any]
    visual_plan: Dict[str, Any]
    actions: List[str]
    character_lock: Dict[str, str]


class RedxBridge:
    """
    REDX दिमाग (RedxAllInOneBrain) और Kivy UI / एनिमेशन पाइपलाइन के बीच का पुल।
    - हर जवाब में ताज़ा स्क्रिप्ट/एनिमेशन आइडिया और एक नया सवाल देता है।
    - 2-3 मुख्य पात्रों की पहचान और रिएक्शन लॉक बनाए रखता है।
    - 10-20 मिनट के एनिमेशन/सीन प्लान और सेव/डाउनलोड फ्लो को संभालता है।
    """

    def __init__(
        self,
        brain: Optional[Any] = None,
        identity: Optional[Any] = None,
        base_wpm: float = 132.0,
        app_dir: Optional[str] = None,
    ):
        self.app_dir = app_dir or os.path.dirname(os.path.abspath(__file__)) or "."
        if brain is not None:
            self.brain = brain
        elif RedxAllInOneBrain is not None:
            ident = identity or (CharacterIdentity() if CharacterIdentity else None)
            self.brain = RedxAllInOneBrain(identity=ident, base_wpm=base_wpm)
        else:
            self.brain = None

        self.is_foreground = True
        self.is_paused = False
        self._speech_queue: List[str] = []
        self._media_items: List[Dict[str, Any]] = []
        self.last_output_path: str = ""
        self._notes_path = os.path.join(self.app_dir, "redx_bridge_notes.json")
        self._history_count = 0

    def set_app_foreground(self, fg: bool) -> None:
        self.is_foreground = bool(fg)

    def is_app_foreground(self) -> bool:
        return bool(self.is_foreground)

    def set_media(
        self,
        path: str = "",
        name: str = "",
        kind: str = "photo",
        thumb_path: str = "",
        attachments: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        if attachments:
            self._media_items = list(attachments)
        elif path:
            self._media_items = [{
                "path": path,
                "name": name,
                "kind": kind,
                "thumb_path": thumb_path,
            }]
        else:
            self._media_items = []

    def clear_media(self) -> None:
        self._media_items = []

    def has_saveable_media(self, media_path: str = "", media_kind: str = "") -> bool:
        p = str(media_path or self.last_output_path or "").strip()
        if not p or p.startswith("content://"):
            return False
        return os.path.isfile(p) and os.path.getsize(p) > 0

    def prepare_speech(self, text: str) -> str:
        clean = " ".join(str(text or "").split()).strip()
        if not clean:
            self._speech_queue = []
            return ""
        parts = [s.strip() for s in re.split(r"(?<=[।.!?])\s+", clean) if s.strip()]
        if not parts:
            parts = [clean[:600]]
        self._speech_queue = parts[1:]
        return parts[0][:600]

    def next_speech_chunk(self) -> str:
        if self.is_paused or not self._speech_queue:
            return ""
        return self._speech_queue.pop(0)[:600]

    def stop_speech(self) -> None:
        self.is_paused = True

    def resume_speech(self) -> str:
        self.is_paused = False
        return self.next_speech_chunk()

    def save_notes(self) -> None:
        try:
            os.makedirs(self.app_dir, exist_ok=True)
            data = {
                "updated_at": int(time.time()),
                "history_count": self._history_count,
                "last_output_path": self.last_output_path,
            }
            with open(self._notes_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def download_media_or_script(self, text: str = "", media_path: str = "", media_kind: str = "") -> str:
        try:
            os.makedirs(self.app_dir, exist_ok=True)
            p = str(media_path or self.last_output_path or "").strip()
            if p and os.path.isfile(p) and os.path.getsize(p) > 0:
                ext = os.path.splitext(p)[1] or ".mp4"
                dst = os.path.join(self.app_dir, f"redx_export_{int(time.time())}{ext}")
                with open(p, "rb") as src_f, open(dst, "wb") as dst_f:
                    while True:
                        chunk = src_f.read(524288)
                        if not chunk:
                            break
                        dst_f.write(chunk)
                return dst
            if text:
                txt_out = os.path.join(self.app_dir, f"redx_script_{int(time.time())}.txt")
                with open(txt_out, "w", encoding="utf-8") as f:
                    f.write(str(text))
                return txt_out
        except Exception:
            pass
        return ""

    def build_animation_pipeline(
        self, script_text: str, custom_overrides: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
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

            if overrides.get("force_clean_audio"):
                audio_dec["bgm_enabled"] = False
                audio_dec["song_enabled"] = False
                audio_dec["mode"] = "clean_voice_only"

            if isinstance(overrides.get("extra_actions"), list):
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
                    reaction_mode=sc.get("reaction_mode", "natural_expressive_reaction"),
                    voice_plan=list(sc.get("voice_shifts", [])),
                    audio_plan=audio_dec,
                    visual_plan=visual_bg,
                    actions=actions,
                    character_lock=char_lock,
                )
            )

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
            "target_minutes_range": plan.get("target_minutes_range", [10, 20]),
            "creative_direction": plan.get("creative_direction", {}),
            "follow_up_question": plan.get("follow_up_question", ""),
            "steps": [asdict(st) for st in steps],
        }

    def ask_brain(
        self,
        prompt: str = "",
        media_path: str = "",
        media_name: str = "",
        media_kind: str = "",
        thumb_path: str = "",
        attachments: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        self._history_count += 1
        user_txt = str(prompt or "").strip()
        atts = list(attachments or self._media_items or [])
        media_note = f" ({len(atts)} मीडिया फ़ाइल जुड़ी है)" if atts else ""

        if not user_txt and not atts:
            return "बताओ ओम, आज किस नई स्क्रिप्ट या एनिमेशन आइडिया पर काम शुरू करें?"

        seed_text = user_txt if user_txt else f"मीडिया सीन आइडिया: {media_name or 'नया एनिमेशन'}"
        pipe = self.build_animation_pipeline(seed_text)
        creative = pipe.get("creative_direction") or {}
        ideas = creative.get("new_ideas") or []
        question = (
            pipe.get("follow_up_question")
            or "इस आइडिया में पहला बड़ा ट्विस्ट या कैरेक्टर रिएक्शन किस तरह का रखूँ?"
        )

        lines = [
            f"तुम्हारी बात पर नया एनिमेशन कॉन्सेप्ट तैयार है{media_note} (2–3 तय पात्रों के कपड़े, हुलिया, चेहरा और आवाज़ लॉक के साथ):",
        ]
        for idx, idea in enumerate(ideas[:2], start=1):
            lines.append(f"{idx}. {idea}")

        lines.append(f"सवाल: {question}")
        return "\n".join(lines)
