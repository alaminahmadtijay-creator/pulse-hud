import json
import time
import urllib.request
import urllib.error


class AlertEngine:
    def __init__(self, webhook_url="", cpu_thresh=85.0, temp_thresh=80.0, mem_thresh=88.0, cooldown_sec=60):
        self.webhook_url = webhook_url.strip()
        self.cpu_thresh = cpu_thresh
        self.temp_thresh = temp_thresh
        self.mem_thresh = mem_thresh
        self.cooldown_sec = cooldown_sec
        self._last_fired = {}

    def _send_webhook(self, alert_obj: dict):
        if not self.webhook_url:
            return False
        data = json.dumps({
            "content": f"**[PULSE HUD ALERT]** `{alert_obj['rule']}` — {alert_obj['message']}",
            "alert": alert_obj,
        }).encode("utf-8")
        req = urllib.request.Request(
            self.webhook_url,
            data=data,
            headers={"Content-Type": "application/json", "User-Agent": "PulseHUD/3.0"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=3) as resp:
                return 200 <= resp.status < 300
        except (urllib.error.URLError, TimeoutError):
            return False

    def evaluate(self, snap: dict):
        now = time.time()
        triggered = []

        checks = [
            ("HIGH_CPU", snap["cpu"]["total_percent"] >= self.cpu_thresh,
             f"CPU at {snap['cpu']['total_percent']:.1f}% (>= {self.cpu_thresh}%)"),
            ("HIGH_TEMP", (snap["cpu"]["temp_c"] is not None and snap["cpu"]["temp_c"] >= self.temp_thresh),
             f"CPU temp at {snap['cpu']['temp_c']}°C (>= {self.temp_thresh}°C)"),
            ("HIGH_MEM", snap["memory"]["percent"] >= self.mem_thresh,
             f"Memory at {snap['memory']['percent']:.1f}% (>= {self.mem_thresh}%)"),
        ]

        for rule, cond, msg in checks:
            if cond:
                last = self._last_fired.get(rule, 0)
                if now - last >= self.cooldown_sec:
                    self._last_fired[rule] = now
                    alert_obj = {
                        "rule": rule,
                        "message": msg,
                        "host": snap["host"]["node"],
                        "ts_ms": snap["timestamp"],
                    }
                    self._send_webhook(alert_obj)
                    triggered.append(alert_obj)

        return triggered