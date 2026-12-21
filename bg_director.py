import math
import os
from typing import Any, Dict, List, Optional

try:
    from PIL import Image, ImageDraw, ImageFilter
    HAS_PIL = True
except Exception:
    Image = None
    ImageDraw = None
    ImageFilter = None
    HAS_PIL = False

_BG_CACHE: Dict[str, Any] = {}

try:
    RESAMPLE_LANCZOS = Image.Resampling.LANCZOS
    RESAMPLE_BICUBIC = Image.Resampling.BICUBIC
except Exception:
    RESAMPLE_LANCZOS = 1
    RESAMPLE_BICUBIC = 3


LOCATION_THEMES: Dict[str, Dict[str, Any]] = {
    "room": {
        "sky": (15, 18, 28),
        "mid": (24, 28, 42),
        "floor": (12, 13, 19),
        "accent": (235, 62, 86),
    },
    "flashback_childhood": {
        "sky": (44, 36, 26),
        "mid": (62, 50, 36),
        "floor": (28, 24, 19),
        "accent": (236, 178, 84),
    },
    "school": {
        "sky": (22, 30, 44),
        "mid": (34, 44, 58),
        "floor": (18, 22, 30),
        "accent": (96, 185, 245),
    },
    "farm": {
        "sky": (24, 42, 36),
        "mid": (38, 62, 42),
        "floor": (24, 30, 18),
        "accent": (132, 214, 92),
    },
    "market": {
        "sky": (42, 24, 32),
        "mid": (66, 36, 42),
        "floor": (22, 16, 22),
        "accent": (255, 128, 64),
    },
    "street": {
        "sky": (14, 17, 26),
        "mid": (24, 30, 46),
        "floor": (10, 12, 18),
        "accent": (72, 212, 224),
    },
    "street_night": {
        "sky": (9, 12, 22),
        "mid": (18, 24, 42),
        "floor": (7, 8, 14),
        "accent": (255, 76, 128),
    },
}


def collect_background_pool(repo_root: str) -> List[str]:
    found: List[str] = []
    search_dirs = [
        os.path.join(repo_root, "assets", "backgrounds"),
        os.path.join(repo_root, "assets", "bg"),
    ]
    for d in search_dirs:
        if not os.path.isdir(d):
            continue
        for root, _, files in os.walk(d):
            for fn in sorted(files):
                if fn.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                    p = os.path.join(root, fn)
                    if os.path.isfile(p) and os.path.getsize(p) > 0 and p not in found:
                        found.append(p)
    return found


def _find_matching_bg_asset(bg_pool: List[str], location: str, explicit_bg: str = "") -> str:
    if not bg_pool:
        return ""
    tokens = []
    if explicit_bg:
        tokens.append(str(explicit_bg).lower())
    loc_low = str(location or "").lower()
    if loc_low.startswith("custom_"):
        tokens.append(loc_low.replace("custom_", "", 1))
    else:
        tokens.append(loc_low)

    for tok in tokens:
        if not tok:
            continue
        for p in bg_pool:
            if tok in os.path.basename(p).lower():
                return p
    return ""


def _load_cached_bg(path: str, width: int, height: int) -> Any:
    if not HAS_PIL or not path:
        return None
    key = f"{os.path.abspath(path)}::{width}x{height}"
    if key in _BG_CACHE:
        return _BG_CACHE[key].copy()
    try:
        img = Image.open(path).convert("RGBA").resize((width, height), RESAMPLE_LANCZOS)
        if len(_BG_CACHE) > 24:
            _BG_CACHE.clear()
        _BG_CACHE[key] = img
        return img.copy()
    except Exception:
        return None


