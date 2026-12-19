import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import time
from typing import Any, Dict, List, Tuple

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    HAS_PIL = True
except Exception:
    Image = None
    ImageDraw = None
    ImageFilter = None
    ImageFont = None
    HAS_PIL = False


MAX_SCRIPT_CHARS = 32000

VOICE_PROFILES: Dict[str, Dict[str, Any]] = {
    "main_lead": {"label": "लीड वॉइस", "pitch": 1.00, "rate": 1.00, "gap_ms": 180},
    "hero_deep": {"label": "गंभीर पुरुष", "pitch": 0.88, "rate": 0.94, "gap_ms": 240},
    "friend_energetic": {"label": "तेज़ व फ़नी", "pitch": 1.10, "rate": 1.12, "gap_ms": 120},
    "girl_sweet": {"label": "कोमल भावुक", "pitch": 1.14, "rate": 0.97, "gap_ms": 200},
    "girl_sharp": {"label": "तीखी बेबाक", "pitch": 1.12, "rate": 1.08, "gap_ms": 140},
    "elder_male": {"label": "बूढ़ा पुरुष", "pitch": 0.82, "rate": 0.88, "gap_ms": 280},
    "elder_female": {"label": "बूढ़ी महिला", "pitch": 0.98, "rate": 0.90, "gap_ms": 260},
    "narrator_calm": {"label": "शांत नैरेटर", "pitch": 0.96, "rate": 0.95, "gap_ms": 260},
}

EMOTION_MODS: Dict[str, Dict[str, float]] = {
    "neutral": {"pitch": 1.00, "rate": 1.00, "gap": 1.00},
    "whisper": {"pitch": 0.96, "rate": 0.86, "gap": 1.30},
    "shout": {"pitch": 1.08, "rate": 1.12, "gap": 0.80},
    "mumble": {"pitch": 0.95, "rate": 0.90, "gap": 1.20},
    "emotional": {"pitch": 0.97, "rate": 0.90, "gap": 1.35},
    "funny": {"pitch": 1.05, "rate": 1.08, "gap": 0.90},
    "roast": {"pitch": 1.03, "rate": 1.06, "gap": 0.95},
    "serious": {"pitch": 0.94, "rate": 0.93, "gap": 1.15},
}

BG_PALETTES: Dict[str, List[Tuple[int, int, int]]] = {
    "room": [(16, 18, 26), (28, 20, 26), (14, 24, 30), (36, 16, 24)],
    "school": [(20, 24, 34), (34, 30, 24), (16, 30, 34), (42, 24, 24)],
    "farm": [(18, 30, 22), (34, 32, 18), (14, 24, 20), (48, 34, 16)],
    "market": [(32, 20, 24), (20, 26, 36), (44, 24, 18), (24, 18, 32)],
    "street": [(14, 16, 22), (30, 18, 24), (18, 26, 36), (42, 18, 26)],
    "flashback_childhood": [(38, 32, 24), (26, 24, 20), (48, 38, 26), (22, 20, 26)],
}

LEAD_ALIASES = {"redx", "redex", "redix", "redux", "a1 redx", "a1 radix", "a1 killu", "रेडिक्स", "रेडक्स"}


def _now_str() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _read_json(path: str) -> Dict[str, Any]:
    if not path or not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_json(path: str, payload: Dict[str, Any]) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = f"{path}.tmp.{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def _resolve_asset(repo_root: str, rel_or_abs: str) -> str:
    p = str(rel_or_abs or "").strip()
    if not p:
        return ""
    if os.path.isabs(p) and os.path.isfile(p):
        return p
    cand = os.path.join(repo_root, p)
    return cand if os.path.isfile(cand) else ""


def is_lead_speaker(speaker: str) -> bool:
    cleaned = re.sub(r"\s+", " ", str(speaker or "").strip().lower())
    if not cleaned:
        return False
    if cleaned in LEAD_ALIASES:
        return True
    return any(tok in cleaned for tok in ("redx", "redex", "redix", "redux", "रेडिक्स", "रेडक्स"))


def heal_script(raw_text: str) -> Tuple[str, str]:
    src = str(raw_text or "").replace("\r\n", "\n").replace("\r", "\n")
    src = re.sub(r"[ \t]+", " ", src)
    src = re.sub(r"\n{3,}", "\n\n", src)
    lines: List[str] = []
    for ln in src.splitlines():
        s = re.sub(r"([?!.।]){2,}", r"\1", ln.strip())
        if s:
            lines.append(s)
    cleaned = "\n".join(lines)[:MAX_SCRIPT_CHARS]
    digest = hashlib.sha1(cleaned.encode("utf-8")).hexdigest()[:12]
    return cleaned, digest


