import base64
import json
import os
import re
import time
import urllib.error
import urllib.request


VOICE_PROFILES = {
    "main_lead": {
        "label": "मेन लीड वॉइस (स्मूथ व दमदार)",
        "language_code": "hi-IN",
        "voice_name": "hi-IN-Wavenet-D",
        "speaking_rate": 1.0,
        "pitch": 0.0,
        "tone_hint": "स्वाभाविक, जीवंत, बिना रोबोटिक ठहराव के",
    },
    "hero_deep": {
        "label": "हीरो / गंभीर पुरुष आवाज़",
        "language_code": "hi-IN",
        "voice_name": "hi-IN-Wavenet-B",
        "speaking_rate": 0.95,
        "pitch": -2.0,
        "tone_hint": "गंभीर, ठहराव भरा, आत्मविश्वासी पुरुष अंदाज़",
    },
    "friend_energetic": {
        "label": "दोस्त / तेज़ व फ़नी पुरुष आवाज़",
        "language_code": "hi-IN",
        "voice_name": "hi-IN-Standard-D",
        "speaking_rate": 1.07,
        "pitch": 1.2,
        "tone_hint": "याराना, फुर्तीला, कॉमिक टाइमिंग और पंच के साथ",
    },
    "girl_sweet": {
        "label": "लड़की / कोमल व भावुक आवाज़",
        "language_code": "hi-IN",
        "voice_name": "hi-IN-Wavenet-A",
        "speaking_rate": 0.98,
        "pitch": 1.8,
        "tone_hint": "कोमल, सच्ची और इमोशनल लड़की की आवाज़",
    },
    "girl_sharp": {
        "label": "लड़की / तीखी व बेबाक आवाज़",
        "language_code": "hi-IN",
        "voice_name": "hi-IN-Standard-A",
        "speaking_rate": 1.04,
        "pitch": 2.6,
        "tone_hint": "स्पष्ट, तेज़ और आत्मविश्वासी लड़की का अंदाज़",
    },
    "narrator_calm": {
        "label": "कहानी / शांत नैरेटर आवाज़",
        "language_code": "hi-IN",
        "voice_name": "hi-IN-Wavenet-C",
        "speaking_rate": 0.94,
        "pitch": -0.8,
        "tone_hint": "कहानीकार की तरह बहावदार, साँस के नैचुरल ठहराव के साथ",
    },
}


class LockedCharacter:
    def __init__(
        self,
        name="मुख्य पात्र",
        outfit="फिक्स पोशाक (बिल्कुल नहीं बदलेगी)",
        look="फिक्स चेहरा, बाल, हाथ-उंगलियां व हुलिया (बिल्कुल नहीं बदलेगा)",
        voice_key="main_lead",
        photo_ref="",
        gender_role="auto",
    ):
        self.name = name
        self.outfit = outfit
        self.look = look
        self.voice_key = voice_key if voice_key in VOICE_PROFILES else "main_lead"
        self.photo_ref = photo_ref
        self.gender_role = gender_role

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
            name=str(d.get("name") or "मुख्य पात्र"),
            outfit=str(d.get("outfit") or "फिक्स पोशाक (बिल्कुल नहीं बदलेगी)"),
            look=str(d.get("look") or "फिक्स चेहरा, बाल, हाथ-उंगलियां व हुलिया (बिल्कुल नहीं बदलेगा)"),
            voice_key=vk if vk in VOICE_PROFILES else "main_lead",
            photo_ref=str(d.get("photo_ref") or ""),
            gender_role=str(d.get("gender_role") or "auto"),
        )


def _humanize_speech_text(text: str, mood: str = "neutral") -> str:
    """वाक्यों में स्वाभाविक विराम और बहाव जोड़ता है ताकि TTS या वॉइसओवर सपाट न लगे।"""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if not t:
        return ""
    if mood in ("sad", "emotional"):
        t = re.sub(r"\s*,\s*", "... ", t)
    else:
        t = re.sub(r"\s*,\s*", ", ", t)
    return t


