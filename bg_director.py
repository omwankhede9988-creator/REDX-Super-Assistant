import math
import os
import re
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
MISSING_BG_KEYS: List[str] = []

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
    if not repo_root:
        return found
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


def _normalize_token(val: str) -> str:
    return re.sub(r"[^a-z0-9_\u0900-\u097f]+", "_", str(val or "").strip().lower()).strip("_")


def _find_matching_bg_asset(bg_pool: List[str], location: str, explicit_bg: str = "") -> str:
    if not bg_pool:
        return ""
    tokens: List[str] = []
    if explicit_bg:
        tokens.append(_normalize_token(explicit_bg))
    loc_low = _normalize_token(location)
    if loc_low.startswith("custom_"):
        tokens.append(loc_low.replace("custom_", "", 1))
    else:
        tokens.append(loc_low)

    for tok in tokens:
        if not tok:
            continue
        for p in bg_pool:
            base = _normalize_token(os.path.splitext(os.path.basename(p))[0])
            if tok == base or tok in base:
                return p
    return ""


def _load_cached_bg(path: str, width: int, height: int) -> Optional["Image.Image"]:
    if not HAS_PIL or not path:
        return None
    key = f"{os.path.abspath(path)}::{width}x{height}"
    if key in _BG_CACHE:
        return _BG_CACHE[key].copy()
    try:
        with Image.open(path) as src_img:
            img = src_img.convert("RGBA").resize((width, height), RESAMPLE_LANCZOS)
        if len(_BG_CACHE) >= 8:
            _BG_CACHE.clear()
        _BG_CACHE[key] = img
        return img.copy()
    except Exception:
        return None


def _draw_vertical_gradient(img: "Image.Image", top_rgb: tuple, mid_rgb: tuple, horizon_y: int) -> None:
    if not HAS_PIL:
        return
    w, _ = img.size
    h = max(1, min(horizon_y, img.height))
    grad = Image.new("RGBA", (1, h), (0, 0, 0, 255))
    px = grad.load()
    for y in range(h):
        ratio = y / max(1, h - 1)
        r = int(top_rgb[0] + (mid_rgb[0] - top_rgb[0]) * ratio)
        g = int(top_rgb[1] + (mid_rgb[1] - top_rgb[1]) * ratio)
        b = int(top_rgb[2] + (mid_rgb[2] - top_rgb[2]) * ratio)
        px[0, y] = (r, g, b, 255)
    img.paste(grad.resize((w, h), RESAMPLE_BICUBIC), (0, 0))


