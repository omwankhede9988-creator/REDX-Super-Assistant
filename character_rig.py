import math
import os
from typing import Any, Dict, Optional, Tuple

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps
    HAS_PIL = True
except Exception:
    Image = None
    ImageChops = None
    ImageDraw = None
    ImageFilter = None
    ImageOps = None
    HAS_PIL = False

_CHAR_CACHE: Dict[str, Any] = {}


def _find_repo_root() -> str:
    here = os.path.abspath(os.path.dirname(__file__))
    candidates = [
        here,
        os.getcwd(),
        "/github/workspace",
    ]
    for root in candidates:
        if os.path.isfile(os.path.join(root, "assets", "characters", "redx_main.png")):
            return root
    return here


def _remove_near_white_bg(rgba: Any, threshold: int = 244) -> Any:
    if not HAS_PIL or ImageChops is None:
        return rgba
    rgb = rgba.convert("RGB")
    alpha = rgba.split()[3]
    bg = Image.new("RGB", rgb.size, (255, 255, 255))
    diff = ImageChops.difference(rgb, bg)
    diff_gray = diff.convert("L")
    cutoff = max(1, 255 - int(threshold))
    mask = diff_gray.point(lambda p: 0 if p < cutoff else min(255, int((p - cutoff) * 14)), mode="L")
    mask = mask.filter(ImageFilter.GaussianBlur(radius=0.8))
    combined_alpha = ImageChops.darker(alpha, mask)
    out = rgba.copy()
    out.putalpha(combined_alpha)
    return out


def _load_locked_character_image(character_path: Optional[str] = None, is_lead: bool = True) -> Any:
    if not HAS_PIL:
        return None

    root = _find_repo_root()
    candidates = []
    if character_path:
        p = str(character_path).strip()
        candidates.append(p if os.path.isabs(p) else os.path.join(root, p))
    if is_lead:
        candidates.append(os.path.join(root, "assets", "characters", "redx_main.png"))

    resolved = ""
    for cand in candidates:
        if cand and os.path.isfile(cand):
            resolved = os.path.abspath(cand)
            break

    if not resolved:
        return None

    try:
        mtime = int(os.path.getmtime(resolved))
    except Exception:
        mtime = 0
    cache_key = f"char_rgba::{resolved}::{mtime}"
    if cache_key in _CHAR_CACHE:
        return _CHAR_CACHE[cache_key]

    try:
        img = Image.open(resolved).convert("RGBA")
        img = _remove_near_white_bg(img, threshold=244)

        w, h = img.size
        max_side = 1200
        if max(w, h) > max_side:
            ratio = max_side / float(max(w, h))
            img = img.resize(
                (max(1, int(w * ratio)), max(1, int(h * ratio))),
                Image.Resampling.LANCZOS,
            )

        _CHAR_CACHE[cache_key] = img
        return img
    except Exception:
        return None


