class RedxBridge:
    def __init__(self):
        self.ready = True

    def handle_action(self, action_name, payload=None):
        try:
            return {"ok": True, "action": action_name, "detail": "OK"}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

