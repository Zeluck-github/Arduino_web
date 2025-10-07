from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from app.config import load_region_definitions
from app.main import app, get_modbus_controller
from app.modbus_controller import ModbusCommunicationError


class FakeModbusController:
    def __init__(self, size: int) -> None:
        self._states = [False] * size
        self.coil_count = size

    def read_states(self) -> list[bool]:
        return list(self._states)

    def write_state(self, coil_index: int, value: bool) -> None:
        self._states[coil_index] = value

    def write_states(self, values: list[bool]) -> None:
        for idx, value in enumerate(values):
            if idx < len(self._states):
                self._states[idx] = value


class FailingModbusController(FakeModbusController):
    def read_states(self) -> list[bool]:  # type: ignore[override]
        raise ModbusCommunicationError("not reachable")

    def write_state(self, coil_index: int, value: bool) -> None:  # type: ignore[override]
        raise ModbusCommunicationError("not reachable")

    def write_states(self, values: list[bool]) -> None:  # type: ignore[override]
        raise ModbusCommunicationError("not reachable")


@contextmanager
def override_controller(controller) -> Iterator[None]:
    app.dependency_overrides[get_modbus_controller] = lambda: controller
    try:
        yield
    finally:
        app.dependency_overrides.pop(get_modbus_controller, None)


@pytest.fixture()
def client() -> Iterator[tuple[TestClient, FakeModbusController]]:
    controller = FakeModbusController(size=len(load_region_definitions()))
    with override_controller(controller):
        with TestClient(app) as test_client:
            yield test_client, controller


def test_list_regions_returns_all_regions(client):
    test_client, controller = client

    response = test_client.get("/api/regions")

    assert response.status_code == 200
    payload = response.json()
    assert isinstance(payload, list)
    assert len(payload) == len(controller.read_states())
    assert all("id" in region and "state" in region for region in payload)


def test_set_region_state_updates_coil(client):
    test_client, controller = client

    response = test_client.post("/api/regions/1", json={"state": True})

    assert response.status_code == 200
    assert controller.read_states()[0] is True
    payload = response.json()
    assert payload["state"] is True


def test_toggle_region_state_switches_value(client):
    test_client, controller = client

    first = test_client.post("/api/regions/1/toggle")
    assert first.status_code == 200
    assert controller.read_states()[0] is True

    second = test_client.post("/api/regions/1/toggle")
    assert second.status_code == 200
    assert controller.read_states()[0] is False


def test_set_all_regions_updates_every_coil(client):
    test_client, controller = client

    response = test_client.post("/api/regions/all", json={"state": True})

    assert response.status_code == 200
    assert all(controller.read_states())
    payload = response.json()
    assert isinstance(payload, list)
    assert all(region["state"] is True for region in payload)


def test_get_unknown_region_returns_404(client):
    test_client, _controller = client
    response = test_client.get("/api/regions/999")
    assert response.status_code == 404


def test_modbus_error_returns_503():
    controller = FailingModbusController(size=len(load_region_definitions()))
    with override_controller(controller):
        with TestClient(app) as test_client:
            response = test_client.get("/api/regions")
    assert response.status_code == 503
