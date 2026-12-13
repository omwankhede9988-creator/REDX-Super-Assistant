import json
import os
import re
import time


class RedxBridge:
    VIDEO_EXTS = (".mp4", ".mov", ".mkv", ".avi", ".3gp", ".webm", ".m4v", ".ts", ".flv")
    PHOTO_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")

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
        self.last_output_path = ""
        self._media = {
            "path": "",
            "name": "",
            "kind": "",
            "thumb_path": "",
            "attachments": [],
        }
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
            tmp_path = f"{self._notes_path}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(self._notes[-100:], f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self._notes_path)
        except Exception:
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

    def _classify_kind(self, path="", name="", kind=""):
        k = str(kind or "").strip().lower()
        if k in ("video", "vid"):
            return "video"
        if k in ("photo", "image", "img"):
            return "photo"

        combined = f"{str(path or '').lower()} {str(name or '').lower()}"
        if any(ext in combined for ext in self.VIDEO_EXTS) or "/video/" in combined or "video%3a" in combined:
            return "video"
        if any(ext in combined for ext in self.PHOTO_EXTS) or "/image/" in combined or "image%3a" in combined:
            return "photo"
        return ""

    def _format_size(self, num_bytes):
        try:
            b = int(num_bytes or 0)
            if b <= 0:
                return ""
            if b >= 1024 * 1024 * 1024:
                return f"{b / (1024 ** 3):.2f} GB"
            if b >= 1024 * 1024:
                return f"{b / (1024 ** 2):.1f} MB"
            return f"{max(1, b // 1024)} KB"
        except Exception:
            return ""

    def set_media(self, path="", name="", kind="", thumb_path="", attachments=None):
        try:
            atts = list(attachments) if isinstance(attachments, (list, tuple)) else []
            norm_atts = []
            for a in atts[:16]:
                if isinstance(a, dict):
                    ap = str(a.get("path") or "").strip()
                    an = str(a.get("name") or "").strip()
                    ak = self._classify_kind(ap, an, a.get("kind", "")) or "photo"
                    sz_bytes = int(a.get("size_bytes", 0) or 0)
                    if sz_bytes <= 0 and ap and not ap.startswith("content://"):
                        try:
                            real_p = ap[7:] if ap.startswith("file://") else ap
                            if os.path.isfile(real_p):
                                sz_bytes = os.path.getsize(real_p)
                        except Exception:
                            sz_bytes = 0
                    sz_lbl = str(a.get("size_label") or "") or self._format_size(sz_bytes)
                    norm_atts.append({
                        "kind": ak,
                        "name": an,
                        "path": ap,
                        "thumb_path": str(a.get("thumb_path") or "").strip(),
                        "duration_label": str(a.get("duration_label") or "").strip(),
                        "resolution_label": str(a.get("resolution_label") or "").strip(),
                        "frame_paths": list(a.get("frame_paths") or [])[:8],
                        "size_bytes": sz_bytes,
                        "size_label": sz_lbl,
                    })

            resolved_kind = self._classify_kind(path, name, kind)
            if not resolved_kind and norm_atts:
                resolved_kind = norm_atts[0].get("kind", "photo")

            resolved_thumb = str(thumb_path or "").strip()
            if not resolved_thumb and norm_atts:
                resolved_thumb = str(norm_atts[0].get("thumb_path") or "").strip()

            self._media = {
                "path": str(path or "").strip(),
                "name": str(name or "").strip(),
                "kind": resolved_kind,
                "thumb_path": resolved_thumb,
                "attachments": norm_atts,
            }
        except Exception:
            self._media = {
                "path": "",
                "name": "",
                "kind": "",
                "thumb_path": "",
                "attachments": [],
            }

    def clear_media(self):
        self._media = {
            "path": "",
            "name": "",
            "kind": "",
            "thumb_path": "",
            "attachments": [],
        }

    def has_saveable_media(self, media_path="", media_kind=""):
        try:
            out_p = str(self.last_output_path or "").strip()
            p = str(media_path or "").strip()
            if not p or not out_p or os.path.abspath(p) != os.path.abspath(out_p):
                return False
            if p.startswith("content://"):
                return False
            if p.startswith("file://"):
                p = p[7:]
            return bool(p and os.path.isfile(p) and os.path.getsize(p) > 0)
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
                "lighting": "ब्राइट कंट्रास्ट लाइट, रिएक्शन पर फोकस",
                "bgm": "हल्का कॉमिक लूप + पंच SFX",
                "pacing": "तेज़ कट्स, छोटे शॉट्स, पॉज़ के बाद पंच",
            }
        if any(
            k in text
            for k in ["दर्द", "याद", "घर", "अकेला", "आँसू", "आंसू", "रात", "खोया", "दिल", "गांव", "गाँव", "माँ", "पिता"]
        ) or any(k in low for k in ["sad", "emotional", "night", "alone", "home"]):
            return {
                "mood": "गहरा इमोशनल",
                "lighting": "सॉफ्ट लाइट और हल्की शैडो",
                "bgm": "धीमा इमोशनल बैकग्राउंड स्कोर",
                "pacing": "धीमा ज़ूम और शांत पॉज़",
            }
        return {
            "mood": "डायनामिक स्टोरीटेलिंग",
            "lighting": "सीन के हिसाब से नेचुरल या ड्रामाटिक लाइट",
            "bgm": "सीन के हिसाब से हल्का बैकग्राउंड स्कोर",
            "pacing": "स्मूथ कट्स और स्पष्ट डायलॉग टाइमिंग",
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
            (["गाँव", "गांव", "खेत", "सड़क", "सडक", "बाज़ार", "बाजार", "गली", "स्टेशन"], "गाँव या शहर की सड़क / गली"),
            (["ऑफिस", "स्कूल", "कॉलेज", "क्लास", "हॉस्टल", "रूम"], "कमरा / क्लास / वर्कस्पेस"),
        ]
        for keys, loc in loc_map:
            if any(k in text for k in keys):
                return loc
        return "कहानी के मुताबिक मुख्य लोकेशन"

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

    def _wants_full_plan(self, text):
        clean = str(text or "").strip()
        if len(clean) >= 120 or "\n" in clean:
            return True
        plan_words = [
            "स्क्रिप्ट", "सीन", "कैरेक्टर", "एनिमेशन", "कार्टून", "एडिटिंग",
            "डायलॉग", "लोकेशन", "कहानी", "डायरेक्शन", "प्लान",
            "script", "scene", "character", "animation", "cartoon", "edit", "direction", "plan",
        ]
        low = clean.lower()
        return any(w in clean for w in plan_words) or any(w in low for w in plan_words)

    def _build_full_direction(self, script_text, video_items=None):
        vibe = self._detect_vibe(script_text)
        chars = self._extract_characters(script_text)
        location = self._extract_location(script_text)
        scenes = self._split_scenes(script_text)
        v_list = list(video_items or [])

        char_block = "\n".join(
            f"- {c}: हर सीन में एक जैसा लुक और स्पष्ट डायलॉग टाइमिंग।"
            for c in chars
        )

        scene_lines = []
        for idx, sc in enumerate(scenes, start=1):
            speaker = chars[(idx - 1) % len(chars)]
            clean_sc = re.sub(r"\s+", " ", sc).strip()
            vid_info = v_list[(idx - 1) % len(v_list)] if v_list else None
            vid_tag = ""
            if vid_info:
                v_label = vid_info.get("name") or "वीडियो"
                meta_bits = [x for x in (vid_info.get("duration_label"), vid_info.get("resolution_label"), vid_info.get("size_label")) if x]
                v_sz = f" ({' • '.join(meta_bits)})" if meta_bits else ""
                vid_tag = f" | वीडियो एक्सेस: {v_label}{v_sz}"
            scene_lines.append(
                f"सीन {idx}\n"
                f"- दृश्य: {clean_sc}{vid_tag}\n"
                f"- पात्र व टाइमिंग: {speaker} — संवाद, पॉज़ और रिएक्शन।\n"
                f"- लोकेशन व एडिटिंग: {location} | {vibe['lighting']} | {vibe['pacing']} | {vibe['bgm']}"
            )

        vo_lines = " ".join(re.sub(r"\s+", " ", s).strip() for s in scenes)

        return (
            f"डायरेक्शन प्लान\n"
            f"- मूड: {vibe['mood']}\n"
            f"- लोकेशन: {location}\n"
            f"- एडिटिंग व साउंड: {vibe['pacing']} | {vibe['bgm']}\n\n"
            f"कैरेक्टर\n{char_block}\n\n"
            f"{chr(10).join(scene_lines)}\n\n"
            f"वॉयस-ओवर लाइन\n{vo_lines}"
        )

    def _format_media_tag(self, item):
        bits = [item["name"]]
        extra = [x for x in (item.get("duration_label"), item.get("resolution_label"), item.get("size_label")) if x]
        if extra:
            bits.append(" • ".join(extra))
        return " | ".join(bits)

    def ask_brain(self, prompt="", media_path="", media_name="", media_kind="", thumb_path="", attachments=None):
        try:
            self.last_output_path = ""
            p = str(prompt or "").strip()
            m_path = str(media_path or self._media.get("path", "") or "").strip()
            m_name = str(media_name or self._media.get("name", "") or "").strip()
            m_kind = str(media_kind or self._media.get("kind", "") or "").strip()
            atts = list(attachments) if isinstance(attachments, (list, tuple)) else list(self._media.get("attachments") or [])

            photos = []
            videos = []

            for a in atts[:16]:
                if isinstance(a, dict):
                    ap = str(a.get("path") or "").strip()
                    an = str(a.get("name") or "").strip()
                    ak = self._classify_kind(ap, an, a.get("kind", "")) or "photo"
                    sz_bytes = int(a.get("size_bytes", 0) or 0)
                    if sz_bytes <= 0 and ap and not ap.startswith("content://"):
                        try:
                            real_p = ap[7:] if ap.startswith("file://") else ap
                            if os.path.isfile(real_p):
                                sz_bytes = os.path.getsize(real_p)
                        except Exception:
                            sz_bytes = 0
                    sz_lbl = str(a.get("size_label") or "") or self._format_size(sz_bytes)
                    label = an or (ap.split("/")[-1].split("?")[0] if ap else ak)
                    item_rec = {
                        "name": label,
                        "path": ap,
                        "thumb_path": str(a.get("thumb_path") or "").strip(),
                        "duration_label": str(a.get("duration_label") or "").strip(),
                        "resolution_label": str(a.get("resolution_label") or "").strip(),
                        "frame_paths": list(a.get("frame_paths") or [])[:8],
                        "size_bytes": sz_bytes,
                        "size_label": sz_lbl,
                    }
                    if ak == "video":
                        videos.append(item_rec)
                    else:
                        photos.append(item_rec)

            if not photos and not videos and (m_path or m_name):
                fallback_nm = m_name or (m_path.split("/")[-1].split("?")[0] if m_path else "फ़ाइल")
                rk = self._classify_kind(m_path, fallback_nm, m_kind) or "photo"
                rec = {
                    "name": fallback_nm,
                    "path": m_path,
                    "thumb_path": str(thumb_path or self._media.get("thumb_path") or "").strip(),
                    "duration_label": "",
                    "resolution_label": "",
                    "frame_paths": [],
                    "size_bytes": 0,
                    "size_label": "",
                }
                if rk == "video":
                    videos.append(rec)
                else:
                    photos.append(rec)

            has_video = bool(videos)
            has_photo = bool(photos)

            if not p and not has_video and not has_photo:
                return "बोलो, क्या करना है?"

            if p and self._wants_full_plan(p):
                result = self._build_full_direction(p, video_items=videos)
            elif has_video and not has_photo and not p:
                v_desc = " / ".join(self._format_media_tag(v) for v in videos)
                result = f"वीडियो का पूरा एक्सेस मिल गया है ({v_desc})। बताओ आगे क्या एडिट या एनिमेशन करना है?"
            elif has_photo and not has_video and not p:
                p_desc = " / ".join(self._format_media_tag(ph) for ph in photos)
                result = f"फ़ोटो मिल गई है ({p_desc})। बताओ आगे क्या करना है?"
            elif has_video or has_photo:
                parts = []
                if has_video:
                    v_txt = " / ".join(self._format_media_tag(v) for v in videos)
                    parts.append(f"वीडियो एक्सेस: {v_txt}")
                if has_photo:
                    p_txt = " / ".join(self._format_media_tag(ph) for ph in photos)
                    parts.append(f"फ़ोटो: {p_txt}")
                m_txt = " | ".join(parts)
                if p:
                    result = f"{m_txt} — '{p}' मिल गया। बताओ आगे क्या करना है?"
                else:
                    result = f"{m_txt} मिल गया है। बताओ आगे क्या करना है?"
            else:
                low = p.lower()
                if low in {"hi", "hello", "hey", "hii", "हाय", "हैलो", "नमस्ते"}:
                    result = "बोलो, क्या काम करना है?"
                elif any(q in p for q in ["कैसे हो", "क्या हाल", "कैसा है", "क्या चल रहा"]):
                    result = "ठीक हूँ, बताओ आगे क्या करना है?"
                else:
                    result = f"'{p}' समझ आ गया। आगे क्या करना है?"

            try:
                self._notes.append({
                    "ts": int(time.time()),
                    "has_video": has_video,
                    "has_photo": has_photo,
                    "videos": [v["name"] for v in videos[:8]],
                    "photos": [ph["name"] for ph in photos[:8]],
                    "prompt_preview": p[:180],
                    "reply_preview": result[:400],
                })
                self.save_notes()
            except Exception:
                pass
            return result
        except Exception:
            return "इनपुट मिल गया है। आगे क्या करना है?"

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
            out_p = str(self.last_output_path or "").strip()
            p = str(media_path or "").strip()
            if out_p and p and os.path.abspath(p) == os.path.abspath(out_p) and not p.startswith("content://") and os.path.isfile(p):
                out_dir = os.path.join(self.app_dir, "exports")
                os.makedirs(out_dir, exist_ok=True)
                base = os.path.basename(p)
                dst = os.path.join(out_dir, f"{int(time.time())}_{base}")
                try:
                    with open(p, "rb") as rf, open(dst, "wb") as wf:
                        wf.write(rf.read())
                    return dst
                except Exception:
                    return p
        except Exception:
            pass
        return ""
