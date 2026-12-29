import math
from typing import Optional, Tuple


def _clamp_rgba(rgba: Tuple[int, int, int, int]) -> Tuple[int, int, int, int]:
    r, g, b, a = rgba
    return (
        max(0, min(255, int(r))),
        max(0, min(255, int(g))),
        max(0, min(255, int(b))),
        max(0, min(255, int(a))),
    )


def _shade(rgba: Tuple[int, int, int, int], factor: float) -> Tuple[int, int, int, int]:
    r, g, b, a = _clamp_rgba(rgba)
    return (
        max(0, min(255, int(r * factor))),
        max(0, min(255, int(g * factor))),
        max(0, min(255, int(b * factor))),
        a,
    )


def draw_hand_layer(
    d,
    hx: float,
    hy: float,
    skin: Tuple[int, int, int, int],
    t: float,
    side: int,
    speaking: bool,
    punch_pose: bool = False,
    outline_width: int = 5,
    shoulder: Optional[Tuple[float, float]] = None,
) -> None:
    outline = (10, 11, 18, 255)
    skin_rgba = _clamp_rgba(skin)
    skin_shadow = _shade(skin_rgba, 0.82)
    nail_col = (252, 244, 240, 210)
    ow = max(4, int(outline_width))
    side_sign = -1.0 if side < 0 else 1.0

    # 1. कंधे से कलाई तक जुड़ा हुआ फोरआर्म (ताकि हाथ हवा में तैरता न दिखे)
    if shoulder is not None:
        sx, sy = float(shoulder[0]), float(shoulder[1])
        arm_w = max(14, ow * 3)
        d.line([(sx, sy), (hx, hy)], fill=outline, width=arm_w + ow)
        d.line([(sx, sy), (hx, hy)], fill=skin_shadow, width=arm_w)

    # 2. मुट्ठी वाला पोज़ (जुड़ा हुआ, बिना अलग चिपके बॉक्स के)
    if punch_pose and side_sign > 0:
        r = max(16, ow * 4)
        d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=outline)
        d.ellipse([hx - r + ow * 0.6, hy - r + ow * 0.6, hx + r - ow * 0.6, hy + r - ow * 0.6], fill=skin_rgba)
        # नकल्स की हल्की लकीर
        for k in (-1, 0, 1):
            ky = hy + k * (r * 0.35)
            d.line([(hx + r * 0.1, ky), (hx + r * 0.72, ky)], fill=outline, width=max(2, ow // 2))
        return

    # 3. हथेली का बेस (कलाई के पास थोड़ा चौड़ा)
    palm_rx = max(13, ow * 3)
    palm_ry = max(11, ow * 2.5)
    d.ellipse([hx - palm_rx, hy - palm_ry, hx + palm_rx, hy + palm_ry], fill=outline)
    d.ellipse(
        [hx - palm_rx + ow * 0.55, hy - palm_ry + ow * 0.55, hx + palm_rx - ow * 0.55, hy + palm_ry - ow * 0.55],
        fill=skin_rgba,
    )

    # 4. उँगलियाँ (मोड़ने/बोलने पर नेचुरल स्प्रेड)
    base_angle = (math.pi * 0.5) + side_sign * 0.22
    spread = (0.28 + 0.16 * math.sin(t * 7.5)) if speaking else 0.14
    finger_len = max(14, ow * 3.2)

    for idx in range(-1, 3):
        ang = base_angle + idx * spread
        fx = hx + math.cos(ang) * finger_len
        fy = hy + math.sin(ang) * finger_len

        d.line([(hx, hy), (fx, fy)], fill=outline, width=max(8, ow * 2))
        d.line([(hx, hy), (fx, fy)], fill=skin_rgba, width=max(4, ow))

        if speaking:
            nx = hx + math.cos(ang) * (finger_len + 2)
            ny = hy + math.sin(ang) * (finger_len + 2)
            d.ellipse([nx - 2.5, ny - 2.5, nx + 2.5, ny + 2.5], fill=nail_col)

    # 5. अंगूठा (साइड के हिसाब से अंदर की तरफ)
    thumb_ang = (math.pi * 0.35) - side_sign * 0.65
    tx = hx + math.cos(thumb_ang) * (finger_len * 0.72)
    ty = hy + math.sin(thumb_ang) * (finger_len * 0.72)
    d.line([(hx, hy), (tx, ty)], fill=outline, width=max(8, ow * 2))
    d.line([(hx, hy), (tx, ty)], fill=skin_shadow, width=max(4, ow))
