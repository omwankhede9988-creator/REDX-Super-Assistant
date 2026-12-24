import argparse
import asyncio
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import textwrap
import time
from typing import Any, Dict, List, Optional, Tuple

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except Exception:
    Image = None
    ImageDraw = None
    ImageFont = None
    HAS_PIL = False

try:
    from scene_planner import is_lead_speaker, parse_line_speaker, plan_script_shots
    HAS_PLANNER = True
except Exception:
    HAS_PLANNER = False

try:
    from character_rig import draw_character_rig_layer
    HAS_RIG = True
except Exception:
    draw_character_rig_layer = None
    HAS_RIG = False

try:
    from bg_director import collect_background_pool, render_background_frame
    HAS_BG = True
except Exception:
    collect_background_pool = None
    render_background_frame = None
    HAS_BG = False


MAX_SCRIPT_CHARS = 32000
MIN_VALID_MP4_BYTES = 102400
OUTPUT_WIDTH = int(os.environ.get("REDX_OUT_W", "1920") or "1920")
OUTPUT_HEIGHT = int(os.environ.get("REDX_OUT_H", "1080") or "1080")
OUTPUT_FPS = int(os.environ.get("REDX_OUT_FPS", "30") or "30")
MAX_RENDER_FRAMES = int(os.environ.get("REDX_MAX_FRAMES", "1800") or "1800")

TEXT_FIXES: Dict[str, str] = {
    "दलि के अंदर": "दिल के अंदर",
    "साँसे ज़दि": "साँसें ज़िंदा",
    "दन थक जाता": "दिन थक जाता",
    "जस इंसान": "जिस इंसान",
    "बना लय था": "बना लिया था",
    "बल तो": "बिल तो",
    "मलिता": "मिलता",
    "नकिल": "निकल",
    "सरिफ़": "सिर्फ़",
    "जसि": "जिसे",
    "कसी": "किसी",
    "हस्सा": "हिस्सा",
    "लए": "लिए",
}

