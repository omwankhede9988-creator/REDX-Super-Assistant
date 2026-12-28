import hashlib
import math
import os
import re
from typing import Dict, Tuple

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except Exception:
    Image = ImageDraw = ImageFont = None
    HAS_PIL = False

_CHARACTER_REGISTRY: Dict[str, Dict] = {}

LEAD_ALIASES = {
    "redx", "redex", "redix", "redux",
    "a1 redx", "a1 radix", "a1 killu", "a1killu",
    "रेडिक्स", "रेडक्स",
}


def _find_font(size: int):
    if not HAS_PIL:
        return None
    candidates = [
        "assets/hindi.ttf",
        "assets/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for p in candidates:
        if os.path.isfile(p):
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _normalize_speaker_key(speaker: str) -> Tuple[str, bool]:
    cleaned = re.sub(r"\s+", " ", (speaker or "").strip())
    low = cleaned.lower()
    if not low or low in LEAD_ALIASES or any(
        tok in low for tok in ("redx", "redex", "redix", "redux", "रेडिक्स", "रेडक्स")
    ):
        return "redx", True
    return low, False


def _get_locked_character_profile(speaker: str) -> Dict:
    key, is_lead = _normalize_speaker_key(speaker)
    if key in _CHARACTER_REGISTRY:
        return _CHARACTER_REGISTRY[key]

    if is_lead:
        profile = {
            "label": "रेडिक्स",
            "is_lead": True,
            "skin": (232, 182, 148, 255),
            "hair": (18, 20, 32, 255),
            "accent": (228, 56, 72, 255),
            "outfit_room": (24, 28, 44, 255),
            "outfit_village": (62, 86, 62, 255),
            "outfit_school": (34, 56, 92, 255),
            "outfit_street": (46, 48, 66, 255),
        }
    else:
        h = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16)
        skins = [
            (236, 190, 160, 255),
            (214, 164, 132, 255),
            (188, 140, 112, 255),
        ]
        accents = [
            (56, 189, 248, 255),
            (245, 158, 11, 255),
            (168, 85, 247, 255),
            (34, 197, 94, 255),
        ]
        profile = {
            "label": (speaker or "किरदार").strip(),
            "is_lead": False,
            "skin": skins[h % len(skins)],
            "hair": (28 + (h % 35), 24 + ((h >> 3) % 30), 36 + ((h >> 6) % 30), 255),
            "accent": accents[(h >> 9) % len(accents)],
            "outfit_room": (38, 52, 74, 255),
            "outfit_village": (118, 92, 58, 255),
            "outfit_school": (42, 66, 102, 255),
            "outfit_street": (58, 64, 78, 255),
        }

    _CHARACTER_REGISTRY[key] = profile
    return profile


def _shade(rgba: Tuple[int, int, int, int], factor: float, alpha: int = None) -> Tuple[int, int, int, int]:
    r, g, b, a = rgba
    return (
        max(0, min(255, int(r * factor))),
        max(0, min(255, int(g * factor))),
        max(0, min(255, int(b * factor))),
        a if alpha is None else max(0, min(255, int(alpha))),
    )


def _pick_outfit(profile: Dict, location: str) -> Tuple[int, int, int, int]:
    loc = (location or "").lower()
    if any(k in loc for k in ("village", "farm", "गांव", "गाँव", "खेत")):
        return profile["outfit_village"]
    if any(k in loc for k in ("school", "स्कूल", "क्लास")):
        return profile["outfit_school"]
    if any(k in loc for k in ("street", "market", "सड़क", "बाज़ार")):
        return profile["outfit_street"]
    return profile["outfit_room"]


def _draw_hand_with_fingers(
    d: ImageDraw.ImageDraw,
    hx: float,
    hy: float,
    skin: Tuple[int, int, int, int],
    t: float,
    side: int,
    speaking: bool,
) -> None:
    outline = (14, 16, 24, 255)
    spread = (0.36 + 0.20 * math.sin(t * 7.2)) if speaking else 0.16
    for i in range(-1, 3):
        ang = (side * 0.45) + i * spread
        fx = hx + math.cos(ang) * 18
        fy = hy + math.sin(ang) * 18
        d.line([(hx, hy), (fx, fy)], fill=outline, width=9)
        d.line([(hx, hy), (fx, fy)], fill=skin, width=5)
    d.ellipse([hx - 14, hy - 14, hx + 14, hy + 14], fill=skin, outline=outline, width=3)


