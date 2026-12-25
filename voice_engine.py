import asyncio
import hashlib
import os
import subprocess
from typing import List, Optional

NPC_VOICES = [
    "hi-IN-MadhurNeural",
    "hi-IN-SwaraNeural",
    "en-IN-PrabhatNeural",
    "en-IN-NeerjaNeural",
]


def pick_npc_voice(speaker: str, emotion: str = "neutral") -> str:
    low = str(speaker or "").lower()
    if any(k in low for k in ("दीदी", "बहन", "माँ", "मां", "दादी", "girl", "miss")):
        return "hi-IN-SwaraNeural" if emotion != "roast" else "en-IN-NeerjaNeural"
    h = int(hashlib.md5(low.encode("utf-8")).hexdigest(), 16)
    return NPC_VOICES[h % len(NPC_VOICES)]


def probe_duration(path: str) -> float:
    try:
        val = float(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    path,
                ],
                text=True,
                timeout=20,
            ).strip()
        )
        return val if val > 0.4 else 3.5
    except Exception:
        return 3.5


async def _edge_save(text: str, voice: str, out_mp3: str) -> None:
    import edge_tts
    await edge_tts.Communicate(str(text or "")[:450], voice).save(out_mp3)


def _run_edge_tts_safe(text: str, voice: str, out_mp3: str) -> bool:
    try:
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(_edge_save(text, voice, out_mp3))
        finally:
            loop.close()
        return os.path.isfile(out_mp3) and os.path.getsize(out_mp3) > 500
    except Exception:
        return False


def synth_line_audio(
    text: str,
    speaker: str,
    is_lead: bool,
    emotion: str,
    lead_sample: str,
    out_wav: str,
) -> float:
    out_abs = os.path.abspath(out_wav)
    os.makedirs(os.path.dirname(out_abs), exist_ok=True)

    if is_lead and lead_sample and os.path.isfile(lead_sample) and os.path.getsize(lead_sample) > 500:
        dur = max(2.8, min(7.5, probe_duration(lead_sample)))
        rc = subprocess.call(
            [
                "ffmpeg",
                "-y",
                "-stream_loop",
                "-1",
                "-i",
                lead_sample,
                "-t",
                f"{dur:.2f}",
                "-af",
                "loudnorm=I=-16:TP=-1.5:LRA=11",
                "-ar",
                "44100",
                "-ac",
                "1",
                out_abs,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if rc == 0 and os.path.isfile(out_abs) and os.path.getsize(out_abs) > 500:
            return dur

    tmp_mp3 = f"{out_abs}.tmp.mp3"
    voice = pick_npc_voice(speaker, emotion)
    try:
        if _run_edge_tts_safe(text, voice, tmp_mp3):
            emo = str(emotion or "neutral").lower()
            rate = (
                "atempo=1.10"
                if emo in ("funny", "roast")
                else ("atempo=0.90" if emo == "emotional" else "anull")
            )
            rc = subprocess.call(
                ["ffmpeg", "-y", "-i", tmp_mp3, "-af", rate, "-ar", "44100", "-ac", "1", out_abs],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if rc == 0 and os.path.isfile(out_abs) and os.path.getsize(out_abs) > 500:
                return max(2.2, min(10.0, probe_duration(out_abs)))
    finally:
        if os.path.isfile(tmp_mp3):
            try:
                os.remove(tmp_mp3)
            except Exception:
                pass

    dur = 3.5
    subprocess.call(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=mono",
            "-t",
            f"{dur:.2f}",
            out_abs,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return dur


def concat_and_mix_audio(
    clip_wavs: List[str],
    out_wav: str,
    bgm_path: Optional[str] = None,
    sfx_clips: Optional[List[str]] = None,
) -> bool:
    valid = [c for c in (clip_wavs or []) if c and os.path.isfile(c) and os.path.getsize(c) > 0]
    if not valid:
        return False

    out_abs = os.path.abspath(out_wav)
    list_file = f"{out_abs}.list.txt"
    with open(list_file, "w", encoding="utf-8") as f:
        for c in valid:
            esc = os.path.abspath(c).replace("'", "'\\''")
            f.write(f"file '{esc}'\n")

    rc = subprocess.call(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_file, "-c:a", "pcm_s16le", out_abs],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        os.remove(list_file)
    except Exception:
        pass
    if rc != 0 or not os.path.isfile(out_abs):
        return False

    extras = []
    if bgm_path and os.path.isfile(bgm_path) and os.path.getsize(bgm_path) > 0:
        extras.append((bgm_path, 0.14))
    for s in (sfx_clips or []):
        if s and os.path.isfile(s) and os.path.getsize(s) > 0:
            extras.append((s, 0.25))
            break
    if not extras:
        return True

    mixed = f"{out_abs}.mix.wav"
    cmd = ["ffmpeg", "-y", "-i", out_abs]
    filters = ["[0:a]volume=1.0[a0]"]
    inputs = ["[a0]"]
    for i, (ep, vol) in enumerate(extras, start=1):
        cmd += ["-stream_loop", "-1", "-i", ep]
        filters.append(f"[{i}:a]volume={vol}[a{i}]")
        inputs.append(f"[a{i}]")
    filters.append(
        f"{''.join(inputs)}amix=inputs={len(inputs)}:duration=first:dropout_transition=2[aout]"
    )
    cmd += ["-filter_complex", ";".join(filters), "-map", "[aout]", "-ar", "44100", "-ac", "1", mixed]
    if subprocess.call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0 and os.path.isfile(mixed):
        os.replace(mixed, out_abs)
    return True