def _draw_location_props(draw: "ImageDraw.ImageDraw", width: int, height: int, location: str, theme: dict, t: float) -> None:
    horizon = int(height * 0.68)
    ink = (8, 10, 16, 220)
    accent = (*theme["accent"], 190)
    lw = max(3, int(min(width, height) * 0.0035))

    draw.rectangle([0, horizon, width, height], fill=(*theme["floor"], 255))
    draw.line([(0, horizon), (width, horizon)], fill=ink, width=lw)

    glow_r = int(min(width, height) * 0.34)
    cx, cy = width // 2, int(height * 0.48)
    draw.ellipse([cx - glow_r, cy - glow_r, cx + glow_r, cy + glow_r], fill=(*theme["accent"], 36))

    is_night = (location == "street_night")
    loc = "street" if is_night else location
    if loc == "room":
        draw.rectangle(
            [int(width * 0.10), int(height * 0.16), int(width * 0.30), int(height * 0.50)],
            outline=ink, width=lw, fill=(*theme["mid"], 160),
        )
        draw.line([(int(width * 0.20), int(height * 0.16)), (int(width * 0.20), int(height * 0.50))], fill=ink, width=max(2, lw - 1))
        draw.rectangle(
            [int(width * 0.64), int(height * 0.54), int(width * 0.92), horizon + int(height * 0.02)],
            outline=ink, width=lw, fill=(*theme["mid"], 190),
        )
    elif loc == "school":
        draw.rectangle(
            [int(width * 0.18), int(height * 0.14), int(width * 0.82), int(height * 0.54)],
            outline=accent, width=lw, fill=(18, 28, 26, 220),
        )
    elif loc == "farm":
        step_y = max(18, int(height * 0.024))
        for i in range(6):
            y = horizon + step_y + i * step_y
            draw.line([(0, y), (width, y + math.sin(t + i) * (height * 0.006))], fill=accent, width=max(2, lw - 1))
    elif loc == "market":
        stall_w = max(56, int(width * 0.075))
        overhang = max(12, int(width * 0.012))
        for i in range(7):
            x0 = int(width * 0.06) + i * stall_w
            col = accent if i % 2 == 0 else (245, 242, 235, 190)
            draw.polygon(
                [
                    (x0, int(height * 0.16)),
                    (x0 + stall_w, int(height * 0.16)),
                    (x0 + stall_w + overhang, int(height * 0.30)),
                    (x0 - overhang, int(height * 0.30)),
                ],
                fill=col,
                outline=ink,
            )
    elif loc == "street":
        dash_w = max(14, int(width * 0.014))
        dash_h = max(18, int(height * 0.022))
        step_y = max(36, int(height * 0.042))
        for i in range(6):
            y0 = horizon + int(height * 0.018) + i * step_y
            draw.rectangle([width // 2 - dash_w // 2, y0, width // 2 + dash_w // 2, y0 + dash_h], fill=(240, 220, 120, 210))
        if is_night:
            lamp_r = max(12, int(min(width, height) * 0.018))
            for lx_frac in (0.18, 0.82):
                lx = int(width * lx_frac)
                ly = int(height * 0.36)
                draw.ellipse([lx - lamp_r, ly - lamp_r, lx + lamp_r, ly + lamp_r], fill=(*theme["accent"], 170))
    elif loc == "flashback_childhood":
        pad = max(24, int(min(width, height) * 0.025))
        draw.rectangle([pad, pad, width - pad, height - pad], outline=accent, width=max(2, lw - 1))


def _draw_speed_lines(draw: "ImageDraw.ImageDraw", width: int, height: int, emotion: str, seed: int) -> None:
    cx, cy = width // 2, int(height * 0.46)
    count = 28 if emotion in ("roast", "shout", "funny") else 10
    col = (245, 76, 98, 105) if emotion in ("roast", "shout") else (225, 232, 245, 48)
    base_r = int(min(width, height) * 0.25)
    jitter_r = max(40, int(min(width, height) * 0.12))
    r_out = max(width, height)
    lw = max(2, int(min(width, height) * 0.0022))
    for i in range(count):
        ang = (i / count) * math.tau + (seed * 0.19)
        r_in = base_r + ((i * 37 + seed * 19) % jitter_r)
        x0 = cx + math.cos(ang) * r_in
        y0 = cy + math.sin(ang) * r_in
        x1 = cx + math.cos(ang) * r_out
        y1 = cy + math.sin(ang) * r_out
        draw.line([(x0, y0), (x1, y1)], fill=col, width=lw if emotion != "shout" else lw + 1)


def _draw_vignette(draw: "ImageDraw.ImageDraw", width: int, height: int) -> None:
    border = max(18, min(width, height) // 14)
    draw.rectangle([0, 0, width, border], fill=(6, 8, 14, 55))
    draw.rectangle([0, height - border, width, height], fill=(6, 8, 14, 70))


def _apply_camera_move(img: "Image.Image", frame_idx: int, camera_move: str) -> "Image.Image":
    w, h = img.size
    move = str(camera_move or "handheld_drift")
    if move == "punch_zoom_shake":
        zoom = 1.04 + (0.025 if frame_idx % 2 == 0 else 0.0)
        dx = int(math.sin(frame_idx * 2.4) * max(4, w * 0.008))
        dy = int(math.cos(frame_idx * 3.1) * max(3, h * 0.006))
    elif move == "slow_push_in":
        zoom = 1.0 + min(0.08, (frame_idx % 40) * 0.002)
        dx = 0
        dy = -int(min(18, (frame_idx % 40) * 0.4))
    else:
        zoom = 1.015
        dx = int(math.sin(frame_idx * 0.25) * max(3, w * 0.005))
        dy = int(math.cos(frame_idx * 0.18) * max(2, h * 0.004))

    zw, zh = max(w, int(w * zoom)), max(h, int(h * zoom))
    scaled = img.resize((zw, zh), RESAMPLE_BICUBIC)
    left = max(0, min(zw - w, (zw - w) // 2 + dx))
    top = max(0, min(zh - h, (zh - h) // 2 + dy))
    return scaled.crop((left, top, left + w, top + h))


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
    """हर फ़्रेम के लिए बैकग्राउंड + कैमरा मूव + माइक्रो-कट फ़्लैश तैयार करता है।"""
    if not HAS_PIL:
        return None

    width = max(64, int(width or 1280))
    height = max(64, int(height or 720))
    f_idx = max(0, int(frame_idx or 0))
    loc_clean = _normalize_token(location) or "room"
    theme_key = loc_clean if loc_clean in LOCATION_THEMES else ("street_night" if "night" in loc_clean else "room")
    theme = LOCATION_THEMES.get(theme_key, LOCATION_THEMES["room"])
    t = f_idx * 0.35

    matched_asset = _find_matching_bg_asset(bg_pool, location=loc_clean, explicit_bg=explicit_bg)
    if not matched_asset and theme_key not in MISSING_BG_KEYS:
        MISSING_BG_KEYS.append(theme_key)

    chosen_asset = matched_asset or (bg_pool[sum(ord(c) for c in loc_clean) % len(bg_pool)] if (bg_pool and auto_bg) else "")

    base_asset = _load_cached_bg(chosen_asset, width, height) if chosen_asset else None
    if base_asset is not None:
        tint_alpha = 45 if matched_asset else 95
        tint = Image.new("RGBA", (width, height), (*theme["sky"], tint_alpha))
        img = Image.alpha_composite(base_asset, tint)
    else:
        img = Image.new("RGBA", (width, height), (*theme["sky"], 255))
        _draw_vertical_gradient(img, theme["sky"], theme["mid"], int(height * 0.68))

    draw = ImageDraw.Draw(img, "RGBA")

    if not matched_asset:
        _draw_location_props(draw, width, height, theme_key, theme, t)
    _draw_speed_lines(draw, width, height, emotion, f_idx)
    _draw_vignette(draw, width, height)

    if emotion in ("shout", "roast") and (f_idx % 9 == 0):
        flash = Image.new("RGBA", (width, height), (*theme["accent"], 52))
        img = Image.alpha_composite(img, flash)

    if theme_key == "flashback_childhood" and ImageFilter is not None:
        img = img.filter(ImageFilter.SMOOTH)

    return _apply_camera_move(img, f_idx, camera_move)