def _draw_hair_style(
    d: ImageDraw.ImageDraw,
    head_cx: float,
    head_cy: float,
    hair: Tuple[int, int, int, int],
    accent: Tuple[int, int, int, int],
    is_lead: bool,
    t: float,
) -> None:
    sway = math.sin(t * 3.2) * 5.0
    rim = _shade(hair, 1.55)
    if is_lead:
        spikes = [
            (head_cx - 76, head_cy - 10),
            (head_cx - 64, head_cy - 90 + sway),
            (head_cx - 28, head_cy - 66),
            (head_cx - 6, head_cy - 106 + sway),
            (head_cx + 22, head_cy - 72),
            (head_cx + 54, head_cy - 96 + sway),
            (head_cx + 76, head_cy - 10),
        ]
        d.polygon(spikes, fill=hair, outline=(12, 14, 22, 255))
        d.line([(head_cx - 60, head_cy - 72 + sway * 0.7), (head_cx - 6, head_cy - 90 + sway * 0.7)], fill=rim, width=3)
        d.rounded_rectangle([head_cx - 68, head_cy - 34, head_cx + 68, head_cy - 14], radius=6, fill=accent)
    else:
        d.pieslice([head_cx - 78, head_cy - 92, head_cx + 78, head_cy + 18], start=180, end=360, fill=hair, outline=(12, 14, 22, 255))
        d.arc([head_cx - 68, head_cy - 82, head_cx + 68, head_cy + 10], start=205, end=330, fill=rim, width=4)
        d.polygon(
            [
                (head_cx - 74, head_cy - 10),
                (head_cx - 86, head_cy + 46 + sway),
                (head_cx - 48, head_cy + 26),
            ],
            fill=hair,
        )


def _draw_eyes_and_brows(
    d: ImageDraw.ImageDraw,
    head_cx: float,
    head_cy: float,
    hair: Tuple[int, int, int, int],
    emotion: str,
    t: float,
    speaking: bool,
) -> None:
    emo = (emotion or "calm").lower()
    blink_phase = (t * 0.72) % 1.0
    blink = (0.14 < blink_phase < 0.21) or (0.86 < blink_phase < 0.89 and emo == "emotional")

    brow_tilt = 0.0
    brow_y_off = 0.0
    if emo in ("angry", "shout", "serious_rough", "roast"):
        brow_tilt = 7.0
        brow_y_off = -7.0
    elif emo == "emotional":
        brow_tilt = -5.0
        brow_y_off = -4.0
    elif emo in ("funny", "comedy"):
        brow_y_off = -8.0 + math.sin(t * 9.0) * 2.5

    look_x = math.sin(t * 2.1) * (3.5 if speaking else 1.5)
    look_y = math.cos(t * 1.6) * 1.5

    for side, ex in ((-1, head_cx - 28), (1, head_cx + 28)):
        if blink:
            d.line([(ex - 13, head_cy + 2), (ex + 13, head_cy + 2)], fill=(20, 22, 30, 255), width=4)
        else:
            eye_h = 16 if emo == "emotional" else 21
            d.ellipse([ex - 13, head_cy - 6, ex + 13, head_cy - 6 + eye_h], fill=(252, 252, 255, 255), outline=(22, 24, 34, 255), width=2)
            px, py = ex + look_x, head_cy + 2 + look_y
            d.ellipse([px - 6, py - 5, px + 6, py + 6], fill=(16, 18, 28, 255))
            d.ellipse([px - 4, py - 4, px + 1, py + 1], fill=(255, 255, 255, 245))
            if emo == "emotional":
                d.ellipse([ex - 5, head_cy + 10, ex + 5, head_cy + 15], fill=(120, 195, 255, 190))

        y0 = head_cy - 18 + brow_y_off - (side * brow_tilt * 0.5)
        y1 = head_cy - 18 + brow_y_off + (side * brow_tilt * 0.5)
        d.line([(ex - 16, y0), (ex + 16, y1)], fill=hair, width=5)


