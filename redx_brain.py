import base64
import json
import os
import re
import time
import urllib.error
import urllib.request


class CharacterLock:
    def __init__(
        self,
        name="मुख्य पात्र",
        outfit="",
        look="",
        voice_style="",
        photo_ref="",
        voice_name="hi-IN-Wavenet-D",
        speaking_rate=1.0,
        pitch=0.0,
    ):
        self.name = name
        self.outfit = outfit
        self.look = look
        self.voice_style = voice_style
        self.photo_ref = photo_ref
        self.voice_name = voice_name
        self.speaking_rate = speaking_rate
        self.pitch = pitch

    def to_dict(self):
        return {
            "name": self.name,
            "outfit": self.outfit,
            "look": self.look,
            "voice_style": self.voice_style,
            "photo_ref": self.photo_ref,
            "voice_name": self.voice_name,
            "speaking_rate": self.speaking_rate,
            "pitch": self.pitch,
        }

    @classmethod
    def from_dict(cls, d: dict):
        d = d if isinstance(d, dict) else {}
        return cls(
            name=str(d.get("name") or "मुख्य पात्र"),
            outfit=str(d.get("outfit") or "तय पोशाक (बदलेगी नहीं)"),
            look=str(d.get("look") or "तय चेहरा, हाथ-उंगलियां व हुलिया (बदलेगा नहीं)"),
            voice_style=str(d.get("voice_style") or "स्मूथ, स्पष्ट और स्वाभाविक आवाज़"),
            photo_ref=str(d.get("photo_ref") or ""),
            voice_name=str(d.get("voice_name") or "hi-IN-Wavenet-D"),
            speaking_rate=float(d.get("speaking_rate") if d.get("speaking_rate") is not None else 1.0),
            pitch=float(d.get("pitch") if d.get("pitch") is not None else 0.0),
        )


