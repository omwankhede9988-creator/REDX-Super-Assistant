import re
from typing import Any, Dict, List


LEAD_ALIASES = {
    "redx",
    "redex",
    "redix",
    "redux",
    "a1 redx",
    "a1 radix",
    "a1 killu",
    "रेडिक्स",
    "रेडक्स",
}


def is_lead_speaker(speaker: str) -> bool:
    cleaned = re.sub(r"\s+", " ", str(speaker or "").strip().lower())
    if not cleaned:
        return False
    if cleaned in LEAD_ALIASES:
        return True
    return any(tok in cleaned for tok in ("redx", "redex", "redix", "redux", "रेडिक्स", "रेडक्स"))


def parse_line_speaker(line: str) -> tuple[str, str]:
    ln = str(line or "").strip()
    m = re.match(r"^([^\s:\-–—]{1,24}(?:\s+[^\s:\-–—]{1,24}){0,2})\s*[:：\-–—]\s*(.+)$", ln)
    if not m:
        return "REDX", ln
    speaker = m.group(1).strip()
    text = m.group(2).strip()
    blocked = ("सीन", "scene", "दृश्य", "पार्ट", "part", "संवाद", "dialogue", "स्क्रिप्ट", "script", "मूड", "sfx", "bgm")
    if speaker.lower() in blocked or re.match(r"^(सीन|scene|दृश्य|पार्ट|part)\s*\d+$", speaker.lower()):
        return "REDX", ln
    return speaker, text


def detect_emotion(text: str) -> str:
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


def detect_location(text: str) -> str:
    low = str(text or "").lower()
    if any(k in low for k in ("बचपन", "छोटा था", "फ्लैशबैक", "flashback", "childhood")):
        return "flashback_childhood"
    if any(k in low for k in ("स्कूल", "क्लास", "school", "classroom")):
        return "school"
    if any(k in low for k in ("खेत", "गाँव", "गांव", "farm", "field")):
        return "farm"
    if any(k in low for k in ("बाज़ार", "बाजार", "market", "दुकान")):
        return "market"
    if any(k in low for k in ("सड़क", "रोड", "घूमने", "street")):
        return "street"
    return "room"


def plan_script_shots(script: str, default_duration_sec: float = 3.0) -> List[Dict[str, Any]]:
    lines = [ln.strip() for ln in str(script or "").splitlines() if ln.strip()]
    if not lines:
        lines = ["REDX: कहानी शुरू होती है।"]

    shots: List[Dict[str, Any]] = []
    for idx, raw_ln in enumerate(lines, start=1):
        speaker, dialogue = parse_line_speaker(raw_ln)
        lead = is_lead_speaker(speaker)
        emotion = detect_emotion(dialogue)
        location = detect_location(dialogue)

        cuts_per_sec = 11 if emotion in ("roast", "funny", "shout") else 8
        total_cuts = max(6, min(36, int(round(default_duration_sec * cuts_per_sec))))
        cut_dur = round(default_duration_sec / total_cuts, 3)

        camera_move = (
            "punch_zoom_shake"
            if emotion in ("roast", "funny", "shout")
            else "slow_push_in"
            if emotion in ("emotional", "whisper")
            else "handheld_drift"
        )
        hair_motion = "wild_wind" if emotion in ("shout", "roast") else "soft_breeze"

        shots.append({
            "shot_index": idx,
            "speaker": speaker,
            "voice_mode": "REDX_CLONE" if lead else "NPC_NATURAL_AI",
            "dialogue": dialogue,
            "emotion": emotion,
            "location": location,
            "duration_sec": default_duration_sec,
            "cuts_per_sec": cuts_per_sec,
            "total_cuts": total_cuts,
            "cut_duration_sec": cut_dur,
            "camera_move": camera_move,
            "hair_motion": hair_motion,
            "blink_interval": 9 if emotion != "shout" else 16,
        })
    return shots
