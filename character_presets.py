import hashlib
import re
from typing import Dict, Tuple

LEAD_ALIASES = {
    "redx", "redex", "redix", "redux",
    "a1 redx", "a1 radix", "a1 killu", "a1killu",
    "रेडिक्स", "रेडक्स",
}

FEMALE_NAME_HINTS = {
    "रिया", "riya", "पूजा", "pooja", "नेहा", "neha", "प्रिया", "priya",
    "अंजलि", "anjali", "काव्या", "kavya", "मीरा", "meera", "दीदी", "बहन",
    "मां", "माँ", "दादी", "नानी", "girl", "woman", "lady",
}

ELDER_NAME_HINTS = {
    "दादा", "नाना", "दादी", "नानी", "बुढ़ा", "बूढ़ा", "बुज़ुर्ग", "मास्टर", "गुरुजी",
}

PRESETS: Dict[str, Dict] = {
    "redx_lead": {
        "label": "रेडिक्स",
        "is_lead": True,
        "gender": "male",
        "hair_style": "spiky_lead",
        "outline_width": 5,
        "skin": (235, 178, 146, 255),
        "hair": (20, 18, 30, 255),
        "accent": (236, 64, 92, 255),
        "outfits": {
            "room": (36, 32, 54, 255),
            "village": (58, 86, 64, 255),
            "school": (38, 60, 96, 255),
            "rain_night": (28, 30, 56, 255),
            "market": (52, 48, 72, 255),
        },
        "default_punch": "fist_raise",
    },
    "female_cast": {
        "label": "सेकंडरी (महिला)",
        "is_lead": False,
        "gender": "female",
        "hair_style": "long_side_sweep",
        "outline_width": 5,
        "skin": (238, 188, 162, 255),
        "hair": (32, 22, 34, 255),
        "accent": (196, 86, 255, 255),
        "outfits": {
            "room": (118, 56, 126, 255),
            "village": (164, 94, 118, 255),
            "school": (56, 78, 124, 255),
            "rain_night": (66, 48, 108, 255),
            "market": (146, 74, 102, 255),
        },
        "default_punch": "shock_lean",
    },
    "elder_cast": {
        "label": "बुज़ुर्ग किरदार",
        "is_lead": False,
        "gender": "elder",
        "hair_style": "receding_wispy",
        "outline_width": 5,
        "skin": (208, 162, 134, 255),
        "hair": (182, 188, 202, 255),
        "accent": (245, 168, 42, 255),
        "outfits": {
            "room": (92, 82, 68, 255),
            "village": (218, 212, 196, 255),
            "school": (74, 78, 92, 255),
            "rain_night": (62, 64, 82, 255),
            "market": (122, 102, 76, 255),
        },
        "default_punch": "stern_point",
    },
    "male_cast": {
        "label": "सेकंडरी (पुरुष)",
        "is_lead": False,
        "gender": "male",
        "hair_style": "crew_cut",
        "outline_width": 5,
        "skin": (222, 170, 138, 255),
        "hair": (26, 24, 34, 255),
        "accent": (56, 196, 248, 255),
        "outfits": {
            "room": (46, 56, 82, 255),
            "village": (118, 92, 58, 255),
            "school": (42, 66, 102, 255),
            "rain_night": (34, 42, 74, 255),
            "market": (64, 62, 82, 255),
        },
        "default_punch": "reaction_snap",
    },
}

SCENE_MOOD_STYLES: Dict[str, Dict] = {
    "room": {
        "top": (36, 28, 34, 255),
        "bottom": (72, 54, 48, 255),
        "rim": (255, 204, 124, 140),
        "camera_mode": "center_push",
    },
    "school": {
        "top": (28, 36, 58, 255),
        "bottom": (56, 68, 98, 255),
        "rim": (120, 205, 255, 130),
        "camera_mode": "left_cut",
    },
    "village": {
        "top": (48, 122, 174, 255),
        "bottom": (142, 176, 102, 255),
        "rim": (255, 224, 140, 140),
        "camera_mode": "right_cut",
    },
    "rain_night": {
        "top": (12, 16, 38, 255),
        "bottom": (34, 28, 66, 255),
        "rim": (196, 92, 235, 190),
        "camera_mode": "punch_zoom",
    },
    "market": {
        "top": (38, 74, 124, 255),
        "bottom": (116, 94, 76, 255),
        "rim": (255, 178, 86, 150),
        "camera_mode": "center_push",
    },
}


def resolve_character_preset(speaker: str, line_text: str = "") -> Dict:
    raw = re.sub(r"\s+", " ", (speaker or "").strip())
    low = raw.lower()
    ctx_low = (line_text or "").lower()

    if not low or low in LEAD_ALIASES or any(
        tok in low for tok in ("redx", "redex", "redix", "redux", "रेडिक्स", "रेडक्स")
    ):
        preset = dict(PRESETS["redx_lead"])
        preset["label"] = "रेडिक्स"
        preset["preset_key"] = "redx_lead"
        return preset

    if any(tok in low for tok in ELDER_NAME_HINTS):
        preset = dict(PRESETS["elder_cast"])
        preset["label"] = raw
        preset["preset_key"] = "elder_cast"
        return preset

    is_female = (low in FEMALE_NAME_HINTS) or any(
        tok in low for tok in ("riya", "पूजा", "नेहा", "प्रिया", "अंजलि", "काव्या", "मीरा", "दीदी", "बहन", "मां", "माँ")
    ) or any(tok in ctx_low for tok in ("लड़की", "महिला", "girl", "woman"))

    if is_female:
        preset = dict(PRESETS["female_cast"])
        preset["label"] = raw
        preset["preset_key"] = "female_cast"
        return preset

    h = int(hashlib.md5(low.encode("utf-8")).hexdigest(), 16)
    accents = [
        (56, 196, 248, 255),
        (245, 168, 42, 255),
        (74, 218, 148, 255),
        (255, 118, 86, 255),
    ]
    preset = dict(PRESETS["male_cast"])
    preset["label"] = raw
    preset["preset_key"] = "male_cast"
    preset["accent"] = accents[h % len(accents)]
    return preset


def resolve_scene_style(location: str) -> Tuple[str, Dict]:
    loc = (location or "room").lower()
    if any(k in loc for k in ("rain", "night", "ghost", "भूत", "बारिश", "रात")):
        key = "rain_night"
    elif any(k in loc for k in ("school", "class", "स्कूल", "क्लास")):
        key = "school"
    elif any(k in loc for k in ("village", "farm", "गांव", "गाँव", "खेत")):
        key = "village"
    elif any(k in loc for k in ("market", "street", "बाज़ार", "सड़क")):
        key = "market"
    else:
        key = "room"
    return key, dict(SCENE_MOOD_STYLES[key])
