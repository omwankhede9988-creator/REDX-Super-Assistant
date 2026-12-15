from dataclasses import dataclass, field, asdict
import hashlib
import os
import re
from typing import Dict, List


@dataclass
class MainCharacterLock:
    name: str = "मुख्य पात्र"
    photo_path: str = ""
    voice: str = "लॉक (हमेशा एक जैसी)"
    face: str = "लॉक (हमेशा एक जैसा)"
    look: str = "लॉक (हमेशा एक जैसा)"
    hair: str = "लॉक (हमेशा एक जैसा)"
    outfit: str = "लॉक (हमेशा एक जैसा)"


@dataclass
class SceneItem:
    scene_no: int
    start_ms: int
    duration_ms: int
    end_ms: int
    timecode: str
    mood: str
    speaker_mode: str
    speakers: List[str]
    reaction: str
    bgm_reaction: str
    line: str
    character_lock: Dict[str, str] = field(default_factory=dict)


class RedxBrain:
    def __init__(self, wpm: float = 132.0):
        self.wpm = max(80.0, float(wpm))
        self.character = MainCharacterLock()
        self.step = 0
        self.last_msg = ""

    @staticmethod
    def _tc(ms: int) -> str:
        s, rem = divmod(max(0, int(ms)), 1000)
        h, r = divmod(s, 3600)
        m, sec = divmod(r, 60)
        return f"{h:02d}:{m:02d}:{sec:02d},{rem:03d}"

    def _pick(self, items: List[str], key: str) -> str:
        if not items:
            return "आगे का सीन बताओ।"
        idx = int(hashlib.md5(f"{self.step}:{key}".encode("utf-8")).hexdigest(), 16) % len(items)
        out = items[idx]
        if out == self.last_msg and len(items) > 1:
            out = items[(idx + 1) % len(items)]
        self.last_msg = out
        return out

    def lock_photo(self, path: str) -> str:
        try:
            self.step += 1
            clean = str(path or "").strip()
            self.character.photo_path = clean
            name = os.path.basename(clean) if clean else "फोटो"
            return f"{name} लॉक हो गई। चेहरा, बाल, कपड़े, हुलिया और आवाज़ अब नहीं बदलेंगे। अगली स्क्रिप्ट या सीन लिखो।"
        except Exception:
            return "फोटो लॉक हो गई है। अब स्क्रिप्ट या सीन की लाइन लिखो।"

    def reply(self, text: str) -> str:
        try:
            self.step += 1
            raw = re.sub(r"\s+", " ", str(text or "").strip())
            if not raw:
                return self._pick(
                    [
                        "सीन की लाइन लिखो, आगे का मोड़ निकालता हूँ।",
                        "स्क्रिप्ट डालो—पात्रों की टाइमिंग और रिएक्शन तय करते हैं।",
                    ],
                    "empty",
                )

            words = [w for w in re.findall(r"[\w\u0900-\u097F]+", raw) if len(w) > 1]
            focus = " ".join(words[-3:]) if words else raw[:20]
            low = raw.lower()

            if any(k in low for k in ["मुक्का", "चपटा", "मज़ाक", "मजाक", "कॉमेडी", "हंसी", "पंच"]):
                return self._pick(
                    [
                        f"\"{focus}\" पर पंच सीधा मारें या हल्का रुककर पलटाव के साथ?",
                        f"\"{focus}\" के रिएक्शन को किस मोड़ पर घुमाएँ—तुरंत पलटवार या चौंकाने वाला भाव?",
                    ],
                    raw,
                )

            if any(k in low for k in ["दुख", "दर्द", "उदास", "इमोशन", "रोना", "सैड"]):
                return self._pick(
                    [
                        f"\"{focus}\" के भाव को धीमा रखें या बीच में कोई मोड़ डालें?",
                        f"\"{focus}\" में बीजीएम और रिएक्शन को किस अंदाज़ में साधना है?",
                    ],
                    raw,
                )

            if len(raw.split()) >= 12:
                plan = self.build_scenes(raw)
                if plan.get("ok"):
                    return (
                        f"{plan['total_scenes']} सीन (~{plan['minutes']} मिनट) तैयार हैं। "
                        f"कैरेक्टर लॉक है, बोलने का क्रम और बीजीएम-रिएक्शन तय हैं। किस सीन में बदलाव करना है?"
                    )

            return self._pick(
                [
                    f"\"{focus}\" से आगे का सीन किस तरफ़ ले चलें?",
                    f"\"{focus}\" पर अगला एक्शन या मोड़ क्या रखना है?",
                ],
                raw,
            )
        except Exception:
            return "सीन नोट कर लिया है। अगला संवाद या मोड़ बताओ।"

    def build_scenes(self, script_text: str) -> Dict[str, object]:
        try:
            clean = re.sub(r"\s+", " ", str(script_text or "").strip())
            if not clean:
                return {"ok": False, "scenes": []}

            parts = [p.strip() for p in re.split(r"(?<=[।.!?])\s+", clean) if p.strip()] or [clean]
            lock_data = asdict(self.character)
            scenes: List[SceneItem] = []
            cur = 0

            for idx, line in enumerate(parts, start=1):
                low = line.lower()
                if any(k in low for k in ["सब एक साथ", "सभी एक साथ", "chorus"]):
                    mode = "group_chorus"
                    speakers = [self.character.name, "बाकी पात्र (एक साथ)"]
                elif any(k in low for k in ["दूसरे", "सामने वाला", "साथी", "भीड़"]):
                    mode = "multi"
                    speakers = [self.character.name, "अन्य पात्र"]
                else:
                    mode = "solo"
                    speakers = [self.character.name]

                if any(k in low for k in ["दुख", "दर्द", "उदास", "रोना"]):
                    mood = "इमोशनल"
                    reacts = ["sad_drop", "sad_turn", "sad_pause"]
                    bgm_act = "सैड बीजीएम के साथ भावुक रिएक्शन"
                elif any(k in low for k in ["मज़ाक", "मजाक", "हंसी", "कॉमेडी", "पंच", "मुक्का", "चपटा"]):
                    mood = "कॉमेडी/इम्पैक्ट"
                    reacts = ["punch_hit", "flip_move", "double_take"]
                    bgm_act = "बीजीएम/पंच के साथ तेज़ रिएक्शन व हरकत"
                else:
                    mood = "सीन"
                    reacts = ["beat_1", "beat_2", "beat_3"]
                    bgm_act = "बीजीएम/माहौल के साथ जीवंत रिएक्शन"

                dur = max(3200, int(round((max(1, len(line.split())) / self.wpm) * 60_000)))
                end = cur + dur
                scenes.append(
                    SceneItem(
                        scene_no=idx,
                        start_ms=cur,
                        duration_ms=dur,
                        end_ms=end,
                        timecode=f"{self._tc(cur)} --> {self._tc(end)}",
                        mood=mood,
                        speaker_mode=mode,
                        speakers=speakers,
                        reaction=reacts[(idx + self.step) % len(reacts)],
                        bgm_reaction=bgm_act,
                        line=line,
                        character_lock=dict(lock_data),
                    )
                )
                cur = end

            return {
                "ok": True,
                "total_scenes": len(scenes),
                "duration_ms": cur,
                "minutes": round(cur / 60_000.0, 2),
                "character_lock": lock_data,
                "scenes": [asdict(s) for s in scenes],
            }
        except Exception:
            return {"ok": False, "scenes": []}
