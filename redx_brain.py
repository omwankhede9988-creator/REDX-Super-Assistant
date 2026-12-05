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
        if len(self._seen) > 100:
            self._seen.pop(0)
        return False

    def _analyze_script(self, low, raw):
        notes = []

        # 1. एक वक्त में कितने किरदार / डायलॉग फ्लो
        if any(w in low for w in ("dialog", "dialogue", "bolna", "bolti", "kirdar", "character", "scene", "script", "baat")):
            notes.append(
                "Dialogue & cast pacing: ek waqt mein 1-2 active speakers rakho, har line 6-12 sec ke andar tight rakho, "
                "bina zaroorat 3+ log ek saath na bolein."
            )

        # 2. आवाज़ व टोन
        if any(w in low for w in ("voice", "aawaz", "awaaz", "tone", "dub", "gussa", "shant", "sad", "funny")):
            notes.append(
                "Voice & tone: emotion ke hisab se pitch aur speed badlo — calm/deep for serious, crisp/fast for punchline, "
                "bina overacting ke natural delivery."
            )

        # 3. कपड़े, चप्पल, शरीर, आँख, होंठ, चोट/टूटा हिस्सा
        if any(w in low for w in ("kapde", "cloth", "shirt", "jacket", "chappal", "shoe", "foot", "hand", "eye", "lip", "broken", "tut", "toot")):
            notes.append(
                "Body, attire & props: outfit/footwear/injury/broken part ko story state se match rakho; "
                "eyes blink + gaze direction + lip-sync + hand/foot movement ko action beat ke saath lock karo."
            )

        # 4. बैकग्राउंड, दीवार, बल्ब, लाइटिंग, गाड़ियाँ, कुत्ते और X-Y-Z एलिमेंट्स
        if any(w in low for w in ("wall", "diwar", "background", "bg", "light", "bulb", "room", "car", "bike", "gaadi", "dog", "kutta", "animal", "wire")):
            notes.append(
                "World, BG & X-Y-Z entities: wall color/texture, bulb/lamp light direction, vehicles/dogs/objects ki position "
                "aur motion continuity ko har cut par same rakho."
            )

        if not notes:
            q = re.sub(r"\s+", " ", raw).strip()[:140]
            notes.append(
                f"Breakdown for '{q}': lock active character count, voice tone, outfit/props, BG/lighting, "
                "smart cuts + BGM/SFX, aur high-CTR thumbnail hook."
            )

        return " | ".join(notes)

    def think(self, prompt="", media_path="", media_name="", media_kind=""):
        self._step += 1
        raw = RedxChip.clip_safe(RedxChip.sanitize_text(prompt or ""), RedxChip.MAX_INPUT_CHARS).strip()
        mn = RedxChip.clean_media_name(media_name) if media_name else ""
        mk = RedxChip.sanitize_text(media_kind or "")
        low = (raw or mn).lower()

        if not raw and not mn:
            return "Script, scene, character, BG, BGM ya thumbnail bhejo — turant pro direction mil jayegi."

        if any(w in low for w in ("kya karte", "what do you do", "kaam kya", "features", "help", "basic")):
            return (
                "REDX Pro Director: script se character count, voice tone, clothes/footwear/injury, "
                "wall/bulb/light, vehicles/dogs/props, smart cuts + BGM/SFX aur thumbnail hook decide karta hai."
            )

        if any(w in low for w in ("hi", "hello", "hey", "namaste", "namaskar", "om", "i love you", "love you")):
            greetings = [
                "REDX Pro mode on. Script ya scene daalo — characters, voice, clothes, BG, cuts aur thumbnail set karte hain.",
                "Ready. Koi script, dialogue line ya scene bhejo — seedha kaam ka breakdown dete hain.",
            ]
            out = greetings[self._step % len(greetings)]
        elif mn and not raw:
            tag = f"{mk or 'media'}: {mn}"
            out = f"Media ready ({tag}). Cut slow parts, match voice + BGM/SFX, lock BG/lighting aur thumbnail frame."
        else:
            out = self._analyze_script(low, raw)

        out = RedxChip.clip_safe(RedxChip.sanitize_text(out), RedxChip.MAX_RENDER_CHARS).strip()
        if self._is_dup(out):
            out = f"{out} [#{self._step}]"
        return out