def detect_location_outfit_sfx(text: str) -> Tuple[str, str, str]:
    low = str(text or "").lower()
    if any(k in low for k in ("बचपन", "छोटा था", "फ्लैशबैक", "flashback", "childhood")):
        return "flashback_childhood", "childhood_core", "footsteps_corridor"
    if any(k in low for k in ("स्कूल", "क्लास", "school", "classroom")):
        return "school", "school_uniform", "footsteps_corridor"
    if any(k in low for k in ("खेत", "गाँव", "गांव", "farm", "field")):
        return "farm", "farm_wear", "footsteps_soil_leaves"
    if any(k in low for k in ("बाज़ार", "बाजार", "market", "दुकान")):
        return "market", "market_wear", "crowd_ambience_light"
    if any(k in low for k in ("सड़क", "रोड", "घूमने", "street")):
        return "street", "street_wear", "footsteps_asphalt"
    return "room", "room_core", "footsteps_room"


def detect_mood(text: str) -> str:
    low = str(text or "").lower()
    if "!" in low or any(k in low for k in ("चिल्ला", "चीख", "shout", "खबरदार")):
        return "shout"
    if any(k in low for k in ("उम्म", "hmm", "हम्म", "बड़बड़ा", "mumble")):
        return "mumble"
    if any(k in low for k in ("फुसफुस", "धीमे", "whisper")):
        return "whisper"
    if any(k in low for k in ("रोस्ट", "roast", "ताने", "धज्जियां")):
        return "roast"
    if any(k in low for k in ("दर्द", "दुख", "रोना", "आंसू", "टूटा", "sad", "emotional")):
        return "emotional"
    if any(k in low for k in ("हंस", "हँस", "मज़ाक", "मजाक", "कॉमेडी", "funny", "पंच")):
        return "funny"
    if any(k in low for k in ("सीरियस", "गंभीर", "serious", "फैसला")):
        return "serious"
    return "neutral"


def extract_explicit_name(line: str) -> str:
    ln = str(line or "").strip()
    m = re.match(r"^([^\s:\-–—]{1,20}(?:\s+[^\s:\-–—]{1,20}){0,2})\s*[:：\-–—]\s*(.+)$", ln)
    if not m:
        return ""
    cand = m.group(1).strip()
    blocked = ("सीन", "scene", "दृश्य", "पार्ट", "part", "संवाद", "dialogue", "स्क्रिप्ट", "script", "मूड", "sfx", "bgm")
    if cand.lower() in blocked or re.match(r"^(सीन|scene|दृश्य|पार्ट|part)\s*\d+$", cand.lower()):
        return ""
    return cand


def auto_split_parts(script: str, max_chars: int = 900) -> List[str]:
    lines = [ln.strip() for ln in script.splitlines() if ln.strip()]
    if not lines:
        return []
    parts: List[str] = []
    buf: List[str] = []
    cur = 0
    for ln in lines:
        add = len(ln) + (1 if buf else 0)
        if buf and cur + add > max_chars:
            parts.append("\n".join(buf))
            buf = [ln]
            cur = len(ln)
        else:
            buf.append(ln)
            cur += add
    if buf:
        parts.append("\n".join(buf))
    return parts


def build_voice_plan(voice_key: str, mood: str, ref_path: str, is_lead: bool) -> Dict[str, Any]:
    vk = "main_lead" if is_lead else (voice_key if voice_key in VOICE_PROFILES else "narrator_calm")
    base = VOICE_PROFILES[vk]
    mod = EMOTION_MODS.get(mood, EMOTION_MODS["neutral"])
    return {
        "voice_key": vk,
        "label": base["label"],
        "voice_mode": "REDX_CLONE" if is_lead else "NPC_NATURAL_AI",
        "identity_lock": bool(is_lead),
        "voice_ref_path": ref_path if is_lead else "",
        "mood": mood,
        "pitch": round(base["pitch"] * mod["pitch"], 3),
        "rate": round(base["rate"] * mod["rate"], 3),
        "gap_ms": int(base["gap_ms"] * mod["gap"]),
    }


