import json
import os
import re
import shutil
import subprocess
import time

try:
    from redx_brain import A1RedixBrain, VOICE_PROFILES
except Exception:
    A1RedixBrain = None
    VOICE_PROFILES = {
        "main_lead": {
            "label": "मेन लीड वॉइस (स्मूथ व दमदार)",
            "language_code": "hi-IN",
            "voice_name": "hi-IN-Wavenet-D",
            "speaking_rate": 1.0,
            "pitch": 0.0,
        },
        "hero_deep": {
            "label": "हीरो / गंभीर पुरुष आवाज़",
            "language_code": "hi-IN",
            "voice_name": "hi-IN-Wavenet-B",
            "speaking_rate": 0.95,
            "pitch": -2.0,
        },
        "friend_energetic": {
            "label": "दोस्त / तेज़ व फ़नी पुरुष आवाज़",
            "language_code": "hi-IN",
            "voice_name": "hi-IN-Standard-D",
            "speaking_rate": 1.07,
            "pitch": 1.2,
        },
        "girl_sweet": {
            "label": "लड़की / कोमल व भावुक आवाज़",
            "language_code": "hi-IN",
            "voice_name": "hi-IN-Wavenet-A",
            "speaking_rate": 0.98,
            "pitch": 1.8,
        },
        "girl_sharp": {
            "label": "लड़की / तीखी व आत्मविश्वासी आवाज़",
            "language_code": "hi-IN",
            "voice_name": "hi-IN-Standard-A",
            "speaking_rate": 1.04,
            "pitch": 2.6,
        },
        "narrator_calm": {
            "label": "कहानी / शांत नैरेटर आवाज़",
            "language_code": "hi-IN",
            "voice_name": "hi-IN-Wavenet-C",
            "speaking_rate": 0.94,
            "pitch": -0.8,
        },
    }


