import difflib
import os
import re


class RedxBrain:
    def __init__(self):
        self.last_media_path = ""
        self.last_media_name = ""
        self.last_media_kind = ""
        self.memory_notes = []

        self._intent_keywords = {
            "animation": [
                "anim", "animation", "cartoon", "story", "kahani", "scene",
                "character", "motion", "bg", "background", "bgm", "music",
                "sound", "एनीमेशन", "कार्टून", "कहानी", "सीन", "बैकग्राउंड",
                "बीजीएम", "म्यूजिक",
            ],
            "cut_edit": [
                "cut", "trim", "clip", "split", "short", "shorts", "reel",
                "reels", "hook", "highlight", "edit", "editing", "fast",
                "kaat", "kat", "काट", "कट", "एडिट", "शॉर्ट", "रील",
            ],
            "voice_audio": [
                "voice", "dub", "dubbing", "audio", "narration", "mic",
                "aawaz", "awaz", "आवाज", "वॉइस", "डब", "ऑडियो",
            ],
        }

    def set_media(self, path="", name="", kind=""):
        if path:
            self.last_media_path = str(path).strip()
        if name:
            self.last_media_name = str(name).strip()
        elif self.last_media_path:
            self.last_media_name = os.path.basename(self.last_media_path)
        if kind:
            self.last_media_kind = str(kind).strip()

    def remember(self, note):
        clean = (note or "").strip()
        if clean and clean not in self.memory_notes:
            self.memory_notes.append(clean)
            self.memory_notes = self.memory_notes[-60:]

    def _clean_typo_noise(self, raw_text):
        txt = (raw_text or "").strip()
        if not txt:
            return ""
        tokens = re.findall(r"[A-Za-z0-9\u0900-\u097F]+", txt)
        known_vocab = [
            "animation", "story", "scene", "background", "bgm", "music",
            "voice", "dubbing", "audio", "edit", "cut", "trim", "shorts", "reel",
            "video", "photo", "gallery", "save",
        ]
        corrected = []
        for tok in tokens:
            low = tok.lower()
            if len(low) >= 4 and low.isascii():
                match = difflib.get_close_matches(low, known_vocab, n=1, cutoff=0.72)
                if match:
                    corrected.append(match[0])
                    continue
            corrected.append(tok)
        return " ".join(corrected)

    def _detect_intent(self, cleaned_low):
        scores = {"animation": 0, "cut_edit": 0, "voice_audio": 0}
        for intent, kws in self._intent_keywords.items():
            for kw in kws:
                if kw in cleaned_low:
                    scores[intent] += 1
        best = max(scores, key=lambda k: scores[k])
        if scores[best] == 0:
            return "pro_studio"
        return best

    def _detect_vibe(self, cleaned_low):
        if any(w in cleaned_low for w in ("sad", "emotional", "dukhi", "dard", "इमोशनल", "दुख")):
            return (
                "Emotional & Deep",
                "Moody soft dark/warm background with slow camera drift",
                "Gentle piano / ambient pad (-17 dB) with soft emotional rise",
            )
        if any(w in cleaned_low for w in ("funny", "comedy", "roast", "masti", "कॉमेडी", "रोस्ट", "मस्ती")):
            return (
                "Punchy Comedy / Roast",
                "Dynamic high-contrast visuals with crisp zoom reactions",
                "Upbeat quirky groove & clean punchy sound hits",
            )
        if any(w in cleaned_low for w in ("action", "fight", "war", "thriller", "suspense", "एक्शन", "सस्पेंस")):
            return (
                "High-Energy / Thriller",
                "Dramatic high-contrast scene with motion depth & impact beats",
                "Driving bass pulse & tension risers balanced under voice",
            )
        return (
            "VIP Creator Polish",
            "Clean high-contrast scene with smooth motion & clear focal subject",
            "Balanced modern BGM (-16 dB) keeping voice sharp & natural",
        )

    def process_request(self, user_text="", media_path="", media_name="", media_kind=""):
        if media_path or media_name or media_kind:
            self.set_media(path=media_path, name=media_name, kind=media_kind)

        raw = (user_text or "").strip()
        cleaned = self._clean_typo_noise(raw)
        low = cleaned.lower()
        self.remember(cleaned or raw)

        intent = self._detect_intent(low)
        vibe, bg_tip, bgm_tip = self._detect_vibe(low)

        media_line = ""
        if self.last_media_name or self.last_media_path:
            m_name = self.last_media_name or "REDX_Video"
            m_kind = self.last_media_kind or "Video"
            media_line = f"\nMedia: {m_name} ({m_kind})"

        if intent == "animation":
            plan = [
                "Hook first 3s -> clear story beats -> smooth payoff",
                f"Background: {bg_tip}",
                f"BGM: {bgm_tip}",
            ]
            head = "Animation & Story Direction"
        elif intent == "cut_edit":
            plan = [
                "Remove dead pauses, keep strong hooks & clean pacing",
                f"Background & Frame: {bg_tip}",
                f"BGM: {bgm_tip}",
            ]
            head = "Smart Cut & Pacing Plan"
        elif intent == "voice_audio":
            plan = [
                "Prioritize voice clarity, smooth transitions & clean timing",
                f"Visual sync: {bg_tip}",
                f"BGM mix: {bgm_tip}",
            ]
            head = "Voice & Audio Balance"
        else:
            plan = [
                "Smart cleanup ignoring any stray/mistyped words",
                f"Background: {bg_tip}",
                f"BGM: {bgm_tip}",
            ]
            head = "REDX VIP Smart Plan"

        lines = [
            f"REDX ({head} | {vibe}):{media_line}",
            f"- {plan[0]}",
            f"- {plan[1]}",
            f"- {plan[2]}",
            "Ready to save to Gallery below.",
        ]
        return "\n".join(lines)
