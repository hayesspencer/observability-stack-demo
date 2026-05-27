#!/bin/sh
# Drive a steady mix of traffic at the demo-app so dashboards have signal.
# Endpoint mix is weighted toward /api/fast so the dashboards aren't dominated
# by error or slow signal — same shape as a real prod service.

set -eu

TARGET="${TARGET:-http://app:8000}"
RATE_PER_SEC="${RATE_PER_SEC:-5}"
SLEEP_INTERVAL=$(awk "BEGIN{print 1/$RATE_PER_SEC}")

echo "load-gen: target=$TARGET rate=${RATE_PER_SEC}/s"

while true; do
    r=$(awk 'BEGIN{srand();print int(rand()*100)}')
    if [ "$r" -lt 60 ]; then
        curl -fsS -o /dev/null "$TARGET/api/fast" || true
    elif [ "$r" -lt 80 ]; then
        curl -fsS -o /dev/null "$TARGET/api/slow" || true
    elif [ "$r" -lt 95 ]; then
        curl -fsS -o /dev/null "$TARGET/api/flaky" || true
    else
        curl -fsS -o /dev/null -X POST "$TARGET/api/payment" || true
    fi
    sleep "$SLEEP_INTERVAL"
done
