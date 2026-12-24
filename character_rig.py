from dataclasses import dataclass, field
import hashlib
import json
import os
from typing import Dict, List


@dataclass
class RigPose:
    character: str = "REDX"
    expression: str = "neutral"
    head_yaw: float = 0.0
    head_pitch: float = 0.0
    mouth_open: float = 0.0
    camera_zoom: float = 1.0
    outfit_lock: str = "signature_core"
    extra: Dict[str, float] = field(default_factory=dict)


class CharacterRig:
    """Kivy UI से मुक्त 2D/रोटोस्कोप कैरेक्टर रिग कंट्रोलर।"""

    def __init__(self, character_name: str = "REDX", outfit_lock: str = "signature_core"):
        self.character_name = character_name
        self.outfit_lock = outfit_lock
        self.identity_hash = hashlib.sha1(f"{character_name}:{outfit_lock}".encode("utf-8")).hexdigest()[:12]

    def build_pose(self, dialogue: str, mood: str = "calm", frame_index: int = 0) -> RigPose:
        text = (dialogue or "").strip()
        mouth = 0.65 if text else 0.0
        zoom = 1.08 if mood in ("serious_rough", "fast_funny") else 1.0
        return RigPose(
            character=self.character_name,
            expression=mood,
            mouth_open=mouth,
            camera_zoom=zoom,
            outfit_lock=self.outfit_lock,
            extra={"frame_index": float(frame_index)},
        )

    def build_scene_rig(self, lines: List[Dict]) -> Dict:
        frames = []
        for idx, item in enumerate(lines or []):
            speaker = str(item.get("speaker") or self.character_name).strip() or self.character_name
            mood = str(item.get("mood") or "calm")
            dialogue = str(item.get("dialogue") or "")
            pose = self.build_pose(dialogue=dialogue, mood=mood, frame_index=idx)
            pose.character = speaker
            frames.append({
                "index": idx,
                "speaker": speaker,
                "pose": pose.__dict__,
            })
        return {
            "rig_identity": self.identity_hash,
            "character": self.character_name,
            "outfit_lock": self.outfit_lock,
            "frames": frames,
        }

    def export_json(self, lines: List[Dict], out_path: str) -> str:
        payload = self.build_scene_rig(lines)
        parent = os.path.dirname(os.path.abspath(out_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        return out_path
