import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request


MAX_SCRIPT_INPUT_CHARS = 32000

VOICE_PROFILES = {
    "main_lead": {
        "label": "लीड वॉइस (स्मूथ व दमदार)",
        "tone_hint": "स्वाभाविक, जीवंत, बिना रोबोटिक ठहराव के",
        "pitch": 1.00,
        "rate": 1.00,
        "energy": 1.00,
        "breath_gap_ms": 180,
        "identity_lock": True,
    },
    "hero_deep": {
        "label": "गंभीर पुरुष आवाज़",
        "tone_hint": "गंभीर, ठहराव भरा, आत्मविश्वासी पुरुष अंदाज़",
        "pitch": 0.88,
        "rate": 0.94,
        "energy": 1.06,
        "breath_gap_ms": 240,
        "identity_lock": True,
    },
    "friend_energetic": {
        "label": "तेज़ व फ़नी पुरुष आवाज़",
        "tone_hint": "याराना, फुर्तीला, कॉमिक टाइमिंग और पंच के साथ",
        "pitch": 1.10,
        "rate": 1.12,
        "energy": 1.15,
        "breath_gap_ms": 120,
        "identity_lock": True,
    },
    "girl_sweet": {
        "label": "कोमल व भावुक आवाज़",
        "tone_hint": "कोमल, सच्ची और इमोशनल आवाज़",
        "pitch": 1.14,
        "rate": 0.97,
        "energy": 0.92,
        "breath_gap_ms": 200,
        "identity_lock": True,
    },
    "girl_sharp": {
        "label": "तीखी व बेबाक आवाज़",
        "tone_hint": "स्पष्ट, तेज़ और आत्मविश्वासी अंदाज़",
        "pitch": 1.12,
        "rate": 1.08,
        "energy": 1.12,
        "breath_gap_ms": 140,
        "identity_lock": True,
    },
    "elder_male": {
        "label": "बूढ़ा पुरुष आवाज़",
        "tone_hint": "अनुभवी, स्पष्ट बुज़ुर्ग अंदाज़",
        "pitch": 0.82,
        "rate": 0.88,
        "energy": 0.86,
        "breath_gap_ms": 280,
        "identity_lock": True,
    },
    "elder_female": {
        "label": "बूढ़ी महिला आवाज़",
        "tone_hint": "धीमी और अनुभवी दादी/नानी अंदाज़",
        "pitch": 0.98,
        "rate": 0.90,
        "energy": 0.88,
        "breath_gap_ms": 260,
        "identity_lock": True,
    },
    "narrator_calm": {
        "label": "शांत नैरेटर आवाज़",
        "tone_hint": "कहानीकार की तरह बहावदार, साँस के नैचुरल ठहराव के साथ",
        "pitch": 0.96,
        "rate": 0.95,
        "energy": 0.90,
        "breath_gap_ms": 260,
        "identity_lock": True,
    },
}


class LockedCharacter:
    def __init__(
        self,
        name: str = "",
        outfit: str = "फिक्स पोशाक (बिल्कुल नहीं बदलेगी)",
        look: str = "फिक्स चेहरा, बाल, हाथ-उंगलियां व हुलिया (बिल्कुल नहीं बदलेगा)",
        voice_key: str = "main_lead",
        photo_ref: str = "",
        gender_role: str = "auto",
    ):
        self.name = str(name or "").strip()
        self.outfit = str(outfit or "फिक्स पोशाक (बिल्कुल नहीं बदलेगी)").strip()
        self.look = str(look or "फिक्स चेहरा, बाल, हाथ-उंगलियां व हुलिया (बिल्कुल नहीं बदलेगा)").strip()
        self.voice_key = voice_key if voice_key in VOICE_PROFILES else "main_lead"
        self.photo_ref = str(photo_ref or "").strip()
        self.gender_role = str(gender_role or "auto").strip()

    def to_dict(self):
        return {
            "name": self.name,
            "outfit": self.outfit,
            "look": self.look,
            "voice_key": self.voice_key,
            "photo_ref": self.photo_ref,
            "gender_role": self.gender_role,
        }

    @classmethod
    def from_dict(cls, d: dict):
        d = d if isinstance(d, dict) else {}
        vk = str(d.get("voice_key") or "main_lead")
        return cls(
            name=str(d.get("name") or "").strip(),
            outfit=str(d.get("outfit") or "फिक्स पोशाक (बिल्कुल नहीं बदलेगी)"),
            look=str(d.get("look") or "फिक्स चेहरा, बाल, हाथ-उंगलियां व हुलिया (बिल्कुल नहीं बदलेगा)"),
            voice_key=vk if vk in VOICE_PROFILES else "main_lead",
            photo_ref=str(d.get("photo_ref") or ""),
            gender_role=str(d.get("gender_role") or "auto"),
        )


