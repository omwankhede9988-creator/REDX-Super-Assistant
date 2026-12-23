import re
from typing import Any, Dict, List, Optional, Tuple


LEAD_ALIASES = {
    "redx",
    "redex",
    "redix",
    "redux",
    "a1 redx",
    "a1 radix",
    "a1 killu",
    "a1killu",
    "रेडिक्स",
    "रेडक्स",
}

BLOCKED_HEADERS = {
    "सीन", "scene", "दृश्य", "पार्ट", "part", "संवाद", "dialogue",
    "स्क्रिप्ट", "script", "मूड", "sfx", "bgm", "bg", "बैकग्राउंड",
}


def _slug_key(val: str, fallback: str = "npc") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_\u0900-\u097F]+", "_", str(val or "").strip().lower()).strip("_")
    return (cleaned[:32] or fallback)


def is_lead_speaker(speaker: str) -> bool:
    cleaned = re.sub(r"\s+", " ", str(speaker or "").strip().lower())
    if not cleaned:
        return False
    if cleaned in LEAD_ALIASES:
        return True
    return any(
        tok in cleaned
        for tok in ("redx", "redex", "redix", "redux", "a1 killu", "a1killu", "रेडिक्स", "रेडक्स")
    )


def extract_explicit_bg(text: str) -> str:
    m = re.search(
        r"(?:बैकग्राउंड|background|bg)\s*[:=\-]\s*([^\n,|]+)",
        str(text or ""),
        flags=re.IGNORECASE,
    )
    if not m:
        return ""
    return _slug_key(m.group(1), fallback="")


