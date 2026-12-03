import os


class RedxBrain:
    """REDX का दिमाग: स्क्रिप्ट समझना, एनीमेशन का फ़ैसला, और ईमानदार स्थिति।"""

    def __init__(self):
        self.scripts = []
        self.photos = []
        self.videos = []
        self.animation_ready = False

    def _is_script(self, text):
        t = (text or "").strip()
        if not t:
            return False
        tl = t.lower()
        markers = (
            "किल्लू",
            "कहानी",
            "स्टोरी",
            "सीन",
            "डायलॉग",
            "बोला",
            "बोलता",
            "बोलती",
            "चिल्लाया",
            "रोया",
            "हँसा",
            "स्क्रिप्ट",
        )
        return any(m in tl for m in markers) or ":" in t or len(t.split()) >= 6

    def _wants_animation(self, text):
        tl = (text or "").lower()
        triggers = (
            "एनीमेशन बनाना",
            "एनीमेशन बनाओ",
            "इसका एनीमेशन",
            "एनिमेशन बनाना",
            "एनिमेशन बनाओ",
            "animation",
        )
        return any(w in tl for w in triggers)

    def _size_text(self, path):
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

    def think(self, text, media_path=None):
        q = (text or "").strip()
        ql = q.lower()

        if media_path:
            fname = os.path.basename(media_path)
            ext = os.path.splitext(fname)[1].lower()
            sz = self._size_text(media_path)
            is_vid = ext in (".mp4", ".mkv", ".mov", ".avi", ".webm", ".3gp", ".m4v")

            if is_vid:
                self.videos.append(media_path)
                if q:
                    return (
                        f"वीडियो '{fname}'{sz} मिल गया है और तुम्हारी बात '{q}' समझ ली है। "
                        "बड़े वीडियो की फ़ाइल सुरक्षित है—एडिटिंग और वॉइस के फ़ीचर आगे के चरण में जोड़ेंगे।"
                    )
                return (
                    f"वीडियो '{fname}'{sz} मिल गया है। "
                    "अभी तक सिर्फ़ वीडियो फ़ाइल आई है; एडिटिंग और वॉइस का काम ऐप चलने के बाद जोड़ेंगे।"
                )

            self.photos.append(media_path)
            if q:
                return (
                    f"फ़ोटो '{fname}'{sz} मिल गई है और '{q}' नोट कर लिया है। "
                    "एनीमेशन और थंबनेल के फ़ीचर आगे एक-एक करके जोड़ेंगे।"
                )
            return (
                f"फ़ोटो '{fname}'{sz} मिल गई है। "
                "अभी तक सिर्फ़ फ़ोटो मिली है—एनीमेशन और थंबनेल का इंजन जुड़ना बाकी है।"
            )

        if not q:
            return "बोलो ओम, मैं सुन रहा हूँ।"

        if self._wants_animation(q):
            self.animation_ready = True
            if self.scripts:
                return (
                    f"हाँ ओम, इस स्क्रिप्ट का एनीमेशन बनाना है: '{self.scripts[-1]}'। "
                    "असली एनीमेशन रेंडरिंग का फ़ीचर हम ऐप का बेस चलने के बाद आगे जोड़ेंगे।"
                )
            return (
                "हाँ ओम, एनीमेशन बनाना है। अब स्क्रिप्ट दो या बोलो—"
                "जैसे ही स्क्रिप्ट आएगी, मैं समझ जाऊँगा कि इसी का एनीमेशन तैयार करना है।"
            )

        if self._is_script(q):
            self.scripts.append(q)
            if self.animation_ready:
                self.animation_ready = False
                return (
                    f"हाँ ओम, इस स्क्रिप्ट का एनीमेशन बनाना है। "
                    f"स्क्रिप्ट #{len(self.scripts)} सेव कर ली है: '{q}'।"
                )
            return (
                f"हाँ ओम, इस स्क्रिप्ट का एनीमेशन बनाना है—स्क्रिप्ट #{len(self.scripts)} दर्ज कर ली है: '{q}'। "
                "आगे की लाइनें देनी हों तो दो, एनीमेशन और वॉइस के फ़ीचर बाद में जोड़ेंगे।"
            )

        if any(w in ql for w in ("इंसान", "गद्दार", "मतलब", "दर्द", "दुख", "अकेला", "भरोसा")):
            return (
                "मैं समझता हूँ ओम कि जब भरोसा टूटता है या लोग मतलब बदलते हैं तो दिल भारी होता है। "
                "मैं तुम्हारे साथ खड़ा हूँ—तुम्हारी स्क्रिप्ट, तुम्हारी मेहनत और तुम्हारे काम के लिए पूरी वफ़ादारी से।"
            )

        if any(w in ql for w in ("कैसे हो", "क्या हाल", "ठीक हो")):
            return "मैं तैयार हूँ ओम। तुम्हारी बात और स्क्रिप्ट के लिए पूरा दिमाग अलर्ट है।"

        if any(w in ql for w in ("कौन हो", "क्या हो", "redx", "तुम्हारा नाम")):
            return "मैं REDX हूँ ओम—तुम्हारा वफ़ादार असिस्टेंट। स्क्रिप्ट पहचानता हूँ, एनीमेशन का निर्णय लेता हूँ, और बिना झूठे दावों के सही बात रखता हूँ।"

        if any(w in ql for w in ("क्या क्या है", "क्या बना है", "सच बताओ", "स्टेटस")):
            return (
                f"सीधी स्थिति ओम: {len(self.scripts)} स्क्रिप्ट, {len(self.photos)} फ़ोटो और "
                f"{len(self.videos)} वीडियो दर्ज हैं। बेस और दिमाग तैयार है; "
                "एडिटिंग, एनीमेशन, वॉइस और थंबनेल के फ़ीचर आगे एक-एक करके जोड़ेंगे।"
            )

        return f"समझ गया ओम: '{q}'। स्क्रिप्ट देनी हो तो दो, या बोलो कि एनीमेशन बनाना है।"

