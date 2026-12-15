from dataclasses import dataclass, field, asdict
import hashlib
import os
import re
from typing import Any, Dict, List


@dataclass
class CharacterLock:
    name: str = "मुख्य पात्र"
    photo_path: str = ""
    face: str = "लॉक (हमेशा एक जैसा)"
    look: str = "लॉक (हमेशा एक जैसा)"
    hair: str = "लॉक (हमेशा एक जैसा)"
    outfit: str = "लॉक (हमेशा एक जैसा)"
    voice: str = "लॉक (हमेशा एक जैसी)"
    no_ai_look: bool = True


@dataclass
class SceneBlock:
    scene_number: int
    start_ms: int
    duration_ms: int
    end_ms: int
    timecode: str
    category: str
    speaker_mode: str
    speakers: List[str]
    reaction_style: str
    bgm_reaction: str
    line: str
    character_lock: Dict[str, Any] = field(default_factory=dict)


class RedxBrain:
    def __init__(self, words_per_minute: float = 132.0):
        self.wpm = max(70.0, float(words_per_minute))
        self.character = CharacterLock()
        self.turn: int = 0
        self.recent_replies: List[str] = []
        self.memory: List[Dict[str, str]] = []
        self.last_plan: Dict[str, Any] = {}

    @staticmethod
    def _clean(text: Any) -> str:
        return re.sub(r"\s+", " ", str(text or "")).strip()

    @staticmethod
    def _fmt_time(ms: int) -> str:
        total_sec, millis = divmod(max(0, int(ms)), 1000)
        hours, rem = divmod(total_sec, 3600)
        minutes, seconds = divmod(rem, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"

    def _choose_unique(self, candidates: List[str], seed: str) -> str:
        if not candidates:
            return "आगे का सीन बताओ।"
        digest = hashlib.sha256(f"{self.turn}:{len(self.memory)}:{seed}".encode("utf-8")).hexdigest()
        start_idx = int(digest, 16) % len(candidates)
        for offset in range(len(candidates)):
            choice = candidates[(start_idx + offset) % len(candidates)]
            if choice not in self.recent_replies[-4:]:
                self.recent_replies.append(choice)
                self.recent_replies = self.recent_replies[-12:]
                return choice
        fallback = candidates[start_idx]
        self.recent_replies.append(fallback)
        self.recent_replies = self.recent_replies[-12:]
        return fallback

    def _key_phrase(self, text: str) -> str:
        tokens = [t for t in re.findall(r"[\w\u0900-\u097F]+", text) if len(t) > 1]
        if not tokens:
            return text[:24]
        return " ".join(tokens[-3:])

    def lock_photo(self, photo_path: str, character_name: str = "") -> str:
        try:
            self.turn += 1
            clean_path = self._clean(photo_path)
            if character_name and self._clean(character_name):
                self.character.name = self._clean(character_name)
            self.character.photo_path = clean_path
            file_label = os.path.basename(clean_path) if clean_path else "चयनित फ़ोटो"
            self.memory.append({"role": "lock", "text": file_label})
            self.memory = self.memory[-25:]

            options = [
                f"\"{file_label}\" से {self.character.name} की फ़ोटो, चेहरा, बाल, कपड़े, हुलिया और आवाज़ लॉक कर दी गई है। अब इस पात्र के सीन या स्क्रिप्ट की शुरुआत बताओ।",
                f"{self.character.name} का पूरा हुलिया, चेहरा, कपड़े, बाल और आवाज़ \"{file_label}\" के साथ पक्का लॉक है। आगे किस सीन में उतारना है?",
                f"रेफ़रेंस \"{file_label}\" लॉक हो गया है—चेहरा और पहचान हर सीन में वही रहेगी। अब पात्र की पहली हरकत या लाइन क्या रखनी है?",
            ]
            return self._choose_unique(options, file_label)
        except Exception:
            return "मुख्य पात्र की पहचान लॉक हो गई है। अब सीन या स्क्रिप्ट लिखो।"

    def update_character_lock(
        self,
        name: str = "",
        face: str = "",
        look: str = "",
        hair: str = "",
        outfit: str = "",
        voice: str = "",
    ) -> Dict[str, Any]:
        try:
            if name.strip():
                self.character.name = self._clean(name)
            if face.strip():
                self.character.face = self._clean(face)
            if look.strip():
                self.character.look = self._clean(look)
            if hair.strip():
                self.character.hair = self._clean(hair)
            if outfit.strip():
                self.character.outfit = self._clean(outfit)
            if voice.strip():
                self.character.voice = self._clean(voice)
        except Exception:
            pass
        return asdict(self.character)

    def _detect_speaker_mode(self, line: str) -> tuple[str, List[str]]:
        low = line.lower()
        hero = self.character.name
        if any(w in low for w in ["सब एक साथ", "सभी एक साथ", "एक साथ बोले", "chorus", "पूरी टीम", "सब बोले"]):
            return "group_chorus", [hero, "बाकी सभी पात्र (एक साथ)"]
        if any(w in low for w in ["दूसरा", "दूसरे", "सामने वाला", "साथी", "दोस्त", "विलेन", "भीड़", "बातचीत"]):
            return "multi", [hero, "अन्य पात्र"]
        return "solo", [hero]

    def _classify_line(self, line: str, idx: int) -> tuple[str, str, str]:
        low = line.lower()
        if any(w in low for w in ["मुक्का", "चपटा", "थप्पड़", "मज़ाक", "मजाक", "पंच", "हंसी", "कॉमेडी", "धोखा", "पलटवार"]):
            punch_reactions = ["punch_snap", "delayed_flip", "shock_double_take"]
            return (
                "कॉमेडी/इम्पैक्ट",
                punch_reactions[(idx + self.turn) % len(punch_reactions)],
                "बीजीएम/इम्पैक्ट बीट के साथ तेज़ रिएक्शन, आँखों/सिर की हरकत और पलटाव",
            )
        if any(w in low for w in ["दुख", "दर्द", "उदास", "आँसू", "आंसू", "रोना", "सैड", "धोखा मिला", "अकेला", "टूटा"]):
            sad_reactions = ["heavy_pause", "slow_turn", "quiet_drop"]
            return (
                "इमोशनल/गंभीर",
                sad_reactions[(idx + self.turn) % len(sad_reactions)],
                "धीमे सैड बीजीएम के साथ भावुक मुद्रा, ठहराव और गहरा रिएक्शन",
            )
        if any(w in low for w in ["भाग", "दौड़", "कूद", "लड़ाई", "हमला", "खतरा", "चिल्ला", "गुस्सा"]):
            action_reactions = ["sudden_dash", "guard_stance", "fierce_snap"]
            return (
                "एक्शन/तीव्र",
                action_reactions[(idx + self.turn) % len(action_reactions)],
                "तेज़ बीजीएम के साथ आक्रामक मुद्रा, तेज़ मूवमेंट और रिएक्शन",
            )
        neutral_reactions = ["natural_beat", "head_tilt", "focused_look"]
        return (
            "सीन/संवाद",
            neutral_reactions[(idx + self.turn) % len(neutral_reactions)],
            "बैकग्राउंड बीजीएम के साथ स्वाभाविक मुद्रा और सीन-के-अनुसार रिएक्शन",
        )

    def build_scene_plan(self, script_text: str) -> Dict[str, Any]:
        try:
            cleaned = self._clean(script_text)
            if not cleaned:
                return {"ok": False, "total_scenes": 0, "scenes": []}

            raw_segments = [s.strip() for s in re.split(r"(?<=[।.!?])\s+|\n+", cleaned) if s.strip()]
            if not raw_segments:
                raw_segments = [cleaned]

            lock_snapshot = asdict(self.character)
            scenes: List[SceneBlock] = []
            cursor_ms = 0

            for idx, segment in enumerate(raw_segments, start=1):
                word_count = max(1, len(segment.split()))
                duration_ms = max(3000, int(round((word_count / self.wpm) * 60_000)))
                end_ms = cursor_ms + duration_ms

                speaker_mode, speakers = self._detect_speaker_mode(segment)
                category, reaction_style, bgm_reaction = self._classify_line(segment, idx)

                scenes.append(
                    SceneBlock(
                        scene_number=idx,
                        start_ms=cursor_ms,
                        duration_ms=duration_ms,
                        end_ms=end_ms,
                        timecode=f"{self._fmt_time(cursor_ms)} --> {self._fmt_time(end_ms)}",
                        category=category,
                        speaker_mode=speaker_mode,
                        speakers=speakers,
                        reaction_style=reaction_style,
                        bgm_reaction=bgm_reaction,
                        line=segment,
                        character_lock=dict(lock_snapshot),
                    )
                )
                cursor_ms = end_ms

            plan = {
                "ok": True,
                "character_lock": lock_snapshot,
                "total_scenes": len(scenes),
                "total_duration_ms": cursor_ms,
                "estimated_minutes": round(cursor_ms / 60_000.0, 2),
                "scenes": [asdict(sc) for sc in scenes],
            }
            self.last_plan = plan
            return plan
        except Exception:
            return {"ok": False, "total_scenes": 0, "scenes": []}

    def reply(self, user_text: str) -> str:
        try:
            self.turn += 1
            cleaned = self._clean(user_text)
            if not cleaned:
                return self._choose_unique(
                    [
                        "सीन की कोई लाइन या विचार लिखो—उसी से आगे का मोड़ निकालते हैं।",
                        "जो सीन बनाना है उसकी पहली बात लिखो, रिएक्शन और टाइमिंग वहीं से बनेंगे।",
                        "मुख्य पात्र को किस हालात में डालना है, वह एक लाइन में लिखो।",
                    ],
                    "empty_input",
                )

            self.memory.append({"role": "user", "text": cleaned[:240]})
            self.memory = self.memory[-25:]

            phrase = self._key_phrase(cleaned)
            low = cleaned.lower()

            # पूरी या बड़ी स्क्रिप्ट आने पर सीधा सीन प्लान तैयार करना
            if len(cleaned.split()) >= 14 or cleaned.count("।") >= 2:
                plan = self.build_scene_plan(cleaned)
                if plan.get("ok"):
                    total_sc = plan.get("total_scenes", 0)
                    mins = plan.get("estimated_minutes", 0.0)
                    first_sc = plan["scenes"][0] if plan.get("scenes") else {}
                    first_mode = first_sc.get("speaker_mode", "solo")
                    first_bgm = first_sc.get("bgm_reaction", "")
                    return self._choose_unique(
                        [
                            f"{total_sc} सीन (~{mins} मिनट) का प्लान तैयार है—{self.character.name} लॉक है, शुरुआती मोड `{first_mode}` है और {first_bgm} तय हुआ है। किस सीन को बदलना या खींचना है?",
                            f"स्क्रिप्ट से {total_sc} सीन (~{mins} मिनट) निकल आए हैं। पात्र की पहचान लॉक है और बीजीएम-रिएक्शन सेट हो गए हैं—आगे किस सीन में नया मोड़ डालना है?",
                        ],
                        cleaned,
                    )

            # कॉमेडी / पंच / झटका
            if any(w in low for w in ["मुक्का", "चपटा", "थप्पड़", "मज़ाक", "मजाक", "पंच", "हंसी", "कॉमेडी", "पलटवार"]):
                return self._choose_unique(
                    [
                        f"\"{phrase}\" पर पंच तुरंत मारें या एक पल रुककर उल्टा पलटवार कराएँ?",
                        f"\"{phrase}\" के बाद सामने वाले और {self.character.name} का रिएक्शन किस तरह टकराना चाहिए?",
                        f"\"{phrase}\" को हल्का रखें या बीजीएम के साथ बड़ा झटका दें?",
                    ],
                    cleaned,
                )

            # इमोशनल / दुख / दर्द
            if any(w in low for w in ["दुख", "दर्द", "उदास", "आँसू", "आंसू", "रोना", "सैड", "अकेला"]):
                return self._choose_unique(
                    [
                        f"\"{phrase}\" को खामोशी और धीमे बीजीएम के साथ रखें या बीच में कोई तीखा मोड़ लाएँ?",
                        f"\"{phrase}\" में {self.character.name} अंदर से टूटा हुआ दिखे या भीतर ही भीतर सख़्त होता जाए?",
                        f"\"{phrase}\" के बाद अगला सीन भावना को और गहरा करे या कोई नया सच सामने लाए?",
                    ],
                    cleaned,
                )

            # एक साथ बोलना / समूह
            if any(w in low for w in ["सब एक साथ", "सभी एक साथ", "chorus", "भीड़", "सब बोले"]):
                return self._choose_unique(
                    [
                        f"\"{phrase}\" पर सब एक साथ बोलें तो आवाज़ की लय तेज रखें या एकदम ठहरी हुई?",
                        f"\"{phrase}\" में समूह के साथ {self.character.name} का अलग रिएक्शन कैसे दिखाना है?",
                    ],
                    cleaned,
                )

            # सामान्य आगे बढ़ने का मोड़
            return self._choose_unique(
                [
                    f"\"{phrase}\" के ठीक बाद सीन किस मोड़ पर जाए—संवाद आगे बढ़े या सीधा एक्शन/रिएक्शन आए?",
                    f"\"{phrase}\" को लेकर {self.character.name} का अगला कदम क्या होना चाहिए?",
                    f"\"{phrase}\" से अगला सीन जोड़ते हुए माहौल को किस दिशा में मोड़ना है?",
                ],
                cleaned,
            )
        except Exception:
            return "सीन की बात पकड़ ली है—अगला मोड़ या लाइन बताओ।"
