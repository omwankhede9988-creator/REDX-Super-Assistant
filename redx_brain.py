import hashlib
import re
from redx_chip import RedxChip


class RedxBrain:
    def __init__(self):
        self._seen = []
        self._step = 0

    def _is_dup(self, txt):
        h = hashlib.md5((txt or "").encode("utf-8", errors="ignore")).hexdigest()
        if h in self._seen:
            return True
        self._seen.append(h)
        if len(self._seen) > 50:
            self._seen.pop(0)
        return False

    def think(self, prompt="", media_path="", media_name="", media_kind=""):
        self._step += 1
        raw = RedxChip.clip_safe(RedxChip.sanitize_text(prompt or ""), RedxChip.MAX_INPUT_CHARS).strip()
        mn = RedxChip.clean_media_name(media_name) if media_name else ""
        mk = RedxChip.sanitize_text(media_kind or "")
        low = (raw or mn).lower()

        if not raw and not mn:
            return "क्या बनाना या काटना है ओम?"

        if any(w in low for w in ("नमस्ते", "hello", "hi ", "hey", "कैसे हो", "क्या हाल")):
            opts = [
                "तैयार हूँ ओम। किस सीन या एडिट पर काम करें?",
                "बोलो ओम, एनीमेशन, कटिंग, BGM या थंबनेल—क्या सेट करना है?",
                "दिमाग चालू है। सीधा काम बताओ।",
            ]
            out = opts[self._step % len(opts)]
        elif any(w in low for w in ("क्या-क्या", "क्या कर सकते", "काम क्या", "what can you do")):
            out = (
                "एनीमेशन (आँख, होंठ/लिप-सिंक, बॉडी, दीवार/रंग/तार/बल्ब/लाइट), "
                "एडिटिंग (स्मार्ट कट, हुक, रिटेंशन, BGM/SFX), और थंबनेल—सब एक साथ।"
            )
        elif mn:
            tag = f" ({mk or 'मीडिया'}: {mn})"
            out = f"मीडिया लॉक{tag}। सुस्त हिस्से काटो, हुक तेज़ रखो, आवाज़ और BGM सीन के हिसाब से सेट करो।"
        else:
            short_q = re.sub(r"\s+", " ", raw).strip()[:150]
            if any(k in low for k in ("थंबनेल", "thumbnail", "ctr")):
                out = f"थंबनेल ({short_q}): 1-3 बोल्ड शब्द, साफ़ चेहरा/कैरेक्टर फोकस, हाई कंट्रास्ट।"
            elif any(k in low for k in ("कट", "cut", "काट", "एडिट", "edit", "bgm", "बीजीएम", "हुक", "hook")):
                out = f"एडिट ({short_q}): बोरियत व खिंचाव काटो, 0-4s में हुक, लय के मुताबिक BGM/SFX और तेज़ कट।"
            elif any(k in low for k in ("एनीमेशन", "animation", "आँख", "आंख", "होंठ", "lip", "कैरेक्टर", "दीवार", "लाइट", "बल्ब", "तार")):
                out = f"एनीमेशन ({short_q}): आँख-होंठ-बॉडी हरकत, दीवार/रंग/तार/बल्ब लाइटिंग, और किरदार के हिसाब से आवाज़ लॉक।"
            else:
                out = f"{short_q} — सीधा और साफ़: अगला कदम क्या है?"

        out = RedxChip.clip_safe(RedxChip.sanitize_text(out), RedxChip.MAX_RENDER_CHARS).strip()
        if self._is_dup(out):
            out = f"{out} [{self._step}]"
        return out
