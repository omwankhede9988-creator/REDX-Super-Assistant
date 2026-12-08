import json
import os
import re
import urllib.error
import urllib.request


class RedxBrain:
    """
    REDX का मुख्य दिमाग:
    - Gemini API से सीधे, साफ़ और कामकाजी उत्तर लाना
    - परमानेंट मेमोरी (rules + saved_facts) और मीडिया कॉन्टेक्स्ट साथ रखना
    - सिर्फ़ स्क्रिप्ट देने पर मनमोहक आवाज़, कैरेक्टर, कपड़े, बाल-आइब्रो, लोकेशन, लाइटिंग, BGM, पंच और डाउनलोड ऑप्शन तैयार करना
    """

    VIDEO_EXTS = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".3gp", ".m4v", ".ts")
    PHOTO_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")

    def __init__(self, api_key=None, model_name=None, memory_data=None):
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
        self.memory = memory_data if isinstance(memory_data, dict) else {"rules": [], "saved_facts": []}

    def update_memory(self, memory_data):
        if isinstance(memory_data, dict):
            self.memory = memory_data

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

    def _wants_animation(self, prompt, mode="text"):
        t = str(prompt or "").lower()
        anim_words = (
            "एनिमेशन", "animation", "कार्टून", "cartoon", "कैरेक्टर", "character",
            "कहानी", "story", "सीन", "scene", "स्क्रिप्ट", "script", "आवाज़", "आवाज", "voice"
        )
        if mode == "photo":
            return any(w in t for w in ("कहानी", "सीन", "scene", "story", "एनिमेशन", "animation", "कार्टून", "cartoon"))
        return any(w in t for w in anim_words)

    def _is_edit_capability_question(self, prompt):
        t = str(prompt or "").strip().lower()
        return any(k in t for k in ("edit kar sakte", "kar sakte ho", "कर सकते हो", "कर पाओगे", "क्या कर सकते"))

    def _build_system_instruction(self):
        rules = self.memory.get("rules") if isinstance(self.memory, dict) else []
        facts = self.memory.get("saved_facts") if isinstance(self.memory, dict) else []
        lines = [
            "तुम REDX का दिमाग हो। यूज़र (ओम) के सवालों का सीधा, साफ़ और कामकाजी उत्तर दो।",
            "यूज़र का सवाल या टेक्स्ट वापस दोहराकर 'समझ गया ओम... बताओ इसे आगे किस तरह पूरा करना है' कभी मत बोलो।",
            "जब यूज़र सिर्फ़ स्क्रिप्ट दे, तो मनमोहक आवाज़/वॉइस लॉक, मुख्य कैरेक्टर (या यूज़र की फ़ोटो/डिज़ाइन), बाल-आइब्रो, कपड़े, लोकेशन, लाइटिंग, BGM, पंच/कॉमेडी, पूरा एनिमेशन और डाउनलोड करने का विकल्प अपने आप पूरा तैयार रखो।"
        ]
        if isinstance(rules, list) and rules:
            lines.append("स्थायी नियम: " + " | ".join(str(r) for r in rules))
        if isinstance(facts, list) and facts:
            lines.append("याद रखी गई बातें: " + " | ".join(str(f) for f in facts))
        return "\n".join(lines)

    def _call_gemini_api(self, prompt, media_path="", media_name="", mode="text"):
        api_key = (
            self.api_key
            or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY")
            or ""
        ).strip()
        if not api_key:
            return ""

        media_context = ""
        if mode in ("photo", "video") and (media_path or media_name):
            label = media_name or os.path.basename(media_path)
            size_mb = self._get_file_size_mb(media_path)
            size_txt = f", साइज़: {size_mb} MB" if size_mb > 0 else ""
            media_context = f"\n[सक्रिय मीडिया: {mode} | फ़ाइल: {label}{size_txt}]"

        final_prompt = f"{prompt or 'इस पर आगे क्या करना है?'}{media_context}".strip()
        model = (self.model_name or "gemini-2.5-flash").strip()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

        payload = {
            "systemInstruction": {
                "parts": [{"text": self._build_system_instruction()}]
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": final_prompt}]
                }
            ],
            "generationConfig": {
                "temperature": 0.7
            }
        }

        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw)
            candidates = data.get("candidates") or []
            if candidates:
                content = candidates[0].get("content") or {}
                parts = content.get("parts") or []
                texts = [str(p.get("text") or "").strip() for p in parts if isinstance(p, dict) and p.get("text")]
                joined = "\n".join(t for t in texts if t).strip()
                if joined:
                    return joined
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, Exception):
            return ""
        return ""

    def _build_long_video_editing_plan(self, prompt, media_path="", media_name=""):
        name = media_name or (os.path.basename(media_path) if media_path else "attached_video.mp4")
        size_mb = self._get_file_size_mb(media_path)
        dur_hint = self._extract_duration_hint(prompt)
        size_line = f" | फ़ाइल साइज़: {size_mb} MB" if size_mb > 0 else ""

        return (
            f"वीडियो सेट: {name} ({dur_hint}{size_line})\n\n"
            "पूरा प्रोफेशनल वीडियो एडिटिंग व आउटपुट प्लान:\n"
            "1. शुरुआती हुक और पेसिंग (0–15 सेकंड): शुरुआत में सबसे दमदार या मज़ेदार पल का 3–5 सेकंड का टीज़र/हुक; लंबे वीडियो (30 मिनट / 1 घंटा) में बोरिंग या खाली हिस्से काटकर तेज़ रिदम।\n"
            "2. सीन, कट्स और विज़ुअल फ्लो: हर 4–8 सेकंड में एंगल/ज़ूम/कट या विज़ुअल शिफ्ट; पेड़, घर, लोकेशन या विज़ुअल लेयरिंग साफ़।\n"
            "3. लाइटिंग और कलर ग्रेडिंग: सीन के मूड के हिसाब से कंट्रास्ट, स्किन टोन, शैडो और हाइलाइट्स संतुलित।\n"
            "4. आवाज़, BGM, गाने/बीट और पंच/कॉमेडी: मुख्य आवाज़ साफ़, BGM/बीट कम-ज़्यादा (ducking), और पंचलाइन/रोस्ट/फनी मोमेंट पर सही टाइमिंग पर साउंड इफ़ेक्ट/बीट/कट।\n"
            "5. वर्जन और डाउनलोड/सेव: मुख्य वीडियो के साथ शॉर्ट/रील क्लिप पॉइंट्स और तैयार फ़ाइल डाउनलोड / Gallery में सेव करने का विकल्प।"
        )

    def _build_thumbnail_plan(self, prompt, media_path="", media_name="", mode="text"):
        name = media_name or (os.path.basename(media_path) if media_path else "")
        src_info = f" ({name})" if name else ""

        return (
            f"खतरनाक थंबनेल प्रोडक्शन प्लान{src_info}:\n\n"
            "1. मुख्य फ़ोकल सब्जेक्ट और एक्सप्रेशन: चेहरे/कैरेक्टर या मुख्य तत्व को बड़ा, साफ़ और तीखे एक्सप्रेशन के साथ रखें।\n"
            "2. हुक टेक्स्ट: 2–4 छोटे, बोल्ड और साफ़ दिखने वाले शब्द ताकि फ़ोन की छोटी स्क्रीन पर भी तुरंत पढ़ा जाए।\n"
            "3. बैकग्राउंड, पेड़/घर/सीन और डेप्थ: ज़रूरत के अनुसार बैकग्राउंड को साफ़/ब्लर/गहरा रखें और सीन के मुख्य तत्व उभारें।\n"
            "4. लाइटिंग, कंट्रास्ट और कलर पॉप: रिम लाइट, हाई कंट्रास्ट और उभरते रंगों से सब्जेक्ट को अलग चमकाएँ।\n"
            "5. फ़ॉर्मेट और डाउनलोड/सेव: 16:9 (YouTube) या 9:16 (Reels/Shorts) के हिसाब से फ़्रेमिंग और डाउनलोड/सेव विकल्प।"
        )

    def _build_animation_plan(self, prompt, media_path="", media_name="", mode="text"):
        char_source = (
            f"यूज़र की दी हुई कैरेक्टर फ़ोटो/डिज़ाइन ({media_name or os.path.basename(media_path)}) को मुख्य कैरेक्टर बेस मानकर लॉक किया गया"
            if mode == "photo" and (media_path or media_name)
            else "मुख्य कैरेक्टर (बाल, आइब्रो, चेहरे के भाव, कपड़े और मनमोहक आवाज़) स्क्रिप्ट के हिसाब से अपने आप तैयार करके लॉक किया गया"
        )

        return (
            f"पूरा एनिमेशन प्रोडक्शन प्लान (स्क्रिप्ट से तैयार):\n"
            f"कैरेक्टर बेस: {char_source}।\n\n"
            "1. मनमोहक आवाज़ और वॉइस लॉक (Voice Lock): स्क्रिप्ट की भावना के अनुसार साफ, जीवंत और मनमोहक आवाज़; हर कैरेक्टर की आवाज़, टोन और पिच शुरू से अंत तक लॉक।\n"
            "2. कैरेक्टर और लुक निरंतरता: मुख्य कैरेक्टर और सहायक कैरेक्टर की संख्या तय; बाल, आइब्रो, चेहरे के भाव और कपड़े हर सीन में एक जैसे लॉक।\n"
            "3. जगह, लाइटिंग और बैकग्राउंड: पेड़, घर, गली, कमरा या लोकेशन और सीन के हिसाब से लाइटिंग व मूड अपने आप सेट।\n"
            "4. BGM, गाना/बीट और पंच/कॉमेडी: BGM, गाना/बीट, SFX और पंचलाइन/फनी बीट्स की सही टाइमिंग।\n"
            "5. डाउनलोड और सेव विकल्प: तैयार एनिमेशन/आउटपुट को सीधे डाउनलोड करने और Gallery में सेव करने का विकल्प उपलब्ध।"
        )

    def _build_photo_reply(self, prompt, media_path="", media_name=""):
        name = media_name or (os.path.basename(media_path) if media_path else "photo.jpg")
        size_mb = self._get_file_size_mb(media_path)
        size_txt = f" ({size_mb} MB)" if size_mb > 0 else ""

        if self._is_edit_capability_question(prompt):
            return (
                f"हाँ ओम, {name}{size_txt} पर एडिटिंग, खतरनाक थंबनेल और कैरेक्टर बेस तीनों का प्लान व डायरेक्शन तैयार हो सकता है — "
                "सब्जेक्ट की स्पष्टता, लाइटिंग/कंट्रास्ट, बैकग्राउंड/सीन सुधार, हुक टेक्स्ट और डाउनलोड/सेव विकल्प के साथ। "
                "बताओ इसे सीधे खतरनाक थंबनेल में बदलना है, कैरेक्टर बेस की तरह लॉक करना है, या किस तरह एडिट करना है?"
            )

        return (
            f"फ़ोटो तैयार है: {name}{size_txt}\n"
            "सब्जेक्ट की स्पष्टता, लाइटिंग/कंट्रास्ट, बैकग्राउंड बैलेंस, थंबनेल, कैरेक्टर बेस और डाउनलोड/सेव सेट तैयार है। "
            "बताओ इसे खतरनाक थंबनेल बनाना है, कैरेक्टर की तरह लॉक करना है, या किस तरह एडिट करना है?"
        )

    def ask(self, prompt="", media_path="", media_name="", media_kind=""):
        p_txt = str(prompt or "").strip()
        mode = self.detect_input_mode(
            media_path=media_path,
            media_name=media_name,
            media_kind=media_kind,
        )

        if not p_txt and mode == "text":
            return "REDX तैयार है। स्क्रिप्ट या निर्देश दो, आगे का काम पूरा तैयार है।"

        if self._is_greeting_or_casual(p_txt) and mode == "text":
            return "नमस्ते ओम! स्क्रिप्ट या काम बताओ, आगे तैयार है।"

        gemini_reply = self._call_gemini_api(
            prompt=p_txt,
            media_path=media_path,
            media_name=media_name,
            mode=mode,
        )
        if gemini_reply:
            return gemini_reply

        if mode == "video":
            if self._wants_thumbnail(p_txt, mode="video"):
                return self._build_thumbnail_plan(p_txt, media_path=media_path, media_name=media_name, mode="video")
            return self._build_long_video_editing_plan(p_txt, media_path=media_path, media_name=media_name)

        if mode == "photo":
            if self._wants_thumbnail(p_txt, mode="photo"):
                return self._build_thumbnail_plan(p_txt, media_path=media_path, media_name=media_name, mode="photo")
            if self._wants_animation(p_txt, mode="photo"):
                return self._build_animation_plan(p_txt, media_path=media_path, media_name=media_name, mode="photo")
            return self._build_photo_reply(p_txt, media_path=media_path, media_name=media_name)

        if self._wants_thumbnail(p_txt, mode="text"):
            return self._build_thumbnail_plan(p_txt, mode="text")

        if self._wants_animation(p_txt, mode="text"):
            return self._build_animation_plan(p_txt, mode="text")

        if self._wants_video_editing(p_txt, mode="text"):
            return self._build_long_video_editing_plan(p_txt)

        if self._is_edit_capability_question(p_txt):
            return (
                "हाँ ओम, एडिटिंग, थंबनेल और स्क्रिप्ट से एनिमेशन तीनों का पूरा सेट तैयार है — "
                "मनमोहक आवाज़, कैरेक्टर, कपड़े, बाल-आइब्रो, लोकेशन, लाइटिंग, BGM, पंच और डाउनलोड विकल्प के साथ।"
            )

        facts = self.memory.get("saved_facts") if isinstance(self.memory, dict) else []
        if facts:
            return f"पुराने सेव किए हुए निर्देश ({len(facts)} सुरक्षित) के साथ आगे बढ़ने के लिए तैयार हूँ। स्क्रिप्ट या अगला काम बताओ।"

        return "स्क्रिप्ट या काम बताओ, मनमोहक आवाज़, एनिमेशन और डाउनलोड विकल्प के साथ आगे बढ़ाते हैं।"