def _detect_line_voice_profile(line_text: str, fallback_voice: str = "main_lead") -> tuple:
    """
    स्क्रिप्ट या वाक्य के आधार पर लड़की / मर्द / नैरेटर और मूड (funny, emotional, intense, calm) चुनता है।
    """
    raw = str(line_text or "").strip()
    low = raw.lower()

    female_markers = (
        "लड़की", "लडकी", "girl", "woman", "महिला", "बहन", "माँ", "मां", "दीदी",
        "रिया", "पूजा", "नेहा", "काव्या", "मीरा", "रोई", "कहा उसने (लड़की)",
    )
    male_deep_markers = (
        "हीरो", "hero", "गंभीर", "पिता", "भाई", "बॉस", "विलेन", "आवाज़ भारी",
    )
    funny_markers = (
        "हंस", "हँस", "मज़ाक", "मजाक", "कॉमेडी", "funny", "joke", "जोक्स",
        "पंच", "पागल", "लफड़ा", "बवाल", "ड्रामा",
    )
    sad_markers = (
        "दर्द", "दुख", "रोना", "रोने", "आंसू", "तन्हा", "अकेला", "अकेली",
        "धोखा", "टूटा", "टूटी", "रुला", "sad", "emotional", "भावुक",
    )

    mood = "neutral"
    if any(m in low for m in sad_markers):
        mood = "emotional"
    elif any(m in low for m in funny_markers):
        mood = "funny"

    if any(m in low for m in female_markers):
        if mood == "emotional":
            return "girl_sweet", mood
        if any(w in low for w in ("गुस्सा", "चिल्ला", "तेज़", "क्यों", "खबरदार", "sharp")):
            return "girl_sharp", mood
        return "girl_sweet", mood

    if any(m in low for m in male_deep_markers) or mood == "emotional":
        return ("hero_deep" if any(m in low for m in male_deep_markers) else fallback_voice), mood

    if mood == "funny":
        return "friend_energetic", mood

    if any(k in low for k in ("सीन", "scene", "कहानी", "रास्ते", "सड़क", "वक्त", "समय")):
        return "narrator_calm", mood

    return (fallback_voice if fallback_voice in VOICE_PROFILES else "main_lead"), mood


