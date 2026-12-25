import math
import os
from typing import Tuple
from PIL import Image, ImageDraw, ImageFilter, ImageFont


def _find_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for p in candidates:
        if os.path.isfile(p):
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _load_character_sprite(
    repo_root: str,
    speaker: str,
    size: Tuple[int, int] = (420, 520),
) -> Image.Image:
    key = (speaker or "REDX").strip().lower()
    candidates = [
        os.path.join(repo_root, "assets", "characters", f"{key}.png"),
        os.path.join(repo_root, "assets", "characters", "redx_main.png"),
        os.path.join(repo_root, "assets", "characters", "main.png"),
    ]
    for p in candidates:
        if os.path.isfile(p):
            try:
                img = Image.open(p).convert("RGBA")
                img.thumbnail(size, Image.Resampling.LANCZOS)
                canvas = Image.new("RGBA", size, (0, 0, 0, 0))
                ox = (size[0] - img.width) // 2
                oy = size[1] - img.height
                canvas.paste(img, (ox, oy), img)
                return canvas
            except Exception:
                pass

    # Fallback: stylized 2D silhouette when no sprite PNG is found
    w, h = size
    sprite = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(sprite)

    is_lead = key in ("redx", "redex", "redix", "redux", "रेडिक्स", "रेडक्स")
    cloak_color = (26, 28, 36, 255) if is_lead else (34, 48, 72, 255)
    trim_color = (235, 64, 52, 255) if is_lead else (245, 166, 35, 255)
    skin_color = (242, 198, 166, 255)
    hair_color = (18, 20, 28, 255)

    d.rounded_rectangle(
        [w * 0.24, h * 0.44, w * 0.76, h * 0.96],
        radius=48,
        fill=cloak_color,
        outline=trim_color,
        width=5,
    )
    d.polygon(
        [(w * 0.34, h * 0.44), (w * 0.50, h * 0.62), (w * 0.66, h * 0.44)],
        fill=trim_color,
    )
    d.ellipse(
        [w * 0.31, h * 0.14, w * 0.69, h * 0.48],
        fill=skin_color,
        outline=(18, 20, 28, 255),
        width=5,
    )

    spikes = [
        (w * 0.28, h * 0.24, w * 0.20, h * 0.12, w * 0.38, h * 0.18),
        (w * 0.40, h * 0.18, w * 0.44, h * 0.04, w * 0.52, h * 0.16),
        (w * 0.54, h * 0.17, w * 0.66, h * 0.05, w * 0.65, h * 0.21),
        (w * 0.64, h * 0.23, w * 0.78, h * 0.16, w * 0.70, h * 0.31),
    ]
    for pts in spikes:
        d.polygon(pts, fill=hair_color)

    d.rectangle(
        [w * 0.31, h * 0.22, w * 0.69, h * 0.29],
        fill=(35, 42, 58, 255),
        outline=(180, 190, 210, 255),
        width=3,
    )
    d.rectangle(
        [w * 0.43, h * 0.225, w * 0.57, h * 0.285],
        fill=(210, 216, 226, 255),
    )

    d.ellipse([w * 0.38, h * 0.31, w * 0.46, h * 0.36], fill=(18, 20, 28, 255))
    d.ellipse([w * 0.54, h * 0.31, w * 0.62, h * 0.36], fill=(18, 20, 28, 255))
    return sprite


def render_character_frame(
    repo_root: str,
    speaker: str,
    t: float,
    speaking: bool = True,
    emotion: str = "calm",
    size: Tuple[int, int] = (420, 520),
) -> Image.Image:
    base = _load_character_sprite(repo_root, speaker, size=size)
    w, h = base.size

    breath = math.sin(t * 4.2) * 7.0
    bob_y = int(round(math.sin(t * 6.5) * (6.0 if speaking else 2.5)))
    sway_x = int(round(math.cos(t * 3.1) * 5.0))

    aura = Image.new("RGBA", (w + 90, h + 90), (0, 0, 0, 0))
    ad = ImageDraw.Draw(aura)
    pulse = 0.5 + 0.5 * math.sin(t * 7.5)
    aura_color = (
        (255, 115, 25, int(65 + 55 * pulse))
        if emotion in ("serious_rough", "fast_funny")
        else (56, 189, 248, int(45 + 40 * pulse))
    )
    ad.ellipse([30, 50 + breath, w + 60, h + 50], fill=aura_color)
    aura = aura.filter(ImageFilter.GaussianBlur(radius=22))

    out = Image.new("RGBA", (w + 90, h + 90), (0, 0, 0, 0))
    out.paste(aura, (0, 0), aura)

    rd = ImageDraw.Draw(out)
    ribbon_y = int(h * 0.28 + 45 + bob_y)
    pts = [
        (45 + w * 0.66 + sway_x, ribbon_y),
        (45 + w * 0.86 + sway_x, ribbon_y + math.sin(t * 11.0) * 18.0),
        (45 + w * 1.02 + sway_x, ribbon_y + math.cos(t * 11.0) * 26.0),
    ]
    rd.line(pts, fill=(225, 52, 48, 235), width=12)

    out.paste(base, (45 + sway_x, 45 + bob_y), base)

    if speaking:
        mouth_open = max(0.15, abs(math.sin(t * 15.0)))
        md = ImageDraw.Draw(out)
        cx = 45 + sway_x + w * 0.50
        cy = 45 + bob_y + h * 0.41
        mw = 26
        mh = max(5, int(18 * mouth_open))
        md.ellipse(
            [cx - mw, cy - mh * 0.5, cx + mw, cy + mh * 0.5],
            fill=(120, 28, 32, 235),
        )

    return out


def build_speaker_badge(speaker: str, height: int = 54) -> Image.Image:
    clean = (speaker or "REDX").strip()
    if clean.lower() in ("redx", "redex", "redix", "redux", "रेडिक्स", "रेडक्स"):
        clean = "REDX"
    font = _find_font(28)
    dummy = Image.new("RGBA", (10, 10))
    dd = ImageDraw.Draw(dummy)
    bbox = dd.textbbox((0, 0), clean, font=font)
    tw = max(80, bbox[2] - bbox[0] + 44)
    badge = Image.new("RGBA", (tw, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(badge)
    d.rounded_rectangle(
        [0, 0, tw - 1, height - 1],
        radius=14,
        fill=(215, 38, 52, 255),
        outline=(255, 220, 180, 255),
        width=2,
    )
    d.text(
        (22, (height - (bbox[3] - bbox[1])) // 2 - 2),
        clean,
        font=font,
        fill=(255, 255, 255, 255),
    )
    return badge