def _draw_mouth(
    d: ImageDraw.ImageDraw,
    head_cx: float,
    head_cy: float,
    skin: Tuple[int, int, int, int],
    emotion: str,
    t: float,
    speaking: bool,
) -> None:
    emo = (emotion or "calm").lower()
    my = head_cy + 39
    if not speaking:
        if emo in ("funny", "comedy"):
            d.arc([head_cx - 20, my - 10, head_cx + 20, my + 12], start=15, end=165, fill=(95, 28, 36, 255), width=4)
        elif emo == "emotional":
            d.arc([head_cx - 16, my - 2, head_cx + 16, my + 14], start=195, end=345, fill=(105, 42, 52, 255), width=3)
        else:
            d.line([(head_cx - 15, my + 2), (head_cx + 15, my + 2)], fill=(95, 32, 40, 255), width=4)
        return

    syllable = abs(math.sin(t * 13.5)) * 0.72 + abs(math.cos(t * 7.3)) * 0.28
    mh = max(5, int(22 * syllable))
    mw = 18 if syllable < 0.35 else 24
    d.rounded_rectangle([head_cx - mw, my - mh // 2, head_cx + mw, my + mh // 2], radius=max(3, mh // 2), fill=(125, 28, 38, 255), outline=(45, 16, 22, 255), width=2)
    if mh >= 10:
        d.rounded_rectangle([head_cx - mw + 4, my - mh // 2 + 2, head_cx + mw - 4, my - mh // 2 + 7], radius=2, fill=(246, 246, 250, 255))
        d.ellipse([head_cx - 10, my + 1, head_cx + 10, my + mh // 2 + 1], fill=_shade(skin, 0.82))


def render_scene_background(
    location: str = "village",
    crowd_density: int = 0,
    t: float = 0.0,
    size: Tuple[int, int] = (1280, 720),
):
    if not HAS_PIL:
        return None
    w, h = size
    loc = (location or "village").lower()

    is_rain_night = any(k in loc for k in ("rain", "night", "बारिश", "रात"))
    is_village = any(k in loc for k in ("village", "farm", "गांव", "गाँव", "खेत"))
    is_school = any(k in loc for k in ("school", "स्कूल", "क्लास"))
    is_market = any(k in loc for k in ("market", "street", "बाज़ार", "सड़क"))

    if is_rain_night:
        top_c, bot_c = (10, 14, 28, 255), (28, 36, 58, 255)
    elif is_village:
        top_c, bot_c = (46, 118, 168, 255), (146, 178, 102, 255)
    elif is_market:
        top_c, bot_c = (36, 72, 118, 255), (112, 92, 74, 255)
    elif is_school:
        top_c, bot_c = (24, 34, 52, 255), (48, 66, 94, 255)
    else:
        top_c, bot_c = (14, 16, 24, 255), (34, 38, 54, 255)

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
    orb_c = (220, 232, 255, 110) if is_rain_night else (255, 206, 128, 125)
    d.ellipse([w - 250, 58, w - 110, 198], fill=orb_c)

    for i in range(6):
        x0 = i * (w // 5) - 40
        hill_h = horizon - (45 + (i % 3) * 28)
        d.ellipse([x0, hill_h, x0 + 340, horizon + 120], fill=(24, 36, 44, 190))

    ground_c = (36, 56, 38, 255) if is_village else (20, 22, 30, 255)
    d.rectangle([0, horizon, w, h], fill=ground_c)

    if is_school:
        d.rounded_rectangle([180, 110, w - 180, 340], radius=12, fill=(24, 46, 40, 235), outline=(86, 106, 98, 255), width=4)
    elif is_rain_night:
        step = int(t * 240)
        for i in range(36):
            rx = (i * 79 + step) % w
            ry = (i * 53 + step * 2) % max(1, horizon)
            d.line([(rx, ry), (rx - 8, ry + 26)], fill=(130, 175, 220, 160), width=2)

    n_crowd = max(0, min(14, int(crowd_density or 0)))
    for i in range(n_crowd):
        sway = math.sin(t * 2.0 + i) * 3.0
        cx = int(((i + 0.5) / max(1, n_crowd)) * w + sway)
        cy = horizon - 18
        d.ellipse([cx - 14, cy - 58, cx + 14, cy - 30], fill=(18, 22, 32, 220))
        d.rounded_rectangle([cx - 22, cy - 30, cx + 22, cy + 28], radius=10, fill=(22, 28, 40, 220))

    return bg


def render_character_frame(
    repo_root: str,
    speaker: str,
    t: float,
    speaking: bool = True,
    emotion: str = "calm",
    location: str = "village",
    size: Tuple[int, int] = (460, 560),
):
    if not HAS_PIL:
        return None
    profile = _get_locked_character_profile(speaker)
    w, h = size
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")

    emo = (emotion or "calm").lower()
    squash = 1.0 + (math.sin(t * 10.0) * 0.04 if (speaking and emo in ("funny", "comedy", "roast")) else 0.0)
    bob = int(round(math.sin(t * 5.2) * (7.0 if speaking else 2.5)))
    gesture = math.sin(t * 4.0) * 18.0
    outfit = _pick_outfit(profile, location)
    accent = profile["accent"]
    skin = profile["skin"]
    hair = profile["hair"]
    outline = (12, 14, 22, 255)

    d.ellipse([w * 0.24, h * 0.91, w * 0.76, h * 0.98], fill=(0, 0, 0, 115))

    torso_top = int(h * 0.43 + bob)
    torso_bot = int(h * 0.94)
    d.rounded_rectangle([w * 0.30, torso_top, w * 0.70, torso_bot], radius=44, fill=outfit, outline=outline, width=4)
    d.rounded_rectangle([w * 0.33, torso_top + 8, w * 0.42, torso_bot - 14], radius=18, fill=_shade(outfit, 1.32, 130))
    d.polygon([(w * 0.42, torso_top), (w * 0.50, torso_top + 68), (w * 0.58, torso_top)], fill=accent)

    shoulder_y = torso_top + 26
    l_hand_x = w * 0.21 + (gesture * 0.35 if speaking else 0)
    l_hand_y = shoulder_y + (95 if emo in ("angry", "shout", "serious_rough") else 120)
    d.line([(w * 0.32, shoulder_y), (l_hand_x, l_hand_y)], fill=outline, width=36)
    d.line([(w * 0.32, shoulder_y), (l_hand_x, l_hand_y)], fill=outfit, width=29)
    _draw_hand_with_fingers(d, l_hand_x, l_hand_y, skin, t, side=-1, speaking=speaking)

    r_hand_x = w * 0.79 - (gesture * 0.45 if speaking else 0)
    r_hand_y = shoulder_y + (72 if speaking else 120)
    d.line([(w * 0.68, shoulder_y), (r_hand_x, r_hand_y)], fill=outline, width=36)
    d.line([(w * 0.68, shoulder_y), (r_hand_x, r_hand_y)], fill=outfit, width=29)
    _draw_hand_with_fingers(d, r_hand_x, r_hand_y, skin, t + 0.4, side=1, speaking=speaking)

    head_cx = w * 0.50
    head_cy = int(h * 0.27 + bob)
    d.rectangle([head_cx - 24, head_cy + 58, head_cx + 24, torso_top + 14], fill=_shade(skin, 0.88))

    rx = 72.0 * squash
    ry = 80.0 / squash
    d.ellipse([head_cx - rx, head_cy - ry, head_cx + rx, head_cy + ry], fill=skin, outline=outline, width=4)
    d.pieslice([head_cx - rx + 6, head_cy - ry + 6, head_cx + rx - 6, head_cy + ry - 6], start=10, end=120, fill=_shade(skin, 0.90, 95))

    _draw_hair_style(d, head_cx, head_cy, hair, accent, profile["is_lead"], t)
    _draw_eyes_and_brows(d, head_cx, head_cy, hair, emo, t, speaking)
    _draw_mouth(d, head_cx, head_cy, skin, emo, t, speaking)

    return img


def build_speaker_badge(speaker: str, height: int = 54):
    if not HAS_PIL:
        return None
    profile = _get_locked_character_profile(speaker)
    clean = profile["label"]
    font = _find_font(28)
    dummy = Image.new("RGBA", (10, 10))
    dd = ImageDraw.Draw(dummy)
    bbox = dd.textbbox((0, 0), clean, font=font)
    tw = max(96, (bbox[2] - bbox[0]) + 52)
    badge = Image.new("RGBA", (tw, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(badge, "RGBA")
    bg_col = (212, 36, 52, 238) if profile["is_lead"] else (28, 42, 68, 238)
    d.rounded_rectangle([0, 0, tw - 1, height - 1], radius=14, fill=bg_col, outline=(255, 224, 188, 220), width=2)
    d.rounded_rectangle([0, 0, 10, height - 1], radius=6, fill=profile["accent"])
    tx = (tw - (bbox[2] - bbox[0])) // 2 - bbox[0] + 4
    ty = (height - (bbox[3] - bbox[1])) // 2 - bbox[1]
    d.text((tx, ty), clean, font=font, fill=(255, 255, 255, 255))
    return badge
