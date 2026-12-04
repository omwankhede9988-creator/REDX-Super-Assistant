import re


class RedxAdvanceChip:
    """REDX की एडवांस चिप: बीजीएम, विज़ुअल फिट, सीन डायरेक्शन और कैरेक्टर की एक ही आवाज़/कपड़े लॉक।"""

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

    def _auto_detect_and_lock(self, text):
        raw = text or ""
        if "किल्लू" in raw:
            self.lock_character(
                "किल्लू",
                voice_profile="FixedDeepStoryVoice_Killu",
                outfit="FixedSignatureOutfit_Killu",
                bgm="EmotionalStoryPulse_BGM",
            )
        for m in re.findall(r"\b([A-Z][a-z]{2,15})\b", raw):
            if m.lower() not in ("scene", "video", "redx", "bgm", "the", "and", "with", "shot"):
                self.lock_character(m)

    def _split_lines(self, script_text):
        raw = (script_text or "").strip()
        if not raw:
            return []
        parts = [p.strip() for p in re.split(r"[।\n]+", raw) if p.strip()]
        if not parts:
            parts = [raw]
        return parts[:20]

    def _pick_bgm_and_style(self, line):
        low = (line or "").lower()
        if any(w in low for w in ("चिल्ला", "गुस्सा", "लड़ाई", "हमला", "धोखा", "गद्दार", "वार", "खतरा")):
            return {
                "bgm": "HighTensionPercussion_BGM",
                "what": "तीव्र टकराव या विश्वासघात का दृश्य",
                "why": "कहानी के तनाव और असर को चरम पर दिखाने के लिए",
                "how": "तेज़ कैमरा कट, ज़ूम-इन और तीखे बीजीएम बीट के साथ",
                "camera": "Dynamic Push-In & Action Cut",
            }
        if any(w in low for w in ("रो", "उदास", "दर्द", "खामोश", "अकेल", "भारी", "आँसू", "आंसू", "याद")):
            return {
                "bgm": "SoftPianoAmbient_BGM",
                "what": "खामोशी या भावनात्मक गहराई का दृश्य",
                "why": "दर्शक को पात्र के दिल के दर्द और अकेलेपन से जोड़ने के लिए",
                "how": "धीमा कैमरा मूव, क्लोज़-अप और हल्के पियानो/एम्बिएंट बीजीएम के साथ",
                "camera": "Slow Emotional Close-Up",
            }
        if any(w in low for w in ("देखा", "पहुंच", "निकला", "आया", "खड़ा", "सामने", "मोड़", "मोड", "अचानक")):
            return {
                "bgm": "SuspenseDroneReveal_BGM",
                "what": "नया प्रवेश या कहानी का अहम मोड़",
                "why": "अगले मोड़ और माहौल की स्पष्ट झलक दिखाने के लिए",
                "how": "वाइड-से-मीडियम ट्रैकिंग शॉट और सस्पेंस/रिवील बीजीएम के साथ",
                "camera": "Reveal Pan & Medium Tracking",
            }
        return {
            "bgm": "CleanNarrativeScore_BGM",
            "what": "कहानी को आगे बढ़ाने वाला मुख्य दृश्य",
            "why": "सीन को साफ़, स्वाभाविक और जुड़ाव भरा रखने के लिए",
            "how": "स्थिर फ़्रेम, साफ़ पात्र मूवमेंट और संतुलित बैकग्राउंड स्कोर के साथ",
            "camera": "Smooth Story Frame",
        }

    def build_animation_blueprint(self, script_text, mode_hint="full_director"):
        try:
            self._auto_detect_and_lock(script_text or "")
            lines = self._split_lines(script_text)
            scenes = []
            total_sec = 0

            for idx, line in enumerate(lines, start=1):
                dur = max(4, min(15, len(line.split()) + 4))
                total_sec += dur
                style = self._pick_bgm_and_style(line)
                scenes.append(
                    {
                        "scene": idx,
                        "duration_sec": dur,
                        "bgm": style["bgm"],
                        "what": style["what"],
                        "why": style["why"],
                        "how": style["how"],
                        "camera": style["camera"],
                        "narration": line,
                    }
                )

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
        locks_txt = ""
        if bp.get("locked_characters"):
            pairs = [
                f"{k} (आवाज़ व कपड़े लॉक)"
                for k in bp["locked_characters"].keys()
            ]
            locks_txt = f" | लॉक पात्र: {', '.join(pairs)}"
        return (
            f"एडवांस चिप ने {bp['total_scenes']} सीन (~{bp['estimated_sec']}s) का प्लान बना दिया है"
            f"{locks_txt}। सीन-1 में BGM: {s1['bgm']} | कैमरा: {s1['camera']} | "
            f"क्या: {s1['what']} | क्यों: {s1['why']} | कैसे: {s1['how']}।"
        )

