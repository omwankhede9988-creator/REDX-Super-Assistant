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
    Image = ImageDraw = ImageFilter = None
    HAS_PIL = False


@dataclass
class RigPose:
    character: str = "REDX"
    expression: str = "neutral"
    mouth_open: float = 0.0
    hair_sway: float = 0.0
    camera_zoom: float = 1.0
    outfit_lock: str = "signature_core"
    extra: Dict[str, float] = field(default_factory=dict)


class CharacterRig:
    def __init__(self, character_name: str = "REDX", outfit_lock: str = "signature_core"):
        self.character_name = str(character_name or "REDX").strip()
        self.outfit_lock = str(outfit_lock or "signature_core").strip()
        self.identity_hash = hashlib.sha1(
            f"{self.character_name}:{self.outfit_lock}".encode("utf-8")
        ).hexdigest()[:12]

    def build_pose(self, dialogue: str, mood: str = "calm", frame_index: int = 0) -> RigPose:
        m = str(mood or "calm").lower()
        has_text = bool((dialogue or "").strip())
        if not has_text:
            mouth = 0.0
        elif m in ("shout", "roast", "funny"):
            mouth = round(0.28 + 0.62 * abs(math.sin(frame_index * 0.62)), 3)
        elif m == "whisper":
            mouth = round(0.12 + 0.16 * abs(math.sin(frame_index * 0.35)), 3)
        else:
            mouth = round(0.25 + 0.45 * abs(math.sin(frame_index * 0.45)), 3)

        zoom_map = {
            "serious_rough": 1.10,
            "roast": 1.12,
            "shout": 1.14,
            "fast_funny": 1.08,
            "funny": 1.07,
            "emotional": 1.05,
        }
        zoom = zoom_map.get(m, 1.0)
        sway_amp = 14.0 if m in ("shout", "roast") else (8.0 if m in ("funny", "fast_funny") else 4.5)
        sway = round(math.sin(frame_index * 0.22) * sway_amp, 2)

        return RigPose(
            character=self.character_name,
            expression=m,
            mouth_open=mouth,
            hair_sway=sway,
            camera_zoom=zoom,
            outfit_lock=self.outfit_lock,
            extra={"frame_index": float(frame_index)},
        )

    def export_json(self, lines: List[Dict], out_path: str) -> str:
        frames = [
            self.build_pose(
                x.get("dialogue", "") if isinstance(x, dict) else "",
                x.get("mood", "calm") if isinstance(x, dict) else "calm",
                i,
            ).__dict__
            for i, x in enumerate(lines or [])
        ]
        payload = {
            "rig_identity": self.identity_hash,
            "character": self.character_name,
            "frames": frames,
        }
        out_abs = os.path.abspath(out_path)
        os.makedirs(os.path.dirname(out_abs), exist_ok=True)
        tmp = f"{out_abs}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        os.replace(tmp, out_abs)
        return out_abs


