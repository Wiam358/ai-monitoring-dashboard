import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional
from urllib import request


class AlertStore:
    def __init__(self, file_path: str, cooldown_seconds: int = 180) -> None:
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self.cooldown_seconds = cooldown_seconds
        self._recent_index: Dict[str, datetime] = {}
        self.alerts: List[dict] = self._load()

    def _load(self) -> List[dict]:
        if not self.file_path.exists():
            return []
        try:
            return json.loads(self.file_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []

    def _save(self) -> None:
        self.file_path.write_text(json.dumps(self.alerts[-500:], indent=2), encoding="utf-8")

    def should_emit(self, fingerprint: str) -> bool:
        now = datetime.now(timezone.utc)
        last_seen = self._recent_index.get(fingerprint)
        if last_seen and now - last_seen < timedelta(seconds=self.cooldown_seconds):
            return False
        self._recent_index[fingerprint] = now
        return True

    def add_alert(self, alert: dict) -> dict:
        record = {
            **alert,
            "detected_at": datetime.now(timezone.utc).isoformat(),
        }
        self.alerts.append(record)
        self._save()
        return record

    def latest(self, limit: int = 20) -> List[dict]:
        return list(reversed(self.alerts[-limit:]))

    def recommendations(self, limit: int = 5) -> List[str]:
        seen = []
        for alert in reversed(self.alerts):
            recommendation = alert.get("recommendation")
            if recommendation and recommendation not in seen:
                seen.append(recommendation)
            if len(seen) >= limit:
                break
        return seen


class AlertNotifier:
    def __init__(self, webhook_url: Optional[str] = None) -> None:
        self.webhook_url = webhook_url

    def notify(self, alert: dict) -> None:
        message = (
            f"{alert['message']}. Severity: {alert['severity']}. "
            f"Recommendation: {alert['recommendation']}"
        )
        logging.warning(message)

        if not self.webhook_url:
            return

        payload = json.dumps({"text": message}).encode("utf-8")
        req = request.Request(
            self.webhook_url,
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            request.urlopen(req, timeout=5)
        except Exception as exc:  # pragma: no cover - best effort notification
            logging.error("Webhook notification failed: %s", exc)

