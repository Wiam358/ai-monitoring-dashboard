from collections import defaultdict, deque
from statistics import mean, pstdev
from typing import Deque, Dict, List


class HybridAnomalyModel:
    def __init__(self, window_size: int = 20, z_threshold: float = 2.3) -> None:
        self.window_size = window_size
        self.z_threshold = z_threshold
        self.history: Dict[str, Deque[float]] = defaultdict(lambda: deque(maxlen=window_size))

    def _z_score(self, metric_name: str, value: float) -> float:
        series = list(self.history[metric_name])
        if len(series) < 5:
            return 0.0
        std_dev = pstdev(series)
        if std_dev == 0:
            return 0.0
        return (value - mean(series)) / std_dev

    def _append(self, metric_name: str, value: float) -> None:
        self.history[metric_name].append(value)

    def evaluate(self, snapshot: Dict[str, float]) -> List[dict]:
        alerts: List[dict] = []

        rules = {
            "cpu_usage_percent": {
                "direction": "high",
                "warning": 75,
                "critical": 90,
                "unit": "%",
                "recommendation": "Check pod scaling or resource limits.",
            },
            "memory_usage_mb": {
                "direction": "high",
                "warning": 250,
                "critical": 512,
                "unit": "MB",
                "recommendation": "Inspect memory leaks or tune container memory requests.",
            },
            "request_rate": {
                "direction": "low",
                "warning": 0.5,
                "critical": 0.1,
                "unit": "req/s",
                "recommendation": "Verify ingress, service routing, or client connectivity.",
            },
            "error_rate": {
                "direction": "high",
                "warning": 0.1,
                "critical": 1.0,
                "unit": "req/s",
                "recommendation": "Inspect application logs and failing endpoints.",
            },
            "avg_response_time_ms": {
                "direction": "high",
                "warning": 300,
                "critical": 800,
                "unit": "ms",
                "recommendation": "Review dependency latency, CPU saturation, or slow queries.",
            },
            "health_status": {
                "direction": "low",
                "warning": 1,
                "critical": 1,
                "unit": "",
                "recommendation": "Check pod readiness, liveness probes, and recent deployments.",
            },
        }

        for metric_name, value in snapshot.items():
            if metric_name not in rules:
                self._append(metric_name, value)
                continue

            rule = rules[metric_name]
            z_score = self._z_score(metric_name, value)
            history_size = len(self.history[metric_name])
            severity = None

            if rule["direction"] == "high":
                if value >= rule["critical"]:
                    severity = "high"
                elif value >= rule["warning"]:
                    severity = "medium"
                elif z_score >= self.z_threshold:
                    severity = "medium"
            else:
                if metric_name == "health_status" and value < 1:
                    severity = "high"
                elif history_size >= 5 and value <= rule["critical"]:
                    severity = "high"
                elif history_size >= 5 and value <= rule["warning"]:
                    severity = "medium"
                elif z_score <= -self.z_threshold:
                    severity = "medium"

            if severity:
                alerts.append(
                    {
                        "type": metric_name,
                        "value": round(value, 3),
                        "severity": severity,
                        "z_score": round(z_score, 3),
                        "recommendation": rule["recommendation"],
                        "message": f"{metric_name} anomaly detected: {round(value, 3)}{rule['unit']}",
                    }
                )

            self._append(metric_name, value)

        return alerts