def _extract_explicit_speaker_name(line_text: str) -> str:
    ln = str(line_text or "").strip()
    if not ln:
        return ""
    m = re.match(r"^([^\s:\-–—]{1,20}(?:\s+[^\s:\-–—]{1,20}){0,2})\s*[:\-–—]\s*(.+)$", ln)
    if not m:
        return ""
    cand = m.group(1).strip()
    blocked_prefixes = (
        "सीन", "scene", "दृश्य", "पार्ट", "part", "संवाद", "dialogue",
        "स्क्रिप्ट", "script", "मूड", "mood", "भाव", "ऑडियो", "audio", "bgm", "vgm",
    )
    if cand.lower() in blocked_prefixes or re.match(r"^(सीन|scene|दृश्य|पार्ट|part)\s*\d+$", cand.lower()):
        return ""
    return cand


def _detect_line_voice_profile(line_text: str, fallback_voice: str = "main_lead") -> tuple:
    raw = str(line_text or "").strip()
    low = raw.lower()

    funny_markers = (
        "हंस", "हँस", "मज़ाक", "मजाक", "कॉमेडी", "funny", "joke", "जोक्स",
        "पंच", "पागल", "लफड़ा", "बवाल", "ड्रामा",
    )
    sad_markers = (
        "दर्द", "दुख", "रोना", "रोने", "आंसू", "तन्हा", "अकेला", "अकेली",
        "धोखा", "टूटा", "टूटी", "रुला", "sad", "emotional", "भावुक",
    )
    elder_female_markers = ("दादी", "नानी", "बुढ़िया", "बूढ़ी", "grandmother")
    elder_male_markers = ("दादा", "नाना", "बूढ़ा", "बुज़ुर्ग", "grandfather")
    female_markers = ("लड़की", "लडकी", "girl", "woman", "महिला")
    male_deep_markers = ("हीरो", "hero", "गंभीर", "आवाज़ भारी")

    mood = "neutral"
    if any(m in low for m in sad_markers):
        mood = "emotional"
    elif any(m in low for m in funny_markers):
        mood = "funny"

    if any(m in low for m in elder_female_markers):
        return "elder_female", mood
    if any(m in low for m in elder_male_markers):
        return "elder_male", mood
    if any(m in low for m in female_markers):
        if any(w in low for w in ("गुस्सा", "चिल्ला", "तेज़", "क्यों", "खबरदार", "sharp")):
            return "girl_sharp", mood
        return "girl_sweet", mood
    if any(m in low for m in male_deep_markers):
        return "hero_deep", mood
    if mood == "funny":
        return "friend_energetic", mood
    if mood == "emotional":
        return "narrator_calm", mood
    if any(k in low for k in ("सीन", "scene", "कहानी", "रास्ते", "सड़क", "वक्त", "समय")):
        return "narrator_calm", mood

    return (fallback_voice if fallback_voice in VOICE_PROFILES else "main_lead"), mood


def heal_script_text(text: str) -> tuple[str, str]:
    src = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    src = re.sub(r"[ \t]+", " ", src)
    src = re.sub(r"\n{3,}", "\n\n", src)
    lines = [re.sub(r"([?!.।]){2,}", r"\1", ln.strip()) for ln in src.splitlines() if ln.strip()]
    cleaned = "\n".join(lines)
    digest = hashlib.sha1(cleaned.encode("utf-8")).hexdigest()[:12]
    return cleaned, digest