def build_micro_cuts(part_idx: int, loc: str, mood: str, duration_sec: float = 3.0) -> List[Dict[str, Any]]:
    """1 सेकंड में 8-12 बैकग्राउंड/स्केच कट्स (RJ Bucket List / Not Your Type स्टाइल)."""
    cuts_per_sec = 10 if mood in ("funny", "roast", "shout") else 8
    total_cuts = max(6, min(36, int(round(duration_sec * cuts_per_sec))))
    step = round(duration_sec / total_cuts, 3)
    modes = ["sketch_bg", "paper_grain", "impact_flash", "camera_zoom", "silhouette_cut"]
    out: List[Dict[str, Any]] = []
    for i in range(total_cuts):
        mode = modes[(i + part_idx) % len(modes)]
        out.append({
            "cut_index": i,
            "start_sec": round(i * step, 3),
            "duration_sec": step,
            "location": loc,
            "cut_mode": mode,
            "shake_px": 14 if mood in ("shout", "roast") else 6,
        })
    return out


def _collect_pool_backgrounds(repo_root: str) -> List[str]:
    found: List[str] = []
    bg_dirs = [
        os.path.join(repo_root, "assets", "backgrounds"),
        os.path.join(repo_root, "assets", "bg"),
        os.path.join(repo_root, "assets"),
    ]
    for d in bg_dirs:
        if not os.path.isdir(d):
            continue
        for root, _, files in os.walk(d):
            for fn in sorted(files):
                if fn.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                    p = os.path.join(root, fn)
                    if os.path.isfile(p) and os.path.getsize(p) > 0 and p not in found:
                        found.append(p)
    return found


def _render_hand_drawn_frame_pil(
    out_png: str,
    width: int,
    height: int,
    loc: str,
    speaker: str,
    dialogue: str,
    cut_mode: str,
    seed_val: int,
    font_path: str,
    bg_pool: List[str],
) -> bool:
    if not HAS_PIL:
        return False
    try:
        palette = BG_PALETTES.get(loc, BG_PALETTES["room"])
        base_col = palette[seed_val % len(palette)]

        if bg_pool:
            bg_src = bg_pool[seed_val % len(bg_pool)]
            img = Image.open(bg_src).convert("RGB").resize((width, height))
            tint = Image.new("RGB", (width, height), base_col)
            img = Image.blend(img, tint, 0.42)
        else:
            img = Image.new("RGB", (width, height), base_col)

        draw = ImageDraw.Draw(img)

        # रफ हैंड-ड्रॉन स्केच लाइन्स (non-AI लुक)
        stroke_col = (235, 65, 85) if cut_mode == "impact_flash" else (210, 215, 228)
        for i in range(18):
            x0 = ((seed_val * 73 + i * 197) % width)
            y0 = ((seed_val * 41 + i * 131) % height)
            x1 = (x0 + ((i * 59) % 240) - 120)
            y1 = (y0 + ((i * 47) % 180) - 90)
            draw.line([(x0, y0), (x1, y1)], fill=stroke_col, width=2)

        # स्पीकर बैज + डायलॉग पट्टी
        banner_top = int(height * 0.72)
        draw.rectangle([48, banner_top, width - 48, height - 72], fill=(12, 14, 22), outline=stroke_col, width=3)

        font_title = None
        font_body = None
        if font_path and os.path.isfile(font_path):
            try:
                font_title = ImageFont.truetype(font_path, 36)
                font_body = ImageFont.truetype(font_path, 42)
            except Exception:
                font_title = None
                font_body = None

        tag_txt = f"{speaker} | {loc} | {cut_mode}"
        draw.text((74, banner_top + 18), tag_txt, fill=(255, 110, 125), font=font_title)
        wrapped = "\n".join(re.findall(r".{1,26}(?:\s+|$)", dialogue.strip()))[:180] or dialogue[:120]
        draw.text((74, banner_top + 74), wrapped, fill=(246, 248, 252), font=font_body)

        if cut_mode == "paper_grain":
            img = img.filter(ImageFilter.SMOOTH_MORE)

        os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
        img.save(out_png, "PNG")
        return os.path.isfile(out_png) and os.path.getsize(out_png) > 0
    except Exception:
        return False


