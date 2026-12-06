import hashlib
import re
from redx_chip import RedxChip


class RedxBrain:
    def __init__(self):
        self._seen = []
        self._history = []
        self._step = 0

    def _is_dup(self, txt):
        h = hashlib.md5((txt or "").encode("utf-8", errors="ignore")).hexdigest()
        if h in self._seen:
            return True
        self._seen.append(h)
        if len(self._seen) > 120:
            self._seen.pop(0)
        return False

    def _extract_focus(self, raw):
        words = re.findall(r"[A-Za-z0-9_\u0900-\u097F]+", raw or "")
        stop = {
            "है", "हैं", "और", "के", "की", "का", "को", "से", "में", "पर",
            "क्या", "क्यों", "कैसे", "कब", "कहाँ", "कौन", "बताओ", "करो", "दो", "दे",
            "the", "is", "are", "a", "an", "to", "for", "of", "in", "on", "with", "what", "how",
        }
        picked = []
        for w in words:
            wl = w.lower()
            if wl not in stop and len(wl) > 1 and wl not in picked:
                picked.append(w)
            if len(picked) >= 5:
                break
        return "، ".join(picked) if picked else "मौजूदा सीन"

    def _build_dynamic_plan(self, low, raw, focus):
        sections = []

        if any(k in low for k in ("बोल", "संवाद", "बात", "किरदार", "लोग", "एक वक्त", "bol", "dialog", "character", "log")):
            sections.append(
                f"किरदार और संवाद ({focus}): एक समय में 1-2 किरदार ही बोलें, हर लाइन 5-10 सेकंड में सधी रखें "
                f"और बेवजह कई लोग एक साथ न बोलें।"
            )

        if any(k in low for k in ("आवाज", "टोन", "डब", "गुस्सा", "शांत", "उदास", "हंसी", "डर", "voice", "tone", "dub", "sad", "funny")):
            sections.append(
                f"आवाज़ और भाव ({focus}): सीन के भाव के अनुसार आवाज़ की गति और टोन रखें — "
                f"गंभीर या तनाव वाले दृश्य में साफ़ और स्थिर आवाज़, और तेज़ दृश्य में चुस्त आवाज़ रखें।"
            )

        if any(k in low for k in ("कपड़े", "चप्पल", "जूते", "शरीर", "आँख", "होंठ", "टूटा", "चोट", "cloth", "shoe", "foot", "hand", "eye", "lip", "broken")):
            sections.append(
                f"शरीर, कपड़े और दृश्य स्थिति ({focus}): कपड़े, चप्पल/जूते, चोट या टूटी चीज़ की स्थिति हर कट में एक जैसी रखें; "
                f"आँखों का झपकना, देखने की दिशा, होंठों का तालमेल और हाथ-पैर की हरकत को एक्शन के साथ मिलाएँ।"
            )

        if any(k in low for k in ("दीवार", "बल्ब", "लाइट", "तार", "कमरा", "सड़क", "गाड़ी", "कुत्ता", "जानवर", "बैकग्राउंड", "wall", "bulb", "light", "wire", "car", "dog", "bg")):
            sections.append(
                f"वातावरण और निरंतरता ({focus}): दीवार, बल्ब/लाइट की दिशा, गाड़ियाँ, कुत्ते या अन्य चीज़ों की जगह और दिशा "
                f"हर शॉट में एक जैसी बनाए रखें।"
            )

        if any(k in low for k in ("कट", "एडिट", "हुक", "रिटेंशन", "संगीत", "ध्वनि", "थंबनेल", "cut", "edit", "hook", "bgm", "music", "sfx", "thumb")):
            sections.append(
                f"एडिटिंग, साउंड और थंबनेल ({focus}): शुरुआत के 0-3 सेकंड में मजबूत हुक रखें, फालतू हिस्सा काटें, "
                f"बोलते समय बैकग्राउंड म्यूजिक धीमा रखें और थंबनेल में कम शब्द व साफ़ भाव रखें।"
            )

        if not sections:
            prev_hint = f" (पिछला विषय: {self._history[-1]})" if self._history else ""
            sections.append(
                f"'{focus}'{prev_hint} पर सीधा प्लान: पहले मुख्य विषय और दृश्य का मकसद तय करें, "
                f"फिर किरदार, आवाज़, चीज़ें और बैकग्राउंड को क्रम में जोड़ें, और अंत में सधे कट, साउंड व थंबनेल पक्के करें।"
            )

        return " | ".join(sections)

    def think(self, prompt="", media_path="", media_name="", media_kind=""):
        self._step += 1
        raw = RedxChip.clip_safe(RedxChip.sanitize_text(prompt or ""), RedxChip.MAX_INPUT_CHARS).strip()
        mn = RedxChip.clean_media_name(media_name) if media_name else ""
        mk = RedxChip.sanitize_text(media_kind or "")
        combined = " ".join(x for x in (raw, mn) if x).strip()
        low = combined.lower()

        if not combined:
            return "कोई स्क्रिप्ट, सीन, किरदार, आवाज़, बैकग्राउंड, कट या थंबनेल का विषय भेजें — तुरंत तैयार करते हैं।"

        if any(w in low for w in ("क्या करते", "काम क्या", "मदद", "what do you do", "features", "help")):
            return (
                "REDX आपकी स्क्रिप्ट और सीन के अनुसार किरदार, आवाज़ का भाव, कपड़े/चीज़ें, "
                "दीवार/लाइट/बैकग्राउंड, कटिंग/साउंड और थंबनेल की दिशा तैयार करता है।"
            )

        if raw and low in ("hi", "hello", "hey", "namaste", "namaskar", "om", "नमस्ते", "हाय", "हेलो"):
            return "REDX तैयार है। स्क्रिप्ट, सीन या कोई भी बात लिखें — हिंदी में सीधा जवाब मिलेगा।"

        focus = self._extract_focus(combined)
        if mn and not raw:
            out = (
                f"मीडिया तैयार [{mk or 'फ़ाइल'}: {mn}]: शुरुआती हुक सेट करें, अनावश्यक हिस्सा काटें, "
                f"आवाज़ और बैकग्राउंड साउंड संतुलित करें और मुख्य फ्रेम से थंबनेल तय करें।"
            )
        else:
            out = self._build_dynamic_plan(low, raw, focus)

        self._history.append(focus)
        if len(self._history) > 6:
            self._history.pop(0)

        out = RedxChip.clip_safe(RedxChip.sanitize_text(out), RedxChip.MAX_RENDER_CHARS).strip()
        if self._is_dup(out):
            out = f"{out} (चरण {self._step})"
        return out

