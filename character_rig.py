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

try:
    from character_presets import resolve_character_preset
except Exception:
    resolve_character_preset = None

try:
    from layers.backgrounds import render_bg_layer
except Exception:
    render_bg_layer = None

try:
    from layers.hair import draw_hair_layer
except Exception:
    draw_hair_layer = None

try:
    from layers.outfits import draw_outfit_layer, pick_outfit_color
except Exception:
    draw_outfit_layer = None
    pick_outfit_color = None

try:
    from layers.hands import draw_hand_layer
except Exception:
    draw_hand_layer = None

try:
    from layers.legs import draw_legs_layer
except Exception:
    draw_legs_layer = None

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


def _get_locked_character_profile(speaker: str, line_text: str = "") -> Dict:
    key, is_lead = _normalize_speaker_key(speaker)
    if key in _CHARACTER_REGISTRY:
        return _CHARACTER_REGISTRY[key]

    if callable(resolve_character_preset):
        try:
            preset = resolve_character_preset(speaker, line_text)
            outfits = preset.get("outfits") or {}
            profile = {
                "label": preset.get("label") or ("रेडिक्स" if is_lead else (speaker or "किरदार").strip()),
                "is_lead": bool(preset.get("is_lead", is_lead)),
                "gender": preset.get("gender", "male"),
                "hair_style": preset.get("hair_style", "spiky_lead" if is_lead else "crew_cut"),
                "outline_width": int(preset.get("outline_width", 5)),
                "skin": preset.get("skin", (235, 178, 146, 255)),
                "hair": preset.get("hair", (20, 18, 30, 255)),
                "accent": preset.get("accent", (236, 64, 92, 255)),
                "outfit_room": outfits.get("room", (36, 32, 54, 255)),
                "outfit_village": outfits.get("village", (58, 86, 64, 255)),
                "outfit_school": outfits.get("school", (38, 60, 96, 255)),
                "outfit_street": outfits.get("market", (52, 48, 72, 255)),
                "outfit_night": outfits.get("rain_night", (28, 30, 56, 255)),
            }
            _CHARACTER_REGISTRY[key] = profile
            return profile
        except Exception:
            pass

    h = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16)
    profile = {
        "label": "रेडिक्स" if is_lead else (speaker or "किरदार").strip(),
        "is_lead": is_lead,
        "gender": "male",
        "hair_style": "spiky_lead" if is_lead else "crew_cut",
        "outline_width": 5,
        "skin": (235, 178, 146, 255),
        "hair": (22, 18, 30, 255),
        "accent": (236, 64, 92, 255) if is_lead else (56, 196, 248, 255),
        "outfit_room": (36, 32, 54, 255),
        "outfit_village": (58, 86, 64, 255),
        "outfit_school": (38, 60, 96, 255),
        "outfit_street": (52, 48, 72, 255),
        "outfit_night": (28, 30, 56, 255),
    }
    _ = h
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


def render_scene_background(
    location: str = "village",
    crowd_density: int = 0,
    t: float = 0.0,
    size: Tuple[int, int] = (1280, 720),
    punch: bool = False,
):
    if callable(render_bg_layer):
        return render_bg_layer(location=location, crowd_density=crowd_density, t=t, size=size, punch=punch)
    if not HAS_PIL:
        return None
    w, h = size
    return Image.new("RGBA", (w, h), (36, 28, 34, 255))


def _draw_eyes_and_brows(d, head_cx: float, head_cy: float, emotion: str, t: float, speaking: bool) -> None:
    emo = (emotion or "calm").lower()
    blink_phase = (t * 0.72) % 1.0
    blink = (0.14 < blink_phase < 0.21) or (0.86 < blink_phase < 0.89 and emo == "emotional")
    brow_tilt = 10.0 if emo in ("angry", "shout", "serious_rough", "roast") else (-6.0 if emo == "emotional" else 0.0)
    brow_y_off = -10.0 if emo in ("angry", "shout", "serious_rough", "roast") else (-9.0 if emo in ("funny", "comedy") else 0.0)
    look_x = math.sin(t * 2.4) * (4.0 if speaking else 1.5)
    look_y = math.cos(t * 1.8) * 1.8

    for side, ex in ((-1, head_cx - 28), (1, head_cx + 28)):
        if blink:
            d.line([(int(ex - 14), int(head_cy + 2)), (int(ex + 14), int(head_cy + 2))], fill=(14, 15, 22, 255), width=5)
        else:
            eye_h = 26 if emo in ("shout", "angry", "roast") else (17 if emo == "emotional" else 22)
            d.ellipse([int(ex - 14), int(head_cy - 8), int(ex + 14), int(head_cy - 8 + eye_h)], fill=(254, 254, 255, 255), outline=(12, 14, 22, 255), width=3)
            px, py = ex + look_x, head_cy + 2 + look_y
            d.ellipse([int(px - 6.5), int(py - 5.5), int(px + 6.5), int(py + 6.5)], fill=(12, 14, 22, 255))
            d.ellipse([int(px - 4), int(py - 4), int(px + 1), int(py + 1)], fill=(255, 255, 255, 250))
        y0 = head_cy - 20 + brow_y_off - (side * brow_tilt * 0.5)
        y1 = head_cy - 20 + brow_y_off + (side * brow_tilt * 0.5)
        d.line([(int(ex - 18), int(y0)), (int(ex + 18), int(y1))], fill=(12, 14, 22, 255), width=6)


