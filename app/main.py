import math
import random
import threading
import time
from collections import deque
from typing import Deque

import psutil
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse, PlainTextResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest


APP_INFO = Gauge("app_info", "Static application metadata", ["name", "version"])
APP_HEALTH = Gauge("app_health_status", "Application health status")
APP_CPU = Gauge("app_cpu_usage_percent", "Application CPU usage percent")
APP_MEMORY = Gauge("app_memory_usage_bytes", "Application memory usage in bytes")
HTTP_REQUESTS = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
)
HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10),
)
SIMULATED_ERRORS = Counter(
    "simulated_error_events_total",
    "Number of simulated error events triggered by the stress endpoint",
)


class StressState:
    def __init__(self) -> None:
        self.memory_blocks: Deque[bytes] = deque(maxlen=20)
        self.active_cpu_workers = 0


stress_state = StressState()
process = psutil.Process()
process.cpu_percent(interval=None)

app = FastAPI(
    title="AI Monitoring Demo App",
    description="Small FastAPI service instrumented for Prometheus and anomaly testing.",
    version="1.0.0",
)


def update_system_metrics() -> None:
    APP_INFO.labels(name="ai-monitoring-demo", version="1.0.0").set(1)
    APP_HEALTH.set(1)
    APP_CPU.set(process.cpu_percent(interval=None))
    APP_MEMORY.set(process.memory_info().rss)


def cpu_stress_task(duration: int, workers: int) -> None:
    deadline = time.time() + duration
    stress_state.active_cpu_workers += workers
    try:
        local_values = [random.random() for _ in range(1000)]
        while time.time() < deadline:
            for index, value in enumerate(local_values):
                local_values[index] = math.sqrt((value + random.random()) % 1.0)
    finally:
        stress_state.active_cpu_workers = max(0, stress_state.active_cpu_workers - workers)
        update_system_metrics()


def memory_stress_task(size_mb: int, duration: int) -> None:
    block = b"x" * (size_mb * 1024 * 1024)
    stress_state.memory_blocks.append(block)
    update_system_metrics()
    try:
        time.sleep(duration)
    finally:
        if block in stress_state.memory_blocks:
            stress_state.memory_blocks.remove(block)
        update_system_metrics()


@app.middleware("http")
async def metrics_middleware(request, call_next):
    if request.url.path == "/metrics":
        return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    start_time = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        elapsed = time.perf_counter() - start_time
        route_path = request.url.path
        HTTP_REQUESTS.labels(request.method, route_path, str(status_code)).inc()
        HTTP_REQUEST_DURATION.labels(request.method, route_path).observe(elapsed)
        update_system_metrics()


@app.on_event("startup")
async def startup_event() -> None:
    update_system_metrics()


@app.get("/")
async def root():
    update_system_metrics()
    return {
        "service": "ai-monitoring-demo-app",
        "message": "Application monitorée prête.",
        "stress": {
            "cpu_workers": stress_state.active_cpu_workers,
            "memory_blocks": len(stress_state.memory_blocks),
        },
    }


@app.get("/health")
async def health():
    update_system_metrics()
    return {"status": "ok", "cpu_workers": stress_state.active_cpu_workers}


@app.get("/api/data")
async def get_data():
    simulated_latency = random.uniform(0.05, 0.35)
    time.sleep(simulated_latency)
    update_system_metrics()
    return {
        "items": [
            {"id": 1, "name": "cpu", "value": round(process.cpu_percent(interval=None), 2)},
            {"id": 2, "name": "memory_mb", "value": round(process.memory_info().rss / 1024 / 1024, 2)},
            {"id": 3, "name": "response_time_ms", "value": round(simulated_latency * 1000, 2)},
        ]
    }


@app.get("/metrics")
async def metrics():
    update_system_metrics()
    return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/stress/cpu")
async def stress_cpu(
    duration: int = Query(30, ge=5, le=300),
    workers: int = Query(2, ge=1, le=8),
):
    thread = threading.Thread(target=cpu_stress_task, args=(duration, workers), daemon=True)
    thread.start()
    return {
        "message": "CPU stress started",
        "duration_seconds": duration,
        "workers": workers,
    }


@app.post("/stress/memory")
async def stress_memory(
    size_mb: int = Query(128, ge=16, le=1024),
    duration: int = Query(30, ge=5, le=300),
):
    thread = threading.Thread(target=memory_stress_task, args=(size_mb, duration), daemon=True)
    thread.start()
    return {
        "message": "Memory stress started",
        "size_mb": size_mb,
        "duration_seconds": duration,
    }


@app.post("/simulate/errors")
async def simulate_errors(
    status_code: int = Query(500, ge=400, le=599),
    message: str = Query("Simulated upstream failure"),
):
    SIMULATED_ERRORS.inc()
    APP_HEALTH.set(0 if status_code >= 500 else 1)
    raise HTTPException(status_code=status_code, detail=message)


@app.get("/simulate/traffic")
async def simulate_traffic(samples: int = Query(25, ge=1, le=500)):
    payload = []
    for _ in range(samples):
        latency = random.uniform(0.01, 0.4)
        payload.append(
            {
                "latency_ms": round(latency * 1000, 2),
                "status": random.choice([200, 200, 200, 500]),
            }
        )
    update_system_metrics()
    return JSONResponse({"generated_samples": payload})

