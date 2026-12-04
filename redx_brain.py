import os
import re


class RedxBrain:
    def __init__(self):
        self.last_media_path = ""
        self.last_media_name = ""
        self.last_media_kind = ""
        self.memory_notes = []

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
        clean = (note or "").strip()
        if clean and clean not in self.memory_notes:
            self.memory_notes.append(clean)
            self.memory_notes = self.memory_notes[-50:]

    def _size_text(self, path=""):
        p = path or self.last_media_path
        try:
            if p and os.path.exists(p):
                mb = os.path.getsize(p) / (1024.0 * 1024.0)
                if mb >= 1024.0:
                    return f"{mb / 1024.0:.2f} GB"
                return f"{mb:.1f} MB"
        except Exception:
            pass
        return "Ready"

    def _detect_mood_and_style(self, text_low):
        if any(k in text_low for k in ("sad", "emotional", "dukhi", "emotion", "dard", "ghar", "yaad", "इमोशनल", "दुख", "भावना")):
            return {
                "mood": "Emotional / Deep Story",
                "bg": "Soft moody dark/warm gradient, slow parallax scene, gentle depth blur",
                "bgm": "Soft piano / ambient pads, low volume (-18 dB to -14 dB), emotional swell at climax",
                "pacing": "Slow, heartfelt pauses with clear voice breathing room",
            }
        if any(k in text_low for k in ("funny", "comedy", "roast", "masti", "mazak", "कॉमेडी", "रोस्ट", "मस्ती")):
            return {
                "mood": "Punchy Comedy / Roast",
                "bg": "Bright dynamic pop/contrast frames, quick zoom cuts, expressive reaction shots",
                "bgm": "Upbeat quirky percussion / playful synth, crisp punchy hits on punchlines",
                "pacing": "Fast cuts (2-4 sec), sharp timing right after every joke/line",
            }
        if any(k in text_low for k in ("action", "fight", "war", "thriller", "suspense", "intense", "एक्शन", "सस्पेंस", "थ्रिलर")):
            return {
                "mood": "High-Tension / Action",
                "bg": "High-contrast dark/neon or dramatic battle/chase scene, camera shake & speed ramps",
                "bgm": "Driving bass pulse, tension risers, heavy impact hits at key turns",
                "pacing": "Tight hook in first 3 sec, escalating beat every few seconds",
            }
        return {
            "mood": "Engaging Creator Story",
            "bg": "Clean high-contrast visual scene with subtle motion, clear focal subject & depth",
            "bgm": "Smooth modern lo-fi / rhythmic groove, steady under-voice level (-16 dB)",
            "pacing": "Strong opening hook, clear middle story beats, clean payoff ending",
        }

    def _animation_blueprint(self, user_text_low):
        wants_anim = any(
            k in user_text_low
            for k in (
                "anim", "animation", "cartoon", "story", "kahani", "scene",
                "bg", "background", "bgm", "music", "sound", "एनीमेशन",
                "कार्टून", "कहानी", "सीन", "बैकग्राउंड", "बीजीएम", "म्यूजिक",
            )
        )
        if not wants_anim:
            return None
        return [
            "1. Hook & Concept: Start strong so viewers stay past the first few seconds.",
            "2. Script & Scenes: Break idea into short visual beats (Intro -> Build-up -> Twist/Point -> Outro).",
            "3. Visuals & Background: Match background tone & motion to the emotion instead of flat static frames.",
            "4. Voice & BGM Mix: Keep voice crystal clear and let BGM support mood without overpowering words.",
            "5. Smooth Motion & Cuts: Use clean transitions, subtle zoom/pan, and consistent rhythm.",
        ]

    def process_request(self, user_text="", media_path="", media_name="", media_kind=""):
        if media_path or media_name or media_kind:
            self.set_media(path=media_path, name=media_name, kind=media_kind)

        txt = (user_text or "").strip()
        low = txt.lower()
        self.remember(txt)

        style = self._detect_mood_and_style(low)
        anim_steps = self._animation_blueprint(low)

        media_info = ""
        if self.last_media_name or self.last_media_path:
            m_name = self.last_media_name or "Video_Project"
            m_kind = self.last_media_kind or "Video"
            m_size = self._size_text(self.last_media_path)
            media_info = f"\nMedia: {m_name} ({m_kind}, {m_size})"

        lines = [
            f"REDX Brain: Bilkul samajh gaya Om. Vibe/Mode -> {style['mood']}.{media_info}",
            f"• Background idea: {style['bg']}",
            f"• BGM direction: {style['bgm']}",
            f"• Pacing & flow: {style['pacing']}",
        ]

        if anim_steps:
            lines.append("• How animation works best:")
            for step in anim_steps:
                lines.append(f"  {step}")

        if txt:
            lines.append(f"• Your note: \"{txt}\"")

        lines.append("Jab chaho is plan ko Gallery mein Save kar sakte ho.")
        return "\n".join(lines)

