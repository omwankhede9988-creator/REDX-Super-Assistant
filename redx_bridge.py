import hashlib
import json
import os
import re
import shutil
import ssl
import time
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, List

try:
    import certifi
except Exception:
    certifi = None

try:
    from redx_brain import A1RedixBrain, VOICE_PROFILES, _extract_explicit_speaker_name
except Exception:
    A1RedixBrain = None
    VOICE_PROFILES = {
        "main_lead": {"label": "लीड वॉइस"},
        "hero_deep": {"label": "गंभीर आवाज़"},
        "friend_energetic": {"label": "तेज़ व फ़नी आवाज़"},
        "girl_sweet": {"label": "कोमल व भावुक आवाज़"},
        "girl_sharp": {"label": "तीखी व बेबाक आवाज़"},
        "elder_male": {"label": "बूढ़ा पुरुष आवाज़"},
        "elder_female": {"label": "बूढ़ी महिला आवाज़"},
        "narrator_calm": {"label": "शांत नैरेटर आवाज़"},
    }

    def _extract_explicit_speaker_name(line_text: str) -> str:
        ln = str(line_text or "").strip()
        m = re.match(r"^([^\s:\-–—]{1,20}(?:\s+[^\s:\-–—]{1,20}){0,2})\s*[:\-–—]\s*(.+)$", ln)
        if not m:
            return ""
        cand = m.group(1).strip()
        if cand.lower() in ("सीन", "scene", "दृश्य", "पार्ट", "part", "संवाद", "dialogue"):
            return ""
        return cand


MAX_BRIDGE_SCRIPT_CHARS = 32000
MIN_VALID_VIDEO_BYTES = 50000

TEXT_FIXES: Dict[str, str] = {
    "दलि के अंदर": "दिल के अंदर",
    "साँसे ज़दि": "साँसें ज़िंदा",
    "दन थक जाता": "दिन थक जाता",
    "जस इंसान": "जिस इंसान",
    "बना लय था": "बना लिया था",
    "बल तो": "बिल तो",
}

LEAD_ALIASES = {
    "redx", "redex", "redix", "redux",
    "a1 redx", "a1 radix", "a1 killu", "a1killu",
    "रेडिक्स", "रेडक्स",
}


def _clean_script_text(raw: str) -> str:
    txt = str(raw or "").replace("\r\n", "\n").replace("\r", "\n")
    txt = re.sub(r"\[[^\]]*(?:NATURAL_AI|NATURAL_VOICE)[^\]]*\]", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\([^\)]*(?:NATURAL_AI|NATURAL_VOICE)[^\)]*\)", "", txt, flags=re.IGNORECASE)
    for bad, good in TEXT_FIXES.items():
        txt = txt.replace(bad, good)
    return txt.strip()[:MAX_BRIDGE_SCRIPT_CHARS]


def _is_lead_speaker(speaker: str) -> bool:
    cleaned = re.sub(r"\s+", " ", str(speaker or "").strip().lower())
    if not cleaned:
        return True
    if cleaned in LEAD_ALIASES:
        return True
    return any(
        tok in cleaned
        for tok in ("redx", "redex", "redix", "redux", "a1 killu", "a1killu", "रेडिक्स", "रेडक्स")
    )


def _is_valid_mp4(path: str, min_bytes: int = MIN_VALID_VIDEO_BYTES) -> bool:
    try:
        p = str(path or "").strip()
        if not p or not os.path.isfile(p):
            return False
        sz = os.path.getsize(p)
        if sz < min_bytes:
            return False
        with open(p, "rb") as f:
            head = f.read(32)
        return b"ftyp" in head
    except Exception:
        return False


