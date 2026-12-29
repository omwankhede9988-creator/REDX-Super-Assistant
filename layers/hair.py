import math
from typing import Tuple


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
    _ = accent
    hair_rgba = _clamp_rgba(hair)
    outline = (12, 13, 20, 255)
    ow = max(4, int(outline_width))

    sway = math.sin(t * 2.8) * 2.2
    shadow_col = _shade(hair_rgba, 0.74)
    rim_col = (
        max(70, min(225, int(hair_rgba[0] * 1.7 + 36))),
        max(70, min(225, int(hair_rgba[1] * 1.7 + 40))),
        max(82, min(238, int(hair_rgba[2] * 1.7 + 52))),
        220,
    )

    if is_lead or hair_style == "spiky_lead":
        # पीछे की वॉल्यूम लेयर (सिर के अंदर से एंकर)
        back_layer = [
            (head_cx - 74, head_cy - 10),
            (head_cx - 60, head_cy - 70 + sway * 0.6),
            (head_cx - 32, head_cy - 52),
            (head_cx - 12, head_cy - 84 + sway),
            (head_cx + 12, head_cy - 58),
            (head_cx + 36, head_cy - 82 + sway),
            (head_cx + 60, head_cy - 52),
            (head_cx + 74, head_cy - 10),
        ]
        _draw_outlined_poly(d, back_layer, shadow_col, outline, ow)

        # मुख्य क्राउन
        crown_poly = [
            (head_cx - 72, head_cy - 18),
            (head_cx - 48, head_cy - 66 + sway * 0.4),
            (head_cx - 10, head_cy - 74 + sway * 0.4),
            (head_cx + 22, head_cy - 72 + sway * 0.4),
            (head_cx + 54, head_cy - 64 + sway * 0.4),
            (head_cx + 72, head_cy - 18),
        ]
        _draw_outlined_poly(d, crown_poly, hair_rgba, outline, ow)

        # माथे पर साफ़ लटें (आँखों के ऊपर रुकती हुई)
        bangs = [
            [(head_cx - 60, head_cy - 16), (head_cx - 38, head_cy + 8 + sway * 0.2), (head_cx - 16, head_cy - 16)],
            [(head_cx - 12, head_cy - 16), (head_cx + 10, head_cy + 4 + sway * 0.2), (head_cx + 32, head_cy - 16)],
            [(head_cx + 34, head_cy - 16), (head_cx + 54, head_cy + 10 + sway * 0.2), (head_cx + 66, head_cy - 16)],
        ]
        for b in bangs:
            _draw_outlined_poly(d, b, hair_rgba, outline, max(3, ow - 1))

        # हल्की रिम लाइट
        d.line(
            [(int(head_cx - 44), int(head_cy - 58 + sway * 0.3)), (int(head_cx + 42), int(head_cy - 56 + sway * 0.3))],
            fill=rim_col,
            width=3,
        )
        return

    if hair_style == "long_side_sweep":
        d.pieslice(
            [int(head_cx - 76), int(head_cy - 88), int(head_cx + 76), int(head_cy + 18)],
            start=180,
            end=360,
            fill=hair_rgba,
            outline=outline,
            width=ow,
        )
        for side in (-1, 1):
            strand = [
                (head_cx + side * 56, head_cy - 18),
                (head_cx + side * 74, head_cy + 74 + sway),
                (head_cx + side * 38, head_cy + 52),
            ]
            _draw_outlined_poly(d, strand, shadow_col if side < 0 else hair_rgba, outline, ow)
        return

    if hair_style == "receding_wispy":
        d.pieslice(
            [int(head_cx - 68), int(head_cy - 80), int(head_cx + 68), int(head_cy + 8)],
            start=200,
            end=340,
            fill=shadow_col,
            outline=outline,
            width=ow,
        )
        d.arc(
            [int(head_cx - 72), int(head_cy - 30), int(head_cx + 72), int(head_cy + 18)],
            start=165,
            end=220,
            fill=rim_col,
            width=max(3, ow - 1),
        )
        return

    # साफ़ शॉर्ट नेचुरल कट
    d.pieslice(
        [int(head_cx - 74), int(head_cy - 84), int(head_cx + 74), int(head_cy + 14)],
        start=180,
        end=360,
        fill=hair_rgba,
        outline=outline,
        width=ow,
    )
    bangs = [
        [(head_cx - 52, head_cy - 16), (head_cx - 30, head_cy + 4), (head_cx - 10, head_cy - 16)],
        [(head_cx - 4, head_cy - 16), (head_cx + 18, head_cy + 6), (head_cx + 40, head_cy - 16)],
    ]
    for b in bangs:
        _draw_outlined_poly(d, b, shadow_col, outline, max(3, ow - 1))
    d.arc(
        [int(head_cx - 62), int(head_cy - 72), int(head_cx + 62), int(head_cy + 6)],
        start=205,
        end=330,
        fill=rim_col,
        width=3,
    )
