import math
import os
from collections import deque
from typing import Any, Dict, Optional, Tuple

try:
    from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps
    HAS_PIL = True
except Exception:
    Image = None
    ImageChops = None
    ImageDraw = None
    ImageEnhance = None
    ImageFilter = None
    ImageOps = None
    HAS_PIL = False

_CHAR_CACHE: Dict[str, Any] = {}
_MAX_CACHE_ITEMS = 12


def _find_repo_root() -> str:
    here = os.path.abspath(os.path.dirname(__file__))
    candidates = [
        here,
        os.getcwd(),
        "/github/workspace",
    ]
    for root in candidates:
        char_dir = os.path.join(root, "assets", "characters")
        if os.path.isfile(os.path.join(char_dir, "redx_main.png")) or os.path.isdir(char_dir):
            return root
    return here


def _flood_remove_outer_bg(rgba: Any, tol: int = 28) -> Any:
    """Remove solid/light background connected to the outer edges without punching holes inside."""
    if not HAS_PIL or ImageFilter is None or ImageChops is None or ImageOps is None:
        return rgba
    try:
        rgba = rgba.convert("RGBA")
        w, h = rgba.size
        if w < 8 or h < 8:
            return rgba

        scale = min(1.0, 320.0 / max(w, h))
        sw = max(8, int(w * scale))
        sh = max(8, int(h * scale))
        small = rgba.resize((sw, sh), Image.Resampling.BILINEAR)
        px = small.load()
        alpha_s = small.split()[3]
        a_px = alpha_s.load()

        border_vals = []
        for x in range(sw):
            for y in (0, sh - 1):
                if a_px[x, y] > 20:
                    r, g, b, _ = px[x, y]
                    border_vals.append((r, g, b))
        for y in range(sh):
            for x in (0, sw - 1):
                if a_px[x, y] > 20:
                    r, g, b, _ = px[x, y]
                    border_vals.append((r, g, b))

        if not border_vals:
            return rgba

        bright_count = sum(1 for r, g, b in border_vals if min(r, g, b) >= 210)
        if bright_count / float(len(border_vals)) < 0.55:
            return rgba

        bg_r = sorted(c[0] for c in border_vals)[len(border_vals) // 2]
        bg_g = sorted(c[1] for c in border_vals)[len(border_vals) // 2]
        bg_b = sorted(c[2] for c in border_vals)[len(border_vals) // 2]

        visited = bytearray(sw * sh)
        bg_mask = Image.new("L", (sw, sh), 0)
        m_px = bg_mask.load()
        q = deque()

        def _matches(x: int, y: int) -> bool:
            r, g, b, a = px[x, y]
            if a < 15:
                return True
            return (abs(r - bg_r) + abs(g - bg_g) + abs(b - bg_b)) <= (tol * 3)

        for x in range(sw):
            for y in (0, sh - 1):
                idx = y * sw + x
                if not visited[idx] and _matches(x, y):
                    visited[idx] = 1
                    q.append((x, y))
        for y in range(sh):
            for x in (0, sw - 1):
                idx = y * sw + x
                if not visited[idx] and _matches(x, y):
                    visited[idx] = 1
                    q.append((x, y))

        while q:
            x, y = q.popleft()
            m_px[x, y] = 255
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < sw and 0 <= ny < sh:
                    nidx = ny * sw + nx
                    if not visited[nidx] and _matches(nx, ny):
                        visited[nidx] = 1
                        q.append((nx, ny))

        bg_mask_full = bg_mask.resize((w, h), Image.Resampling.BILINEAR)
        bg_mask_full = bg_mask_full.filter(ImageFilter.GaussianBlur(radius=1.6))
        inv_bg = ImageOps.invert(bg_mask_full)

        orig_alpha = rgba.split()[3]
        new_alpha = ImageChops.darker(orig_alpha, inv_bg)
        out = rgba.copy()
        out.putalpha(new_alpha)
        return out
    except Exception:
        return rgba


def _find_character_file(
    root: str,
    character_path: Optional[str],
    is_lead: bool,
    emotion: str = "neutral",
) -> str:
    char_dir = os.path.join(root, "assets", "characters")
    emo = str(emotion or "neutral").strip().lower()
    candidates = []

    if character_path:
        p = str(character_path).strip()
        candidates.append(p if os.path.isabs(p) else os.path.join(root, p))

    if is_lead:
        candidates.extend([
            os.path.join(char_dir, f"redx_{emo}.png"),
            os.path.join(char_dir, "redx_main.png"),
            os.path.join(char_dir, "redx.png"),
            os.path.join(char_dir, "lead.png"),
        ])

    for cand in candidates:
        if cand and os.path.isfile(cand) and os.path.getsize(cand) > 0:
            return os.path.abspath(cand)

    if not is_lead:
        return ""

    if os.path.isdir(char_dir):
        for fn in sorted(os.listdir(char_dir)):
            if fn.lower().endswith((".png", ".webp", ".jpg", ".jpeg")):
                p = os.path.join(char_dir, fn)
                if os.path.getsize(p) > 0:
                    return os.path.abspath(p)
    return ""


def _load_locked_character_image(
    character_path: Optional[str] = None,
    is_lead: bool = True,
    emotion: str = "neutral",
) -> Any:
    if not HAS_PIL:
        return None

    root = _find_repo_root()
    resolved = _find_character_file(root, character_path=character_path, is_lead=is_lead, emotion=emotion)
    if not resolved:
        return None

    try:
        mtime = int(os.path.getmtime(resolved))
    except Exception:
        mtime = 0
    cache_key = f"char_rgba_v3::{resolved}::{mtime}"
    if cache_key in _CHAR_CACHE:
        return _CHAR_CACHE[cache_key]

    try:
        with Image.open(resolved) as src:
            img = src.convert("RGBA")
        img = _flood_remove_outer_bg(img, tol=30)

        w, h = img.size
        max_side = 1200
        if max(w, h) > max_side:
            ratio = max_side / float(max(w, h))
            img = img.resize(
                (max(1, int(w * ratio)), max(1, int(h * ratio))),
                Image.Resampling.LANCZOS,
            )

        if len(_CHAR_CACHE) >= _MAX_CACHE_ITEMS:
            _CHAR_CACHE.clear()
        _CHAR_CACHE[cache_key] = img
        return img
    except Exception:
        return None


def _apply_emotion_grade(rgba: Any, emotion: str) -> Any:
    if not HAS_PIL or rgba is None or ImageEnhance is None:
        return rgba
    emo = str(emotion or "neutral").lower()
    try:
        if emo in ("roast", "shout"):
            out = ImageEnhance.Contrast(rgba).enhance(1.14)
            out = ImageEnhance.Color(out).enhance(1.12)
            return out
        if emo == "emotional":
            out = ImageEnhance.Brightness(rgba).enhance(0.94)
            out = ImageEnhance.Color(out).enhance(0.86)
            return out
        if emo == "funny":
            return ImageEnhance.Color(rgba).enhance(1.15)
        return rgba
    except Exception:
        return rgba


def _apply_sketch_and_rim(img: Any, frame_idx: int, emotion: str, is_lead: bool) -> Any:
    if not HAS_PIL or img is None:
        return img

    try:
        rgba = _apply_emotion_grade(img.convert("RGBA"), emotion)
        alpha = rgba.split()[3].convert("L")
        w, h = rgba.size

        if ImageOps is not None and ImageFilter is not None and ImageChops is not None:
            gray = ImageOps.grayscale(rgba)
            edges = ImageOps.autocontrast(gray.filter(ImageFilter.FIND_EDGES))
            edge_mask = edges.point(lambda p: 255 if p > 95 else 0, mode="L")
            edge_mask = ImageChops.darker(edge_mask, alpha)

            boil_dx = (frame_idx % 3) - 1
            boil_dy = ((frame_idx // 2) % 3) - 1
            if boil_dx or boil_dy:
                edge_mask = ImageChops.offset(edge_mask, boil_dx, boil_dy)

            ink_alpha = 96 if is_lead else 76
            ink_layer = Image.new("RGBA", (w, h), (16, 16, 22, 0))
            ink_layer.putalpha(edge_mask.point(lambda p: ink_alpha if p > 0 else 0, mode="L"))
            out = Image.alpha_composite(rgba, ink_layer)

            emo = str(emotion or "neutral").lower()
            if emo in ("roast", "shout"):
                rim_color = (255, 82, 108, 64)
            elif emo in ("emotional", "whisper"):
                rim_color = (120, 175, 255, 52)
            elif emo == "funny":
                rim_color = (255, 215, 110, 52)
            else:
                rim_color = (230, 240, 255, 38)

            rim_shift = ImageChops.offset(alpha, -3, -2)
            rim_mask = ImageChops.subtract(rim_shift, alpha).point(lambda p: min(255, p), mode="L")
            rim_layer = Image.new("RGBA", (w, h), rim_color)
            rim_layer.putalpha(rim_mask.point(lambda p: int(p * 0.35), mode="L"))
            out = Image.alpha_composite(out, rim_layer)
            return out
        return rgba
    except Exception:
        return img


def _npc_palette(speaker: str, is_lead: bool) -> Tuple[Tuple[int, int, int, int], Tuple[int, int, int, int]]:
    if is_lead:
        return (235, 62, 86, 245), (28, 26, 34, 255)
    seed = sum(ord(ch) for ch in str(speaker or "NPC"))
    shirts = [
        (64, 178, 166, 245),
        (76, 132, 224, 245),
        (214, 142, 54, 245),
        (148, 92, 204, 245),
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
    f_idx = int(frame_idx or 0)
    cx, cy = int(anchor[0]), int(anchor[1])

    emo = str(emotion or "neutral").strip().lower()
    hair_mode = str(hair_motion or "soft_breeze").strip().lower()
    phase = float(f_idx) * 0.35

    pop_in = 1.0
    if f_idx < 5:
        pop_in = 0.88 + 0.03 * f_idx

    s = max(0.65, min(3.4, float(scale or 1.0)))
    ui_s = max(1.0, s / 2.2) if h >= 1400 else max(0.7, s)

    bob_amp = int((10 if emo in ("shout", "roast", "funny") else 5) * ui_s)
    tilt_amp = 2.6 if emo in ("emotional", "whisper") else 4.2

    bob_y = int(math.sin(phase) * bob_amp)
    wind_mul = 1.35 if hair_mode == "wild_wind" else 1.0
    tilt_deg = math.sin(phase * 0.7) * tilt_amp * wind_mul
    pulse = (1.0 + (0.03 * math.sin(phase * 1.3))) * pop_in

    shake_x = int(math.sin(f_idx * 2.7) * 8 * ui_s) if emo in ("roast", "shout") else int(math.sin(f_idx * 1.9) * 4 * ui_s) if emo == "funny" else 0
    shake_y = int(math.cos(f_idx * 3.1) * 4 * ui_s) if emo in ("roast", "shout") else 0

    locked_char = _load_locked_character_image(character_path=character_path, is_lead=is_lead, emotion=emo)

    if locked_char is not None:
        safe_scale = max(0.65, min(1.25, float(scale or 1.0)))
        floor_y = int(h * 0.82)
        top_margin = max(14, int(h * 0.06))
        max_safe_h = max(80, floor_y - top_margin)

        desired_h = max(80, int(h * 0.62 * safe_scale * pulse))
        target_h = min(desired_h, max_safe_h)
        lw, lh = locked_char.size
        target_w = max(48, int(lw * (target_h / float(max(1, lh)))))

        char_img = locked_char.resize((target_w, target_h), Image.Resampling.LANCZOS)
        char_img = _apply_sketch_and_rim(char_img, frame_idx=f_idx, emotion=emo, is_lead=is_lead)
        char_img = char_img.rotate(
            tilt_deg,
            resample=Image.Resampling.BICUBIC,
            expand=True,
        ).convert("RGBA")

        px = max(0, min(w - char_img.width, cx + shake_x - (char_img.width // 2)))
        py = max(top_margin, min(floor_y - char_img.height, floor_y - char_img.height + min(0, bob_y) + shake_y))

        canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        shadow_draw = ImageDraw.Draw(canvas, "RGBA")
        shadow_w = max(48, int(target_w * 0.34))
        shadow_draw.ellipse(
            [cx + shake_x - shadow_w, floor_y - 10, cx + shake_x + shadow_w, floor_y + 22],
            fill=(8, 10, 16, 130),
        )
        canvas.alpha_composite(char_img, (px, py))
        return Image.alpha_composite(base, canvas)

    draw = ImageDraw.Draw(base, "RGBA")
    accent, hair_color = _npc_palette(speaker, is_lead=is_lead)
    outline = (18, 18, 24, 255)
    lw_line = max(4, int(5 * ui_s))

    floor_y = int(h * 0.82)
    shadow_w = int(150 * ui_s * pop_in)
    draw.ellipse(
        [cx - shadow_w, floor_y - int(12 * ui_s), cx + shadow_w, floor_y + int(22 * ui_s)],
        fill=(10, 12, 18, 120),
    )

    body_w = int(210 * ui_s * pop_in)
    body_h = int(240 * ui_s * pop_in)
    bx = cx + shake_x - (body_w // 2)
    by = min(floor_y - body_h, cy + bob_y + shake_y)
    draw.rounded_rectangle([bx, by, bx + body_w, by + body_h], radius=int(36 * ui_s), fill=accent, outline=outline, width=lw_line)

    collar_w = int(32 * ui_s)
    draw.polygon(
        [(cx + shake_x - collar_w, by), (cx + shake_x + collar_w, by), (cx + shake_x, by + int(66 * ui_s))],
        fill=(242, 236, 226, 240),
    )

    head_r = int(68 * ui_s * pop_in)
    hx = cx + shake_x
    hy = max(int(h * 0.14), by - head_r + int(14 * ui_s))
    draw.ellipse(
        [hx - head_r, hy - head_r, hx + head_r, hy + head_r],
        fill=(235, 190, 162, 255),
        outline=outline,
        width=lw_line,
    )

    hair_shift = int(math.sin(phase * 0.8) * (10 if hair_mode == "wild_wind" else 4) * ui_s)
    draw.pieslice(
        [hx - head_r - int(5 * ui_s) + hair_shift, hy - head_r - int(14 * ui_s), hx + head_r + int(5 * ui_s) + hair_shift, hy + int(20 * ui_s)],
        start=185,
        end=355,
        fill=hair_color,
        outline=outline,
        width=max(3, lw_line - 1),
    )

    brow_tilt = int((9 if emo in ("roast", "shout", "serious") else -5 if emo == "emotional" else 0) * ui_s)
    draw.line([hx - int(36 * ui_s), hy - int(20 * ui_s) - brow_tilt, hx - int(10 * ui_s), hy - int(20 * ui_s) + brow_tilt], fill=outline, width=lw_line)
    draw.line([hx + int(10 * ui_s), hy - int(20 * ui_s) + brow_tilt, hx + int(36 * ui_s), hy - int(20 * ui_s) - brow_tilt], fill=outline, width=lw_line)

    if f_idx % 24 == 0:
        draw.line([hx - int(32 * ui_s), hy - int(4 * ui_s), hx - int(10 * ui_s), hy - int(4 * ui_s)], fill=outline, width=max(3, lw_line - 1))
        draw.line([hx + int(10 * ui_s), hy - int(4 * ui_s), hx + int(32 * ui_s), hy - int(4 * ui_s)], fill=outline, width=max(3, lw_line - 1))
    else:
        er = int(9 * ui_s)
        draw.ellipse([hx - int(28 * ui_s) - er, hy - int(4 * ui_s) - er, hx - int(28 * ui_s) + er, hy - int(4 * ui_s) + er], fill=outline)
        draw.ellipse([hx + int(28 * ui_s) - er, hy - int(4 * ui_s) - er, hx + int(28 * ui_s) + er, hy - int(4 * ui_s) + er], fill=outline)
        hr = max(2, int(3.5 * ui_s))
        draw.ellipse([hx - int(31 * ui_s) - hr, hy - int(7 * ui_s) - hr, hx - int(31 * ui_s) + hr, hy - int(7 * ui_s) + hr], fill=(255, 255, 255, 240))
        draw.ellipse([hx + int(25 * ui_s) - hr, hy - int(7 * ui_s) - hr, hx + int(25 * ui_s) + hr, hy - int(7 * ui_s) + hr], fill=(255, 255, 255, 240))

    mouth_h = int((8 + abs(math.sin(f_idx * 0.9)) * (20 if emo in ("shout", "roast") else 10)) * ui_s)
    draw.rounded_rectangle(
        [hx - int(20 * ui_s), hy + int(22 * ui_s), hx + int(20 * ui_s), hy + int(22 * ui_s) + mouth_h],
        radius=max(3, mouth_h // 2),
        fill=(125, 32, 44, 255),
        outline=outline,
        width=max(2, lw_line - 2),
    )
    return base
