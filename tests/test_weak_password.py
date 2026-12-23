"""A password that a server does not take must say so, and not retry for ever."""

import asyncio
import struct

from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components import hivemind  # noqa: F401 - HA discovers it from the repo root
from custom_components.hivemind import config_flow

from .test_classification import _frame, _upgrade, serve  # noqa: F401 - fixture

WEAK = "abc123"


def _refuses_the_weak_password(conn):
    """What hivemind-core does for a weak password."""
    _upgrade(conn)
    conn.sendall(_frame(8, struct.pack("!H", 1008) + b"password below strength policy"))


def _data(port):
    return {"host": "ws://127.0.0.1", "port": port, "access_key": "key",
            "password": WEAK, "name": "Old", "device_type": "agent"}


async def test_the_config_flow_says_the_password_is_weak(hass, serve):  # noqa: F811
    port = serve(_refuses_the_weak_password)
    assert await config_flow.validate_connection(hass, _data(port)) == "weak_password"


async def test_the_entry_says_so_and_does_not_promise_a_retry(hass, serve, caplog):  # noqa: F811
    connects = []

    def counted(conn):
        connects.append(conn)
        _refuses_the_weak_password(conn)

    entry = MockConfigEntry(domain="hivemind", data=_data(serve(counted)))
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    issue = ("hivemind", f"weak_password_{entry.entry_id}")
    try:
        async with asyncio.timeout(20):
            while issue not in ir.async_get(hass).issues:
                await asyncio.sleep(0.1)
        await asyncio.sleep(1)
        seen = len(connects)
        await asyncio.sleep(15)  # several waits of a client that still retries
        assert len(connects) == seen
        assert "refused the connection: HiveMind refused" in caplog.text
        assert "will retry" not in caplog.text
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
    assert issue not in ir.async_get(hass).issues
