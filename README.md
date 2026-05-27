# observability-stack-demo

[![CI](https://github.com/hayesspencer/observability-stack-demo/actions/workflows/ci.yml/badge.svg)](https://github.com/hayesspencer/observability-stack-demo/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A one-command observability stack: a small FastAPI service instrumented with RED metrics, Prometheus scraping it, Grafana with a pre-built service-overview dashboard, Alertmanager with realistic alert rules, and a load generator producing steady traffic. Designed as something an SRE candidate can run, screen-share, and walk through.

## Stack

| Service | Image | Port | Purpose |
|---|---|---|---|
| **demo-app** | (built locally) | `8000` | FastAPI service with intentional, configurable failure modes |
| **redis** | `redis:7-alpine` | `6379` | A real dependency so `/readyz` is meaningful |
| **prometheus** | `prom/prometheus:v2.54.1` | `9090` | Scrapes the app every 5s, evaluates 5 alert rules |
| **alertmanager** | `prom/alertmanager:v0.27.0` | `9093` | Routes firing alerts (log-only receiver for the demo) |
| **grafana** | `grafana/grafana:11.2.0` | `3000` | Auto-provisioned dashboard, anonymous viewer access |
| **load-gen** | `alpine/curl` | — | Drives ~5 req/s of mixed traffic so dashboards aren't empty |

## Quick start

```bash
docker compose up -d --build

open http://localhost:3000   # Grafana (admin/admin, also anonymous viewer)
open http://localhost:9090   # Prometheus
open http://localhost:9093   # Alertmanager
```

In Grafana, the **Demo → demo-app — Service Overview** dashboard auto-loads. Within ~30 seconds you'll see request rate, error rate, p50/p95/p99 latency, in-flight requests, and the payments business metric.

## Demo scenarios

These are the situations a recruiter or hiring manager can ask you to demo, with the exact commands.

### Scenario 1 — `DependencyDown` fires when Redis goes away

```bash
docker compose stop redis
curl -s http://localhost:8000/readyz | jq    # HTTP 503, status: unready
```

Within ~30 seconds, Prometheus transitions `DependencyDown` to `firing` and Alertmanager picks it up:

```bash
curl -s http://localhost:9093/api/v2/alerts | jq '.[] | {labels, annotations, status}'
```

Bring it back:

```bash
docker compose start redis
```

Watch the **Dependency availability** panel flip back to 1.

### Scenario 2 — `HighErrorRate` from injected failures

`/api/flaky` has a configurable error rate (default 10%). Crank it up and the error-rate alert fires after the 1-minute `for:` window:

```bash
FLAKY_ERROR_RATE=0.30 docker compose up -d app
# Wait ~90s, then:
curl -s http://localhost:9090/api/v1/rules | jq '.data.groups[].rules[] | {name, state}'
```

### Scenario 3 — `HighLatencyP95` from a slow endpoint

`/api/slow` has a log-normal latency distribution centered on 500ms. Push the median to 2s and the p95 alert fires:

```bash
SLOW_P50_MS=2000 docker compose up -d app
```

Open the **Latency p50/p95/p99** panel to watch the curves climb in real time.

### Scenario 4 — Filter the dashboard by route

The `route` template variable at the top of the dashboard lets you focus on a single endpoint. Useful when running scenarios 2 or 3 — it isolates the offending endpoint from healthy traffic.

## What this demonstrates

This repo is intended to surface concrete answers to common SRE interview questions:

| Question | Where the answer lives |
|---|---|
| **"How would you instrument a service for monitoring?"** | RED metrics in [`app/src/demo_app/metrics.py`](app/src/demo_app/metrics.py), middleware in [`app/src/demo_app/middleware.py`](app/src/demo_app/middleware.py) |
| **"Why label by `route` instead of `path`?"** | High-cardinality URLs (`/api/users/123`, `/api/users/124`...) blow up Prometheus storage. The middleware records the FastAPI route template instead. |
| **"What's the difference between liveness and readiness?"** | `/healthz` always returns 200 if the process is up; `/readyz` checks Redis ([`deps.py`](app/src/demo_app/deps.py)). Stop Redis and see them diverge. |
| **"How do you alert on SLOs?"** | [`prometheus/rules/demo-app.yml`](prometheus/rules/demo-app.yml) — 5 rules with realistic `for:` windows so alerts don't flap on transient blips. |
| **"What's `histogram_quantile` doing?"** | The latency panel and `HighLatencyP95` rule both use it. Buckets are summed by `(le, route)` before quantile-ing — sum-then-quantile, not the reverse. |
| **"Why won't this alert fire instantly?"** | Each rule has an explicit `for:` duration. Walk through `DependencyDown` (`for: 30s`) — the alert is `pending` for 30s, then transitions to `firing`. |
| **"Inhibit rules?"** | [`alertmanager/alertmanager.yml`](alertmanager/alertmanager.yml) — when `ServiceDown` fires, `HighErrorRate` for the same service is suppressed as a downstream symptom. |

## Project layout

```
.
├── app/                         # FastAPI service (own pyproject.toml + tests + Dockerfile)
│   ├── src/demo_app/
│   │   ├── main.py              # endpoints
│   │   ├── metrics.py           # Prometheus metric definitions
│   │   ├── middleware.py        # RED instrumentation
│   │   └── deps.py              # readiness checks
│   └── tests/                   # pytest suite (9 tests, no Docker required)
├── prometheus/
│   ├── prometheus.yml           # scrape + alerting config
│   └── rules/demo-app.yml       # 5 alert rules
├── alertmanager/alertmanager.yml
├── grafana/
│   ├── provisioning/            # datasource + dashboard loader (no UI clicks needed)
│   └── dashboards/service-overview.json
├── load-gen/run.sh              # weighted-mix traffic generator
└── docker-compose.yml
```

## Development

Iterate on the app without bringing the full stack up:

```bash
cd app
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest                           # 9 tests, no Docker needed
ruff check .
uvicorn demo_app.main:app --reload --port 8000
```

Iterate on Prometheus rules without restarting:

```bash
# After editing prometheus/rules/*.yml
curl -X POST http://localhost:9090/-/reload
```

## Teardown

```bash
docker compose down -v
```

## License

MIT
