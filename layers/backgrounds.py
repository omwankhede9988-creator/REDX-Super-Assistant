import math
from typing import Tuple

try:
    from PIL import Image, ImageDraw
    HAS_PIL = True
except Exception:
    Image = ImageDraw = None
    HAS_PIL = False

try:
    from character_presets import resolve_scene_style
except Exception:
    resolve_scene_style = None


def render_bg_layer(
    location: str = "village",
    crowd_density: int = 0,
    t: float = 0.0,
    size: Tuple[int, int] = (1280, 720),
    punch: bool = False,
):
    if not HAS_PIL:
        return None
    w, h = size
    if callable(resolve_scene_style):
        scene_key, style = resolve_scene_style(location)
        top_c, bot_c = style["top"], style["bottom"]
    else:
        scene_key = (location or "room").strip().lower()
        top_c, bot_c = (36, 28, 34, 255), (72, 54, 48, 255)

    grad = Image.new("RGBA", (1, h))
    for y in range(h):
        k = y / max(1, h - 1)
        grad.putpixel(
            (0, y),
            (
                int(top_c[0] * (1 - k) + bot_c[0] * k),
                int(top_c[1] * (1 - k) + bot_c[1] * k),
                int(top_c[2] * (1 - k) + bot_c[2] * k),
                255,
            ),
        )
    bg = grad.resize((w, h), Image.Resampling.BILINEAR)
    d = ImageDraw.Draw(bg, "RGBA")

    horizon = int(h * 0.66)
    if scene_key == "room":
        d.rounded_rectangle([140, 120, 320, 270], radius=10, fill=(54, 44, 48, 230), outline=(14, 15, 22, 255), width=5)
        d.rounded_rectangle([960, 120, 1140, 270], radius=10, fill=(64, 48, 56, 230), outline=(14, 15, 22, 255), width=5)
        d.ellipse([540, -40, 740, 120], fill=(255, 208, 128, 130))
        d.polygon([(580, 70), (700, 70), (960, h), (320, h)], fill=(255, 198, 110, 32))
    else:
        orb_c = (196, 150, 255, 135) if scene_key == "rain_night" else (255, 206, 128, 135)
        d.ellipse([w - 250, 58, w - 110, 198], fill=orb_c)
        for i in range(6):
            x0 = i * (w // 5) - 40
            hill_h = horizon - (45 + (i % 3) * 28)
            d.ellipse([x0, hill_h, x0 + 340, horizon + 120], fill=(24, 28, 48, 200))

    ground_c = (38, 58, 40, 255) if scene_key == "village" else (20, 20, 32, 255)
    d.rectangle([0, horizon, w, h], fill=ground_c)

    if scene_key == "rain_night":
        d.polygon([(460, horizon), (640, 250), (820, horizon)], fill=(26, 22, 46, 255), outline=(196, 92, 235, 220))
        d.rounded_rectangle([545, 385, 625, horizon], radius=6, fill=(255, 196, 92, 165))
        step = int(t * 240)
        for i in range(36):
            rx = (i * 79 + step) % w
            ry = (i * 53 + step * 2) % max(1, horizon)
            d.line([(rx, ry), (rx - 8, ry + 26)], fill=(150, 175, 240, 150), width=2)
    elif scene_key == "school":
        d.rounded_rectangle([180, 110, w - 180, 340], radius=12, fill=(24, 46, 40, 235), outline=(86, 106, 98, 255), width=5)
    elif scene_key in ("market", "street"):
        for idx, sx in enumerate((120, 440, 760, 1020)):
            awning = (210, 68, 72, 210) if idx % 2 == 0 else (235, 168, 52, 210)
            d.polygon([(sx, horizon - 190), (sx + 180, horizon - 190), (sx + 205, horizon - 110), (sx - 25, horizon - 110)], fill=awning, outline=(14, 15, 22, 255))
            d.rectangle([sx + 12, horizon - 110, sx + 168, horizon], fill=(34, 30, 46, 225), outline=(14, 15, 22, 255), width=3)

    n_crowd = max(0, min(14, int(crowd_density or 0)))
    for i in range(n_crowd):
        sway = math.sin(t * 2.0 + i) * 3.0
        cx = int(((i + 0.5) / max(1, n_crowd)) * w + sway)
        cy = horizon - 18
        d.ellipse([cx - 14, cy - 58, cx + 14, cy - 30], fill=(18, 22, 32, 220))
        d.rounded_rectangle([cx - 22, cy - 30, cx + 22, cy + 28], radius=10, fill=(22, 28, 40, 220))

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay, "RGBA")
    if punch:
        od.rectangle([0, 0, w, h], fill=(255, 235, 210, 26))

    cx, cy = w * 0.5, h * 0.42
    count = 16 if punch else 14
    alpha = 78 if punch else 36
    for i in range(count):
        ang = (i / float(count)) * math.tau + (t * (0.20 if punch else 0.15))
        r_in = 220 + ((i * 37) % 130)
        r_out = max(w, h)
        x1, y1 = cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in
        x2, y2 = cx + math.cos(ang) * r_out, cy + math.sin(ang) * r_out
        od.line([(x1, y1), (x2, y2)], fill=(255, 225, 190, alpha), width=3 if punch else 2)

    return Image.alpha_composite(bg, overlay)
