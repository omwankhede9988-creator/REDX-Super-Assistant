import asyncio
import hashlib
import os
import subprocess
from typing import Dict, List, Optional


NPC_VOICES = [
    "hi-IN-MadhurNeural",
    "hi-IN-SwaraNeural",
    "en-IN-PrabhatNeural",
    "en-IN-NeerjaNeural",
]


def pick_npc_voice(speaker: str, emotion: str = "neutral") -> str:
    low = (speaker or "").lower()
    if any(k in low for k in ("दीदी", "बहन", "माँ", "मां", "दादी", "girl", "miss")):
        return "hi-IN-SwaraNeural" if emotion != "roast" else "en-IN-NeerjaNeural"
    h = int(hashlib.md5(low.encode("utf-8")).hexdigest(), 16)
    return NPC_VOICES[h % len(NPC_VOICES)]


def probe_duration(path: str) -> float:
    try:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", path,
            ],
            text=True,
            timeout=20,
        ).strip()
        val = float(out)
        return val if val > 0.4 else 3.5
    except Exception:
        return 3.5


async def _edge_save(text: str, voice: str, out_mp3: str) -> None:
    import edge_tts
    await edge_tts.Communicate(text[:450], voice).save(out_mp3)


def synth_line_audio(
    text: str,
    speaker: str,
    is_lead: bool,
    emotion: str,
    lead_sample: str,
    out_wav: str,
) -> float:
    os.makedirs(os.path.dirname(os.path.abspath(out_wav)), exist_ok=True)
    if is_lead and lead_sample and os.path.isfile(lead_sample) and os.path.getsize(lead_sample) > 500:
        dur = max(2.8, min(7.5, probe_duration(lead_sample)))
        af = "loudnorm=I=-16:TP=-1.5:LRA=11"
        rc = subprocess.call(
            [
                "ffmpeg", "-y", "-stream_loop", "-1", "-i", lead_sample,
                "-t", f"{dur:.2f}", "-af", af, "-ar", "44100", "-ac", "1", out_wav,
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        if rc == 0 and os.path.isfile(out_wav) and os.path.getsize(out_wav) > 500:
            return dur

    tmp_mp3 = f"{out_wav}.tmp.mp3"
    voice = pick_npc_voice(speaker, emotion)
    try:
        asyncio.run(_edge_save(text, voice, tmp_mp3))
        if os.path.isfile(tmp_mp3) and os.path.getsize(tmp_mp3) > 500:
            rate_filter = "atempo=1.10" if emotion in ("funny", "roast") else ("atempo=0.90" if emotion == "emotional" else "anull")
            rc = subprocess.call(
                ["ffmpeg", "-y", "-i", tmp_mp3, "-af", rate_filter, "-ar", "44100", "-ac", "1", out_wav],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            if rc == 0 and os.path.isfile(out_wav) and os.path.getsize(out_wav) > 500:
                return max(2.2, min(10.0, probe_duration(out_wav)))
    except Exception:
        pass
    finally:
        try:
            if os.path.isfile(tmp_mp3):
                os.remove(tmp_mp3)
        except Exception:
            pass

    dur = 3.5
    if lead_sample and os.path.isfile(lead_sample):
        pitch = 1.0 if is_lead else 1.22
        subprocess.call(
            [
                "ffmpeg", "-y", "-stream_loop", "-1", "-i", lead_sample,
                "-t", f"{dur:.2f}", "-af", f"asetrate=44100*{pitch},aresample=44100",
                "-ar", "44100", "-ac", "1", out_wav,
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    else:
        subprocess.call(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{dur:.2f}", out_wav],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    return dur


def concat_and_mix_audio(
    clip_wavs: List[str],
    out_wav: str,
    bgm_path: Optional[str] = None,
    sfx_clips: Optional[List[str]] = None,
) -> bool:
    valid = [c for c in clip_wavs if c and os.path.isfile(c) and os.path.getsize(c) > 0]
    if not valid:
        return False
    list_file = f"{out_wav}.list.txt"
    with open(list_file, "w", encoding="utf-8") as f:
        for c in valid:
            f.write(f"file '{os.path.abspath(c)}'\n")
    rc = subprocess.call(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_file, "-c:a", "pcm_s16le", out_wav],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        os.remove(list_file)
    except Exception:
        pass
    if rc != 0 or not os.path.isfile(out_wav):
        return False

    extras = []
    if bgm_path and os.path.isfile(bgm_path):
        extras.append((bgm_path, 0.14))
    for s in (sfx_clips or []):
        if s and os.path.isfile(s):
            extras.append((s, 0.25))
            break

    if not extras:
        return True

    mixed = f"{out_wav}.mix.wav"
    cmd = ["ffmpeg", "-y", "-i", out_wav]
    filters = ["[0:a]volume=1.0[a0]"]
    inputs = ["[a0]"]
    for i, (ep, vol) in enumerate(extras, start=1):
        cmd += ["-stream_loop", "-1", "-i", ep]
        filters.append(f"[{i}:a]volume={vol}[a{i}]")
        inputs.append(f"[a{i}]")
    filters.append(f"{''.join(inputs)}amix=inputs={len(inputs)}:duration=first:dropout_transition=2[aout]")
    cmd += ["-filter_complex", ";".join(filters), "-map", "[aout]", "-ar", "44100", "-ac", "1", mixed]
    rm = subprocess.call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if rm == 0 and os.path.isfile(mixed) and os.path.getsize(mixed) > 0:
        os.replace(mixed, out_wav)
    return True
