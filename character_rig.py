import hashlib
import math
import os
import re
from typing import Dict, Tuple
from PIL import Image, ImageDraw, ImageFilter, ImageFont

_CHARACTER_REGISTRY: Dict[str, Dict] = {}

LEAD_ALIASES = {
    "redx", "redex", "redix", "redux",
    "a1 redx", "a1 radix", "रेडिक्स", "रेडक्स",
}


def _find_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        "assets/hindi.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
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
            "skin": (236, 192, 162, 255),
            "hair": (16, 18, 26, 255),
            "trim": (228, 56, 68, 255),
            "outfit_default": (24, 26, 34, 255),
            "outfit_school": (28, 44, 78, 255),
            "outfit_childhood": (154, 116, 62, 255),
        }
    else:
        h = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16)
        skin_choices = [
            (238, 196, 168, 255),
            (214, 168, 138, 255),
            (194, 148, 120, 255),
        ]
        trim_choices = [
            (64, 184, 224, 255),
            (236, 158, 48, 255),
            (148, 112, 228, 255),
            (72, 204, 142, 255),
        ]
        profile = {
            "label": (speaker or "किरदार").strip(),
            "is_lead": False,
            "skin": skin_choices[h % len(skin_choices)],
            "hair": (18 + (h % 28), 20 + ((h >> 4) % 24), 30 + ((h >> 8) % 30), 255),
            "trim": trim_choices[(h >> 12) % len(trim_choices)],
            "outfit_default": (32, 42, 62, 255),
            "outfit_school": (34, 52, 84, 255),
            "outfit_childhood": (146, 122, 74, 255),
        }

    _CHARACTER_REGISTRY[key] = profile
    return profile


def _pick_outfit_color(profile: Dict, emotion: str) -> Tuple[int, int, int, int]:
    emo = (emotion or "").lower()
    if "school" in emo or "स्कूल" in emo:
        return profile["outfit_school"]
    if "child" in emo or "flashback" in emo or "बचपन" in emo:
        return profile["outfit_childhood"]
    return profile["outfit_default"]


def _build_character_sprite(
    speaker: str,
    emotion: str = "calm",
    size: Tuple[int, int] = (420, 520),
) -> Image.Image:
    profile = _get_locked_character_profile(speaker)
    w, h = size
    sprite = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(sprite)

    cloak_color = _pick_outfit_color(profile, emotion)
    trim_color = profile["trim"]
    skin_color = profile["skin"]
    hair_color = profile["hair"]

    # Dark 2D silhouette outfit
    d.rounded_rectangle(
        [w * 0.24, h * 0.44, w * 0.76, h * 0.96],
        radius=48,
        fill=cloak_color,
        outline=trim_color,
        width=5,
    )
    d.polygon(
        [(w * 0.34, h * 0.44), (w * 0.50, h * 0.62), (w * 0.66, h * 0.44)],
        fill=trim_color,
    )

    # Head
    d.ellipse(
        [w * 0.31, h * 0.14, w * 0.69, h * 0.48],
        fill=skin_color,
        outline=(18, 20, 28, 255),
        width=5,
    )

    # Hair spikes (Not Your Type dark 2D style)
    spikes = [
        (w * 0.28, h * 0.24, w * 0.20, h * 0.12, w * 0.38, h * 0.18),
        (w * 0.40, h * 0.18, w * 0.44, h * 0.04, w * 0.52, h * 0.16),
        (w * 0.54, h * 0.17, w * 0.66, h * 0.05, w * 0.65, h * 0.21),
        (w * 0.64, h * 0.23, w * 0.78, h * 0.16, w * 0.70, h * 0.31),
    ]
    for pts in spikes:
        d.polygon(pts, fill=hair_color)

    # Eyewear / visor on lead
    if profile["is_lead"]:
        d.rectangle(
            [w * 0.31, h * 0.22, w * 0.69, h * 0.29],
            fill=(30, 34, 46, 255),
            outline=(190, 198, 214, 255),
            width=3,
        )
        d.rectangle(
            [w * 0.43, h * 0.225, w * 0.57, h * 0.285],
            fill=(214, 220, 232, 255),
        )

    # Eyes
    d.ellipse([w * 0.38, h * 0.31, w * 0.46, h * 0.36], fill=(18, 20, 28, 255))
    d.ellipse([w * 0.54, h * 0.31, w * 0.62, h * 0.36], fill=(18, 20, 28, 255))
    return sprite


def render_character_frame(
    repo_root: str,
    speaker: str,
    t: float,
    speaking: bool = True,
    emotion: str = "calm",
    size: Tuple[int, int] = (420, 520),
) -> Image.Image:
    base = _build_character_sprite(speaker, emotion=emotion, size=size)
    w, h = base.size

    breath = math.sin(t * 4.2) * 7.0
    bob_y = int(round(math.sin(t * 6.5) * (6.0 if speaking else 2.5)))
    sway_x = int(round(math.cos(t * 3.1) * 5.0))

    aura = Image.new("RGBA", (w + 90, h + 90), (0, 0, 0, 0))
    ad = ImageDraw.Draw(aura)
    pulse = 0.5 + 0.5 * math.sin(t * 7.5)
    aura_color = (
        (235, 68, 78, int(65 + 55 * pulse))
        if emotion in ("serious_rough", "fast_funny")
        else (56, 189, 248, int(45 + 40 * pulse))
    )
    ad.ellipse([30, 50 + breath, w + 60, h + 50], fill=aura_color)
    aura = aura.filter(ImageFilter.GaussianBlur(radius=22))

    out = Image.new("RGBA", (w + 90, h + 90), (0, 0, 0, 0))
    out.paste(aura, (0, 0), aura)

    rd = ImageDraw.Draw(out)
    ribbon_y = int(h * 0.28 + 45 + bob_y)
    pts = [
        (45 + w * 0.66 + sway_x, ribbon_y),
        (45 + w * 0.86 + sway_x, ribbon_y + math.sin(t * 11.0) * 18.0),
        (45 + w * 1.02 + sway_x, ribbon_y + math.cos(t * 11.0) * 26.0),
    ]
    rd.line(pts, fill=(225, 52, 48, 235), width=12)

    out.paste(base, (45 + sway_x, 45 + bob_y), base)

    if speaking:
        mouth_open = max(0.15, abs(math.sin(t * 15.0)))
        md = ImageDraw.Draw(out)
        cx = 45 + sway_x + w * 0.50
        cy = 45 + bob_y + h * 0.41
        mw = 26
        mh = max(5, int(18 * mouth_open))
        md.ellipse(
            [cx - mw, cy - mh * 0.5, cx + mw, cy + mh * 0.5],
            fill=(120, 28, 32, 235),
        )

    return out


def build_speaker_badge(speaker: str, height: int = 54) -> Image.Image:
    profile = _get_locked_character_profile(speaker)
    clean = profile["label"]
    font = _find_font(28)
    dummy = Image.new("RGBA", (10, 10))
    dd = ImageDraw.Draw(dummy)
    bbox = dd.textbbox((0, 0), clean, font=font)
    tw = max(80, bbox[2] - bbox[0] + 44)
    badge = Image.new("RGBA", (tw, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(badge)
    d.rounded_rectangle(
        [0, 0, tw - 1, height - 1],
        radius=14,
        fill=(215, 38, 52, 255),
        outline=(255, 220, 180, 255),
        width=2,
    )
    d.text(
        (22, (height - (bbox[3] - bbox[1])) // 2 - 2),
        clean,
        font=font,
        fill=(255, 255, 255, 255),
    )
    return badge
