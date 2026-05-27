"""Endpoint smoke tests + readyz behavior with mocked dependencies."""

from __future__ import annotations


def test_fast_returns_ok(client):
    r = client.get("/api/fast")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_slow_returns_ok(client):
    r = client.get("/api/slow")
    assert r.status_code == 200
    assert "delay_ms" in r.json()


def test_healthz_always_ok(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_readyz_returns_503_when_redis_down(client, redis_down):
    r = client.get("/readyz")
    assert r.status_code == 503
    body = r.json()
    assert body["status"] == "unready"
    assert body["dependencies"]["redis"]["ok"] is False


def test_readyz_returns_200_when_redis_up(client, redis_up):
    r = client.get("/readyz")
    assert r.status_code == 200
    assert r.json()["status"] == "ready"


def test_metrics_endpoint_returns_prometheus_exposition(client):
    # Drive a couple of requests so counters are populated.
    client.get("/api/fast")
    client.get("/api/fast")
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "text/plain" in r.headers["content-type"]
    body = r.text
    # The four metrics we care most about must be exposed.
    assert "http_requests_total" in body
    assert "http_request_duration_seconds" in body
    assert "http_requests_in_flight" in body
    assert "demo_payments_processed_total" in body or "demo_dependency_up" in body