class GoogleTTSStudio:
    """
    Google TTS वॉइस इंजन:
    - Google Cloud Text-to-Speech API (प्रोफ़ाइल के अनुसार पिच व स्पीड के साथ)
    - फ़ॉलबैक: gTTS (यदि उपलब्ध हो)
    बिना किसी टेक्स्ट-काउंट लिमिट के चंक्स में ऑडियो बनाता है।
    """

    def __init__(
        self,
        api_key: str = "",
        default_profile: str = "main_lead",
        output_dir: str = "a1_redix_audio",
    ):
        self.api_key = str(api_key or "").strip()
        self.default_profile = default_profile if default_profile in VOICE_PROFILES else "main_lead"
        self.output_dir = str(output_dir or "a1_redix_audio")
        self.profiles = dict(VOICE_PROFILES)

    def get_profile(self, profile_key: str = "") -> dict:
        key = str(profile_key or self.default_profile or "main_lead").strip()
        return self.profiles.get(key) or self.profiles["main_lead"]

    def split_unlimited(self, text: str, max_chars: int = 800) -> list:
        clean = str(text or "").strip()
        if not clean:
            return []
        parts = [p.strip() for p in re.split(r"(?<=[।.!?;\n])\s*", clean) if p.strip()]
        if not parts:
            parts = [clean]

        chunks = []
        cur = ""
        for p in parts:
            if len(p) > max_chars:
                if cur:
                    chunks.append(cur.strip())
                    cur = ""
                for i in range(0, len(p), max_chars):
                    seg = p[i : i + max_chars].strip()
                    if seg:
                        chunks.append(seg)
                continue
            if not cur:
                cur = p
            elif len(cur) + 1 + len(p) <= max_chars:
                cur = f"{cur} {p}"
            else:
                chunks.append(cur.strip())
                cur = p
        if cur.strip():
            chunks.append(cur.strip())
        return chunks

    def _call_cloud_tts(self, text: str, out_path: str, prof: dict) -> dict:
        if not self.api_key:
            return {"ok": False, "error": "Google TTS API key नहीं मिली"}

        url = f"https://texttospeech.googleapis.com/v1/text:synthesize?key={self.api_key}"
        payload = {
            "input": {"text": text},
            "voice": {
                "languageCode": prof.get("language_code", "hi-IN"),
                "name": prof.get("voice_name", "hi-IN-Wavenet-D"),
            },
            "audioConfig": {
                "audioEncoding": "MP3",
                "speakingRate": float(prof.get("speaking_rate", 1.0)),
                "pitch": float(prof.get("pitch", 0.0)),
            },
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            b64_audio = str((data or {}).get("audioContent") or "").strip()
            if not b64_audio:
                return {"ok": False, "error": "audioContent खाली है"}
            parent = os.path.dirname(os.path.abspath(out_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(out_path, "wb") as f:
                f.write(base64.b64decode(b64_audio))
            return {"ok": True, "engine": "google_cloud_tts", "file_path": out_path}
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, Exception) as exc:
            return {"ok": False, "error": str(exc)}

    def _call_gtts(self, text: str, out_path: str, lang_code: str) -> dict:
        try:
            from gtts import gTTS  # type: ignore
        except Exception:
            return {"ok": False, "error": "gTTS उपलब्ध नहीं है"}

        try:
            short_lang = lang_code.split("-")[0] if "-" in lang_code else (lang_code or "hi")
            parent = os.path.dirname(os.path.abspath(out_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            gTTS(text=text, lang=short_lang).save(out_path)
            return {"ok": True, "engine": "gtts", "file_path": out_path}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def synthesize_script(
        self,
        text: str,
        profile_key: str = "",
        prefix: str = "redx_voice",
        max_chars: int = 800,
    ) -> dict:
        base_fallback = profile_key if profile_key in VOICE_PROFILES else self.default_profile
        raw_lines = [ln.strip() for ln in str(text or "").splitlines() if ln.strip()]
        if not raw_lines:
            raw_lines = [str(text or "").strip()] if str(text or "").strip() else []

        os.makedirs(self.output_dir, exist_ok=True)
        tracks = []
        part_num = 0

        for line in raw_lines:
            line_prof_key, mood = _detect_line_voice_profile(line, fallback_voice=base_fallback)
            prof = self.get_profile(line_prof_key)
            spoken_line = _humanize_speech_text(line, mood=mood)
            for chunk in self.split_unlimited(spoken_line, max_chars=max_chars):
                part_num += 1
                out_file = os.path.join(self.output_dir, f"{prefix}_{part_num:04d}_{line_prof_key}.mp3")
                res = self._call_cloud_tts(chunk, out_file, prof)
                if not res.get("ok"):
                    fb = self._call_gtts(chunk, out_file, prof.get("language_code", "hi-IN"))
                    if fb.get("ok"):
                        res = fb
                tracks.append(
                    {
                        "part": part_num,
                        "profile": line_prof_key,
                        "profile_label": prof.get("label", line_prof_key),
                        "mood": mood,
                        "text": chunk,
                        "ok": bool(res.get("ok")),
                        "engine": res.get("engine", ""),
                        "file_path": out_file,
                        "error": res.get("error", ""),
                    }
                )

        ok_cnt = sum(1 for t in tracks if t["ok"])
        return {
            "ok": ok_cnt == len(tracks) and len(tracks) > 0,
            "profile": base_fallback,
            "total_parts": len(tracks),
            "generated_count": ok_cnt,
            "tracks": tracks,
        }


class A1RedixBrain:
    """
    A1 Redix दिमाग:
    - तेज़, जीवंत और बिना रटे-रटाए जवाब देता है।
    - स्क्रिप्ट/एनिमेशन आने पर बिना अटकाए खुद से स्मूथ मोशन, फ़नी/दर्दनाक भाव, किरदार की आवाज़ और BGM/VGM डायरेक्शन देता है।
    - कपड़े और हुलिया लॉक रखता है, और हर किरदार/लाइन के हिसाब से आवाज़ चुनता है।
    """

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
        self.awaiting_confirm = False
        self.last_error = ""

        self.characters = [
            LockedCharacter("मुख्य पात्र 1", voice_key=main_voice_key if main_voice_key in VOICE_PROFILES else "main_lead", gender_role="male"),
            LockedCharacter("पात्र 2 (लड़की)", voice_key="girl_sweet", gender_role="female"),
            LockedCharacter("पात्र 3 (हीरो/गंभीर)", voice_key="hero_deep", gender_role="male"),
        ]
        self.history = []
        self._load_memory()

        if not self.api_key:
            self.api_key = self._load_key("gemini_key.txt")

        resolved_tts_key = str(
            tts_api_key
            or os.environ.get("GOOGLE_TTS_API_KEY")
            or self._load_key("google_tts_key.txt")
            or self.api_key
            or ""
        ).strip()

        self.tts = GoogleTTSStudio(
            api_key=resolved_tts_key,
            default_profile=self.characters[0].voice_key if self.characters else "main_lead",
            output_dir=audio_dir,
        )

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
                    self.awaiting_confirm = bool(data.get("awaiting_confirm", False))
                    self.history = list(data.get("history") or [])
                    raw_chars = list(data.get("characters") or [])
                    if raw_chars:
                        self.characters = [LockedCharacter.from_dict(c) for c in raw_chars]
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
                        "project": self.project_name,
                        "locked_photo": self.locked_photo,
                        "active_script": self.active_script,
                        "pending_script": self.pending_script,
                        "awaiting_confirm": self.awaiting_confirm,
                        "characters": [c.to_dict() for c in self.characters],
                        "history": self.history[-30:],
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

    def set_voice_profile(self, voice_key: str, char_index: int = 0):
        if voice_key in VOICE_PROFILES and self.characters:
            idx = max(0, min(len(self.characters) - 1, int(char_index)))
            self.characters[idx].voice_key = voice_key
            if idx == 0:
                self.tts.default_profile = voice_key
            self._save_memory()

    def dispatch_github_animation(self, script_text: str, voice_key: str) -> str:
        job_payload = {
            "project": self.project_name,
            "ref": self.github_ref,
            "voice_key": voice_key,
            "locked_photo": self.locked_photo,
            "script": script_text,
            "created_at": int(time.time()),
        }
        queue_dir = os.path.dirname(os.path.abspath(self.memory_path)) if self.memory_path else "."
        os.makedirs(queue_dir, exist_ok=True)
        queue_file = os.path.join(queue_dir, "github_animation_job.json")
        try:
            with open(queue_file, "w", encoding="utf-8") as f:
                json.dump(job_payload, f, ensure_ascii=False, indent=2)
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
                        "script_preview": script_text[:800],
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
                "लड़की की आवाज़", "मर्द की आवाज़", "bgm", "vgm",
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
        for idx, ln in enumerate(lines[:5], start=1):
            v_key, l_mood = _detect_line_voice_profile(ln, fallback_voice="main_lead")
            prof_lbl = VOICE_PROFILES.get(v_key, VOICE_PROFILES["main_lead"])["label"]
            scene_lines.append(f"• दृश्य {idx} [{prof_lbl} | मूड: {l_mood}]: {ln[:110]}")

        scenes_block = "\n".join(scene_lines) if scene_lines else f"• मुख्य दृश्य: {script_text[:140]}"
        return (
            f"स्मूथ एनिमेशन व वॉइस डायरेक्शन ({mood}):\n"
            f"{scenes_block}\n"
            f"• मोशन व BGM/VGM: {motion_note}"
        )

    def _activate_animation(self, script_text: str) -> str:
        self.active_script = script_text
        self.pending_script = ""
        self.awaiting_confirm = False

        main_voice, mood = _detect_line_voice_profile(
            script_text,
            fallback_voice=(self.characters[0].voice_key if self.characters else "main_lead"),
        )
        tts_out = self.tts.synthesize_script(script_text, profile_key=main_voice)
        gh_msg = self.dispatch_github_animation(script_text, main_voice)

        llm_text = self._call_llm(
            f"A1 Redix प्रोजेक्ट के लिए इस स्क्रिप्ट पर एकदम स्वाभाविक, इंसानों जैसा जीवंत और बिना बनावटी AI झलक के "
            f"स्मूथ एनिमेशन, किरदार की आवाज़ (लड़की/मर्द/भाव के अनुसार) और BGM/VGM डायरेक्शन दो. "
            f"पात्रों के कपड़े और हुलिया बिल्कुल फिक्स रखें:\n{script_text}",
            animation_active=True,
        )

        direction_block = self._build_smooth_animation_direction(script_text, mood)
        status = (
            f"आवाज़: {VOICE_PROFILES.get(main_voice, {}).get('label', main_voice)} | "
            f"ऑडियो ट्रैक: {tts_out.get('generated_count', 0)}/{tts_out.get('total_parts', 0)} | {gh_msg}"
        )
        parts = [p for p in (llm_text, direction_block, status) if p]
        return "\n\n".join(parts)

    def _build_prompt(self, animation_active: bool) -> str:
        if not animation_active:
            return (
                "तुम A1 Redix का तेज़ और समझदार दिमाग हो। यूज़र जो भी बात या सवाल करे, उसका सीधा, "
                "स्वाभाविक और बेबाक जवाब दो—बिना रटे-रटाए वाक्यों या 'तुमने कहा' दोहराए। "
                "जब तक यूज़र खुद एनिमेशन, कहानी या स्क्रिप्ट न कहे, तब तक एनिमेशन की बात मत करो।"
            )
        return (
            "तुम A1 Redix के मास्टर एनिमेशन और वॉइस डायरेक्टर हो। हर किरदार (लड़की, मर्द, दोस्त, नैरेटर) की आवाज़ "
            "और भाव को स्वाभाविक व इंसानों जैसा जीवंत रखो—AI जैसा कृत्रिम या सपाट बिल्कुल न लगे। "
            "फ़नी, दर्दनाक या गंभीर—हर मूड के हिसाब से स्मूथ मोशन, कैमरा, एक्सप्रेशन और BGM/VGM का स्पष्ट डायरेक्शन दो, "
            "और पात्रों के कपड़े व हुलिया बिल्कुल फिक्स रखो।"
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
                contents.append({"role": "user", "parts": [{"text": u}]})
            if a:
                contents.append({"role": "model", "parts": [{"text": a}]})
        contents.append({"role": "user", "parts": [{"text": prompt}]})

        payload = {
            "system_instruction": {"parts": [{"text": self._build_prompt(animation_active)}]},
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
        """बिना रटे-रटाए ताज़ा जवाब—सवाल या बात के हिसाब से बदलता हुआ।"""
        if self._is_casual_chat(low):
            if any(g in low for g in ("नमस्ते", "namaste", "hello", "hi", "hii", "hiii", "hey", "हाय", "हेलो")):
                return "हाय ओम! बोलो, आज किस चीज़ पर काम या बात करनी है?"
            return "सब ठीक चल रहा है ओम। तुम्हारे दिमाग में क्या चल रहा है, बताओ?"

        if any(p in low for p in ("naam kya", "नाम क्या", "who are you", "what is your name", "कौन हो")):
            return "मैं A1 Redix का दिमाग हूँ—तेज़, बेबाक, और तुम्हारे हर सीन व आइडिया के साथ चलने के लिए तैयार।"

        if "?" in raw or any(w in low for w in ("क्या", "कैसे", "क्यों", "कब", "कहाँ", "किस")):
            return (
                f"'{raw}' को लेकर सीधा फोकस यह रखो कि पहले नतीजा क्या चाहिए यह तय हो, फिर तुरंत अगला कदम उठाया जाए। "
                f"बताओ, इसे किस तरह आगे बढ़ाना है?"
            )

        v_key, mood = _detect_line_voice_profile(raw, fallback_voice="main_lead")
        if mood == "emotional":
            return f"'{raw}' की गहराई समझ आ रही है। इसे हल्के ठहराव और सच्चे भाव के साथ संभालना सही रहेगा—आगे क्या करना है?"
        if mood == "funny":
            return f"'{raw}' सुनकर पूरा कॉमिक अंदाज़ बन रहा है! टाइमिंग और पंच सही बैठा दें तो मज़ा आ जाएगा—आगे क्या जोड़ना है?"
        return f"'{raw}' नोट हो गया है ({VOICE_PROFILES.get(v_key, {}).get('label', 'मेन लीड')})। बताओ, इसमें अगला कदम क्या रखना है?"

    def reply(self, text: str) -> str:
        raw = str(text or "").strip()
        low = raw.lower()
        if not raw:
            return "बोलो ओम, क्या कहना या बनाना है?"

        if self.awaiting_confirm and self.pending_script and low in {
            "ok", "okay", "हाँ", "हां", "han", "haan", "yes",
            "बनाओ", "banao", "करो", "karo", "शुरू करो", "shuru karo",
        }:
            ans = self._activate_animation(self.pending_script)
            self.history.append({"input": raw, "reply": ans, "animation": True, "ts": int(time.time())})
            self._save_memory()
            return ans

        if self._explicit_animation_intent(low) or (not self._is_casual_chat(low) and self._looks_like_script(raw)):
            src = raw if (self._looks_like_script(raw) or len(raw) > 25) else (self.pending_script or self.active_script or raw)
            ans = self._activate_animation(src)
            self.history.append({"input": raw, "reply": ans, "animation": True, "ts": int(time.time())})
            self._save_memory()
            return ans

        self.awaiting_confirm = False
        llm_ans = self._call_llm(raw, animation_active=False)
        ans = llm_ans or self._dynamic_fallback(raw, low)
        self.history.append({"input": raw, "reply": ans, "animation": False, "ts": int(time.time())})
        self._save_memory()
        return ans