def _try_stitch_audio_ffmpeg(audio_files: List[str], out_wav: str) -> bool:
    if not audio_files or not _has_ffmpeg():
        return False
    list_file = f"{out_wav}.concat.txt"
    try:
        with open(list_file, "w", encoding="utf-8") as f:
            for af in audio_files:
                safe = af.replace("'", "'\\''")
                f.write(f"file '{safe}'\n")
        cmd = [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", list_file, "-c:a", "pcm_s16le", out_wav,
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        return res.returncode == 0 and os.path.isfile(out_wav) and os.path.getsize(out_wav) > 0
    except Exception:
        return False
    finally:
        try:
            if os.path.isfile(list_file):
                os.remove(list_file)
        except Exception:
            pass


def _render_mp4_from_frames(frames_dir: str, out_mp4: str, audio_wav: str, fps: int = 12) -> bool:
    if not _has_ffmpeg():
        return False
    pattern = os.path.join(frames_dir, "frame_%04d.png")
    cmd = ["ffmpeg", "-y", "-framerate", str(fps), "-i", pattern]
    if audio_wav and os.path.isfile(audio_wav) and os.path.getsize(audio_wav) > 0:
        cmd += ["-i", audio_wav, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", out_mp4]
    else:
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", out_mp4]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=240)
        return res.returncode == 0 and os.path.isfile(out_mp4) and os.path.getsize(out_mp4) > 0
    except Exception:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="REDX Ultra GitHub Render Worker")
    parser.add_argument("--job", default="github_animation_job.json")
    parser.add_argument("--out-dir", default="redx_render_output")
    parser.add_argument("--repo-root", default=".")
    args = parser.parse_args()

    repo_root = os.path.abspath(args.repo_root)
    job_path = args.job if os.path.isabs(args.job) else os.path.join(repo_root, args.job)
    out_dir = args.out_dir if os.path.isabs(args.out_dir) else os.path.join(repo_root, args.out_dir)
    frames_dir = os.path.join(out_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    job = _read_json(job_path)
    raw_script = str(job.get("script") or "").strip()
    scenes_in = list(job.get("scenes") or [])
    if not raw_script and scenes_in:
        raw_script = "\n".join(
            f"{sc.get('speaker') or 'REDX'}: {sc.get('text') or ''}".strip()
            for sc in scenes_in
            if str(sc.get("text") or "").strip()
        )
    healed_script, script_hash = heal_script(raw_script or "REDX: कहानी शुरू होती है।")

    default_voice_key = str(job.get("voice_key") or "main_lead")
    if default_voice_key not in VOICE_PROFILES:
        default_voice_key = "main_lead"

    voice_refs_in = dict(job.get("voice_refs") or {})
    resolved_refs: Dict[str, Dict[str, Any]] = {}
    for vk in VOICE_PROFILES:
        configured = str(voice_refs_in.get(vk) or os.path.join("assets", "voices", f"{vk}.wav"))
        found = _resolve_asset(repo_root, configured)
        resolved_refs[vk] = {
            "configured": configured,
            "resolved_path": found,
            "exists": bool(found),
        }

    explicit_names: List[str] = []
    for nm in list(job.get("names") or []):
        s = str(nm or "").strip()
        if s and s not in explicit_names:
            explicit_names.append(s)
    for ln in healed_script.splitlines():
        nm = extract_explicit_name(ln)
        if nm and nm not in explicit_names:
            explicit_names.append(nm)

    raw_parts = list(job.get("parts") or [])
    if raw_parts:
        part_texts = [str(p.get("text") or "").strip() or healed_script for p in raw_parts]
    else:
        part_texts = auto_split_parts(healed_script) or [healed_script]

    font_path = _resolve_asset(repo_root, "assets/hindi.ttf")
    bg_pool = _collect_pool_backgrounds(repo_root)

    total_parts = len(part_texts)
    rendered_parts: List[Dict[str, Any]] = []
    found_audio_clips: List[str] = []
    frame_counter = 0

    for idx, p_text in enumerate(part_texts, start=1):
        speaker = extract_explicit_name(p_text) or "REDX"
        is_lead = is_lead_speaker(speaker)
        loc, outfit, sfx_name = detect_location_outfit_sfx(p_text)
        mood = detect_mood(p_text)
        ref_path = resolved_refs.get(default_voice_key, {}).get("resolved_path", "")
        voice_plan = build_voice_plan(default_voice_key, mood, ref_path, is_lead=is_lead)
        sfx_path = _resolve_asset(repo_root, os.path.join("assets", "sfx", f"{sfx_name}.wav"))

        part_audio_candidate = _resolve_asset(
            repo_root, os.path.join("assets", "voices", f"part_{idx}_{script_hash}.wav")
        )
        if part_audio_candidate:
            found_audio_clips.append(part_audio_candidate)

        cuts = build_micro_cuts(idx, loc, mood, duration_sec=3.0)
        part_frames: List[str] = []
        for c in cuts:
            frame_counter += 1
            f_path = os.path.join(frames_dir, f"frame_{frame_counter:04d}.png")
            ok_f = _render_hand_drawn_frame_pil(
                out_png=f_path,
                width=1280,
                height=720,
                loc=loc,
                speaker=speaker,
                dialogue=p_text,
                cut_mode=c["cut_mode"],
                seed_val=idx * 100 + c["cut_index"],
                font_path=font_path,
                bg_pool=bg_pool,
            )
            if ok_f:
                part_frames.append(f_path)

        camera_note = (
            "धीमा कैमरा पैन व इमोशनल क्लोज़-अप"
            if mood in ("emotional", "whisper")
            else "तेज़ पंच कट व डायनामिक ज़ूम"
            if mood in ("funny", "roast", "shout")
            else "स्मूथ ईज़-इन/ईज़-आउट मोशन"
        )

        rendered_parts.append({
            "part": idx,
            "total_parts": total_parts,
            "continuity_hash": script_hash,
            "speaker": speaker,
            "location": loc,
            "outfit": outfit,
            "sfx": sfx_name,
            "sfx_found": bool(sfx_path),
            "micro_cuts_count": len(cuts),
            "frames_generated": len(part_frames),
            "camera_note": camera_note,
            "voice_plan": voice_plan,
            "healed_preview": p_text[:280],
        })

    stitched_wav = os.path.join(out_dir, f"redx_audio_{script_hash}.wav")
    audio_stitched = _try_stitch_audio_ffmpeg(found_audio_clips, stitched_wav)

    final_mp4 = os.path.join(out_dir, "redx_final.mp4")
    video_rendered = _render_mp4_from_frames(frames_dir, final_mp4, stitched_wav if audio_stitched else "", fps=12)

    summary_txt = os.path.join(out_dir, f"redx_render_{script_hash}.txt")
    with open(summary_txt, "w", encoding="utf-8") as f:
        f.write(
            f"REDX RENDER | hash={script_hash} | parts={total_parts} | "
            f"frames={frame_counter} | video={video_rendered} | stitched_wav={audio_stitched}\n"
        )
        f.write(f"Names: {', '.join(explicit_names) if explicit_names else '(none/locked)'}\n")
        for rp in rendered_parts:
            vp = rp["voice_plan"]
            f.write(
                f"- Part {rp['part']}/{rp['total_parts']} [{rp['speaker']}/{vp['voice_mode']}] "
                f"[{rp['location']}/{rp['outfit']}/{rp['sfx']}] cuts={rp['micro_cuts_count']} "
                f"mood={vp['mood']} pitch={vp['pitch']} rate={vp['rate']} | {rp['healed_preview']}\n"
            )

    manifest = {
        "ok": True,
        "project": str(job.get("project") or "A1 Redix"),
        "script_hash": script_hash,
        "healed_script": healed_script,
        "explicit_names": explicit_names,
        "default_voice_key": default_voice_key,
        "voice_refs": resolved_refs,
        "packets_count": len(list(job.get("packets") or [])),
        "parts_count": total_parts,
        "frames_count": frame_counter,
        "pil_available": HAS_PIL,
        "ffmpeg_available": _has_ffmpeg(),
        "audio_stitched": audio_stitched,
        "stitched_audio_path": stitched_wav if audio_stitched else "",
        "video_rendered": video_rendered,
        "output_video": final_mp4 if video_rendered else "",
        "output_file": summary_txt,
        "rendered_parts": rendered_parts,
        "completed_at": int(time.time()),
        "updated_at": _now_str(),
    }
    manifest_path = os.path.join(out_dir, "render_manifest.json")
    _write_json(manifest_path, manifest)

    notif_path = os.path.join(out_dir, "worker_notification.json")
    _write_json(
        notif_path,
        {
            "title": "A1 Redix रेंडर तैयार",
            "body": f"{total_parts} पार्ट्स, {frame_counter} फ़्रेम्स प्रोसेस हुए (video={video_rendered})",
            "manifest_path": manifest_path,
            "output_video": final_mp4 if video_rendered else "",
            "output_file": summary_txt,
            "stitched_audio_path": stitched_wav if audio_stitched else "",
            "timestamp": int(time.time()),
        },
    )

    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as gh_out:
            gh_out.write(f"manifest_path={manifest_path}\n")
            gh_out.write(f"output_video={final_mp4 if video_rendered else ''}\n")
            gh_out.write(f"output_file={summary_txt}\n")
            gh_out.write(f"notification_path={notif_path}\n")
            gh_out.write(f"audio_stitched={'true' if audio_stitched else 'false'}\n")
            gh_out.write(f"video_rendered={'true' if video_rendered else 'false'}\n")

    print(f"REDX_WORKER_OK hash={script_hash} parts={total_parts} frames={frame_counter} video={video_rendered}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