def _apply_sketch_and_rim(img: Any, frame_idx: int, emotion: str, is_lead: bool) -> Any:
    if not HAS_PIL or img is None:
        return img

    try:
        rgba = img.convert("RGBA")
        alpha = rgba.split()[3]
        w, h = rgba.size

        gray = ImageOps.grayscale(rgba)
        edges = ImageOps.autocontrast(gray.filter(ImageFilter.FIND_EDGES))
        edge_mask = edges.point(lambda p: 255 if p > 95 else 0, mode="L")
        edge_mask = ImageChops.darker(edge_mask, alpha)

        boil_dx = (frame_idx % 3) - 1
        boil_dy = ((frame_idx // 2) % 3) - 1
        if boil_dx or boil_dy:
            edge_mask = ImageChops.offset(edge_mask, boil_dx, boil_dy)

        ink_alpha = 115 if is_lead else 78
        ink_layer = Image.new("RGBA", (w, h), (16, 16, 22, 0))
        ink_layer.putalpha(edge_mask.point(lambda p: ink_alpha if p > 0 else 0, mode="L"))
        out = Image.alpha_composite(rgba, ink_layer)

        emo = str(emotion or "neutral").lower()
        if emo in ("roast", "shout"):
            rim_color = (255, 92, 112, 55)
        elif emo in ("emotional", "whisper"):
            rim_color = (120, 175, 255, 48)
        elif emo == "funny":
            rim_color = (255, 215, 110, 48)
        else:
            rim_color = (230, 240, 255, 36)

        rim_shift = ImageChops.offset(alpha, -3, -2)
        rim_mask = ImageChops.subtract(rim_shift, alpha)
        rim_layer = Image.new("RGBA", (w, h), rim_color)
        rim_layer.putalpha(rim_mask.point(lambda p: int(p * 0.35), mode="L"))
        out = Image.alpha_composite(out, rim_layer)

        if frame_idx % 3 == 0:
            out = out.filter(ImageFilter.SMOOTH_MORE)
        return out
    except Exception:
        return img


def _npc_palette(speaker: str, is_lead: bool) -> Tuple[Tuple[int, int, int, int], Tuple[int, int, int, int]]:
    if is_lead:
        return (235, 62, 86, 240), (28, 26, 34, 255)
    seed = sum(ord(ch) for ch in str(speaker or "NPC"))
    shirts = [
        (64, 178, 166, 240),
        (76, 132, 224, 240),
        (214, 142, 54, 240),
        (148, 92, 204, 240),
    ]
    hairs = [
        (34, 30, 42, 255),
        (78, 48, 36, 255),
        (24, 24, 28, 255),
        (96, 68, 46, 255),
    ]
    return shirts[seed % len(shirts)], hairs[(seed // 3) % len(hairs)]


def draw_character_rig_layer(
    img: Any,
    frame_idx: int,
    emotion: str = "neutral",
    hair_motion: str = "soft_breeze",
    is_lead: bool = True,
    speaker: str = "REDX",
    anchor: Tuple[int, int] = (640, 400),
    scale: float = 1.0,
    character_path: Optional[str] = None,
) -> Any:
    if not HAS_PIL or img is None:
        return img

    base = img.convert("RGBA")
    w, h = base.size
    cx, cy = anchor

    emo = str(emotion or "neutral").strip().lower()
    hair_mode = str(hair_motion or "soft_breeze").strip().lower()
    phase = float(frame_idx) * 0.35

    # टाइप-सिंक एंट्री पॉप-इन (शुरुआती 5 फ्रेम में हल्का स्नैप)
    pop_in = 1.0
    if frame_idx < 5:
        pop_in = 0.88 + 0.03 * frame_idx

    bob_amp = 11 if emo in ("shout", "roast", "funny") else 5
    tilt_amp = 3.2 if emo in ("emotional", "whisper") else 5.5

    bob_y = int(math.sin(phase) * bob_amp)
    wind_mul = 1.45 if hair_mode == "wild_wind" else 1.0
    tilt_deg = math.sin(phase * 0.7) * tilt_amp * wind_mul
    pulse = (1.0 + (0.035 * math.sin(phase * 1.3))) * pop_in

    shake_x = 0
    shake_y = 0
    if emo in ("roast", "shout"):
        shake_x = int(math.sin(frame_idx * 2.7) * 9)
        shake_y = int(math.cos(frame_idx * 3.1) * 5)
    elif emo == "funny":
        shake_x = int(math.sin(frame_idx * 1.9) * 5)

    locked_char = _load_locked_character_image(character_path=character_path, is_lead=is_lead)

    if locked_char is not None:
        safe_scale = max(0.55, min(1.35, float(scale)))
        target_h = max(60, int(h * 0.68 * safe_scale * pulse))
        lw, lh = locked_char.size
        target_w = max(40, int(lw * (target_h / float(max(1, lh)))))

        char_img = locked_char.resize((target_w, target_h), Image.Resampling.LANCZOS)
        char_img = _apply_sketch_and_rim(char_img, frame_idx=frame_idx, emotion=emo, is_lead=is_lead)
        char_img = char_img.rotate(
            tilt_deg,
            resample=Image.Resampling.BICUBIC,
            expand=True,
        )

        px = cx + shake_x - (char_img.width // 2)
        py = int(h * 0.82) + bob_y + shake_y - char_img.height
        base.alpha_composite(char_img, (px, py))
        return base

    draw = ImageDraw.Draw(base, "RGBA")
    accent, hair_color = _npc_palette(speaker, is_lead=is_lead)
    outline = (18, 18, 24, 255)

    shadow_w = int(130 * scale * pop_in)
    draw.ellipse(
        [cx - shadow_w, int(h * 0.82) - 10, cx + shadow_w, int(h * 0.82) + 18],
        fill=(10, 12, 18, 110),
    )

    body_w = int(176 * scale * pop_in)
    body_h = int(215 * scale * pop_in)
    bx = cx + shake_x - (body_w // 2)
    by = cy + bob_y + shake_y
    draw.rounded_rectangle([bx, by, bx + body_w, by + body_h], radius=32, fill=accent, outline=outline, width=4)

    draw.polygon(
        [(cx + shake_x - 28, by), (cx + shake_x + 28, by), (cx + shake_x, by + 58)],
        fill=(242, 236, 226, 235),
    )

    head_r = int(58 * scale * pop_in)
    hx = cx + shake_x
    hy = by - head_r + 12
    draw.ellipse(
        [hx - head_r, hy - head_r, hx + head_r, hy + head_r],
        fill=(235, 190, 162, 255),
        outline=outline,
        width=4,
    )

    hair_shift = int(math.sin(phase * 0.8) * (8 if hair_mode == "wild_wind" else 3))
    draw.pieslice(
        [hx - head_r - 4 + hair_shift, hy - head_r - 12, hx + head_r + 4 + hair_shift, hy + 18],
        start=185,
        end=355,
        fill=hair_color,
        outline=outline,
        width=3,
    )

    brow_tilt = 8 if emo in ("roast", "shout", "serious") else -5 if emo == "emotional" else 0
    draw.line([hx - 30, hy - 18 - brow_tilt, hx - 8, hy - 18 + brow_tilt], fill=outline, width=4)
    draw.line([hx + 8, hy - 18 + brow_tilt, hx + 30, hy - 18 - brow_tilt], fill=outline, width=4)

    if frame_idx % 24 == 0:
        draw.line([hx - 26, hy - 4, hx - 8, hy - 4], fill=outline, width=3)
        draw.line([hx + 8, hy - 4, hx + 26, hy - 4], fill=outline, width=3)
    else:
        draw.ellipse([hx - 24, hy - 12, hx - 10, hy + 4], fill=outline)
        draw.ellipse([hx + 10, hy - 12, hx + 24, hy + 4], fill=outline)
        draw.ellipse([hx - 21, hy - 10, hx - 17, hy - 6], fill=(255, 255, 255, 240))
        draw.ellipse([hx + 13, hy - 10, hx + 17, hy - 6], fill=(255, 255, 255, 240))

    mouth_h = 6 + int(abs(math.sin(frame_idx * 0.9)) * (17 if emo in ("shout", "roast") else 9))
    draw.rounded_rectangle(
        [hx - 16, hy + 18, hx + 16, hy + 18 + mouth_h],
        radius=max(3, mouth_h // 2),
        fill=(125, 32, 44, 255),
        outline=outline,
        width=2,
    )
    return base