def _detect_scene_meta(text: str) -> Dict[str, str]:
    low = str(text or "").lower()
    if any(k in low for k in ("बचपन", "छोटा था", "फ्लैशबैक", "flashback", "childhood")):
        loc, outfit, sfx = "flashback_childhood", "childhood_core", "footsteps_corridor"
    elif any(k in low for k in ("स्कूल", "क्लास", "school", "classroom")):
        loc, outfit, sfx = "school", "school_uniform", "footsteps_corridor"
    elif any(k in low for k in ("खेत", "गाँव", "गांव", "farm", "field")):
        loc, outfit, sfx = "farm", "farm_wear", "footsteps_soil_leaves"
    elif any(k in low for k in ("बाज़ार", "बाजार", "market", "दुकान")):
        loc, outfit, sfx = "market", "market_wear", "crowd_ambience_light"
    elif any(k in low for k in ("सड़क", "रोड", "घूमने", "street")):
        loc, outfit, sfx = "street", "street_wear", "footsteps_asphalt"
    else:
        loc, outfit, sfx = "room", "room_core", "footsteps_room"

    if "!" in low or any(k in low for k in ("चिल्ला", "चीख", "shout", "खबरदार")):
        mood, cam, hair = "shout", "punch_zoom_shake", "wild_wind"
    elif any(k in low for k in ("रोस्ट", "roast", "ताने", "धज्जियां")):
        mood, cam, hair = "roast", "punch_zoom_shake", "wild_wind"
    elif any(k in low for k in ("हंस", "हँस", "मज़ाक", "मजाक", "कॉमेडी", "funny", "पंच")):
        mood, cam, hair = "funny", "handheld_drift", "breezy_bounce"
    elif any(k in low for k in ("दर्द", "दुख", "रोना", "आंसू", "टूटा", "sad", "emotional")):
        mood, cam, hair = "emotional", "slow_push_in", "soft_breeze"
    elif any(k in low for k in ("सीरियस", "गंभीर", "serious", "फैसला")):
        mood, cam, hair = "serious", "locked_cinematic", "soft_breeze"
    else:
        mood, cam, hair = "calm", "handheld_drift", "soft_breeze"

    return {
        "location": loc,
        "outfit": outfit,
        "sfx": sfx,
        "mood": mood,
        "camera_move": cam,
        "hair_motion": hair,
    }


def _build_ssl_contexts() -> List[Any]:
    contexts: List[Any] = []
    if certifi is not None:
        try:
            ca = certifi.where()
            if ca and os.path.isfile(ca):
                contexts.append(ssl.create_default_context(cafile=ca))
        except Exception:
            pass
    try:
        contexts.append(ssl.create_default_context())
    except Exception:
        pass
    try:
        contexts.append(ssl._create_unverified_context())
    except Exception:
        pass
    return contexts


def _urlopen_with_ssl_fallback(req: urllib.request.Request, timeout: int = 60):
    last_exc = None
    for ctx in _build_ssl_contexts():
        try:
            return urllib.request.urlopen(req, timeout=timeout, context=ctx)
        except Exception as exc:
            last_exc = exc
            msg = str(exc).lower()
            if "certificate_verify_failed" in msg or "unable to get local issuer certificate" in msg or "ssl" in msg:
                continue
            raise
    if last_exc is not None:
        raise last_exc
    raise RuntimeError("SSL connection failed")


