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
    # कैरेक्टर लॉक रखने के लिए डिफ़ॉल्ट आउटफ़िट फिक्स्ड रखें (लोकेशन बदलने पर कपड़ा न बदले)
    _ = location
    return _clamp_rgba(profile.get("outfit_room", (36, 32, 54, 255)))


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
    outline = (10, 11, 18, 255)
    ow = max(4, int(outline_width))

    # 1. कंधे-से-कमर टेपर वाली जैकेट/टॉर्सो शेप (बॉक्स नहीं)
    torso_pts = [
        (w * 0.33, torso_top + 10),   # बायाँ कंधा
        (w * 0.50, torso_top - 4),    # गर्दन के पास
        (w * 0.67, torso_top + 10),   # दायाँ कंधा
        (w * 0.63, torso_bot - 16),   # दाईं कमर/हिप
        (w * 0.50, torso_bot),        # निचला किनारा
        (w * 0.37, torso_bot - 16),   # बाईं कमर/हिप
    ]
    _draw_outlined_poly(d, torso_pts, outfit_rgba, outline, ow)

    # 2. बाईं तरफ़ हल्का शेडिंग पैनल (गहराई के लिए)
    shade_panel = [
        (w * 0.34, torso_top + 14),
        (w * 0.43, torso_top + 12),
        (w * 0.42, torso_bot - 22),
        (w * 0.375, torso_bot - 18),
    ]
    d.polygon(
        [(int(x), int(y)) for x, y in shade_panel],
        fill=_shade(outfit_rgba, 0.76, 170),
    )

    # 3. कॉलर / V-नेक एक्सेंट (साफ़ आउटलाइन के साथ)
    collar_pts = [
        (w * 0.42, torso_top + 2),
        (w * 0.50, torso_top + 66),
        (w * 0.58, torso_top + 2),
        (w * 0.53, torso_top + 2),
        (w * 0.50, torso_top + 38),
        (w * 0.47, torso_top + 2),
    ]
    _draw_outlined_poly(d, collar_pts, accent_rgba, outline, max(3, ow - 1))

    # 4. बीच की ज़िप / सिलाई लाइन
    d.line(
        [(int(w * 0.50), int(torso_top + 64)), (int(w * 0.50), int(torso_bot - 8))],
        fill=outline,
        width=max(2, ow // 2),
    )
