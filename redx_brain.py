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
            "hai", "hain", "aur", "ke", "ki", "ka", "ko", "se", "me", "mein", "par",
            "kya", "kyun", "kaise", "kab", "kahan", "kaun", "batao", "karo", "do", "de",
            "the", "is", "are", "a", "an", "to", "for", "of", "in", "on", "with", "what", "how",
        }
        picked = []
        for w in words:
            wl = w.lower()
            if wl not in stop and len(wl) > 1 and wl not in picked:
                picked.append(w)
            if len(picked) >= 5:
                break
        return ", ".join(picked) if picked else "current scene"

    def _build_dynamic_plan(self, low, raw, focus):
        sections = []

        # 1. एक वक्त में बोलने वाले किरदार व संवाद की गति
        if any(k in low for k in ("bol", "bolna", "bolti", "dialog", "dialogue", "baat", "kirdar", "character", "log", "ek waqt")):
            sections.append(
                f"Cast & dialogue ({focus}): ek waqt mein 1-2 active speakers rakho; har dialogue 5-10 sec mein crisp rakho "
                f"aur bina wajah 3+ log ek saath na bolein."
            )

        # 2. आवाज़, टोन और डबिंग
        if any(k in low for k in ("aawaz", "awaaz", "voice", "tone", "dub", "gussa", "shant", "udar", "sad", "has", "funny", "dar", "fear")):
            sections.append(
                f"Voice & emotion ({focus}): scene ke mood ke mutabik pitch aur pace set karo — tension/serious mein calm & steady, "
                f"fast action mein sharp delivery, bina artificial overacting ke."
            )

        # 3. कपड़े, चप्पल/जूते, शरीर, आँख, होंठ और टूटा/चोट वाला हिस्सा
        if any(k in low for k in ("kapd", "cloth", "shirt", "jacket", "pant", "jeans", "chappal", "shoe", "foot", "hand", "eye", "lip", "tut", "toot", "broken", "chot")):
            sections.append(
                f"Body, attire & state ({focus}): kapde, footwear, injury ya broken prop ka state har shot mein same rakho; "
                f"eyes blink + gaze target + lip-sync + hand/foot movement ko action beat ke saath sync karo."
            )

        # 4. वातावरण, दीवार, बल्ब/लाइट, तार, गाड़ियाँ, कुत्ते/जानवर
        if any(k in low for k in ("diwar", "wall", "bulb", "light", "wire", "room", "kamra", "gali", "road", "car", "bike", "gaadi", "kutta", "dog", "animal", "bg", "background")):
            sections.append(
                f"Environment & X-Y-Z continuity ({focus}): wall texture, bulb/light direction, vehicles, dogs/animals aur props "
                f"ki position aur movement direction ko cut ke baad bhi consistent rakho."
            )

        # 5. कटिंग, रिटेंशन, BGM और थंबनेल
        if any(k in low for k in ("cut", "edit", "trim", "hook", "retention", "bgm", "music", "sfx", "sound", "thumb", "thumbnail", "ctr")):
            sections.append(
                f"Edit, BGM & thumbnail ({focus}): 0-3s hook tight rakho, dead air cut karo, dialogue ke dauran BGM low rakho, "
                f"aur thumbnail mein 1-3 bold words + sharp expression + clear contrast rakho."
            )

        # 6. सामान्य / बेसिक सवाल या किसी भी नए विषय पर सीधा जवाब
        if not sections:
            prev_hint = f" (pichhla topic: {self._history[-1]})" if self._history else ""
            sections.append(
                f"Direct breakdown for '{focus}'{prev_hint}: pehle main subject aur scene goal clear karo, "
                f"phir active character/voice/props/BG ko action sequence mein jodo, aur end mein tight cut + BGM + thumbnail lock karo."
            )

        return " || ".join(sections)

    def think(self, prompt="", media_path="", media_name="", media_kind=""):
        self._step += 1
        raw = RedxChip.clip_safe(RedxChip.sanitize_text(prompt or ""), RedxChip.MAX_INPUT_CHARS).strip()
        mn = RedxChip.clean_media_name(media_name) if media_name else ""
        mk = RedxChip.sanitize_text(media_kind or "")
        combined = " ".join(x for x in (raw, mn) if x).strip()
        low = combined.lower()

        if not combined:
            return "Koi script, scene, character, voice, BG, cut ya thumbnail ka point bhejo — turant plan banate hain."

        if any(w in low for w in ("kya karte", "what do you do", "kaam kya", "features", "help")):
            return (
                "REDX Director: tumhare prompt/script ke hisab se character count, voice tone, clothes/footwear/props, "
                "wall/bulb/light, vehicles/dogs/BG, smart cuts + BGM/SFX aur thumbnail direction banata hai."
            )

        if raw and low in ("hi", "hello", "hey", "namaste", "namaskar", "om"):
            return "REDX ready hai. Script, scene ya koi bhi sawaal bhejo — seedha kaam ka jawab dete hain."

        focus = self._extract_focus(combined)
        if mn and not raw:
            out = (
                f"Media breakdown [{mk or 'file'}: {mn}]: opening hook set karo, slow/extra parts trim karo, "
                f"voice + BGM/SFX balance karo, aur main frame se thumbnail lock karo."
            )
        else:
            out = self._build_dynamic_plan(low, raw, focus)

        self._history.append(focus)
        if len(self._history) > 6:
            self._history.pop(0)

        out = RedxChip.clip_safe(RedxChip.sanitize_text(out), RedxChip.MAX_RENDER_CHARS).strip()
        if self._is_dup(out):
            out = f"{out} (step {self._step})"
        return out
