import math
from typing import Any, Tuple

try:
    from PIL import Image, ImageDraw
    HAS_PIL = True
except Exception:
    Image = None
    ImageDraw = None
    HAS_PIL = False


def _speaker_palette(is_lead: bool, speaker: str) -> dict:
    if is_lead:
        return {
            "skin": (232, 198, 174),
            "hair": (22, 24, 30),
            "hair_hi": (68, 76, 96),
            "outfit": (28, 34, 48),
            "accent": (235, 62, 86),
            "ink": (10, 12, 18),
        }
    low = (speaker or "").lower()
    if any(k in low for k in ("villain", "विलन", "दुश्मन", "boss")):
        return {
            "skin": (214, 178, 162),
            "hair": (46, 18, 22),
            "hair_hi": (128, 36, 48),
            "outfit": (38, 16, 22),
            "accent": (255, 130, 40),
            "ink": (14, 8, 12),
        }
    return {
        "skin": (226, 192, 168),
        "hair": (38, 32, 28),
        "hair_hi": (95, 84, 74),
        "outfit": (24, 42, 48),
        "accent": (72, 200, 178),
        "ink": (12, 14, 18),
    }


def _draw_rough_poly(draw: "ImageDraw.ImageDraw", pts: list, fill, outline, width: int = 3, jitter: float = 0.0) -> None:
    if jitter > 0:
        pts = [(x + math.sin(i * 2.7 + jitter) * 2.2, y + math.cos(i * 1.9 + jitter) * 2.2) for i, (x, y) in enumerate(pts)]
    draw.polygon(pts, fill=fill, outline=outline)
    if width > 1 and len(pts) >= 2:
        for i in range(len(pts)):
            p1 = pts[i]
            p2 = pts[(i + 1) % len(pts)]
            draw.line([p1, p2], fill=outline, width=width)