class GoogleTTSClient:
    """
    Google TTS इंजन (बिना किसी कृत्रिम कोड-लिमिट के):
    1. Google Cloud Text-to-Speech API (v1/text:synthesize)
    2. फ़ॉलबैक: gTTS (यदि उपलब्ध हो)
    लंबे टेक्स्ट को बिना काटे सुरक्षित चंक्स में बाँटकर ऑडियो फ़ाइलें बनाता है।
    """

    def __init__(
        self,
        api_key: str = "",
        language_code: str = "hi-IN",
        voice_name: str = "hi-IN-Wavenet-D",
        speaking_rate: float = 1.0,
        pitch: float = 0.0,
        output_dir: str = "redx_audio_out",
    ):
        self.api_key = str(api_key or "").strip()
        self.language_code = str(language_code or "hi-IN").strip()
        self.voice_name = str(voice_name or "hi-IN-Wavenet-D").strip()
        self.speaking_rate = float(speaking_rate)
        self.pitch = float(pitch)
        self.output_dir = str(output_dir or "redx_audio_out")

    def split_text_unlimited(self, text: str, max_chars: int = 800) -> list:
        clean = str(text or "").strip()
        if not clean:
            return []
        sentences = [s.strip() for s in re.split(r"(?<=[।.!?;\n])\s*", clean) if s.strip()]
        if not sentences:
            sentences = [clean]

        chunks = []
        current = ""
        for s in sentences:
            if len(s) > max_chars:
                if current:
                    chunks.append(current.strip())
                    current = ""
                for start in range(0, len(s), max_chars):
                    part = s[start : start + max_chars].strip()
                    if part:
                        chunks.append(part)
                continue

            if not current:
                current = s
            elif len(current) + 1 + len(s) <= max_chars:
                current = f"{current} {s}"
            else:
                chunks.append(current.strip())
                current = s

        if current.strip():
            chunks.append(current.strip())
        return chunks

    def _call_google_cloud_tts(
        self,
        text: str,
        out_path: str,
        language_code: str = "",
        voice_name: str = "",
        speaking_rate: float = None,
        pitch: float = None,
    ) -> dict:
        if not self.api_key:
            return {"ok": False, "error": "Google TTS API key उपलब्ध नहीं है"}

        lang = str(language_code or self.language_code or "hi-IN")
        v_name = str(voice_name or self.voice_name or "hi-IN-Wavenet-D")
        rate = float(self.speaking_rate if speaking_rate is None else speaking_rate)
        pt = float(self.pitch if pitch is None else pitch)

        url = f"https://texttospeech.googleapis.com/v1/text:synthesize?key={self.api_key}"
        payload = {
            "input": {"text": text},
            "voice": {
                "languageCode": lang,
                "name": v_name,
            },
            "audioConfig": {
                "audioEncoding": "MP3",
                "speakingRate": rate,
                "pitch": pt,
            },
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                raw_resp = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw_resp)
            audio_b64 = str((data or {}).get("audioContent") or "").strip()
            if not audio_b64:
                return {"ok": False, "error": "Google TTS से audioContent खाली आया"}

            audio_bytes = base64.b64decode(audio_b64)
            parent = os.path.dirname(os.path.abspath(out_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(out_path, "wb") as f:
                f.write(audio_bytes)

            return {"ok": True, "engine": "google_cloud_tts", "file_path": out_path}
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, Exception) as exc:
            return {"ok": False, "error": str(exc)}

    def _call_gtts_fallback(self, text: str, out_path: str, lang_short: str = "hi") -> dict:
        try:
            from gtts import gTTS  # type: ignore
        except Exception:
            return {"ok": False, "error": "gTTS पैकेज उपलब्ध नहीं है"}

        try:
            parent = os.path.dirname(os.path.abspath(out_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            tts = gTTS(text=text, lang=lang_short)
            tts.save(out_path)
            return {"ok": True, "engine": "gtts", "file_path": out_path}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def synthesize_chunk(
        self,
        text: str,
        out_path: str,
        language_code: str = "",
        voice_name: str = "",
        speaking_rate: float = None,
        pitch: float = None,
    ) -> dict:
        res = self._call_google_cloud_tts(
            text=text,
            out_path=out_path,
            language_code=language_code,
            voice_name=voice_name,
            speaking_rate=speaking_rate,
            pitch=pitch,
        )
        if res.get("ok"):
            return res

        lang_full = str(language_code or self.language_code or "hi-IN")
        lang_short = lang_full.split("-")[0] if "-" in lang_full else lang_full
        fb = self._call_gtts_fallback(text=text, out_path=out_path, lang_short=lang_short or "hi")
        if fb.get("ok"):
            return fb

        return {
            "ok": False,
            "error": f"Cloud TTS: {res.get('error')} | Fallback: {fb.get('error')}",
            "file_path": out_path,
        }

    def synthesize_long_text(
        self,
        text: str,
        prefix: str = "redx_line",
        voice_name: str = "",
        speaking_rate: float = None,
        pitch: float = None,
        max_chars: int = 800,
    ) -> dict:
        parts = self.split_text_unlimited(text=text, max_chars=max_chars)
        os.makedirs(self.output_dir, exist_ok=True)
        tracks = []
        for idx, chunk in enumerate(parts, start=1):
            fname = f"{prefix}_{idx:04d}.mp3"
            fpath = os.path.join(self.output_dir, fname)
            r = self.synthesize_chunk(
                text=chunk,
                out_path=fpath,
                voice_name=voice_name,
                speaking_rate=speaking_rate,
                pitch=pitch,
            )
            tracks.append(
                {
                    "part": idx,
                    "text": chunk,
                    "ok": bool(r.get("ok")),
                    "engine": r.get("engine", ""),
                    "file_path": fpath,
                    "error": r.get("error", ""),
                }
            )

        success_count = sum(1 for t in tracks if t["ok"])
        return {
            "ok": success_count == len(tracks) and len(tracks) > 0,
            "total_parts": len(tracks),
            "generated_count": success_count,
            "tracks": tracks,
        }


class RedxBrain:
    """
    REDX दिमाग + Google TTS:
    - सामान्य बातचीत पर स्क्रिप्ट/एनिमेशन नहीं थोपता।
    - जब यूज़र स्क्रिप्ट देकर एनिमेशन बनाने को कहता है, तब स्क्रिप्ट को बिना किसी कोड-लिमिट के
       हिस्सों में बाँटता है और Google TTS से ऑडियो तैयार करता है।
    """

    def __init__(
        self,
        memory_path=None,
        api_key: str = "",
        tts_api_key: str = "",
        model: str = "gemini-2.5-flash",
        endpoint: str = "",
        tts_voice: str = "hi-IN-Wavenet-D",
        audio_dir: str = "redx_audio_out",
    ):
        self.memory_path = memory_path or "redx_brain_memory.json"
        self.api_key = str(api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
        self.model = str(model or os.environ.get("REDX_GEMINI_MODEL") or "gemini-2.5-flash").strip()
        self.endpoint = str(endpoint or os.environ.get("REDX_LLM_ENDPOINT") or "").strip()

        self.locked_photo = ""
        self.active_script = ""
        self.animation_ready = False
        self.characters = [
            CharacterLock("मुख्य पात्र 1", "तय पोशाक", "तय चेहरा व उंगलियां", "स्मूथ व स्पष्ट", voice_name="hi-IN-Wavenet-D"),
            CharacterLock("मुख्य पात्र 2", "तय पोशाक", "तय चेहरा व उंगलियां", "स्वाभाविक व तीखा", voice_name="hi-IN-Wavenet-A"),
            CharacterLock("मुख्य पात्र 3", "तय पोशाक", "तय चेहरा व उंगलियां", "संतुलित व गहरी", voice_name="hi-IN-Wavenet-B"),
        ]
        self.history = []
        self._load_memory()

        if not self.api_key:
            self.api_key = self._load_key_from_assets("gemini_key.txt")

        resolved_tts_key = str(
            tts_api_key
            or os.environ.get("GOOGLE_TTS_API_KEY")
            or self._load_key_from_assets("google_tts_key.txt")
            or self.api_key
            or ""
        ).strip()

        self.tts = GoogleTTSClient(
            api_key=resolved_tts_key,
            language_code="hi-IN",
            voice_name=tts_voice,
            output_dir=audio_dir,
        )

    def _load_key_from_assets(self, filename: str) -> str:
        candidates = [
            os.path.join(os.getcwd(), "assets", filename),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", filename),
            os.path.join("assets", filename),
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
                    self.active_script = str(data.get("active_script") or "")
                    self.animation_ready = bool(data.get("animation_ready", False))
                    self.history = list(data.get("history") or [])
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
                        "active_script": self.active_script,
                        "animation_ready": self.animation_ready,
                        "characters": [c.to_dict() for c in self.characters[:3]],
                        "history": self.history,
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

    def _is_greeting_or_casual(self, low: str) -> bool:
        casual = {
            "hi", "hii", "hiii", "hello", "hey", "namaste", "नमस्ते", "हाय", "हेलो",
            "kaise ho", "kya haal", "कैसे हो", "क्या हाल", "how are you", "ok", "okay", "ठीक है",
        }
        return low in casual

    def _wants_animation_build(self, raw: str) -> bool:
        low = raw.lower()
        triggers = (
            "एनिमेशन बनाओ", "animation banao", "make animation", "animate this",
            "इसका एनिमेशन", "स्क्रिप्ट का एनिमेशन", "एनिमेशन तैयार करो",
        )
        has_trigger = any(t in low for t in triggers)
        looks_like_script = ("\n" in raw and len(raw) >= 40) or any(
            k in low for k in ("सीन 1", "scene 1", "संवाद:", "dialogue:", "स्क्रिप्ट:", "script:")
        )
        return has_trigger or looks_like_script

    def generate_script_tts(self, script_text: str, speaker_index: int = 0) -> dict:
        char = self.characters[speaker_index % len(self.characters)] if self.characters else CharacterLock()
        return self.tts.synthesize_long_text(
            text=script_text,
            prefix=f"redx_c{speaker_index + 1}",
            voice_name=char.voice_name,
            speaking_rate=char.speaking_rate,
            pitch=char.pitch,
        )

    def _build_system_prompt(self, script_mode: bool) -> str:
        if not script_mode:
            return (
                "तुम REDX हो। यूज़र जो भी आम बात या सवाल पूछे, उसका सीधा, साफ और स्वाभाविक जवाब दो। "
                "जब तक यूज़र खुद स्क्रिप्ट न दे या एनिमेशन बनाने को न कहे, तब तक स्क्रिप्ट या एनिमेशन मत थोपो। "
                "जिस भाषा में यूज़र बात करे (हिंदी या Hinglish), उसी में जवाब दो।"
            )
        return (
            "तुम REDX हो। यूज़र ने स्क्रिप्ट/एनिमेशन का काम शुरू किया है। "
            "मुख्य पात्रों (1-3), लॉक फ़ोटो, चेहरे/आँख/उंगलियों/शरीर की बारीक हरकत, "
            "और Google TTS के ज़रिए स्वाभाविक आवाज़ के हिसाब से स्पष्ट और सटीक जवाब दो।"
        )

    def _call_llm(self, prompt: str, script_mode: bool) -> str:
        if not self.api_key and not self.endpoint:
            return ""

        contents = []
        for item in self.history[-20:]:
            u_txt = str(item.get("input") or "").strip()
            a_txt = str(item.get("reply") or "").strip()
            if u_txt:
                contents.append({"role": "user", "parts": [{"text": u_txt}]})
            if a_txt:
                contents.append({"role": "model", "parts": [{"text": a_txt}]})
        contents.append({"role": "user", "parts": [{"text": prompt}]})

        payload = {
            "system_instruction": {"parts": [{"text": self._build_system_prompt(script_mode)}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.75},
        }

        if self.endpoint:
            url = self.endpoint
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            body = json.dumps(
                {"prompt": prompt, "model": self.model, "history": contents},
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

    def _fallback_reply(self, raw: str, low: str, script_mode: bool) -> str:
        if self._is_greeting_or_casual(low):
            if low in ("hi", "hii", "hiii", "hello", "hey", "namaste", "नमस्ते", "हाय", "हेलो"):
                return "नमस्ते! बताओ, अभी क्या बात करनी है? जब स्क्रिप्ट दोगे और एनिमेशन को कहोगे, तभी एनिमेशन शुरू करेंगे।"
            if any(p in low for p in ("kaise ho", "kya haal", "कैसे हो", "क्या हाल", "how are you")):
                return "मैं बिल्कुल ठीक हूँ। तुम बताओ, आज क्या चल रहा है?"
            return "ठीक है, समझ गया।"

        if any(
            p in low
            for p in (
                "tumhara naam kya", "tera naam kya", "apna naam bata", "naam kya hai",
                "तुम्हारा नाम क्या", "तेरा नाम क्या", "नाम क्या है", "who are you", "what is your name",
            )
        ):
            return "मेरा नाम REDX है।"

        if script_mode:
            tts_res = self.generate_script_tts(raw)
            return (
                f"स्क्रिप्ट मोड चालू। Google TTS पार्ट्स: {tts_res.get('generated_count', 0)}/{tts_res.get('total_parts', 0)} "
                f"(फ़ोल्डर: {self.tts.output_dir})।"
            )

        return f"तुमने कहा: \"{raw}\" — सीधा जवाब तैयार है।"

    def reply(self, text: str) -> str:
        raw = str(text or "").strip()
        low = raw.lower()
        if not raw:
            return "बोलो, क्या पूछना या कहना है?"

        script_mode = self._wants_animation_build(raw)
        if script_mode:
            self.active_script = raw
            self.animation_ready = True

        llm_ans = self._call_llm(raw, script_mode=script_mode)
        final_ans = llm_ans or self._fallback_reply(raw, low, script_mode=script_mode)

        self.history.append({
            "input": raw,
            "reply": final_ans,
            "script_mode": script_mode,
            "ts": int(time.time()),
        })
        self._save_memory()
        return final_ans
