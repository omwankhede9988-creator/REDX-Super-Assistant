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
        clean = " ".join((note or "").split()).strip()
        if clean and len(clean) > 1 and clean not in self.memory_notes:
            self.memory_notes.append(clean)
            self.memory_notes = self.memory_notes[-80:]

    def _clean_typo_noise(self, raw_text):
        txt = (raw_text or "").strip()
        if not txt:
            return ""
        tokens = re.findall(r"[A-Za-z0-9\u0900-\u097F]+", txt)
        vocab = [
            "animation", "script", "story", "scene", "character", "voice",
            "dubbing", "audio", "light", "lighting", "background", "bgm",
            "music", "edit", "cut", "trim", "shorts", "reel", "video",
            "photo", "gallery", "save",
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

    def _detect_mood(self, low):
        if any(k in low for k in ("sad", "emotional", "dukhi", "dard", "इमोशनल", "दुख", "भावना")):
            return (
                "Emotional & Deep Story",
                "Soft moody light with gentle depth and slow camera motion",
                "Soft piano / ambient BGM (-17 dB) with smooth emotional swell",
            )
        if any(k in low for k in ("funny", "comedy", "roast", "masti", "कॉमेडी", "रोस्ट", "मस्ती")):
            return (
                "Punchy Comedy & Roast",
                "Bright clear key light with crisp zoom cuts and reactions",
                "Upbeat playful groove & clean sound hits timed to punchlines",
            )
        if any(k in low for k in ("action", "fight", "war", "thriller", "suspense", "एक्शन", "सस्पेंस", "खतरनाक")):
            return (
                "High-Energy Action & Suspense",
                "Dramatic contrast lighting with dynamic motion and depth",
                "Driving beat & suspense BGM kept clean under voice",
            )
        return (
            "Creator Studio Pro",
            "Clean studio lighting, clear subject focus & smooth motion",
            "Balanced BGM (-16 dB) keeping voice sharp and natural",
        )

    def _scenes_from_text(self, text):
        parts = [p.strip() for p in re.split(r"[.!?\n।]+", text or "") if p.strip()]
        if not parts:
            return [
                "Scene 1: Strong opening hook",
                "Scene 2: Main story & character action",
                "Scene 3: Clean climax & ending",
            ]
        out = []
        for i, p in enumerate(parts[:4], start=1):
            short = p if len(p) <= 48 else p[:45] + "..."
            out.append(f"Scene {i}: {short}")
        return out

    def process_request(self, user_text="", media_path="", media_name="", media_kind=""):
        if media_path or media_name or media_kind:
            self.set_media(path=media_path, name=media_name, kind=media_kind)

        raw = (user_text or "").strip()
        cleaned = self._clean_typo_noise(raw)
        low = cleaned.lower()
        if cleaned:
            self.remember(cleaned)
            self.last_script = cleaned

        mood, light_tip, bgm_tip = self._detect_mood(low)
        scenes = self._scenes_from_text(cleaned or raw)

        media_line = ""
        if self.last_media_name or self.last_media_path:
            media_line = f"\nMedia: {self.last_media_name or 'Project_Media'} ({self.last_media_kind or 'Media'})"

        lines = [
            f"Studio Mode: {mood}{media_line}",
            "Script & Scene Plan:",
        ]
        for sc in scenes:
            lines.append(f"- {sc}")
        lines.append(f"Lighting: {light_tip}")
        lines.append(f"BGM: {bgm_tip}")
        lines.append("Tap Save to Gallery below when ready.")
        return "\n".join(lines)

