import json
import os
import re
import time


class RedxBridge:
    VIDEO_EXTS = (".mp4", ".mov", ".mkv", ".avi", ".3gp", ".webm", ".m4v", ".ts", ".flv")

    def __init__(self, app_dir=".", api_key="", models=None, max_retries=1):
        self.app_dir = app_dir or "."
        try:
            os.makedirs(self.app_dir, exist_ok=True)
        except Exception:
            pass

        self.api_key = ""
        self.models = tuple(models) if models else ("redx-fast-local",)
        self.max_retries = 1

        self.is_paused = False
        self._foreground = True
        self._media = {"path": "", "name": "", "kind": "", "attachments": []}
        self._speech_chunks = []
        self._speech_idx = 0
        self._notes_path = os.path.join(self.app_dir, "redx_notes.json")
        self._notes = self._load_notes()

    def set_api_key(self, key, persist=False):
        self.api_key = ""

    def _load_notes(self):
        try:
            if os.path.exists(self._notes_path):
                with open(self._notes_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    return data[-100:]
        except Exception:
            pass
        return []

    def save_notes(self):
        try:
            with open(self._notes_path, "w", encoding="utf-8") as f:
                json.dump(self._notes[-100:], f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def set_app_foreground(self, fg: bool):
        self._foreground = bool(fg)

    def is_app_foreground(self) -> bool:
        return bool(self._foreground)

    def should_notify_background(self) -> bool:
        return not bool(self._foreground)

    def _looks_like_video(self, path="", name="", kind=""):
        k = str(kind or "").strip().lower()
        if k in ("video", "vid", "animation"):
            return True
        combined = f"{str(path or '').lower()} {str(name or '').lower()}"
        if any(ext in combined for ext in self.VIDEO_EXTS):
            return True
        if "/video/" in combined or "video%3a" in combined or "video/" in combined:
            return True
        return False

    def set_media(self, path="", name="", kind="", thumb_path="", attachments=None):
        try:
            atts = list(attachments) if isinstance(attachments, (list, tuple)) else []
            norm_atts = []
            has_vid_att = False
            for a in atts[:16]:
                if isinstance(a, dict):
                    ap = str(a.get("path") or "")
                    an = str(a.get("name") or "")
                    ak = "video" if self._looks_like_video(ap, an, a.get("kind", "")) else str(a.get("kind") or "photo")
                    if ak == "video":
                        has_vid_att = True
                    norm_atts.append({
                        "kind": ak,
                        "name": an,
                        "path": ap,
                        "size_label": str(a.get("size_label") or ""),
                    })

            resolved_kind = (
                "video"
                if (self._looks_like_video(path, name, kind) or has_vid_att)
                else str(kind or ("photo" if (path or name) else ""))
            )
            self._media = {
                "path": str(path or ""),
                "name": str(name or ""),
                "kind": resolved_kind,
                "attachments": norm_atts,
            }
        except Exception:
            self._media = {"path": "", "name": "", "kind": "", "attachments": []}

    def clear_media(self):
        self._media = {"path": "", "name": "", "kind": "", "attachments": []}

    def has_saveable_media(self, media_path="", media_kind=""):
        try:
            p = str(media_path or self._media.get("path", "") or "").strip()
            if not p or p.startswith("content://"):
                return False
            if p.startswith("file://"):
                p = p[7:]
            return bool(p and os.path.isfile(p))
        except Exception:
            return False

    def _detect_vibe(self, text):
        text = str(text or "")
        low = text.lower()
        if any(
            k in text
            for k in ["रोस्ट", "मज़ाक", "मजाक", "कॉमेडी", "हँसी", "हंसी", "पागल", "बेवकूफ", "पंच", "झगड़ा"]
        ) or any(k in low for k in ["roast", "funny", "comedy", "lol", "punch"]):
            return {
                "mood": "तीखा कॉमेडी / पंच-ड्रिवन",
                "lighting": "ब्राइट कंट्रास्ट लाइट, साफ़ बैकग्राउंड, रिएक्शन पर फोकस",
                "bgm": "अपबीट हल्का कॉमिक लूप + शार्प पंच SFX",
                "pacing": "तेज़ कट्स, 2–4 सेकंड के शॉट्स, तीखे पॉज़ के बाद पंच",
            }
        if any(
            k in text
            for k in ["दर्द", "याद", "घर", "अकेला", "आँसू", "आंसू", "रात", "खोया", "दिल", "गांव", "गाँव", "माँ", "पिता"]
        ) or any(k in low for k in ["sad", "emotional", "night", "alone", "home"]):
            return {
                "mood": "गहरा इमोशनल / दिल छूने वाला",
                "lighting": "सॉफ्ट मूनलाइट / वॉर्म एम्बर शैडो, हल्की विग्नेट",
                "bgm": "धीमा इमोशनल पियानो / एम्बिएंट पैड, कम वॉल्यूम पर डायलॉग के साथ",
                "pacing": "धीमा ज़ूम, शांत पॉज़, भावनात्मक ठहराव",
            }
        return {
            "mood": "डायनामिक स्टोरीटेलिंग / एनिमेटेड ड्रामा",
            "lighting": "सीन के हिसाब से नेचुरल डेलाइट या ड्रामाटिक साइड-लाइट",
            "bgm": "कहानी के मोड़ के साथ बदलता हल्का बैकग्राउंड स्कोर",
            "pacing": "स्मूथ कट्स, रिएक्शन शॉट्स, क्लियर डायलॉग टाइमिंग",
        }

    def _extract_characters(self, text):
        found = []
        try:
            for m in re.finditer(r"^\s*([A-Za-z\u0900-\u097F]{2,20})\s*[:\-]", str(text or ""), flags=re.MULTILINE):
                name = m.group(1).strip()
                if name not in found and name not in {"सीन", "Scene", "लोकेशन", "Location", "नोट", "Note"}:
                    found.append(name)
        except Exception:
            pass
        if not found:
            found = ["मुख्य पात्र", "साथी पात्र"]
        return found[:5]

    def _extract_location(self, text):
        text = str(text or "")
        loc_map = [
            (["कमरा", "घर", "आँगन", "आंगन", "दरवाज़ा", "दरवाजा", "छत", "किचन", "रसोई"], "घर के भीतर / आँगन / छत"),
            (["गाँव", "गांव", "खेत", "सड़क", "सडक", "बाज़ार", "बाजार", "गली", "स्टेशन"], "गाँव/कस्बे की सड़क, गली या बाहरी लोकेशन"),
            (["ऑफिस", "स्कूल", "कॉलेज", "क्लास", "हॉस्टल", "रूम"], "हॉस्टल / कमरा / वर्कस्पेस"),
        ]
        for keys, loc in loc_map:
            if any(k in text for k in keys):
                return loc
        return "कहानी के मुताबिक मुख्य लोकेशन (घर का कमरा / बाहरी रास्ता)"

    def _split_scenes(self, text):
        text = str(text or "").strip()
        if not text:
            return ["मुख्य सीन"]
        raw_blocks = [b.strip() for b in re.split(r"\n\s*\n+", text) if b.strip()]
        if len(raw_blocks) == 1:
            sents = [s.strip() for s in re.split(r"(?<=[।.!?])\s+", raw_blocks[0]) if s.strip()]
            grouped = []
            buf = ""
            for s in sents:
                if len(buf) + len(s) + 1 <= 360:
                    buf = f"{buf} {s}".strip() if buf else s
                else:
                    if buf:
                        grouped.append(buf)
                    buf = s
            if buf:
                grouped.append(buf)
            raw_blocks = grouped or [raw_blocks[0]]
        return raw_blocks[:12]

    def _is_script_or_production(self, text, has_video=False):
        if has_video:
            return True
        clean = str(text or "").strip()
        if len(clean) >= 95 or "\n" in clean:
            return True
        keywords = [
            "स्क्रिप्ट", "सीन", "कैरेक्टर", "एनिमेशन", "कार्टून", "एडिटिंग",
            "डायलॉग", "लोकेशन", "कहानी", "वीडियो", "रील", "रोस्ट", "पंच",
            "script", "scene", "character", "animation", "cartoon", "edit",
        ]
        low = clean.lower()
        return any(k in clean for k in keywords) or any(k in low for k in keywords)

    def _chat_reply(self, text):
        text = str(text or "")
        low = text.strip().lower()
        if low in {"hi", "hello", "hey", "hii", "हाय", "हैलो", "नमस्ते"}:
            return "बोलो, किस चीज़ पर काम करना है — आइडिया, सवाल या स्क्रिप्ट?"
        if any(q in text for q in ["कैसे हो", "क्या हाल", "कैसा है", "क्या चल रहा"]):
            return "एकदम तैयार हूँ। बताओ आगे क्या चलाना है?"
        vibe = self._detect_vibe(text)
        return (
            f"टोन {vibe['mood']} जैसा है। "
            f"अगर इसे सीन, कैरेक्टर, लोकेशन और एडिटिंग में ढालना है तो स्क्रिप्ट या पूरा आइडिया दो, तुरंत पूरा प्लान बन जाएगा।"
        )

    def _build_full_direction(self, script_text, video_names=None):
        vibe = self._detect_vibe(script_text)
        chars = self._extract_characters(script_text)
        location = self._extract_location(script_text)
        scenes = self._split_scenes(script_text)
        v_list = list(video_names or [])

        char_block = "\n".join(
            f"- **{c}**: चेहरा, बाल, आइब्रो, भाव और कपड़े हर सीन में लॉक; डायलॉग के समय स्पष्ट टोन और ठहराव।"
            for c in chars
        )

        scene_lines = []
        for idx, sc in enumerate(scenes, start=1):
            speaker = chars[(idx - 1) % len(chars)]
            clean_sc = re.sub(r"\s+", " ", sc).strip()
            vid_tag = f" | वीडियो क्लिप: {v_list[(idx - 1) % len(v_list)]}" if v_list else ""
            scene_lines.append(
                f"### सीन {idx}\n"
                f"- **क्या होगा:** {clean_sc}{vid_tag}\n"
                f"- **बोलने वाला / टाइमिंग:** {speaker} — शुरुआत में भाव के साथ बोलेगा, बीच में पॉज़, अंत में रिएक्शन/कट।\n"
                f"- **घर व लोकेशन:** {location} | प्रॉप्स: सीन से जुड़ी मुख्य चीज़ें साफ़ दिखें।\n"
                f"- **लाइटिंग व एडिटिंग:** {vibe['lighting']} | {vibe['pacing']} | {vibe['bgm']}।"
            )

        vo_lines = " ".join(re.sub(r"\s+", " ", s).strip() for s in scenes)
        media_status = (
            f"वीडियो इनपुट लॉक ({', '.join(v_list)}) — एडिटिंग और एनिमेशन के लिए तैयार"
            if v_list
            else "स्क्रिप्ट / सीन डायरेक्शन मोड"
        )

        return (
            f"## डायरेक्शन प्लान\n"
            f"- **मीडिया स्टेटस:** {media_status}\n"
            f"- **मूड व टोन:** {vibe['mood']}\n"
            f"- **मुख्य लोकेशन / घर:** {location}\n"
            f"- **एडिटिंग व साउंड:** {vibe['pacing']} | {vibe['bgm']}\n\n"
            f"## कैरेक्टर लॉक\n{char_block}\n\n"
            f"{chr(10).join(scene_lines)}\n\n"
            f"## वॉयस-ओवर / TTS लाइन\n{vo_lines}"
        )

    def ask_brain(self, prompt="", media_path="", media_name="", media_kind="", thumb_path="", attachments=None):
        try:
            p = str(prompt or "").strip()
            m_path = str(media_path or self._media.get("path", "") or "").strip()
            m_name = str(media_name or self._media.get("name", "") or "").strip()
            m_kind = str(media_kind or self._media.get("kind", "") or "").strip()
            atts = list(attachments) if isinstance(attachments, (list, tuple)) else list(self._media.get("attachments") or [])

            video_names = []
            all_media_labels = []

            for a in atts[:8]:
                if isinstance(a, dict):
                    ap = str(a.get("path") or "").strip()
                    an = str(a.get("name") or "").strip()
                    ak = a.get("kind") or ""
                    clean_nm = an or (ap.split("/")[-1].split("?")[0] if ap else "वीडियो")
                    if self._looks_like_video(ap, clean_nm, ak):
                        video_names.append(clean_nm)
                        all_media_labels.append(f"वीडियो: {clean_nm}")
                    elif ap or an:
                        all_media_labels.append(clean_nm)

            if not all_media_labels and (m_path or m_name):
                fallback_nm = m_name or (m_path.split("/")[-1].split("?")[0] if m_path else "वीडियो")
                if self._looks_like_video(m_path, fallback_nm, m_kind):
                    video_names.append(fallback_nm)
                    all_media_labels.append(f"वीडियो: {fallback_nm}")
                else:
                    all_media_labels.append(fallback_nm)

            has_video = bool(video_names)
            media_note = f" [मीडिया: {', '.join(all_media_labels)}]" if all_media_labels else ""

            if not p and not media_note:
                return "आइडिया, वीडियो या स्क्रिप्ट दो।"

            base_work_text = p if p else (
                f"इस वीडियो ({', '.join(video_names)}) के लिए एनिमेशन, सीन-बाय-सीन कट और एडिटिंग प्लान बनाओ।"
                if has_video
                else "इस मीडिया के लिए सीन और एडिटिंग प्लान बनाओ।"
            )

            full_input = f"{base_work_text}{media_note}".strip()
            if self._is_script_or_production(full_input, has_video=has_video):
                result = self._build_full_direction(base_work_text, video_names=video_names)
            else:
                result = self._chat_reply(full_input)

            try:
                self._notes.append({
                    "ts": int(time.time()),
                    "media_type": "video" if has_video else "text_or_other",
                    "videos": video_names[:8],
                    "prompt_preview": p[:180],
                    "reply_preview": result[:400],
                })
                self.save_notes()
            except Exception:
                pass
            return result
        except Exception:
            return "वीडियो और मैसेज मिल गया है। एडिटिंग या एनिमेशन में आगे क्या करना है, बताओ?"

    def prepare_speech(self, text):
        try:
            self.is_paused = False
            clean = re.sub(r"[*_`#]+", " ", str(text or ""))
            clean = re.sub(r"\s+", " ", clean).strip()
            if not clean:
                self._speech_chunks = []
                self._speech_idx = 0
                return ""

            sentences = re.split(r"(?<=[।.!?])\s+", clean)
            chunks = []
            buf = ""
            for s in sentences:
                s = s.strip()
                if not s:
                    continue
                if len(buf) + len(s) + 1 <= 260:
                    buf = f"{buf} {s}".strip() if buf else s
                else:
                    if buf:
                        chunks.append(buf)
                    buf = s
            if buf:
                chunks.append(buf)

            self._speech_chunks = chunks or [clean[:260]]
            self._speech_idx = 1
            return self._speech_chunks[0]
        except Exception:
            self._speech_chunks = []
            self._speech_idx = 0
            return ""

    def next_speech_chunk(self):
        if self.is_paused:
            return ""
        if self._speech_idx < len(self._speech_chunks):
            out = self._speech_chunks[self._speech_idx]
            self._speech_idx += 1
            return out
        return ""

    def stop_speech(self):
        self.is_paused = True

    def resume_speech(self):
        self.is_paused = False
        if self._speech_idx < len(self._speech_chunks):
            return self.next_speech_chunk()
        return ""

    def download_media_or_script(self, text="", media_path="", media_kind=""):
        try:
            src_media = str(media_path or self._media.get("path", "") or "").strip()
            if src_media and not src_media.startswith("content://") and os.path.exists(src_media):
                out_dir = os.path.join(self.app_dir, "exports")
                os.makedirs(out_dir, exist_ok=True)
                base = os.path.basename(src_media)
                dst = os.path.join(out_dir, f"{int(time.time())}_{base}")
                try:
                    with open(src_media, "rb") as rf, open(dst, "wb") as wf:
                        wf.write(rf.read())
                    return dst
                except Exception:
                    return src_media

            if text:
                out_dir = os.path.join(self.app_dir, "exports")
                os.makedirs(out_dir, exist_ok=True)
                dst = os.path.join(out_dir, f"redx_plan_{int(time.time())}.txt")
                try:
                    with open(dst, "w", encoding="utf-8") as f:
                        f.write(str(text))
                    return dst
                except Exception:
                    return ""
        except Exception:
            pass
        return ""
