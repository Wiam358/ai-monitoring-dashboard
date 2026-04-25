import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from alerts import AlertNotifier, AlertStore
from model import HybridAnomalyModel
from prometheus_client import PrometheusMetricsClient


logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(os.getenv("ALERTS_LOG_FILE", "/tmp/anomaly-detector.log")),
    ],
)


PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://prometheus:9090")
POLL_INTERVAL_SECONDS = int(os.getenv("POLL_INTERVAL_SECONDS", "15"))
ALERTS_FILE = os.getenv("ALERTS_FILE", "/data/alerts.json")
WEBHOOK_URL = os.getenv("WEBHOOK_URL")

metrics_client = PrometheusMetricsClient(PROMETHEUS_URL)
model = HybridAnomalyModel()
alert_store = AlertStore(ALERTS_FILE)
notifier = AlertNotifier(WEBHOOK_URL)

runtime_state: Dict[str, Any] = {
    "last_snapshot": {},
    "last_success_at": None,
    "last_error": None,
    "poll_iterations": 0,
}


def classify_global_status(snapshot: Dict[str, float], latest_alerts: list[dict]) -> str:
    if snapshot.get("health_status", 0) < 1 or snapshot.get("up_metric", 0) < 1:
        return "critical"
    if any(alert["severity"] == "high" for alert in latest_alerts):
        return "degraded"
    if any(alert["severity"] == "medium" for alert in latest_alerts):
        return "watch"
    return "healthy"


async def poll_metrics() -> None:
    while True:
        try:
            snapshot = metrics_client.collect_snapshot()
            alerts = model.evaluate(snapshot)

            emitted = []
            for alert in alerts:
                fingerprint = f"{alert['type']}:{alert['severity']}"
                if alert_store.should_emit(fingerprint):
                    emitted_alert = alert_store.add_alert(alert)
                    notifier.notify(emitted_alert)
                    emitted.append(emitted_alert)

            runtime_state["last_snapshot"] = {
                **snapshot,
                "global_status": classify_global_status(snapshot, emitted or alert_store.latest(5)),
            }
            runtime_state["last_success_at"] = datetime.now(timezone.utc).isoformat()
            runtime_state["last_error"] = None
            runtime_state["poll_iterations"] += 1
            logging.info("Collected metrics snapshot: %s", runtime_state["last_snapshot"])
        except Exception as exc:  # pragma: no cover - runtime integration path
            runtime_state["last_error"] = str(exc)
            logging.exception("Failed to poll Prometheus metrics")

        await asyncio.sleep(POLL_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(poll_metrics())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(
    title="AI Anomaly Detector",
    version="1.0.0",
    description="Service that polls Prometheus and flags anomalies.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "service": "anomaly-detector",
        "prometheus_url": PROMETHEUS_URL,
        "poll_interval_seconds": POLL_INTERVAL_SECONDS,
    }


@app.get("/health")
async def health():
    return {
        "status": "ok" if runtime_state["last_error"] is None else "degraded",
        "last_success_at": runtime_state["last_success_at"],
        "last_error": runtime_state["last_error"],
    }


@app.get("/alerts")
async def get_alerts(limit: int = 50):
    return {"alerts": alert_store.latest(limit)}


@app.get("/alerts/latest")
async def get_latest_alerts():
    alerts = alert_store.latest(5)
    return {"alerts": alerts, "count": len(alerts)}


@app.get("/snapshot")
async def get_snapshot():
    latest_alerts = alert_store.latest(10)
    snapshot = runtime_state["last_snapshot"]
    return {
        "captured_at": runtime_state["last_success_at"],
        "metrics": snapshot,
        "latest_alerts": latest_alerts,
        "recommendations": alert_store.recommendations(),
        "global_status": classify_global_status(snapshot, latest_alerts) if snapshot else "unknown",
    }


@app.get("/status")
async def status():
    return {
        "state": runtime_state,
        "alerts_count": len(alert_store.alerts),
        "recommendations": alert_store.recommendations(),
    }
