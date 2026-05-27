"""ASGI middleware that records RED metrics for every request.

We record the *route template* (e.g. `/api/users/{id}`) rather than the raw path,
so high-cardinality URLs (`/api/users/123`, `/api/users/124`, ...) don't blow up
Prometheus storage — a real-world gotcha worth talking through in interviews.
"""

from __future__ import annotations

import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from demo_app.metrics import (
    HTTP_REQUEST_DURATION_SECONDS,
    HTTP_REQUESTS_IN_FLIGHT,
    HTTP_REQUESTS_TOTAL,
)


def _status_class(status_code: int) -> str:
    """Bucket statuses into 2xx/3xx/4xx/5xx to keep label cardinality bounded."""
    return f"{status_code // 100}xx"


def _route_template(request: Request) -> str:
    """Return the route template (FastAPI/Starlette path) instead of the raw URL."""
    route = request.scope.get("route")
    if route is not None and hasattr(route, "path"):
        return route.path
    return request.url.path


_EXCLUDED_PATHS = {"/metrics"}


class PrometheusMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        if request.url.path in _EXCLUDED_PATHS:
            return await call_next(request)
        HTTP_REQUESTS_IN_FLIGHT.inc()
        start = time.perf_counter()
        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception:
            status_code = 500
            raise
        finally:
            elapsed = time.perf_counter() - start
            route = _route_template(request)
            HTTP_REQUESTS_TOTAL.labels(
                method=request.method,
                route=route,
                status=_status_class(status_code),
            ).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=request.method,
                route=route,
            ).observe(elapsed)
            HTTP_REQUESTS_IN_FLIGHT.dec()
        return response
