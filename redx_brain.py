from dataclasses import dataclass, field, asdict
import hashlib
import re
from typing import Dict, List, Tuple


@dataclass
class MainCharacterLock:
    name: str = "मुख्य पात्र"
    voice_lock: str = "तय आवाज़ (हमेशा एक जैसी)"
    look_lock: str = "तय हुलिया (हमेशा एक जैसा)"
    hair_lock: str = "तय बाल (हमेशा एक जैसे)"
    outfit_lock: str = "तय कपड़े (हमेशा एक जैसे)"
    style_lock: str = "मानव-शैली (कोई AI लेबल या AI लुक नहीं)"


@dataclass
class VoiceShift:
    at_ms: int
    tone_key: str
    tone_label: str
    trigger_phrase: str


@dataclass
class ScenePlan:
    scene_id: int
    start_ms: int
    duration_ms: int
    end_ms: int
    timecode: str
    emotion: str
    intensity: str
    script_segment: str
    reaction_mode: str = "varied_reaction"
    voice_shifts: List[Dict[str, object]] = field(default_factory=list)
    audio_decision: Dict[str, object] = field(default_factory=dict)
    visual_and_bg: Dict[str, object] = field(default_factory=dict)
    action_cues: List[str] = field(default_factory=list)
    main_character_lock: Dict[str, str] = field(default_factory=dict)


