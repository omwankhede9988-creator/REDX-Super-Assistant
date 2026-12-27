import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import textwrap
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont


@dataclass
class SceneLine:
    speaker: str
    text: str
    mood: str = "calm"          # calm | fast_funny | laugh | serious_rough
    duration: Optional[float] = None
    background: Optional[str] = None
    reaction: Optional[str] = None
    crowd: int = 0


@dataclass
class RenderPlan:
    output_path: str
    width: int = 1280
    height: int = 720
    fps: int = 24
    script_tone: str = "serious"  # serious | emotional | comedy
    scenes: List[Dict] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


class AnimationEditor:
    """
    REDX के लिए बिना-वॉइस 2D डार्क एनिमेशन एडिटर।
    - नाम के हिसाब से कैरेक्टर लॉक (नया नाम आए तभी नया किरदार)
    - REDX लीड पहचान (स्पाइकी डार्क हेयर, वाइज़र, रेड ट्रिम)
    - लोकेशन + भीड़ + हाथ/जेस्चर + लिप-सिंक + सबटाइटल
    - कॉमेडी-टोन गार्ड (comedy/funny न हो तो laugh/fast_funny को serious_rough में बदलता है)
    """

    LEAD_ALIASES = {
        "redx", "redex", "redix", "redux",
        "a1 redx", "a1 radix", "रेडिक्स", "रेडक्स",
    }

    MOOD_FX = {
        "calm": {
            "zoom_start": 1.00,
            "zoom_end": 1.06,
            "shake": 0.0,
            "bob_amp": 5.0,
            "gesture_amp": 12.0,
        },
        "fast_funny": {
            "zoom_start": 1.03,
            "zoom_end": 1.14,
            "shake": 3.0,
            "bob_amp": 9.0,
            "gesture_amp": 26.0,
        },
        "laugh": {
            "zoom_start": 1.05,
            "zoom_end": 1.16,
            "shake": 4.0,
            "bob_amp": 11.0,
            "gesture_amp": 30.0,
        },
        "serious_rough": {
            "zoom_start": 1.05,
            "zoom_end": 1.15,
            "shake": 1.8,
            "bob_amp": 4.0,
            "gesture_amp": 10.0,
        },
    }

    BG_PALETTES = {
        "village": ((42, 108, 158), (126, 162, 96), (34, 54, 38)),
        "school": ((22, 32, 50), (46, 64, 92), (26, 30, 40)),
        "childhood": ((52, 40, 28), (106, 78, 50), (42, 34, 26)),
        "rain_night": ((8, 12, 24), (24, 34, 56), (14, 18, 28)),
        "market": ((34, 68, 112), (104, 86, 68), (28, 30, 38)),
        "room": ((14, 16, 24), (32, 36, 52), (18, 20, 28)),
    }

    def __init__(
        self,
        repo_root: str = ".",
        frame_provider: Optional[Callable[[Dict, int, int, float], Optional[Image.Image]]] = None,
    ):
        self.repo_root = Path(repo_root).resolve()
        self.ffmpeg = shutil.which("ffmpeg")
        self.ffprobe = shutil.which("ffprobe")
        self.frame_provider = frame_provider
        self._speaker_registry: Dict[str, str] = {}

    def _resolve_path(self, rel_or_abs: str) -> Path:
        p = Path(rel_or_abs)
        return p if p.is_absolute() else (self.repo_root / p)

    def normalize_speaker(self, speaker: str) -> str:
        cleaned = re.sub(r"\s+", " ", (speaker or "").strip())
        if not cleaned:
            return "रेडिक्स"
        low = cleaned.lower()
        if low in self.LEAD_ALIASES or any(
            tok in low for tok in ("redx", "redex", "redix", "redux", "रेडिक्स", "रेडक्स")
        ):
            return "रेडिक्स"
        if low not in self._speaker_registry:
            self._speaker_registry[low] = cleaned
        return self._speaker_registry[low]

    def _enforce_tone_mood(self, mood: str, script_tone: str) -> Tuple[str, Optional[str]]:
        tone = (script_tone or "serious").strip().lower()
        is_comedy = tone in {"comedy", "funny", "roast", "humor"}
        if not is_comedy and mood in {"fast_funny", "laugh"}:
            return "serious_rough", f"Tone '{tone}' में comedy mood '{mood}' को serious_rough में बदला गया।"
        return (mood if mood in self.MOOD_FX else "calm"), None

    def _detect_setting(self, text: str, explicit_bg: Optional[str]) -> str:
        if explicit_bg:
            low_bg = explicit_bg.lower()
            for key in self.BG_PALETTES:
                if key in low_bg:
                    return key
        low = (text or "").lower()
        if any(k in low for k in ("गांव", "गाँव", "खेत", "village", "farm")):
            return "village"
        if any(k in low for k in ("स्कूल", "क्लास", "मास्टर", "school", "classroom")):
            return "school"
        if any(k in low for k in ("बचपन", "छोटा", "childhood", "flashback")):
            return "childhood"
        if any(k in low for k in ("बारिश", "रात", "rain", "night")):
            return "rain_night"
        if any(k in low for k in ("बाज़ार", "मेला", "सड़क", "market", "street")):
            return "market"
        return "room"

    def _detect_crowd(self, text: str, explicit_crowd: int) -> int:
        if explicit_crowd and explicit_crowd > 0:
            return min(16, int(explicit_crowd))
        low = (text or "").lower()
        if any(k in low for k in ("भीड़", "बहुत लोग", "लोगों", "मेला", "बाज़ार", "crowd", "everyone")):
            return 10
        if any(k in low for k in ("सब", "दोस्त", "गांव वाले", "गाँव वाले", "people")):
            return 5
        return 0

    def _char_palette(self, name: str) -> Tuple[Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int], bool]:
        key = re.sub(r"\s+", " ", (name or "रेडिक्स").strip().lower())
        is_lead = any(tok in key for tok in ("redx", "redex", "redix", "redux", "रेडिक्स", "रेडक्स"))
        if is_lead:
            return (18, 20, 30), (226, 176, 144), (224, 58, 72), True
        h = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16)
        hair = (22 + h % 34, 20 + (h >> 4) % 28, 30 + (h >> 8) % 30)
        skins = [(232, 186, 156), (208, 158, 126), (184, 136, 108)]
        accents = [(56, 189, 248), (245, 158, 11), (168, 85, 247), (34, 197, 94)]
        return hair, skins[h % len(skins)], accents[(h >> 9) % len(accents)], False

    def _load_font(self, size: int) -> ImageFont.ImageFont:
        candidates = [
            self.repo_root / "assets/hindi.ttf",
            Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"),
            self.repo_root / "assets/english.ttf",
        ]
        for fp in candidates:
            if fp.exists():
                try:
                    return ImageFont.truetype(str(fp), size)
                except Exception:
                    pass
        return ImageFont.load_default()

    def build_plan(
        self,
        lines: List[SceneLine],
        visual_assets: List[str],
        output_path: str = "redx_render_output/redx_final.mp4",
        audio_paths_by_index: Optional[Dict[int, str]] = None,
        script_tone: str = "serious",
        width: int = 1280,
        height: int = 720,
        fps: int = 24,
    ) -> RenderPlan:
        self._speaker_registry.clear()
        plan = RenderPlan(output_path=output_path, width=width, height=height, fps=fps, script_tone=script_tone)

        source_lines = list(lines or [])
        if not source_lines:
            source_lines = [SceneLine(speaker="रेडिक्स", text="कहानी शुरू होती है।", mood="calm")]
            plan.warnings.append("कोई स्क्रिप्ट लाइन नहीं मिली; डिफ़ॉल्ट रेडिक्स सीन बनाया गया।")

        valid_visuals = [str(self._resolve_path(v)) for v in visual_assets if self._resolve_path(v).exists()]

        for idx, line in enumerate(source_lines):
            mood, note = self._enforce_tone_mood(line.mood, script_tone)
            if note:
                plan.warnings.append(f"Line {idx}: {note}")

            speaker = self.normalize_speaker(line.speaker)
            setting = self._detect_setting(line.text, line.background)
            crowd = self._detect_crowd(line.text, line.crowd)

            bg_override = self._resolve_path(line.background) if line.background else None
            visual = (
                str(bg_override)
                if (bg_override and bg_override.exists())
                else (valid_visuals[idx % len(valid_visuals)] if valid_visuals else None)
            )

            duration = line.duration or max(2.6, min(9.0, len(line.text.split()) * 0.45))
            fx = self.MOOD_FX.get(mood, self.MOOD_FX["calm"])

            plan.scenes.append({
                "index": idx,
                "speaker": speaker,
                "text": line.text,
                "mood": mood,
                "setting": setting,
                "crowd": crowd,
                "reaction": line.reaction or mood,
                "duration": round(duration, 2),
                "visual": visual,
                "audio": None,
                "voice_mode": "none_manual_byo",
                "fx": fx,
            })

        return plan

    def _draw_character(
        self,
        draw: ImageDraw.ImageDraw,
        cx: int,
        ground_y: int,
        speaker: str,
        setting: str,
        t: float,
        fx: Dict,
    ) -> None:
        hair, skin, accent, is_lead = self._char_palette(speaker)
        bob = int(math.sin(t * math.pi * 2.0) * fx["bob_amp"])
        gesture = math.sin(t * math.pi * 4.0) * fx["gesture_amp"]
        gy = ground_y + bob

        if setting == "school":
            coat = (34, 56, 92)
        elif setting == "childhood":
            coat = (156, 118, 62)
        elif setting == "village":
            coat = (64, 86, 62) if is_lead else (118, 92, 58)
        else:
            coat = (28, 32, 46)

        # Legs
        draw.rounded_rectangle([cx - 34, gy - 118, cx - 4, gy], radius=12, fill=coat, outline=(12, 14, 20), width=3)
        draw.rounded_rectangle([cx + 4, gy - 118, cx + 34, gy], radius=12, fill=coat, outline=(12, 14, 20), width=3)

        # Torso
        torso_top = gy - 242
        draw.rounded_rectangle([cx - 58, torso_top, cx + 58, gy - 108], radius=26, fill=coat, outline=(12, 14, 20), width=3)
        draw.polygon([(cx - 18, torso_top), (cx + 18, torso_top), (cx, torso_top + 56)], fill=accent)

        # Animated Arms + Hands
        sh_y = torso_top + 24
        lx = cx - 96 + int(gesture * 0.45)
        ly = sh_y + 92
        draw.line([(cx - 52, sh_y), (lx, ly)], fill=coat, width=22)
        draw.ellipse([lx - 13, ly - 13, lx + 13, ly + 13], fill=skin, outline=(12, 14, 20), width=2)

        rx = cx + 96 - int(gesture * 0.55)
        ry = sh_y + 62
        draw.line([(cx + 52, sh_y), (rx, ry)], fill=coat, width=22)
        draw.ellipse([rx - 13, ry - 13, rx + 13, ry + 13], fill=skin, outline=(12, 14, 20), width=2)

        # Neck & Head
        head_y = gy - 308
        draw.rectangle([cx - 16, head_y + 42, cx + 16, torso_top + 8], fill=skin)
        draw.ellipse([cx - 54, head_y - 58, cx + 54, head_y + 56], fill=skin, outline=(12, 14, 20), width=3)

        # Hair + REDX visor/trim
        draw.pieslice([cx - 60, head_y - 68, cx + 60, head_y + 12], 185, 355, fill=hair)
        if is_lead:
            draw.rounded_rectangle([cx - 48, head_y - 22, cx + 48, head_y - 6], radius=6, fill=accent)

        # Eyes + Blink + Brows
        blink = (0.18 < (t % 1.0) < 0.23)
        eye_h = 2 if blink else 12
        for ex in (cx - 22, cx + 22):
            draw.ellipse([ex - 9, head_y - 6, ex + 9, head_y - 6 + eye_h], fill=(255, 255, 255))
            if not blink:
                draw.ellipse([ex - 4, head_y - 3, ex + 4, head_y + 4], fill=(16, 18, 24))
            draw.line([(ex - 12, head_y - 14), (ex + 12, head_y - 16)], fill=hair, width=4)

        # Lip-sync mouth
        mouth_open = int(abs(math.sin(t * math.pi * 8.0)) * 9)
        draw.rounded_rectangle([cx - 14, head_y + 22, cx + 14, head_y + 26 + mouth_open], radius=4, fill=(132, 36, 44))

    def _render_frame(
        self,
        scene: Dict,
        frame_idx: int,
        total_frames: int,
        width: int,
        height: int,
        font_speaker: ImageFont.ImageFont,
        font_dialogue: ImageFont.ImageFont,
    ) -> Image.Image:
        t = frame_idx / max(1, total_frames - 1)
        ease = t * t * (3.0 - 2.0 * t)
        fx = scene["fx"]
        setting = scene["setting"]
        speaker = scene["speaker"]
        crowd_n = int(scene.get("crowd") or 0)

        if self.frame_provider:
            custom = self.frame_provider(scene, frame_idx, total_frames, t)
            if custom is not None:
                return custom.resize((width, height), Image.Resampling.BILINEAR).convert("RGB")

        bg_top, bg_bot, ground_c = self.BG_PALETTES.get(setting, self.BG_PALETTES["room"])
        _, _, accent, _ = self._char_palette(speaker)
        horizon = int(height * 0.68)

        base = Image.new("RGB", (width, height), bg_top)
        draw = ImageDraw.Draw(base)

        for y in range(0, height, 12):
            rt = y / float(height)
            col = (
                int(bg_top[0] * (1 - rt) + bg_bot[0] * rt),
                int(bg_top[1] * (1 - rt) + bg_bot[1] * rt),
                int(bg_top[2] * (1 - rt) + bg_bot[2] * rt),
            )
            draw.rectangle([0, y, width, y + 12], fill=col)

        # Distant hills
        for hi in range(6):
            hx = hi * (width // 5) - 40
            hh = horizon - (45 + (hi % 3) * 28)
            draw.ellipse([hx, hh, hx + 340, horizon + 120], fill=(28, 42, 48))

        draw.rectangle([0, horizon, width, height], fill=ground_c)

        if setting == "school":
            draw.rectangle([160, 110, width - 160, 350], fill=(22, 42, 36), outline=(72, 92, 86), width=4)
        elif setting == "rain_night":
            for ri in range(30):
                rx = (ri * 73 + frame_idx * 29) % width
                ry = (ri * 47 + frame_idx * 41) % horizon
                draw.line([rx, ry, rx - 6, ry + 22], fill=(120, 165, 210), width=2)

        # Crowd silhouettes
        for ci in range(crowd_n):
            sway = int(math.sin(t * math.pi * 2.0 + ci) * 3)
            ccx = int(((ci + 0.5) / max(1, crowd_n)) * width + sway)
            ccy = horizon - 16
            draw.ellipse([ccx - 14, ccy - 56, ccx + 14, ccy - 28], fill=(20, 24, 34))
            draw.rounded_rectangle([ccx - 22, ccy - 28, ccx + 22, ccy + 28], radius=10, fill=(24, 30, 42))

        self._draw_character(draw, int(width * 0.50), height - 140, speaker, setting, t, fx)

        # Camera zoom + subtle shake
        zoom = fx["zoom_start"] + (fx["zoom_end"] - fx["zoom_start"]) * ease
        zw, zh = max(320, int(width / zoom)), max(180, int(height / zoom))
        shake = fx["shake"]
        sx = int(math.sin(frame_idx * 0.9) * shake) if shake > 0 else 0
        sy = int(math.cos(frame_idx * 1.1) * shake) if shake > 0 else 0
        zx = max(0, min(width - zw, (width - zw) // 2 + sx))
        zy = max(0, min(height - zh, (height - zh) // 2 + sy))

        frame = base.crop((zx, zy, zx + zw, zy + zh)).resize((width, height), Image.Resampling.BILINEAR)
        draw = ImageDraw.Draw(frame)

        # Dark subtitle box (#000000 style)
        draw.rounded_rectangle([64, height - 172, width - 64, height - 36], radius=18, fill=(0, 0, 0), outline=accent, width=3)
        draw.rounded_rectangle([88, height - 196, 320, height - 154], radius=10, fill=accent)
        draw.text((104, height - 190), speaker[:18], fill=(0, 0, 0), font=font_speaker)

        wrapped = textwrap.wrap(scene.get("text", ""), width=46)[:2]
        y_txt = height - 138
        for wl in wrapped:
            draw.text((92, y_txt), wl, fill=(248, 250, 255), font=font_dialogue)
            y_txt += 46

        return frame

    def render_video(
        self,
        plan: RenderPlan,
        temp_dir: str = ".build_tmp",
        on_progress: Optional[Callable[[int, str, str], None]] = None,
    ) -> Tuple[bool, str]:
        if not self.ffmpeg:
            return False, "ffmpeg नहीं मिला। कृपया एनवायरनमेंट में ffmpeg इंस्टॉल करें।"

        out_path = self._resolve_path(plan.output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self._resolve_path(temp_dir)
        frames_dir = tmp_path / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)

        font_speaker = self._load_font(28)
        font_dialogue = self._load_font(34)

        manifest_lines: List[str] = []
        total_scenes = max(1, len(plan.scenes))
        global_frame = 0

        for i, scene in enumerate(plan.scenes):
            dur = max(0.8, float(scene["duration"]))
            n_frames = max(12, int(dur * plan.fps))

            for k in range(n_frames):
                frame = self._render_frame(
                    scene=scene,
                    frame_idx=k,
                    total_frames=n_frames,
                    width=plan.width,
                    height=plan.height,
                    font_speaker=font_speaker,
                    font_dialogue=font_dialogue,
                )
                fp = frames_dir / f"frame_{global_frame:06d}.png"
                frame.save(fp, optimize=True)
                manifest_lines.append(f"file '{fp.as_posix()}'\nduration {1.0 / plan.fps:.6f}\n")
                global_frame += 1

            if on_progress:
                pct = 45 + int(((i + 1) / total_scenes) * 35)
                on_progress(pct, "rendering_frames", f"Scene {i+1}/{total_scenes} render ho gaya...")

        if not manifest_lines:
            return False, "कोई भी एनिमेशन फ़्रेम नहीं बन सका।"

        concat_list = tmp_path / "frames.txt"
        concat_list.write_text("\n".join(manifest_lines), encoding="utf-8")

        final_cmd = [
            self.ffmpeg, "-y",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-an",
            "-movflags", "+faststart",
            str(out_path),
        ]
        final_res = subprocess.run(final_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if final_res.returncode != 0 or not out_path.exists() or out_path.stat().st_size < 50000:
            return False, f"फ़ाइनल मर्ज में दिक्कत आई: {final_res.stderr[-300:]}"

        shutil.rmtree(frames_dir, ignore_errors=True)

        if on_progress:
            on_progress(85, "mp4_verified", "MP4 verify ho gaya, release publish ho raha hai...")

        return True, str(out_path)
