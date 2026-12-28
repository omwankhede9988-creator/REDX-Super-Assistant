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
    from character_presets import resolve_character_preset, resolve_scene_style
except Exception:
    resolve_character_preset = None
    resolve_scene_style = None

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

    if is_lead:
        profile = {
            "label": "रेडिक्स",
            "is_lead": True,
            "gender": "male",
            "hair_style": "spiky_lead",
            "outline_width": 5,
            "skin": (235, 178, 146, 255),
            "hair": (22, 18, 30, 255),
            "accent": (236, 64, 92, 255),
            "outfit_room": (36, 32, 54, 255),
            "outfit_village": (58, 86, 64, 255),
            "outfit_school": (38, 60, 96, 255),
            "outfit_street": (52, 48, 72, 255),
            "outfit_night": (28, 30, 56, 255),
        }
    else:
        h = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16)
        skins = [
            (238, 188, 158, 255),
            (218, 162, 130, 255),
            (190, 138, 112, 255),
        ]
        accents = [
            (188, 86, 255, 255),
            (250, 168, 42, 255),
            (56, 196, 248, 255),
            (62, 214, 128, 255),
        ]
        profile = {
            "label": (speaker or "किरदार").strip(),
            "is_lead": False,
            "gender": "male",
            "hair_style": "crew_cut",
            "outline_width": 5,
            "skin": skins[h % len(skins)],
            "hair": (32 + (h % 35), 24 + ((h >> 3) % 30), 42 + ((h >> 6) % 30), 255),
            "accent": accents[(h >> 9) % len(accents)],
            "outfit_room": (46, 50, 74, 255),
            "outfit_village": (118, 92, 58, 255),
            "outfit_school": (42, 66, 102, 255),
            "outfit_street": (64, 62, 82, 255),
            "outfit_night": (34, 42, 74, 255),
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
    if any(k in loc for k in ("rain", "night", "ghost", "भूत", "बारिश", "रात")):
        return profile.get("outfit_night", profile["outfit_room"])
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
    punch_pose: bool = False,
) -> None:
    outline = (10, 11, 18, 255)
    if punch_pose and side == 1:
        d.ellipse([int(hx - 22), int(hy - 22), int(hx + 22), int(hy + 22)], fill=skin, outline=outline, width=5)
        return
    spread = (0.38 + 0.22 * math.sin(t * 8.0)) if speaking else 0.16
    for i in range(-1, 3):
        ang = (side * 0.45) + i * spread
        fx = hx + math.cos(ang) * 19
        fy = hy + math.sin(ang) * 19
        d.line([(int(hx), int(hy)), (int(fx), int(fy))], fill=outline, width=10)
        d.line([(int(hx), int(hy)), (int(fx), int(fy))], fill=skin, width=5)
    d.ellipse([int(hx - 15), int(hy - 15), int(hx + 15), int(hy + 15)], fill=skin, outline=outline, width=4)


