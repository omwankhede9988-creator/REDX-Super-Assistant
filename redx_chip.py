import re


class RedxAdvanceChip:
    """REDX की एडवांस चिप: स्क्रिप्ट से गहरा सीन-डायरेक्शन, कैरेक्टर/लुक लॉक और एनीमेशन प्लान तैयार करती है।"""

    def __init__(self):
        self.locked_characters = {}
        self.locked_outfits = {}
        self.blueprints = []

    def lock_character(self, name, voice_profile="Consistent Voice", outfit="Consistent Outfit"):
        clean = (name or "").strip()
        if not clean:
            return
        if clean not in self.locked_characters:
            self.locked_characters[clean] = voice_profile
        if outfit and clean not in self.locked_outfits:
            self.locked_outfits[clean] = outfit

    def _auto_detect_characters(self, text):
        # हिंदी/रोमन में संभावित नाम या "किल्लू" जैसे पात्रों को पकड़ना
        if "किल्लू" in text:
            self.lock_character("किल्लू", "Signature Story Voice", "Signature Story Outfit")
        for m in re.findall(r"\b([A-Z][a-z]{2,15})\b", text or ""):
            if m.lower() not in ("scene", "video", "redx", "the", "and", "with", "shot"):
                self.lock_character(m)

    def _split_lines(self, script_text):
        raw = (script_text or "").strip()
        if not raw:
            return []
        parts = [p.strip() for p in re.split(r"[।\n]+", raw) if p.strip()]
        if not parts:
            parts = [raw]
        return parts[:15]

    def _direct_scene(self, idx, line):
        low = (line or "").lower()
        words = (line or "").split()
        dur = max(4, min(15, len(words) + 4))

        if any(w in low for w in ("चिल्ला", "गुस्सा", "लड़ाई", "हमला", "धोखा", "गद्दार", "वार")):
            return {
                "scene": idx,
                "duration_sec": dur,
                "pacing": "Fast / High Tension",
                "emotion": "Anger & Betrayal",
                "what": "टकराव या भावनात्मक विस्फोट का दृश्य",
                "why": "कहानी के तनाव और नाटकीय असर को चरम पर पहुँचाने के लिए",
                "how": "तेज़ कट, ज़ूम-इन, हाई-कंट्रास्ट लाइटिंग और तीखे साउंड क्यू के साथ",
                "camera": "Snap Push-In & Action Cut",
                "narration": line,
            }

        if any(w in low for w in ("रो", "उदास", "दर्द", "खामोश", "अकेल", "भारी", "आँसू", "आंसू")):
            return {
                "scene": idx,
                "duration_sec": dur,
                "pacing": "Slow / Deep",
                "emotion": "Pain & Solitude",
                "what": "खामोशी या भीतरी पीड़ा का दृश्य",
                "why": "दर्शक को पात्र के जज़्बात और अकेलेपन से गहराई से जोड़ने के लिए",
                "how": "धीमा कैमरा मूव, क्लोज़-अप एक्सप्रेशन, सॉफ्ट लाइट और शांत बैकग्राउंड के साथ",
                "camera": "Slow Emotional Close-Up",
                "narration": line,
            }

        if any(w in low for w in ("देखा", "पहुंच", "निकला", "आया", "खड़ा", "सामने", "मोड", "मोड़")):
            return {
                "scene": idx,
                "duration_sec": dur,
                "pacing": "Medium / Reveal",
                "emotion": "Suspense & Discovery",
                "what": "नया प्रवेश या कहानी का अहम मोड़",
                "why": "अगली घटना और माहौल की स्पष्ट तस्वीर दिखाने के लिए",
                "how": "वाइड-से-मीडियम ट्रैकिंग शॉट और स्पष्ट बैकग्राउंड फ़ोकस के साथ",
                "camera": "Reveal Pan & Medium Tracking",
                "narration": line,
            }

        return {
            "scene": idx,
            "duration_sec": dur,
            "pacing": "Steady / Narrative",
            "emotion": "Story Flow",
            "what": "कथा को आगे बढ़ाने वाला मुख्य दृश्य",
            "why": "घटनाक्रम को साफ़ और क्रमबद्ध तरीके से आगे ले जाने के लिए",
            "how": "स्थिर फ़्रेम, साफ़ पात्र मूवमेंट और सहज ट्रांज़िशन के साथ",
            "camera": "Smooth Story Frame",
            "narration": line,
        }

    def build_animation_blueprint(self, script_text, mode_hint="story_animation"):
        self._auto_detect_characters(script_text or "")
        lines = self._split_lines(script_text)
        scenes = [self._direct_scene(i, line) for i, line in enumerate(lines, start=1)]
        total_sec = sum(s["duration_sec"] for s in scenes)

        bp = {
            "mode": mode_hint,
            "total_scenes": len(scenes),
            "estimated_sec": total_sec,
            "scenes": scenes,
            "locked_characters": dict(self.locked_characters),
            "locked_outfits": dict(self.locked_outfits),
        }
        self.blueprints.append(bp)
        return bp

    def format_blueprint_summary(self, bp):
        if not bp or not bp.get("scenes"):
            return "अभी कोई सीन नहीं बन पाया।"
        s1 = bp["scenes"][0]
        locks = ""
        if bp.get("locked_characters"):
            locks = f" | लॉक पात्र: {', '.join(bp['locked_characters'].keys())}"
        return (
            f"एडवांस चिप ने {bp['total_scenes']} सीन (~{bp['estimated_sec']}s) का एनीमेशन ब्लूप्रिंट बना दिया है"
            f"{locks}। सीन-1 [{s1['camera']} | {s1['pacing']}]: क्या—{s1['what']}। "
            f"क्यों—{s1['why']}। कैसे—{s1['how']}।"
        )

