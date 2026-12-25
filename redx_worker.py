import argparse
import json
import math
import os
import re
import subprocess
import tempfile
from typing import List, Tuple
from PIL import Image, ImageDraw

from character_rig import build_speaker_badge, render_character_frame, _find_font


def _is_redx_name(name: str) -> bool:
    low = re.sub(r"\s+", " ", (name or "").strip().lower())
    return low in ("redx", "redex", "redix", "redux", "रेडिक्स", "रेडक्स") or "redx" in low


def _parse_lines(script_text: str) -> List[Tuple[str, str]]:
    lines = []
    cur_speaker = "REDX"
    redx_seen_count = 0

    for raw in (script_text or "").splitlines():
        s = raw.strip()
        if not s:
            continue
        m = re.match(r"^([^:\-–—]{1,24})\s*[:：\-–—]\s*(.+)$", s)
        if m and len(m.group(1).strip().split()) <= 3:
            raw_speaker = m.group(1).strip()
            dialogue = m.group(2).strip()
            if _is_redx_name(raw_speaker):
                redx_seen_count += 1
                speaker = "REDX" if redx_seen_count >= 2 else "Narrator"
            else:
                speaker = raw_speaker
            cur_speaker = speaker
        else:
            dialogue = s
        lines.append((cur_speaker, dialogue))
    return lines or [("REDX", "आज कहानी शुरू होती है।")]


def _probe_audio_duration(audio_path: str) -> float:
    if not os.path.isfile(audio_path) or os.path.getsize(audio_path) == 0:
        return 0.0
    try:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", audio_path,
            ],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        val = float(out)
        return val if val > 0.2 else 0.0
    except Exception:
        return 0.0


def _synth_tts_segment(text: str, speaker: str, out_wav: str) -> bool:
    voice = "hi-IN-MadhurNeural" if speaker == "REDX" else "hi-IN-SwaraNeural"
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


def _build_base_bg(w: int, h: int, scene_idx: int) -> Image.Image:
    palettes = [
        ((24, 24, 56), (224, 96, 48)),
        ((16, 34, 58), (242, 148, 52)),
        ((28, 18, 44), (190, 56, 88)),
    ]
    c1, c2 = palettes[scene_idx % len(palettes)]
    col = Image.new("RGBA", (1, h))
    for y in range(h):
        k = y / max(1, h - 1)
        r = int(c1[0] * (1 - k) + c2[0] * k)
        g = int(c1[1] * (1 - k) + c2[1] * k)
        b = int(c1[2] * (1 - k) + c2[2] * k)
        col.putpixel((0, y), (r, g, b, 255))

    bg = col.resize((w, h), Image.Resampling.BILINEAR)
    d = ImageDraw.Draw(bg)
    roof_y = int(h * 0.78)
    d.rectangle([0, roof_y, w, h], fill=(14, 15, 22, 255))
    d.line([(0, roof_y), (w, roof_y)], fill=(255, 145, 70, 180), width=4)
    return bg


def _draw_anime_bg(base_bg: Image.Image, t: float) -> Image.Image:
    w, h = base_bg.size
    img = base_bg.copy()
    d = ImageDraw.Draw(img)

    cx, cy = w * 0.5, h * 0.42
    for i in range(18):
        ang = (i / 18.0) * math.tau + (t * 0.15)
        r_in = 260 + ((i * 37) % 140)
        r_out = max(w, h)
        x1, y1 = cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in
        x2, y2 = cx + math.cos(ang) * r_out, cy + math.sin(ang) * r_out
        d.line([(x1, y1), (x2, y2)], fill=(255, 225, 190, 48), width=2)
    return img


