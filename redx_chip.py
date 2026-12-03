import re


class RedxAdvanceChip:
    """REDX की सबसे तेज़ और समझदार चिप: क्या, क्यों, कैसे समझकर स्क्रिप्ट से बेहतरीन सीन/एनीमेशन ब्लूप्रिंट बनाती है।"""

    def __init__(self):
        self.locked_characters = {}
        self.locked_outfits = {}
        self.blueprints = []
        self.active_mood = "focused"

    def lock_character(self, name, voice_profile="Locked Character Voice", outfit="Locked Outfit"):
        clean = (name or "").strip()
        if not clean:
            return
        self.locked_characters[clean] = voice_profile
        if outfit:
            self.locked_outfits[clean] = outfit

    def _split_lines(self, script_text):
        raw = (script_text or "").strip()
        if not raw:
            return []
        parts = [p.strip() for p in re.split(r"[।\n]+", raw) if p.strip()]
        if not parts:
            parts = [raw]
        return parts[:12]

    def _analyze_what_why_how(self, line):
        low = (line or "").lower()

        if any(w in low for w in ("चिल्ला", "गुस्सा", "लड़ाई", "हमला", "धोखा", "गद्दार")):
            what = "तीव्र टकराव या गुस्से का पल"
            why = "भावनात्मक दबाव और टकराव को चरम पर दिखाने के लिए"
            how = "तेज़ कैमरा कट, ज़ूम-इन और तीखी लाइटिंग/कंट्रास्ट के साथ"
            cam = "Dynamic Push-In & Sharp Cut"
        elif any(w in low for w in ("रो", "उदास", "दर्द", "खामोश", "अकेल", "भारी")):
            what = "खामोशी या भावनात्मक गहराई का दृश्य"
            why = "दर्शक को पात्र के भीतर चल रहे दर्द या सोच से जोड़ने के लिए"
            how = "धीमा कैमरा मूव, क्लोज़-अप एक्सप्रेशन और शांत बैकग्राउंड टोन के साथ"
            cam = "Slow Emotional Close-Up"
        elif any(w in low for w in ("देखा", "पहुंच", "निकला", "आया", "खड़ा", "सामने")):
            what = "नया प्रवेश या दृश्य का मोड़"
            why = "कहानी की अगली दिशा और सेटिंग का परिचय देने के लिए"
            how = "वाइड-टू-मीडियम ट्रैकिंग शॉट और स्पष्ट बैकग्राउंड फ़ोकस के साथ"
            cam = "Wide-to-Medium Reveal Pan"
        else:
            what = "कथा को आगे बढ़ाने वाला मुख्य सीन"
            why = "स्क्रिप्ट की घटना को साफ़ और क्रमबद्ध तरीके से दिखाने के लिए"
            how = "स्थिर कैमरा फ्रेम, साफ़ पात्र मुद्रा और सहज ट्रांज़िशन के साथ"
            cam = "Smooth Story Tracking Frame"

        return {
            "what": what,
            "why": why,
            "how": how,
            "camera": cam,
        }

    def build_video_blueprint(self, script_text, context_hint=None):
        lines = self._split_lines(script_text)
        scenes = []
        total_sec = 0

        for idx, line in enumerate(lines, start=1):
            dur = max(4, min(14, len(line.split()) + 4))
            total_sec += dur
            meta = self._analyze_what_why_how(line)
            scenes.append(
                {
                    "scene": idx,
                    "duration_sec": dur,
                    "what": meta["what"],
                    "why": meta["why"],
                    "how": meta["how"],
                    "camera": meta["camera"],
                    "narration": line,
                }
            )

        bp = {
            "context": context_hint or "story_and_animation",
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
            return "कोई सीन नहीं बन पाया।"
        s1 = bp["scenes"][0]
        locks = ""
        if bp.get("locked_characters"):
            locks = f" | लॉक पात्र: {', '.join(bp['locked_characters'].keys())}"
        return (
            f"एडवांस चिप ने {bp['total_scenes']} सीन (~{bp['estimated_sec']}s) का बेहतर एनीमेशन/वीडियो ब्लूप्रिंट बना लिया है"
            f"{locks}। सीन-1 में क्या: {s1['what']} | क्यों: {s1['why']} | कैसे: {s1['how']}।"
        )