class RedxBridge:
    def __init__(
        self,
        brain=None,
        memory_path: str = "a1_redix_bridge_state.json",
        media_dir: str = "a1_redix_media",
        audio_dir: str = "a1_redix_audio",
        repo_slug: str = "omwankhede9988-creator/REDX-Super-Assistant",
    ):
        self.memory_path = str(memory_path or "a1_redix_bridge_state.json")
        self.media_dir = str(media_dir or "a1_redix_media")
        self.audio_dir = str(audio_dir or "a1_redix_audio")
        self.repo_slug = str(repo_slug or "omwankhede9988-creator/REDX-Super-Assistant").strip()

        self.github_token = ""
        self.locked_photo = ""
        self.last_reply = ""
        self.last_output_path = ""
        self.last_gallery_path = ""
        self.last_error = ""
        self.is_paused = False
        self.voice_profiles = dict(VOICE_PROFILES)
        self.voice_refs: Dict[str, str] = {}
        self.voice_lock_config: Dict[str, Any] = self._load_voices_config()

        self.job_state: Dict[str, Any] = {
            "job_id": "",
            "run_id": "",
            "script_text": "",
            "script_hash": "",
            "profile_key": "main_lead",
            "total_parts": 0,
            "completed_parts": [],
            "part_outputs": {},
            "explicit_names": [],
            "scene_plans": [],
            "stitch_ready": False,
            "mp4_ready": False,
            "progress_percent": 0,
            "status_message": "तैयार",
            "stage": "idle",
            "status": "idle",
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
        if self.brain is not None:
            if getattr(self.brain, "locked_photo", ""):
                self.locked_photo = self.brain.locked_photo
            b_out = str(getattr(self.brain, "last_output_path", "") or "")
            if _is_valid_mp4(b_out):
                self.last_output_path = b_out
            b_refs = getattr(self.brain, "voice_refs", None)
            if isinstance(b_refs, dict):
                self.voice_refs.update(b_refs)

    def _get_github_token(self) -> str:
        candidates = [
            self.github_token,
            getattr(self.brain, "github_token", ""),
            os.environ.get("REDX_GITHUB_TOKEN", ""),
            os.environ.get("GH_TOKEN", ""),
            os.environ.get("GITHUB_TOKEN", ""),
        ]
        try:
            base_dir = os.path.dirname(os.path.abspath(self.memory_path)) if self.memory_path else "."
            for p in (
                os.path.join(base_dir, "redx_runtime_secrets.json"),
                "redx_runtime_secrets.json",
            ):
                if os.path.isfile(p):
                    with open(p, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if isinstance(data, dict):
                        for key in ("github_token", "GH_TOKEN", "token"):
                            if data.get(key):
                                candidates.append(str(data[key]))
                    break
        except Exception:
            pass

        for cand in candidates:
            val = str(cand or "").strip()
            if val:
                return val
        return ""

    def dispatch_github_animation(
        self,
        script_text: str = "",
        voice_mode: str = "main_lead",
        workflow_file: str = "build.yml",
        part_minutes: int = 1,
        skip_apk: str = "true",
    ) -> Dict[str, Any]:
        clean = _clean_script_text(script_text).strip()
        if len(clean) < 3:
            self.last_error = "कम से कम 3 अक्षर की स्क्रिप्ट डालें।"
            self.job_state["status_message"] = self.last_error
            self._save_state()
            return {"ok": False, "error": self.last_error}

        token = self._get_github_token()
        if not token:
            self.last_error = "GitHub Token सेट नहीं है (Menu से डालें)"
            return {"ok": False, "error": self.last_error}

        url = f"https://api.github.com/repos/{self.repo_slug}/actions/workflows/{workflow_file}/dispatches"
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "REDX-Studio/1.0",
        }

        last_err = ""
        for branch in ("main", "master"):
            payload = {
                "ref": branch,
                "inputs": {
                    "part_minutes": str(int(part_minutes or 1)),
                    "clean_cache": "false",
                    "script_text": clean[:3900],
                    "skip_apk": str(skip_apk or "true"),
                },
            }
            try:
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                    headers=headers,
                    method="POST",
                )
                with _urlopen_with_ssl_fallback(req, timeout=25) as resp:
                    code = int(getattr(resp, "status", 204) or 204)
                self.last_error = ""
                self.job_state["stage"] = "dispatched"
                self.job_state["status"] = "building"
                self.job_state["status_message"] = f"GitHub रेंडर शुरू ({branch})..."
                self._save_state()
                return {"ok": True, "code": code, "branch": branch, "message": f"workflow_dispatch OK ({code})"}
            except urllib.error.HTTPError as exc:
                body = ""
                try:
                    body = exc.read().decode("utf-8", errors="replace")[:200]
                except Exception:
                    pass
                last_err = f"GitHub dispatch HTTP {exc.code} ({branch}): {body or exc.reason}"
                if exc.code in (401, 403):
                    break
            except Exception as exc:
                last_err = f"GitHub dispatch error ({branch}): {exc}"

        self.last_error = last_err or "Dispatch failed"
        return {"ok": False, "error": self.last_error}

    def _load_voices_config(self) -> Dict[str, Any]:
        default_cfg = {
            "lead_character": {
                "name": "REDX",
                "voice_mode": "user_clone",
                "samples": {
                    "calm": "assets/voices/base_calm.m4a",
                    "fast_funny": "assets/voices/lead_fast_funny.m4a",
                    "laugh": "assets/voices/laugh_short.m4a",
                    "serious_rough": "assets/voices/serious_rough.m4a",
                },
            },
            "supporting_characters": {
                "voice_mode": "natural_non_robotic_ai",
                "avoid_robotic_tts": True,
                "allow_per_character_profiles": True,
            },
        }
        for root in (".", os.path.dirname(self.memory_path) or ".", "/sdcard/REDX"):
            cand = os.path.join(root, "assets", "voices", "voices.json")
            if os.path.isfile(cand):
                try:
                    with open(cand, "r", encoding="utf-8") as f:
                        loaded = json.load(f)
                    if isinstance(loaded, dict):
                        default_cfg.update(loaded)
                        return default_cfg
                except Exception:
                    pass
        return default_cfg

    def set_app_foreground(self, fg: bool):
        self.is_paused = not bool(fg)

    def save_notes(self):
        self._save_state()

    def clear_media(self):
        self.locked_photo = ""
        self.last_output_path = ""
        self.last_gallery_path = ""
        self._save_state()

    def set_media(self, path="", name="", kind="", thumb_path="", attachments=None):
        if kind == "photo" and path:
            self.lock_photo(path)

    def has_saveable_media(self, media_path="", media_kind=""):
        cand = media_path or self.last_output_path
        return _is_valid_mp4(cand)

    def _copy_to_gallery(self, src: str) -> str:
        if not _is_valid_mp4(src):
            return ""
        raw_name = os.path.basename(src) or f"REDX_{int(time.time())}.mp4"
        safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", raw_name)
        if not safe_name.lower().endswith(".mp4"):
            safe_name = f"{safe_name}.mp4"
        gallery_dirs = [
            "/storage/emulated/0/Movies/REDX",
            "/sdcard/Movies/REDX",
            "/storage/emulated/0/Download/REDX",
            "/sdcard/Download/REDX",
        ]
        for gdir in gallery_dirs:
            try:
                os.makedirs(gdir, exist_ok=True)
                dst = os.path.join(gdir, safe_name)
                if os.path.abspath(src) != os.path.abspath(dst):
                    shutil.copy2(src, dst)
                if _is_valid_mp4(dst):
                    self.last_gallery_path = dst
                    return dst
            except Exception:
                continue
        return ""

    def download_media_or_script(self, text="", media_path="", media_kind=""):
        src = media_path or self.last_output_path
        if _is_valid_mp4(src):
            try:
                os.makedirs(self.media_dir, exist_ok=True)
                raw_name = os.path.basename(src) or f"redx_output_{int(time.time())}.mp4"
                safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", raw_name)
                if not safe_name.lower().endswith(".mp4"):
                    safe_name = f"{safe_name}.mp4"
                dst = os.path.join(self.media_dir, safe_name)
                if os.path.abspath(src) != os.path.abspath(dst):
                    shutil.copy2(src, dst)
                if _is_valid_mp4(dst):
                    self.last_output_path = dst
                    self.last_error = ""
                    gallery_dst = self._copy_to_gallery(dst)
                    self._save_state()
                    return gallery_dst or dst
            except Exception as exc:
                self.last_error = str(exc)
                return ""
        return ""

    def fetch_release_progress(self, tag: str = "redx-latest") -> Dict[str, Any]:
        url = f"https://github.com/{self.repo_slug}/releases/download/{tag}/progress.json"
        headers = {"User-Agent": "REDX-Studio/1.0"}
        token = self._get_github_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            req = urllib.request.Request(url, headers=headers)
            with _urlopen_with_ssl_fallback(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw) if raw else {}
            if isinstance(data, dict):
                pct = int(data.get("percent") or 0)
                run_id = str(data.get("run_id") or "")
                stage = str(data.get("stage") or "building")
                msg = str(data.get("message") or "")
                mp4_ready = bool(data.get("mp4_ready", False))
                self.job_state["run_id"] = run_id
                self.job_state["stage"] = stage
                self.job_state["mp4_ready"] = mp4_ready
                if not mp4_ready and pct >= 100:
                    pct = 85
                self.job_state["progress_percent"] = max(0, min(100, pct))
                if msg:
                    self.job_state["status_message"] = msg
                if mp4_ready and pct >= 100:
                    self.job_state["status"] = "ready_to_download"
                else:
                    self.job_state["status"] = "building"
                self._save_state()
                return data
        except Exception:
            pass
        return dict(self.job_state)

    def _stream_download(
        self,
        url: str,
        dst: str,
        headers: Dict[str, str],
        on_progress: Callable[[int, str], None] = None,
    ) -> str:
        tmp = f"{dst}.part"
        req = urllib.request.Request(url, headers=headers)
        with _urlopen_with_ssl_fallback(req, timeout=120) as resp:
            total_hdr = resp.headers.get("Content-Length") or "0"
            total = int(total_hdr) if total_hdr.isdigit() else 0
            downloaded = 0
            last_pct = -1
            with open(tmp, "wb") as out:
                while True:
                    chunk = resp.read(131072)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    pct = int((downloaded / total) * 100) if total > 0 else min(95, 10 + (downloaded // 131072))
                    pct = max(1, min(99, pct))
                    if pct != last_pct:
                        last_pct = pct
                        self.job_state["progress_percent"] = pct
                        self.job_state["status_message"] = f"वीडियो डाउनलोड हो रहा है... {pct}%"
                        if callable(on_progress):
                            try:
                                on_progress(pct, self.job_state["status_message"])
                            except Exception:
                                pass
        if _is_valid_mp4(tmp):
            os.replace(tmp, dst)
            return dst
        try:
            if os.path.isfile(tmp):
                os.remove(tmp)
        except Exception:
            pass
        return ""

    def _resolve_release_asset_api_url(self, tag: str, asset_name: str, token: str) -> str:
        api_url = f"https://api.github.com/repos/{self.repo_slug}/releases/tags/{tag}"
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "REDX-Studio/1.0",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(api_url, headers=headers)
        with _urlopen_with_ssl_fallback(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw) if raw else {}
        assets = data.get("assets") or []
        for a in assets:
            if isinstance(a, dict) and str(a.get("name") or "") == asset_name:
                return str(a.get("browser_download_url") or a.get("url") or "").strip()
        return ""

    def download_latest_release_video(
        self,
        tag: str = "redx-latest",
        asset_name: str = "redx_final.mp4",
        on_progress: Callable[[int, str], None] = None,
    ) -> str:
        prog = self.fetch_release_progress(tag=tag)
        direct_url = f"https://github.com/{self.repo_slug}/releases/download/{tag}/{asset_name}"
        try:
            os.makedirs(self.media_dir, exist_ok=True)
            dst = os.path.join(self.media_dir, asset_name)
            headers = {"User-Agent": "REDX-Studio/1.0"}
            token = self._get_github_token()
            if token:
                headers["Authorization"] = f"Bearer {token}"

            saved = ""
            try:
                saved = self._stream_download(direct_url, dst, headers, on_progress=on_progress)
            except Exception as direct_exc:
                if not bool(prog.get("mp4_ready", False)):
                    return ""
                api_asset_url = self._resolve_release_asset_api_url(tag, asset_name, token)
                if not api_asset_url:
                    raise direct_exc
                api_headers = {"User-Agent": "REDX-Studio/1.0"}
                if "/assets/" in api_asset_url:
                    api_headers["Accept"] = "application/octet-stream"
                    if token:
                        api_headers["Authorization"] = f"Bearer {token}"
                saved = self._stream_download(api_asset_url, dst, api_headers, on_progress=on_progress)

            if _is_valid_mp4(saved):
                self.last_output_path = saved
                self.last_error = ""
                gallery_dst = self._copy_to_gallery(saved)
                if self.brain is not None:
                    try:
                        self.brain.last_output_path = saved
                    except Exception:
                        pass
                self.job_state["progress_percent"] = 100
                self.job_state["mp4_ready"] = True
                self.job_state["status_message"] = (
                    "गैलरी में सेव हो गया (100%)" if gallery_dst else "वीडियो डाउनलोड पूरा (100%)"
                )
                self.job_state["status"] = "completed"
                self._save_state()
                if callable(on_progress):
                    try:
                        on_progress(100, self.job_state["status_message"])
                    except Exception:
                        pass
                return gallery_dst or saved
        except Exception as exc:
            self.last_error = str(exc)
        return ""

    def bind_voice_reference(self, voice_key: str, audio_path: str) -> bool:
        if voice_key not in self.voice_profiles or not audio_path:
            return False
        self.voice_refs[voice_key] = str(audio_path)
        if self.brain is not None and hasattr(self.brain, "bind_voice_reference"):
            try:
                self.brain.bind_voice_reference(voice_key, audio_path)
            except Exception as exc:
                self.last_error = str(exc)
        self._save_state()
        return True

    def _load_state(self):
        try:
            if self.memory_path and os.path.exists(self.memory_path):
                with open(self.memory_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self.locked_photo = str(data.get("locked_photo") or "")
                    self.last_reply = str(data.get("last_reply") or "")
                    cand_out = str(data.get("last_output_path") or "")
                    self.last_output_path = cand_out if _is_valid_mp4(cand_out) else ""
                    cand_gal = str(data.get("last_gallery_path") or "")
                    self.last_gallery_path = cand_gal if _is_valid_mp4(cand_gal) else ""
                    self.voice_refs = dict(data.get("voice_refs") or {})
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
            tmp_path = f"{self.memory_path}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "locked_photo": self.locked_photo,
                        "last_reply": self.last_reply,
                        "last_output_path": self.last_output_path if _is_valid_mp4(self.last_output_path) else "",
                        "last_gallery_path": self.last_gallery_path if _is_valid_mp4(self.last_gallery_path) else "",
                        "voice_refs": self.voice_refs,
                        "job_state": self.job_state,
                        "updated_at": int(time.time()),
                    },
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
            os.replace(tmp_path, self.memory_path)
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
                shutil.copy2(src, target)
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
        self.job_state["profile_key"] = voice_key
        self._save_state()
        return True

    def _split_script_parts(self, text: str, max_chars: int = 1200) -> list:
        clean = _clean_script_text(text)
        if not clean:
            return []
        lines = [ln.strip() for ln in clean.splitlines() if ln.strip()]
        if not lines:
            return [clean]
        parts = []
        cur = []
        cur_len = 0
        for ln in lines:
            if len(ln) > max_chars:
                if cur:
                    parts.append("\n".join(cur))
                    cur = []
                    cur_len = 0
                for i in range(0, len(ln), max_chars):
                    seg = ln[i : i + max_chars].strip()
                    if seg:
                        parts.append(seg)
                continue
            add_len = len(ln) + (1 if cur else 0)
            if cur and cur_len + add_len > max_chars:
                parts.append("\n".join(cur))
                cur = [ln]
                cur_len = len(ln)
            else:
                cur.append(ln)
                cur_len += add_len
        if cur:
            parts.append("\n".join(cur))
        return parts

    def _collect_explicit_names(self, text: str) -> list:
        found = []
        for ln in _clean_script_text(text).splitlines():
            nm = _extract_explicit_speaker_name(ln)
            if nm and nm not in found:
                found.append(nm)
        return found

    def _build_scene_plans(self, parts: List[str], default_prof: str) -> List[Dict[str, Any]]:
        plans = []
        lead_samples = (self.voice_lock_config.get("lead_character") or {}).get("samples") or {}
        for idx, chunk in enumerate(parts, start=1):
            lines = [ln.strip() for ln in chunk.splitlines() if ln.strip()]
            first_line = lines[0] if lines else chunk
            spk = _extract_explicit_speaker_name(first_line) or "REDX"
            is_lead = _is_lead_speaker(spk)
            meta = _detect_scene_meta(chunk)
            plans.append({
                "part": idx,
                "speaker": "REDX" if is_lead else spk,
                "voice_mode": "user_clone" if is_lead else "natural_non_robotic_ai",
                "voice_profile": "main_lead" if is_lead else default_prof,
                "reference_sample": lead_samples.get(meta["mood"], lead_samples.get("calm", "")) if is_lead else "",
                "max_simultaneous_speakers": 1,
                "overlap_allowed": False,
                **meta,
            })
        return plans

    def _process_single_part(self, part_num: int, total_parts: int, chunk: str, profile_key: str) -> str:
        if self.brain is not None:
            for method_name in ("process_part", "synthesize_part", "reply"):
                fn = getattr(self.brain, method_name, None)
                if callable(fn):
                    try:
                        if method_name == "reply":
                            return str(fn(f"[Part {part_num}/{total_parts} | {profile_key}] {chunk}") or "").strip()
                        res = fn(part_num, total_parts, chunk, profile_key)
                        return str(res or "").strip()
                    except TypeError:
                        try:
                            res = fn(chunk)
                            return str(res or "").strip()
                        except Exception:
                            pass
                    except Exception as exc:
                        return f"Part {part_num} त्रुटि: {exc}"
        return chunk[:240]

    def process_long_script_job(
        self,
        script_text: str,
        profile_key: str = "",
        resume_only_pending: bool = False,
        job_id: str = "",
        on_progress=None,
    ) -> dict:
        text = _clean_script_text(script_text)
        if not text:
            return {"ok": False, "error": "स्क्रिप्ट खाली है", "parts": []}

        script_hash = hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
        default_prof = profile_key or str(self.job_state.get("profile_key") or "main_lead")
        if default_prof not in self.voice_profiles:
            default_prof = "main_lead"

        parts = self._split_script_parts(text, max_chars=1200)
        scene_plans = self._build_scene_plans(parts, default_prof)
        explicit_names = self._collect_explicit_names(text)

        if not resume_only_pending or self.job_state.get("script_text") != text:
            jid = job_id or f"job_{int(time.time())}"
            done_set = set()
            part_outputs = {}
        else:
            jid = str(self.job_state.get("job_id") or f"job_{int(time.time())}")
            done_set = set(int(x) for x in (self.job_state.get("completed_parts") or []))
            part_outputs = dict(self.job_state.get("part_outputs") or {})

        self.job_state = {
            "job_id": jid,
            "run_id": str(self.job_state.get("run_id") or ""),
            "script_text": text,
            "script_hash": script_hash,
            "profile_key": default_prof,
            "total_parts": len(parts),
            "completed_parts": sorted(done_set),
            "part_outputs": part_outputs,
            "explicit_names": explicit_names,
            "scene_plans": scene_plans,
            "stitch_ready": False,
            "mp4_ready": False,
            "progress_percent": 1,
            "status_message": "जॉब शुरू हो रहा है... 1%",
            "stage": "planning",
            "status": "running",
            "updated_at": int(time.time()),
        }
        self._save_state()

        part_records = []
        total_p = max(1, len(parts))
        for idx, chunk in enumerate(parts, start=1):
            if resume_only_pending and idx in done_set:
                part_records.append({
                    "part": idx,
                    "total": len(parts),
                    "ok": True,
                    "skipped": True,
                    "continuity_hash": script_hash,
                    "scene_plan": scene_plans[idx - 1] if idx - 1 < len(scene_plans) else {},
                    "output": part_outputs.get(str(idx), ""),
                    "text": chunk,
                })
                continue

            pct = max(1, min(80, int(((idx - 1) / total_p) * 75) + 5))
            msg = f"Part {idx}/{len(parts)} प्लान हो रहा है... {pct}%"
            self.job_state["progress_percent"] = pct
            self.job_state["status_message"] = msg
            if callable(on_progress):
                try:
                    on_progress(idx, len(parts), msg)
                except Exception:
                    pass

            part_out = self._process_single_part(idx, len(parts), chunk, default_prof)
            done_set.add(idx)
            part_outputs[str(idx)] = part_out[:1000]
            part_records.append({
                "part": idx,
                "total": len(parts),
                "ok": True,
                "skipped": False,
                "continuity_hash": script_hash,
                "scene_plan": scene_plans[idx - 1] if idx - 1 < len(scene_plans) else {},
                "output": part_out,
                "text": chunk,
            })
            self.job_state["completed_parts"] = sorted(done_set)
            self.job_state["part_outputs"] = part_outputs
            self.job_state["progress_percent"] = max(1, min(80, int((len(done_set) / total_p) * 80)))
            self._save_state()

        is_complete = len(done_set) == len(parts) and len(parts) > 0
        valid_video = ""
        if self.brain is not None:
            for attr in ("last_output_path", "output_media_path"):
                cand = str(getattr(self.brain, attr, "") or "")
                if _is_valid_mp4(cand):
                    valid_video = cand
                    self.last_output_path = cand
                    break

        self.job_state["status"] = "completed" if (is_complete and valid_video) else ("building" if is_complete else "incomplete")
        self.job_state["stitch_ready"] = bool(is_complete and valid_video)
        self.job_state["mp4_ready"] = bool(is_complete and valid_video)
        self.job_state["progress_percent"] = 100 if (is_complete and valid_video) else min(80, self.job_state.get("progress_percent", 0))
        self.job_state["status_message"] = "तैयार (100%)" if (is_complete and valid_video) else "GitHub रेंडर चल रहा है..."
        self._save_state()

        return {
            "ok": bool(is_complete and valid_video),
            "job_id": jid,
            "script_hash": script_hash,
            "stitch_ready": bool(is_complete and valid_video),
            "progress_percent": self.job_state["progress_percent"],
            "status": self.job_state["status"],
            "total_parts": len(parts),
            "completed_count": len(done_set),
            "explicit_names": explicit_names,
            "scene_plans": scene_plans,
            "last_output_path": valid_video,
            "parts": part_records,
        }

    def resume_last_job(self, on_progress=None) -> dict:
        prev_script = str(self.job_state.get("script_text") or "").strip()
        if not prev_script:
            return {"ok": False, "error": "रिज़्यूम करने के लिए कोई पिछला स्क्रिप्ट जॉब नहीं मिला", "parts": []}
        return self.process_long_script_job(
            script_text=prev_script,
            profile_key=str(self.job_state.get("profile_key") or "main_lead"),
            resume_only_pending=True,
            job_id=str(self.job_state.get("job_id") or ""),
            on_progress=on_progress,
        )

    def ask(self, text: str) -> str:
        raw = _clean_script_text(text)
        if not raw:
            return "बोलो ओम, क्या कहना या बनाना है?"

        low = raw.lower()
        if low in ("resume", "रिज़्यूम", "आगे बढ़ाओ", "जहाँ रुका था वहीं से शुरू करो"):
            res = self.resume_last_job()
            msg = (
                f"रिज़्यूम स्टेटस ({res.get('status')}): "
                f"{res.get('completed_count', 0)}/{res.get('total_parts', 0)} पार्ट्स पूरे हुए।"
            )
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
            ans = f"'{raw[:160]}' का सीधा जवाब यही है कि पहले मुख्य बात तय करो और तुरंत अगला कदम उठाओ। बताओ किस हिस्से पर आगे बढ़ना है?"
        else:
            ans = f"'{raw[:160]}' नोट कर लिया है ओम—बताओ आगे क्या करना है?"
        self.last_reply = ans
        self._save_state()
        return ans

    def get_status(self) -> dict:
        return {
            "locked_photo": self.locked_photo,
            "last_output_path": self.last_output_path if _is_valid_mp4(self.last_output_path) else "",
            "last_gallery_path": self.last_gallery_path if _is_valid_mp4(self.last_gallery_path) else "",
            "last_error": self.last_error,
            "has_brain": self.brain is not None,
            "voice_profiles": list(self.voice_profiles.keys()),
            "voice_refs": dict(self.voice_refs),
            "job_state": self.job_state,
        }
