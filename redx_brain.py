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
        if len(self._seen) > 60:
            self._seen.pop(0)
        return False

    def think(self, prompt="", media_path="", media_name="", media_kind=""):
        self._step += 1
        raw = RedxChip.clip_safe(RedxChip.sanitize_text(prompt or ""), RedxChip.MAX_INPUT_CHARS).strip()
        mn = RedxChip.clean_media_name(media_name) if media_name else ""
        mk = RedxChip.sanitize_text(media_kind or "")
        low = (raw or mn).lower()

        if not raw and not mn:
            return "Scene, cut, BGM ya thumbnail — kya set karna hai?"

        if any(w in low for w in ("namaste", "hello", "hi", "hey", "om", "नमस्ते", "कैसे हो")):
            lines = [
                "REDX brain active. Character, eyes-lips-motion, wall-bulb-light, BGM-SFX, cuts aur thumbnail — seedha kaam batao.",
                "Ready. Kis scene, script, video cut, BGM ya thumbnail par kaam karna hai?",
            ]
            out = lines[self._step % len(lines)]
        elif any(w in low for w in ("kaam", "kya-kya", "kya kar", "animation", "mission", "क्या-क्या", "एनीमेशन")):
            out = (
                "Animation: eyes focus/blink, lip-sync, hands/feet/body motion, wall color/cables/bulb/lighting. "
                "Editing: smart cut, hook, retention, BGM/SFX, character voice. "
                "Thumbnail: 1-3 bold words, clear subject pop, high contrast."
            )
        elif any(w in low for w in ("edit", "cut", "bgm", "sound", "hook", "एडिट", "कट", "बीजीएम")):
            out = (
                "Edit & BGM: slow parts cut karo, 0-4s strong hook rakho, scene pace ke hisab se BGM/SFX aur "
                "character voice lock karo."
            )
        elif any(w in low for w in ("thumbnail", "ctr", "थंबनेल")):
            out = (
                "Thumbnail: kam shabd, mota font, saaf subject/expression, wall/background se alag pop aur "
                "high contrast."
            )
        elif mn:
            tag = f"{mk or 'media'}: {mn}"
            out = f"Media locked ({tag}). Boring cuts hatao, hook tight rakho, voice + BGM + lighting match karo."
        else:
            q = re.sub(r"\s+", " ", raw).strip()[:160]
            out = f"{q} -> Animation, cut, BGM aur thumbnail ke hisab se agla step kya lock karna hai?"

        out = RedxChip.clip_safe(RedxChip.sanitize_text(out), RedxChip.MAX_RENDER_CHARS).strip()
        if self._is_dup(out):
            out = f"{out} [{self._step}]"
        return out