def _draw_mouth(d, head_cx: float, head_cy: float, skin: Tuple[int, int, int, int], emotion: str, t: float, speaking: bool) -> None:
    emo = (emotion or "calm").lower()
    my = head_cy + 40
    if not speaking:
        d.line([(int(head_cx - 15), int(my + 2)), (int(head_cx + 15), int(my + 2))], fill=(75, 24, 32, 255), width=5)
        return
    syllable = abs(math.sin(t * 14.0)) * 0.72 + abs(math.cos(t * 7.5)) * 0.28
    max_h = 34 if emo in ("shout", "angry", "roast") else 24
    mh = max(6, int(max_h * syllable))
    mw = 20 if syllable < 0.35 else 28
    d.rounded_rectangle([int(head_cx - mw), int(my - mh // 2), int(head_cx + mw), int(my + mh // 2)], radius=max(4, mh // 2), fill=(145, 24, 38, 255), outline=(14, 12, 18, 255), width=3)
    if mh >= 11:
        d.ellipse([int(head_cx - 11), int(my + 2), int(head_cx + 11), int(my + mh // 2 + 1)], fill=_shade(skin, 0.80))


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
    punch_pose = emo in ("shout", "angry", "roast") and speaking
    squash = 1.0 + (math.sin(t * 11.0) * 0.05 if (speaking and emo in ("funny", "comedy", "roast", "shout")) else 0.0)
    bob = int(round(math.sin(t * 5.6) * (8.0 if speaking else 2.5)))
    gesture = math.sin(t * 4.4) * 20.0

    outfit = pick_outfit_color(profile, location) if callable(pick_outfit_color) else profile["outfit_room"]
    accent = profile["accent"]
    skin = profile["skin"]
    hair = profile["hair"]
    outline_w = int(profile.get("outline_width", 5))
    outline = (10, 11, 18, 255)

    # 1. Legs layer
    if callable(draw_legs_layer):
        draw_legs_layer(d, w, h, bob, outfit, accent, outline_width=outline_w)

    # 2. Outfit / torso layer
    torso_top = int(h * 0.43 + bob)
    torso_bot = int(h * 0.90)
    if callable(draw_outfit_layer):
        draw_outfit_layer(d, w, torso_top, torso_bot, outfit, accent, outline_width=outline_w)
    else:
        d.rounded_rectangle([int(w * 0.30), torso_top, int(w * 0.70), torso_bot], radius=44, fill=outfit, outline=outline, width=outline_w)

    # 3. Arms + hands layer (कंधे से जुड़ा हुआ मोशन)
    shoulder_y = torso_top + 18
    l_shoulder = (w * 0.32, shoulder_y)
    l_hand_x = w * 0.21 + (gesture * 0.35 if speaking else 0)
    l_hand_y = shoulder_y + (95 if emo in ("angry", "shout", "serious_rough") else 120)
    d.line([(int(l_shoulder[0]), int(l_shoulder[1])), (int(l_hand_x), int(l_hand_y))], fill=outline, width=38)
    d.line([(int(l_shoulder[0]), int(l_shoulder[1])), (int(l_hand_x), int(l_hand_y))], fill=outfit, width=30)
    if callable(draw_hand_layer):
        draw_hand_layer(
            d,
            l_hand_x,
            l_hand_y,
            skin,
            t,
            side=-1,
            speaking=speaking,
            punch_pose=False,
            outline_width=outline_w,
            shoulder=(l_hand_x + 8, l_hand_y - 18),
        )

    r_shoulder = (w * 0.68, shoulder_y)
    r_hand_x = w * 0.79 - (gesture * 0.45 if speaking else 0)
    r_hand_y = shoulder_y - (42 if punch_pose else (72 if speaking else 120))
    d.line([(int(r_shoulder[0]), int(r_shoulder[1])), (int(r_hand_x), int(r_hand_y))], fill=outline, width=38)
    d.line([(int(r_shoulder[0]), int(r_shoulder[1])), (int(r_hand_x), int(r_hand_y))], fill=outfit, width=30)
    if callable(draw_hand_layer):
        draw_hand_layer(
            d,
            r_hand_x,
            r_hand_y,
            skin,
            t + 0.4,
            side=1,
            speaking=speaking,
            punch_pose=punch_pose,
            outline_width=outline_w,
            shoulder=(r_hand_x - 8, r_hand_y - 18),
        )

    # 4. Head + face
    head_cx = w * 0.50
    head_cy = int(h * 0.27 + bob)
    d.rectangle([int(head_cx - 24), int(head_cy + 58), int(head_cx + 24), int(torso_top + 14)], fill=_shade(skin, 0.88))
    rx = max(12.0, 74.0 * squash)
    ry = max(12.0, 82.0 / squash)
    d.ellipse([int(head_cx - rx), int(head_cy - ry), int(head_cx + rx), int(head_cy + ry)], fill=skin, outline=outline, width=outline_w)

    # 5. Hair layer
    if callable(draw_hair_layer):
        draw_hair_layer(d, head_cx, head_cy, hair, accent, profile.get("hair_style", "crew_cut"), profile["is_lead"], t, outline_width=outline_w)

    _draw_eyes_and_brows(d, head_cx, head_cy, emo, t, speaking)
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
