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

    sway = math.sin(t * 3.2) * 3.5
    shadow_col = _shade(hair_rgba, 0.74)
    rim_col = (
        max(70, min(225, int(hair_rgba[0] * 1.7 + 36))),
        max(70, min(225, int(hair_rgba[1] * 1.7 + 40))),
        max(82, min(238, int(hair_rgba[2] * 1.7 + 52))),
        220,
    )

    if is_lead or hair_style == "spiky_lead":
        # पीछे की हल्की वॉल्यूम लेयर
        back_layer = [
            (head_cx - 80, head_cy - 8),
            (head_cx - 66, head_cy - 82 + sway * 0.7),
            (head_cx - 38, head_cy - 54),
            (head_cx - 20, head_cy - 96 + sway),
            (head_cx + 8, head_cy - 60),
            (head_cx + 34, head_cy - 94 + sway),
            (head_cx + 66, head_cy - 54),
            (head_cx + 80, head_cy - 8),
        ]
        _draw_outlined_poly(d, back_layer, shadow_col, outline, ow + 1)

        # मुख्य क्राउन
        crown_poly = [
            (head_cx - 76, head_cy - 22),
            (head_cx - 52, head_cy - 72 + sway * 0.5),
            (head_cx - 12, head_cy - 80 + sway * 0.5),
            (head_cx + 24, head_cy - 78 + sway * 0.5),
            (head_cx + 60, head_cy - 68 + sway * 0.5),
            (head_cx + 76, head_cy - 22),
        ]
        _draw_outlined_poly(d, crown_poly, hair_rgba, outline, ow)

        # माथे पर नेचुरल लटें (आँखों के ऊपर रुकती हुई)
        bangs = [
            [(head_cx - 64, head_cy - 18), (head_cx - 40, head_cy + 12 + sway * 0.25), (head_cx - 18, head_cy - 18)],
            [(head_cx - 12, head_cy - 18), (head_cx + 12, head_cy + 6 + sway * 0.25), (head_cx + 34, head_cy - 18)],
            [(head_cx + 36, head_cy - 18), (head_cx + 58, head_cy + 14 + sway * 0.25), (head_cx + 70, head_cy - 18)],
        ]
        for b in bangs:
            _draw_outlined_poly(d, b, hair_rgba, outline, max(3, ow - 1))

        # हल्की रिम लाइट
        d.line(
            [(int(head_cx - 48), int(head_cy - 62 + sway * 0.4)), (int(head_cx + 44), int(head_cy - 60 + sway * 0.4))],
            fill=rim_col,
            width=3,
        )
        return

    if hair_style == "long_side_sweep":
        d.pieslice(
            [int(head_cx - 82), int(head_cy - 96), int(head_cx + 82), int(head_cy + 22)],
            start=180,
            end=360,
            fill=hair_rgba,
            outline=outline,
            width=ow,
        )
        for side in (-1, 1):
            strand = [
                (head_cx + side * 62, head_cy - 20),
                (head_cx + side * 84, head_cy + 82 + sway),
                (head_cx + side * 42, head_cy + 58),
            ]
            _draw_outlined_poly(d, strand, shadow_col if side < 0 else hair_rgba, outline, ow)
        return

    if hair_style == "receding_wispy":
        d.pieslice(
            [int(head_cx - 70), int(head_cy - 84), int(head_cx + 70), int(head_cy + 8)],
            start=200,
            end=340,
            fill=shadow_col,
            outline=outline,
            width=ow,
        )
        d.arc(
            [int(head_cx - 76), int(head_cy - 32), int(head_cx + 76), int(head_cy + 20)],
            start=165,
            end=220,
            fill=rim_col,
            width=max(3, ow - 1),
        )
        return

    # साफ़ शॉर्ट नेचुरल कट
    d.pieslice(
        [int(head_cx - 78), int(head_cy - 90), int(head_cx + 78), int(head_cy + 16)],
        start=180,
        end=360,
        fill=hair_rgba,
        outline=outline,
        width=ow,
    )
    bangs = [
        [(head_cx - 56, head_cy - 18), (head_cx - 32, head_cy + 6), (head_cx - 10, head_cy - 18)],
        [(head_cx - 4, head_cy - 18), (head_cx + 20, head_cy + 8), (head_cx + 44, head_cy - 18)],
    ]
    for b in bangs:
        _draw_outlined_poly(d, b, shadow_col, outline, max(3, ow - 1))
    d.arc(
        [int(head_cx - 66), int(head_cy - 76), int(head_cx + 66), int(head_cy + 6)],
        start=205,
        end=330,
        fill=rim_col,
        width=3,
    )
