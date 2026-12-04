import re


class RedxAdvanceChip:
    """REDX की एडवांस डायरेक्टर चिप: व्यू, दिन/रात, घर/लोकेशन, कैरेक्टर और सीन-फिट तय करती है।"""

    def __init__(self):
        self.locked_characters = {}
        self.locked_outfits = {}
        self.locked_bgm = {}
        self.blueprints = []

    def lock_character(self, name, voice_profile=None, outfit=None, bgm=None):
        clean = (name or "").strip()
        if not clean:
            return
        if clean not in self.locked_characters:
            self.locked_characters[clean] = voice_profile or f"FixedVoice_{clean}"
        if clean not in self.locked_outfits:
            self.locked_outfits[clean] = outfit or f"FixedOutfit_{clean}"
        if bgm and clean not in self.locked_bgm:
            self.locked_bgm[clean] = bgm

    def _detect_characters(self, text):
        raw = text or ""
        found = []
        if "किल्लू" in raw:
            self.lock_character(
                "किल्लू",
                voice_profile="FixedStoryVoice_Killu",
                outfit="FixedSignatureOutfit_Killu",
                bgm="EmotionalStoryPulse_BGM",
            )
            found.append("किल्लू")
        for m in re.findall(r"\b([A-Z][a-z]{2,15})\b", raw):
            if m.lower() not in ("scene", "video", "redx", "bgm", "the", "and", "with", "shot", "day", "night"):
                self.lock_character(m)
                if m not in found:
                    found.append(m)
        if not found:
            found = list(self.locked_characters.keys()) if self.locked_characters else ["मुख्य पात्र (किल्लू)"]
        return found

    def _split_lines(self, script_text):
        raw = (script_text or "").strip()
        if not raw:
            return []
        parts = [p.strip() for p in re.split(r"[।\n]+", raw) if p.strip()]
        if not parts:
            parts = [raw]
        return parts[:20]

    def _direct_scene(self, idx, line, chars):
        low = (line or "").lower()
        words = (line or "").split()
        dur = max(4, min(15, len(words) + 4))

        if any(w in low for w in ("चिल्ला", "गुस्सा", "लड़ाई", "हमला", "धोखा", "गद्दार", "वार", "खतरा")):
            return {
                "scene": idx,
                "duration_sec": dur,
                "time_of_day": "रात (Night — तीखी लाइटिंग और तनाव)",
                "view": "क्लोज़-अप से वाइड एक्शन व्यू",
                "place": "सुनसान सड़क या पुराने घर का आँगन",
                "characters": chars,
                "bgm": "HighTensionPercussion_BGM",
                "what_fits": "तीव्र टकराव, तेज़ हाव-भाव और तीखी बीट सबसे अच्छी लगेगी",
                "camera": "Dynamic Push-In & Sharp Cut",
                "narration": line,
            }

        if any(w in low for w in ("रो", "उदास", "दर्द", "खामोश", "अकेल", "भारी", "आँसू", "आंसू", "याद", "रात")):
            return {
                "scene": idx,
                "duration_sec": dur,
                "time_of_day": "रात (Night — चाँदनी / हल्की लैंप लाइट)",
                "view": "इमोशनल क्लोज़-अप और खिड़की/छत का शांत व्यू",
                "place": "घर का कमरा या छत का कोना",
                "characters": chars,
                "bgm": "SoftPianoAmbient_BGM",
                "what_fits": "खामोशी, धीमा कैमरा मूव और हल्का पियानो बीजीएम सबसे अच्छा लगेगा",
                "camera": "Slow Emotional Close-Up",
                "narration": line,
            }

        if any(w in low for w in ("सुबह", "दिन", "देखा", "पहुंच", "निकला", "आया", "खड़ा", "सामने", "मोड़", "मोड")):
            return {
                "scene": idx,
                "duration_sec": dur,
                "time_of_day": "दिन (Day — साफ़ धूप और खुला माहौल)",
                "view": "वाइड एस्टेब्लिशिंग व्यू से मीडियम ट्रैकिंग व्यू",
                "place": "गाँव/शहर का रास्ता, घर के बाहर या चौक",
                "characters": chars,
                "bgm": "SuspenseDroneReveal_BGM",
                "what_fits": "साफ़ विज़ुअल डिटेल, लोकेशन का व्यू और सस्पेंस/रिवील बीजीएम अच्छा लगेगा",
                "camera": "Reveal Pan & Medium Tracking",
                "narration": line,
            }

        return {
            "scene": idx,
            "duration_sec": dur,
            "time_of_day": "दिन (Day — साफ़ प्राकृतिक रोशनी)",
            "view": "मीडियम स्टोरी व्यू",
            "place": "घर का मुख्य हिस्सा या कहानी का तय स्थान",
            "characters": chars,
            "bgm": "CleanNarrativeScore_BGM",
            "what_fits": "साफ़ संवाद, स्थिर फ़्रेम और संतुलित बैकग्राउंड स्कोर अच्छा लगेगा",
            "camera": "Smooth Story Frame",
            "narration": line,
        }

    def build_animation_blueprint(self, script_text, mode_hint="director_plan"):
        try:
            chars = self._detect_characters(script_text or "")
            lines = self._split_lines(script_text)
            scenes = [self._direct_scene(i, line, chars) for i, line in enumerate(lines, start=1)]
            total_sec = sum(s["duration_sec"] for s in scenes)

            bp = {
                "mode": mode_hint,
                "total_scenes": len(scenes),
                "estimated_sec": total_sec,
                "scenes": scenes,
                "locked_characters": dict(self.locked_characters),
                "locked_outfits": dict(self.locked_outfits),
                "locked_bgm": dict(self.locked_bgm),
            }
            self.blueprints.append(bp)
            return bp
        except Exception:
            return {
                "mode": mode_hint,
                "total_scenes": 0,
                "estimated_sec": 0,
                "scenes": [],
                "locked_characters": dict(self.locked_characters),
                "locked_outfits": dict(self.locked_outfits),
                "locked_bgm": dict(self.locked_bgm),
            }

    def format_blueprint_summary(self, bp):
        if not bp or not bp.get("scenes"):
            return "अभी कोई सीन नहीं बन पाया।"
        s1 = bp["scenes"][0]
        c_txt = ", ".join(s1.get("characters", []))
        return (
            f"एडवांस चिप ने {bp['total_scenes']} सीन (~{bp['estimated_sec']}s) का प्लान बनाया है। "
            f"सीन-1 में समय: {s1['time_of_day']} | व्यू: {s1['view']} | "
            f"घर/जगह: {s1['place']} | कैरेक्टर: {c_txt} | BGM: {s1['bgm']} | "
            f"क्या अच्छा लगेगा: {s1['what_fits']}।"
        )
