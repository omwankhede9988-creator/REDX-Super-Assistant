import math
from typing import Tuple


def _shade(rgba: Tuple[int, int, int, int], factor: float) -> Tuple[int, int, int, int]:
    r, g, b, a = rgba
    return (
        max(0, min(255, int(r * factor))),
        max(0, min(255, int(g * factor))),
        max(0, min(255, int(b * factor))),
        a,
    )


def draw_hair_layer(
    d,
    head_cx: float,
    head_cy: float,
    hair: Tuple[int, int, int, int],
    accent: Tuple[int, int, int, int],
    hair_style: str,
    is_lead: bool,
    t: float,
    outline_width: int = 5,
) -> None:
    sway = math.sin(t * 3.8) * 5.5
    rim = _shade(hair, 1.65)
    outline = (10, 11, 18, 255)
    ow = max(3, int(outline_width))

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
    elif hair_style == "receding_wispy":
        d.pieslice(
            [int(head_cx - 72), int(head_cy - 86), int(head_cx + 72), int(head_cy + 6)],
            start=200,
            end=340,
            fill=hair,
            outline=outline,
        )
        d.arc(
            [int(head_cx - 78), int(head_cy - 34), int(head_cx + 78), int(head_cy + 22)],
            start=160,
            end=220,
            fill=rim,
            width=max(3, ow - 1),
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