def _draw_location_props(draw: "ImageDraw.ImageDraw", width: int, height: int, location: str, theme: dict, t: float) -> None:
    horizon = int(height * 0.66)
    ink = (8, 10, 16, 220)
    accent = (*theme["accent"], 190)

    draw.rectangle([0, horizon, width, height], fill=(*theme["floor"], 255))
    draw.line([(0, horizon), (width, horizon)], fill=ink, width=4)

    loc = "street" if location == "street_night" else location
    if loc == "room":
        draw.rectangle([int(width * 0.10), int(height * 0.16), int(width * 0.30), int(height * 0.50)], outline=ink, width=4, fill=(*theme["mid"], 160))
        draw.line([(int(width * 0.20), int(height * 0.16)), (int(width * 0.20), int(height * 0.50))], fill=ink, width=3)
        draw.rectangle([int(width * 0.64), int(height * 0.54), int(width * 0.92), horizon + 20], outline=ink, width=4, fill=(*theme["mid"], 190))
    elif loc == "school":
        draw.rectangle([int(width * 0.18), int(height * 0.14), int(width * 0.82), int(height * 0.54)], outline=accent, width=4, fill=(18, 28, 26, 220))
    elif loc == "farm":
        for i in range(6):
            y = horizon + 18 + i * 26
            draw.line([(0, y), (width, y + math.sin(t + i) * 6)], fill=accent, width=2)
    elif loc == "market":
        for i in range(6):
            x0 = int(width * 0.08) + i * 72
            col = accent if i % 2 == 0 else (245, 242, 235, 190)
            draw.polygon(
                [(x0, int(height * 0.16)), (x0 + 72, int(height * 0.16)), (x0 + 88, int(height * 0.30)), (x0 - 12, int(height * 0.30))],
                fill=col,
                outline=ink,
            )
    elif loc == "street":
        for i in range(5):
            y0 = horizon + 16 + i * 38
            draw.rectangle([width // 2 - 14, y0, width // 2 + 14, y0 + 20], fill=(240, 220, 120, 210))
    elif loc == "flashback_childhood":
        draw.rectangle([28, 28, width - 28, height - 28], outline=accent, width=3)


def _draw_speed_lines(draw: "ImageDraw.ImageDraw", width: int, height: int, emotion: str, seed: int) -> None:
    cx, cy = width // 2, int(height * 0.46)
    count = 36 if emotion in ("roast", "shout", "funny") else 16
    col = (245, 76, 98, 125) if emotion in ("roast", "shout") else (225, 232, 245, 75)
    for i in range(count):
        ang = (i / count) * math.tau + (seed * 0.19)
        r_in = 240 + ((i * 37 + seed * 19) % 140)
        r_out = max(width, height)
        x0 = cx + math.cos(ang) * r_in
        y0 = cy + math.sin(ang) * r_in
        x1 = cx + math.cos(ang) * r_out
        y1 = cy + math.sin(ang) * r_out
        draw.line([(x0, y0), (x1, y1)], fill=col, width=2 if emotion != "shout" else 3)


def _draw_vignette(draw: "ImageDraw.ImageDraw", width: int, height: int) -> None:
    border = max(24, min(width, height) // 10)
    draw.rectangle([0, 0, width, border], fill=(6, 8, 14, 70))
    draw.rectangle([0, height - border, width, height], fill=(6, 8, 14, 95))


def render_background_frame(
    width: int,
    height: int,
    location: str,
    emotion: str,
    frame_idx: int,
    camera_move: str,
    bg_pool: List[str],
    explicit_bg: str = "",
    auto_bg: bool = True,
) -> Any:
    """हर फ़्रेम के लिए बैकग्राउंड + माइक्रो-कट फ़्लैश + कैमरा ज़ूम/शेक तैयार करता है।"""
    if not HAS_PIL:
        return None

    theme_key = location if location in LOCATION_THEMES else ("street_night" if "night" in str(location) else "room")
    theme = LOCATION_THEMES.get(theme_key, LOCATION_THEMES["room"])
    t = frame_idx * 0.35

    matched_asset = _find_matching_bg_asset(bg_pool, location=location, explicit_bg=explicit_bg)
    chosen_asset = matched_asset or (bg_pool[(frame_idx + len(location)) % len(bg_pool)] if (bg_pool and auto_bg and frame_idx % 3 != 0) else "")

    base_asset = _load_cached_bg(chosen_asset, width, height) if chosen_asset else None
    if base_asset is not None:
        tint_alpha = 55 if matched_asset else 115
        tint = Image.new("RGBA", (width, height), (*theme["sky"], tint_alpha))
        img = Image.alpha_composite(base_asset, tint)
    else:
        img = Image.new("RGBA", (width, height), (*theme["sky"], 255))

    draw = ImageDraw.Draw(img, "RGBA")

    if not matched_asset:
        _draw_location_props(draw, width, height, theme_key, theme, t)
    _draw_speed_lines(draw, width, height, emotion, frame_idx)
    _draw_vignette(draw, width, height)

    if emotion in ("shout", "roast") and (frame_idx % 9 == 0):
        flash = Image.new("RGBA", (width, height), (*theme["accent"], 58))
        img = Image.alpha_composite(img, flash)

    zoom = 1.0
    if camera_move == "punch_zoom_shake":
        zoom = 1.06 + 0.05 * abs(math.sin(t * 1.8))
    elif camera_move == "slow_push_in":
        zoom = 1.02 + min(0.08, (frame_idx % 24) * 0.003)
    else:
        zoom = 1.03

    shake_x = int(math.sin(t * 4.5) * (10 if camera_move == "punch_zoom_shake" else 3))
    shake_y = int(math.cos(t * 3.8) * (8 if camera_move == "punch_zoom_shake" else 2))

    crop_w = int(width / zoom)
    crop_h = int(height / zoom)
    left = max(0, min(width - crop_w, (width - crop_w) // 2 + shake_x))
    top = max(0, min(height - crop_h, (height - crop_h) // 2 + shake_y))
    img = img.crop((left, top, left + crop_w, top + crop_h)).resize((width, height), RESAMPLE_BICUBIC)

    if theme_key == "flashback_childhood":
        img = img.filter(ImageFilter.SMOOTH)

    return img
