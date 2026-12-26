import hashlib
import math
import os
import re
from typing import Dict, List, Tuple

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    HAS_PIL = True
except Exception:
    Image = ImageDraw = ImageFilter = ImageFont = None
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
            "skin": (228, 178, 145, 255),
            "hair": (22, 24, 34, 255),
            "accent": (225, 58, 72, 255),
            "outfit_room": (30, 36, 52, 255),
            "outfit_village": (68, 86, 62, 255),
            "outfit_school": (34, 56, 92, 255),
            "outfit_street": (46, 48, 62, 255),
        }
    else:
        h = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16)
        skins = [
            (234, 188, 158, 255),
            (210, 160, 128, 255),
            (186, 138, 110, 255),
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
            "hair": (24 + (h % 35), 22 + ((h >> 3) % 30), 32 + ((h >> 6) % 30), 255),
            "accent": accents[(h >> 9) % len(accents)],
            "outfit_room": (38, 52, 74, 255),
            "outfit_village": (118, 92, 58, 255),
            "outfit_school": (42, 66, 102, 255),
            "outfit_street": (58, 64, 78, 255),
        }

    _CHARACTER_REGISTRY[key] = profile
    return profile


def _pick_outfit(profile: Dict, location: str) -> Tuple[int, int, int, int]:
    loc = (location or "").lower()
    if any(k in loc for k in ("village", "farm", "गांव", "खेत")):
        return profile["outfit_village"]
    if any(k in loc for k in ("school", "स्कूल")):
        return profile["outfit_school"]
    if any(k in loc for k in ("street", "market", "सड़क", "बाज़ार")):
        return profile["outfit_street"]
    return profile["outfit_room"]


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

    # Sky gradient based on location
    if "night" in loc or "रात" in loc:
        top_c, bot_c = (12, 16, 36, 255), (34, 28, 58, 255)
    elif any(k in loc for k in ("village", "farm", "गांव", "खेत")):
        top_c, bot_c = (46, 118, 168, 255), (146, 178, 102, 255)
    elif any(k in loc for k in ("market", "street", "बाज़ार", "सड़क")):
        top_c, bot_c = (36, 72, 118, 255), (112, 92, 74, 255)
    else:
        top_c, bot_c = (28, 34, 52, 255), (56, 62, 82, 255)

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
    d = ImageDraw.Draw(bg)

    horizon = int(h * 0.66)
    # Distant hills / roofs
    for i in range(6):
        x0 = i * (w // 5) - 40
        hill_h = horizon - (45 + (i % 3) * 28)
        d.ellipse([x0, hill_h, x0 + 340, horizon + 120], fill=(28, 42, 48, 190))

    # Ground
    ground_c = (36, 56, 38, 255) if any(k in loc for k in ("village", "farm", "गांव", "खेत")) else (30, 33, 42, 255)
    d.rectangle([0, horizon, w, h], fill=ground_c)

    # Crowd silhouettes when script mentions people/crowd
    n_crowd = max(0, min(14, int(crowd_density or 0)))
    for i in range(n_crowd):
        sway = math.sin(t * 2.0 + i) * 3.0
        cx = int(((i + 0.5) / max(1, n_crowd)) * w + sway)
        cy = horizon - 18
        d.ellipse([cx - 14, cy - 58, cx + 14, cy - 30], fill=(20, 24, 34, 210))
        d.rounded_rectangle([cx - 22, cy - 30, cx + 22, cy + 28], radius=10, fill=(24, 30, 42, 210))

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
    d = ImageDraw.Draw(img)

    bob = int(round(math.sin(t * 5.2) * (6.0 if speaking else 2.5)))
    gesture = math.sin(t * 4.0) * 18.0
    outfit = _pick_outfit(profile, location)
    accent = profile["accent"]
    skin = profile["skin"]
    hair = profile["hair"]

    # Torso (distinct original silhouette, not block)
    torso_top = int(h * 0.43 + bob)
    torso_bot = int(h * 0.94)
    d.rounded_rectangle([w * 0.30, torso_top, w * 0.70, torso_bot], radius=44, fill=outfit, outline=(15, 18, 26, 255), width=4)
    d.polygon([(w * 0.42, torso_top), (w * 0.50, torso_top + 68), (w * 0.58, torso_top)], fill=accent)

    # Left & Right Arms + Hands (animated gestures)
    shoulder_y = torso_top + 26
    l_hand_x = w * 0.21 + (gesture * 0.35 if speaking else 0)
    l_hand_y = shoulder_y + (95 if emotion in ("angry", "shout") else 120)
    d.line([(w * 0.32, shoulder_y), (l_hand_x, l_hand_y)], fill=outfit, width=30)
    d.ellipse([l_hand_x - 16, l_hand_y - 16, l_hand_x + 16, l_hand_y + 16], fill=skin, outline=(15, 18, 26, 255), width=3)

    r_hand_x = w * 0.79 - (gesture * 0.45 if speaking else 0)
    r_hand_y = shoulder_y + (72 if speaking else 120)
    d.line([(w * 0.68, shoulder_y), (r_hand_x, r_hand_y)], fill=outfit, width=30)
    d.ellipse([r_hand_x - 16, r_hand_y - 16, r_hand_x + 16, r_hand_y + 16], fill=skin, outline=(15, 18, 26, 255), width=3)

    # Neck & Head (original rounded-oval proportions)
    head_cx = w * 0.50
    head_cy = int(h * 0.27 + bob)
    d.rectangle([head_cx - 24, head_cy + 58, head_cx + 24, torso_top + 12], fill=skin)
    d.ellipse([head_cx - 72, head_cy - 82, head_cx + 72, head_cy + 78], fill=skin, outline=(15, 18, 26, 255), width=4)

    # Original swept hair (distinct from Not Your Type spikes)
    d.pieslice([head_cx - 76, head_cy - 92, head_cx + 76, head_cy + 14], start=185, end=355, fill=hair)
    if profile["is_lead"]:
        # Sleek red headband accent for REDX
        d.rectangle([head_cx - 70, head_cy - 34, head_cx + 70, head_cy - 16], fill=accent)

    # Eyes + eyebrows
    brow_offset = -10 if emotion in ("angry", "shout", "serious_rough") else 0
    for ex in (head_cx - 28, head_cx + 28):
        d.ellipse([ex - 13, head_cy - 6, ex + 13, head_cy + 14], fill=(255, 255, 255, 255))
        d.ellipse([ex - 6, head_cy, ex + 6, head_cy + 10], fill=(18, 20, 28, 255))
        d.line([(ex - 16, head_cy - 16 + brow_offset), (ex + 16, head_cy - 20 + brow_offset)], fill=hair, width=5)

    # Mouth / lip-sync
    mouth_open = abs(math.sin(t * 14.0)) if speaking else 0.05
    mh = max(4, int(18 * mouth_open))
    d.rounded_rectangle([head_cx - 22, head_cy + 36 - mh // 2, head_cx + 22, head_cy + 36 + mh // 2], radius=6, fill=(135, 36, 44, 255))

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
    tw = max(90, (bbox[2] - bbox[0]) + 44)
    badge = Image.new("RGBA", (tw, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(badge)
    bg_col = (215, 38, 52, 255) if profile["is_lead"] else (32, 46, 74, 255)
    d.rounded_rectangle([0, 0, tw - 1, height - 1], radius=14, fill=bg_col, outline=(255, 220, 180, 255), width=2)
    tx = (tw - (bbox[2] - bbox[0])) // 2 - bbox[0]
    ty = (height - (bbox[3] - bbox[1])) // 2 - bbox[1]
    d.text((tx, ty), clean, font=font, fill=(255, 255, 255, 255))
    return badge
