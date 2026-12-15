from dataclasses import dataclass, field, asdict
import re
from typing import Dict, List, Tuple


@dataclass
class CharacterIdentity:
    name: str = "पात्र 1"
    voice_root: str = "तय मुख्य आवाज़ (बदलाव नहीं)"
    outfit_lock: str = "तय कपड़े व हुलिया (बदलाव नहीं)"
    face_lock: str = "तय चेहरा व शक्ल (बदलाव नहीं)"
    style_lock: str = "REDX मानव-शैली (कोई AI लेबल या AI लुक नहीं)"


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
    reaction_mode: str = "natural_expression"
    voice_shifts: List[Dict[str, object]] = field(default_factory=list)
    audio_decision: Dict[str, object] = field(default_factory=dict)
    visual_and_bg: Dict[str, object] = field(default_factory=dict)
    action_cues: List[str] = field(default_factory=list)
    character_lock: Dict[str, str] = field(default_factory=dict)


class RedxAllInOneBrain:
    """
    REDX का अपना 100% ऑफ़लाइन दिमाग (बिना किसी बाहरी API के)।
    - बातचीत की याददाश्त (memory) के साथ हर बार नया आइडिया/जवाब/सवाल बनाता है।
    - सामान्य बातचीत और स्क्रिप्ट/सीन प्लान को अलग रखता है।
    - 2-3 तय पात्रों (कपड़े, हुलिया, चेहरा, आवाज़ लॉक) व रिएक्शन और 10-20 मिनट प्लान संभालता है।
    """

    def __init__(self, identity: CharacterIdentity | None = None, base_wpm: float = 132.0):
        self.base_wpm = max(75.0, float(base_wpm))
        self.cast: List[CharacterIdentity] = [
            identity
            or CharacterIdentity(
                name="पात्र 1 (मुख्य)",
                voice_root="तय आवाज़ 1 (एक जैसी)",
                outfit_lock="तय कपड़े व हुलिया 1 (एक जैसा)",
                face_lock="तय चेहरा 1 (रिएक्शन बदलेंगे, शक्ल वही)",
            ),
            CharacterIdentity(
                name="पात्र 2 (साथी/प्रतिद्वंद्वी)",
                voice_root="तय आवाज़ 2 (एक जैसी)",
                outfit_lock="तय कपड़े व हुलिया 2 (एक जैसा)",
                face_lock="तय चेहरा 2 (रिएक्शन बदलेंगे, शक्ल वही)",
            ),
            CharacterIdentity(
                name="पात्र 3 (ट्विस्ट/रिएक्शन)",
                voice_root="तय आवाज़ 3 (एक जैसी)",
                outfit_lock="तय कपड़े व हुलिया 3 (एक जैसा)",
                face_lock="तय चेहरा 3 (रिएक्शन बदलेंगे, शक्ल वही)",
            ),
        ]
        self.identity = self.cast[0]
        self.last_script_text: str = ""
        self.memory_history: List[str] = []
        self.revision_round: int = 0
        self.turn_count: int = 0

    @staticmethod
    def _format_tc(ms: int) -> str:
        sec, rem = divmod(max(0, int(ms)), 1000)
        hrs, rem_sec = divmod(sec, 3600)
        mins, secs = divmod(rem_sec, 60)
        return f"{hrs:02d}:{mins:02d}:{secs:02d},{rem:03d}"

    def _remember(self, text: str) -> None:
        cleaned = re.sub(r"\s+", " ", str(text or "").strip())
        if not cleaned:
            return
        self.memory_history.append(cleaned[:240])
        if len(self.memory_history) > 12:
            self.memory_history = self.memory_history[-12:]

    def _detect_reaction_mode(self, text: str, emotion: str) -> str:
        low = text.lower()
        if any(k in low for k in ["मुक्का", "चपटा", "पिचक", "टूट", "धक्का", "मार", "punch", "flat", "hit"]):
            return "flatten_impact_and_recover"
        if "फ़नी" in emotion or any(k in low for k in ["मज़ाक", "मजाक", "कॉमेडी", "हंसी", "पलट", "twist"]):
            return "comedy_snap_reaction"
        if "तीव्र" in emotion or any(k in low for k in ["गुस्सा", "गुस्से", "खतरनाक", "रोस्ट"]):
            return "intense_flare_reaction"
        if "सैड" in emotion or any(k in low for k in ["दर्द", "दुख", "उदास", "आंसू"]):
            return "emotional_drop_reaction"
        return "natural_expressive_reaction"

    def _build_dynamic_question(self, raw: str, low: str, round_no: int) -> str:
        prev_hint = self.memory_history[-2] if len(self.memory_history) >= 2 else ""
        if low in {"hi", "hello", "hey", "नमस्ते", "हाय", "yy"} or len(raw) <= 3:
            questions = [
                "आज किस चीज़ पर दिमाग चलाना है—कोई नई स्क्रिप्ट, एनिमेशन का ट्विस्ट, या किसी सीन को पलटना है?",
                "अभी किस मूड का सीन या आइडिया बनाना है—ज़ोरदार कॉमेडी पंच, गहरा इमोशन, या अचानक पलटने वाला मोड़?",
                "शुरुआत किस बात से करें—किसी असली अनुभव की कहानी से या सीधा किसी तगड़े रिएक्शन सीन से?",
            ]
            return questions[(round_no + self.turn_count) % len(questions)]

        if any(k in low for k in ["गाना", "गीत", "लिरिक्स", "धुन", "सैड", "दर्द", "इमोशन", "उदास"]):
            return "इस भाव को आखिर तक गहरा ही रखना है या बीच में कोई ऐसा मोड़ लाना है जो माहौल को अचानक बदल दे?"

        if any(k in low for k in ["मुक्का", "चपटा", "रोस्ट", "कॉमेडी", "मज़ाक", "मजाक", "पंच", "रिएक्शन"]):
            return "सबसे बड़ा रिएक्शन और पंच किस पल पर रखना है—शुरुआत के हुक में, बीच के पलटाव में, या सीन के आखिर में?"

        if prev_hint and len(prev_hint) > 12:
            short_prev = prev_prev = prev_hint[:45]
            return f"पिछली बात (\"{short_prev}\") को आगे बढ़ाते हुए इस हिस्से में पहला बड़ा बदलाव या मोड़ कहाँ डालें?"

        return "इस आइडिया को 10–20 मिनट के एनिमेशन तक ले जाने के लिए पहला सीन कहाँ से शुरू करें?"

    def _generate_fresh_script_ideas(self, prompt_text: str) -> Dict[str, object]:
        raw = str(prompt_text or "").strip()
        low = raw.lower()
        self.turn_count += 1
        self._remember(raw)

        is_change_req = any(
            k in low
            for k in [
                "मजा नहीं", "मज़ा नहीं", "चेंज", "बदल", "नई स्क्रिप्ट", "खुद से",
                "आइडिया", "नया", "twist", "change", "new", "बोर", "बेस्ट",
            ]
        )
        if is_change_req:
            self.revision_round += 1

        base_topic = self.last_script_text if (is_change_req and self.last_script_text and len(raw) < 75) else raw
        if len(raw) >= 25:
            self.last_script_text = raw[:1800]

        round_no = max(1, self.revision_round + (self.turn_count // 2))
        variant = round_no % 4

        if variant == 1:
            ideas = [
                "पलटाव आइडिया: जो पात्र सबसे शांत और सीधा दिखता है, वह बीच सीन में ऐसा जवाब या हरकत करता है कि सामने वाले का पूरा अंदाज़ा उलट जाता है।",
                "रिएक्शन आइडिया: झटके या मुक्के के तुरंत बाद पात्र का चेहरा/रिएक्शन नाटकीय रूप से बदलता है और फिर तय अंदाज़ में तीखा पंच लगता है।",
            ]
        elif variant == 2:
            ideas = [
                "मोड़ आइडिया: सामान्य सी दिखने वाली बातचीत अचानक एक नए हालात में मुड़ती है, जहाँ तीसरे पात्र की एंट्री से खेल बदल जाता है।",
                "सीन विस्तार आइडिया: कहानी को छोटे-छोटे असरदार सीन्स में जोड़कर 10–20 मिनट की टाइमलाइन के हिसाब से बिल्ड-अप, ट्विस्ट और क्लाइमैक्स तैयार किया जाता है।",
            ]
        elif variant == 3:
            ideas = [
                "असली अनुभव ट्विस्ट: रोज़मर्रा या कामकाज की जानी-पहचानी स्थिति से शुरू होकर एक चौंकाने वाले मोड़ पर बात पलटती है।",
                "रिएक्शन चेन आइडिया: एक छोटे से सवाल या हरकत से शुरू होकर तय पात्रों के रिएक्शन की चेन बनती है जो आखिर में बड़ा पंच देती है।",
            ]
        else:
            ideas = [
                "उल्टा दांव आइडिया: सामने वाला जिसे कमज़ोर या आसान समझता है, वही सबसे पहले बाज़ी पलटता है और रिएक्शन की नई लहर शुरू होती है।",
                "पेस और पंच आइडिया: धीमे संवाद के बीच अचानक तेज़ कट और रिएक्शन लाकर सीन की पकड़ मज़बूत रखी जाती है।",
            ]

        next_question = self._build_dynamic_question(raw, low, round_no)

        return {
            "revision_round": round_no,
            "topic_focus": base_topic[:140] if base_topic else "नया एनिमेशन कॉन्सेप्ट",
            "new_ideas": ideas,
            "follow_up_question": next_question,
        }

    def answer_directly(self, prompt_text: str) -> str:
        raw = str(prompt_text or "").strip()
        low = raw.lower()
        creative = self._generate_fresh_script_ideas(raw)
        ideas = creative.get("new_ideas") or []
        question = creative.get("follow_up_question") or "आगे इसमें क्या मोड़ या बदलाव चाहते हो?"

        if not raw:
            return f"बताओ ओम, आज किस स्क्रिप्ट या एनिमेशन पर काम करें?\nसवाल: {question}"

        if low in {"hi", "hello", "hey", "नमस्ते", "हाय", "yy"} or len(raw) <= 3:
            return (
                f"मैं तैयार हूँ। बिना किसी बाहरी API के, अपने ही दिमाग से—2–3 तय पात्रों (कपड़े, हुलिया, चेहरा, आवाज़ लॉक), "
                f"बदलते रिएक्शन्स और 10–20 मिनट के सीन प्लान के साथ काम कर सकता हूँ।\n"
                f"सवाल: {question}"
            )

        if any(w in low for w in ["क्या करना है", "क्या देना है", "कैसे", "क्यों", "कब", "कौन", "kya karna", "kaise"]):
            return (
                f"सीधी बात: तुम अपना आइडिया, सीन, या कोई बदलाव बताओ—मैं उसी हिसाब से नया कॉन्सेप्ट, "
                f"पात्रों के रिएक्शन और 10–20 मिनट का सीन प्लान तैयार करूँगा।\n"
                f"नया आइडिया: {ideas[0]}\n"
                f"सवाल: {question}"
            )

        lines = [f"समझ गया—\"{raw[:110]}\" पर नया एनिमेशन व स्क्रिप्ट दिशा तैयार है:"]
        for idx, idea in enumerate(ideas[:2], start=1):
            lines.append(f"{idx}. {idea}")
        lines.append(f"सवाल: {question}")
        return "\n".join(lines)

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
        if any(k in low for k in ["प्यार", "मोहब्बत", "इश्क़", "लव", "दिल", "वादा", "नज़दीक"]):
            return "लव स्टोरी / नर्म भाव", "मध्यम-नर्म", 118.0
        if any(k in low for k in ["मज़ाक", "मजाक", "हंसी", "कॉमेडी", "फ़नी", "चुटकुला", "पागल", "पंच", "खिल्ली"]):
            return "फ़नी / कॉमेडी", "तेज़-चंचल", 148.0
        if any(k in low for k in ["गुस्सा", "गुस्से", "झल्लाहट", "तल्ख़", "क्यों", "बर्दाश्त", "खतरनाक", "मुक्का", "चपटा"]):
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
            tone_label = "तय आवाज़ का सहज तेवर"

            if any(k in low for k in ["कैसे बोलूं", "अब मैं", "हे!", "अरे!", "क्या!", "पलट", "अचानक"]):
                tone_key = "flip_twist"
                tone_label = "अचानक पलटने वाला / चौंकाने वाला तेवर"
            elif any(k in low for k in ["गुस्सा", "क्यों", "नहीं", "खतरनाक", "बंद", "सुनो", "मुक्का"]) or "!" in seg:
                tone_key = "loud"
                tone_label = "ज़ोरदार / कड़क आवाज़"
            elif any(k in low for k in ["धीमे", "धीरे", "आंसू", "दर्द", "अकेला", "याद", "दिल"]):
                tone_key = "soft_slow"
                tone_label = "धीमी / दबी हुई भावुक आवाज़"
            elif any(k in low for k in ["प्यार", "इश्क़", "लव", "नर्म", "सॉफ्ट", "मीठा"]):
                tone_key = "tender"
                tone_label = "नर्म / रोमांटिक आवाज़"
            elif any(k in low for k in ["मज़ाक", "मजाक", "हंसी", "फ़नी", "कॉमेडी", "चुटकुला", "मज़ा", "चपटा"]):
                tone_key = "comedy"
                tone_label = "कॉमेडी / पंच वाली आवाज़"
            elif any(k in low for k in ["रफ़", "सड़क", "अकड़", "जो होगा", "सीधा"]):
                tone_key = "rough"
                tone_label = "रफ़ / बेपरवाह आवाज़"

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
                    tone_label="तय आवाज़ का सहज तेवर",
                    trigger_phrase=text[:60],
                )
            )
        return [asdict(s) for s in shifts]

    def _decide_audio_need(self, text: str, emotion: str) -> Dict[str, object]:
        low = text.lower()
        need_song = "गाना" in emotion or any(k in low for k in ["गाना", "गीत", "लिरिक्स", "धुन"])
        need_punch = any(k in low for k in ["पंच", "दांत टूटे", "दांत टूट", "टूट", "धक्का", "चोट", "मुक्का", "चपटा", "अरे!", "हे!"])
        need_bgm = need_song or need_punch or any(
            k in emotion for k in ["सैड", "लव स्टोरी", "फ़नी", "तीव्र"]
        )

        if need_song:
            mode = "song_track"
            reason = "गाने/लिरिक्स का पल — मुख्य गाना व बीट तालमेल ज़रूरी"
        elif "सैड" in emotion:
            mode = "sad_bgm_soft"
            reason = "गहरा सैड भाव — धीमा सैड BGM संवाद से नीचे"
        elif "लव स्टोरी" in emotion:
            mode = "love_bgm_tender"
            reason = "लव/रोमांटिक पल — नर्म बैकग्राउंड धुन"
        elif "फ़नी" in emotion:
            mode = "comedy_cue_light"
            reason = "कॉमेडी/पंच पल — हल्का साउंड-क्यू व टाइमिंग"
        elif "तीव्र" in emotion or need_punch:
            mode = "tense_punch_cue"
            reason = "तीव्र मोड़/पंच — सटीक इम्पैक्ट क्यू"
        else:
            mode = "clean_voice_only"
            reason = "शांत/सामान्य संवाद — बिना BGM/गाने ठूंसे साफ़ आवाज़"

        return {
            "mode": mode,
            "bgm_enabled": bool(need_bgm),
            "song_enabled": bool(need_song),
            "punch_cue": bool(need_punch),
            "reason": reason,
        }

    def _decide_actions_and_bg(self, text: str, emotion: str, duration_ms: int) -> Tuple[List[str], Dict[str, object]]:
        low = text.lower()
        actions: List[str] = ["तय पात्रों के चेहरे के भाव व लिप-सिंक (शक्ल/कपड़े/आवाज़ वही)"]

        if any(k in low for k in ["मुक्का", "चपटा", "पिचक", "टूट", "punch", "flat"]):
            actions.append("चेहरे पर रिएक्शन (चपटा होना/झटका/रिकवरी) — पात्र की पहचान वही")
        if any(k in low for k in ["पानी पिए", "पानी पी", "गिलास", "पीता", "पीती"]):
            actions.append("पानी पीने की हरकत (गिलास उठाना, घूँट, गले की हलचल)")
        if any(k in low for k in ["खाना खाए", "खाना खा", "रोटी", "निवाला", "चबा"]):
            actions.append("खाना खाने की हरकत (निवाला, चबाने की गति, मुद्रा)")
        if any(k in low for k in ["पंखा", "पंखे", "कमरा", "गर्मी"]):
            actions.append("कमरे का माहौल व पंखे की गति")
        if any(k in low for k in ["चल", "दौड़", "जा", "आ", "उठ", "बैठ"]):
            actions.append("शरीर की स्वाभाविक चाल व मुद्रा परिवर्तन")

        if "गाना" in emotion:
            bg_type = "गाने के बोल व बीट के हिसाब से बदलता बैकग्राउंड/पेज"
            transition = "बीट/लाइन मोड़ पर तालमेल के साथ बदलाव"
        elif "सैड" in emotion or "लव स्टोरी" in emotion:
            bg_type = "भावना के अनुरूप गहरा या नर्म माहौल वाला बैकग्राउंड"
            transition = "धीमा व स्मूथ बदलाव"
        elif "फ़नी" in emotion:
            bg_type = "कॉमेडी पंच के मुताबिक सक्रिय बैकग्राउंड/रिएक्शन फ्रेम"
            transition = "पंच टाइमिंग पर सटीक कट"
        else:
            bg_type = "कहानी के माहौल के अनुरूप स्थिर/प्राकृतिक बैकग्राउंड"
            transition = "तभी बदलें जब सीन या स्थान का अर्थ बदले"

        visual_bg = {
            "background_mode": bg_type,
            "transition_rule": transition,
            "page_duration_ms": duration_ms,
            "page_duration_sec": round(duration_ms / 1000.0, 2),
        }
        return actions, visual_bg

    def think_and_plan(self, script_text: str) -> Dict[str, object]:
        chunks = self._split_script(script_text)
        if not chunks:
            return {"ok": False, "error": "स्क्रिप्ट खाली है।", "scenes": []}

        creative = self._generate_fresh_script_ideas(script_text)
        scenes: List[ScenePlan] = []
        cursor_ms = 0
        lock_dict = asdict(self.identity)
        cast_dicts = [asdict(c) for c in self.cast[:3]]

        for idx, seg in enumerate(chunks, start=1):
            emotion, intensity, wpm = self._detect_emotion_and_pace(seg)
            reaction_mode = self._detect_reaction_mode(seg, emotion)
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
                    character_lock=dict(lock_dict),
                )
            )
            cursor_ms = end_ms

        for i in range(1, len(scenes)):
            if scenes[i].start_ms != scenes[i - 1].end_ms:
                return {
                    "ok": False,
                    "error": f"सीन {scenes[i].scene_id} पर टाइमकोड निरंतरता टूटी है।",
                    "scenes": [],
                }

        return {
            "ok": True,
            "brand": "REDX",
            "total_scenes": len(scenes),
            "total_duration_ms": cursor_ms,
            "estimated_minutes": round(cursor_ms / 60_000.0, 2),
            "target_minutes_range": [10, 20],
            "character_lock": lock_dict,
            "main_cast": cast_dicts,
            "creative_direction": creative,
            "follow_up_question": creative["follow_up_question"],
            "scenes": [asdict(s) for s in scenes],
        }
