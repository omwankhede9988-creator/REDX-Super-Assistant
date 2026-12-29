import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFont, ImageOps

try:
    from character_presets import resolve_character_preset, resolve_scene_style
except Exception:
    resolve_character_preset = None
    resolve_scene_style = None

try:
    from character_rig import (
        _find_font,
        build_speaker_badge,
        render_character_frame,
        render_scene_background,
    )
except Exception:
    from character_renderer import (  # type: ignore
        _find_font,
        build_speaker_badge,
        render_character_frame,
        render_scene_background,
    )


def _safe_font(size: int):
    f = None
    if callable(_find_font):
        try:
            f = _find_font(size)
        except Exception:
            f = None
    if f is not None:
        return f
    return ImageFont.load_default()


def _is_redx_name(name: str) -> bool:
    low = re.sub(r"\s+", " ", (name or "").strip().lower())
    return low in ("redx", "redex", "redix", "redux", "रेडिक्स", "रेडक्स") or "redx" in low


def _parse_lines(script_text: str) -> List[Tuple[str, str]]:
    lines: List[Tuple[str, str]] = []
    cur_speaker = "REDX"

    for raw in (script_text or "").splitlines():
        s = raw.strip()
        if not s:
            continue
        m = re.match(r"^([^:\-–—]{1,24})\s*[:：\-–—]\s*(.+)$", s)
        if m and len(m.group(1).strip().split()) <= 3:
            raw_speaker = m.group(1).strip()
            dialogue = m.group(2).strip()
            speaker = "REDX" if _is_redx_name(raw_speaker) else raw_speaker
            cur_speaker = speaker
        else:
            dialogue = s
        lines.append((cur_speaker, dialogue))
    return lines or [("REDX", "आज कहानी शुरू होती है।")]


def _detect_location_and_crowd(text: str) -> Tuple[str, int]:
    low = (text or "").lower()
    if any(k in low for k in ("गांव", "गाँव", "खेत", "कुआं", "कुएँ", "village", "farm")):
        loc = "village"
    elif any(k in low for k in ("स्कूल", "क्लास", "school", "classroom")):
        loc = "school"
    elif any(k in low for k in ("बारिश", "रात", "भूत", "ghost", "rain", "night")):
        loc = "rain_night"
    elif any(k in low for k in ("बाज़ार", "मेला", "सड़क", "market", "street")):
        loc = "market"
    else:
        loc = "room"

    if any(k in low for k in ("भीड़", "बहुत लोग", "लोगों", "मेला", "crowd", "everyone")):
        crowd = 10
    elif any(k in low for k in ("सब", "दोस्त", "गांव वाले", "गाँव वाले", "people")):
        crowd = 5
    else:
        crowd = 0
    return loc, crowd


def _detect_emotion(text: str, seg_i: int) -> str:
    low = (text or "").lower()
    if "!" in low or any(k in low for k in ("चिल्ला", "चीख", "गुस्सा", "रोस्ट", "साले", "shout", "angry", "roast")):
        return "shout"
    if any(k in low for k in ("दर्द", "दुख", "रोना", "आंसू", "sad", "emotional")):
        return "emotional"
    if any(k in low for k in ("हंस", "मज़ाक", "funny", "joke")):
        return "funny"
    return "serious_rough" if seg_i % 2 == 1 else "calm"


def _probe_audio_duration(audio_path: str) -> float:
    if not os.path.isfile(audio_path) or os.path.getsize(audio_path) == 0:
        return 0.0
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                audio_path,
            ],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        val = float(out)
        return val if val > 0.2 else 0.0
    except Exception:
        return 0.0


