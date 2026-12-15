import json
import os
import re
import time
import urllib.error
import urllib.request


class CharacterLock:
    def __init__(self, name="मुख्य पात्र", outfit="", look="", voice_style="", photo_ref=""):
        self.name = name
        self.outfit = outfit
        self.look = look
        self.voice_style = voice_style
        self.photo_ref = photo_ref

    def to_dict(self):
        return {
            "name": self.name,
            "outfit": self.outfit,
            "look": self.look,
            "voice_style": self.voice_style,
            "photo_ref": self.photo_ref,
        }

    @classmethod
    def from_dict(cls, d: dict):
        d = d if isinstance(d, dict) else {}
        return cls(
            name=str(d.get("name") or "मुख्य पात्र"),
            outfit=str(d.get("outfit") or "तय पोशाक (बदलेगी नहीं)"),
            look=str(d.get("look") or "तय चेहरा व हुलिया (बदलेगा नहीं)"),
            voice_style=str(d.get("voice_style") or "स्पष्ट व स्वाभाविक आवाज़"),
            photo_ref=str(d.get("photo_ref") or ""),
        )


class SceneBlock:
    def __init__(
        self,
        scene_number,
        beat,
        speaker,
        emotion,
        reaction,
        motion_cue,
        smooth_curve,
        bgm_cue,
        duration_ms=4500,
        start_ms=0,
        end_ms=4500,
        voice_tone="स्पष्ट व स्वाभाविक आवाज़",
    ):
        self.scene_number = scene_number
        self.beat = beat
        self.speaker = speaker
        self.emotion = emotion
        self.reaction = reaction
        self.motion_cue = motion_cue
        self.smooth_curve = smooth_curve
        self.bgm_cue = bgm_cue
        self.duration_ms = duration_ms
        self.start_ms = start_ms
        self.end_ms = end_ms
        self.voice_tone = voice_tone

    def _format_tc(self):
        s_sec = max(0, int(self.start_ms) // 1000)
        e_sec = max(s_sec, int(self.end_ms) // 1000)
        return f"{s_sec // 60:02d}:{s_sec % 60:02d} - {e_sec // 60:02d}:{e_sec % 60:02d}"

    def to_dict(self):
        return {
            "scene_number": self.scene_number,
            "scene_id": self.scene_number,
            "beat": self.beat,
            "script_segment": self.beat,
            "speaker": self.speaker,
            "speaker_mode": "solo_lead",
            "active_speakers": [self.speaker],
            "emotion": self.emotion,
            "category": self.emotion,
            "reaction": self.reaction,
            "reaction_style": self.reaction,
            "motion_cue": self.motion_cue,
            "action_cues": [self.motion_cue, self.reaction],
            "smooth_curve": self.smooth_curve,
            "bgm_cue": self.bgm_cue,
            "bgm_reaction": self.bgm_cue,
            "bgm_active_behavior": f"{self.bgm_cue} | {self.reaction}",
            "voice_tone": self.voice_tone,
            "duration_ms": self.duration_ms,
            "start_ms": self.start_ms,
            "end_ms": self.end_ms,
            "timecode": self._format_tc(),
            "audio_decision": {
                "mode": "locked_voice_sync",
                "bgm_enabled": True,
                "punch_cue": "झटका" in self.emotion or "टकराव" in self.emotion,
            },
            "visual_and_bg": {
                "background_mode": "सीन के अनुसार माहौल",
                "transition_rule": "सीन/स्थान बदलने पर ही बदलाव",
            },
        }


class AnimationFeatureEngine:
    """
    एनिमेशन का कोर बेस:
    किसी भी टेक्स्ट या स्क्रिप्ट को बिना कृत्रिम लिमिट के सीन-सीक्वेंस में बदलता है
    और समय के हिसाब से सक्रिय सीन व मोशन स्टेट बताता है।
    """

    def build_sequence(self, text: str, locked_photo: str = "", character_lock: dict = None) -> dict:
        raw = str(text or "").strip()
        parts = [p.strip() for p in re.split(r"[\n।.!?]+", raw) if p.strip()]
        if not parts:
            parts = [raw or "शुरुआती एनिमेशन सीन"]

        cursor_ms = 0
        items = []
        for idx, line in enumerate(parts, start=1):
            dur_ms = max(2500, len(line) * 85 + 2000)
            st_ms = cursor_ms
            en_ms = st_ms + dur_ms
            cursor_ms = en_ms

            low = line.lower()
            if any(k in low for k in ("बाल", "हवा", "लहरा", "hair", "wind")):
                motion = "बालों का स्मूथ लहराव व सिर की हल्की गति"
                curve = "sine_wave_smooth"
            elif any(k in low for k in ("चल", "कदम", "भाग", "मुड़", "walk", "run", "turn")):
                motion = "कदमों की स्मूथ चाल व शरीर का संतुलन"
                curve = "ease_in_out_quint"
            elif any(k in low for k in ("हाथ", "इशारा", "झटका", "punch", "hit", "shock")):
                motion = "हाथ का सटीक इशारा व तुरंत रिएक्शन"
                curve = "cubic_bezier_punch"
            else:
                motion = "चेहरे के भाव, आँखों की गति और लिप-सिंक का सहज तालमेल"
                curve = "ease_in_out_quad"

            items.append(
                {
                    "scene": idx,
                    "text": line,
                    "start_ms": st_ms,
                    "end_ms": en_ms,
                    "duration_ms": dur_ms,
                    "motion": motion,
                    "curve": curve,
                    "photo": locked_photo,
                }
            )

        return {
            "total_scenes": len(items),
            "total_ms": cursor_ms,
            "locked_photo": locked_photo,
            "character_lock": character_lock or {},
            "sequence": items,
        }

    def get_scene_at_ms(self, sequence_pack: dict, elapsed_ms: int) -> dict:
        seq = list((sequence_pack or {}).get("sequence") or [])
        if not seq:
            return {}
        t = max(0, int(elapsed_ms))
        for item in seq:
            if item["start_ms"] <= t < item["end_ms"]:
                return item
        return seq[-1]


class RedxBrain:
    """
    REDX का मज़बूत दिमाग:
    - हर सवाल और बात का सीधा, साफ और स्वाभाविक जवाब देता है।
    - पिछली बातचीत, मोड़/बदलाव और किरदार लॉक को संभालता है।
    - स्क्रिप्ट/सीन के लिए सीन प्लान और एनिमेशन सीक्वेंस तैयार करता है।
    """

    def __init__(
        self,
        memory_path=None,
        api_key: str = "",
        model: str = "gemini-2.5-flash",
        endpoint: str = "",
    ):
        self.memory_path = memory_path or "redx_brain_memory.json"
        self.api_key = str(api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
        self.model = str(model or os.environ.get("REDX_GEMINI_MODEL") or "gemini-2.5-flash").strip()
        self.endpoint = str(endpoint or os.environ.get("REDX_LLM_ENDPOINT") or "").strip()
        self.animation_engine = AnimationFeatureEngine()

        self.locked_photo = ""
        self.characters = [
            CharacterLock("पात्र 1", "तय पोशाक (बदलेगी नहीं)", "तय चेहरा व हुलिया (बदलेगा नहीं)", "स्पष्ट व स्वाभाविक आवाज़"),
            CharacterLock("पात्र 2", "तय पोशाक (बदलेगी नहीं)", "तय चेहरा व हुलिया (बदलेगा नहीं)", "तीखा व बदलता भाव"),
        ]
        self.history = []
        self._load_memory()
        if not self.api_key:
            self.api_key = self._load_key_from_assets()

    def _load_key_from_assets(self) -> str:
        candidates = [
            os.path.join(os.getcwd(), "assets", "gemini_key.txt"),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "gemini_key.txt"),
            "assets/gemini_key.txt",
        ]
        for p in candidates:
            try:
                if p and os.path.isfile(p):
                    with open(p, "r", encoding="utf-8") as f:
                        val = f.read().strip()
                    if val:
                        return val
            except Exception:
                pass
        return ""

    def _load_memory(self):
        try:
            if self.memory_path and os.path.exists(self.memory_path):
                with open(self.memory_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self.locked_photo = str(data.get("locked_photo") or "")
                    self.history = list(data.get("history") or [])[-80:]
                    raw_chars = list(data.get("characters") or [])[:3]
                    if raw_chars:
                        self.characters = [CharacterLock.from_dict(c) for c in raw_chars]
        except Exception:
            pass

    def _save_memory(self):
        try:
            if not self.memory_path:
                return
            parent = os.path.dirname(os.path.abspath(self.memory_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(self.memory_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "locked_photo": self.locked_photo,
                        "characters": [c.to_dict() for c in self.characters[:3]],
                        "history": self.history[-80:],
                        "updated_at": int(time.time()),
                    },
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
        except Exception:
            pass

    def lock_photo(self, photo_path: str):
        p = str(photo_path or "").strip()
        if p:
            self.locked_photo = p
            if self.characters:
                self.characters[0].photo_ref = p
            self._save_memory()

    def build_animation_sequence(self, text: str) -> dict:
        lock_dict = self.characters[0].to_dict() if self.characters else {}
        return self.animation_engine.build_sequence(
            text=text,
            locked_photo=self.locked_photo,
            character_lock=lock_dict,
        )

    def _build_system_prompt(self) -> str:
        char_summary = ", ".join(
            f"{c.name} ({c.look}, {c.outfit}, आवाज़: {c.voice_style})"
            for c in self.characters[:3]
        )
        lock_status = (
            f"लॉक फ़ोटो मौजूद है ({os.path.basename(self.locked_photo)})"
            if self.locked_photo
            else "कोई फ़ोटो लॉक नहीं है"
        )
        return (
            "तुम REDX हो—एक तेज़, सीधा और भरोसेमंद दिमाग। "
            "यूज़र जिस भाषा में बात करे (हिंदी या Hinglish), उसी में सीधा और स्पष्ट जवाब दो। "
            "अगर कोई सीधा सवाल या सामान्य बात हो, तो बिना घुमाए उसका सीधा जवाब दो। "
            "अगर स्क्रिप्ट, सीन या एनिमेशन की बात हो, तो भाव, हरकत, रिएक्शन और सीन-फ्लो के हिसाब से मदद करो। "
            f"पात्र जानकारी: {char_summary}। {lock_status}।"
        )

    def _call_llm(self, prompt: str) -> str:
        if not self.api_key and not self.endpoint:
            return ""

        contents = []
        for item in self.history[-12:]:
            u_txt = str(item.get("input") or "").strip()
            a_txt = str(item.get("reply") or "").strip()
            if u_txt:
                contents.append({"role": "user", "parts": [{"text": u_txt}]})
            if a_txt:
                contents.append({"role": "model", "parts": [{"text": a_txt}]})
        contents.append({"role": "user", "parts": [{"text": prompt}]})

        payload = {
            "system_instruction": {"parts": [{"text": self._build_system_prompt()}]},
            "contents": contents,
            "generationConfig": {
                "temperature": 0.75,
            },
        }

        if self.endpoint:
            url = self.endpoint
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            body = json.dumps(
                {"prompt": prompt, "model": self.model, "history": contents[-14:]},
                ensure_ascii=False,
            ).encode("utf-8")
        else:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{self.model}:generateContent?key={self.api_key}"
            )
            headers = {"Content-Type": "application/json"}
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw_resp = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw_resp)
            if isinstance(data, dict):
                if isinstance(data.get("reply"), str) and data["reply"].strip():
                    return data["reply"].strip()
                if isinstance(data.get("text"), str) and data["text"].strip():
                    return data["text"].strip()
                candidates = data.get("candidates") or []
                if candidates:
                    parts = ((candidates[0].get("content") or {}).get("parts")) or []
                    texts = [str(p.get("text") or "") for p in parts if isinstance(p, dict) and p.get("text")]
                    combined = "".join(texts).strip()
                    if combined:
                        return combined
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, Exception):
            return ""
        return ""

    def _understand_beat(self, line_text: str, index: int = 1) -> dict:
        raw = str(line_text or "").strip()
        low = raw.lower()

        twist = any(
            k in low
            for k in (
                "मजा नहीं", "मज़ा नहीं", "बदल", "चेंज", "मोड़", "ट्विस्ट",
                "twist", "change", "नया", "खुद से", "फिर वही",
            )
        )

        if any(k in low for k in ("बाल लहरा", "हवा", "लहरा", "hair", "wind")):
            motion_cue = "बालों का स्मूथ लहराव व सिर की हल्की गति"
            smooth_curve = "sine_wave_smooth"
        elif any(k in low for k in ("बाल में हाथ", "हाथ फेर", "बालों में", "run hand", "touch hair")):
            motion_cue = "बालों में हाथ फेरने की सहज व बिना झटके वाली चाल"
            smooth_curve = "cubic_bezier_smooth"
        elif any(k in low for k in ("हाथ", "इशारा", "कदम", "चल", "मुड़", "hand", "walk", "turn")):
            motion_cue = "हाथ और शरीर की स्मूथ मूवमेंट"
            smooth_curve = "ease_in_out_quint"
        else:
            motion_cue = "चेहरे के भाव, आँखों की गति और लिप-सिंक का सहज तालमेल"
            smooth_curve = "ease_in_out_quad"

        if any(k in low for k in ("मुक्का", "चपटा", "मार", "टक्कर", "झटका", "गुस्सा", "रोस्ट", "punch", "hit")):
            emotion = "तीखा टकराव व झटका"
            reaction = "अचानक रिएक्शन, तीखा भाव और तुरंत रिकवरी"
            bgm_cue = "इम्पैक्ट बीट + बैकग्राउंड"
            voice_tone = "तीखी व कसी आवाज़"
        elif any(k in low for k in ("दर्द", "गम", "उदास", "आँसू", "सैड", "अकेला", "sad", "emotional", "इमोशन")):
            emotion = "गहरा इमोशन"
            reaction = "संजीदा भाव और शब्दों में स्वाभाविक ठहराव"
            bgm_cue = "सॉफ्ट इमोशनल बैकग्राउंड"
            voice_tone = "धीमी व भावुक आवाज़"
        elif any(k in low for k in ("मज़ाक", "मजाक", "हंसी", "कॉमेडी", "joke", "funny", "comedy", "पागल")):
            emotion = "अचानक पलटने वाला मज़ाक"
            reaction = "गंभीर चेहरे के बीच तीखा या मज़ेदार पलटाव"
            bgm_cue = "हल्का सस्पेंस व कॉमिक पंच"
            voice_tone = "चुटीली व स्वाभाविक आवाज़"
        else:
            emotion = "स्वाभाविक सीन"
            reaction = "संवाद के अनुसार भाव और मुद्रा में बदलाव"
            bgm_cue = "सीन के अनुसार हल्का बैकग्राउंड"
            voice_tone = "स्पष्ट व स्वाभाविक आवाज़"

        duration_ms = max(3500, len(raw) * 90 + 2500)
        char_names = [c.name for c in self.characters[:3]] or ["पात्र 1", "पात्र 2"]
        speaker_name = char_names[(index - 1) % len(char_names)]

        return {
            "beat": raw,
            "speaker": speaker_name,
            "emotion": emotion,
            "reaction": reaction,
            "motion_cue": motion_cue,
            "smooth_curve": smooth_curve,
            "bgm_cue": bgm_cue,
            "voice_tone": voice_tone,
            "twist": twist,
            "duration_ms": duration_ms,
        }

    def build_scene_plan(self, text: str) -> dict:
        raw = str(text or "").strip()
        beats = [b.strip() for b in re.split(r"[\n।.!?]+", raw) if b.strip()]
        if not beats:
            beats = [raw or "शुरुआती दृश्य"]

        scenes = []
        total_ms = 0
        for idx, b in enumerate(beats, start=1):
            info = self._understand_beat(b, index=idx)
            st_ms = total_ms
            dur_ms = info["duration_ms"]
            en_ms = st_ms + dur_ms
            total_ms = en_ms
            scenes.append(
                SceneBlock(
                    scene_number=idx,
                    beat=info["beat"],
                    speaker=info["speaker"],
                    emotion=info["emotion"],
                    reaction=info["reaction"],
                    motion_cue=info["motion_cue"],
                    smooth_curve=info["smooth_curve"],
                    bgm_cue=info["bgm_cue"],
                    duration_ms=dur_ms,
                    start_ms=st_ms,
                    end_ms=en_ms,
                    voice_tone=info["voice_tone"],
                ).to_dict()
            )

        est_minutes = max(10.0, round(total_ms / 60000.0 + 10.0, 1))
        cast_lock = {
            "locked_photo": self.locked_photo,
            "characters": [c.to_dict() for c in self.characters[:3]],
        }
        return {
            "ok": True,
            "brand": "REDX",
            "estimated_minutes": est_minutes,
            "total_duration_ms": total_ms,
            "cast_lock": cast_lock,
            "main_character_lock": cast_lock,
            "scenes": scenes,
        }

    def _fallback_reply(self, raw: str, low: str, first_info: dict) -> str:
        if low in ("hi", "hii", "hiii", "hello", "hey", "namaste", "नमस्ते", "हाय", "हेलो"):
            return "नमस्ते! सीधा बताओ, आज क्या करना है या किस सीन पर काम शुरू करें?"

        if any(
            p in low
            for p in (
                "tumhara naam kya", "tera naam kya", "apna naam bata", "naam kya hai",
                "तुम्हारा नाम क्या", "तेरा नाम क्या", "नाम क्या है", "who are you", "what is your name",
            )
        ):
            return "मेरा नाम REDX है। सीधा सवाल पूछो या सीन/स्क्रिप्ट दो, मैं उसी के हिसाब से जवाब दूँगा।"

        if any(p in low for p in ("kaise ho", "kya haal", "कैसे हो", "क्या हाल", "how are you")):
            return "मैं तैयार हूँ। तुम बताओ, आगे किस चीज़ पर काम करना है?"

        recent_inputs = [str(h.get("input") or "").strip() for h in self.history[-5:]]
        repeated = raw in recent_inputs

        if first_info.get("twist") or repeated:
            return (
                f"नया मोड़ लिया गया है: '{raw}'। अब इसे '{first_info['emotion']}' और "
                f"'{first_info['reaction']}' के साथ आगे बढ़ाते हैं।"
            )

        return (
            f"'{raw}' के लिए सीधा रुख: भाव '{first_info['emotion']}', आवाज़ '{first_info['voice_tone']}' "
            f"और हरकत '{first_info['motion_cue']}'।"
        )

    def reply(self, text: str) -> str:
        raw = str(text or "").strip()
        low = raw.lower()
        if not raw:
            return "सीधा बोलो, क्या करना है?"

        first_info = self._understand_beat(raw, index=1)
        llm_ans = self._call_llm(raw)
        final_ans = llm_ans or self._fallback_reply(raw, low, first_info)

        self.history.append({
            "input": raw,
            "reply": final_ans,
            "emotion": first_info["emotion"],
            "ts": int(time.time()),
        })
        self._save_memory()
        return final_ans
