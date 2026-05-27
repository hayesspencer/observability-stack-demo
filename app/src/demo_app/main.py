"""FastAPI app — endpoints with intentional, configurable failure modes.

Demo endpoints:
  GET /api/fast    — always 200, ~5ms.
  GET /api/slow    — always 200, p50 ~500ms with a long tail (good for histogram demos).
  GET /api/flaky   — 1-in-N requests returns 500 (default 10%) — good for error-rate alerts.
  POST /api/payment — fails ~3% of the time, increments a business metric.
  GET /healthz     — liveness (always 200 if the process is alive).
  GET /readyz      — readiness, checks Redis. Returns 503 if any dep is down.
  GET /metrics     — Prometheus exposition.
"""

from __future__ import annotations

import asyncio
import os
import random

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from demo_app.deps import check_all
from demo_app.metrics import PAYMENTS_PROCESSED_TOTAL
from demo_app.middleware import PrometheusMiddleware

FLAKY_ERROR_RATE = float(os.environ.get("FLAKY_ERROR_RATE", "0.10"))
PAYMENT_ERROR_RATE = float(os.environ.get("PAYMENT_ERROR_RATE", "0.03"))
SLOW_P50_MS = float(os.environ.get("SLOW_P50_MS", "500"))


def create_app() -> FastAPI:
    """Factory so tests can build fresh instances."""
    app = FastAPI(title="demo-app", version="0.1.0")
    app.add_middleware(PrometheusMiddleware)

    @app.get("/api/fast")
    async def api_fast() -> dict:
        return {"status": "ok"}

    @app.get("/api/slow")
    async def api_slow() -> dict:
        # Log-normal-ish: most calls land near p50, occasional long tail.
        delay = random.lognormvariate(mu=-1.0, sigma=0.6) * (SLOW_P50_MS / 1000)
        await asyncio.sleep(min(delay, 3.0))
        return {"status": "ok", "delay_ms": int(delay * 1000)}

    @app.get("/api/flaky")
    async def api_flaky() -> dict:
        if random.random() < FLAKY_ERROR_RATE:
            raise HTTPException(status_code=500, detail="injected failure")
        return {"status": "ok"}

    @app.post("/api/payment")
    async def api_payment() -> dict:
        if random.random() < PAYMENT_ERROR_RATE:
            PAYMENTS_PROCESSED_TOTAL.labels(outcome="failure").inc()
            raise HTTPException(status_code=500, detail="payment_failed")
        PAYMENTS_PROCESSED_TOTAL.labels(outcome="success").inc()
        return {"status": "ok"}

    @app.get("/healthz")
    async def healthz() -> dict:
        return {"status": "ok"}

    @app.get("/readyz")
    async def readyz(response: Response) -> dict:
        results = await check_all()
        deps = {r.name: {"ok": r.ok, "error": r.error} for r in results}
        if not all(r.ok for r in results):
            response.status_code = 503
            return {"status": "unready", "dependencies": deps}
        return {"status": "ready", "dependencies": deps}

    @app.get("/metrics")
    async def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()
