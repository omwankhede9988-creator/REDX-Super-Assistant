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
    chosen = ""

    if explicit_bg:
        exp_low = str(explicit_bg).lower()
        chosen = next((p for p in pool if exp_low in os.path.basename(p).lower()), "")
    if not chosen and auto_bg:
        loc_low = str(location or "").lower()
        chosen = next((p for p in pool if loc_low and loc_low in os.path.basename(p).lower()), "")

    if chosen and os.path.isfile(chosen):
        try:
            with Image.open(chosen) as raw:
                return raw.convert("RGBA").resize((w, h), Image.Resampling.BILINEAR)
        except Exception:
            pass

    top_c, bot_c, glow_c = LOCATION_PALETTES.get(str(location or "room"), LOCATION_PALETTES["room"])
    emo = str(emotion or "neutral").lower()
    if emo == "emotional":
        top_c, bot_c = (12, 16, 28, 255), (28, 36, 58, 255)
    elif emo in ("funny", "roast"):
        top_c, bot_c = (24, 14, 34, 255), (58, 22, 48, 255)

    img = Image.new("RGBA", (w, h), top_c)
    draw = ImageDraw.Draw(img, "RGBA")
    for y in range(0, h, 16):
        t = y / float(max(1, h - 1))
        col = tuple(int(top_c[i] * (1.0 - t) + bot_c[i] * t) for i in range(3)) + (255,)
        draw.rectangle([0, y, w, min(h, y + 16)], fill=col)

    gx = w // 2 + int(((frame_idx % 120) / 120.0 - 0.5) * 180)
    gy = int(h * 0.36)
    r = int(min(w, h) * 0.32)
    draw.ellipse(
        [gx - r, gy - r, gx + r, gy + r],
        fill=(glow_c[0] // 5, glow_c[1] // 5, glow_c[2] // 5, 130),
    )
    return img
