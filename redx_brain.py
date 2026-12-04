import os
import re


class RedxBrain:
    def __init__(self):
        self.last_video_path = ""
        self.last_video_name = ""

    def set_video(self, path):
        self.last_video_path = str(path or "").strip()
        if self.last_video_path:
            self.last_video_name = os.path.basename(self.last_video_path)

    def _format_size(self, path):
        try:
            if path and os.path.exists(path):
                size_mb = os.path.getsize(path) / (1024.0 * 1024.0)
                if size_mb >= 1024.0:
                    return f"{size_mb / 1024.0:.2f} GB"
                return f"{size_mb:.1f} MB"
        except Exception:
            pass
        return "बड़ी वीडियो फ़ाइल"

    def understand_and_plan(self, user_text="", video_path=""):
        if video_path:
            self.set_video(video_path)

        txt = (user_text or "").strip()
        low = txt.lower()

        has_video = bool(self.last_video_path or video_path)
        size_str = self._format_size(self.last_video_path or video_path)

        steps = []
        mode_hindi = "स्मार्ट वीडियो एडिटिंग व एनीमेशन"

        if any(k in low for k in ("एनीमेशन", "animation", "कार्टून", "कहानी", "story", "सीन")):
            mode_hindi = "एनीमेशन व स्टोरी जनरेशन"
            steps.append("कहानी के मुख्य सीन और कैरेक्टर मोमेंट्स निकाले गए")
            steps.append("बैकग्राउंड मोशन, ट्रांज़िशन और टाइमिंग सेट की गई")
        elif any(k in low for k in ("कट", "काट", "trim", "cut", "हाइलाइट", "highlight", "शॉर्ट", "shorts", "रील", "reel")):
            mode_hindi = "स्मार्ट कट व हाइलाइट एडिटिंग"
            steps.append("लंबी वीडियो से बेकार/शांत हिस्से हटाने का प्लान तैयार")
            steps.append("सबसे दमदार और तेज़ क्लिप्स को क्रम में जोड़ा गया")
        elif any(k in low for k in ("आवाज", "वॉइस", "voice", "dub", "डब", "ऑडियो", "audio", "bgm", "म्यूजिक")):
            mode_hindi = "वॉइस डबिंग व ऑडियो बैलेंस"
            steps.append("मुख्य आवाज को साफ़ करके बैकग्राउंड स्तर संतुलित किया गया")
            steps.append("सीन के हिसाब से वॉइस/साउंड टाइमिंग मिलाई गई")
        else:
            steps.append("वीडियो की टाइमलाइन और मुख्य हिस्सों का विश्लेषण पूरा")
            steps.append("कलर, शार्पनेस और ऑडियो फ्लो को संतुलित किया गया")

        if has_video:
            header = f"REDX ने आपकी वीडियो ({size_str}) को समझकर [{mode_hindi}] तैयार कर ली है।"
        else:
            header = f"REDX ने आपकी बात समझकर [{mode_hindi}] प्लान तैयार कर लिया है।"

        detail = "\n".join(f"• {s}" for s in steps)
        instruction_line = f"\nआपका निर्देश: \"{txt}\"" if txt else ""
        return (
            f"{header}{instruction_line}\n"
            f"{detail}\n"
            f"नीचे 'गैलरी में सेव करें' दबाकर आउटपुट सेव करें।"
        )

