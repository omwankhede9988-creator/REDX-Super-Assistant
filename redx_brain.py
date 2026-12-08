import os
import re


class RedxBrain:
    """
    REDX का मुख्य दिमाग:
    - लंबे वीडियो (30m / 1h+) और शॉर्ट वीडियो की प्रोफेशनल एडिटिंग प्लानिंग
    - फ़ोटो या टेक्स्ट से खतरनाक थंबनेल (Thumbnail) डायरेक्शन व प्लान
    - एनिमेशन / कैरेक्टर / वॉइस / लोकेशन / लाइटिंग / BGM / पंच-कॉमेडी का पूरा सेट
    - आम बातचीत या 'हाय' पर बिना फालतू बकवास के सीधा जवाब
    """

    VIDEO_EXTS = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".3gp", ".m4v", ".ts")
    PHOTO_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")

    def __init__(self, api_key=None, model_name=None):
        self.api_key = (
            api_key
            or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY")
            or ""
        ).strip()
        self.model_name = (
            model_name
            or os.environ.get("REDX_MODEL")
            or "gemini-2.5-flash"
        ).strip()

    def detect_input_mode(self, media_path="", media_name="", media_kind=""):
        kind_low = str(media_kind or "").strip().lower()
        if kind_low in ("video", "photo", "image"):
            return "photo" if kind_low == "image" else kind_low

        name_low = str(media_name or "").strip().lower()
        path_low = str(media_path or "").strip().lower()

        if name_low.endswith(self.VIDEO_EXTS) or path_low.endswith(self.VIDEO_EXTS):
            return "video"
        if name_low.endswith(self.PHOTO_EXTS) or path_low.endswith(self.PHOTO_EXTS):
            return "photo"
        return "text"

    def _get_file_size_mb(self, media_path):
        try:
            if media_path and os.path.exists(media_path):
                sz = os.path.getsize(media_path)
                return round(sz / (1024 * 1024), 2)
        except Exception:
            pass
        return 0.0

    def _extract_duration_hint(self, text):
        t = str(text or "").lower()
        m_hr = re.search(r"(\d+(?:\.\d+)?)\s*(घंटे|घंटा|hr|hrs|hour|hours)", t)
        if m_hr:
            return f"{m_hr.group(1)} घंटे (लंबा वीडियो)"
        m_min = re.search(r"(\d+)\s*(मिनट|min|mins|minute|minutes)", t)
        if m_min:
            return f"{m_min.group(1)} मिनट"
        return "लंबे/फुल-लेंथ या स्टैंडर्ड वीडियो के हिसाब से अनुकूलित"

    def _is_greeting_or_casual(self, prompt):
        clean = re.sub(r"[^\w\s\u0900-\u097F]", "", str(prompt or "").strip().lower()).strip()
        if not clean:
            return False
        greetings = {
            "hi", "hii", "hiii", "hello", "hey", "yo", "sup",
            "हाय", "हेलो", "नमस्ते", "प्रणाम", "राम राम", "कैसे हो", "क्या हाल है"
        }
        return clean in greetings or len(clean) <= 3

    def _wants_thumbnail(self, prompt, mode):
        t = str(prompt or "").lower()
        thumb_words = (
            "थंबनेल", "thumbnail", "thumb", "कवर", "cover",
            "खतरनाक थंबनेल", "क्लिकबेट", "title card"
        )
        if any(w in t for w in thumb_words):
            return True
        if mode == "photo" and any(k in t for k in ("बनाओ", "बना दो", "बना दे", "create", "make", "edit", "डिज़ाइन", "design")):
            return True
        return False

    def _wants_video_editing(self, prompt, mode):
        if mode == "video":
            return True
        t = str(prompt or "").lower()
        edit_words = (
            "एडिट", "एडिटिंग", "edit", "editing", "कट", "cut", "trim",
            "रील", "reel", "reels", "शॉर्ट", "shorts", "हाइलाइट", "highlight",
            "वीडियो", "video"
        )
        create_words = ("बनाओ", "बना दो", "बना दे", "करो", "करना", "make", "create", "process")
        return any(w in t for w in edit_words) and any(c in t for c in create_words)

    def _wants_animation(self, prompt):
        t = str(prompt or "").lower()
        return any(w in t for w in ("एनिमेशन", "animation", "कार्टून", "cartoon", "कैरेक्टर", "character"))

    def _build_long_video_editing_plan(self, prompt, media_path="", media_name=""):
        name = media_name or (os.path.basename(media_path) if media_path else "attached_video.mp4")
        size_mb = self._get_file_size_mb(media_path)
        dur_hint = self._extract_duration_hint(prompt)
        size_line = f" | फ़ाइल साइज़: {size_mb} MB" if size_mb > 0 else ""

        user_note = prompt.strip() if prompt.strip() else "यूज़र ने कोई अतिरिक्त निर्देश नहीं दिया — पूरा प्रोफेशनल एडिटिंग सेट अपने आप तैयार करें।"

        return (
            f"वीडियो प्राप्त हो गया है: {name} ({dur_hint}{size_line})\n"
            f"तुम्हारा निर्देश: {user_note}\n\n"
            "पूरा प्रोफेशनल वीडियो एडिटिंग व आउटपुट प्लान (जो तुमने कहा + जो तुमने नहीं कहा, सब पूरा):\n"
            "1. शुरुआती हुक और पेसिंग (0–15 सेकंड): शुरुआत में सबसे दमदार या मज़ेदार पल का 3–5 सेकंड का टीज़र/हुक, ताकि दर्शक शुरू में ही रुकें। लंबे वीडियो (30 मिनट / 1 घंटा) में बोरिंग या खाली हिस्से काटकर (dead-air / repetition cut) तेज़ रिदम रखें।\n"
            "2. सीन, कट्स और विज़ुअल फ्लो: हर 4–8 सेकंड में एंगल/ज़ूम/कट या विज़ुअल शिफ्ट; ज़रूरत के हिसाब से पेड़, घर, लोकेशन या विज़ुअल लेयरिंग को साफ़ रखें।\n"
            "3. लाइटिंग और कलर ग्रेडिंग: सीन के मूड के हिसाब से कंट्रास्ट, स्किन टोन, शैडो और हाइलाइट्स संतुलित रखें (डार्क/नाटकीय, ब्राइट/एनर्जेटिक या नैचुरल)।\n"
            "4. आवाज़, BGM, गाने/बीट और पंच/कॉमेडी: मुख्य आवाज़ को साफ़ और प्रमुख रखें; बैकग्राउंड म्यूजिक (BGM) और बीट को सीन के मूड के अनुसार कम-ज़्यादा (ducking) करें; जहाँ पंचलाइन, रोस्ट या फनी मोमेंट आए वहाँ सही टाइमिंग पर साउंड इफ़ेक्ट/बीट/कट पंच दें।\n"
            "5. वर्जन और सेव/डाउनलोड: मुख्य एडिटेड वीडियो के साथ ज़रूरत पड़े तो शॉर्ट/रील हाइलाइट्स के क्लिप पॉइंट्स भी तैयार रखें, और फ़ाइल तैयार होने पर 'Gallery में सेव करें' से सीधे सेव करें।"
        )

    def _build_thumbnail_plan(self, prompt, media_path="", media_name="", mode="text"):
        name = media_name or (os.path.basename(media_path) if media_path else "")
        src_info = f" (फ़ोटो/मीडिया: {name})" if name else ""
        note = prompt.strip() if prompt.strip() else "खतरनाक थंबनेल बनाओ — जो ज़रूरी चीज़ें हैं वे अपने आप पूरी करो।"

        return (
            f"खतरनाक थंबनेल प्रोडक्शन प्लान{src_info}:\n"
            f"तुम्हारा अनुरोध: {note}\n\n"
            "पूरा थंबनेल डायरेक्शन (यूज़र के निर्देश + छूटी हुई ज़रूरी चीज़ें अपने आप पूरी):\n"
            "1. मुख्य फ़ोकल सब्जेक्ट और एक्सप्रेशन: मुख्य चेहरे/कैरेक्टर या ऑब्जेक्ट को बड़ा, साफ़ और केंद्र/रूल-ऑफ़-थर्ड्स पर रखें; एक्सप्रेशन (शॉक, जोश, फनी/तीखा रिएक्शन या रहस्य) तुरंत ध्यान खींचने वाला हो।\n"
            "2. हुक टेक्स्ट (कम शब्दों में बड़ा असर): थंबनेल पर 2–4 छोटे, बोल्ड और पढ़ने में आसान शब्द (हिंदी/हिंग्लिश/अंग्रेज़ी जो विषय के अनुरूप हो) रखें ताकि फ़ोन की छोटी स्क्रीन पर भी साफ़ दिखें।\n"
            "3. बैकग्राउंड, पेड़/घर/सीन और डेप्थ: बैकग्राउंड को ज़रूरत के अनुसार साफ़ या हल्का ब्लर/गहरा रखें ताकि सब्जेक्ट अलग उभरकर दिखे; सीन से जुड़े तत्व (पेड़, घर, स्टूडियो, एक्शन/गेमिंग या इमोशनल माहौल) स्पष्ट हों।\n"
            "4. लाइटिंग, कंट्रास्ट और कलर पॉप: रिम लाइट/हाइलाइट, हाई कंट्रास्ट और उभरते रंगों (जैसे गर्म/सियान/गोल्डन/रेड कंट्रास्ट) के साथ सब्जेक्ट को बैकग्राउंड से अलग चमकाएँ।\n"
            "5. फ़ॉर्मेट और सेव: YouTube थंबनेल (16:9) या रील्स/शॉर्ट्स कवर (9:16) के हिसाब से फ़्रेमिंग रखें, और तैयार होने पर सेव/डाउनलोड करें।"
        )

    def _build_animation_plan(self, prompt):
        return (
            f"पूरा एनिमेशन प्रोडक्शन प्लान:\n"
            f"स्क्रिप्ट/अनुरोध: {prompt.strip()}\n\n"
            "पूरा क्रिएटिव सेट (यूज़र के निर्देश + छूटी हुई चीज़ें अपने आप पूरी):\n"
            "1. कैरेक्टर और लुक निरंतरता: स्क्रिप्ट के अनुसार कैरेक्टर की संख्या तय करें; हर कैरेक्टर के बाल, आइब्रो, चेहरे के भाव और कपड़े हर सीन में एक जैसे रखें।\n"
            "2. आवाज़ लॉक (Voice Lock): हर कैरेक्टर पर एक ही आवाज़, टोन, पिच और बोलने की लय शुरू से अंत तक तय रखें।\n"
            "3. जगह और बैकग्राउंड: सीन के हिसाब से पेड़, घर, गली, कमरा या लोकेशन और ज़रूरी चीज़ें साफ़ रखें।\n"
            "4. लाइटिंग और मूड: दिन, शाम, रात या इमोशन के हिसाब से लाइटिंग और रंग सेट करें।\n"
            "5. BGM, गाना/बीट और पंच/कॉमेडी: कहाँ BGM चले, कहाँ गाना/बीट या SFX आए, और कहाँ पंचलाइन या फनी मोमेंट/रिएक्शन हो — सब टाइमिंग के साथ तय करें।"
        )

    def _build_photo_reply(self, prompt, media_path="", media_name=""):
        name = media_name or (os.path.basename(media_path) if media_path else "photo.jpg")
        size_mb = self._get_file_size_mb(media_path)
        size_txt = f" ({size_mb} MB)" if size_mb > 0 else ""
        note = prompt.strip()

        if note:
            return (
                f"फ़ोटो प्राप्त हो गई है: {name}{size_txt}\n"
                f"तुम्हारा निर्देश: {note}\n\n"
                "इस फ़ोटो पर काम करने का पूरा सेट तैयार है — सब्जेक्ट की स्पष्टता, लाइटिंग/कंट्रास्ट, बैकग्राउंड बैलेंस और ज़रूरी बदलावों के साथ आगे बढ़ाया जा सकता है। "
                "अगर इसे खतरनाक थंबनेल में बदलना है तो बताओ कि ऊपर/साइड में क्या टेक्स्ट या मूड चाहिए, या मैं खुद ही बेस्ट थंबनेल डायरेक्शन लागू कर दूँ।"
            )

        return (
            f"फ़ोटो प्राप्त हो गई है: {name}{size_txt}\n"
            "बताओ ओम, इस फ़ोटो का क्या करना है — इसका खतरनाक थंबनेल बनाना है, एडिट/सुधार करना है, या किसी स्क्रिप्ट/सीन में इस्तेमाल करना है?"
        )

    def ask(self, prompt="", media_path="", media_name="", media_kind=""):
        p_txt = str(prompt or "").strip()
        mode = self.detect_input_mode(
            media_path=media_path,
            media_name=media_name,
            media_kind=media_kind,
        )

        if mode == "video":
            if self._wants_thumbnail(p_txt, mode="video"):
                return self._build_thumbnail_plan(p_txt, media_path=media_path, media_name=media_name, mode="video")
            return self._build_long_video_editing_plan(p_txt, media_path=media_path, media_name=media_name)

        if mode == "photo":
            if self._wants_thumbnail(p_txt, mode="photo"):
                return self._build_thumbnail_plan(p_txt, media_path=media_path, media_name=media_name, mode="photo")
            return self._build_photo_reply(p_txt, media_path=media_path, media_name=media_name)

        if not p_txt:
            return "REDX तैयार है। बताओ आगे क्या करना है?"

        if self._is_greeting_or_casual(p_txt):
            return "नमस्ते ओम! बताओ, अभी क्या करना है?"

        if self._wants_thumbnail(p_txt, mode="text"):
            return self._build_thumbnail_plan(p_txt, mode="text")

        if self._wants_animation(p_txt):
            return self._build_animation_plan(p_txt)

        if self._wants_video_editing(p_txt, mode="text"):
            return self._build_long_video_editing_plan(p_txt)

        return f"समझ गया ओम: {p_txt}\nबताओ इसे आगे किस तरह पूरा करना है?"