def _draw_subtitle_box(frame: Image.Image, text: str) -> None:
    w, h = frame.size
    font = _find_font(36)
    d = ImageDraw.Draw(frame)

    words = text.split()
    lines = []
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
    lines = lines[-2:]

    box_h = 48 * len(lines) + 26
    y0 = h - box_h - 36
    x0 = 70
    x1 = w - 70
    d.rounded_rectangle(
        [x0, y0, x1, y0 + box_h],
        radius=16,
        fill=(10, 12, 18, 215),
        outline=(255, 180, 90, 160),
        width=2,
    )

    for idx, ln in enumerate(lines):
        bbox = d.textbbox((0, 0), ln, font=font)
        lw = bbox[2] - bbox[0]
        lx = (w - lw) // 2
        ly = y0 + 13 + idx * 48
        d.text((lx + 2, ly + 2), ln, font=font, fill=(0, 0, 0, 255))
        d.text((lx, ly), ln, font=font, fill=(255, 250, 235, 255))


def _write_progress(out_dir: str, run_id: str, percent: int, mp4_ready: bool, message: str) -> None:
    payload = {
        "run_id": str(run_id or ""),
        "percent": int(percent),
        "mp4_ready": bool(mp4_ready),
        "message": message,
    }
    p = os.path.join(out_dir, "progress.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--repo-root", default=".")
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    _write_progress(args.out_dir, run_id, 10, False, "Loading script")

    with open(args.job, "r", encoding="utf-8") as f:
        job_data = json.load(f)
    script_text = str(job_data.get("script") or "REDX: आज कहानी शुरू होती है।")
    segments = _parse_lines(script_text)[:12]

    fps = 12
    w, h = 1280, 720
    frames_dir = tempfile.mkdtemp(prefix="redx_frames_")
    audio_parts = []
    frame_idx = 0
    total_t = 0.0

    _write_progress(args.out_dir, run_id, 30, False, "Rendering anime frames")

    for seg_i, (speaker, dialogue) in enumerate(segments):
        wav_path = os.path.join(frames_dir, f"seg_{seg_i:02d}.wav")
        has_tts = _synth_tts_segment(dialogue, speaker, wav_path)
        dur = _probe_audio_duration(wav_path) if has_tts else max(2.2, min(5.0, len(dialogue) * 0.12))
        if not has_tts:
            subprocess.run(
                ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{dur:.2f}", wav_path],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        audio_parts.append(wav_path)

        badge = build_speaker_badge(speaker, height=54)
        base_bg = _build_base_bg(w, h, seg_i)
        n_frames = max(8, int(round(dur * fps)))

        for f_i in range(n_frames):
            local_t = f_i / fps
            bg = _draw_anime_bg(base_bg, total_t + local_t)
            char_img = render_character_frame(
                repo_root=args.repo_root,
                speaker=speaker,
                t=total_t + local_t,
                speaking=True,
                emotion="serious_rough" if seg_i % 2 == 1 else "calm",
                size=(420, 520),
            )
            cx = (w - char_img.width) // 2
            cy = h - char_img.height - 92
            bg.paste(char_img, (cx, cy), char_img)
            bg.paste(badge, (44, 34), badge)
            _draw_subtitle_box(bg, dialogue)

            out_png = os.path.join(frames_dir, f"frame_{frame_idx:05d}.png")
            bg.convert("RGB").save(out_png)
            frame_idx += 1

        total_t += dur

    _write_progress(args.out_dir, run_id, 75, False, "Muxing audio and MP4")

    merged_wav = os.path.join(frames_dir, "merged.wav")
    if len(audio_parts) == 1:
        merged_wav = audio_parts[0]
    else:
        concat_list = os.path.join(frames_dir, "audio_list.txt")
        with open(concat_list, "w", encoding="utf-8") as af:
            for p in audio_parts:
                af.write(f"file '{os.path.abspath(p)}'\n")
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list, "-c:a", "pcm_s16le", merged_wav],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    final_mp4 = os.path.join(args.out_dir, "redx_final.mp4")
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(fps),
            "-i", os.path.join(frames_dir, "frame_%05d.png"),
            "-i", merged_wav,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "128k",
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


if __name__ == "__main__":
    main()
