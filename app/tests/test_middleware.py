"""Test that the Prometheus middleware records what we expect.

Notably: route templates (not raw URLs) and 5xx are bucketed into a 5xx label.
"""

from __future__ import annotations


def _count_for(metrics_body: str, metric: str, **labels: str) -> float:
    """Find `metric{labels...} N` lines and sum N."""
    label_parts = [f'{k}="{v}"' for k, v in labels.items()]
    total = 0.0
    for line in metrics_body.splitlines():
        if not line.startswith(metric):
            continue
        if not all(lp in line for lp in label_parts):
            continue
        try:
            total += float(line.rsplit(" ", 1)[1])
        except (ValueError, IndexError):
            continue
    return total


def test_2xx_recorded_with_route_template(client):
    client.get("/api/fast")
    body = client.get("/metrics").text
    n = _count_for(body, "http_requests_total", route="/api/fast", status="2xx")
    assert n >= 1


def test_5xx_recorded_when_handler_raises(client):
    # /api/flaky has injected 500s, but rate is random — force determinism via env.
    # Easiest path: hit it many times; with default 10% rate, 5xx will appear.
    for _ in range(200):
        client.get("/api/flaky")
    body = client.get("/metrics").text
    n_5xx = _count_for(body, "http_requests_total", route="/api/flaky", status="5xx")
    n_2xx = _count_for(body, "http_requests_total", route="/api/flaky", status="2xx")
    assert n_5xx >= 1, "expected at least one 5xx in 200 hits at 10% error rate"
    assert n_2xx >= 1


def test_in_flight_returns_to_zero(client):
    for _ in range(5):
        client.get("/api/fast")
    body = client.get("/metrics").text
    for line in body.splitlines():
        if line.startswith("http_requests_in_flight ") and not line.startswith("#"):
            assert float(line.split()[1]) == 0.0
            return
    raise AssertionError("http_requests_in_flight not found in /metrics output")
