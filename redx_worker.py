import argparse
import json
import math
import os
import shutil
import subprocess
import textwrap
import time
from typing import Dict, List

from PIL import Image, ImageDraw, ImageFont

from bg_director import collect_background_pool, render_background_frame
from character_rig import draw_character_rig_layer
from scene_planner import is_lead_speaker, plan_script_shots
from voice_engine import concat_and_mix_audio, synth_line_audio


def _write_json(path: str, data: Dict) -> None:
    out_abs = os.path.abspath(path)
    os.makedirs(os.path.dirname(out_abs), exist_ok=True)
    tmp = f"{out_abs}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, out_abs)


def _find_font(repo_root: str) -> str:
    for p in (
        os.path.join(repo_root, "assets", "hindi.ttf"),
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if os.path.isfile(p) and os.path.getsize(p) > 1000:
            return p
    return ""


def _find_lead_sample(repo_root: str) -> str:
    for p in (
        os.path.join(repo_root, "assets", "voices", "base_calm.m4a"),
        os.path.join(repo_root, "assets", "voices", "lead_fast_funny.m4a"),
    ):
        if os.path.isfile(p) and os.path.getsize(p) > 500:
            return p
    return ""


def _find_char_image(repo_root: str) -> str:
    for p in (
        os.path.join(repo_root, "assets", "characters", "redx_main.png"),
        os.path.join(repo_root, "assets", "characters", "main.png"),
    ):
        if os.path.isfile(p) and os.path.getsize(p) > 500:
            return p
    return ""


def _find_bgm(repo_root: str) -> str:
    for p in (
        os.path.join(repo_root, "assets", "bgm", "emotional.mp3"),
        os.path.join(repo_root, "assets", "bgm", "main.mp3"),
        os.path.join(repo_root, "assets", "bgm", "bgm.wav"),
    ):
        if os.path.isfile(p) and os.path.getsize(p) > 500:
            return p
    return ""


def _find_sfx(repo_root: str, sfx_name: str) -> str:
    if not sfx_name:
        return ""
    for ext in (".wav", ".mp3", ".m4a", ".ogg"):
        p = os.path.join(repo_root, "assets", "sfx", f"{sfx_name}{ext}")
        if os.path.isfile(p) and os.path.getsize(p) > 0:
            return p
    return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", default="github_animation_job.json")
    ap.add_argument("--out-dir", default="redx_render_output")
    ap.add_argument("--repo-root", default=".")
    args = ap.parse_args()

    repo_root = os.path.abspath(args.repo_root)
    out_dir = os.path.abspath(args.out_dir)
    frames_dir = os.path.join(out_dir, "frames")
    audio_dir = os.path.join(out_dir, "audio")
    shutil.rmtree(frames_dir, ignore_errors=True)
    os.makedirs(frames_dir, exist_ok=True)
    os.makedirs(audio_dir, exist_ok=True)

    run_id = os.environ.get("GITHUB_RUN_ID", "")
    progress_file = os.path.join(out_dir, "progress.json")
    _write_json(
        progress_file,
        {
            "ok": False,
            "run_id": run_id,
            "percent": 10,
            "message": "स्क्रिप्ट तैयार हो रही है...",
            "mp4_ready": False,
        },
    )

    script_text = "REDX: आज कहानी शुरू होती है।\nराहुल: क्या सच में ऐसा हुआ?"
    job_path = args.job if os.path.isabs(args.job) else os.path.join(repo_root, args.job)
    if os.path.isfile(job_path):
        try:
            with open(job_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and str(data.get("script") or "").strip():
                script_text = str(data["script"]).strip()
        except Exception:
            pass

    W, H, fps = 1280, 720, 24
    shots = plan_script_shots(script_text, fps=fps)
    font_path = _find_font(repo_root)
    try:
        f_spk = ImageFont.truetype(font_path, 28) if font_path else ImageFont.load_default()
        f_dlg = ImageFont.truetype(font_path, 38) if font_path else ImageFont.load_default()
    except Exception:
        f_spk = f_dlg = ImageFont.load_default()

    lead_sample = _find_lead_sample(repo_root)
    char_path = _find_char_image(repo_root)
    bgm_path = _find_bgm(repo_root)
    bg_pool = collect_background_pool(repo_root)

    clip_wavs: List[str] = []
    sfx_used: List[str] = []
    frames_txt: List[str] = []
    frame_idx = 0

    for i, sh in enumerate(shots, start=1):
        spk, dlg = sh["speaker"], sh["dialogue"]
        lead = is_lead_speaker(spk)
        emo, loc = sh["emotion"], sh["location"]

        wav = os.path.join(audio_dir, f"line_{i:02d}.wav")
        dur = synth_line_audio(dlg, spk, lead, emo, lead_sample, wav)
        clip_wavs.append(wav)

        sfx_p = _find_sfx(repo_root, sh.get("sfx", ""))
        if sfx_p and sfx_p not in sfx_used:
            sfx_used.append(sfx_p)

        n_frames = max(fps * 2, int(dur * fps))
        accent = (232, 74, 98) if lead else (72, 196, 232)
        speaker_badge = spk[:18] if sh.get("allow_name_announce", True) else ("REDX" if lead else "NPC")

        for k in range(n_frames):
            bg = render_background_frame(
                W,
                H,
                loc,
                emo,
                k,
                sh["camera_move"],
                bg_pool,
                sh.get("explicit_bg", ""),
                sh.get("auto_bg", True),
            )
            if bg is None:
                bg = Image.new("RGBA", (W, H), (14, 17, 28, 255))
            t = k / float(max(1, n_frames - 1))
            zoom = 1.0 + (
                0.07 * t
                if sh["camera_move"] == "slow_push_in"
                else 0.04 * abs(math.sin(t * math.pi))
            )
            zw, zh = int(W / zoom), int(H / zoom)
            frame = bg.crop(
                ((W - zw) // 2, (H - zh) // 2, (W + zw) // 2, (H + zh) // 2)
            ).resize((W, H), Image.Resampling.BILINEAR)

            anchor_x = int(W * (0.38 if lead else 0.62))
            frame = draw_character_rig_layer(
                frame,
                frame_idx=k,
                emotion=emo,
                hair_motion=sh["hair_motion"],
                is_lead=lead,
                speaker=spk,
                anchor=(anchor_x, int(H * 0.56)),
                scale=1.0,
                character_path=char_path if lead else None,
            )

            draw = ImageDraw.Draw(frame, "RGBA")
            draw.rounded_rectangle(
                [60, 530, W - 60, 682],
                radius=18,
                fill=(10, 12, 18, 235),
                outline=accent,
                width=3,
            )
            draw.rounded_rectangle([88, 506, 300, 548], radius=10, fill=accent)
            draw.text((104, 512), speaker_badge, fill=(12, 14, 20), font=f_spk)
            draw.text(
                (90, 566),
                "\n".join(textwrap.wrap(dlg, width=44)[:2]),
                fill=(248, 250, 255),
                font=f_dlg,
            )

            fp = os.path.join(frames_dir, f"f_{frame_idx:05d}.png")
            frame.convert("RGB").save(fp, optimize=True)
            esc_fp = os.path.abspath(fp).replace("'", "'\\''")
            frames_txt.append(f"file '{esc_fp}'\nduration {1.0/fps:.6f}\n")
            frame_idx += 1

        pct = 15 + int((i / max(1, len(shots))) * 70)
        _write_json(
            progress_file,
            {
                "ok": False,
                "run_id": run_id,
                "percent": pct,
                "message": f"सीन {i}/{len(shots)} रेंडर हो रहा है...",
                "mp4_ready": False,
            },
        )

    merged_wav = os.path.join(audio_dir, "merged.wav")
    audio_ok = concat_and_mix_audio(clip_wavs, merged_wav, bgm_path=bgm_path, sfx_clips=sfx_used)

    frames_list = os.path.join(out_dir, "frames.txt")
    with open(frames_list, "w", encoding="utf-8") as f:
        f.writelines(frames_txt)

    final_mp4 = os.path.join(out_dir, "redx_final.mp4")
    cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", frames_list]
    if audio_ok:
        cmd += ["-i", merged_wav, "-shortest"]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-shortest"]
    cmd += [
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "21",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-movflags",
        "+faststart",
        final_mp4,
    ]
    ok = (
        subprocess.call(cmd) == 0
        and os.path.isfile(final_mp4)
        and os.path.getsize(final_mp4) > 102400
    )

    _write_json(
        progress_file,
        {
            "ok": ok,
            "run_id": run_id,
            "percent": 100 if ok else 0,
            "message": "REDX MP4 तैयार है!" if ok else "रेंडर पूरा नहीं हो सका",
            "mp4_ready": ok,
            "updated_at": int(time.time()),
        },
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
