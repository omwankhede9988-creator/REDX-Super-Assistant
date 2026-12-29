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

    # 1. कोहनी/कंधे से कलाई तक जुड़ा हुआ फोरआर्म
    if shoulder is not None:
        sx, sy = float(shoulder[0]), float(shoulder[1])
        arm_w = int(max(14, ow * 3))
        d.line([(sx, sy), (hx, hy)], fill=outline, width=arm_w + ow)
        d.line([(sx, sy), (hx, hy)], fill=skin_shadow, width=arm_w)

    # 2. मुट्ठी वाला पोज़
    if punch_pose and side_sign > 0:
        r = int(max(16, ow * 4))
        inset = int(round(ow * 0.6))
        d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=outline)
        d.ellipse([hx - r + inset, hy - r + inset, hx + r - inset, hy + r - inset], fill=skin_rgba)
        for k in (-1, 0, 1):
            ky = hy + k * (r * 0.35)
            d.line([(hx + r * 0.1, ky), (hx + r * 0.72, ky)], fill=outline, width=max(2, ow // 2))
        return

    # 3. हथेली का बेस
    palm_rx = int(max(13, ow * 3))
    palm_ry = int(max(11, ow * 2.5))
    inset_x = int(round(ow * 0.55))
    inset_y = int(round(ow * 0.55))
    d.ellipse([hx - palm_rx, hy - palm_ry, hx + palm_rx, hy + palm_ry], fill=outline)
    d.ellipse(
        [hx - palm_rx + inset_x, hy - palm_ry + inset_y, hx + palm_rx - inset_x, hy + palm_ry - inset_y],
        fill=skin_rgba,
    )

    # 4. उँगलियाँ (हथेली के किनारे से जुड़ी हुई)
    base_angle = (math.pi * 0.5) + side_sign * 0.20
    spread = (0.24 + 0.12 * math.sin(t * 7.5)) if speaking else 0.12
    finger_len = max(12, ow * 2.6)
    f_out_w = int(max(8, ow * 2))
    f_in_w = int(max(4, ow))

    for idx in range(-1, 3):
        ang = base_angle + idx * spread
        fx0 = hx + math.cos(ang) * (palm_ry * 0.55)
        fy0 = hy + math.sin(ang) * (palm_ry * 0.55)
        fx = hx + math.cos(ang) * finger_len
        fy = hy + math.sin(ang) * finger_len

        d.line([(fx0, fy0), (fx, fy)], fill=outline, width=f_out_w)
        d.line([(fx0, fy0), (fx, fy)], fill=skin_rgba, width=f_in_w)

        if speaking:
            nx = hx + math.cos(ang) * (finger_len + 1.5)
            ny = hy + math.sin(ang) * (finger_len + 1.5)
            d.ellipse([nx - 2.2, ny - 2.2, nx + 2.2, ny + 2.2], fill=nail_col)

    # 5. अंगूठा
    thumb_ang = (math.pi * 0.35) - side_sign * 0.65
    tx0 = hx + side_sign * (palm_rx * 0.55)
    ty0 = hy
    tx = hx + math.cos(thumb_ang) * (finger_len * 0.68)
    ty = hy + math.sin(thumb_ang) * (finger_len * 0.68)
    d.line([(tx0, ty0), (tx, ty)], fill=outline, width=f_out_w)
    d.line([(tx0, ty0), (tx, ty)], fill=skin_shadow, width=f_in_w)
