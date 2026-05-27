"""Dependency health checks for /readyz.

Each check returns (ok, error). The pattern is the one missing from the
ANSWERS.md `python/01-http-healthcheck.py` script — an HTTP 200 from the app is
not enough; readiness must verify downstreams.
"""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass

import redis.asyncio as redis_async

from demo_app.metrics import DEPENDENCY_UP

REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")
DEP_TIMEOUT_SECONDS = float(os.environ.get("DEP_TIMEOUT_SECONDS", "1.0"))


@dataclass
class DependencyResult:
    name: str
    ok: bool
    error: str | None = None


async def check_redis() -> DependencyResult:
    client = redis_async.from_url(REDIS_URL, socket_timeout=DEP_TIMEOUT_SECONDS)
    try:
        await asyncio.wait_for(client.ping(), timeout=DEP_TIMEOUT_SECONDS)
    except Exception as exc:
        DEPENDENCY_UP.labels(dependency="redis").set(0)
        return DependencyResult(name="redis", ok=False, error=f"{type(exc).__name__}: {exc}")
    finally:
        await client.aclose()
    DEPENDENCY_UP.labels(dependency="redis").set(1)
    return DependencyResult(name="redis", ok=True)


async def check_all() -> list[DependencyResult]:
    return list(await asyncio.gather(check_redis()))
