"""Setup and reconnect must not keep a thread waiting for a server that is away."""

import asyncio
import socket
import sys
import traceback

from hivemind_bus_client.message import HiveMessageType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components import hivemind  # noqa: F401 - HA discovers it from the repo root


def _waiting():
    """Threads that wait for a handshake."""
    return sum(
        any(f.name == "wait_for_handshake" for f in traceback.extract_stack(frame))
        for frame in sys._current_frames().values()
    )


async def test_setup_against_a_dead_server_leaves_no_waiting_thread(hass, socket_enabled):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    entry = MockConfigEntry(domain="hivemind", data={
        "device_type": "agent", "name": "Away", "host": "ws://127.0.0.1", "port": port,
        "access_key": "key", "password": "a-Long-Passphrase-Xq7v-2026",
    })
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await asyncio.sleep(9)  # past one handshake wait
    waiting = _waiting()
    assert await hass.config_entries.async_unload(entry.entry_id)

    assert waiting == 0


async def test_reconnect_button_returns_while_the_server_is_away(hass, socket_enabled):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    entry = MockConfigEntry(domain="hivemind", data={
        "device_type": "agent", "name": "Away", "host": "ws://127.0.0.1", "port": port,
        "access_key": "key", "password": "a-Long-Passphrase-Xq7v-2026",
    })
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    button = next(e for e in hass.states.async_entity_ids("button") if "reconnect" in e)

    try:
        async with asyncio.timeout(20):
            await hass.services.async_call(
                "button", "press", {"entity_id": button}, blocking=True
            )
        await asyncio.sleep(9)  # past the one wait that setup makes
        assert _waiting() == 0
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_reconnect_button_does_not_bind_a_second_protocol(hass, socket_enabled):
    """Each extra set of handshake handlers answers the server too, and breaks it."""
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    entry = MockConfigEntry(domain="hivemind", data={
        "device_type": "agent", "name": "Away", "host": "ws://127.0.0.1", "port": port,
        "access_key": "key", "password": "a-Long-Passphrase-Xq7v-2026",
    })
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await asyncio.sleep(1)  # the first connect binds in an executor thread
    emitter = entry.runtime_data.bus.emitter
    button = next(e for e in hass.states.async_entity_ids("button") if "reconnect" in e)

    try:
        bound = len(emitter.listeners(HiveMessageType.HANDSHAKE))
        assert bound  # the first connect did bind its handlers
        await hass.services.async_call(
            "button", "press", {"entity_id": button}, blocking=True
        )
        assert len(emitter.listeners(HiveMessageType.HANDSHAKE)) == bound
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
