import json
import os
import random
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
    character_voice_id: Optional[str] = None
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
    REDX-Super-Assistant के लिए स्मार्ट एनिमेशन + ऑडियो राउटिंग + ऑटो-हीलिंग एडिटर।
    - REDX के लिए assets/voices/voices.json के सैंपल्स (user_clone)
    - अन्य कैरेक्टर्स के लिए natural_non_robotic_ai प्रोफ़ाइल
    - Not Your Type 2D स्टाइल + कैमरा ज़ूम + कॉमेडी-टोन गार्ड
    """

    LEAD_ALIASES = {
        "redx", "redex", "redix", "redux",
        "a1 redx", "a1 radix", "रेडिक्स", "रेडक्स",
    }

    DEFAULT_VOICES_CONFIG = {
        "lead_character": {
            "name": "REDX",
            "voice_mode": "user_clone",
            "samples": {
                "calm": "assets/voices/base_calm.m4a",
                "fast_funny": "assets/voices/lead_fast_funny.m4a",
                "laugh": "assets/voices/laugh_short.m4a",
                "serious_rough": "assets/voices/serious_rough.m4a",
            },
        },
        "supporting_characters": {
            "voice_mode": "natural_non_robotic_ai",
            "avoid_robotic_tts": True,
            "allow_per_character_profiles": True,
            "presets": {
                "default": {"style": "conversational_warm", "pitch_shift": 0.0, "pace": 1.0},
                "villain": {"style": "deep_cinematic", "pitch_shift": -2.0, "pace": 0.94},
                "sidekick": {"style": "expressive_buddy", "pitch_shift": 1.5, "pace": 1.06},
                "narrator": {"style": "documentary_calm", "pitch_shift": -0.5, "pace": 0.98},
            },
        },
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

    def __init__(self, repo_root: str = ".", voices_json: str = "assets/voices/voices.json"):
        self.repo_root = Path(repo_root).resolve()
        self.voices_json_path = self._resolve_path(voices_json)
        self.config = self._load_and_heal_voices_config()
        self.ffmpeg = shutil.which("ffmpeg")
        self.ffprobe = shutil.which("ffprobe")
        self._npc_voice_cache: Dict[str, Dict] = {}

    def _resolve_path(self, rel_or_abs: str) -> Path:
        p = Path(rel_or_abs)
        return p if p.is_absolute() else (self.repo_root / p)

    def _load_and_heal_voices_config(self) -> Dict:
        cfg = json.loads(json.dumps(self.DEFAULT_VOICES_CONFIG))
        if not self.voices_json_path.exists():
            return cfg
        try:
            loaded = json.loads(self.voices_json_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                lead = loaded.get("lead_character", {})
                if isinstance(lead, dict):
                    cfg["lead_character"]["name"] = lead.get("name", "REDX")
                    if isinstance(lead.get("samples"), dict):
                        cfg["lead_character"]["samples"].update(lead["samples"])
                supp = loaded.get("supporting_characters", {})
                if isinstance(supp, dict):
                    cfg["supporting_characters"].update(supp)
        except Exception:
            pass
        return cfg

    def is_lead_character(self, speaker: str) -> bool:
        cleaned = re.sub(r"\s+", " ", (speaker or "").strip().lower())
        if not cleaned:
            return False
        if cleaned in self.LEAD_ALIASES:
            return True
        return any(tok in cleaned for tok in ("redx", "redex", "redix", "redux", "रेडिक्स", "रेडक्स"))

    def _enforce_tone_mood(self, mood: str, script_tone: str) -> Tuple[str, Optional[str]]:
        tone = (script_tone or "serious").strip().lower()
        is_comedy = tone in {"comedy", "funny", "roast", "humor"}
        if not is_comedy and mood in {"fast_funny", "laugh"}:
            return "serious_rough", f"Tone '{tone}' में comedy mood '{mood}' को serious_rough में बदला गया।"
        return (mood if mood in self.MOOD_FX else "calm"), None

    def resolve_voice_route(self, line: SceneLine, effective_mood: str) -> Dict:
        if self.is_lead_character(line.speaker):
            samples = self.config["lead_character"].get("samples", {})
            chosen_rel = samples.get(effective_mood) or samples.get("calm")
            chosen_path = self._resolve_path(chosen_rel) if chosen_rel else None

            if not chosen_path or not chosen_path.exists():
                for fallback_rel in samples.values():
                    fp = self._resolve_path(fallback_rel)
                    if fp.exists():
                        chosen_path = fp
                        break

            return {
                "mode": "user_clone",
                "speaker": "REDX",
                "mood": effective_mood,
                "reference_sample": str(chosen_path) if chosen_path else None,
                "sample_exists": bool(chosen_path and chosen_path.exists()),
            }

        speaker_key = re.sub(r"\s+", " ", (line.speaker or "npc").strip().lower()) or "npc"
        if speaker_key not in self._npc_voice_cache:
            presets = self.config["supporting_characters"].get("presets", {})
            preset_name = line.character_voice_id if line.character_voice_id in presets else None
            if not preset_name:
                preset_keys = list(presets.keys()) or ["default"]
                rng = random.Random(speaker_key)
                preset_name = rng.choice(preset_keys)
            profile = dict(presets.get(preset_name, {"style": "conversational_warm", "pitch_shift": 0.0, "pace": 1.0}))
            profile["preset_name"] = preset_name
            profile["humanize_jitter"] = True
            profile["avoid_robotic_tts"] = True
            self._npc_voice_cache[speaker_key] = profile

        return {
            "mode": "natural_non_robotic_ai",
            "speaker": line.speaker,
            "mood": effective_mood,
            "profile": self._npc_voice_cache[speaker_key],
        }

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
        audio_paths_by_index = audio_paths_by_index or {}
        plan = RenderPlan(output_path=output_path, width=width, height=height, fps=fps, script_tone=script_tone)

        source_lines = list(lines or [])
        if not source_lines:
            source_lines = [SceneLine(speaker="REDX", text="कहानी शुरू होती है।", mood="calm")]
            plan.warnings.append("कोई स्क्रिप्ट लाइन नहीं मिली; डिफ़ॉल्ट REDX सीन बनाया गया।")

        valid_visuals = [str(self._resolve_path(v)) for v in visual_assets if self._resolve_path(v).exists()]
        if not valid_visuals:
            plan.warnings.append("कोई विज़ुअल फ़ाइल नहीं मिली; Not Your Type डार्क कैनवास फ़ॉलबैक इस्तेमाल होगा।")

        for idx, line in enumerate(source_lines):
            mood, note = self._enforce_tone_mood(line.mood, script_tone)
            if note:
                plan.warnings.append(f"Line {idx}: {note}")

            route = self.resolve_voice_route(line, mood)
            if route["mode"] == "user_clone" and not route.get("sample_exists"):
                plan.warnings.append(f"Line {idx}: REDX सैंपल नहीं मिला ({mood}), डिफ़ॉल्ट पर गिरा।")

            bg_override = self._resolve_path(line.background) if line.background else None
            visual = (
                str(bg_override)
                if (bg_override and bg_override.exists())
                else (valid_visuals[idx % len(valid_visuals)] if valid_visuals else None)
            )

            audio_file = audio_paths_by_index.get(idx)
            measured_dur = self.get_media_duration(Path(audio_file)) if audio_file else None
            duration = line.duration or (measured_dur + 0.25 if measured_dur else max(2.2, len(line.text.split()) * 0.42))
            fx = self.MOOD_FX.get(mood, self.MOOD_FX["calm"])

            plan.scenes.append({
                "index": idx,
                "speaker": route["speaker"],
                "mood": mood,
                "reaction": line.reaction or mood,
                "duration": round(duration, 2),
                "visual": visual,
                "audio": audio_file,
                "voice_route": route,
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

            has_audio = bool(scene["audio"] and Path(scene["audio"]).exists())
            if has_audio:
                cmd += ["-i", scene["audio"]]
            else:
                cmd += ["-f", "lavfi", "-t", f"{dur:.2f}", "-i", "anullsrc=r=44100:cl=stereo"]

            cmd += [
                "-vf", vf,
                "-t", f"{dur:.2f}",
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "20",
                "-c:a", "aac",
                "-b:a", "192k",
                "-shortest",
                str(seg_out),
            ]

            res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            if res.returncode == 0 and seg_out.exists() and seg_out.stat().st_size > 0:
                segment_files.append(seg_out)
            else:
                fallback_cmd = [
                    self.ffmpeg, "-y",
                    "-f", "lavfi", "-i", f"color=c=#111318:s={plan.width}x{plan.height}:r={plan.fps}",
                    "-f", "lavfi", "-t", f"{dur:.2f}", "-i", "anullsrc=r=44100:cl=stereo",
                    "-t", f"{dur:.2f}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac",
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
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            str(out_path),
        ]
        final_res = subprocess.run(final_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if final_res.returncode != 0 or not out_path.exists() or out_path.stat().st_size < 50000:
            return False, f"फ़ाइनल मर्ज में दिक्कत आई: {final_res.stderr[-300:]}"

        if on_progress:
            on_progress(85, "mp4_verified", "MP4 verify ho gaya, release publish ho raha hai...")

        return True, str(out_path)
