from typing import Dict, Tuple


def _clamp_rgba(rgba: Tuple[int, int, int, int]) -> Tuple[int, int, int, int]:
    r, g, b, a = rgba
    return (
        max(0, min(255, int(r))),
        max(0, min(255, int(g))),
        max(0, min(255, int(b))),
        max(0, min(255, int(a))),
    )


def _shade(rgba: Tuple[int, int, int, int], factor: float, alpha: int = None) -> Tuple[int, int, int, int]:
    r, g, b, a = _clamp_rgba(rgba)
    return (
        max(0, min(255, int(r * factor))),
        max(0, min(255, int(g * factor))),
        max(0, min(255, int(b * factor))),
        a if alpha is None else max(0, min(255, int(alpha))),
    )


def _draw_outlined_poly(d, pts, fill, outline, width: int) -> None:
    pts_int = [(int(round(x)), int(round(y))) for x, y in pts]
    d.polygon(pts_int, fill=fill)
    n = len(pts_int)
    w = max(3, int(width))
    for i in range(n):
        p1 = pts_int[i]
        p2 = pts_int[(i + 1) % n]
        d.line([p1, p2], fill=outline, width=w)
        d.ellipse([p1[0] - w // 2, p1[1] - w // 2, p1[0] + w // 2, p1[1] + w // 2], fill=outline)


def pick_outfit_color(profile: Dict, location: str) -> Tuple[int, int, int, int]:
    loc = (location or "room").strip().lower()
    key_map = {
        "room": "outfit_room",
        "village": "outfit_village",
        "school": "outfit_school",
        "market": "outfit_street",
        "street": "outfit_street",
        "rain_night": "outfit_night",
        "night": "outfit_night",
    }
    key = key_map.get(loc, "outfit_room")
    chosen = profile.get(key) or profile.get("outfit_room") or (36, 32, 54, 255)
    return _clamp_rgba(chosen)


def draw_outfit_layer(
    d,
    w: int,
    torso_top: int,
    torso_bot: int,
    outfit: Tuple[int, int, int, int],
    accent: Tuple[int, int, int, int],
    outline_width: int = 5,
) -> None:
    outfit_rgba = _clamp_rgba(outfit)
    accent_rgba = _clamp_rgba(accent)
    outline = (12, 13, 20, 255)
    ow = max(4, int(outline_width))

    # 1. कंधे-से-कमर नेचुरल टेपर
    torso_pts = [
        (w * 0.33, torso_top + 10),
        (w * 0.50, torso_top - 2),
        (w * 0.67, torso_top + 10),
        (w * 0.63, torso_bot - 14),
        (w * 0.50, torso_bot),
        (w * 0.37, torso_bot - 14),
    ]
    _draw_outlined_poly(d, torso_pts, outfit_rgba, outline, ow)

    # 2. बाईं तरफ़ साफ़ शेडिंग
    shade_panel = [
        (w * 0.34, torso_top + 14),
        (w * 0.43, torso_top + 12),
        (w * 0.42, torso_bot - 22),
        (w * 0.375, torso_bot - 16),
    ]
    d.polygon(
        [(int(x), int(y)) for x, y in shade_panel],
        fill=_shade(outfit_rgba, 0.78, 160),
    )

    # 3. सिंपल राउंड/क्रू कॉलर
    collar_pts = [
        (w * 0.43, torso_top + 2),
        (w * 0.50, torso_top + 32),
        (w * 0.57, torso_top + 2),
        (w * 0.535, torso_top + 2),
        (w * 0.50, torso_top + 20),
        (w * 0.465, torso_top + 2),
    ]
    _draw_outlined_poly(d, collar_pts, _shade(accent_rgba, 0.72), outline, max(3, ow - 1))

    # 4. हल्की सेंटर सीम लाइन
    d.line(
        [(int(w * 0.50), int(torso_top + 32)), (int(w * 0.50), int(torso_bot - 10))],
        fill=outline,
        width=max(2, ow // 2),
    )
