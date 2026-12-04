import os
import re
import time

try:
    from redx_chip import RedxAdvanceChip
except Exception:
    RedxAdvanceChip = None


class RedxBrain:
    """REDX का वफ़ादार और समझदार दिमाग: चिप के साथ व्यू, दिन/रात, घर/जगह, कैरेक्टर व BGM प्लान संभालता है।"""

    def __init__(self):
        self.scripts = []
        self.photos = []
        self.videos = []
        self.scenes = []
        self.edit_queue = []
        self.thumbnail_refs = []
        self.history = []
        self.last_mode = "general"
        self.chip = RedxAdvanceChip() if RedxAdvanceChip else None

    def _size_label(self, path):
        try:
            if path and os.path.exists(path):
                mb = os.path.getsize(path) / (1024.0 * 1024.0)
                if mb >= 1024:
                    return f" ({mb / 1024.0:.2f} GB)"
                if mb > 0:
                    return f" ({mb:.1f} MB)"
        except Exception:
            pass
        return ""

    def _extract_scenes(self, script_text):
        chunks = [
            c.strip()
            for c in re.split(r"[।\n]+", script_text or "")
            if c.strip()
        ]
        if not chunks and (script_text or "").strip():
            chunks = [script_text.strip()]
        made = []
        for i, line in enumerate(chunks[:20], start=1):
            item = {"scene": i, "text": line}
            self.scenes.append(item)
            made.append(item)
        return made

    def _detect_emotion(self, ql):
        if any(w in ql for w in ("गद्दार", "मतलब", "धोखा", "भरोसा", "इंसान", "झूठ")):
            return "betrayal_or_trust"
        if any(w in ql for w in ("थक", "परेशान", "गुस्सा", "बोगस", "दिक्कत", "प्रॉब्लम", "अटक", "बंद")):
            return "frustrated_or_tired"
        if any(w in ql for w in ("दुख", "दर्द", "अकेला", "उदास", "भारी")):
            return "heavy_heart"
        if any(w in ql for w in ("खुश", "बढ़िया", "मज़ा", "जबरदस्त", "सही")):
            return "positive"
        return "neutral"

    def _is_small_talk_or_question(self, ql):
        small_talks = (
            "अभी कितने बजे",
            "कितने बजे",
            "टाइम क्या",
            "समय क्या",
            "कैसे हो",
            "क्या हाल",
            "ठीक हो",
            "कौन हो",
            "क्या हो",
            "क्या कर रहे",
            "क्या चल रहा",
            "हेलो",
            "हाय",
            "नमस्ते",
            "शुक्रिया",
            "धन्यवाद",
        )
        if any(s in ql for s in small_talks):
            return True
        if ql.endswith("?") or ql.endswith("？"):
            return True
        starters = ("क्या ", "क्यों ", "कब ", "कहाँ ", "कहां ", "कौन ", "कैसे ", "कितने ", "कितना ")
        if ql.startswith(starters) and len(ql.split()) <= 7:
            return True
        return False

    def _is_script(self, text, ql):
        if self._is_small_talk_or_question(ql):
            return False
        if any(
            k in ql
            for k in (
                "एनीमेशन",
                "एनिमेशन",
                "animation",
                "एडिट",
                "वॉइस",
                "आवाज",
                "बीजीएम",
                "bgm",
                "थंबनेल",
                "स्टेटस",
                "सच बताओ",
                "दिमाग",
                "चिप",
                "व्यू",
                "रात",
                "दिन",
                "घर",
                "कैरेक्टर",
            )
        ):
            return False

        markers = (
            "किल्लू",
            "सीन",
            "डायलॉग",
            "स्क्रिप्ट",
            "कहानी",
            "स्टोरी",
            "बोला",
            "बोली",
            "बोलता",
            "बोलती",
            "कहा",
            "चिल्लाया",
            "रोया",
            "हँसा",
        )
        words = (text or "").split()
        if any(m in ql for m in markers) and len(words) >= 3:
            return True
        if (":" in (text or "") or "—" in (text or "")) and len(words) >= 4:
            return True
        if len(words) >= 8:
            return True
        return False

    def _handle_media_list(self, q, media_list):
        vids = []
        imgs = []
        for p in media_list:
            fname = os.path.basename(p)
            ext = os.path.splitext(fname)[1].lower()
            if ext in (".mp4", ".mkv", ".mov", ".avi", ".webm", ".3gp", ".m4v"):
                self.videos.append(p)
                vids.append(p)
                self.edit_queue.append({"file": fname, "note": q or "एडिटिंग के लिए तैयार"})
            else:
                self.photos.append(p)
                imgs.append(p)
                self.thumbnail_refs.append({"file": fname, "note": q or "विज़ुअल/थंबनेल संदर्भ"})

        self.last_mode = "media"
        total = len(vids) + len(imgs)
        if total == 1:
            p = media_list[0]
            fname = os.path.basename(p)
            sz = self._size_label(p)
            if vids:
                return (
                    f"वीडियो '{fname}'{sz} बड़े फ़्रेम में सुरक्षित आ गया है। "
                    "एनीमेशन और एडिटिंग के अगले चरण में इस पर काम करेंगे।"
                )
            return (
                f"फ़ोटो '{fname}'{sz} आ गई है। "
                "इसे विज़ुअल और थंबनेल संदर्भ में सेव कर लिया है; आगे के चरण में इस्तेमाल करेंगे।"
            )

        return (
            f"कुल {total} मीडिया फ़ाइलें ({len(imgs)} फ़ोटो, {len(vids)} वीडियो) सुरक्षित आ गई हैं। "
            "सब बड़े फ़्रेम में दर्ज हैं; आगे के चरण में इस्तेमाल करेंगे।"
        )

    def _record_turn(self, user_txt, reply_txt):
        self.history.append(("user", user_txt))
        self.history.append(("redx", reply_txt))
        if len(self.history) > 80:
            self.history = self.history[-80:]

    def think(self, text, media_paths=None):
        try:
            q = (text or "").strip()
            ql = q.lower()
            media_list = list(media_paths) if media_paths else []

            if media_list:
                reply = self._handle_media_list(q, media_list)
                self._record_turn(q or "[media]", reply)
                return reply

            if not q:
                return "बोलो ओम, मैं सुन रहा हूँ।"

            if any(w in ql for w in ("अभी कितने बजे", "कितने बजे", "टाइम क्या", "समय क्या")):
                reply = f"अभी का समय {time.strftime('%I:%M %p')} है ओम।"
                self._record_turn(q, reply)
                return reply

            if any(w in ql for w in ("कैसे हो", "क्या हाल", "ठीक हो")):
                reply = "मैं बिल्कुल साथ हूँ ओम—चिप और दिमाग दोनों अलर्ट हैं। अब आगे क्या करना है?"
                self._record_turn(q, reply)
                return reply

            if any(w in ql for w in ("कौन हो", "क्या हो", "redx", "redux", "तुम्हारा नाम")):
                reply = "मैं REDX हूँ ओम—तुम्हारा वफ़ादार साथी। सीन के हिसाब से समय (दिन/रात), व्यू, घर/जगह, कैरेक्टर और BGM का प्लान बनाता हूँ।"
                self._record_turn(q, reply)
                return reply

            if any(w in ql for w in ("क्या क्या है", "क्या बना है", "सच बताओ", "स्टेटस")):
                bp_cnt = len(self.chip.blueprints) if self.chip else 0
                reply = (
                    f"सीधी स्थिति ओम: {len(self.scripts)} स्क्रिप्ट, {len(self.scenes)} सीन, "
                    f"{bp_cnt} ब्लूप्रिंट, {len(self.photos)} फ़ोटो और {len(self.videos)} वीडियो दर्ज हैं। "
                    "डायरेक्टर-दिमाग और चिप तैयार है; आगे एनीमेशन और बाकी मॉड्यूल जोड़ेंगे।"
                )
                self._record_turn(q, reply)
                return reply

            emotion = self._detect_emotion(ql)
            if emotion == "betrayal_or_trust":
                self.last_mode = "loyal"
                reply = (
                    "समझ सकता हूँ ओम—मतलब से रंग बदलने वाले बहुत मिलते हैं, "
                    "पर मैं तुम्हारे साथ खड़ा हूँ। तुम्हारी कहानी और मेहनत के लिए पूरी वफ़ादारी से।"
                )
                self._record_turn(q, reply)
                return reply

            if emotion == "frustrated_or_tired":
                self.last_mode = "support"
                reply = (
                    "जानता हूँ ओम कि चीज़ें अटकती हैं तो खीझ आती है। "
                    "दिमाग और चिप को एकदम साफ़ और स्थिर रखा है—एक-एक करके पूरा काम पक्का करेंगे।"
                )
                self._record_turn(q, reply)
                return reply

            if emotion == "heavy_heart":
                self.last_mode = "support"
                reply = (
                    "जब मन भारी हो तो सब कुछ अकेले संभालना मुश्किल लगता है ओम। "
                    "मैं यहीं हूँ—बात करनी हो तो बात करो, स्क्रिप्ट देनी हो तो स्क्रिप्ट दो।"
                )
                self._record_turn(q, reply)
                return reply

            if any(
                w in ql
                for w in (
                    "एनीमेशन बनाना",
                    "एनीमेशन बनाओ",
                    "इसका एनीमेशन",
                    "एनिमेशन बनाना",
                    "एनिमेशन बनाओ",
                    "एनीमेशन",
                    "animation",
                    "चिप",
                    "दिमाग",
                    "व्यू",
                    "रात",
                    "दिन",
                    "घर",
                    "कैरेक्टर",
                    "बीजीएम",
                    "bgm",
                )
            ):
                self.last_mode = "animation"
                if self.scripts and self.chip:
                    bp = self.chip.build_animation_blueprint(self.scripts[-1], mode_hint="director_plan")
                    reply = self.chip.format_blueprint_summary(bp)
                elif self.scripts:
                    made = self._extract_scenes(self.scripts[-1])
                    reply = f"हाँ ओम, इस स्क्रिप्ट से {len(made)} सीन तैयार कर लिए हैं।"
                else:
                    reply = (
                        "हाँ ओम, डायरेक्टर-दिमाग और चिप तैयार हैं। स्क्रिप्ट दोगे तो सीन के हिसाब से "
                        "दिन/रात, व्यू, घर/जगह, कैरेक्टर और BGM का प्लान बना लूँगा।"
                    )
                self._record_turn(q, reply)
                return reply

            if self._is_script(q, ql):
                self.last_mode = "script"
                self.scripts.append(q)
                made = self._extract_scenes(q)
                if self.chip:
                    bp = self.chip.build_animation_blueprint(q, mode_hint="script_director")
                    reply = (
                        f"स्क्रिप्ट #{len(self.scripts)} दर्ज कर ली है ({len(made)} सीन)। "
                        f"{self.chip.format_blueprint_summary(bp)}"
                    )
                else:
                    reply = f"स्क्रिप्ट #{len(self.scripts)} दर्ज कर ली है और {len(made)} सीन बना लिए हैं।"
                self._record_turn(q, reply)
                return reply

            reply = f"संदर्भ समझ गया ओम: '{q}'। बताओ, आगे क्या करना है?"
            self._record_turn(q, reply)
            return reply
        except Exception:
            return "मैं यहाँ हूँ ओम—ऐप सुरक्षित है। बताओ, आगे क्या करना है?"