class RedxBrain:
    """
    REDX का ऑफ़लाइन दिमाग (बाहरी मॉडल/एंडपॉइंट हुक के साथ खुला)।
    - सिर्फ़ मुख्य पात्र (आवाज़, हुलिया, बाल, कपड़े) लॉक रखता है।
    - इनपुट के शब्दों और टर्न के हिसाब से रिएक्शन वेरिएशन व सवाल बनाता है।
    """

    def __init__(
        self,
        main_character: MainCharacterLock | None = None,
        base_wpm: float = 132.0,
        external_endpoint: str = "",
        external_api_key: str = "",
    ):
        self.base_wpm = max(75.0, float(base_wpm))
        self.main_character = main_character or MainCharacterLock()
        self.external_endpoint = external_endpoint.strip()
        self.external_api_key = external_api_key.strip()
        self.memory_history: List[str] = []
        self.last_script_text: str = ""
        self.turn_count: int = 0
        self.last_question: str = ""

    @staticmethod
    def _format_tc(ms: int) -> str:
        sec, rem = divmod(max(0, int(ms)), 1000)
        hrs, rem_sec = divmod(sec, 3600)
        mins, secs = divmod(rem_sec, 60)
        return f"{hrs:02d}:{mins:02d}:{secs:02d},{rem:03d}"

    def _remember(self, text: str) -> None:
        cleaned = re.sub(r"\s+", " ", str(text or "").strip())
        if cleaned:
            self.memory_history.append(cleaned[:220])
            self.memory_history = self.memory_history[-12:]

    def _pick_varied(self, options: List[str], seed_text: str) -> str:
        digest = int(hashlib.md5(f"{self.turn_count}:{seed_text}".encode("utf-8")).hexdigest(), 16)
        choice = options[digest % len(options)]
        if choice == self.last_question and len(options) > 1:
            choice = options[(digest + 1) % len(options)]
        self.last_question = choice
        return choice

    def _extract_focus_phrase(self, text: str) -> str:
        words = [w for w in re.findall(r"[\w\u0900-\u097F]+", text) if len(w) > 1]
        if not words:
            return "यह सीन"
        return " ".join(words[-4:])

    def _build_dynamic_question(self, raw: str, low: str) -> str:
        focus = self._extract_focus_phrase(raw)
        prev = self.memory_history[-2] if len(self.memory_history) >= 2 else ""

        if any(k in low for k in ["सैड", "दुख", "उदास", "दर्द", "रोना", "इमोशन"]):
            opts = [
                f"\"{focus}\" वाले भाव को शांत रखकर आगे ले जाना है या बीच में कोई ऐसा पल लाना है जो माहौल बदल दे?",
                f"इस उदासी या दर्द के बीच मुख्य पात्र का अगला रिएक्शन धीमा रखें या अचानक किसी बात पर चौंका दें?",
            ]
            return self._pick_varied(opts, raw)

        if any(k in low for k in ["हंसी", "मज़ाक", "मजाक", "कॉमेडी", "फ़नी", "पंच", "मुक्का", "चपटा"]):
            opts = [
                f"\"{focus}\" के तुरंत बाद पंच कहाँ मारना है—उसी पल में या थोड़ा रुककर पलटाव के साथ?",
                f"इस मज़ाक या झटके के बाद सामने वाले का उल्टा रिएक्शन किस तरह मोड़ें?",
            ]
            return self._pick_varied(opts, raw)

        if any(k in low for k in ["स्क्रिप्ट", "सीन", "एनिमेशन", "बनाओ", "आइडिया", "मोड़", "ट्विस्ट"]):
            opts = [
                f"\"{focus}\" को 10–20 मिनट के फ़्लो में ले जाने के लिए अगला सीन कहाँ जोड़ें?",
                f"इस हिस्से के बाद मुख्य पात्र किस नए हालात या चुनौती में कदम रखे?",
            ]
            return self._pick_varied(opts, raw)

        if prev and prev != raw:
            opts = [
                f"\"{focus}\" वाली बात को आगे बढ़ाते हुए इसमें कौन-सा नया मोड़ जोड़ना चाहते हो?",
                f"इस लाइन के बाद अगला कदम क्या रखें—संवाद आगे बढ़ाएँ या सीधा एक्शन/रिएक्शन लाएँ?",
            ]
            return self._pick_varied(opts, raw + prev)

        opts = [
            f"\"{focus}\" पर आगे किस दिशा में बढ़ना है—कहानी का अगला मोड़ क्या हो?",
            f"इस बात को आगे ले जाते हुए अगला सीन किस भाव या घटना से शुरू करें?",
        ]
        return self._pick_varied(opts, raw)

    def _detect_reaction_mode(self, text: str, emotion: str, idx: int) -> str:
        low = text.lower()
        if any(k in low for k in ["मुक्का", "चपटा", "पिचक", "टूट", "धक्का", "मार"]):
            modes = ["impact_snap_1", "impact_snap_2", "impact_snap_3"]
        elif "फ़नी" in emotion or any(k in low for k in ["मज़ाक", "मजाक", "कॉमेडी", "हंसी", "पंच"]):
            modes = ["comedy_beat_a", "comedy_beat_b", "comedy_beat_c"]
        elif "तीव्र" in emotion or any(k in low for k in ["गुस्सा", "गुस्से", "खतरनाक"]):
            modes = ["intense_shift_a", "intense_shift_b", "intense_shift_c"]
        elif "सैड" in emotion or any(k in low for k in ["दर्द", "दुख", "उदास", "आंसू"]):
            modes = ["sad_wave_a", "sad_wave_b", "sad_wave_c"]
        else:
            modes = ["natural_beat_a", "natural_beat_b", "natural_beat_c"]
        return modes[(idx + self.turn_count) % len(modes)]

    def answer_directly(self, prompt_text: str) -> str:
        raw = str(prompt_text or "").strip()
        low = raw.lower()
        self.turn_count += 1
        self._remember(raw)

        if not raw:
            q = self._build_dynamic_question("नया सीन", "सीन")
            return f"बताओ, किस सीन या स्क्रिप्ट पर आगे बढ़ना है?\n{q}"

        if low in {"hi", "hello", "hey", "नमस्ते", "हाय", "yy"} or len(raw) <= 3:
            q = self._build_dynamic_question(raw, low)
            return f"मैं तैयार हूँ—मुख्य पात्र लॉक है और जवाब/सीन तुम्हारे इनपुट के हिसाब से ढलेंगे।\n{q}"

        if len(raw) >= 25:
            self.last_script_text = raw[:1800]

        q = self._build_dynamic_question(raw, low)
        focus = self._extract_focus_phrase(raw)
        return f"\"{focus}\" के हिसाब से आगे का मोड़ और रिएक्शन तैयार किया जा सकता है।\n{q}"

    def _split_script(self, script_text: str) -> List[str]:
        cleaned = re.sub(r"\s+", " ", str(script_text or "").strip())
        if not cleaned:
            return []
        sentences = [s.strip() for s in re.split(r"(?<=[।.!?])\s+", cleaned) if s.strip()]
        if not sentences:
            sentences = [cleaned]

        chunks: List[str] = []
        buf: List[str] = []
        for s in sentences:
            buf.append(s)
            joined = " ".join(buf)
            if len(joined) >= 165 or len(buf) >= 2:
                chunks.append(joined)
                buf = []
        if buf:
            chunks.append(" ".join(buf))
        return chunks

    def _detect_emotion_and_pace(self, text: str) -> Tuple[str, str, float]:
        low = text.lower()
        if any(k in low for k in ["गाना", "गीत", "लिरिक्स", "बीट", "धुन", "सिंगर", "म्यूज़िक"]):
            return "गाना / रिदम", "उच्च", 124.0
        if any(k in low for k in ["आंसू", "रोना", "दुख", "दर्द", "अकेला", "उदास", "याद", "धोखा", "चोट"]):
            return "सैड / गहरा इमोशन", "गहरा", 108.0
        if any(k in low for k in ["प्यार", "मोहब्बत", "इश्क़", "लव", "दिल", "वादा"]):
            return "लव स्टोरी / नर्म भाव", "मध्यम-नर्म", 118.0
        if any(k in low for k in ["मज़ाक", "मजाक", "हंसी", "कॉमेडी", "फ़नी", "चुटकुला", "पंच", "खिल्ली"]):
            return "फ़नी / कॉमेडी", "तेज़-चंचल", 148.0
        if any(k in low for k in ["गुस्सा", "गुस्से", "झल्लाहट", "तल्ख़", "खतरनाक", "मुक्का", "चपटा"]):
            return "तीव्र / तल्ख़ भाव", "तेज़-सख्त", 138.0
        return "शांत / सहज संवाद", "सामान्य", self.base_wpm

    def _detect_voice_shifts(self, text: str, start_ms: int, duration_ms: int) -> List[Dict[str, object]]:
        shifts: List[VoiceShift] = []
        parts = re.split(r"([।.!?]+|—|–|,)", text)
        cursor = start_ms
        step = max(400, duration_ms // max(1, len(parts)))

        for part in parts:
            seg = part.strip()
            if not seg or re.fullmatch(r"[।.!?—–,]+", seg):
                cursor += step
                continue
            low = seg.lower()
            tone_key = "steady"
            tone_label = "तय मुख्य आवाज़ का सहज तेवर"

            if any(k in low for k in ["कैसे बोलूं", "अब मैं", "हे!", "अरे!", "क्या!", "पलट", "अचानक"]):
                tone_key = "flip_twist"
                tone_label = "अचानक पलटने वाला तेवर"
            elif any(k in low for k in ["गुस्सा", "क्यों", "नहीं", "खतरनाक", "मुक्का"]) or "!" in seg:
                tone_key = "loud"
                tone_label = "ज़ोरदार / कड़क तेवर"
            elif any(k in low for k in ["धीमे", "धीरे", "आंसू", "दर्द", "अकेला", "याद", "दिल"]):
                tone_key = "soft_slow"
                tone_label = "धीमी / भावुक आवाज़"
            elif any(k in low for k in ["प्यार", "इश्क़", "लव", "नर्म", "मीठा"]):
                tone_key = "tender"
                tone_label = "नर्म / सहज आवाज़"
            elif any(k in low for k in ["मज़ाक", "मजाक", "हंसी", "फ़नी", "कॉमेडी", "पंच", "चपटा"]):
                tone_key = "comedy"
                tone_label = "पंच / मज़ाकिया तेवर"

            shifts.append(
                VoiceShift(
                    at_ms=min(start_ms + duration_ms, cursor),
                    tone_key=tone_key,
                    tone_label=tone_label,
                    trigger_phrase=seg[:60],
                )
            )
            cursor += step

        if not shifts:
            shifts.append(
                VoiceShift(
                    at_ms=start_ms,
                    tone_key="steady",
                    tone_label="तय मुख्य आवाज़ का सहज तेवर",
                    trigger_phrase=text[:60],
                )
            )
        return [asdict(s) for s in shifts]

    def _decide_audio_need(self, text: str, emotion: str) -> Dict[str, object]:
        low = text.lower()
        need_song = "गाना" in emotion or any(k in low for k in ["गाना", "गीत", "लिरिक्स", "धुन"])
        need_punch = any(k in low for k in ["पंच", "टूट", "धक्का", "चोट", "मुक्का", "चपटा", "अरे!", "हे!"])
        need_bgm = need_song or need_punch or any(k in emotion for k in ["सैड", "लव स्टोरी", "फ़नी", "तीव्र"])

        if need_song:
            return {"mode": "song_track", "bgm_enabled": True, "song_enabled": True, "punch_cue": need_punch}
        if "सैड" in emotion:
            return {"mode": "sad_bgm_soft", "bgm_enabled": True, "song_enabled": False, "punch_cue": need_punch}
        if "लव स्टोरी" in emotion:
            return {"mode": "love_bgm_tender", "bgm_enabled": True, "song_enabled": False, "punch_cue": need_punch}
        if "फ़नी" in emotion:
            return {"mode": "comedy_cue_light", "bgm_enabled": True, "song_enabled": False, "punch_cue": True}
        if "तीव्र" in emotion or need_punch:
            return {"mode": "tense_punch_cue", "bgm_enabled": True, "song_enabled": False, "punch_cue": True}
        return {"mode": "clean_voice_only", "bgm_enabled": False, "song_enabled": False, "punch_cue": False}

    def _decide_actions_and_bg(self, text: str, emotion: str, duration_ms: int) -> Tuple[List[str], Dict[str, object]]:
        low = text.lower()
        actions: List[str] = ["मुख्य पात्र की आवाज़, हुलिया, बाल व कपड़े लॉक रखते हुए लिप-सिंक व भाव"]

        if any(k in low for k in ["मुक्का", "चपटा", "पिचक", "टूट"]):
            actions.append("इम्पैक्ट/रिएक्शन बदलाव — मुख्य पात्र की पहचान वही")
        if any(k in low for k in ["पानी पिए", "पानी पी", "गिलास"]):
            actions.append("पानी पीने की स्वाभाविक हरकत")
        if any(k in low for k in ["खाना खाए", "खाना खा", "रोटी", "निवाला"]):
            actions.append("खाना खाने की स्वाभाविक हरकत")
        if any(k in low for k in ["चल", "दौड़", "जा", "आ", "उठ", "बैठ"]):
            actions.append("शरीर की चाल व मुद्रा में बदलाव")

        if "गाना" in emotion:
            bg_type = "गाने के बोल व बीट के हिसाब से बदलता सीन/बैकग्राउंड"
            transition = "बीट व लाइन मोड़ के साथ"
        elif "सैड" in emotion or "लव स्टोरी" in emotion:
            bg_type = "भाव के अनुसार गहरा या नर्म माहौल"
            transition = "धीमा बदलाव"
        elif "फ़नी" in emotion:
            bg_type = "पंच व रिएक्शन टाइमिंग के अनुसार सीन"
            transition = "टाइमिंग कट"
        else:
            bg_type = "कहानी के संदर्भ के अनुसार बैकग्राउंड"
            transition = "सीन/स्थान बदलने पर ही बदलाव"

        return actions, {
            "background_mode": bg_type,
            "transition_rule": transition,
            "page_duration_ms": duration_ms,
            "page_duration_sec": round(duration_ms / 1000.0, 2),
        }

    def think_and_plan(self, script_text: str) -> Dict[str, object]:
        chunks = self._split_script(script_text)
        if not chunks:
            return {"ok": False, "error": "स्क्रिप्ट खाली है।", "scenes": []}

        self.turn_count += 1
        self._remember(script_text)
        self.last_script_text = str(script_text).strip()[:1800]

        scenes: List[ScenePlan] = []
        cursor_ms = 0
        lock_dict = asdict(self.main_character)

        for idx, seg in enumerate(chunks, start=1):
            emotion, intensity, wpm = self._detect_emotion_and_pace(seg)
            reaction_mode = self._detect_reaction_mode(seg, emotion, idx)
            words = max(1, len(seg.split()))
            dur_ms = max(3200, int(round((words / wpm) * 60_000)))
            end_ms = cursor_ms + dur_ms

            shifts = self._detect_voice_shifts(seg, cursor_ms, dur_ms)
            audio_dec = self._decide_audio_need(seg, emotion)
            actions, bg_info = self._decide_actions_and_bg(seg, emotion, dur_ms)

            scenes.append(
                ScenePlan(
                    scene_id=idx,
                    start_ms=cursor_ms,
                    duration_ms=dur_ms,
                    end_ms=end_ms,
                    timecode=f"{self._format_tc(cursor_ms)} --> {self._format_tc(end_ms)}",
                    emotion=emotion,
                    intensity=intensity,
                    script_segment=seg,
                    reaction_mode=reaction_mode,
                    voice_shifts=shifts,
                    audio_decision=audio_dec,
                    visual_and_bg=bg_info,
                    action_cues=actions,
                    main_character_lock=dict(lock_dict),
                )
            )
            cursor_ms = end_ms

        for i in range(1, len(scenes)):
            if scenes[i].start_ms != scenes[i - 1].end_ms:
                return {"ok": False, "error": "टाइमकोड निरंतरता टूटी है।", "scenes": []}

        next_q = self._build_dynamic_question(script_text, str(script_text).lower())

        return {
            "ok": True,
            "brand": "REDX",
            "total_scenes": len(scenes),
            "total_duration_ms": cursor_ms,
            "estimated_minutes": round(cursor_ms / 60_000.0, 2),
            "target_minutes_range": [10, 20],
            "main_character_lock": lock_dict,
            "follow_up_question": next_q,
            "scenes": [asdict(s) for s in scenes],
        }
