self.gallery_items[-1] if self.gallery_items else "/sdcard/DCIM/stream_2hr.mp4"
            bp = (
                self.engine.build_video_edit_blueprint(source_path=src)
                if self.engine
                else {"source_path": src, "total_blocks": 1}
            )
            self._start_job("long_video_edit", bp, f"Pro editing started for {src}.")
        else:
            self._process_script_and_animate(text)

    def _process_script_and_animate(self, script_text: str):
        if self.engine:
            plan = self.engine.parse_script_to_animation(script_text=script_text)
            preview_lines = []
            for sc in plan["scenes"][:8]:
                preview_lines.append(
                    f"Line {sc['scene_number']} -> [{sc['speaker']}] ({sc['emotion']})\n"
                    f"   Action: {sc['animation_action']} | Camera: {sc['camera_style']}"
                )
            if plan["total_scenes"] > 8:
                preview_lines.append(f"... +{plan['total_scenes'] - 8} more scenes mapped.")

            breakdown = "\n".join(preview_lines)
            self._post_bot(
                f"Script Mapped ({plan['total_scenes']} scenes, ~{plan['estimated_minutes']} min):\n{breakdown}",
                speak=False,
            )
            self._start_job(
                "animation",
                plan,
                f"High-impact animation job running ({plan['total_scenes']} scenes).",
            )
        else:
            lines = [ln.strip() for ln in script_text.splitlines() if ln.strip()]
            self._post_bot(f"Script mapped ({len(lines)} lines). Animation started.", speak=True)

    def _start_job(self, job_type: str, payload: dict, start_msg: str):
        if self.engine:
            job = self.engine.start_background_job(
                job_type=job_type,
                channel_or_email=self.channel_or_email,
                payload=payload,
            )
            self._post_bot(f"{start_msg} [{job.job_id}]", speak=True)
        else:
            self._post_bot(start_msg, speak=True)

    def _on_notify(self, message: str, job):
        Clock.schedule_once(lambda *_: self._post_bot(f"Completed [{job.job_id}]: {job.summary}", speak=True), 0)

    def _post_user(self, text: str):
        self._add_entry("You", text, color=(0.50, 0.80, 1.0, 1))

    def _post_bot(self, text: str, speak: bool = True):
        self._add_entry("REDX", text, color=(1.0, 0.28, 0.34, 1))
        if speak:
            self._speak(text)

    def _add_entry(self, who: str, text: str, color):
        block = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(3))

        lbl_who = Label(
            text=f"{who}  •  {datetime.now().strftime('%H:%M')}",
            bold=True,
            font_size=dp(11),
            color=color,
            halign="left",
            valign="top",
            size_hint_y=None,
            height=dp(16),
        )
        lbl_who.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))

        lbl_body = Label(
            text=text,
            font_size=dp(13.5),
            color=(0.95, 0.96, 0.98, 1),
            halign="left",
            valign="top",
            size_hint_y=None,
        )
        lbl_body.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
        lbl_body.bind(texture_size=lambda inst, val: setattr(inst, "height", max(dp(22), val[1])))

        block.add_widget(lbl_who)
        block.add_widget(lbl_body)
        block.bind(minimum_height=block.setter("height"))

        self.stream.add_widget(block)
        Clock.schedule_once(lambda *_: setattr(self.scroll, "scroll_y", 0), 0.05)


class REDXApp(App):
    def build(self):
        self.title = "REDX"
        return REDXCleanCanvas()


if __name__ == "__main__":
    REDXApp().run()