VOICE_PROFILES: Dict[str, Dict[str, Any]] = {
    "main_lead": {"label": "लीड वॉइस (क्लोन लॉक)", "pitch": 1.00, "rate": 1.00, "gap_ms": 180, "edge": ""},
    "hero_deep": {"label": "गंभीर पुरुष (नेचुरल AI)", "pitch": 0.88, "rate": 0.94, "gap_ms": 240, "edge": "hi-IN-MadhurNeural"},
    "friend_energetic": {"label": "तेज़ व फ़नी (नेचुरल AI)", "pitch": 1.10, "rate": 1.12, "gap_ms": 120, "edge": "en-IN-PrabhatNeural"},
    "girl_sweet": {"label": "कोमल भावुक (नेचुरल AI)", "pitch": 1.14, "rate": 0.97, "gap_ms": 200, "edge": "hi-IN-SwaraNeural"},
    "girl_sharp": {"label": "तीखी बेबाक (नेचुरल AI)", "pitch": 1.12, "rate": 1.08, "gap_ms": 140, "edge": "en-IN-NeerjaNeural"},
    "elder_male": {"label": "बूढ़ा पुरुष (नेचुरल AI)", "pitch": 0.82, "rate": 0.88, "gap_ms": 280, "edge": "hi-IN-MadhurNeural"},
    "elder_female": {"label": "बूढ़ी महिला (नेचुरल AI)", "pitch": 0.98, "rate": 0.90, "gap_ms": 260, "edge": "hi-IN-SwaraNeural"},
    "narrator_calm": {"label": "शांत नैरेटर (नेचुरल AI)", "pitch": 0.96, "rate": 0.95, "gap_ms": 260, "edge": "hi-IN-MadhurNeural"},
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

EXPLICIT_INTRO_RE = re.compile(
    r"(मेरा नाम|मैं\s+\S+\s+(?:हूँ|हूं|बोल रहा)|my name is|\bi am\b)",
    flags=re.IGNORECASE,
)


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
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _update_progress(
    out_dir: str,
    percent: int,
    stage: str,
    detail: str = "",
    run_id: str = "",
    mp4_ready: bool = False,
) -> None:
    pct = max(0, min(100, int(percent)))
    payload = {
        "ok": bool(mp4_ready and pct >= 100),
        "run_id": str(run_id or os.environ.get("GITHUB_RUN_ID") or ""),
        "percent": pct,
        "stage": stage,
        "message": detail or stage,
        "detail": detail or stage,
        "mp4_ready": bool(mp4_ready),
        "updated_at": _now_str(),
    }
    _write_json(os.path.join(out_dir, "progress.json"), payload)
    _write_json(
        os.path.join(out_dir, "worker_notification.json"),
        {
            "title": f"REDX रेंडर {pct}%",
            "body": detail or stage,
            "percent": pct,
            "stage": stage,
            "mp4_ready": bool(mp4_ready),
            "timestamp": int(time.time()),
        },
    )


def _has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def _is_valid_mp4(path: str, min_bytes: int = MIN_VALID_MP4_BYTES) -> bool:
    try:
        if not path or not os.path.isfile(path):
            return False
        if os.path.getsize(path) < min_bytes:
            return False
        with open(path, "rb") as f:
            head = f.read(32)
        return b"ftyp" in head
    except Exception:
        return False


def _resolve_asset(repo_root: str, rel_or_abs: str) -> str:
    p = str(rel_or_abs or "").strip()
    if not p:
        return ""
    if os.path.isabs(p) and os.path.isfile(p):
        return p
    for root in (repo_root, os.getcwd(), os.path.dirname(os.path.abspath(__file__))):
        cand = os.path.join(root, p)
        if os.path.isfile(cand):
            return cand
    return ""


def _resolve_sfx_asset(repo_root: str, sfx_name: str) -> str:
    name = str(sfx_name or "").strip()
    if not name:
        return ""
    for ext in (".wav", ".m4a", ".mp3", ".ogg"):
        found = _resolve_asset(repo_root, os.path.join("assets", "sfx", f"{name}{ext}"))
        if found and os.path.getsize(found) > 0:
            return found
    return ""


def _resolve_character_image(repo_root: str, job: Dict[str, Any]) -> str:
    candidates = [
        job.get("character_image"),
        job.get("character_path"),
        "assets/characters/redx_main.png",
        "assets/characters/redx.png",
        "assets/characters/lead.png",
    ]
    for c in candidates:
        found = _resolve_asset(repo_root, str(c or ""))
        if found:
            return found
    char_dir = os.path.join(repo_root, "assets", "characters")
    if os.path.isdir(char_dir):
        for fn in sorted(os.listdir(char_dir)):
            if fn.lower().endswith((".png", ".webp", ".jpg", ".jpeg")):
                return os.path.join(char_dir, fn)
    return ""


def _resolve_font(repo_root: str) -> str:
    candidates = [
        "assets/hindi.ttf",
        "assets/fonts/NotoSansDevanagari-Regular.ttf",
        "assets/english.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    ]
    for c in candidates:
        found = _resolve_asset(repo_root, c)
        if found:
            return found
    return ""


def _load_font_pair(font_path: str, height: int) -> Tuple[Any, Any, bool]:
    title_sz = max(22, int(height * 0.028))
    body_sz = max(32, int(height * 0.042))
    if HAS_PIL and ImageFont is not None and font_path and os.path.isfile(font_path):
        try:
            ft = ImageFont.truetype(font_path, title_sz)
            fb = ImageFont.truetype(font_path, body_sz)
            return ft, fb, True
        except Exception:
            pass
    if HAS_PIL and ImageFont is not None:
        return ImageFont.load_default(), ImageFont.load_default(), False
    return None, None, False


def _safe_badge_text(speaker: str, is_lead: bool, has_truetype: bool) -> str:
    cleaned = re.sub(r"[^\w\u0900-\u097F\s-]", "", str(speaker or "")).strip()
    if not cleaned:
        return "REDX" if is_lead else "NPC"
    if not has_truetype:
        ascii_only = re.sub(r"[^\x20-\x7E]", "", cleaned).strip()
        return (ascii_only[:18] or ("REDX" if is_lead else "NPC"))
    return cleaned[:18]


def _pick_voice_fallback(repo_root: str) -> str:
    preferred = [
        "assets/voices/lead_fast_funny.m4a",
        "assets/voices/base_calm.m4a",
    ]
    for rel in preferred:
        found = _resolve_asset(repo_root, rel)
        if found and os.path.getsize(found) > 0:
            return found
    vdir = os.path.join(repo_root, "assets", "voices")
    if os.path.isdir(vdir):
        files = [
            os.path.join(vdir, fn)
            for fn in sorted(os.listdir(vdir))
            if fn.lower().endswith((".m4a", ".mp3", ".wav")) and "laugh" not in fn.lower()
        ]
        for fp in files:
            if os.path.isfile(fp) and os.path.getsize(fp) > 0:
                return fp
        for fn in sorted(os.listdir(vdir)):
            fp = os.path.join(vdir, fn)
            if fn.lower().endswith((".m4a", ".mp3", ".wav")) and os.path.isfile(fp) and os.path.getsize(fp) > 0:
                return fp
    return ""


def _synth_npc_edge_tts(text: str, voice_name: str, out_wav: str) -> bool:
    clean_txt = re.sub(r"\s+", " ", str(text or "")).strip()
    if not clean_txt or not voice_name:
        return False
    tmp_mp3 = f"{out_wav}.tmp.mp3"
    try:
        import edge_tts

        async def _run():
            comm = edge_tts.Communicate(clean_txt[:400], voice_name)
            await comm.save(tmp_mp3)

        asyncio.run(_run())
        if not (os.path.isfile(tmp_mp3) and os.path.getsize(tmp_mp3) > 500):
            return False
        if not _has_ffmpeg():
            return False
        res = subprocess.run(
            ["ffmpeg", "-y", "-i", tmp_mp3, "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", out_wav],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90,
        )
        return res.returncode == 0 and os.path.isfile(out_wav) and os.path.getsize(out_wav) > 500
    except Exception:
        return False
    finally:
        try:
            if os.path.isfile(tmp_mp3):
                os.remove(tmp_mp3)
        except Exception:
            pass


def _extract_explicit_bg(text: str) -> str:
    m = re.search(r"(?:बैकग्राउंड|background|bg)\s*[:=\-]\s*([^\n,|]+)", str(text or ""), flags=re.IGNORECASE)
    if not m:
        return ""
    tag = re.sub(r"[^a-zA-Z0-9_\u0900-\u097F]+", "_", m.group(1).strip().lower()).strip("_")
    return tag[:32]


def _strip_bg_tag(text: str) -> str:
    cleaned = re.sub(
        r"\s*[\[(]?\s*(?:बैकग्राउंड|background|bg)\s*[:=\-]\s*[^\]\n,|)]+[\])]?\s*",
        " ",
        str(text or ""),
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def heal_script(raw_text: str) -> Tuple[str, str]:
    src = str(raw_text or "").replace("\r\n", "\n").replace("\r", "\n")
    src = re.sub(r"\[[^\]]*(?:NATURAL_AI|NATURAL_VOICE)[^\]]*\]", "", src, flags=re.IGNORECASE)
    src = re.sub(r"\([^\)]*(?:NATURAL_AI|NATURAL_VOICE)[^\)]*\)", "", src, flags=re.IGNORECASE)
    for bad, good in TEXT_FIXES.items():
        src = src.replace(bad, good)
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


def _fallback_parse_speaker(line: str) -> Tuple[str, str]:
    if HAS_PLANNER:
        return parse_line_speaker(line)
    ln = str(line or "").strip()
    m = re.match(r"^([^\s:\-–—]{1,24}(?:\s+[^\s:\-–—]{1,24}){0,2})\s*[:：\-–—]\s*(.+)$", ln)
    if not m:
        return "REDX", ln
    return m.group(1).strip(), m.group(2).strip()


def _fallback_is_lead(speaker: str) -> bool:
    if HAS_PLANNER:
        return is_lead_speaker(speaker)
    low = str(speaker or "").strip().lower()
    return any(tok in low for tok in ("redx", "redex", "redix", "redux", "रेडिक्स", "रेडक्स"))


def track_turn_name_rule(
    registry: Dict[str, Dict[str, Any]],
    last_speaker_key: str,
    speaker: str,
    dialogue: str,
) -> Tuple[str, str, Dict[str, Any]]:
    clean_name = re.sub(r"\s+", " ", str(speaker or "REDX").strip()) or "REDX"
    key = clean_name.lower()

    entry = registry.get(key)
    if entry is None:
        entry = {
            "name": clean_name,
            "character_created": True,
            "appearances": 0,
            "reentries_after_other": 0,
        }
        registry[key] = entry

    entry["appearances"] = int(entry["appearances"]) + 1
    is_consecutive = (last_speaker_key == key)
    has_explicit_intro = bool(EXPLICIT_INTRO_RE.search(str(dialogue or "")))

    if entry["appearances"] == 1 and not has_explicit_intro:
        mode = "first_time_create_character"
        allow_announce = False
    elif is_consecutive and not has_explicit_intro:
        mode = "consecutive_same_speaker_skip_name"
        allow_announce = False
    elif has_explicit_intro:
        entry["reentries_after_other"] = int(entry["reentries_after_other"]) + 1
        mode = "explicit_intro_or_mention"
        allow_announce = True
    else:
        entry["reentries_after_other"] = int(entry["reentries_after_other"]) + 1
        mode = "returned_after_other_speaker"
        allow_announce = True

    meta = {
        "speaker_key": key,
        "character_created": True,
        "appearances": entry["appearances"],
        "reentries_after_other": entry["reentries_after_other"],
        "is_consecutive_turn": is_consecutive,
        "allow_name_announce": allow_announce,
        "name_rule_mode": mode,
    }
    return key, mode, meta


def detect_location_outfit_sfx(text: str, current_loc: str = "room") -> Tuple[str, str, str, str]:
    explicit_bg = _extract_explicit_bg(text)
    if explicit_bg:
        return f"custom_{explicit_bg}", "custom_lock", "footsteps_room", explicit_bg

    low = str(text or "").lower()
    if any(k in low for k in ("बचपन", "छोटा था", "फ्लैशबैक", "flashback", "childhood")):
        return "flashback_childhood", "childhood_core", "footsteps_corridor", ""
    if any(k in low for k in ("स्कूल", "क्लास", "school", "classroom")):
        return "school", "school_uniform", "footsteps_corridor", ""
    if any(k in low for k in ("खेत", "गाँव", "गांव", "farm", "field", "बोरवेल")):
        return "farm", "farm_wear", "footsteps_soil_leaves", ""
    if any(k in low for k in ("बाज़ार", "बाजार", "market", "दुकान")):
        return "market", "market_wear", "crowd_ambience_light", ""
    if any(k in low for k in ("सड़क", "रोड", "घूमने", "street", "रात", "night")):
        loc = "street_night" if any(n in low for n in ("रात", "night")) else "street"
        return loc, "street_wear", "footsteps_asphalt", ""
    return current_loc or "room", "room_core", "footsteps_room", ""


def detect_mood(text: str) -> str:
    low = str(text or "").lower()
    if "!" in low or any(k in low for k in ("चिल्ला", "चीख", "shout", "खबरदार")):
        return "shout"
    if any(k in low for k in ("रोस्ट", "roast", "ताने", "धज्जियां")):
        return "roast"
    if any(k in low for k in ("हंस", "हँस", "मज़ाक", "मजाक", "कॉमेडी", "funny", "पंच")):
        return "funny"
    if any(k in low for k in ("दर्द", "दुख", "रोना", "आंसू", "टूटा", "sad", "emotional")):
        return "emotional"
    if any(k in low for k in ("फुसफुस", "धीमे", "whisper")):
        return "whisper"
    if any(k in low for k in ("सीरियस", "गंभीर", "serious", "फैसला")):
        return "serious"
    return "neutral"


def pick_npc_voice_key(speaker: str, mood: str) -> str:
    s = str(speaker or "").lower()
    if any(k in s for k in ("दादी", "नानी", "माँ", "मां", "आंटी", "grandma")):
        return "elder_female"
    if any(k in s for k in ("दादा", "नाना", "पापा", "अंकल", "grandpa")):
        return "elder_male"
    if any(k in s for k in ("दीदी", "बहन", "गर्ल", "girl", "मैडम", "miss")):
        return "girl_sharp" if mood in ("roast", "shout") else "girl_sweet"
    if mood in ("funny", "roast"):
        return "friend_energetic"
    if mood in ("serious", "shout"):
        return "hero_deep"
    return "narrator_calm"


def build_voice_plan(voice_key: str, mood: str, ref_path: str, is_lead: bool) -> Dict[str, Any]:
    vk = "main_lead" if is_lead else (voice_key if voice_key in VOICE_PROFILES else "narrator_calm")
    base = VOICE_PROFILES[vk]
    mod = EMOTION_MODS.get(mood, EMOTION_MODS["neutral"])
    return {
        "voice_key": vk,
        "label": base["label"],
        "voice_mode": "REDX_CLONE" if is_lead else "NPC_NATURAL_AI",
        "voice_engine": "user_clone" if is_lead else "natural_non_robotic_ai",
        "voice_locked": bool(is_lead),
        "avoid_robotic_tts": not bool(is_lead),
        "identity_lock": bool(is_lead),
        "voice_ref_path": ref_path if is_lead else "",
        "edge_voice": "" if is_lead else str(base.get("edge") or "hi-IN-MadhurNeural"),
        "mood": mood,
        "pitch": 1.00 if is_lead else round(max(0.75, min(1.25, base["pitch"] * mod["pitch"])), 3),
        "rate": 1.00 if is_lead else round(max(0.75, min(1.30, base["rate"] * mod["rate"])), 3),
        "gap_ms": int(base["gap_ms"] * mod["gap"]),
    }


def _collect_bg_pool(repo_root: str) -> List[str]:
    if HAS_BG and callable(collect_background_pool):
        return collect_background_pool(repo_root)
    return []


def _apply_bg_motion(img: "Image.Image", shot_frame_idx: int, camera_move: str, emotion: str) -> "Image.Image":
    w, h = img.size
    zoom = 1.0
    dx, dy = 0, 0
    if camera_move == "punch_zoom_shake" or emotion in ("roast", "shout"):
        zoom = 1.03 + 0.015 * abs(math.sin(shot_frame_idx * 0.14))
        dx = int(math.sin(shot_frame_idx * 0.7) * 5)
        dy = int(math.cos(shot_frame_idx * 0.9) * 3)
    elif camera_move == "slow_push_in" or emotion == "emotional":
        zoom = 1.01 + 0.025 * ((shot_frame_idx % 90) / 90.0)
    else:
        dx = int(math.sin(shot_frame_idx * 0.07) * 6)
        dy = int(math.cos(shot_frame_idx * 0.06) * 3)

    nw, nh = int(w * zoom), int(h * zoom)
    resized = img.resize((max(w, nw), max(h, nh)), Image.Resampling.BILINEAR)
    left = max(0, min(resized.width - w, (resized.width - w) // 2 + dx))
    top = max(0, min(resized.height - h, (resized.height - h) // 2 + dy))
    return resized.crop((left, top, left + w, top + h))


def _crop_character_framing(ch: "Image.Image", cut_mode: int) -> "Image.Image":
    w, h = ch.size
    if cut_mode == 1:
        return ch.crop((int(w * 0.10), int(h * 0.04), int(w * 0.90), int(h * 0.90)))
    if cut_mode == 2:
        return ch.crop((int(w * 0.20), int(h * 0.02), int(w * 0.80), int(h * 0.62)))
    return ch


def _render_shot_frame(
    out_png: str,
    width: int,
    height: int,
    shot: Dict[str, Any],
    shot_frame_idx: int,
    shot_total_frames: int,
    font_path: str,
    bg_pool: List[str],
    char_path: str = "",
) -> bool:
    if not HAS_PIL:
        return False
    try:
        loc = str(shot.get("location") or "room")
        explicit_bg = str(shot.get("explicit_bg") or "")
        auto_bg = bool(shot.get("auto_bg", True))
        emotion = str(shot.get("emotion") or "neutral")
        camera_move = str(shot.get("camera_move") or "handheld_drift")
        hair_motion = str(shot.get("hair_motion") or "soft_breeze")
        is_lead = shot.get("voice_mode") == "REDX_CLONE"
        dialogue = _strip_bg_tag(str(shot.get("dialogue") or ""))

        font_title, font_body, has_truetype = _load_font_pair(font_path, height)
        speaker = _safe_badge_text(str(shot.get("speaker") or "REDX"), is_lead=is_lead, has_truetype=has_truetype)

        if HAS_BG and callable(render_background_frame):
            try:
                bg_img = render_background_frame(
                    width, height, loc, emotion, shot_frame_idx, camera_move, bg_pool,
                    explicit_bg=explicit_bg, auto_bg=auto_bg,
                )
            except TypeError:
                bg_img = render_background_frame(width, height, loc, emotion, shot_frame_idx, camera_move, bg_pool)
        else:
            bg_img = Image.new("RGBA", (width, height), (12, 14, 22, 255))

        if bg_img is None:
            bg_img = Image.new("RGBA", (width, height), (12, 14, 22, 255))
        bg_img = bg_img.convert("RGBA")
        if bg_img.size != (width, height):
            bg_img = bg_img.resize((width, height), Image.Resampling.BILINEAR)

        img = _apply_bg_motion(bg_img, shot_frame_idx, camera_move, emotion)

        segment_len = max(1, shot_total_frames // 3)
        cut_mode = min(2, shot_frame_idx // segment_len)
        accent = (235, 62, 86, 255) if is_lead else (72, 200, 178, 255)

        panel_draw = ImageDraw.Draw(img, "RGBA")
        panel_x = int(width * (0.22 if cut_mode == 0 else (0.30 if cut_mode == 1 else 0.26)))
        panel_draw.rounded_rectangle(
            [panel_x, int(height * 0.11), width - panel_x, int(height * 0.72)],
            radius=32,
            fill=(accent[0] // 5, accent[1] // 5, accent[2] // 5, 190),
        )

        rig_used = False
        if HAS_RIG and callable(draw_character_rig_layer):
            scale = max(1.0, height / 720.0)
            anchor_x = int(width * (0.50 if cut_mode == 0 else (0.44 if cut_mode == 1 else 0.56)))
            try:
                img = draw_character_rig_layer(
                    img=img, frame_idx=shot_frame_idx, emotion=emotion, hair_motion=hair_motion,
                    is_lead=is_lead, speaker=speaker, anchor=(anchor_x, int(height * 0.56)),
                    scale=scale, character_path=char_path if is_lead else None,
                )
                rig_used = True
            except TypeError:
                img = draw_character_rig_layer(
                    img=img, frame_idx=shot_frame_idx, emotion=emotion, hair_motion=hair_motion,
                    is_lead=is_lead, speaker=speaker, anchor=(anchor_x, int(height * 0.56)), scale=scale,
                )
                rig_used = True

        if not rig_used and char_path and os.path.isfile(char_path):
            try:
                ch = _crop_character_framing(Image.open(char_path).convert("RGBA"), cut_mode)
                breath = 1.0 + 0.012 * math.sin(shot_frame_idx * 0.16)
                target_h = int(height * (0.46 if cut_mode == 0 else (0.52 if cut_mode == 1 else 0.56)) * breath)
                ratio = target_h / max(1, ch.height)
                target_w = max(90, min(int(width * 0.46), int(ch.width * ratio)))
                ch = ch.resize((target_w, target_h), Image.Resampling.LANCZOS)
                anchor_x = int(width * (0.50 if cut_mode == 0 else (0.42 if cut_mode == 1 else 0.58)))
                ground_y = int(height * 0.74)
                cx = anchor_x - target_w // 2
                cy = max(24, ground_y - target_h)
                shadow_draw = ImageDraw.Draw(img, "RGBA")
                shadow_draw.ellipse([anchor_x - target_w // 3, ground_y - 12, anchor_x + target_w // 3, ground_y + 18], fill=(6, 8, 14, 170))
                img.alpha_composite(ch, (cx, cy))
            except Exception:
                pass

        draw = ImageDraw.Draw(img, "RGBA")
        banner_top = int(height * 0.76)
        draw.rounded_rectangle(
            [60, banner_top, width - 60, height - 48],
            radius=24,
            fill=(10, 12, 18, 236),
            outline=accent,
            width=4,
        )
        draw.rounded_rectangle(
            [92, banner_top + 14, 340, banner_top + 60],
            radius=12,
            fill=accent,
        )

        draw.text((112, banner_top + 22), speaker, fill=(255, 255, 255, 255), font=font_title)
        wrapped_lines = textwrap.wrap(dialogue.strip(), width=36)[:3]
        wrapped = "\n".join(wrapped_lines) if wrapped_lines else dialogue[:140]
        draw.text((96, banner_top + 76), wrapped, fill=(248, 250, 252, 255), font=font_body)

        rgb = img.convert("RGB")
        os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
        rgb.save(out_png, "PNG")
        return os.path.isfile(out_png) and os.path.getsize(out_png) > 0
    except Exception:
        return False


def _try_stitch_audio_ffmpeg(
    audio_entries: List[Tuple[str, bool, float, float]],
    out_wav: str,
    target_duration_sec: float = 0.0,
    sfx_clips: Optional[List[str]] = None,
) -> bool:
    valid_entries = [
        (af, is_lead, pitch, rate)
        for (af, is_lead, pitch, rate) in audio_entries
        if af and os.path.isfile(af) and os.path.getsize(af) > 0
    ]
    if not valid_entries or not _has_ffmpeg():
        return False
    norm_dir = f"{out_wav}.norm"
    os.makedirs(norm_dir, exist_ok=True)
    norm_files: List[str] = []
    list_file = f"{out_wav}.concat.txt"
    try:
        for i, (af, is_lead, pitch, rate) in enumerate(valid_entries):
            nf = os.path.join(norm_dir, f"clip_{i:04d}.wav")
            if is_lead:
                af_chain = "volume=1.0"
            else:
                p = max(0.80, min(1.20, float(pitch or 1.05)))
                r = max(0.80, min(1.25, float(rate or 1.00)))
                af_chain = f"asetrate=44100*{p:.3f},aresample=44100,atempo={r:.3f},bass=g=1.5"
            cmd_norm = [
                "ffmpeg", "-y", "-i", af,
                "-af", af_chain,
                "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", nf,
            ]
            r_proc = subprocess.run(cmd_norm, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
            if r_proc.returncode == 0 and os.path.isfile(nf) and os.path.getsize(nf) > 0:
                norm_files.append(nf)
        if not norm_files:
            return False
        with open(list_file, "w", encoding="utf-8") as f:
            for nf in norm_files:
                safe = nf.replace("'", "'\\''")
                f.write(f"file '{safe}'\n")
        cmd = [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", list_file, "-c:a", "pcm_s16le", out_wav,
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
        if res.returncode != 0 or not os.path.isfile(out_wav) or os.path.getsize(out_wav) == 0:
            return False

        if target_duration_sec > 1.0:
            padded = f"{out_wav}.pad.wav"
            cmd_pad = [
                "ffmpeg", "-y", "-stream_loop", "-1", "-i", out_wav,
                "-t", f"{target_duration_sec:.2f}",
                "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", padded,
            ]
            rp = subprocess.run(cmd_pad, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
            if rp.returncode == 0 and os.path.isfile(padded) and os.path.getsize(padded) > 0:
                os.replace(padded, out_wav)

        valid_sfx = [s for s in (sfx_clips or []) if s and os.path.isfile(s) and os.path.getsize(s) > 0]
        if valid_sfx:
            sfx_clip = valid_sfx[0]
            mixed = f"{out_wav}.mix.wav"
            cmd_mix = [
                "ffmpeg", "-y",
                "-i", out_wav,
                "-stream_loop", "-1", "-i", sfx_clip,
                "-filter_complex", "[0:a]volume=1.0[a0];[1:a]volume=0.22[a1];[a0][a1]amix=inputs=2:duration=first:dropout_transition=2",
                "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", mixed,
            ]
            rm = subprocess.run(cmd_mix, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
            if rm.returncode == 0 and os.path.isfile(mixed) and os.path.getsize(mixed) > 0:
                os.replace(mixed, out_wav)
        return True
    except Exception:
        return False
    finally:
        for p in (list_file, f"{out_wav}.pad.wav", f"{out_wav}.mix.wav"):
            try:
                if os.path.isfile(p):
                    os.remove(p)
            except Exception:
                pass
        shutil.rmtree(norm_dir, ignore_errors=True)


def _render_mp4_from_frames(frames_dir: str, out_mp4: str, audio_wav: str, fps: int = OUTPUT_FPS) -> bool:
    if not _has_ffmpeg():
        return False
    pattern = os.path.join(frames_dir, "frame_%04d.png")
    cmd = ["ffmpeg", "-y", "-framerate", str(fps), "-i", pattern]
    if audio_wav and os.path.isfile(audio_wav) and os.path.getsize(audio_wav) > 0:
        cmd += [
            "-i", audio_wav,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-r", str(fps), "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "192k",
            out_mp4,
        ]
    else:
        cmd += [
            "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
            "-shortest",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-r", str(fps), "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "128k",
            out_mp4,
        ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=1200)
        return res.returncode == 0 and _is_valid_mp4(out_mp4)
    except Exception:
        return False


def _render_fallback_mp4(out_mp4: str, audio_wav: str = "", font_path: str = "", duration_sec: float = 15.0) -> bool:
    if not _has_ffmpeg():
        return False
    dur = max(6.0, float(duration_sec or 15.0))
    vf = f"scale={OUTPUT_WIDTH}:{OUTPUT_HEIGHT},format=yuv420p"
    if font_path and os.path.isfile(font_path):
        safe_font = font_path.replace("'", "\\'")
        vf = (
            f"drawtext=fontfile='{safe_font}':text='REDX Animation Ready':"
            f"fontcolor=white:fontsize=64:x=(w-text_w)/2:y=(h-text_h)/2,"
            f"format=yuv420p"
        )
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"color=c=0x0b0e16:s={OUTPUT_WIDTH}x{OUTPUT_HEIGHT}:r=24:d={dur:.2f}",
    ]
    if audio_wav and os.path.isfile(audio_wav) and os.path.getsize(audio_wav) > 0:
        cmd += ["-stream_loop", "-1", "-i", audio_wav, "-t", f"{dur:.2f}"]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{dur:.2f}"]
    cmd += [
        "-vf", vf,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", out_mp4,
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=240)
        return res.returncode == 0 and _is_valid_mp4(out_mp4)
    except Exception:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="REDX GitHub Render Worker")
    parser.add_argument("--job", default="github_animation_job.json")
    parser.add_argument("--out-dir", default="redx_render_output")
    parser.add_argument("--repo-root", default=".")
    args = parser.parse_args()

    repo_root = os.path.abspath(args.repo_root)
    job_path = args.job if os.path.isabs(args.job) else os.path.join(repo_root, args.job)
    out_dir = args.out_dir if os.path.isabs(args.out_dir) else os.path.join(repo_root, args.out_dir)
    frames_dir = os.path.join(out_dir, "frames")
    npc_audio_dir = os.path.join(out_dir, "npc_audio")
    shutil.rmtree(frames_dir, ignore_errors=True)
    os.makedirs(frames_dir, exist_ok=True)
    os.makedirs(npc_audio_dir, exist_ok=True)

    run_id = str(os.environ.get("GITHUB_RUN_ID") or "")
    _update_progress(out_dir, 5, "init", "जॉब लोड हो रहा है", run_id=run_id, mp4_ready=False)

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
    _update_progress(out_dir, 15, "script_clean", "मात्रा और टैग साफ़ हो गए", run_id=run_id, mp4_ready=False)

    default_voice_key = str(job.get("voice_key") or "main_lead")
    if default_voice_key not in VOICE_PROFILES:
        default_voice_key = "main_lead"

    voices_cfg = _read_json(os.path.join(repo_root, "assets", "voices", "voices.json"))
    lead_cfg_samples = {}
    for k in ("lead_character", "lead", "redx"):
        if isinstance(voices_cfg.get(k), dict) and isinstance(voices_cfg[k].get("samples"), dict):
            lead_cfg_samples.update(voices_cfg[k]["samples"])

    voice_refs_in = dict(job.get("voice_refs") or {})
    resolved_refs: Dict[str, Dict[str, Any]] = {}
    for vk in VOICE_PROFILES:
        default_rel = (
            lead_cfg_samples.get("calm")
            or lead_cfg_samples.get("base_calm")
            or os.path.join("assets", "voices", f"{vk}.wav")
        ) if vk == "main_lead" else os.path.join("assets", "voices", f"{vk}.wav")
        configured = str(voice_refs_in.get(vk) or default_rel)
        found = _resolve_asset(repo_root, configured)
        resolved_refs[vk] = {
            "configured": configured,
            "resolved_path": found,
            "exists": bool(found),
        }

    if HAS_PLANNER:
        shots = plan_script_shots(healed_script, default_duration_sec=6.0)
    else:
        shots = []
        current_loc = "room"
        for idx, ln in enumerate(healed_script.splitlines(), start=1):
            spk, dlg = _fallback_parse_speaker(ln)
            loc, _, _, explicit_bg = detect_location_outfit_sfx(dlg, current_loc=current_loc)
            current_loc = loc
            emo = detect_mood(dlg)
            lead = _fallback_is_lead(spk)
            dyn_sec = max(6.0, min(14.0, len(dlg) * 0.08))
            shots.append({
                "shot_index": idx,
                "speaker": spk,
                "voice_mode": "REDX_CLONE" if lead else "NPC_NATURAL_AI",
                "dialogue": _strip_bg_tag(dlg) or dlg,
                "emotion": emo,
                "location": loc,
                "explicit_bg": explicit_bg,
                "auto_bg": not bool(explicit_bg),
                "total_cuts": int(OUTPUT_FPS * dyn_sec),
                "camera_move": "punch_zoom_shake" if emo in ("roast", "shout", "funny") else "handheld_drift",
                "hair_motion": "wild_wind" if emo in ("shout", "roast") else "soft_breeze",
            })

    font_path = _resolve_font(repo_root)
    char_path = _resolve_character_image(repo_root, job)
    bg_pool = _collect_bg_pool(repo_root)

    job_audio_clips: List[str] = []
    for raw_clip in list(job.get("audio_clips") or []):
        found_c = _resolve_asset(repo_root, str(raw_clip or ""))
        if found_c:
            job_audio_clips.append(found_c)

    allow_legacy_audio = bool(job.get("allow_legacy_audio", False))

    frame_counter = 0
    found_audio_entries: List[Tuple[str, bool, float, float]] = [
        (clip, True, 1.0, 1.0) for clip in job_audio_clips
    ]
    found_sfx_clips: List[str] = []
    rendered_parts: List[Dict[str, Any]] = []
    explicit_names: List[str] = []
    character_registry: Dict[str, Dict[str, Any]] = {}
    last_speaker_key = ""
    total_shots = max(1, len(shots))
    current_loc = "room"

    for s_idx, sh in enumerate(shots, start=1):
        spk = str(sh.get("speaker") or "REDX")
        if spk not in explicit_names:
            explicit_names.append(spk)
        is_lead = sh.get("voice_mode") == "REDX_CLONE"
        raw_dlg = str(sh.get("dialogue") or "")
        loc, outfit, sfx_name, explicit_bg = detect_location_outfit_sfx(raw_dlg, current_loc=current_loc)
        loc = str(sh.get("location") or loc)
        current_loc = loc
        sh["location"] = loc
        sh["explicit_bg"] = str(sh.get("explicit_bg") or explicit_bg)
        sh.setdefault("auto_bg", not bool(sh["explicit_bg"]))

        last_speaker_key, _, name_rule = track_turn_name_rule(
            registry=character_registry,
            last_speaker_key=last_speaker_key,
            speaker=spk,
            dialogue=raw_dlg,
        )

        emo = str(sh.get("emotion") or "neutral")
        ref_path = resolved_refs.get("main_lead", {}).get("resolved_path", "") if is_lead else ""
        npc_key = pick_npc_voice_key(spk, emo)
        voice_plan = build_voice_plan(default_voice_key if is_lead else npc_key, emo, ref_path, is_lead=is_lead)
        voice_plan["allow_name_announce"] = name_rule["allow_name_announce"]
        voice_plan["name_rule_mode"] = name_rule["name_rule_mode"]

        sfx_path = _resolve_sfx_asset(repo_root, sfx_name)
        if sfx_path and sfx_path not in found_sfx_clips:
            found_sfx_clips.append(sfx_path)

        idx = int(sh.get("shot_index") or s_idx)
        scene_audio = ""
        if s_idx - 1 < len(scenes_in):
            scene_audio = _resolve_asset(repo_root, str(scenes_in[s_idx - 1].get("audio_path") or ""))
        if scene_audio:
            found_audio_entries.append((scene_audio, is_lead, float(voice_plan["pitch"]), float(voice_plan["rate"])))
        else:
            cand_rel_list = [os.path.join("assets", "voices", f"part_{idx}_{script_hash}.wav")]
            if allow_legacy_audio:
                cand_rel_list.append(os.path.join("assets", "voices", f"part_{idx}.wav"))
            picked_audio = ""
            for cand_rel in cand_rel_list:
                cand_audio = _resolve_asset(repo_root, cand_rel)
                if cand_audio:
                    picked_audio = cand_audio
                    break
            if picked_audio:
                found_audio_entries.append((picked_audio, is_lead, float(voice_plan["pitch"]), float(voice_plan["rate"])))
            elif not is_lead:
                npc_wav = os.path.join(npc_audio_dir, f"npc_{idx:03d}.wav")
                if _synth_npc_edge_tts(_strip_bg_tag(raw_dlg) or raw_dlg, str(voice_plan.get("edge_voice") or ""), npc_wav):
                    found_audio_entries.append((npc_wav, False, 1.0, float(voice_plan["rate"])))

        raw_cuts = int(sh.get("total_cuts") or (OUTPUT_FPS * 6))
        per_shot_cap = max(OUTPUT_FPS * 4, MAX_RENDER_FRAMES // total_shots)
        cuts = min(max(raw_cuts, OUTPUT_FPS * 4), per_shot_cap)
        part_frames = 0
        for sf_idx in range(cuts):
            if frame_counter >= MAX_RENDER_FRAMES:
                break
            frame_counter += 1
            f_path = os.path.join(frames_dir, f"frame_{frame_counter:04d}.png")
            if _render_shot_frame(
                f_path, OUTPUT_WIDTH, OUTPUT_HEIGHT, sh,
                sf_idx, cuts, font_path, bg_pool, char_path=char_path,
            ):
                part_frames += 1

        pct = 15 + int((s_idx / total_shots) * 65)
        _update_progress(out_dir, pct, "rendering_frames", f"शॉट {s_idx}/{total_shots} तैयार", run_id=run_id, mp4_ready=False)

        rendered_parts.append({
            "part": idx,
            "total_parts": len(shots),
            "continuity_hash": script_hash,
            "speaker": spk,
            "name_rule": name_rule,
            "location": loc,
            "explicit_bg": sh["explicit_bg"],
            "outfit": outfit,
            "sfx": sfx_name,
            "sfx_found": bool(sfx_path),
            "frames_generated": part_frames,
            "camera_move": sh.get("camera_move"),
            "hair_motion": sh.get("hair_motion"),
            "voice_plan": voice_plan,
            "healed_preview": (_strip_bg_tag(raw_dlg) or raw_dlg)[:280],
        })

    if not found_audio_entries:
        fb_voice = _pick_voice_fallback(repo_root)
        if fb_voice:
            found_audio_entries.append((fb_voice, True, 1.0, 1.0))

    target_dur = max(12.0, frame_counter / float(max(1, OUTPUT_FPS)))
    _update_progress(out_dir, 85, "stitching_audio", "आवाज़ जोड़ रहे हैं", run_id=run_id, mp4_ready=False)
    stitched_wav = os.path.join(out_dir, f"redx_audio_{script_hash}.wav")
    audio_stitched = _try_stitch_audio_ffmpeg(
        found_audio_entries, stitched_wav, target_duration_sec=target_dur, sfx_clips=found_sfx_clips
    )

    _update_progress(out_dir, 92, "encoding_mp4", "वीडियो एनकोड हो रहा है", run_id=run_id, mp4_ready=False)
    final_mp4 = os.path.join(out_dir, "redx_final.mp4")
    video_rendered = False
    if frame_counter > 0:
        video_rendered = _render_mp4_from_frames(frames_dir, final_mp4, stitched_wav if audio_stitched else "", fps=OUTPUT_FPS)
    if not video_rendered:
        video_rendered = _render_fallback_mp4(final_mp4, stitched_wav if audio_stitched else "", font_path=font_path, duration_sec=target_dur)

    summary_txt = os.path.join(out_dir, f"redx_render_{script_hash}.txt")
    with open(summary_txt, "w", encoding="utf-8") as f:
        f.write(
            f"REDX RENDER | hash={script_hash} | parts={len(rendered_parts)} | "
            f"frames={frame_counter} | video={video_rendered} | stitched_wav={audio_stitched}\n"
        )
        for rp in rendered_parts:
            vp = rp["voice_plan"]
            nr = rp["name_rule"]
            f.write(
                f"- Shot {rp['part']}/{rp['total_parts']} [{rp['speaker']}/{vp['voice_mode']}] "
                f"[rule={nr['name_rule_mode']}/announce={nr['allow_name_announce']}] "
                f"[{rp['location']}/{rp['hair_motion']}/{rp['camera_move']}] frames={rp['frames_generated']} | {rp['healed_preview']}\n"
            )

    manifest = {
        "ok": bool(video_rendered),
        "project": str(job.get("project") or "A1 Redix"),
        "resolution": f"{OUTPUT_WIDTH}x{OUTPUT_HEIGHT}",
        "fps": OUTPUT_FPS,
        "release_tag": "redx-latest",
        "final_video_asset": "redx_final.mp4",
        "script_hash": script_hash,
        "healed_script": healed_script,
        "explicit_names": explicit_names,
        "character_registry": character_registry,
        "character_resolved_path": char_path,
        "character_found": bool(char_path),
        "voice_refs": resolved_refs,
        "modules": {"planner": HAS_PLANNER, "rig": HAS_RIG, "bg_director": HAS_BG, "pil": HAS_PIL},
        "parts_count": len(rendered_parts),
        "frames_count": frame_counter,
        "ffmpeg_available": _has_ffmpeg(),
        "audio_clips_used": [e[0] for e in found_audio_entries],
        "sfx_clips_used": found_sfx_clips,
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
            "title": "A1 Redix रेंडर तैयार" if video_rendered else "A1 Redix रेंडर अधूरा",
            "body": f"{len(rendered_parts)} शॉट्स, {frame_counter} फ़्रेम्स (video={video_rendered})",
            "percent": 100 if video_rendered else 0,
            "stage": "done" if video_rendered else "error",
            "mp4_ready": bool(video_rendered),
            "manifest_path": manifest_path,
            "output_video": final_mp4 if video_rendered else "",
            "output_file": summary_txt,
            "stitched_audio_path": stitched_wav if audio_stitched else "",
            "timestamp": int(time.time()),
        },
    )
    _update_progress(
        out_dir,
        100 if video_rendered else 0,
        "done" if video_rendered else "error",
        "वीडियो तैयार — गैलरी में सेव करने के लिए उपलब्ध" if video_rendered else "MP4 रेंडर पूरा नहीं हो सका",
        run_id=run_id,
        mp4_ready=bool(video_rendered),
    )

    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as gh_out:
            gh_out.write(f"manifest_path={manifest_path}\n")
            gh_out.write(f"output_video={final_mp4 if video_rendered else ''}\n")
            gh_out.write(f"output_file={summary_txt}\n")
            gh_out.write(f"notification_path={notif_path}\n")
            gh_out.write(f"audio_stitched={'true' if audio_stitched else 'false'}\n")
            gh_out.write(f"video_rendered={'true' if video_rendered else 'false'}\n")

    print(
        f"REDX_WORKER_OK hash={script_hash} parts={len(rendered_parts)} "
        f"frames={frame_counter} video={video_rendered} mods={HAS_PLANNER}/{HAS_RIG}/{HAS_BG}"
    )
    return 0 if video_rendered else 1


if __name__ == "__main__":
    raise SystemExit(main())
