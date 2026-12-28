from typing import Dict, Tuple


def _shade(rgba: Tuple[int, int, int, int], factor: float, alpha: int = None) -> Tuple[int, int, int, int]:
    r, g, b, a = rgba
    return (
        max(0, min(255, int(r * factor))),
        max(0, min(255, int(g * factor))),
        max(0, min(255, int(b * factor))),
        a if alpha is None else max(0, min(255, int(alpha))),
    )


def pick_outfit_color(profile: Dict, location: str) -> Tuple[int, int, int, int]:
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


def draw_outfit_layer(
    d,
    w: int,
    torso_top: int,
    torso_bot: int,
    outfit: Tuple[int, int, int, int],
    accent: Tuple[int, int, int, int],
    outline_width: int = 5,
) -> None:
    outline = (10, 11, 18, 255)
    ow = max(3, int(outline_width))
    d.rounded_rectangle(
        [int(w * 0.30), torso_top, int(w * 0.70), torso_bot],
        radius=44,
        fill=outfit,
        outline=outline,
        width=ow,
    )
    d.rounded_rectangle(
        [int(w * 0.33), torso_top + 8, int(w * 0.42), torso_bot - 14],
        radius=18,
        fill=_shade(outfit, 1.32, 130),
    )
    d.polygon(
        [(int(w * 0.42), torso_top), (int(w * 0.50), torso_top + 68), (int(w * 0.58), torso_top)],
        fill=accent,
    )
