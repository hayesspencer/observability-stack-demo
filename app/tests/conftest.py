"""Shared fixtures. We stub the Redis dependency check so app tests don't need a live broker."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from demo_app import deps, main


@pytest.fixture
def redis_up(monkeypatch):
    async def _ok():
        return deps.DependencyResult(name="redis", ok=True)
    monkeypatch.setattr(deps, "check_redis", _ok)
    yield


@pytest.fixture
def redis_down(monkeypatch):
    async def _down():
        return deps.DependencyResult(name="redis", ok=False, error="ConnectionError: refused")
    monkeypatch.setattr(deps, "check_redis", _down)
    yield


@pytest.fixture
def client():
    return TestClient(main.create_app())
