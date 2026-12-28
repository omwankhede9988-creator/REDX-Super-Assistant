from typing import Tuple


def draw_legs_layer(
    d,
    w: int,
    h: int,
    bob: int,
    outfit: Tuple[int, int, int, int],
    accent: Tuple[int, int, int, int],
    outline_width: int = 5,
) -> None:
    outline = (10, 11, 18, 255)
    ow = max(3, int(outline_width))
    shoe_col = (20, 22, 30, 255)

    # Ground shadow
    d.ellipse([int(w * 0.24), int(h * 0.91), int(w * 0.76), int(h * 0.98)], fill=(0, 0, 0, 125))

    leg_top = int(h * 0.76 + bob)
    leg_bot = int(h * 0.94)
    for lx0, lx1 in ((int(w * 0.35), int(w * 0.47)), (int(w * 0.53), int(w * 0.65))):
        d.rounded_rectangle([lx0, leg_top, lx1, leg_bot], radius=14, fill=outfit, outline=outline, width=ow)
        d.rounded_rectangle([lx0 - 4, leg_bot - 18, lx1 + 4, leg_bot + 6], radius=10, fill=shoe_col, outline=outline, width=max(3, ow - 1))
        d.line([(lx0 + 4, leg_bot - 6), (lx1 - 4, leg_bot - 6)], fill=accent, width=3)
