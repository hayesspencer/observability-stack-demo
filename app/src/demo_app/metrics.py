"""Prometheus metrics — RED (rate, errors, duration) + saturation gauges.

Naming follows the Prometheus convention (`_total` for counters, `_seconds` for
durations, base unit always). Histograms use the default bucket layout from the
prometheus_client library, which covers ~5ms to ~10s — appropriate for HTTP.
"""

from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

# Request rate + error rate (RED — rate, errors)
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests, labeled by method, route, and status class.",
    labelnames=("method", "route", "status"),
)

# Duration (RED — duration)
HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds, labeled by method and route.",
    labelnames=("method", "route"),
)

# Saturation: how many requests are currently in flight.
HTTP_REQUESTS_IN_FLIGHT = Gauge(
    "http_requests_in_flight",
    "Current number of HTTP requests being served.",
)

# Application-level: payments processed.
# Mirrors the kind of business metric an SRE would alert on alongside infra signals.
PAYMENTS_PROCESSED_TOTAL = Counter(
    "demo_payments_processed_total",
    "Total payment requests processed, labeled by outcome (success|failure).",
    labelnames=("outcome",),
)

# Dependency health for readiness probe and alerting.
DEPENDENCY_UP = Gauge(
    "demo_dependency_up",
    "1 if the dependency is reachable, 0 otherwise.",
    labelnames=("dependency",),
)