def _synth_tts_segment(text: str, speaker: str, out_wav: str) -> bool:
    if not shutil.which("edge-tts"):
        return False
    voice = "hi-IN-MadhurNeural" if _is_redx_name(speaker) else "hi-IN-SwaraNeural"
    tmp_mp3 = out_wav + ".mp3"
    try:
        subprocess.run(
            ["edge-tts", "--voice", voice, "--text", text, "--write-media", tmp_mp3],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
        if not os.path.isfile(tmp_mp3) or os.path.getsize(tmp_mp3) < 300:
            return False
        subprocess.run(
            ["ffmpeg", "-y", "-i", tmp_mp3, "-ar", "44100", "-ac", "2", out_wav],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
        return os.path.isfile(out_wav) and os.path.getsize(out_wav) > 500
    except Exception:
        return False
    finally:
        if os.path.isfile(tmp_mp3):
            try:
                os.remove(tmp_mp3)
            except Exception:
                pass


def _build_base_bg(
    w: int,
    h: int,
    scene_idx: int,
    location: str,
    crowd: int,
    t: float,
    punch: bool = False,
) -> Image.Image:
    try:
        bg = render_scene_background(
            location=location,
            crowd_density=crowd,
            t=t,
            size=(w, h),
            punch=punch,
        )
        if bg is not None:
            return bg.convert("RGBA")
    except TypeError:
        try:
            bg = render_scene_background(location=location, crowd_density=crowd, t=t, size=(w, h))
            if bg is not None:
                return bg.convert("RGBA")
        except Exception:
            pass
    except Exception:
        pass

    if callable(resolve_scene_style):
        _, style = resolve_scene_style(location)
        c1, c2 = style["top"], style["bottom"]
    else:
        palettes = [
            ((36, 28, 34, 255), (72, 54, 48, 255)),
            ((12, 16, 38, 255), (34, 28, 66, 255)),
            ((28, 18, 44, 255), (190, 56, 88, 255)),
        ]
        c1, c2 = palettes[scene_idx % len(palettes)]

    col = Image.new("RGBA", (1, h))
    for y in range(h):
        k = y / max(1, h - 1)
        col.putpixel(
            (0, y),
            (
                int(c1[0] * (1 - k) + c2[0] * k),
                int(c1[1] * (1 - k) + c2[1] * k),
                int(c1[2] * (1 - k) + c2[2] * k),
                255,
            ),
        )
    bg = col.resize((w, h), Image.Resampling.BILINEAR)
    d = ImageDraw.Draw(bg, "RGBA")
    roof_y = int(h * 0.78)
    d.rectangle([0, roof_y, w, h], fill=(14, 15, 22, 255))
    d.line([(0, roof_y), (w, roof_y)], fill=(255, 145, 70, 180), width=4)
    return bg


def _draw_anime_bg(base_bg: Image.Image, t: float, punch: bool = False) -> Image.Image:
    w, h = base_bg.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay, "RGBA")

    cx, cy = w * 0.5, h * 0.42
    count = 16 if punch else 12
    alpha = 42 if punch else 20
    for i in range(count):
        ang = (i / float(count)) * math.tau + (t * (0.20 if punch else 0.15))
        r_in = 240 + ((i * 37) % 120)
        r_out = max(w, h)
        x1, y1 = cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in
        x2, y2 = cx + math.cos(ang) * r_out, cy + math.sin(ang) * r_out
        d.line([(x1, y1), (x2, y2)], fill=(255, 225, 190, alpha), width=2)
    return Image.alpha_composite(base_bg.convert("RGBA"), overlay)


def _draw_subtitle_box(frame: Image.Image, text: str) -> None:
    w, h = frame.size
    font = _safe_font(34)
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay, "RGBA")

    words = text.split()
    lines: List[str] = []
    cur = ""
    for word in words:
        test = f"{cur} {word}".strip()
        bbox = d.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] > w - 180 and cur:
            lines.append(cur)
            cur = word
        else:
            cur = test
    if cur:
        lines.append(cur)
    lines = lines[:3]

    box_h = 44 * len(lines) + 24
    y0 = h - box_h - 28
    x0 = 70
    x1 = w - 70
    d.rounded_rectangle(
        [x0, y0, x1, y0 + box_h],
        radius=16,
        fill=(0, 0, 0, 220),
        outline=(255, 180, 90, 160),
        width=2,
    )

    for idx, ln in enumerate(lines):
        bbox = d.textbbox((0, 0), ln, font=font)
        lw = bbox[2] - bbox[0]
        lx = (w - lw) // 2
        ly = y0 + 12 + idx * 44
        d.text((lx + 2, ly + 2), ln, font=font, fill=(0, 0, 0, 255))
        d.text((lx, ly), ln, font=font, fill=(255, 250, 235, 255))

    composited = Image.alpha_composite(frame.convert("RGBA"), overlay)
    frame.paste(composited.convert(frame.mode))


