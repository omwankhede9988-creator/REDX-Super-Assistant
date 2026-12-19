import math
import os
from typing import Any, Dict, Tuple

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageOps
    HAS_PIL = True
except Exception:
    Image = None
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


def _load_locked_redx_image() -> Any:
    if not HAS_PIL:
        return None

    cache_key = "redx_main_rgba"
    if cache_key in _CHAR_CACHE:
        return _CHAR_CACHE[cache_key]

    root = _find_repo_root()
    img_path = os.path.join(root, "assets", "characters", "redx_main.png")
    if not os.path.isfile(img_path):
        return None

    try:
        img = Image.open(img_path).convert("RGBA")
        w, h = img.size
        px = img.load()

        # सफ़ेद / लगभग सफ़ेद बैकग्राउंड को साफ़ करो ताकि बॉक्स जैसा न चिपके
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a > 0 and r >= 244 and g >= 244 and b >= 244:
                    px[x, y] = (r, g, b, 0)

        # बड़े रेज़ोल्यूशन पर स्पीड ठीक रखने के लिए लिमिट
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


def _apply_sketch_feel(img: Any, frame_idx: int, is_lead: bool) -> Any:
    if not HAS_PIL or img is None:
        return img

    try:
        rgba = img.convert("RGBA")
        alpha = rgba.split()[3]
        gray = ImageOps.grayscale(rgba)
        edges = ImageOps.autocontrast(gray.filter(ImageFilter.FIND_EDGES))

        edge_overlay = Image.new("RGBA", rgba.size, (15, 15, 20, 0))
        e_px = edge_overlay.load()
        ed_px = edges.load()
        a_px = alpha.load()
        w, h = rgba.size

        step = 2 if (w * h) > 450000 else 1
        base_alpha = 95 if is_lead else 60

        for y in range(0, h, step):
            for x in range(0, w, step):
                if a_px[x, y] > 35 and ed_px[x, y] > 100:
                    for dy in range(step):
                        ny = y + dy
                        if ny >= h:
                            break
                        for dx in range(step):
                            nx = x + dx
                            if nx >= w:
                                break
                            e_px[nx, ny] = (15, 15, 20, base_alpha)

        out = Image.alpha_composite(rgba, edge_overlay)
        if frame_idx % 3 == 0:
            out = out.filter(ImageFilter.SMOOTH_MORE)
        return out
    except Exception:
        return img


def draw_character_rig_layer(
    img: Any,
    frame_idx: int,
    emotion: str = "neutral",
    hair_motion: str = "soft_breeze",
    is_lead: bool = True,
    speaker: str = "REDX",
    anchor: Tuple[int, int] = (640, 400),
    scale: float = 1.0,
) -> Any:
    if not HAS_PIL or img is None:
        return img

    base = img.convert("RGBA")
    w, h = base.size
    cx, cy = anchor

    emo = str(emotion or "neutral").strip().lower()
    phase = float(frame_idx) * 0.35

    # मूवमेंट, स्पीड और पल्स (AI-स्टैटिक लुक तोड़ने के लिए)
    bob_amp = 10 if emo in ("shout", "roast", "funny") else 5
    tilt_amp = 3.2 if emo in ("emotional", "whisper") else 5.5

    bob_y = int(math.sin(phase) * bob_amp)
    tilt_deg = math.sin(phase * 0.7) * tilt_amp
    pulse = 1.0 + (0.035 * math.sin(phase * 1.3))

    shake_x = 0
    shake_y = 0
    if emo in ("roast", "shout"):
        shake_x = int(math.sin(frame_idx * 2.7) * 9)
        shake_y = int(math.cos(frame_idx * 3.1) * 5)
    elif emo == "funny":
        shake_x = int(math.sin(frame_idx * 1.9) * 5)

    locked_lead = _load_locked_redx_image() if is_lead else None

    if locked_lead is not None:
        safe_scale = max(0.6, min(1.3, float(scale)))
        target_h = max(60, int(h * 0.68 * safe_scale * pulse))
        lw, lh = locked_lead.size
        target_w = max(40, int(lw * (target_h / float(max(1, lh)))))

        char_img = locked_lead.resize((target_w, target_h), Image.Resampling.LANCZOS)
        char_img = _apply_sketch_feel(char_img, frame_idx, is_lead=True)
        char_img = char_img.rotate(
            tilt_deg,
            resample=Image.Resampling.BICUBIC,
            expand=True,
        )

        px = cx + shake_x - (char_img.width // 2)
        py = int(h * 0.82) + bob_y + shake_y - char_img.height
        base.alpha_composite(char_img, (px, py))
        return base

    # Fallback (NPC या फोटो न मिलने की स्थिति में)
    draw = ImageDraw.Draw(base, "RGBA")
    accent = (235, 62, 86, 235) if is_lead else (72, 200, 178, 235)

    body_w = int(170 * scale)
    body_h = int(210 * scale)
    bx = cx + shake_x - (body_w // 2)
    by = cy + bob_y + shake_y
    draw.rounded_rectangle([bx, by, bx + body_w, by + body_h], radius=28, fill=accent)

    head_r = int(56 * scale)
    hx = cx + shake_x
    hy = by - head_r + 12
    draw.ellipse(
        [hx - head_r, hy - head_r, hx + head_r, hy + head_r],
        fill=(235, 190, 162, 255),
    )

    if frame_idx % 24 == 0:
        draw.line([hx - 24, hy - 4, hx - 8, hy - 4], fill=(20, 20, 25, 255), width=3)
        draw.line([hx + 8, hy - 4, hx + 24, hy - 4], fill=(20, 20, 25, 255), width=3)
    else:
        draw.ellipse([hx - 22, hy - 12, hx - 10, hy + 2], fill=(20, 20, 25, 255))
        draw.ellipse([hx + 10, hy - 12, hx + 22, hy + 2], fill=(20, 20, 25, 255))

    mouth_h = 6 + int(abs(math.sin(frame_idx * 0.9)) * (16 if emo in ("shout", "roast") else 9))
    draw.ellipse(
        [hx - 14, hy + 18, hx + 14, hy + 18 + mouth_h],
        fill=(120, 35, 45, 255),
    )
    return base
