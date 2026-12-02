import json
import os
import re
import threading
import time
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Callable, Dict, List, Optional


@dataclass
class ScriptScene:
    scene_number: int
    speaker: str
    line_text: str
    emotion: str
    animation_action: str
    camera_style: str
    visual_cue: str
    estimated_seconds: float


@dataclass
class JobRecord:
    job_id: str
    job_type: str  # "animation" | "long_video_edit" | "gallery_edit" | "thumbnail"
    channel_or_email: str
    status: str  # "queued" | "running" | "completed" | "failed"
    progress: int
    created_at: str
    completed_at: Optional[str] = None
    summary: str = ""
    message_alert: str = ""
    payload: Dict = field(default_factory=dict)


class REDXCoreEngine:
    """
    REDX का कोर इंजन:
    - लंबी स्क्रिप्ट का पूरा एनिमेशन/सीन प्लान (हर लाइन के हिसाब से कैरेक्टर व एक्शन)
    - 1-2 घंटे के वीडियो या गैलरी वीडियो की कट/मीम/ट्रोल-फेस एडिटिंग प्लानिंग
    - बैकग्राउंड जॉब एक्ज़ीक्यूशन और काम पूरा होने पर मैसेज/नोटिफिकेशन अलर्ट
    """

    def __init__(
        self,
        workspace_dir: str = "redx_workspace",
        on_notify: Optional[Callable[[str, JobRecord], None]] = None,
        external_renderer: Optional[Callable[[JobRecord], Dict]] = None,
    ):
        self.workspace_dir = workspace_dir
        self.jobs_dir = os.path.join(self.workspace_dir, "jobs")
        os.makedirs(self.jobs_dir, exist_ok=True)

        self.on_notify = on_notify or self._default_notify
        self.external_renderer = external_renderer

        self.jobs: Dict[str, JobRecord] = {}
        self._lock = threading.Lock()

    def _default_notify(self, message: str, job: JobRecord) -> None:
        print("\n" + "=" * 60)
        print(f"[REDX ALERT | {job.job_type.upper()} | {job.job_id}]")
        print(message)
        print("=" * 60 + "\n")

    # ---------------------------------------------------------
    # 1. लंबी स्क्रिप्ट -> कैरेक्टर + एनिमेशन सीन प्लानर
    # ---------------------------------------------------------
    def parse_script_to_animation(
        self,
        script_text: str,
        default_cast: Optional[List[str]] = None,
        style_reference: str = "High-Impact Story & Comedy Animation",
    ) -> Dict:
        """
        पूरी स्क्रिप्ट को (चाहे 1 मिनट की हो या 20+ मिनट की) लाइन-बाय-लाइन प्रोसेस करता है।
        यदि लाइन में 'कैरेक्टर: डायलॉग' लिखा है तो उसे पहचानता है, वरना संदर्भ के हिसाब से
        कैरेक्टर असाइन करता है ताकि कोई भी लाइन छूटे नहीं।
        """
        cast = default_cast or ["Lead", "Roaster", "Narrator", "Sidekick"]
        raw_lines = [line.strip() for line in script_text.splitlines() if line.strip()]

        # यदि पूरा पैराग्राफ एक ही लाइन में हो तो वाक्यों में तोड़ें
        expanded_lines: List[str] = []
        for line in raw_lines:
            if len(line) > 220 and ":" not in line[:25]:
                parts = re.split(r"(?<=[.!?।])\s+", line)
                expanded_lines.extend([p.strip() for p in parts if p.strip()])
            else:
                expanded_lines.append(line)

        scenes: List[ScriptScene] = []
        last_speaker = cast[0]
        total_seconds = 0.0

        for idx, raw in enumerate(expanded_lines, start=1):
            speaker = last_speaker
            dialogue = raw

            # "Character: line" या "Character - line" पैटर्न पहचानें
            match = re.match(r"^([A-Za-z0-9_\u0900-\u097F\s]{1,28})\s*[:\-]\s*(.+)$", raw)
            if match:
                candidate = match.group(1).strip()
                possible_line = match.group(2).strip()
                if possible_line:
                    speaker = candidate
                    dialogue = possible_line
                    last_speaker = speaker
            else:
                # बिना नाम वाली लाइन में बारी-बारी से कैरेक्टर रोटेट करें (नरेटर/लीड/साइडकिक)
                speaker = cast[(idx - 1) % len(cast)]
                last_speaker = speaker

            emotion, action, camera, cue = self._infer_performance(dialogue, idx)
            word_count = max(1, len(dialogue.split()))
            # औसत बोलने की गति ~2.4 शब्द/सेकंड + एनिमेशन बीट बफर
            duration = round(max(2.2, (word_count / 2.4) + 0.8), 2)
            total_seconds += duration

            scenes.append(
                ScriptScene(
                    scene_number=idx,
                    speaker=speaker,
                    line_text=dialogue,
                    emotion=emotion,
                    animation_action=action,
                    camera_style=camera,
                    visual_cue=cue,
                    estimated_seconds=duration,
                )
            )

        plan = {
            "style_reference": style_reference,
            "total_scenes": len(scenes),
            "estimated_total_seconds": round(total_seconds, 2),
            "estimated_minutes": round(total_seconds / 60.0, 2),
            "cast_detected": sorted(list({s.speaker for s in scenes})),
            "scenes": [asdict(s) for s in scenes],
        }
        return plan

    def _infer_performance(self, text: str, scene_idx: int) -> tuple[str, str, str, str]:
        lower = text.lower()

        if any(k in lower for k in ["?", "क्या", "क्यों", "कैसे", "कौन", "why", "what", "how"]):
            return (
                "Curious / Shocked",
                "Tilt head, raised eyebrow, expressive hand gesture, micro-zoom",
                "Medium Close-Up (Dynamic Push-In)",
                "Question pop-effect + subtle sound hit",
            )
        if any(k in text for k in ["!", "खतरनाक", "बकवास", "भाई", "अरे", "सच", "देख"]):
            return (
                "Hyped / Intense",
                "Sharp body recoil, wide eyes, punchy arm/head motion, fast lip-sync",
                "Punch-In / Whip-Pan",
                "Impact frame + high-energy SFX & meme/reaction cut",
            )
        if any(k in lower for k in ["sad", "dard", "याद", "अकेला", "miss", "दुख", "हार"]):
            return (
                "Emotional / Reflective",
                "Slow posture shift, downward gaze, subtle breathing motion",
                "Slow Dolly-In",
                "Soft ambient BGM swell + warm/moody lighting shift",
            )

        # डिफ़ॉल्ट प्रोफेशनल एनिमेशन बीट (हर सीन में जीवंत मूवमेंट)
        cameras = [
            "Medium Shot (Smooth Pan)",
            "Over-the-Shoulder / Dynamic Angle",
            "Medium Close-Up (Expressive)",
            "Wide Scene Cut with Character Focus",
        ]
        return (
            "Engaging / Confident",
            "Natural expressive posture, hand emphasis, clean lip-sync & secondary motion",
            cameras[(scene_idx - 1) % len(cameras)],
            "Clean scene transition + expressive background detail",
        )

    # ---------------------------------------------------------
    # 2. लंबे वीडियो (1-2 घंटे) और गैलरी वीडियो एडिटिंग प्लानर
    # ---------------------------------------------------------
    def build_video_edit_blueprint(
        self,
        source_path: str,
        source_duration_minutes: float = 90.0,
        target_mode: str = "highlights_and_shorts",
        include_memes_and_trollface: bool = True,
    ) -> Dict:
        """
        लंबे वीडियो (जैसे 60-120 मिनट की स्ट्रीम/रिकॉर्डिंग) या गैलरी क्लिप के लिए
        प्रोफेशनल एडिटिंग ब्लूप्रिंट तैयार करता है।
        """
        segment_minutes = 10.0 if source_duration_minutes >= 30 else max(1.0, source_duration_minutes / 3.0)
        num_blocks = max(1, int(source_duration_minutes // segment_minutes))

        edit_blocks = []
        for i in range(num_blocks):
            start_min = round(i * segment_minutes, 1)
            end_min = round(min(source_duration_minutes, (i + 1) * segment_minutes), 1)
            edit_blocks.append(
                {
                    "block": i + 1,
                    "source_window_min": f"{start_min}m - {end_min}m",
                    "action": "Trim dead air, keep high-retention peaks, tight J/L cuts",
                    "overlays": (
                        ["Troll Face reaction hit", "Timed meme cut", "Dynamic zoom & SFX"]
                        if include_memes_and_trollface
                        else ["Clean cuts", "Captions & BGM ducking"]
                    ),
                }
            )

        return {
            "source_path": source_path,
            "source_duration_minutes": source_duration_minutes,
            "target_mode": target_mode,
            "include_memes_and_trollface": include_memes_and_trollface,
            "total_blocks": len(edit_blocks),
            "edit_blocks": edit_blocks,
        }

    # ---------------------------------------------------------
    # 3. बैकग्राउंड जॉब क्यू + मैसेज नोटिफिकेशन
    # ---------------------------------------------------------
    def start_background_job(
        self,
        job_type: str,
        channel_or_email: str,
        payload: Dict,
        simulated_steps: int = 4,
        step_delay_sec: float = 0.25,
    ) -> JobRecord:
        """
        काम को बैकग्राउंड थ्रेड में शुरू करता है ताकि यूज़र ऐप से बाहर भी जाए तो
        काम चलता रहे और पूरा होते ही मैसेज/नोटिफिकेशन मिले।
        """
        job_id = f"REDX-{uuid.uuid4().hex[:8].upper()}"
        record = JobRecord(
            job_id=job_id,
            job_type=job_type,
            channel_or_email=channel_or_email,
            status="queued",
            progress=0,
            created_at=datetime.now().isoformat(timespec="seconds"),
            payload=payload,
        )

        with self._lock:
            self.jobs[job_id] = record
            self._save_job_locked(record)

        worker = threading.Thread(
            target=self._run_job_worker,
            args=(job_id, simulated_steps, step_delay_sec),
            daemon=False,  # प्रोसेस में बैकग्राउंड टास्क पूरा होने तक जीवित रहे
        )
        worker.start()
        return record

    def _run_job_worker(self, job_id: str, simulated_steps: int, step_delay_sec: float) -> None:
        with self._lock:
            job = self.jobs[job_id]
            job.status = "running"
            job.progress = 5
            self._save_job_locked(job)

        try:
            if self.external_renderer is not None:
                result = self.external_renderer(job)
                summary = result.get("summary", f"{job.job_type} काम पूरा हो गया।")
                extra_info = result.get("details", "")
            else:
                steps = max(1, simulated_steps)
                for step in range(1, steps + 1):
                    time.sleep(step_delay_sec)
                    pct = min(95, int((step / steps) * 95))
                    with self._lock:
                        job.progress = pct
                        self._save_job_locked(job)

                if job.job_type == "animation":
                    total_scenes = job.payload.get("total_scenes", 0)
                    est_min = job.payload.get("estimated_minutes", 0)
                    summary = (
                        f"एनिमेशन प्लान और पैकेज तैयार: {total_scenes} सीन "
                        f"(अनुमानित लंबाई: {est_min} मिनट) | चैनल/ईमेल: {job.channel_or_email}"
                    )
                elif job.job_type in ("long_video_edit", "gallery_edit"):
                    blocks = job.payload.get("total_blocks", 0)
                    src = job.payload.get("source_path", "video")
                    summary = (
                        f"वीडियो एडिटिंग ब्लूप्रिंट तैयार ({src}): {blocks} हाई-रिटेंशन ब्लॉक "
                        f"| चैनल/ईमेल: {job.channel_or_email}"
                    )
                elif job.job_type == "thumbnail":
                    title = job.payload.get("title", "Video Thumbnail")
                    summary = f"थंबनेल कॉन्सेप्ट/एसेट तैयार: '{title}' | चैनल/ईमेल: {job.channel_or_email}"
                else:
                    summary = f"{job.job_type} पूरा हुआ | चैनल/ईमेल: {job.channel_or_email}"
                extra_info = ""

            with self._lock:
                job.status = "completed"
                job.progress = 100
                job.completed_at = datetime.now().isoformat(timespec="seconds")
                job.summary = summary
                job.message_alert = (
                    f"ओम, तुम्हारा '{job.job_type}' काम पूरा हो गया है!\n"
                    f"विवरण: {summary}"
                    + (f"\n{extra_info}" if extra_info else "")
                )
                self._save_job_locked(job)
                alert_text = job.message_alert

            self.on_notify(alert_text, job)

        except Exception as exc:
            with self._lock:
                job.status = "failed"
                job.completed_at = datetime.now().isoformat(timespec="seconds")
                job.summary = f"त्रुटि: {exc}"
                job.message_alert = f"ओम, '{job.job_type}' काम में दिक्कत आई: {exc}"
                self._save_job_locked(job)
                alert_text = job.message_alert
            self.on_notify(alert_text, job)

    def get_job(self, job_id: str) -> Optional[JobRecord]:
        with self._lock:
            return self.jobs.get(job_id)

    def _save_job_locked(self, job: JobRecord) -> None:
        out_path = os.path.join(self.jobs_dir, f"{job.job_id}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(asdict(job), f, ensure_ascii=False, indent=2)


# =========================================================
# तुरंत टेस्ट करने के लिए उदाहरण (Sample Run)
# =========================================================
if __name__ == "__main__":
    engine = REDXCoreEngine()

    sample_script = """
    Hero: आज की कहानी शुरू होती है, और यह स्क्रिप्ट जितनी लंबी होगी उतना बड़ा एनिमेशन बनेगा!
    Roaster: अरे भाई, बाकी लोग साल में एक वीडियो डालते हैं, तू हर हफ्ते धमाका करेगा?
    Hero: बिल्कुल! स्क्रिप्ट में जान होगी तो हर सीन खुद बोलेगा कि किस कैरेक्टर का क्या मूड है!
    Narrator: और इस तरह एक के बाद एक सीन जुड़ते गए और वीडियो लंबा, तेज़ और ज़बरदस्त बनता गया।
    """

    anim_plan = engine.parse_script_to_animation(
        script_text=sample_script,
        cast_defaults := ["Hero", "Roaster", "Narrator"],
        style_reference="High-Energy Animation + Sharp Editing",
    )
    anim_job = engine.start_background_job(
        job_type="animation",
        channel_or_email="creator@example.com",
        payload=anim_plan,
    )

    edit_plan = engine.build_video_edit_blueprint(
        source_path="/sdcard/DCIM/stream_2hr.mp4",
        source_duration_minutes=120.0,
        target_mode="full_edit_plus_shorts",
        include_memes_and_trollface=True,
    )
    edit_job = engine.start_background_job(
        job_type="long_video_edit",
        channel_or_email="creator@example.com",
        payload=edit_plan,
    )

    anim_job_thread_wait = [anim_job, edit_job]
    for j in anim_job_thread_wait:
        while True:
            current = engine.get_job(j.job_id)
            if current and current.status in ("completed", "failed"):
                break
            time.sleep(0.1)
