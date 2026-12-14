from dataclasses import dataclass, field, asdict
import re
from typing import Dict, List, Tuple


@dataclass
class CharacterIdentity:
    name: str = "Main"
    voice_root: str = "एक ही कैरेक्टर की मुख्य आवाज़"
    outfit_lock: str = "तय कपड़े (बदलाव नहीं)"
    style_lock: str = "REDX मानव-शैली (कोई AI लेबल या AI लुक नहीं)"


@dataclass
class VoiceShift:
    at_ms: int
    tone_key: str        # loud, soft_slow, tender, comedy, rough, flip_twist
    tone_label: str      # ज़ोरदार, धीमा/नर्म, रोमांटिक/नर्म, कॉमेडी, रफ़, अचानक पलटने वाला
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
    voice_shifts: List[Dict[str, object]] = field(default_factory=list)
    audio_decision: Dict[str, object] = field(default_factory=dict)
    visual_and_bg: Dict[str, object] = field(default_factory=dict)
    action_cues: List[str] = field(default_factory=list)
    character_lock: Dict[str, str] = field(default_factory=dict)


class RedxAllInOneBrain:
    """
    REDX का ऑल-इन-वन दिमाग।
    पूरी स्क्रिप्ट से इमोशन, आवाज़ के तेवर, अचानक पलटने वाले मोड़,
    ज़रूरत पर BGM/गाना/पंच, रियलिस्टिक हरकत और बैकग्राउंड लंबाई तय करता है।
    """

    def __init__(self, identity: CharacterIdentity | None = None, base_wpm: float = 132.0):
        self.identity = identity or CharacterIdentity()
        self.base_wpm = max(75.0, float(base_wpm))

    @staticmethod
    def _format_tc(ms: int) -> str:
        sec, rem = divmod(max(0, int(ms)), 1000)
        hrs, rem_sec = divmod(sec, 3600)
        mins, secs = divmod(rem_sec, 60)
        return f"{hrs:02d}:{mins:02d}:{secs:02d},{rem:03d}"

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
        if any(k in low for k in ["मज़ाक", "हंसी", "कॉमेडी", "फ़नी", "चुटकुला", "पागल", "पंच", "खिल्ली"]):
            return "फ़नी / कॉमेडी", "तेज़-चंचल", 148.0
        if any(k in low for k in ["गुस्सा", "गुस्से", "झल्लाहट", "तल्ख़", "क्यों", "बर्दाश्त", "खतरनाक"]):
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
            elif any(k in low for k in ["गुस्सा", "क्यों", "नहीं", "खतरनाक", "बंद", "सुनो"]) or "!" in seg:
                tone_key = "loud"
                tone_label = "ज़ोरदार / कड़क आवाज़"
            elif any(k in low for k in ["धीमे", "धीरे", "आंसू", "दर्द", "अकेला", "याद", "दिल"]):
                tone_key = "soft_slow"
                tone_label = "धीमी / दबी हुई भावुक आवाज़"
            elif any(k in low for k in ["प्यार", "इश्क़", "लव", "नर्म", "सॉफ्ट", "मीठा"]):
                tone_key = "tender"
                tone_label = "नर्म / रोमांटिक आवाज़"
            elif any(k in low for k in ["मज़ाक", "हंसी", "फ़नी", "कॉमेडी", "चुटकुला", "मज़ा"]):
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
        """
        जहाँ सच में ज़रूरत हो वहीं गाना / BGM / पंच साउंड दे;
        शांत या सामान्य संवाद में बेवजह ठूंसे नहीं।
        """
        low = text.lower()
        need_song = "गाना" in emotion or any(k in low for k in ["गाना", "गीत", "लिरिक्स", "धुन"])
        need_punch = any(k in low for k in ["पंच", "दांत टूटे", "दांत टूट", "टूट", "धक्का", "चोट", "अरे!", "हे!"])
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
        actions: List[str] = ["रियलिस्टिक चेहरे के भाव व लिप-सिंक"]

        if any(k in low for k in ["पानी पिए", "पानी पी", "गिलास", "पीता", "पीती"]):
            actions.append("रियलिस्टिक पानी पीने की हरकत (गिलास उठाना, घूँट, गले की हलचल)")
        if any(k in low for k in ["खाना खाए", "खाना खा", "रोटी", "निवाला", "चबा"]):
            actions.append("रियलिस्टिक खाना खाने की हरकत (निवाला, चबाने की गति, मुद्रा)")
        if any(k in low for k in ["दांत टूटे", "दांत टूट", "दाँत टूटे", "दाँत टूट"]):
            actions.append("दांत टूटने का तीव्र रियलिस्टिक रिएक्शन व दर्द/चौंक का भाव")
        if any(k in low for k in ["पंखा", "पंखे", "कमरा", "गर्मी"]):
            actions.append("कमरे का माहौल व पंखे की रियलिस्टिक गति")
        if any(k in low for k in ["कपड़े", "कपड़े", "शर्ट", "हुलिया"]):
            actions.append("तय कपड़ों व रियलिस्टिक सिलवट/मोशन के साथ निरंतरता")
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

        scenes: List[ScenePlan] = []
        cursor_ms = 0
        lock_dict = asdict(self.identity)

        for idx, seg in enumerate(chunks, start=1):
            emotion, intensity, wpm = self._detect_emotion_and_pace(seg)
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
                    voice_shifts=shifts,
                    audio_decision=audio_dec,
                    visual_and_bg=bg_info,
                    action_cues=actions,
                    character_lock=dict(lock_dict),
                )
            )
            cursor_ms = end_ms

        # कड़ा वैलिडेशन: टाइमलाइन में कोई अंतर या ओवरलैप नहीं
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
            "character_lock": lock_dict,
            "scenes": [asdict(s) for s in scenes],
        }