def _draw_hair_style(
    d: ImageDraw.ImageDraw,
    head_cx: float,
    head_cy: float,
    hair: Tuple[int, int, int, int],
    accent: Tuple[int, int, int, int],
    hair_style: str,
    is_lead: bool,
    t: float,
) -> None:
    sway = math.sin(t * 3.8) * 5.5
    rim = _shade(hair, 1.65)
    outline = (10, 11, 18, 255)
    if is_lead or hair_style == "spiky_lead":
        spikes = [
            (head_cx - 78, head_cy - 8),
            (head_cx - 66, head_cy - 94 + sway),
            (head_cx - 28, head_cy - 66),
            (head_cx - 6, head_cy - 110 + sway),
            (head_cx + 22, head_cy - 72),
            (head_cx + 56, head_cy - 98 + sway),
            (head_cx + 78, head_cy - 8),
        ]
        d.polygon(spikes, fill=hair, outline=outline)
        d.line(
            [(int(head_cx - 60), int(head_cy - 72 + sway * 0.7)), (int(head_cx - 6), int(head_cy - 92 + sway * 0.7))],
            fill=rim,
            width=3,
        )
        d.rounded_rectangle(
            [int(head_cx - 68), int(head_cy - 34), int(head_cx + 68), int(head_cy - 14)],
            radius=6,
            fill=accent,
        )
    elif hair_style == "long_side_sweep":
        d.pieslice(
            [int(head_cx - 82), int(head_cy - 96), int(head_cx + 82), int(head_cy + 26)],
            start=180,
            end=360,
            fill=hair,
            outline=outline,
        )
        for side in (-1, 1):
            d.polygon(
                [
                    (head_cx + side * 66, head_cy - 16),
                    (head_cx + side * 94, head_cy + 92 + sway),
                    (head_cx + side * 48, head_cy + 68),
                ],
                fill=hair,
                outline=outline,
            )
    else:
        d.pieslice(
            [int(head_cx - 78), int(head_cy - 92), int(head_cx + 78), int(head_cy + 18)],
            start=180,
            end=360,
            fill=hair,
            outline=outline,
        )
        d.arc(
            [int(head_cx - 68), int(head_cy - 82), int(head_cx + 68), int(head_cy + 10)],
            start=205,
            end=330,
            fill=rim,
            width=4,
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
        brow_tilt = 10.0
        brow_y_off = -10.0
    elif emo == "emotional":
        brow_tilt = -6.0
        brow_y_off = -4.0
    elif emo in ("funny", "comedy"):
        brow_y_off = -9.0 + math.sin(t * 9.5) * 3.0

    look_x = math.sin(t * 2.4) * (4.0 if speaking else 1.5)
    look_y = math.cos(t * 1.8) * 1.8

    for side, ex in ((-1, head_cx - 28), (1, head_cx + 28)):
        if blink:
            d.line([(int(ex - 14), int(head_cy + 2)), (int(ex + 14), int(head_cy + 2))], fill=(14, 15, 22, 255), width=5)
        else:
            eye_h = 26 if emo in ("shout", "angry", "roast") else (17 if emo == "emotional" else 22)
            d.ellipse(
                [int(ex - 14), int(head_cy - 8), int(ex + 14), int(head_cy - 8 + eye_h)],
                fill=(254, 254, 255, 255),
                outline=(12, 14, 22, 255),
                width=3,
            )
            px, py = ex + look_x, head_cy + 2 + look_y
            d.ellipse([int(px - 6.5), int(py - 5.5), int(px + 6.5), int(py + 6.5)], fill=(12, 14, 22, 255))
            d.ellipse([int(px - 4), int(py - 4), int(px + 1), int(py + 1)], fill=(255, 255, 255, 250))
            if emo == "emotional":
                d.ellipse([int(ex - 5), int(head_cy + 10), int(ex + 5), int(head_cy + 16)], fill=(120, 195, 255, 200))

        y0 = head_cy - 20 + brow_y_off - (side * brow_tilt * 0.5)
        y1 = head_cy - 20 + brow_y_off + (side * brow_tilt * 0.5)
        d.line([(int(ex - 18), int(y0)), (int(ex + 18), int(y1))], fill=(12, 14, 22, 255), width=6)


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
    my = head_cy + 40
    if not speaking:
        if emo in ("funny", "comedy"):
            d.arc([int(head_cx - 22), int(my - 10), int(head_cx + 22), int(my + 14)], start=15, end=165, fill=(75, 18, 28, 255), width=5)
        elif emo == "emotional":
            d.arc([int(head_cx - 16), int(my - 2), int(head_cx + 16), int(my + 14)], start=195, end=345, fill=(95, 36, 48, 255), width=4)
        else:
            d.line([(int(head_cx - 15), int(my + 2)), (int(head_cx + 15), int(my + 2))], fill=(75, 24, 32, 255), width=5)
        return

    syllable = abs(math.sin(t * 14.0)) * 0.72 + abs(math.cos(t * 7.5)) * 0.28
    max_h = 34 if emo in ("shout", "angry", "roast") else 24
    mh = max(6, int(max_h * syllable))
    mw = 20 if syllable < 0.35 else 28
    d.rounded_rectangle(
        [int(head_cx - mw), int(my - mh // 2), int(head_cx + mw), int(my + mh // 2)],
        radius=max(4, mh // 2),
        fill=(145, 24, 38, 255),
        outline=(14, 12, 18, 255),
        width=3,
    )
    if mh >= 11:
        d.rounded_rectangle(
            [int(head_cx - mw + 4), int(my - mh // 2 + 2), int(head_cx + mw - 4), int(my - mh // 2 + 8)],
            radius=2,
            fill=(248, 248, 252, 255),
        )
        d.ellipse([int(head_cx - 11), int(my + 2), int(head_cx + 11), int(my + mh // 2 + 1)], fill=_shade(skin, 0.80))


def render_scene_background(
    location: str = "village",
    crowd_density: int = 0,
    t: float = 0.0,
    size: Tuple[int, int] = (1280, 720),
):
    if not HAS_PIL:
        return None
    w, h = size
    if callable(resolve_scene_style):
        scene_key, style = resolve_scene_style(location)
        top_c, bot_c = style["top"], style["bottom"]
    else:
        loc = (location or "village").lower()
        if any(k in loc for k in ("rain", "night", "बारिश", "रात", "ghost", "भूत")):
            scene_key, top_c, bot_c = "rain_night", (12, 16, 38, 255), (34, 28, 66, 255)
        elif any(k in loc for k in ("village", "farm", "गांव", "गाँव", "खेत")):
            scene_key, top_c, bot_c = "village", (48, 122, 174, 255), (142, 176, 102, 255)
        elif any(k in loc for k in ("market", "street", "सड़क", "बाज़ार")):
            scene_key, top_c, bot_c = "market", (38, 74, 124, 255), (116, 94, 76, 255)
        elif any(k in loc for k in ("school", "स्कूल", "क्लास")):
            scene_key, top_c, bot_c = "school", (28, 36, 58, 255), (56, 68, 98, 255)
        else:
            scene_key, top_c, bot_c = "room", (36, 28, 34, 255), (72, 54, 48, 255)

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
        d.rounded_rectangle([140, 120, 320, 270], radius=10, fill=(54, 44, 48, 230), outline=(18, 16, 20, 255), width=4)
        d.rounded_rectangle([960, 120, 1140, 270], radius=10, fill=(64, 48, 56, 230), outline=(18, 16, 20, 255), width=4)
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
        d.rounded_rectangle([180, 110, w - 180, 340], radius=12, fill=(24, 46, 40, 235), outline=(86, 106, 98, 255), width=4)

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
    punch_pose = emo in ("shout", "angry", "roast") and speaking
    squash = 1.0 + (math.sin(t * 11.0) * 0.05 if (speaking and emo in ("funny", "comedy", "roast", "shout")) else 0.0)
    bob = int(round(math.sin(t * 5.6) * (8.0 if speaking else 2.5)))
    gesture = math.sin(t * 4.4) * 20.0
    outfit = _pick_outfit(profile, location)
    accent = profile["accent"]
    skin = profile["skin"]
    hair = profile["hair"]
    outline_w = int(profile.get("outline_width", 5))
    outline = (10, 11, 18, 255)

    d.ellipse([int(w * 0.24), int(h * 0.91), int(w * 0.76), int(h * 0.98)], fill=(0, 0, 0, 125))

    torso_top = int(h * 0.43 + bob)
    torso_bot = int(h * 0.94)
    d.rounded_rectangle([int(w * 0.30), torso_top, int(w * 0.70), torso_bot], radius=44, fill=outfit, outline=outline, width=outline_w)
    d.rounded_rectangle([int(w * 0.33), torso_top + 8, int(w * 0.42), torso_bot - 14], radius=18, fill=_shade(outfit, 1.32, 130))
    d.polygon([(int(w * 0.42), torso_top), (int(w * 0.50), torso_top + 68), (int(w * 0.58), torso_top)], fill=accent)

    shoulder_y = torso_top + 26
    l_hand_x = w * 0.21 + (gesture * 0.35 if speaking else 0)
    l_hand_y = shoulder_y + (95 if emo in ("angry", "shout", "serious_rough") else 120)
    d.line([(int(w * 0.32), shoulder_y), (int(l_hand_x), int(l_hand_y))], fill=outline, width=38)
    d.line([(int(w * 0.32), shoulder_y), (int(l_hand_x), int(l_hand_y))], fill=outfit, width=30)
    _draw_hand_with_fingers(d, l_hand_x, l_hand_y, skin, t, side=-1, speaking=speaking, punch_pose=False)

    r_hand_x = w * 0.79 - (gesture * 0.45 if speaking else 0)
    r_hand_y = shoulder_y - (42 if punch_pose else (72 if speaking else 120))
    d.line([(int(w * 0.68), shoulder_y), (int(r_hand_x), int(r_hand_y))], fill=outline, width=38)
    d.line([(int(w * 0.68), shoulder_y), (int(r_hand_x), int(r_hand_y))], fill=outfit, width=30)
    _draw_hand_with_fingers(d, r_hand_x, r_hand_y, skin, t + 0.4, side=1, speaking=speaking, punch_pose=punch_pose)

    head_cx = w * 0.50
    head_cy = int(h * 0.27 + bob)
    d.rectangle([int(head_cx - 24), int(head_cy + 58), int(head_cx + 24), int(torso_top + 14)], fill=_shade(skin, 0.88))

    rx = max(12.0, 74.0 * squash)
    ry = max(12.0, 82.0 / squash)
    d.ellipse([int(head_cx - rx), int(head_cy - ry), int(head_cx + rx), int(head_cy + ry)], fill=skin, outline=outline, width=outline_w)

    _draw_hair_style(d, head_cx, head_cy, hair, accent, profile.get("hair_style", "crew_cut"), profile["is_lead"], t)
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