def draw_character_rig_layer(
    img: "Image.Image",
    frame_idx: int,
    emotion: str,
    hair_motion: str,
    is_lead: bool,
    speaker: str,
    anchor: Tuple[int, int] = (640, 460),
    scale: float = 1.0,
) -> Any:
    """रफ-स्केच कैरेक्टर रिग: बाल, आँख, भौंह, लिप-सिंक, हाथ और बॉडी मोशन।"""
    if not HAS_PIL or img is None:
        return img

    draw = ImageDraw.Draw(img, "RGBA")
    pal = _speaker_palette(is_lead, speaker)

    ax, ay = anchor
    t = frame_idx * 0.42

    # बॉडी-बाउंस और ब्रीदिंग
    bounce_y = math.sin(t * 1.35) * (14.0 if emotion in ("shout", "roast", "funny") else 6.0) * scale
    lean_x = math.sin(t * 0.7) * (12.0 if emotion == "roast" else 5.0) * scale
    cx = int(ax + lean_x)
    cy = int(ay + bounce_y)

    ink = (*pal["ink"], 255)
    skin = (*pal["skin"], 255)
    hair = (*pal["hair"], 255)
    hair_hi = (*pal["hair_hi"], 255)
    outfit = (*pal["outfit"], 255)
    accent = (*pal["accent"], 255)

    # 1. धड़ / कंधे (रफ स्केच टॉर्सो)
    torso_w = int(155 * scale)
    torso_h = int(195 * scale)
    torso_pts = [
        (cx - torso_w, cy + int(215 * scale)),
        (cx - int(torso_w * 0.72), cy + int(35 * scale)),
        (cx + int(torso_w * 0.72), cy + int(35 * scale)),
        (cx + torso_w, cy + int(215 * scale)),
    ]
    _draw_rough_poly(draw, torso_pts, fill=outfit, outline=ink, width=4, jitter=t * 0.3)

    # कॉलर / एक्सीडेंट स्ट्राइप
    draw.line([(cx - int(45 * scale), cy + int(42 * scale)), (cx, cy + int(115 * scale))], fill=accent, width=max(3, int(6 * scale)))
    draw.line([(cx + int(45 * scale), cy + int(42 * scale)), (cx, cy + int(115 * scale))], fill=accent, width=max(3, int(6 * scale)))

    # 2. हाथ और जेस्चर (रोस्ट/शाउट में हाथ ऊपर)
    arm_lift = (-48 if emotion in ("shout", "roast") else -18 if emotion == "funny" else 8) * scale
    arm_wave_l = math.sin(t * 2.4) * (24 if emotion in ("shout", "roast") else 10) * scale
    arm_wave_r = math.cos(t * 2.1) * (24 if emotion in ("shout", "roast") else 10) * scale

    l_hand = (cx - int(185 * scale), int(cy + int(110 * scale) + arm_lift + arm_wave_l))
    r_hand = (cx + int(185 * scale), int(cy + int(110 * scale) + arm_lift + arm_wave_r))
    draw.line([(cx - int(110 * scale), cy + int(78 * scale)), l_hand], fill=outfit, width=max(10, int(34 * scale)))
    draw.line([(cx - int(110 * scale), cy + int(78 * scale)), l_hand], fill=ink, width=3)
    draw.ellipse([l_hand[0] - 18, l_hand[1] - 18, l_hand[0] + 18, l_hand[1] + 18], fill=skin, outline=ink, width=3)

    draw.line([(cx + int(110 * scale), cy + int(78 * scale)), r_hand], fill=outfit, width=max(10, int(34 * scale)))
    draw.line([(cx + int(110 * scale), cy + int(78 * scale)), r_hand], fill=ink, width=3)
    draw.ellipse([r_hand[0] - 18, r_hand[1] - 18, r_hand[0] + 18, r_hand[1] + 18], fill=skin, outline=ink, width=3)

    # 3. गर्दन + सिर
    head_y = cy - int(68 * scale)
    head_rx = int(84 * scale)
    head_ry = int(98 * scale)
    draw.rectangle([cx - int(28 * scale), cy + int(5 * scale), cx + int(28 * scale), cy + int(55 * scale)], fill=skin, outline=ink, width=3)
    draw.ellipse([cx - head_rx, head_y - head_ry, cx + head_rx, head_y + head_ry], fill=skin, outline=ink, width=4)

    # 4. बाल हिलना (Hair Physics — स्पाइक्स/लटें हवा में लहराती हुई)
    wind_amp = (28.0 if hair_motion == "wild_wind" else 11.0) * scale
    hair_pts = []
    segments = 9
    for i in range(segments + 1):
        frac = i / segments
        angle = math.pi + frac * math.pi
        hx = cx + math.cos(angle) * (head_rx + 18 * scale)
        hy = head_y + math.sin(angle) * (head_ry + 22 * scale)
        wave = math.sin(t * 3.1 + frac * 5.2) * wind_amp * (0.4 + 0.6 * frac)
        if i in (0, segments):
            hy += 45 * scale + wave * 0.7
            hx += (-1 if i == 0 else 1) * wind_amp * 0.8
        else:
            hy += wave - 14 * scale * math.sin(frac * math.pi)
        hair_pts.append((hx, hy))
    hair_poly = hair_pts + [(cx + head_rx, head_y - 10 * scale), (cx - head_rx, head_y - 10 * scale)]
    _draw_rough_poly(draw, hair_poly, fill=hair, outline=ink, width=4, jitter=t * 0.9)

    # बाल पर रफ हाइलाइट
    hi_shift = math.sin(t * 2.6) * 12 * scale
    draw.arc(
        [cx - head_rx + 16 + hi_shift, head_y - head_ry + 18, cx + head_rx - 16 + hi_shift, head_y - 8],
        start=200,
        end=330,
        fill=hair_hi,
        width=max(3, int(7 * scale)),
    )

    # 5. आँख झपकना + भौंह (Emotion)
    blink_cycle = frame_idx % (15 if emotion == "shout" else 10)
    is_blinking = blink_cycle == 0

    eye_y = head_y - int(8 * scale)
    eye_dx = int(34 * scale)
    for side in (-1, 1):
        ex = cx + side * eye_dx
        if is_blinking:
            draw.line([(ex - 18, eye_y), (ex + 18, eye_y)], fill=ink, width=4)
        else:
            draw.ellipse([ex - 18, eye_y - 14, ex + 18, eye_y + 14], fill=(248, 248, 252, 255), outline=ink, width=3)
            pupil_dx = math.sin(t * 1.4) * 5
            draw.ellipse([ex - 8 + pupil_dx, eye_y - 8, ex + 8 + pupil_dx, eye_y + 8], fill=ink)
            draw.ellipse([ex - 4 + pupil_dx, eye_y - 7, ex + 1 + pupil_dx, eye_y - 2], fill=(255, 255, 255, 255))

        # भौंह
        brow_y = eye_y - int(24 * scale)
        if emotion in ("roast", "shout", "serious"):
            p_start = (ex - 22, brow_y + (8 if side == -1 else -10))
            p_end = (ex + 22, brow_y + (-10 if side == -1 else 8))
        elif emotion == "emotional":
            p_start = (ex - 22, brow_y - (8 if side == -1 else 6))
            p_end = (ex + 22, brow_y + (6 if side == -1 else -8))
        else:
            p_start = (ex - 22, brow_y - 4)
            p_end = (ex + 22, brow_y - 4)
        draw.line([p_start, p_end], fill=ink, width=5)

    # 6. लिप-सिंक / मुँह
    mouth_y = head_y + int(46 * scale)
    mouth_open = abs(math.sin(t * (5.2 if emotion in ("shout", "roast") else 3.2)))
    if emotion == "emotional":
        draw.arc([cx - 22, mouth_y - 6, cx + 22, mouth_y + 24], start=190, end=350, fill=ink, width=4)
    elif mouth_open > 0.35:
        mh = int((10 + mouth_open * 24) * scale)
        mw = int((18 + (1 - mouth_open) * 14) * scale)
        draw.ellipse([cx - mw, mouth_y - mh // 2, cx + mw, mouth_y + mh // 2], fill=(120, 26, 38, 255), outline=ink, width=3)
    else:
        draw.line([(cx - 20, mouth_y), (cx + 20, mouth_y)], fill=ink, width=4)

    return img
