import math
import os
from typing import List, Optional

try:
    from PIL import Image, ImageDraw
    HAS_PIL = True
except Exception:
    Image = ImageDraw = None
    HAS_PIL = False

LOCATION_PALETTES = {
    "room": ((14, 17, 28, 255), (36, 26, 48, 255), (232, 74, 98, 255)),
    "flashback_childhood": ((38, 32, 24, 255), (76, 58, 42, 255), (236, 186, 98, 255)),
    "school": ((18, 28, 44, 255), (34, 58, 76, 255), (96, 206, 232, 255)),
    "farm": ((16, 34, 24, 255), (42, 74, 46, 255), (144, 224, 118, 255)),
    "street": ((20, 22, 32, 255), (52, 46, 66, 255), (242, 146, 72, 255)),
    "street_night": ((8, 10, 20, 255), (20, 28, 52, 255), (96, 168, 255, 255)),
    "rain_night": ((6, 10, 18, 255), (18, 28, 44, 255), (110, 178, 232, 255)),
}


def collect_background_pool(repo_root: str) -> List[str]:
    pool: List[str] = []
    bg_dir = os.path.join(os.path.abspath(repo_root or "."), "assets", "backgrounds")
    if os.path.isdir(bg_dir):
        for fn in sorted(os.listdir(bg_dir)):
            if fn.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                full = os.path.join(bg_dir, fn)
                if os.path.isfile(full) and os.path.getsize(full) > 0:
                    pool.append(full)
    return pool


def _draw_location_details(draw, w: int, h: int, loc: str, frame_idx: int, glow_c):
    ground_y = int(h * 0.78)
    draw.rectangle([0, ground_y, w, h], fill=(10, 11, 16, 255))

    if loc == "school":
        draw.rounded_rectangle(
            [int(w * 0.14), int(h * 0.18), int(w * 0.86), int(h * 0.56)],
            radius=10,
            fill=(20, 38, 34, 255),
            outline=(76, 104, 96, 255),
            width=3,
        )
    elif loc == "flashback_childhood":
        step = max(40, w // 14)
        for x in range(int(w * 0.10), int(w * 0.90), step):
            draw.line([x, ground_y, x, ground_y - 44], fill=(110, 86, 58, 200), width=3)
    elif loc in ("street_night", "rain_night"):
        for lx in (int(w * 0.20), int(w * 0.80)):
            draw.line([lx, ground_y, lx, int(h * 0.28)], fill=(64, 72, 92, 255), width=5)
            draw.ellipse(
                [lx - 14, int(h * 0.25), lx + 14, int(h * 0.31)],
                fill=(glow_c[0], glow_c[1], glow_c[2], 210),
            )
        if loc == "rain_night":
            for i in range(28):
                rx = (i * 67 + frame_idx * 23) % w
                ry = (i * 43 + frame_idx * 37) % max(1, ground_y)
                draw.line([rx, ry, rx - 6, ry + 20], fill=(130, 178, 224, 150), width=2)
    elif loc == "farm":
        step = max(60, w // 10)
        for fx in range(40, w, step):
            sway = int(math.sin((frame_idx + fx) * 0.06) * 8)
            draw.line([fx, ground_y, fx + sway, ground_y - 68], fill=(92, 168, 86, 220), width=4)


def _pick_background_file(
    pool: List[str],
    location: str,
    explicit_bg: str,
    auto_bg: bool,
) -> str:
    if explicit_bg:
        exp_str = str(explicit_bg).strip()
        if os.path.isfile(exp_str):
            return exp_str
        exp_low = exp_str.lower()
        matched = next((p for p in pool if exp_low in os.path.basename(p).lower()), "")
        if matched:
            return matched

    if auto_bg and pool:
        loc_key = str(location or "room").strip().lower()
        if loc_key:
            matched = next((p for p in pool if loc_key in os.path.basename(p).lower()), "")
            if matched:
                return matched
    return ""


def render_background_frame(
    width: int,
    height: int,
    location: str,
    emotion: str,
    frame_idx: int,
    camera_move: str,
    bg_pool: Optional[List[str]] = None,
    explicit_bg: str = "",
    auto_bg: bool = True,
) -> Optional["Image.Image"]:
    if not HAS_PIL:
        return None

    w = max(320, int(width))
    h = max(180, int(height))
    pool = list(bg_pool or [])
    chosen = _pick_background_file(pool, location, explicit_bg, auto_bg)

    if chosen and os.path.isfile(chosen):
        try:
            with Image.open(chosen) as raw:
                return raw.convert("RGBA").resize((w, h), Image.Resampling.BILINEAR)
        except Exception:
            pass

    loc_key = str(location or "room").strip().lower()
    top_c, bot_c, glow_c = LOCATION_PALETTES.get(loc_key, LOCATION_PALETTES["room"])
    emo = str(emotion or "neutral").strip().lower()
    if emo == "emotional":
        top_c, bot_c = (12, 16, 28, 255), (28, 36, 58, 255)
    elif emo in ("funny", "roast"):
        top_c, bot_c = (24, 14, 34, 255), (58, 22, 48, 255)

    img = Image.new("RGBA", (w, h), top_c)
    grad_draw = ImageDraw.Draw(img, "RGBA")
    for y in range(0, h, 16):
        t = y / float(max(1, h - 1))
        col = tuple(int(top_c[i] * (1.0 - t) + bot_c[i] * t) for i in range(3)) + (255,)
        grad_draw.rectangle([0, y, w, min(h, y + 16)], fill=col)

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ov_draw = ImageDraw.Draw(overlay, "RGBA")

    cam_low = str(camera_move or "").lower()
    pan_amp = int(w * 0.14) if "pan" in cam_low else int(w * 0.06)
    gx = w // 2 + int(math.sin(frame_idx * 0.05) * pan_amp)
    gy = int(h * 0.34)
    r = int(min(w, h) * 0.32)
    ov_draw.ellipse(
        [gx - r, gy - r, gx + r, gy + r],
        fill=(glow_c[0] // 5, glow_c[1] // 5, glow_c[2] // 5, 130),
    )

    _draw_location_details(ov_draw, w, h, loc_key, frame_idx, glow_c)
    return Image.alpha_composite(img, overlay)
