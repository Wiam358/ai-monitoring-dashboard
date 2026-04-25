from typing import Dict, Optional

import requests


class PrometheusMetricsClient:
    def __init__(self, base_url: str, timeout: int = 10) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def instant_query(self, query: str) -> Optional[float]:
        response = requests.get(
            f"{self.base_url}/api/v1/query",
            params={"query": query},
            timeout=self.timeout,
        )
        response.raise_for_status()
        payload = response.json()
        results = payload.get("data", {}).get("result", [])
        if not results:
            return None
        return float(results[0]["value"][1])

    def collect_snapshot(self) -> Dict[str, float]:
        snapshot = {
            "cpu_usage_percent": self.instant_query("avg(app_cpu_usage_percent)") or 0.0,
            "memory_usage_mb": (self.instant_query("avg(app_memory_usage_bytes)") or 0.0) / 1024 / 1024,
            "total_requests": self.instant_query("sum(http_requests_total)") or 0.0,
            "request_rate": self.instant_query("sum(rate(http_requests_total[2m]))") or 0.0,
            "error_rate": self.instant_query('sum(rate(http_requests_total{status=~"5.."}[2m]))') or 0.0,
            "avg_response_time_ms": (
                (self.instant_query(
                    "1000 * (sum(rate(http_request_duration_seconds_sum[2m])) / clamp_min(sum(rate(http_request_duration_seconds_count[2m])), 0.001))"
                ) or 0.0)
            ),
            "p95_response_time_ms": (
                self.instant_query(
                    "1000 * histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[2m])) by (le))"
                )
                or 0.0
            ),
            "health_status": self.instant_query("max(app_health_status)") or 0.0,
            "up_metric": self.instant_query('max(up{job="monitored-app"})') or 0.0,
        }
        return snapshot

