import re
from typing import Dict, List, Tuple

LEAD_TOKENS = ("redx", "redex", "redix", "redux", "रेडिक्स", "रेडक्स")
EXPLICIT_INTRO_RE = re.compile(
    r"(मेरा नाम|मैं\s+\S+\s+(?:हूँ|हूं|बोल रहा)|my name is|\bi am\b)",
    flags=re.IGNORECASE,
)
SPEAKER_PREFIX_RE = re.compile(
    r"^([^\s:\-–—]{1,24}(?:\s+[^\s:\-–—]{1,24}){0,2})\s*[:：\-–—]\s*(.+)$"
)
BG_TAG_RE = re.compile(
    r"(?:बैकग्राउंड|background|bg)\s*[:=\-]\s*([^\n,|]+)",
    flags=re.IGNORECASE,
)


def is_lead_speaker(speaker: str) -> bool:
    low = re.sub(r"\s+", " ", str(speaker or "").strip().lower())
    return any(tok in low for tok in LEAD_TOKENS)


def parse_line_speaker(line: str) -> Tuple[str, str]:
    ln = str(line or "").strip()
    m = SPEAKER_PREFIX_RE.match(ln)
    if not m:
        return "रेडिक्स", ln
    cand = m.group(1).strip()
    if cand.lower() in ("सीन", "scene", "पार्ट", "part", "bg", "बैकग्राउंड"):
        return "रेडिक्स", ln
    return ("रेडिक्स" if is_lead_speaker(cand) else cand), m.group(2).strip()


def detect_emotion_and_sfx(text: str) -> Tuple[str, str]:
    low = str(text or "").lower()
    if any(k in low for k in ("पाद", "fart", "पूं", "गैस")):
        return "funny", "sfx_fart_comic"
    if any(k in low for k in ("हंस", "हँस", "मज़ाक", "मजाक", "कॉमेडी", "funny", "पंच")):
        return "funny", "sfx_laugh_comic"
    if any(k in low for k in ("रोस्ट", "roast", "ताने", "धज्जियां")):
        return "roast", "sfx_boom_hit"
    if "!" in low or any(k in low for k in ("चिल्ला", "चीख", "shout", "खबरदार")):
        return "shout", "sfx_impact_sharp"
    if any(k in low for k in ("दर्द", "दुख", "रोना", "आंसू", "टूटा", "sad", "emotional")):
        return "emotional", "bgm_emotional_pad"
    if any(k in low for k in ("फुसफुस", "धीमे", "whisper")):
        return "whisper", "sfx_room_soft"
    return "neutral", "bgm_soft_pulse"


def detect_location(text: str, current_loc: str = "room") -> Tuple[str, str]:
    m = BG_TAG_RE.search(str(text or ""))
    if m:
        tag = re.sub(r"[^a-zA-Z0-9_\u0900-\u097F]+", "_", m.group(1).strip().lower()).strip("_")[:32]
        if tag:
            return f"custom_{tag}", tag
    low = str(text or "").lower()
    if any(k in low for k in ("बचपन", "छोटा था", "फ्लैशबैक", "flashback", "childhood")):
        return "flashback_childhood", ""
    if any(k in low for k in ("स्कूल", "क्लास", "school", "classroom")):
        return "school", ""
    if any(k in low for k in ("खेत", "गाँव", "गांव", "farm", "field")):
        return "farm", ""
    if any(k in low for k in ("सड़क", "रोड", "street")):
        return "street_night" if any(n in low for n in ("रात", "night")) else "street", ""
    if any(k in low for k in ("रात", "night")):
        return "street_night", ""
    return current_loc or "room", ""


def plan_script_shots(script_text: str, default_duration_sec: float = 5.0, fps: int = 24) -> List[Dict]:
    fps = max(12, min(60, int(fps or 24)))
    raw_lines = [ln.strip() for ln in str(script_text or "").splitlines() if ln.strip()]
    if not raw_lines:
        raw_lines = ["रेडिक्स: आज कहानी शुरू होती है।", "राहुल: क्या सच में ऐसा हुआ?"]

    shots: List[Dict] = []
    current_loc = "room"
    last_speaker_key = ""
    counts: Dict[str, int] = {}

    for idx, ln in enumerate(raw_lines, start=1):
        spk, dlg = parse_line_speaker(ln)
        key = re.sub(r"\s+", " ", spk.lower()).strip() or "redx"
        counts[key] = counts.get(key, 0) + 1
        is_consec = last_speaker_key == key
        explicit_intro = bool(EXPLICIT_INTRO_RE.search(dlg))

        if counts[key] == 1 and not explicit_intro:
            name_mode, allow_announce = "first_time_create_character", False
        elif is_consec and not explicit_intro:
            name_mode, allow_announce = "consecutive_same_speaker_skip_name", False
        elif explicit_intro:
            name_mode, allow_announce = "explicit_intro_or_mention", True
        else:
            name_mode, allow_announce = "returned_after_other_speaker", True

        last_speaker_key = key
        loc, explicit_bg = detect_location(dlg, current_loc=current_loc)
        current_loc = loc
        emo, sfx = detect_emotion_and_sfx(dlg)
        lead = is_lead_speaker(spk)
        dur = max(3.5, min(10.0, len(dlg) * 0.085 if dlg else float(default_duration_sec)))

        shots.append({
            "shot_index": idx,
            "speaker": "रेडिक्स" if lead else spk,
            "render_mode": "animation_only",
            "character_locked": True,
            "character_key": "main_lead" if lead else f"char_{key}",
            "dialogue": dlg,
            "emotion": emo,
            "sfx": sfx,
            "location": loc,
            "explicit_bg": explicit_bg,
            "auto_bg": not bool(explicit_bg),
            "duration_sec": round(dur, 2),
            "total_cuts": int(fps * dur),
            "camera_move": (
                "punch_zoom_shake"
                if emo in ("roast", "shout", "funny")
                else ("slow_push_in" if emo == "emotional" else "handheld_drift")
            ),
            "hair_motion": "wild_wind" if emo in ("shout", "roast") else "soft_breeze",
            "name_rule_mode": name_mode,
            "allow_name_announce": allow_announce,
        })
    return shots