class RedxBridge:
    """
    A1 Redix का मज़बूत ब्रिज:
    - main.py (UI / फ़ोटो / मीडिया / डाउनलोड) और A1RedixBrain के बीच पूर्ण कनेक्शन
    - लंबी स्क्रिप्ट के लिए बैच ट्रैकिंग, प्रोग्रेस और रिज़्यूम (resume_last_job)
    - पात्र व मूड के अनुसार वॉइस प्रोफ़ाइल मैपिंग व फ़ोटो लॉक
    - ऑडियो मर्ज (ffmpeg / pydub यदि उपलब्ध हो) + पूर्ण स्टेट सेविंग
    """

    def __init__(
        self,
        brain=None,
        memory_path: str = "a1_redix_bridge_state.json",
        media_dir: str = "a1_redix_media",
        audio_dir: str = "a1_redix_audio",
    ):
        self.memory_path = str(memory_path or "a1_redix_bridge_state.json")
        self.media_dir = str(media_dir or "a1_redix_media")
        self.audio_dir = str(audio_dir or "a1_redix_audio")

        self.locked_photo = ""
        self.last_reply = ""
        self.last_audio_tracks = []
        self.merged_audio_path = ""
        self.last_output_path = ""
        self.is_paused = False
        self.voice_profiles = dict(VOICE_PROFILES)

        self.job_state = {
            "job_id": "",
            "script_text": "",
            "profile_key": "main_lead",
            "total_chunks": 0,
            "completed_chunks": [],
            "failed_chunks": [],
            "status": "idle",
            "merged_file": "",
            "updated_at": 0,
        }

        if brain is not None:
            self.brain = brain
        elif A1RedixBrain is not None:
            try:
                self.brain = A1RedixBrain(audio_dir=self.audio_dir)
            except TypeError:
                self.brain = A1RedixBrain()
        else:
            self.brain = None

        self._load_state()
        if self.brain is not None and getattr(self.brain, "locked_photo", ""):
            self.locked_photo = self.brain.locked_photo

    def set_app_foreground(self, fg: bool):
        self.is_paused = not bool(fg)

    def save_notes(self):
        self._save_state()

    def clear_media(self):
        pass

    def set_media(self, path="", name="", kind="", thumb_path="", attachments=None):
        if kind == "photo" and path:
            self.lock_photo(path)

    def has_saveable_media(self, media_path="", media_kind=""):
        return bool(media_path and os.path.isfile(media_path) and os.path.getsize(media_path) > 0)

    def download_media_or_script(self, text="", media_path="", media_kind=""):
        if media_path and os.path.isfile(media_path):
            os.makedirs(self.media_dir, exist_ok=True)
            dst = os.path.join(self.media_dir, os.path.basename(media_path))
            shutil.copy2(media_path, dst)
            return dst
        return ""

    def _load_state(self):
        try:
            if self.memory_path and os.path.exists(self.memory_path):
                with open(self.memory_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self.locked_photo = str(data.get("locked_photo") or "")
                    self.last_reply = str(data.get("last_reply") or "")
                    self.last_audio_tracks = list(data.get("last_audio_tracks") or [])
                    self.merged_audio_path = str(data.get("merged_audio_path") or "")
                    js = data.get("job_state")
                    if isinstance(js, dict):
                        self.job_state.update(js)
        except Exception:
            pass

    def _save_state(self):
        try:
            if not self.memory_path:
                return
            parent = os.path.dirname(os.path.abspath(self.memory_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            self.job_state["updated_at"] = int(time.time())
            with open(self.memory_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "locked_photo": self.locked_photo,
                        "last_reply": self.last_reply,
                        "last_audio_tracks": self.last_audio_tracks,
                        "merged_audio_path": self.merged_audio_path,
                        "job_state": self.job_state,
                        "updated_at": int(time.time()),
                    },
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
        except Exception:
            pass

    def lock_photo(self, photo_path: str) -> str:
        src = str(photo_path or "").strip()
        if not src:
            return self.locked_photo

        dst = src
        try:
            if os.path.isfile(src):
                os.makedirs(self.media_dir, exist_ok=True)
                ext = os.path.splitext(src)[1] or ".jpg"
                target = os.path.join(self.media_dir, f"locked_character{ext}")
                with open(src, "rb") as rf, open(target, "wb") as wf:
                    wf.write(rf.read())
                dst = target
        except Exception:
            dst = src

        self.locked_photo = dst
        if self.brain is not None and hasattr(self.brain, "lock_photo"):
            try:
                self.brain.lock_photo(dst)
            except Exception:
                pass
        self._save_state()
        return dst

    def set_voice_profile(self, voice_key: str, char_index: int = 0) -> bool:
        if voice_key not in self.voice_profiles:
            return False
        if self.brain is not None and hasattr(self.brain, "set_voice_profile"):
            try:
                self.brain.set_voice_profile(voice_key, char_index=char_index)
                if char_index == 0:
                    self.job_state["profile_key"] = voice_key
                self._save_state()
                return True
            except Exception:
                return False
        return False

    def _split_script_chunks(self, text: str, max_chars: int = 750) -> list:
        clean = str(text or "").strip()
        if not clean:
            return []
        if self.brain is not None and hasattr(self.brain, "tts") and hasattr(self.brain.tts, "split_unlimited"):
            try:
                parts = self.brain.tts.split_unlimited(clean, max_chars=max_chars)
                if parts:
                    return parts
            except Exception:
                pass

        raw_parts = [p.strip() for p in re.split(r"(?<=[।.!?;\n])\s*", clean) if p.strip()]
        if not raw_parts:
            return [clean]
        chunks = []
        cur = ""
        for p in raw_parts:
            if len(p) > max_chars:
                if cur:
                    chunks.append(cur.strip())
                    cur = ""
                for i in range(0, len(p), max_chars):
                    seg = p[i : i + max_chars].strip()
                    if seg:
                        chunks.append(seg)
                continue
            if not cur:
                cur = p
            elif len(cur) + 1 + len(p) <= max_chars:
                cur = f"{cur} {p}"
            else:
                chunks.append(cur.strip())
                cur = p
        if cur.strip():
            chunks.append(cur.strip())
        return chunks

    def _detect_speaker_profile(self, line: str, fallback_profile: str) -> str:
        low = str(line or "").lower()
        if any(k in low for k in ("लड़की", "लडकी", "girl", "woman", "महिला", "बहन", "माँ", "मां", "दीदी")):
            if any(w in low for w in ("गुस्सा", "चिल्ला", "तेज़", "खबरदार", "sharp")) and "girl_sharp" in self.voice_profiles:
                return "girl_sharp"
            if "girl_sweet" in self.voice_profiles:
                return "girl_sweet"
        if any(k in low for k in ("हीरो", "विलेन", "गंभीर", "hero", "boss", "बॉस")):
            if "hero_deep" in self.voice_profiles:
                return "hero_deep"
        if any(k in low for k in ("दोस्त", "कॉमेडी", "फ़नी", "फनी", "funny", "मज़ाक", "मजाक")):
            if "friend_energetic" in self.voice_profiles:
                return "friend_energetic"
        if any(k in low for k in ("सीन", "scene", "कहानी", "रास्ते", "सड़क")):
            if "narrator_calm" in self.voice_profiles:
                return "narrator_calm"
        return fallback_profile

    def _merge_audio_files(self, valid_files: list, out_filename: str = "a1_redix_full_voice.mp3") -> str:
        existing = [p for p in valid_files if p and os.path.isfile(p) and os.path.getsize(p) > 0]
        if not existing:
            return ""
        os.makedirs(self.audio_dir, exist_ok=True)
        out_path = os.path.join(self.audio_dir, out_filename)

        try:
            from pydub import AudioSegment  # type: ignore

            combined = AudioSegment.empty()
            for fpath in existing:
                combined += AudioSegment.from_file(fpath)
            combined.export(out_path, format="mp3")
            if os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
                return out_path
        except Exception:
            pass

        ffmpeg_bin = shutil.which("ffmpeg")
        if ffmpeg_bin:
            list_file = os.path.join(self.audio_dir, "concat_list.txt")
            try:
                with open(list_file, "w", encoding="utf-8") as lf:
                    for fpath in existing:
                        abs_p = os.path.abspath(fpath).replace("'", "'\\''")
                        lf.write(f"file '{abs_p}'\n")
                proc = subprocess.run(
                    [
                        ffmpeg_bin, "-y", "-f", "concat", "-safe", "0", "-i", list_file,
                        "-c:a", "libmp3lame", "-q:a", "3", out_path,
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=180,
                )
                if proc.returncode == 0 and os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
                    return out_path
            except Exception:
                pass

        return ""

    def process_long_script_job(
        self,
        script_text: str,
        profile_key: str = "",
        resume_only_pending: bool = False,
        job_id: str = "",
    ) -> dict:
        text = str(script_text or "").strip()
        if not text:
            return {"ok": False, "error": "स्क्रिप्ट खाली है", "tracks": []}

        default_prof = (
            profile_key
            or str(self.job_state.get("profile_key") or "")
            or (
                getattr(self.brain.tts, "default_profile", "main_lead")
                if self.brain is not None and getattr(self.brain, "tts", None)
                else "main_lead"
            )
        )
        if default_prof not in self.voice_profiles:
            default_prof = "main_lead"

        chunks = self._split_script_chunks(text, max_chars=750)
        os.makedirs(self.audio_dir, exist_ok=True)

        if not resume_only_pending or self.job_state.get("script_text") != text:
            jid = job_id or f"job_{int(time.time())}"
            self.job_state = {
                "job_id": jid,
                "script_text": text,
                "profile_key": default_prof,
                "total_chunks": len(chunks),
                "completed_chunks": [],
                "failed_chunks": [],
                "status": "running",
                "merged_file": "",
                "updated_at": int(time.time()),
            }
            existing_tracks = []
        else:
            jid = str(self.job_state.get("job_id") or f"job_{int(time.time())}")
            self.job_state["profile_key"] = default_prof
            self.job_state["total_chunks"] = len(chunks)
            self.job_state["status"] = "running"
            existing_tracks = list(self.last_audio_tracks or [])

        done_set = set(int(x) for x in (self.job_state.get("completed_chunks") or []))
        failed_now = []
        track_map = {int(t.get("part")): t for t in existing_tracks if isinstance(t, dict) and t.get("part")}

        for idx, chunk in enumerate(chunks, start=1):
            out_file = os.path.join(self.audio_dir, f"{jid}_part_{idx:04d}.mp3")
            if resume_only_pending and idx in done_set and os.path.isfile(out_file) and os.path.getsize(out_file) > 0:
                if idx not in track_map:
                    track_map[idx] = {
                        "part": idx,
                        "profile": default_prof,
                        "text": chunk,
                        "ok": True,
                        "engine": "resumed_cache",
                        "file_path": out_file,
                        "error": "",
                    }
                continue

            sp_profile = self._detect_speaker_profile(chunk, default_prof)
            ok = False
            engine = ""
            err_msg = ""

            if self.brain is not None and getattr(self.brain, "tts", None):
                try:
                    tts_obj = self.brain.tts
                    prof_cfg = (
                        tts_obj.get_profile(sp_profile)
                        if hasattr(tts_obj, "get_profile")
                        else self.voice_profiles[sp_profile]
                    )
                    if hasattr(tts_obj, "_call_cloud_tts"):
                        r1 = tts_obj._call_cloud_tts(chunk, out_file, prof_cfg)
                        if r1.get("ok"):
                            ok = True
                            engine = str(r1.get("engine") or "google_cloud_tts")
                        else:
                            err_msg = str(r1.get("error") or "")
                    if not ok and hasattr(tts_obj, "_call_gtts"):
                        r2 = tts_obj._call_gtts(chunk, out_file, prof_cfg.get("language_code", "hi-IN"))
                        if r2.get("ok"):
                            ok = True
                            engine = str(r2.get("engine") or "gtts")
                        else:
                            err_msg = f"{err_msg} | {r2.get('error') or ''}".strip(" |")
                except Exception as exc:
                    err_msg = str(exc)
            else:
                err_msg = "TTS इंजन उपलब्ध नहीं है"

            if ok and os.path.isfile(out_file) and os.path.getsize(out_file) > 0:
                done_set.add(idx)
            else:
                failed_now.append(idx)

            track_map[idx] = {
                "part": idx,
                "profile": sp_profile,
                "text": chunk,
                "ok": ok,
                "engine": engine,
                "file_path": out_file,
                "error": err_msg,
            }

            self.job_state["completed_chunks"] = sorted(done_set)
            self.job_state["failed_chunks"] = failed_now
            self._save_state()

        ordered_tracks = [track_map[k] for k in sorted(track_map.keys())]
        self.last_audio_tracks = ordered_tracks

        valid_paths = [t["file_path"] for t in ordered_tracks if t.get("ok") and t.get("file_path")]
        merged_path = self._merge_audio_files(valid_paths, out_filename=f"{jid}_merged.mp3")
        if merged_path:
            self.merged_audio_path = merged_path
            self.job_state["merged_file"] = merged_path

        self.job_state["failed_chunks"] = failed_now
        self.job_state["completed_chunks"] = sorted(done_set)
        self.job_state["status"] = "completed" if len(done_set) == len(chunks) and len(chunks) > 0 else "partial"
        self._save_state()

        return {
            "ok": len(done_set) == len(chunks) and len(chunks) > 0,
            "job_id": jid,
            "status": self.job_state["status"],
            "total_chunks": len(chunks),
            "completed_count": len(done_set),
            "failed_chunks": failed_now,
            "merged_file": merged_path,
            "tracks": ordered_tracks,
        }

    def resume_last_job(self) -> dict:
        prev_script = str(self.job_state.get("script_text") or "").strip()
        if not prev_script:
            return {"ok": False, "error": "रिज़्यूम करने के लिए कोई पिछला स्क्रिप्ट जॉब नहीं मिला", "tracks": []}
        return self.process_long_script_job(
            script_text=prev_script,
            profile_key=str(self.job_state.get("profile_key") or "main_lead"),
            resume_only_pending=True,
            job_id=str(self.job_state.get("job_id") or ""),
        )

    def ask(self, text: str) -> str:
        raw = str(text or "").strip()
        if not raw:
            return "बोलो ओम, क्या कहना या बनाना है?"

        low = raw.lower()
        if low in ("resume", "रिज़्यूम", "आगे बढ़ाओ", "जहाँ रुका था वहीं से शुरू करो"):
            res = self.resume_last_job()
            msg = (
                f"रिज़्यूम स्टेटस ({res.get('status')}): "
                f"{res.get('completed_count', 0)}/{res.get('total_chunks', 0)} हिस्से पूरे हुए।"
            )
            if res.get("merged_file"):
                msg += f" मर्ज ऑडियो: {res['merged_file']}"
            self.last_reply = msg
            self._save_state()
            return msg

        if self.brain is not None and hasattr(self.brain, "reply"):
            try:
                reply_text = str(self.brain.reply(raw) or "").strip()
                self.last_reply = reply_text
                self._save_state()
                return reply_text
            except Exception as exc:
                err_msg = f"दिमाग प्रोसेस करते समय अटक आई: {exc}"
                self.last_reply = err_msg
                self._save_state()
                return err_msg

        if low in ("hi", "hii", "hiii", "hello", "hey", "namaste", "नमस्ते", "हाय", "हेलो"):
            ans = "हाय ओम! बताओ, क्या बात करनी है?"
        elif "?" in raw or any(w in low for w in ("क्या", "कैसे", "क्यों", "कब")):
            ans = f"'{raw}' का सीधा जवाब यही है कि पहले मुख्य बात तय करो और तुरंत अगला कदम उठाओ। बताओ किस हिस्से पर आगे बढ़ना है?"
        else:
            ans = f"'{raw}' नोट कर लिया है ओम—बताओ आगे क्या करना है?"
        self.last_reply = ans
        self._save_state()
        return ans

    def get_status(self) -> dict:
        return {
            "locked_photo": self.locked_photo,
            "merged_audio_path": self.merged_audio_path,
            "has_brain": self.brain is not None,
            "voice_profiles": list(self.voice_profiles.keys()),
            "job_state": self.job_state,
            "last_audio_count": len(self.last_audio_tracks),
        }
