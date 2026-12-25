from dataclasses import dataclass, field
import hashlib
import json
import math
import os
from typing import Dict, List, Optional, Tuple

try:
    from PIL import Image, ImageDraw, ImageFilter
    HAS_PIL = True
except Exception:
    Image = None
    ImageDraw = None
    ImageFilter = None
    HAS_PIL = False


@dataclass
class RigPose:
    character: str = "REDX"
    expression: str = "neutral"
    head_yaw: float = 0.0
    head_pitch: float = 0.0
    mouth_open: float = 0.0
    hair_sway: float = 0.0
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
        mouth = (0.35 + 0.45 * abs(math.sin(frame_index * 0.45))) if text else 0.0
        zoom = 1.08 if mood in ("serious_rough", "fast_funny", "roast", "shout") else 1.0
        hair_sway = math.sin(frame_index * 0.22) * (12.0 if mood in ("shout", "roast") else 5.0)
        return RigPose(
            character=self.character_name,
            expression=mood,
            mouth_open=round(mouth, 3),
            hair_sway=round(hair_sway, 2),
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


def _remove_outer_white_bg(rgba: "Image.Image") -> "Image.Image":
    rgba = rgba.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()
    visited = set()
    queue = []
    for x in range(w):
        for y in (0, h - 1):
            r, g, b, _ = px[x, y]
            if r >= 230 and g >= 230 and b >= 230:
                queue.append((x, y))
                visited.add((x, y))
    for y in range(h):
        for x in (0, w - 1):
            r, g, b, _ = px[x, y]
            if r >= 230 and g >= 230 and b >= 230 and (x, y) not in visited:
                queue.append((x, y))
                visited.add((x, y))
    idx = 0
    while idx < len(queue):
        x, y = queue[idx]
        idx += 1
        r, g, b, _ = px[x, y]
        px[x, y] = (r, g, b, 0)
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in visited:
                nr, ng, nb, _ = px[nx, ny]
                if nr >= 228 and ng >= 228 and nb >= 228:
                    visited.add((nx, ny))
                    queue.append((nx, ny))
    alpha = rgba.split()[3].filter(ImageFilter.GaussianBlur(radius=0.8))
    rgba.putalpha(alpha)
    return rgba


def draw_character_rig_layer(
    img: "Image.Image",
    frame_idx: int,
    emotion: str = "neutral",
    hair_motion: str = "soft_breeze",
    is_lead: bool = True,
    speaker: str = "REDX",
    anchor: Tuple[int, int] = (640, 420),
    scale: float = 1.0,
    character_path: Optional[str] = None,
) -> "Image.Image":
    if not HAS_PIL or img is None:
        return img
    canvas = img.convert("RGBA")
    ax, ay = anchor
    sway = math.sin(frame_idx * (0.36 if hair_motion == "wild_wind" else 0.18)) * (14.0 if hair_motion == "wild_wind" else 6.0) * scale
    bob = math.sin(frame_idx * 0.20) * (10.0 if emotion in ("shout", "roast", "funny") else 4.0) * scale

    drawn_sprite = False
    if character_path and os.path.isfile(character_path):
        try:
            sprite = _remove_outer_white_bg(Image.open(character_path))
            if not is_lead:
                sprite = sprite.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            th = max(140, int(390 * scale))
            tw = max(90, min(int(480 * scale), int(sprite.width * (th / max(1, sprite.height)))))
            sprite = sprite.resize((tw, th), Image.Resampling.LANCZOS)
            cx = int(ax - tw // 2 + sway * 0.35)
            cy = int(ay - th * 0.62 + bob)
            shadow = ImageDraw.Draw(canvas, "RGBA")
            shadow.ellipse([ax - tw // 3, int(ay + th * 0.30), ax + tw // 3, int(ay + th * 0.38)], fill=(5, 7, 12, 165))
            canvas.alpha_composite(sprite, (cx, cy))
            drawn_sprite = True
        except Exception:
            drawn_sprite = False

    draw = ImageDraw.Draw(canvas, "RGBA")
    accent = (232, 74, 98, 255) if is_lead else (72, 196, 232, 255)
    if not drawn_sprite:
        r = int(78 * scale)
        hx, hy = int(ax + sway * 0.25), int(ay - 40 * scale + bob)
        draw.rounded_rectangle(
            [ax - int(92 * scale), int(ay + 35 * scale + bob), ax + int(92 * scale), int(ay + 190 * scale + bob)],
            radius=int(32 * scale),
            fill=(26, 30, 44, 240),
            outline=accent,
            width=3,
        )
        draw.ellipse([hx - r, hy - r, hx + r, hy + r], fill=(235, 196, 168, 255), outline=(20, 22, 30, 255), width=3)
        for s_i in range(-2, 3):
            p0 = (hx + int(s_i * 18 * scale), hy - r + int(10 * scale))
            p1 = (hx + int(s_i * 26 * scale + sway), hy - r - int(36 * scale))
            draw.line([p0, p1], fill=(18, 20, 28, 255), width=max(4, int(10 * scale)))
        mouth_h = int((10 + 14 * abs(math.sin(frame_idx * 0.45))) * scale)
        draw.rounded_rectangle(
            [hx - int(18 * scale), hy + int(24 * scale), hx + int(18 * scale), hy + int(24 * scale) + mouth_h],
            radius=5,
            fill=(140, 32, 46, 255),
        )

    return canvas