def _remove_outer_white_bg(rgba: "Image.Image") -> "Image.Image":
    rgba = rgba.convert("RGBA")
    w, h = rgba.size
    if w < 4 or h < 4:
        return rgba
    px = rgba.load()
    visited = set()
    q = []

    def _is_light(r, g, b):
        return r >= 228 and g >= 228 and b >= 228

    for x in range(w):
        for y in (0, h - 1):
            r, g, b, a = px[x, y]
            if a > 0 and _is_light(r, g, b):
                q.append((x, y))
                visited.add((x, y))
    for y in range(h):
        for x in (0, w - 1):
            r, g, b, a = px[x, y]
            if a > 0 and _is_light(r, g, b) and (x, y) not in visited:
                q.append((x, y))
                visited.add((x, y))

    idx = 0
    max_steps = w * h
    while idx < len(q) and idx < max_steps:
        x, y = q[idx]
        idx += 1
        r, g, b, _ = px[x, y]
        px[x, y] = (r, g, b, 0)
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in visited:
                nr, ng, nb, na = px[nx, ny]
                if na > 0 and nr >= 224 and ng >= 224 and nb >= 224:
                    visited.add((nx, ny))
                    q.append((nx, ny))

    if ImageFilter is not None:
        alpha = rgba.split()[3].filter(ImageFilter.GaussianBlur(radius=0.7))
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
    ax, ay = int(anchor[0]), int(anchor[1])
    emo = str(emotion or "neutral").lower()
    sc = max(0.4, min(2.2, float(scale or 1.0)))

    speed = 0.36 if hair_motion == "wild_wind" else 0.18
    amp = 14.0 if hair_motion == "wild_wind" else 6.0
    sway = math.sin(frame_idx * speed) * amp * sc
    bob_amp = 10.0 if emo in ("shout", "roast", "funny") else (2.5 if emo == "emotional" else 4.5)
    bob = math.sin(frame_idx * 0.20) * bob_amp * sc

    if character_path and os.path.isfile(character_path):
        try:
            with Image.open(character_path) as raw:
                sprite = _remove_outer_white_bg(raw)
            if not is_lead:
                sprite = sprite.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            th = max(140, int(390 * sc))
            tw = max(90, min(int(480 * sc), int(sprite.width * (th / max(1, sprite.height)))))
            sprite = sprite.resize((tw, th), Image.Resampling.LANCZOS)

            shadow_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            sdraw = ImageDraw.Draw(shadow_layer, "RGBA")
            sdraw.ellipse(
                [ax - tw // 3, int(ay + th * 0.30), ax + tw // 3, int(ay + th * 0.38)],
                fill=(4, 6, 12, 165),
            )
            canvas = Image.alpha_composite(canvas, shadow_layer)

            dx = int(ax - tw // 2 + sway * 0.35)
            dy = int(ay - th * 0.62 + bob)
            canvas.alpha_composite(sprite, (dx, dy))
            return canvas
        except Exception:
            pass

    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay, "RGBA")
    accent = (232, 74, 98, 255) if is_lead else (72, 196, 232, 255)
    r = int(78 * sc)
    hx = int(ax + sway * 0.25)
    hy = int(ay - 40 * sc + bob)

    draw.ellipse(
        [ax - int(72 * sc), int(ay + 188 * sc), ax + int(72 * sc), int(ay + 216 * sc)],
        fill=(4, 6, 12, 160),
    )
    draw.rounded_rectangle(
        [ax - int(92 * sc), int(ay + 35 * sc + bob), ax + int(92 * sc), int(ay + 190 * sc + bob)],
        radius=int(32 * sc),
        fill=(26, 30, 44, 240),
        outline=accent,
        width=3,
    )
    draw.ellipse([hx - r, hy - r, hx + r, hy + r], fill=(235, 196, 168, 255), outline=(20, 22, 30, 255), width=3)

    for s_i in range(-2, 3):
        draw.line(
            [
                (hx + int(s_i * 18 * sc), hy - r + int(10 * sc)),
                (hx + int(s_i * 26 * sc + sway), hy - r - int(36 * sc)),
            ],
            fill=(18, 20, 28, 255),
            width=max(4, int(10 * sc)),
        )

    eye_y = hy - int(10 * sc)
    for ex in (hx - int(26 * sc), hx + int(26 * sc)):
        if emo == "emotional":
            draw.line([(ex - int(10 * sc), eye_y), (ex + int(10 * sc), eye_y + int(4 * sc))], fill=(20, 22, 30, 255), width=3)
        else:
            draw.ellipse([ex - int(9 * sc), eye_y - int(8 * sc), ex + int(9 * sc), eye_y + int(8 * sc)], fill=(255, 255, 255, 255))
            draw.ellipse([ex - int(4 * sc), eye_y - int(4 * sc), ex + int(4 * sc), eye_y + int(4 * sc)], fill=(18, 20, 28, 255))

    mouth_open = 0.25 + 0.45 * abs(math.sin(frame_idx * 0.45))
    mh = max(3, int(24 * mouth_open * sc))
    draw.rounded_rectangle(
        [hx - int(18 * sc), hy + int(24 * sc), hx + int(18 * sc), hy + int(24 * sc) + mh],
        radius=5,
        fill=(140, 32, 46, 255),
    )

    return Image.alpha_composite(canvas, overlay)
