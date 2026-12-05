from datetime import datetime, timedelta, timezone
import difflib
import hashlib
import os
import re
from redx_chip import RedxChip


class RedxBrain:
    def __init__(self):
        self.last_media_path = ""
        self.last_media_name = ""
        self.last_media_kind = ""
        self.memory_notes = []
        self.conversation_history = []
        self.last_script = ""
        # पूरे प्रोजेक्ट के दौरान पात्रों की आवाज़ और रूप-रंग स्थायी रखने के लिए लॉक रजिस्ट्री
        self.character_registry = {}
        self.scene_environment_lock = ""

    def set_media(self, path="", name="", kind=""):
        if path:
            self.last_media_path = str(path).strip()
        if kind:
            self.last_media_kind = RedxChip.sanitize_text(kind).strip()
        if name:
            self.last_media_name = RedxChip.clean_media_name(name)
        elif self.last_media_path:
            self.last_media_name = RedxChip.clean_media_name(os.path.basename(self.last_media_path))

    def clear_media(self):
        self.last_media_path = ""
        self.last_media_name = ""
        self.last_media_kind = ""

    def reset_project_locks(self):
        self.character_registry = {}
        self.scene_environment_lock = ""

    def remember(self, note):
        clean = " ".join(RedxChip.sanitize_text(note).split()).strip()
        if clean and len(clean) > 1:
            if not self.memory_notes or self.memory_notes[-1] != clean:
                self.memory_notes.append(clean)
                self.memory_notes = self.memory_notes[-250:]

    def _now_ist(self):
        try:
            ist = timezone(timedelta(hours=5, minutes=30))
            return datetime.now(ist)
        except Exception:
            return datetime.now()

    def _normalize_hinglish(self, raw_text):
        txt = RedxChip.sanitize_text(raw_text).strip()
        if not txt:
            return ""
        mapping = {
            "hi": "नमस्ते",
            "hello": "नमस्ते",
            "namaste": "नमस्ते",
            "kaise": "कैसे",
            "kya": "क्या",
            "kyun": "क्यों",
            "kyu": "क्यों",
            "kahan": "कहाँ",
            "kaha": "कहाँ",
            "kab": "कब",
            "kitne": "कितने",
            "baje": "बजे",
            "time": "समय",
            "samay": "समय",
            "trending": "ट्रेंडिंग",
            "trend": "ट्रेंडिंग",
            "duniya": "दुनिया",
            "sach": "सच",
            "batao": "बताओ",
            "kahani": "कहानी",
            "story": "कहानी",
            "script": "स्क्रिप्ट",
            "scene": "सीन",
            "scenes": "सीन",
            "character": "पात्र",
            "characters": "पात्र",
            "voice": "आवाज़",
            "aawaz": "आवाज़",
            "awaz": "आवाज़",
            "animation": "एनीमेशन",
            "anim": "एनीमेशन",
            "bgm": "बीजीएम",
            "music": "संगीत",
            "light": "लाइटिंग",
            "lighting": "लाइटिंग",
            "background": "बैकग्राउंड",
            "editing": "एडिटिंग",
            "edit": "एडिट",
            "ghanta": "घंटा",
            "ghante": "घंटे",
            "hour": "घंटा",
            "hours": "घंटे",
        }
        tokens = re.findall(r"[A-Za-z0-9\u0900-\u097F]+|[^\w\s]", txt[:4500])
        keys = list(mapping.keys())
        out = []
        for tok in tokens:
            low = tok.lower()
            if low in mapping:
                out.append(mapping[low])
            elif low.isascii() and len(low) >= 4 and low.isalpha():
                match = difflib.get_close_matches(low, keys, n=1, cutoff=0.80)
                out.append(mapping[match[0]] if match else tok)
            else:
                out.append(tok)
        return " ".join(out).replace(" ,", ",").replace(" .", ".").replace(" ?", "?")

    def _answer_direct_questions(self, text):
        low = (text or "").lower().strip()
        words = set(re.findall(r"[A-Za-z0-9\u0900-\u097F]+", low))

        if any(k in low for k in ("कितने बजे", "समय क्या", "टाइम क्या", "क्या टाइम", "आज तारीख", "आज कौन सा दिन")) or (
            {"time", "samay", "baje"} & words and any(q in words for q in ("kya", "kitne", "batao", "what"))
        ):
            now = self._now_ist()
            return f"अभी समय {now.strftime('%I:%M %p')} (IST) और तारीख {now.strftime('%d-%m-%Y')} है।"

        if "ट्रेंडिंग" in low or "trending" in words or ("दुनिया" in low and ("क्या चल रहा" in low or "क्या है" in low)):
            return (
                "अभी मेरे पास लाइव इंटरनेट सर्च नहीं जुड़ा है, इसलिए इस पल की लाइव ट्रेंडिंग लिस्ट नहीं गढ़ूँगा। "
                "लेकिन वीडियो/एनीमेशन में इमोशनल स्टोरीटेलिंग, दमदार वॉइस-ओवर और साफ़ सीन कट्स हमेशा सबसे ज़्यादा चलते हैं। "
                "किसी खास टॉपिक पर कहानी या स्क्रिप्ट बनानी हो तो बताओ।"
            )

        if any(k in low for k in ("तुम कौन", "आप कौन", "क्या कर सकते", "तुम्हारी ताकत", "कैसे काम करते")):
            return (
                "मैं REDX का प्रोडक्शन और एडिटिंग दिमाग हूँ। मैं तुम्हारी कहानी/स्क्रिप्ट से पात्रों की पक्की आवाज़ लॉक करता हूँ, "
                "कौन कब बोलेगा यह तय करता हूँ, आंगड़ा/हाव-भाव, बैकग्राउंड, लाइटिंग, बीजीएम और आगे के एडिटिंग इंजन के लिए "
                "पूरा सीन-बाय-सीन ब्लूप्रिंट बनाता हूँ—और सामान्य सवालों के सीधे जवाब भी देता हूँ।"
            )
        return None

    def _detect_mood(self, text):
        low = (text or "").lower()
        if any(w in low for w in ("दर्द", "दुख", "दुखी", "छोड़", "गए", "याद", "आंसू", "रोना", "अकेला", "dard", "sad")):
            return "emotional"
        if any(w in low for w in ("कॉमेडी", "हंसी", "मज़ाक", "मस्ती", "रोस्ट", "funny", "comedy", "roast")):
            return "funny"
        if any(w in low for w in ("सस्पेंस", "रहस्य", "खतरा", "लड़ाई", "एक्शन", "thriller", "suspense", "action")):
            return "thriller"
        return "general"

    def _detect_environment(self, text):
        low = (text or "").lower()
        if any(w in low for w in ("रात", "चाँद", "अंधेरा", "night", "dark")):
            env = "रात का शांत माहौल, हल्की नीली/चाँदनी लाइटिंग और गहरी छाया"
        elif any(w in low for w in ("बारिश", "बरसात", "बादल", "rain", "storm")):
            env = "बारिश व भीगा हुआ बैकग्राउंड, ठंडी टोन और नर्म डिफ्यूज़ लाइटिंग"
        elif any(w in low for w in ("सुबह", "सवेरा", "धूप", "morning", "sunrise")):
            env = "सुबह की सुनहरी धूप, ताज़ा और उजला बैकग्राउंड"
        elif any(w in low for w in ("शाम", "सूरज ढल", "evening", "sunset")):
            env = "शाम की नारंगी/गर्म रोशनी, ढलते सूरज का बैकग्राउंड"
        elif any(w in low for w in ("गाँव", "खेत", "कुआँ", "village", "farm")):
            env = "गाँव व प्रकृति का खुला बैकग्राउंड, प्राकृतिक दिन की रोशनी"
        elif any(w in low for w in ("घर", "कमरा", "ऑफिस", "room", "home")):
            env = "इनडोर कमरे का बैकग्राउंड, एक दिशा से आती विंडो/लैंप लाइटिंग"
        else:
            env = self.scene_environment_lock or "कहानी के मूड के अनुरूप साफ़ और सुसंगत बैकग्राउंड व संतुलित लाइटिंग"
        self.scene_environment_lock = env
        return env

    def _lock_character_voice(self, name, role_hint=""):
        clean_name = RedxChip.sanitize_text(name).strip()
        if not clean_name:
            clean_name = "कहानीकार"
        if clean_name in self.character_registry:
            return self.character_registry[clean_name]

        digest = int(hashlib.md5(clean_name.encode("utf-8")).hexdigest()[:6], 16)
        voice_profiles = [
            ("VOICE-01 (गहरी, शांत और संवेदनशील आवाज़ | पिच: -1)", "धीमी चाल, संयमित हाथ के इशारे, आँखों में गहरा भाव"),
            ("VOICE-02 (स्पष्ट, ऊर्जावान और तेज़ आवाज़ | पिच: +1)", "चुस्त बॉडी लैंग्वेज, स्पष्ट चेहरे के हाव-भाव, सक्रिय मुद्रा"),
            ("VOICE-03 (नर्म, आत्मीय और सहज आवाज़ | पिच: 0)", "स्वाभाविक झुकाव, हल्की मुस्कान या सहानुभूति भरा आंगड़ा"),
            ("VOICE-04 (दमदार, गंभीर और प्रभावशाली आवाज़ | पिच: -2)", "सीधा खड़ा रहना, कम लेकिन वजनदार हाथ का इशारा"),
        ]
        v_tag, posture = voice_profiles[digest % len(voice_profiles)]
        profile = {
            "name": clean_name,
            "voice_lock": v_tag,
            "posture_lock": posture,
            "role": role_hint or "मुख्य पात्र",
        }
        self.character_registry[clean_name] = profile
        return profile

    def _extract_dialogue_turns(self, text):
        turns = []
        raw_lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
        for ln in raw_lines:
            m = re.match(r"^([A-Za-z\u0900-\u097F][A-Za-z0-9\u0900-\u097F _]{0,22})\s*[:\-]\s*(.+)$", ln)
            if m:
                spk = m.group(1).strip()
                dlg = m.group(2).strip()
                prof = self._lock_character_voice(spk, role_hint="संवाद पात्र")
                turns.append((prof["name"], prof["voice_lock"], prof["posture_lock"], dlg))

        if turns:
            return turns[:12]

        # यदि संवाद नाम से नहीं लिखे गए हैं, तो वाक्यों को मुख्य पात्र/कहानीकार की क्रमबद्ध पंक्तियों में बाँटें
        sentences = [s.strip() for s in re.split(r"[.!?\n।]+", (text or "")[:3500]) if s.strip()]
        narrator = self._lock_character_voice("मुख्य पात्र / कहानीकार", role_hint="मुख्य आवाज़")
        for idx, sent in enumerate(sentences[:8], start=1):
            turns.append((narrator["name"], narrator["voice_lock"], narrator["posture_lock"], sent))
        return turns

    def _extract_duration_hours(self, text):
        m = re.search(r"(\d+)\s*(?:घंटे|घंटा|hr|hrs|hour|hours|ghante|ghanta)", (text or "").lower())
        if m:
            return max(1, min(6, int(m.group(1))))
        return None

    def _detect_production_request(self, text):
        low = (text or "").lower()
        has_kw = any(
            k in low
            for k in (
                "सीन", "scene", "एनीमेशन", "animation", "बीजीएम", "bgm",
                "लाइटिंग", "lighting", "बैकग्राउंड", "background", "एडिटिंग",
                "editing", "एडिट", "edit", "प्लान", "plan", "टाइमलाइन",
                "स्क्रिप्ट", "script", "पात्र", "आवाज़", "आंगड़ा", "बोल",
            )
        )
        hrs = self._extract_duration_hours(low)
        is_long_script = len((text or "").strip()) >= 140 or ("\n" in (text or "").strip())
        return has_kw or (hrs is not None) or is_long_script, hrs

    def build_editing_manifest(self, text, hrs=None):
        """आगे जुड़ने वाले वीडियो एडिटिंग और एनीमेशन इंजन के लिए पक्का डेटा स्ट्रक्चर"""
        mood = self._detect_mood(text)
        env = self._detect_environment(text)
        turns = self._extract_dialogue_turns(text)
        target_hrs = hrs or 1
        scenes = []
        sec_cursor = 0
        for idx, (spk, v_lock, posture, dlg) in enumerate(turns, start=1):
            dur = max(4, min(25, max(5, len(dlg) // 8)))
            scenes.append(
                {
                    "scene_no": idx,
                    "start_sec": sec_cursor,
                    "duration_sec": dur,
                    "speaker": spk,
                    "voice_lock": v_lock,
                    "body_language": posture,
                    "dialogue": dlg,
                    "background_lighting": env,
                    "bgm_duck_db": -18 if mood == "emotional" else -16,
                    "transition": "cross_dissolve" if mood == "emotional" else "clean_cut",
                }
            )
            sec_cursor += dur
        return {
            "target_hours": target_hrs,
            "mood": mood,
            "environment": env,
            "characters": list(self.character_registry.values()),
            "scenes": scenes,
        }

    def _format_director_blueprint(self, text, hrs, mood):
        manifest = self.build_editing_manifest(text, hrs=hrs)
        target_hrs = manifest["target_hours"]
        env = manifest["environment"]
        chars = manifest["characters"]
        scenes = manifest["scenes"]

        if target_hrs >= 2:
            timeline = (
                f"0-30 मि. (पात्र व माहौल) | 30-60 मि. (मुख्य मोड़) | "
                f"60-90 मि. (भावनात्मक गहराई) | 90-{target_hrs*60} मि. (क्लाइमेक्स व अंत)"
            )
        else:
            timeline = (
                "0-15 मि. (शुरुआत व माहौल) | 15-30 मि. (मुख्य घटना) | "
                "30-45 मि. (भावनात्मक मोड़) | 45-60 मि. (निष्कर्ष)"
            )

        if mood == "emotional":
            bgm_rule = "धीमा पियानो/स्ट्रिंग बीजीएम (-18 dB), संवाद के बीच 0.8 सेकंड का शांत विराम"
            edit_rule = "स्मूथ क्रॉस-डिसॉल्व, इमोशनल लाइन पर हल्का क्लोज़-अप ज़ूम"
        elif mood == "funny":
            bgm_rule = "हल्की ताल वाला बीजीएम (-16 dB), पंचलाइन के बाद तेज़ रिएक्शन कट"
            edit_rule = "टाइम-सिंक कट्स, रिएक्शन हाइलाइट और चुस्त पेसिंग"
        elif mood == "thriller":
            bgm_rule = "सस्पेंस बीजीएम (-16 dB), तनाव बढ़ने पर लो-हिट साउंड इफ़ेक्ट"
            edit_rule = "रिदम कट्स, अचानक एंगल शिफ्ट और कसा हुआ टाइमिंग"
        else:
            bgm_rule = "संतुलित बीजीएम (-16 dB), हर पात्र की आवाज़ एकदम साफ़"
            edit_rule = "साफ़ सीन कट्स, एकसमान रंग टोन और संतुलित आवाज़"

        out = [
            f"REDX डायरेक्टर व एडिटिंग ब्लूप्रिंट ({target_hrs} घंटा प्लान):",
            f"1. कुल पात्र ({len(chars)}) व स्थायी आवाज़ लॉक (पूरी वीडियो में नहीं बदलेगी):",
        ]
        for c in chars[:6]:
            out.append(f"* {c['name']}: {c['voice_lock']} | आंगड़ा: {c['posture_lock']}")

        out.append("2. कौन कब बोलेगा (सीन-बाय-सीन क्यू व आंगड़ा):")
        for sc in scenes[:6]:
            short_dlg = sc["dialogue"] if len(sc["dialogue"]) <= 54 else sc["dialogue"][:51] + "..."
            out.append(
                f"* सीन {sc['scene_no']} ({sc['start_sec']}s-{sc['start_sec']+sc['duration_sec']}s) "
                f"[{sc['speaker']}]: '{short_dlg}' | आंगड़ा: {sc['body_language']}"
            )

        out.append(f"3. बैकग्राउंड व लाइटिंग लॉक: {env}")
        out.append(f"4. बीजीएम व आवाज़ संतुलन: {bgm_rule}")
        out.append(f"5. एडिटिंग फ्लो व टाइमलाइन: {edit_rule} | {timeline}")
        return "\n".join(out)

    def _reply_to_photo(self, user_text):
        clean_q = (user_text or "").strip()
        if not clean_q or clean_q.lower().startswith(("फ़ोटो:", "photo:")):
            return (
                "फ़ोटो जुड़ गई है। बताओ—इसे किस काम के लिए लॉक करना है? "
                "किसी पात्र का चेहरा/पोशाक बनाने के लिए, सीन का बैकग्राउंड रखने के लिए, या कहानी का हिस्सा बनाने के लिए?"
            )
        wants_prod, hrs = self._detect_production_request(clean_q)
        if wants_prod:
            return self._format_director_blueprint(clean_q, hrs, self._detect_mood(clean_q))
        return (
            f"फ़ोटो और तुम्हारी बात ('{clean_q}') समझ आ गई। "
            "बताओ—इसे पात्र, बैकग्राउंड या सीन के रूप में इस्तेमाल करना है, या इस पर सीधा जवाब चाहिए?"
        )

    def process_request(self, user_text="", media_path="", media_name="", media_kind=""):
        if media_path or media_name or media_kind:
            self.set_media(path=media_path, name=media_name, kind=media_kind)

        raw = RedxChip.sanitize_text(user_text).strip()
        normalized = self._normalize_hinglish(raw)
        active_text = normalized or raw

        if active_text:
            self.remember(active_text)
            self.last_script = active_text
            self.conversation_history.append(("user", active_text))
            self.conversation_history = self.conversation_history[-30:]

        is_photo = (
            "फ़ोटो" in (media_kind or "")
            or "photo" in (media_kind or "").lower()
            or "image" in (media_kind or "").lower()
        )
        if is_photo:
            reply = self._reply_to_photo(active_text)
            self.conversation_history.append(("redx", reply))
            return RedxChip.sanitize_text(reply)

        if not active_text:
            return "बताओ ओम, क्या पूछना है या किस कहानी/स्क्रिप्ट पर काम शुरू करें?"

        direct = self._answer_direct_questions(active_text)
        if direct:
            self.conversation_history.append(("redx", direct))
            return RedxChip.sanitize_text(direct)

        low = active_text.lower()
        words = set(re.findall(r"[A-Za-z0-9\u0900-\u097F]+", low))

        if words & {"नमस्ते", "हाय", "हेलो", "hi", "hello", "namaste"} and len(words) <= 3:
            reply = "नमस्ते! बताओ आज किस विषय, सवाल या कहानी/स्क्रिप्ट पर काम करना है?"
            self.conversation_history.append(("redx", reply))
            return reply

        if any(p in low for p in ("कैसे हो", "क्या हाल", "kya haal", "kaise ho")):
            reply = "बिल्कुल ठीक हूँ। तुम बताओ, आज क्या चल रहा है और किस चीज़ पर काम करना है?"
            self.conversation_history.append(("redx", reply))
            return reply

        wants_prod, hrs = self._detect_production_request(active_text)
        mood = self._detect_mood(active_text)
        if wants_prod:
            reply = self._format_director_blueprint(active_text, hrs, mood)
            self.conversation_history.append(("redx", reply))
            return RedxChip.sanitize_text(reply)

        if mood == "emotional":
            reply = (
                "इस लाइन में गहरा ठहराव और कसक है। अगर तुम इसे कहानी या वीडियो में ढालना चाहो, "
                "तो बताओ कितने पात्र रखने हैं और कहानी आगे कहाँ जाएगी—मैं हर पात्र की आवाज़ और आंगड़ा लॉक कर दूँगा।"
            )
            self.conversation_history.append(("redx", reply))
            return RedxChip.sanitize_text(reply)

        reply = (
            f"समझ गया: '{active_text}'। "
            "बताओ—इस पर सीधा जवाब चाहिए, या इसे पात्रों, आवाज़ लॉक, आंगड़ा, बैकग्राउंड और सीन प्लान में बदलना है?"
        )
        self.conversation_history.append(("redx", reply))
        return RedxChip.sanitize_text(reply)
