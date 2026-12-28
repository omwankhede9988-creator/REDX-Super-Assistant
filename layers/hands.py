import math
from typing import Tuple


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
) -> None:
    outline = (10, 11, 18, 255)
    nail_col = (252, 244, 240, 220)
    ow = max(3, int(outline_width))

    if punch_pose and side == 1:
        d.ellipse([int(hx - 22), int(hy - 22), int(hx + 22), int(hy + 22)], fill=skin, outline=outline, width=ow)
        d.rounded_rectangle([int(hx - 14), int(hy - 12), int(hx + 14), int(hy + 12)], radius=6, fill=skin, outline=outline, width=3)
        return

    spread = (0.38 + 0.22 * math.sin(t * 8.0)) if speaking else 0.16
    for i in range(-1, 3):
        ang = (side * 0.45) + i * spread
        fx = hx + math.cos(ang) * 19
        fy = hy + math.sin(ang) * 19
        d.line([(int(hx), int(hy)), (int(fx), int(fy))], fill=outline, width=10)
        d.line([(int(hx), int(hy)), (int(fx), int(fy))], fill=skin, width=5)
        # Subtle nail tip
        nx = hx + math.cos(ang) * 21
        ny = hy + math.sin(ang) * 21
        d.ellipse([int(nx - 3), int(ny - 3), int(nx + 3), int(ny + 3)], fill=nail_col)

    d.ellipse([int(hx - 15), int(hy - 15), int(hx + 15), int(hy + 15)], fill=skin, outline=outline, width=max(3, ow - 1))