class A1RedixBrain:
    def __init__(
        self,
        memory_path=None,
        api_key: str = "",
        tts_api_key: str = "",
        model: str = "gemini-2.5-flash",
        endpoint: str = "",
        main_voice_key: str = "main_lead",
        audio_dir: str = "a1_redix_audio",
        github_repo: str = "",
        github_workflow: str = "",
        github_token: str = "",
        github_ref: str = "main",
    ):
        self.project_name = "A1 Redix"
        self.memory_path = memory_path or "a1_redix_memory.json"
        self.audio_dir = str(audio_dir or "a1_redix_audio")
        self.tts_api_key = str(tts_api_key or os.environ.get("REDX_TTS_API_KEY") or "").strip()
        self.main_voice_key = main_voice_key if main_voice_key in VOICE_PROFILES else "main_lead"
        self.api_key = str(api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
        self.model = str(model or os.environ.get("REDX_GEMINI_MODEL") or "gemini-2.5-flash").strip()
        self.endpoint = str(endpoint or os.environ.get("REDX_LLM_ENDPOINT") or "").strip()

        self.github_repo = str(github_repo or os.environ.get("REDX_GITHUB_REPO") or "").strip()
        self.github_workflow = str(github_workflow or os.environ.get("REDX_GITHUB_WORKFLOW") or "").strip()
        self.github_token = str(github_token or os.environ.get("REDX_GITHUB_TOKEN") or "").strip()
        self.github_ref = str(github_ref or os.environ.get("REDX_GITHUB_REF") or "main").strip()

        self.locked_photo = ""
        self.active_script = ""
        self.pending_script = ""
        self.last_output_path = ""
        self.awaiting_confirm = False
        self.last_error = ""

        self.characters: list[LockedCharacter] = []
        self.history = []
        self._load_memory()

        if not self.api_key:
            self.api_key = self._load_key("gemini_key.txt")

    def _load_key(self, filename: str) -> str:
        paths = [
            os.path.join(os.getcwd(), "assets", filename),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", filename),
            os.path.join("assets", filename),
        ]
        for p in paths:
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
                    self.active_script = str(data.get("active_script") or "")
                    self.pending_script = str(data.get("pending_script") or "")
                    self.last_output_path = str(data.get("last_output_path") or "")
                    self.awaiting_confirm = bool(data.get("awaiting_confirm", False))
                    self.history = list(data.get("history") or [])
                    raw_chars = list(data.get("characters") or [])
                    self.characters = [
                        LockedCharacter.from_dict(c)
                        for c in raw_chars
                        if str((c or {}).get("name") or "").strip()
                    ]
        except Exception:
            pass

    def _save_memory(self):
        try:
            if not self.memory_path:
                return
            parent = os.path.dirname(os.path.abspath(self.memory_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            tmp_path = f"{self.memory_path}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "project": self.project_name,
                        "locked_photo": self.locked_photo,
                        "active_script": self.active_script,
                        "pending_script": self.pending_script,
                        "last_output_path": self.last_output_path,
                        "awaiting_confirm": self.awaiting_confirm,
                        "characters": [c.to_dict() for c in self.characters if c.name],
                        "history": self.history[-30:],
                        "updated_at": int(time.time()),
                    },
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
            os.replace(tmp_path, self.memory_path)
        except Exception:
            pass

    def set_explicit_name(self, name: str, voice_key: str = "main_lead", gender_role: str = "auto"):
        clean_name = str(name or "").strip()
        if not clean_name:
            return
        vk = voice_key if voice_key in VOICE_PROFILES else "main_lead"
        for ch in self.characters:
            if ch.name == clean_name:
                ch.voice_key = vk
                if gender_role != "auto":
                    ch.gender_role = gender_role
                self._save_memory()
                return
        self.characters.append(
            LockedCharacter(
                name=clean_name,
                voice_key=vk,
                photo_ref=self.locked_photo,
                gender_role=gender_role,
            )
        )
        self._save_memory()

    def lock_photo(self, photo_path: str):
        p = str(photo_path or "").strip()
        if p:
            self.locked_photo = p
            for ch in self.characters:
                ch.photo_ref = p
            self._save_memory()

    def set_voice_profile(self, voice_key: str, char_index: int = 0):
        if voice_key not in VOICE_PROFILES:
            return
        if int(char_index) == 0:
            self.main_voice_key = voice_key
        if self.characters:
            idx = max(0, min(len(self.characters) - 1, int(char_index)))
            self.characters[idx].voice_key = voice_key
        self._save_memory()

    def process_part(self, part_num: int, total_parts: int, chunk: str, profile_key: str = "") -> str:
        vk = profile_key if profile_key in VOICE_PROFILES else self.main_voice_key
        detected_vk, mood = _detect_line_voice_profile(chunk, fallback_voice=vk)
        prof = VOICE_PROFILES.get(detected_vk, VOICE_PROFILES["main_lead"])
        explicit_name = _extract_explicit_speaker_name(chunk)
        if explicit_name:
            self.set_explicit_name(explicit_name, voice_key=detected_vk)
        name_part = f" | नाम: {explicit_name}" if explicit_name else ""
        return (
            f"Part {part_num}/{total_parts}{name_part} | {prof['label']} "
            f"(pitch={prof['pitch']}, rate={prof['rate']}, gap={prof['breath_gap_ms']}ms, mood={mood}): "
            f"{str(chunk or '').strip()[:180]}"
        )

    def synthesize_part(self, part_num: int, total_parts: int, chunk: str, profile_key: str = "") -> str:
        return self.process_part(part_num, total_parts, chunk, profile_key)

    def dispatch_github_animation(self, script_text: str, voice_key: str) -> str:
        safe_script, script_hash = heal_script_text(script_text)
        safe_script = safe_script[:MAX_SCRIPT_INPUT_CHARS]
        prof = VOICE_PROFILES.get(voice_key, VOICE_PROFILES["main_lead"])
        job_payload = {
            "project": self.project_name,
            "ref": self.github_ref,
            "voice_key": voice_key,
            "voice_spec": prof,
            "locked_photo": self.locked_photo,
            "names": [c.name for c in self.characters if c.name],
            "script_hash": script_hash,
            "script": safe_script,
            "created_at": int(time.time()),
        }
        queue_dir = os.path.dirname(os.path.abspath(self.memory_path)) if self.memory_path else "."
        os.makedirs(queue_dir, exist_ok=True)
        queue_file = os.path.join(queue_dir, "github_animation_job.json")
        try:
            tmp_q = f"{queue_file}.tmp"
            with open(tmp_q, "w", encoding="utf-8") as f:
                json.dump(job_payload, f, ensure_ascii=False, indent=2)
            os.replace(tmp_q, queue_file)
        except Exception:
            pass

        if self.github_repo and self.github_workflow and self.github_token:
            url = (
                f"https://api.github.com/repos/{self.github_repo}"
                f"/actions/workflows/{self.github_workflow}/dispatches"
            )
            body = json.dumps(
                {
                    "ref": self.github_ref,
                    "inputs": {
                        "voice_key": voice_key,
                        "script_preview": safe_script[:800],
                    },
                },
                ensure_ascii=False,
            ).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=body,
                headers={
                    "Accept": "application/vnd.github+json",
                    "Authorization": f"Bearer {self.github_token}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=12) as resp:
                    if resp.status in (200, 201, 204):
                        return f"GitHub Workflow ट्रिगर हो गया ({self.github_repo})."
            except Exception as exc:
                self.last_error = f"GitHub dispatch error: {exc}"
                return f"GitHub जॉब क्यू में सेव है ({queue_file})."

        return f"GitHub एनिमेशन जॉब क्यू में तैयार है ({queue_file})."

    def _is_casual_chat(self, low: str) -> bool:
        casual = {
            "hi", "hii", "hiii", "hello", "hey", "namaste", "नमस्ते", "हाय", "हेलो",
            "kaise ho", "kya haal", "कैसे हो", "क्या हाल", "how are you",
        }
        return low in casual

    def _explicit_animation_intent(self, low: str) -> bool:
        return any(
            k in low
            for k in (
                "एनिमेशन", "animation", "स्क्रिप्ट", "script", "सीन", "scene",
                "कहानी", "story", "फ़नी", "फनी", "funny", "दर्दनाक", "emotional", "sad",
                "bgm", "vgm", "github",
            )
        )

    def _looks_like_script(self, raw: str) -> bool:
        low = raw.lower()
        return ("\n" in raw and len(raw.strip()) >= 20) or any(
            k in low for k in ("सीन 1", "scene 1", "संवाद:", "dialogue:", "स्क्रिप्ट:", "script:")
        )

    def _build_smooth_animation_direction(self, script_text: str, mood: str) -> str:
        if mood == "emotional":
            motion_note = "धीमा, साँस के साथ बहता हुआ कैमरा पैन, आँखों और कंधों का हल्का झुकना, और संवेदनशील बैकग्राउंड म्यूज़िक।"
        elif mood == "funny":
            motion_note = "तेज़ और चुलबुली मोशन टाइमिंग, अचानक ज़ूम-इन/रिएक्शन कट, और मज़ेदार पंच के हिसाब से साउंड व बीजीएम।"
        else:
            motion_note = "स्मूथ ईज़-इन/ईज़-आउट मोशन, साफ एक्सप्रेशन बदलाव, और कहानी के उतार-चढ़ाव के साथ संतुलित बीजीएम।"

        lines = [ln.strip() for ln in str(script_text or "").splitlines() if ln.strip()]
        scene_lines = []
        for idx, ln in enumerate(lines[:6], start=1):
            explicit_name = _extract_explicit_speaker_name(ln)
            if explicit_name:
                self.set_explicit_name(explicit_name)
            v_key, l_mood = _detect_line_voice_profile(ln, fallback_voice=self.main_voice_key)
            prof = VOICE_PROFILES.get(v_key, VOICE_PROFILES["main_lead"])
            name_tag = f" | नाम: {explicit_name}" if explicit_name else ""
            scene_lines.append(
                f"• दृश्य {idx}{name_tag} [{prof['label']} | gap={prof['breath_gap_ms']}ms | मूड: {l_mood}]: {ln[:110]}"
            )

        scenes_block = "\n".join(scene_lines) if scene_lines else f"• मुख्य दृश्य: {script_text[:140]}"
        return (
            f"स्मूथ एनिमेशन डायरेक्शन ({mood}):\n"
            f"{scenes_block}\n"
            f"• मोशन व BGM/VGM: {motion_note}"
        )

    def _activate_animation(self, script_text: str) -> str:
        healed_script, script_hash = heal_script_text(script_text)
        safe_script = healed_script[:MAX_SCRIPT_INPUT_CHARS]
        self.active_script = safe_script
        self.pending_script = ""
        self.awaiting_confirm = False

        main_voice, mood = _detect_line_voice_profile(safe_script, fallback_voice=self.main_voice_key)
        gh_msg = self.dispatch_github_animation(safe_script, main_voice)

        llm_text = self._call_llm(
            f"A1 Redix प्रोजेक्ट के लिए इस स्क्रिप्ट पर स्वाभाविक, जीवंत और बिना बनावटी AI झलक के "
            f"स्मूथ एनिमेशन और BGM/VGM डायरेक्शन दो. "
            f"स्क्रिप्ट में कोई नाम न हो या छूट जाए तो अपने-आप कोई नाम मत गढ़ो—केवल तभी नाम लो जब साफ़ दिया गया हो. "
            f"कपड़े और हुलिया बिल्कुल फिक्स रखें:\n{safe_script[:8000]}",
            animation_active=True,
        )

        direction_block = self._build_smooth_animation_direction(safe_script, mood)
        prof = VOICE_PROFILES.get(main_voice, VOICE_PROFILES["main_lead"])
        status = f"प्रोफ़ाइल: {prof['label']} (pitch={prof['pitch']}, rate={prof['rate']}, hash={script_hash}) | {gh_msg}"
        parts = [p for p in (llm_text, direction_block, status) if p]
        self._save_memory()
        return "\n\n".join(parts)

    def _build_prompt(self, animation_active: bool) -> str:
        if not animation_active:
            return (
                "तुम A1 Redix का तेज़ और समझदार दिमाग हो। यूज़र जो भी बात या सवाल करे, उसका सीधा, "
                "स्वाभाविक और बेबाक जवाब दो—बिना रटे-रटाए वाक्यों या 'तुमने कहा' दोहराए। "
                "जब तक यूज़र खुद एनिमेशन, कहानी या स्क्रिप्ट न कहे, तब तक एनिमेशन की बात मत करो।"
            )
        return (
            "तुम A1 Redix के एनिमेशन डायरेक्टर हो। हर भाव (फ़नी, दर्दनाक या शांत) के हिसाब से स्मूथ मोशन, "
            "कैमरा, एक्सप्रेशन और BGM/VGM का स्पष्ट डायरेक्शन दो, और पात्रों के कपड़े व हुलिया फिक्स रखो। "
            "महत्वपूर्ण: यदि स्क्रिप्ट में नाम छूट जाए या न दिया जाए, तो अपने-आप कोई नाम मत लो; "
            "जब साफ़ या नया नाम दिया जाए तभी नाम लो।"
        )

    def _call_llm(self, prompt: str, animation_active: bool) -> str:
        self.last_error = ""
        if not self.api_key and not self.endpoint:
            self.last_error = "Gemini API key या endpoint सेट नहीं है।"
            return ""

        contents = []
        for item in self.history[-12:]:
            u = str(item.get("input") or "").strip()
            a = str(item.get("reply") or "").strip()
            if u:
                contents.append({"role": "user", "parts": [{"text": u[:1500]}]})
            if a:
                contents.append({"role": "model", "parts": [{"text": a[:2000]}]})
        contents.append({"role": "user", "parts": [{"text": prompt}]})

        payload = {
            "systemInstruction": {"parts": [{"text": self._build_prompt(animation_active)}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.85 if animation_active else 0.78},
        }

        if self.endpoint:
            url = self.endpoint
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            body = json.dumps({"prompt": prompt, "model": self.model, "history": contents}, ensure_ascii=False).encode("utf-8")
        else:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
            headers = {"Content-Type": "application/json"}
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=14) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            if isinstance(data, dict):
                if isinstance(data.get("reply"), str) and data["reply"].strip():
                    return data["reply"].strip()
                if isinstance(data.get("text"), str) and data["text"].strip():
                    return data["text"].strip()
                cands = data.get("candidates") or []
                if cands:
                    parts = ((cands[0].get("content") or {}).get("parts")) or []
                    txt = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict) and p.get("text")).strip()
                    if txt:
                        return txt
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, Exception) as exc:
            self.last_error = str(exc)
            return ""
        return ""

    def _dynamic_fallback(self, raw: str, low: str) -> str:
        if self._is_casual_chat(low):
            if any(g in low for g in ("नमस्ते", "namaste", "hello", "hi", "hii", "hiii", "hey", "हाय", "हेलो")):
                return "हाय ओम! बोलो, आज किस चीज़ पर काम या बात करनी है?"
            return "सब ठीक चल रहा है ओम। तुम्हारे दिमाग में क्या चल रहा है, बताओ?"

        if any(p in low for p in ("naam kya", "नाम क्या", "who are you", "what is your name", "कौन हो")):
            return "मैं A1 Redix का दिमाग हूँ—तेज़, बेबाक, और तुम्हारे हर सीन व आइडिया के साथ चलने के लिए तैयार।"

        if "?" in raw or any(w in low for w in ("क्या", "कैसे", "क्यों", "कब", "कहाँ", "किस")):
            return (
                f"'{raw[:160]}' को लेकर सीधा फोकस यह रखो कि पहले नतीजा क्या चाहिए यह तय हो, फिर तुरंत अगला कदम उठाया जाए। "
                f"बताओ, इसे किस तरह आगे बढ़ाना है?"
            )

        v_key, mood = _detect_line_voice_profile(raw, fallback_voice=self.main_voice_key)
        if mood == "emotional":
            return f"'{raw[:160]}' की गहराई समझ आ रही है। इसे हल्के ठहराव और सच्चे भाव के साथ संभालना सही रहेगा—आगे क्या करना है?"
        if mood == "funny":
            return f"'{raw[:160]}' सुनकर पूरा कॉमिक अंदाज़ बन रहा है! टाइमिंग और पंच सही बैठा दें तो मज़ा आ जाएगा—आगे क्या जोड़ना है?"
        return f"'{raw[:160]}' नोट हो गया है ({VOICE_PROFILES.get(v_key, {}).get('label', 'लीड वॉइस')})। बताओ, इसमें अगला कदम क्या रखना है?"

    def reply(self, text: str) -> str:
        raw = str(text or "").strip()[:MAX_SCRIPT_INPUT_CHARS]
        low = raw.lower()
        if not raw:
            return "बोलो ओम, क्या कहना या बनाना है?"

        explicit_name = _extract_explicit_speaker_name(raw)
        if explicit_name:
            self.set_explicit_name(explicit_name)

        if self.awaiting_confirm and self.pending_script and low in {
            "ok", "okay", "हाँ", "हां", "han", "haan", "yes",
            "बनाओ", "banao", "करो", "karo", "शुरू करो", "shuru karo",
        }:
            ans = self._activate_animation(self.pending_script)
            self.history.append({"input": raw[:1500], "reply": ans[:2500], "animation": True, "ts": int(time.time())})
            self._save_memory()
            return ans

        if self._explicit_animation_intent(low) or (not self._is_casual_chat(low) and self._looks_like_script(raw)):
            src = raw if (self._looks_like_script(raw) or len(raw) > 25) else (self.pending_script or self.active_script or raw)
            ans = self._activate_animation(src)
            self.history.append({"input": raw[:1500], "reply": ans[:2500], "animation": True, "ts": int(time.time())})
            self._save_memory()
            return ans

        self.awaiting_confirm = False
        llm_ans = self._call_llm(raw, animation_active=False)
        ans = llm_ans or self._dynamic_fallback(raw, low)
        self.history.append({"input": raw[:1500], "reply": ans[:2500], "animation": False, "ts": int(time.time())})
        self._save_memory()
        return ans
