import difflib
import os
import re


class RedxBrain:
    def __init__(self):
        self.last_media_path = ""
        self.last_media_name = ""
        self.last_media_kind = ""
        self.memory_notes = []
        self.last_script = ""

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
        if clean and len(clean) > 1 and clean not in self.memory_notes:
            self.memory_notes.append(clean)
            self.memory_notes = self.memory_notes[-80:]

    def _clean_typo_noise(self, raw_text):
        txt = (raw_text or "").strip()
        if not txt:
            return ""
        tokens = re.findall(r"[A-Za-z0-9\u0900-\u097F]+", txt)
        vocab = [
            "animation", "script", "story", "scene", "voice", "dubbing",
            "audio", "light", "lighting", "background", "bgm", "music",
            "edit", "cut", "trim", "shorts", "reel", "video", "photo",
            "gallery", "save", "render", "background_job",
        ]
        fixed = []
        for tok in tokens:
            low = tok.lower()
            if len(low) >= 4 and low.isascii():
                m = difflib.get_close_matches(low, vocab, n=1, cutoff=0.72)
                if m:
                    fixed.append(m[0])
                    continue
            fixed.append(tok)
        return " ".join(fixed)

    def _extract_script_scenes(self, text):
        parts = [p.strip() for p in re.split(r"[.!?\n।]+", text or "") if p.strip()]
        if not parts:
            return ["सीन 1: दमदार शुरुआत व हुक", "सीन 2: मुख्य कहानी व मोशन", "सीन 3: असरदार अंत"]
        scenes = []
        for idx, seg in enumerate(parts[:5], start=1):
            short_seg = seg if len(seg) <= 55 else seg[:52] + "..."
            scenes.append(f"सीन {idx}: {short_seg}")
        return scenes

    def _detect_mood_pack(self, low):
        if any(k in low for k in ("sad", "emotional", "dukhi", "dard", "इमोशनल", "दुख", "भावना")):
            return {
                "vibe": "इमोशनल व गहरा एनीमेशन",
                "light": "सॉफ्ट रिम लाइट और हल्की शैडो डेप्थ",
                "bg": "धीमी मोशन के साथ गहरा/सॉफ्ट बैकग्राउंड",
                "bgm": "हल्का पियानो / एम्बिएंट बीजीएम (आवाज़ से कम वॉल्यूम पर)",
            }
        if any(k in low for k in ("funny", "comedy", "roast", "masti", "कॉमेडी", "रोस्ट", "मस्ती")):
            return {
                "vibe": "दमदार कॉमेडी / रोस्ट एनीमेशन",
                "light": "ब्राइट की-लाइट और तेज़ हाइलाइट फोकस",
                "bg": "एक्सप्रेसिव मोशन और डायनामिक सीन बैकग्राउंड",
                "bgm": "पंचलाइन के साथ मैच करता तेज़ व मज़ेदार बीजीएम",
            }
        if any(k in low for k in ("action", "fight", "war", "thriller", "suspense", "एक्शन", "सस्पेंस", "खतरनाक")):
            return {
                "vibe": "हाई-इम्पैक्ट एक्शन / सस्पेंस एनीमेशन",
                "light": "ड्रामैटिक कंट्रास्ट लाइट व शार्प एज हाइलाइट",
                "bg": "तेज़ कैमरा मोशन, डेप्थ और एक्शन सीन बैकग्राउंड",
                "bgm": "सस्पेंस और बीट वाला दमदार बीजीएम (आवाज़ साफ़ रखते हुए)",
            }
        return {
            "vibe": "REDX मास्टर एनीमेशन व क्रिएशन",
            "light": "संतुलित प्रो लाइटिंग और साफ़ फोकस",
            "bg": "सीन के मूड के हिसाब से स्मूद एनिमेटेड बैकग्राउंड",
            "bgm": "कहानी की लय के साथ संतुलित बीजीएम",
        }

    def process_request(self, user_text="", media_path="", media_name="", media_kind=""):
        if media_path or media_name or media_kind:
            self.set_media(path=media_path, name=media_name, kind=media_kind)

        raw = (user_text or "").strip()
        cleaned = self._clean_typo_noise(raw)
        low = cleaned.lower()
        if cleaned:
            self.remember(cleaned)
            self.last_script = cleaned

        pack = self._detect_mood_pack(low)
        scenes = self._extract_script_scenes(cleaned or raw)

        media_line = ""
        if self.last_media_name or self.last_media_path:
            media_line = f"\nमीडिया: {self.last_media_name or 'REDX_मीडिया'} ({self.last_media_kind or 'मीडिया'})"

        lines = [
            f"REDX ({pack['vibe']}):{media_line}",
            "• स्क्रिप्ट से सीन व आवाज़/एनीमेशन फ्लो तैयार:",
        ]
        for sc in scenes:
            lines.append(f"  - {sc} + वॉइस/एक्सप्रेशन")
        lines.append(f"• लाइटिंग: {pack['light']}")
        lines.append(f"• बैकग्राउंड: {pack['bg']}")
        lines.append(f"• बीजीएम: {pack['bgm']}")
        lines.append("• बैकग्राउंड रेंडर मोड: लंबे (1–2 घंटे तक के) काम के लिए तैयार और सुरक्षित।")
        lines.append("नीचे 'गैलरी में सेव करें' दबाकर सेव करें।")
        return "\n".join(lines)