def strip_bg_tag(text: str) -> str:
    cleaned = re.sub(
        r"\s*[\[(]?\s*(?:बैकग्राउंड|background|bg)\s*[:=\-]\s*[^\]\n,|)]+[\])]?\s*",
        " ",
        str(text or ""),
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def parse_line_speaker(line: str) -> Tuple[str, str]:
    ln = str(line or "").strip()
    if not ln:
        return "REDX", ""

    m = re.match(r"^([^\s:：\-–—]{1,24}(?:\s+[^\s:：\-–—]{1,24}){0,2})\s*[:：—–]\s*(.+)$", ln)
    if not m:
        m = re.match(r"^([A-Za-z0-9_\u0900-\u097F]{1,18}(?:\s+[A-Za-z0-9_\u0900-\u097F]{1,18}){0,1})\s*-\s*(.+)$", ln)
    if not m:
        return "REDX", ln

    speaker = re.sub(r"\s+", " ", m.group(1).strip())
    text = m.group(2).strip()
    low_spk = speaker.lower()

    if low_spk in BLOCKED_HEADERS or re.match(r"^(सीन|scene|दृश्य|पार्ट|part)\s*\d+$", low_spk):
        return "REDX", ln
    if not text:
        return "REDX", ln
    return speaker, text


def detect_emotion(text: str) -> str:
    low = str(text or "").lower()
    if "!" in low or any(k in low for k in ("चिल्ला", "चीख", "shout", "खबरदार")):
        return "shout"
    if any(k in low for k in ("रोस्ट", "roast", "ताने", "धज्जियां", "धज्जियाँ")):
        return "roast"
    if any(k in low for k in ("हंस", "हँस", "मज़ाक", "मजाक", "कॉमेडी", "funny", "पंच", "पाद")):
        return "funny"
    if any(k in low for k in ("दर्द", "दुख", "रोना", "आंसू", "टूटा", "sad", "emotional")):
        return "emotional"
    if any(k in low for k in ("फुसफुस", "धीमे", "whisper")):
        return "whisper"
    if any(k in low for k in ("सीरियस", "गंभीर", "serious", "फैसला")):
        return "serious"
    return "neutral"


def detect_location(text: str, current_location: str = "room") -> Tuple[str, str]:
    raw = str(text or "")
    explicit_bg = extract_explicit_bg(raw)
    if explicit_bg:
        return f"custom_{explicit_bg}", explicit_bg

    low = raw.lower()
    if any(k in low for k in ("बचपन", "छोटा था", "फ्लैशबैक", "flashback", "childhood")):
        return "flashback_childhood", ""
    if any(k in low for k in ("स्कूल", "क्लास", "school", "classroom")):
        return "school", ""
    if any(k in low for k in ("खेत", "गाँव", "गांव", "farm", "field", "बोरवेल", "कुआं")):
        return "farm", ""
    if any(k in low for k in ("बाज़ार", "बाजार", "market", "दुकान")):
        return "market", ""
    if any(k in low for k in ("सड़क", "रोड", "घूमने", "street", "रात", "night")):
        return "street_night" if any(n in low for n in ("रात", "night")) else "street", ""
    if any(k in low for k in ("कमरा", "रूम", "room", "घर")):
        return "room", ""
    return current_location or "room", ""


def detect_sfx_triggers(text: str, emotion: str) -> List[str]:
    low = str(text or "").lower()
    sfx: List[str] = []
    if any(k in low for k in ("पाद", "fart", "गैस")):
        sfx.append("fart_funny")
    if any(k in low for k in ("हंस", "हँस", "haha", "lol", "पंच")) or emotion == "funny":
        sfx.append("laugh_funny")
    if emotion in ("roast", "shout"):
        sfx.append("whoosh_punch")
    if emotion == "emotional":
        sfx.append("soft_piano_swell")
    return sfx


def estimate_line_duration(text: str, emotion: str, default_duration_sec: float = 3.0) -> float:
    words = len(re.findall(r"\S+", str(text or "")))
    wps = 3.1 if emotion in ("roast", "funny", "shout") else 2.2 if emotion in ("emotional", "whisper") else 2.6
    estimated = words / max(1.2, wps)
    return round(max(default_duration_sec, min(18.0, estimated + 0.6)), 2)


def plan_script_shots(
    script: str,
    default_duration_sec: float = 3.0,
    audio_durations_sec: Optional[List[float]] = None,
) -> List[Dict[str, Any]]:
    normalized = str(script or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln.strip() for ln in normalized.splitlines() if ln.strip()]
    if not lines:
        lines = ["REDX: कहानी शुरू होती है।"]

    shots: List[Dict[str, Any]] = []
    current_location = "room"
    prev_speaker_was_lead: Optional[bool] = None
    seen_npc_since_lead = False
    lead_streak = 0

    for idx, raw_ln in enumerate(lines, start=1):
        raw_speaker, raw_dialogue = parse_line_speaker(raw_ln)
        dialogue = strip_bg_tag(raw_dialogue) or raw_dialogue

        location, explicit_bg = detect_location(dialogue, current_location=current_location)
        if not explicit_bg and location == current_location:
            location, explicit_bg = detect_location(raw_ln, current_location=current_location)
        current_location = location

        lead = is_lead_speaker(raw_speaker)
        speaker = "REDX" if lead else raw_speaker
        emotion = detect_emotion(dialogue)

        if audio_durations_sec and idx - 1 < len(audio_durations_sec) and audio_durations_sec[idx - 1] > 0:
            duration_sec = round(float(audio_durations_sec[idx - 1]), 2)
        else:
            duration_sec = estimate_line_duration(dialogue, emotion, default_duration_sec=default_duration_sec)

        # Rule: do not repeat REDX name if already speaking continuously;
        # trigger intro name callout on first line or after another character spoke and REDX returned.
        if lead:
            lead_streak += 1
            intro_name_callout = (prev_speaker_was_lead is None) or (prev_speaker_was_lead is False and seen_npc_since_lead)
            seen_npc_since_lead = False
        else:
            lead_streak = 0
            intro_name_callout = prev_speaker_was_lead is not False
            seen_npc_since_lead = True
        prev_speaker_was_lead = lead

        cuts_per_sec = 11 if emotion in ("roast", "funny", "shout") else 8
        total_cuts = max(6, min(48, int(round(duration_sec * cuts_per_sec))))
        cut_dur = round(duration_sec / total_cuts, 3)

        camera_move = (
            "punch_zoom_shake"
            if emotion in ("roast", "funny", "shout")
            else "slow_push_in"
            if emotion in ("emotional", "whisper")
            else "handheld_drift"
        )
        hair_motion = "wild_wind" if emotion in ("shout", "roast") else "soft_breeze"
        lighting_mode = (
            "warm_nostalgia_grain"
            if location == "flashback_childhood"
            else "neon_night_rim"
            if location == "street_night"
            else "dramatic_rim_shadow"
            if emotion in ("roast", "serious", "shout")
            else "storytime_ink_shaded"
        )
        framing = (
            "extreme_closeup_punch"
            if emotion in ("roast", "shout") and idx % 2 == 0
            else "medium_closeup"
            if lead
            else "two_shot_reaction"
        )
        transition = (
            "whip_pan"
            if emotion in ("roast", "funny")
            else "match_zoom"
            if emotion == "emotional"
            else "hard_cut"
        )
        sfx_hint = (
            "footsteps_soil_leaves"
            if location == "farm"
            else "crowd_ambience_light"
            if location == "market"
            else "footsteps_asphalt"
            if location.startswith("street")
            else "footsteps_corridor"
            if location in ("school", "flashback_childhood")
            else "footsteps_room"
        )

        character_key = "redx_lead" if lead else f"npc_{_slug_key(speaker, 'npc')}"
        bg_key = f"bg_{_slug_key(location, 'room')}"
        pose_tag = f"{character_key}_{emotion}"
        sfx_triggers = detect_sfx_triggers(dialogue, emotion)

        shots.append({
            "shot_index": idx,
            "speaker": speaker,
            "character_key": character_key,
            "pose_tag": pose_tag,
            "voice_mode": "REDX_CLONE" if lead else "NPC_NATURAL_AI",
            "voice_locked": lead,
            "lead_streak": lead_streak,
            "intro_name_callout": intro_name_callout,
            "dialogue": dialogue,
            "emotion": emotion,
            "mouth_mode": "expressive_talk",
            "location": location,
            "bg_key": bg_key,
            "explicit_bg": explicit_bg,
            "bg_auto_selected": not bool(explicit_bg),
            "duration_sec": duration_sec,
            "cuts_per_sec": cuts_per_sec,
            "total_cuts": total_cuts,
            "cut_duration_sec": cut_dur,
            "camera_move": camera_move,
            "framing": framing,
            "transition": transition,
            "sfx_hint": sfx_hint,
            "sfx_triggers": sfx_triggers,
            "hair_motion": hair_motion,
            "blink_interval": 9 if emotion != "shout" else 16,
            "line_art_style": "expressive_ink_cel",
            "lighting_mode": lighting_mode,
            "anti_ai_flat": True,
        })
    return shots
