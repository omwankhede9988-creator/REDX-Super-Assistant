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
    hair_rgba = _clamp_rgba(hair)
    accent_rgba = _clamp_rgba(accent)
    outline = (10, 11, 18, 255)
    ow = max(4, int(outline_width))

    sway = math.sin(t * 3.6) * 4.5
    shadow_col = _shade(hair_rgba, 0.72)
    rim_col = (
        max(75, min(230, int(hair_rgba[0] * 1.8 + 42))),
        max(75, min(230, int(hair_rgba[1] * 1.8 + 46))),
        max(90, min(245, int(hair_rgba[2] * 1.8 + 64))),
        235,
    )

    if is_lead or hair_style == "spiky_lead":
        # 1. पीछे के बड़े स्पाइक्स (कदम-दर-कदम, उलझे हुए नहीं)
        back_spikes = [
            (head_cx - 84, head_cy - 10),
            (head_cx - 72, head_cy - 98 + sway * 0.8),
            (head_cx - 44, head_cy - 58),
            (head_cx - 28, head_cy - 114 + sway),
            (head_cx + 2, head_cy - 70),
            (head_cx + 24, head_cy - 118 + sway),
            (head_cx + 48, head_cy - 64),
            (head_cx + 76, head_cy - 96 + sway * 0.8),
            (head_cx + 84, head_cy - 10),
        ]
        _draw_outlined_poly(d, back_spikes, shadow_col, outline, ow + 1)

        # 2. सामने की क्राउन लेयर (साफ़ वॉल्यूम)
        crown_poly = [
            (head_cx - 76, head_cy - 28),
            (head_cx - 56, head_cy - 76 + sway * 0.5),
            (head_cx - 18, head_cy - 84 + sway * 0.5),
            (head_cx + 18, head_cy - 84 + sway * 0.5),
            (head_cx + 58, head_cy - 74 + sway * 0.5),
            (head_cx + 76, head_cy - 28),
        ]
        _draw_outlined_poly(d, crown_poly, hair_rgba, outline, ow)

        # 3. माथे पर आने वाले 3 शार्प बैंग्स (आँखों से ऊपर रुकते हुए)
        bangs = [
            [(head_cx - 64, head_cy - 14), (head_cx - 42, head_cy + 14 + sway * 0.3), (head_cx - 22, head_cy - 14)],
            [(head_cx - 16, head_cy - 14), (head_cx + 4, head_cy + 10 + sway * 0.3), (head_cx + 24, head_cy - 14)],
            [(head_cx + 26, head_cy - 14), (head_cx + 48, head_cy + 15 + sway * 0.3), (head_cx + 66, head_cy - 14)],
        ]
        for b in bangs:
            _draw_outlined_poly(d, b, hair_rgba, outline, max(3, ow - 1))

        # 4. हेडबैंड + मेटल प्लेट
        band_box = [int(head_cx - 73), int(head_cy - 34), int(head_cx + 73), int(head_cy - 14)]
        d.rounded_rectangle(band_box, radius=6, fill=accent_rgba, outline=outline, width=max(3, ow - 1))
        plate_box = [int(head_cx - 28), int(head_cy - 32), int(head_cx + 28), int(head_cy - 16)]
        d.rounded_rectangle(plate_box, radius=4, fill=(196, 206, 224, 255), outline=outline, width=2)

        # 5. हल्का anime rim highlight
        d.line(
            [(int(head_cx - 52), int(head_cy - 66 + sway * 0.5)), (int(head_cx + 46), int(head_cy - 66 + sway * 0.5))],
            fill=rim_col,
            width=3,
        )
        return

    if hair_style == "long_side_sweep":
        d.pieslice(
            [int(head_cx - 82), int(head_cy - 98), int(head_cx + 82), int(head_cy + 24)],
            start=180,
            end=360,
            fill=hair_rgba,
            outline=outline,
            width=ow,
        )
        for side in (-1, 1):
            strand = [
                (head_cx + side * 62, head_cy - 22),
                (head_cx + side * 88, head_cy + 88 + sway),
                (head_cx + side * 42, head_cy + 62),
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

    # साफ़ शॉर्ट क्रू/anime कट
    d.pieslice(
        [int(head_cx - 78), int(head_cy - 92), int(head_cx + 78), int(head_cy + 16)],
        start=180,
        end=360,
        fill=hair_rgba,
        outline=outline,
        width=ow,
    )
    bangs = [
        [(head_cx - 58, head_cy - 18), (head_cx - 34, head_cy + 6), (head_cx - 12, head_cy - 18)],
        [(head_cx - 6, head_cy - 18), (head_cx + 18, head_cy + 8), (head_cx + 42, head_cy - 18)],
    ]
    for b in bangs:
        _draw_outlined_poly(d, b, shadow_col, outline, max(3, ow - 1))
    d.arc(
        [int(head_cx - 66), int(head_cy - 78), int(head_cx + 66), int(head_cy + 6)],
        start=205,
        end=330,
        fill=rim_col,
        width=3,
    )
