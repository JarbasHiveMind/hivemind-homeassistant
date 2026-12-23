"""The Reconnect button against a slow connection."""

import asyncio
import logging
import threading
from unittest.mock import patch

from pytest_homeassistant_custom_component.common import MockConfigEntry
from websocket import WebSocketApp

from custom_components import hivemind

from .fake_bus import FakeHiveBus

DATA = {
    "device_type": "agent",
    "name": "Away",
    "host": "ws://127.0.0.1",
    "port": 5678,
    "access_key": "key",
    "password": "a-Long-Passphrase-Xq7v-2026",
}


async def _setup(hass):
    entry = MockConfigEntry(domain="hivemind", data=DATA)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    return entry


def _press(hass):
    button = next(e for e in hass.states.async_entity_ids("button") if "reconnect" in e)
    return hass.services.async_call(
        "button", "press", {"entity_id": button}, blocking=True
    )


async def _until(condition):
    async with asyncio.timeout(20):
        while not condition():
            await asyncio.sleep(0.1)


async def test_press_during_a_stalled_connect_still_recovers(hass, caplog):
    """close() cannot wake a connect that gets no answer and gives up on it."""
    attempts, stalled, stop = [], threading.Event(), threading.Event()

    def run_forever(app, **kwargs):
        attempts.append(app)
        (stalled if len(attempts) == 1 else stop).wait(60)

    with patch.object(WebSocketApp, "run_forever", run_forever):
        entry = await _setup(hass)
        try:
            await _until(lambda: attempts)
            await _press(hass)
            await _press(hass)  # a second press must not fail or start a second one
            await asyncio.sleep(7)  # past the wait of close() for the worker
            assert len(attempts) == 1
            # one warning for the whole wait, not one for each attempt
            assert [
                r.levelname for r in caplog.records
                if r.name == "custom_components.hivemind.button"
                and r.levelno >= logging.WARNING
            ] == ["WARNING"]

            stalled.set()  # the stalled connect ends at last

            await _until(lambda: len(attempts) > 1)
            await asyncio.sleep(2)
            assert len(attempts) == 2
        finally:
            stalled.set()
            stop.set()
            assert await hass.config_entries.async_unload(entry.entry_id)


async def test_unload_during_a_press_leaves_no_connection(hass):
    fake = FakeHiveBus()
    gates = [threading.Event(), threading.Event()]  # the press, then the unload
    closes, starts = [], []

    def close():
        closes.append(None)
        gates[len(closes) - 1].wait(20)

    fake.close = close
    fake.run_in_thread = lambda: starts.append(None)
    with patch.object(hivemind, "_build_bus", return_value=fake):
        entry = await _setup(hass)

    press = hass.async_create_task(_press(hass))
    await _until(lambda: len(closes) == 1)
    unload = hass.async_create_task(hass.config_entries.async_unload(entry.entry_id))
    await _until(lambda: len(closes) == 2)
    gates[0].set()
    await asyncio.sleep(1)
    gates[1].set()
    assert await unload
    await asyncio.gather(press, return_exceptions=True)

    assert starts == []