def _write_progress(out_dir: str, run_id: str, percent: int, mp4_ready: bool, message: str) -> None:
    payload = {
        "run_id": str(run_id or ""),
        "percent": int(percent),
        "mp4_ready": bool(mp4_ready),
        "message": message,
        "render_mode": "animation_only",
        "character_locked": True,
    }
    p = os.path.join(out_dir, "progress.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def _safe_speaker_badge(speaker: str, height: int = 54):
    try:
        return build_speaker_badge(speaker, height=height)
    except Exception:
        return None


def _place_rgba(canvas_w: int, canvas_h: int, layer: Image.Image, x: int, y: int) -> Image.Image:
    out = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    out.paste(layer, (int(x), int(y)), layer)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--repo-root", default=".")
    args = ap.parse_args()

    repo_abs = os.path.abspath(args.repo_root)
    if repo_abs not in sys.path:
        sys.path.insert(0, repo_abs)

    os.makedirs(args.out_dir, exist_ok=True)
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    _write_progress(args.out_dir, run_id, 10, False, "Loading script")

    with open(args.job, "r", encoding="utf-8") as f:
        job_data = json.load(f)
    script_text = str(job_data.get("script") or "REDX: आज कहानी शुरू होती है।")
    voice_enabled = bool(job_data.get("voice_enabled", False))
    segments = _parse_lines(script_text)[:80]

    fps = 16
    w, h = 1280, 720
    frames_dir = tempfile.mkdtemp(prefix="redx_frames_")
    audio_parts: List[str] = []
    scene_plan: List[Dict] = []
    frame_idx = 0
    total_t = 0.0

    _write_progress(args.out_dir, run_id, 30, False, "Rendering anime frames")

    try:
        for seg_i, (speaker, dialogue) in enumerate(segments):
            loc, crowd = _detect_location_and_crowd(dialogue)
            emotion = _detect_emotion(dialogue, seg_i)
            preset_key = "custom"
            if callable(resolve_character_preset):
                try:
                    preset_key = str(resolve_character_preset(speaker, dialogue).get("preset_key") or "custom")
                except Exception:
                    preset_key = "custom"

            wav_path = os.path.join(frames_dir, f"seg_{seg_i:03d}.wav")
            has_tts = _synth_tts_segment(dialogue, speaker, wav_path) if voice_enabled else False
            dur = _probe_audio_duration(wav_path) if has_tts else max(2.8, min(8.0, len(dialogue) * 0.14))
            if not has_tts:
                subprocess.run(
                    [
                        "ffmpeg",
                        "-y",
                        "-f",
                        "lavfi",
                        "-i",
                        "anullsrc=r=44100:cl=stereo",
                        "-t",
                        f"{dur:.2f}",
                        wav_path,
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            audio_parts.append(wav_path)

            scene_plan.append(
                {
                    "index": seg_i + 1,
                    "speaker": speaker,
                    "preset_key": preset_key,
                    "location": loc,
                    "crowd": crowd,
                    "emotion": emotion,
                    "duration": round(dur, 2),
                    "line": dialogue[:240],
                }
            )

            badge = _safe_speaker_badge(speaker, height=54)
            n_frames = max(12, int(round(dur * fps)))
            shot_mode = seg_i % 3
            is_punch = emotion == "shout"
            facing_right = (seg_i % 2 == 0)

            for f_i in range(n_frames):
                local_t = f_i / fps
                t_now = total_t + local_t
                prog = f_i / max(1, n_frames - 1)
                base_bg = _build_base_bg(w, h, seg_i, loc, crowd, t_now, punch=is_punch)
                bg = _draw_anime_bg(base_bg, t_now, punch=is_punch)
                char_img = render_character_frame(
                    repo_root=args.repo_root,
                    speaker=speaker,
                    t=t_now,
                    speaking=True,
                    emotion=emotion,
                    location=loc,
                    size=(440, 540),
                )
                if char_img is not None:
                    char_rgba = char_img.convert("RGBA")
                    if not facing_right:
                        char_rgba = ImageOps.mirror(char_rgba)
                    if shot_mode == 1:
                        cx = int(w * 0.16)
                    elif shot_mode == 2:
                        cx = int(w - char_rgba.width - w * 0.16)
                    else:
                        cx = (w - char_rgba.width) // 2
                    walk_bob = int(math.sin(t_now * 6.0) * 6)
                    cy = h - char_rgba.height - 96 + walk_bob
                    bg = Image.alpha_composite(bg, _place_rgba(w, h, char_rgba, cx, cy))

                punch_pop = 1.07 if (is_punch and f_i < 4) else 1.0
                zoom = (1.0 + 0.04 * prog) * punch_pop
                zw, zh = max(1, int(w / zoom)), max(1, int(h / zoom))
                shake_x = int(math.sin(t_now * 44.0) * 7) if (is_punch and f_i < 6) else 0
                shake_y = int(math.cos(t_now * 40.0) * 5) if (is_punch and f_i < 6) else 0
                zx = max(0, min(w - zw, (w - zw) // 2 + shake_x))
                zy = max(0, min(h - zh, (h - zh) // 2 + shake_y))
                framed = bg.crop((zx, zy, zx + zw, zy + zh)).resize((w, h), Image.Resampling.BILINEAR)

                if badge is not None:
                    badge_rgba = badge.convert("RGBA")
                    framed = Image.alpha_composite(framed, _place_rgba(w, h, badge_rgba, 44, 34))
                _draw_subtitle_box(framed, dialogue)

                out_png = os.path.join(frames_dir, f"frame_{frame_idx:05d}.png")
                framed.convert("RGB").save(out_png)
                frame_idx += 1

            total_t += dur

        with open(os.path.join(args.out_dir, "scene_plan.json"), "w", encoding="utf-8") as sp:
            json.dump({"scenes": scene_plan}, sp, ensure_ascii=False, indent=2)

        _write_progress(args.out_dir, run_id, 75, False, "Muxing audio and MP4")

        merged_wav = os.path.join(frames_dir, "merged.wav")
        if len(audio_parts) == 1:
            merged_wav = audio_parts[0]
        else:
            concat_list = os.path.join(frames_dir, "audio_list.txt")
            with open(concat_list, "w", encoding="utf-8") as af:
                for p in audio_parts:
                    safe_p = os.path.abspath(p).replace("'", "'\\''")
                    af.write(f"file '{safe_p}'\n")
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    concat_list,
                    "-c:a",
                    "pcm_s16le",
                    merged_wav,
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

        final_mp4 = os.path.join(args.out_dir, "redx_final.mp4")
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-framerate",
                str(fps),
                "-i",
                os.path.join(frames_dir, "frame_%05d.png"),
                "-i",
                merged_wav,
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-shortest",
                final_mp4,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        ready = os.path.isfile(final_mp4) and os.path.getsize(final_mp4) >= 50000
        _write_progress(
            args.out_dir,
            run_id,
            100 if ready else 90,
            ready,
            "Render complete" if ready else "MP4 size check failed",
        )
    finally:
        shutil.rmtree(frames_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
