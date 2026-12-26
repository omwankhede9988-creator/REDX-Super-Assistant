import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple


@dataclass
class SceneLine:
    speaker: str
    text: str
    mood: str = "calm"          # calm | fast_funny | laugh | serious_rough
    duration: Optional[float] = None
    background: Optional[str] = None
    reaction: Optional[str] = None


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
    REDX-Super-Assistant के लिए बिना-वॉइस 2D डार्क एनिमेशन एडिटर।
    - नाम के हिसाब से कैरेक्टर लॉक (नया नाम आए तभी नया किरदार)
    - Not Your Type 2D स्टाइल + कैमरा ज़ूम + कॉमेडी-टोन गार्ड
    """

    LEAD_ALIASES = {
        "redx", "redex", "redix", "redux",
        "a1 redx", "a1 radix", "रेडिक्स", "रेडक्स",
    }

    MOOD_FX = {
        "calm": {
            "zoom_start": 1.00,
            "zoom_end": 1.07,
            "shake": 0.0,
            "eq": "eq=contrast=1.08:brightness=0.01:saturation=1.12",
            "vignette": "vignette=PI/6",
        },
        "fast_funny": {
            "zoom_start": 1.04,
            "zoom_end": 1.18,
            "shake": 3.5,
            "eq": "eq=contrast=1.15:brightness=0.04:saturation=1.28",
            "vignette": "vignette=PI/8",
        },
        "laugh": {
            "zoom_start": 1.06,
            "zoom_end": 1.20,
            "shake": 5.0,
            "eq": "eq=contrast=1.14:brightness=0.05:saturation=1.25",
            "vignette": "vignette=PI/9",
        },
        "serious_rough": {
            "zoom_start": 1.08,
            "zoom_end": 1.22,
            "shake": 2.0,
            "eq": "eq=contrast=1.24:brightness=-0.05:saturation=0.72",
            "vignette": "vignette=PI/4",
        },
    }

    def __init__(self, repo_root: str = ".", voices_json: str = ""):
        self.repo_root = Path(repo_root).resolve()
        self.ffmpeg = shutil.which("ffmpeg")
        self.ffprobe = shutil.which("ffprobe")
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

    def get_media_duration(self, media_path: Path) -> Optional[float]:
        if not self.ffprobe or not media_path.exists():
            return None
        try:
            cmd = [
                self.ffprobe,
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(media_path),
            ]
            out = subprocess.check_output(cmd, stderr=subprocess.DEVNULL, text=True).strip()
            val = float(out)
            return val if val > 0 else None
        except Exception:
            return None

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
        if not valid_visuals:
            plan.warnings.append("कोई विज़ुअल फ़ाइल नहीं मिली; Not Your Type डार्क कैनवास फ़ॉलबैक इस्तेमाल होगा।")

        for idx, line in enumerate(source_lines):
            mood, note = self._enforce_tone_mood(line.mood, script_tone)
            if note:
                plan.warnings.append(f"Line {idx}: {note}")

            speaker = self.normalize_speaker(line.speaker)
            bg_override = self._resolve_path(line.background) if line.background else None
            visual = (
                str(bg_override)
                if (bg_override and bg_override.exists())
                else (valid_visuals[idx % len(valid_visuals)] if valid_visuals else None)
            )

            duration = line.duration or max(2.4, len(line.text.split()) * 0.42)
            fx = self.MOOD_FX.get(mood, self.MOOD_FX["calm"])

            plan.scenes.append({
                "index": idx,
                "speaker": speaker,
                "mood": mood,
                "reaction": line.reaction or mood,
                "duration": round(duration, 2),
                "visual": visual,
                "audio": None,
                "voice_mode": "none_manual_byo",
                "fx": fx,
            })

        return plan

    def _scene_filter_complex(self, scene: Dict, width: int, height: int, fps: int) -> str:
        dur = max(0.5, float(scene["duration"]))
        frames = max(1, int(dur * fps))
        fx = scene["fx"]
        z0, z1 = fx["zoom_start"], fx["zoom_end"]
        shake = fx["shake"]

        zoom_expr = f"{z0}+({z1}-{z0})*on/{frames}"
        if shake > 0:
            x_expr = f"iw/2-(iw/zoom)/2+sin(on*0.9)*{shake}"
            y_expr = f"ih/2-(ih/zoom)/2+cos(on*1.1)*{shake}"
        else:
            x_expr = "iw/2-(iw/zoom)/2"
            y_expr = "ih/2-(ih/zoom)/2"

        chain = [
            f"scale={width*2}:{height*2}:force_original_aspect_ratio=increase",
            f"crop={width*2}:{height*2}",
            f"zoompan=z='{zoom_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s={width}x{height}:fps={fps}",
            "smartblur=lr=1.2:ms=-0.8",
            fx["eq"],
            fx["vignette"],
            "format=yuv420p",
        ]
        return ",".join(chain)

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
        tmp_path.mkdir(parents=True, exist_ok=True)

        segment_files: List[Path] = []
        concat_list = tmp_path / "concat.txt"
        total = max(1, len(plan.scenes))

        for i, scene in enumerate(plan.scenes):
            seg_out = tmp_path / f"seg_{scene['index']:03d}.mp4"
            dur = max(0.8, float(scene["duration"]))
            vf = self._scene_filter_complex(scene, plan.width, plan.height, plan.fps)

            cmd = [self.ffmpeg, "-y"]
            if scene["visual"]:
                cmd += ["-loop", "1", "-i", scene["visual"]]
            else:
                cmd += ["-f", "lavfi", "-i", f"color=c=#111318:s={plan.width}x{plan.height}:r={plan.fps}"]

            cmd += [
                "-vf", vf,
                "-t", f"{dur:.2f}",
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "20",
                "-an",
                str(seg_out),
            ]

            res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            if res.returncode == 0 and seg_out.exists() and seg_out.stat().st_size > 0:
                segment_files.append(seg_out)
            else:
                fallback_cmd = [
                    self.ffmpeg, "-y",
                    "-f", "lavfi", "-i", f"color=c=#111318:s={plan.width}x{plan.height}:r={plan.fps}",
                    "-t", f"{dur:.2f}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-an",
                    str(seg_out),
                ]
                fb = subprocess.run(fallback_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
                if fb.returncode == 0 and seg_out.exists() and seg_out.stat().st_size > 0:
                    segment_files.append(seg_out)

            if on_progress:
                pct = 45 + int(((i + 1) / total) * 35)
                on_progress(pct, "rendering_frames", f"Scene {i+1}/{total} render ho gaya...")

        if not segment_files:
            return False, "कोई भी वीडियो सेगमेंट रेंडर नहीं हो सका।"

        concat_lines = [f"file '{p.as_posix()}'" for p in segment_files]
        concat_list.write_text("\n".join(concat_lines), encoding="utf-8")

        final_cmd = [
            self.ffmpeg, "-y",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-an",
            "-movflags", "+faststart",
            str(out_path),
        ]
        final_res = subprocess.run(final_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if final_res.returncode != 0 or not out_path.exists() or out_path.stat().st_size < 50000:
            return False, f"फ़ाइनल मर्ज में दिक्कत आई: {final_res.stderr[-300:]}"

        if on_progress:
            on_progress(85, "mp4_verified", "MP4 verify ho gaya, release publish ho raha hai...")

        return True, str(out_path)
