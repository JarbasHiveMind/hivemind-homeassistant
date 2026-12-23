"""The HiveMind integration."""

import asyncio
import hashlib
import logging
import os
from collections.abc import Callable
from dataclasses import dataclass

from hivemind_bus_client.client import HiveMessageBusClient
from hivemind_bus_client.identity import NodeIdentity
from hivemind_bus_client.message import HiveMessageType
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from json_database import JsonStorage
from ovos_utils.fakebus import FakeBus
from poorman_handshake.symmetric.strength import (
    WeakPasswordError,
    check_password_strength,
)

from .const import DOMAIN, USER_AGENT

_LOGGER = logging.getLogger(__name__)


@dataclass
class HiveMindData:
    """Runtime data stored on the config entry."""

    bus: HiveMessageBusClient
    reconnect: asyncio.Task | None = None


type HiveMindConfigEntry = ConfigEntry[HiveMindData]


def _platforms(device_type: str) -> list[str]:
    """Platforms to set up for a given device type."""
    domains = ["binary_sensor", "button", "switch"]
    if device_type in ("voice_assistant", "media_player"):
        domains += ["notify", "media_player"]
        if device_type == "voice_assistant":
            domains += ["select", "sensor"]
    return domains


def _identity_path(hass: HomeAssistant, access_key: str) -> str:
    """Persistent identity file for a given access key.

    The node identity (and the RSA key written alongside it) must live in a
    writable, persistent location that is *not* the integration's install
    directory — that directory can be read-only and is wiped on upgrade.

    The path is keyed by the access key (not the config entry id) so the
    config-flow validation and the runtime connection share one identity, and
    therefore one Noise static key. A hub that pins the first static key it sees
    per access key would otherwise pin whatever key validation used and lock the
    real connection out. The access key is hashed only to keep it filesystem
    safe; it is not a secret store.
    """
    slug = hashlib.sha256(access_key.encode()).hexdigest()[:16]
    return hass.config.path(DOMAIN, slug, "_identity.json")


def _build_bus(identity_file: str, data: dict) -> HiveMessageBusClient:
    """Construct the HiveMind bus client.

    Runs in an executor thread: ``JsonStorage`` and ``HiveMessageBusClient``
    both touch the filesystem (reading the identity, generating the RSA key),
    which must never happen on the event loop.
    """
    os.makedirs(os.path.dirname(identity_file), exist_ok=True)

    key = data["access_key"]
    password = data["password"]
    host = data["host"]
    port = data.get("port", 5678)
    self_signed = data.get("allow_self_signed", False)

    # explicitly pass a FakeBus so we keep a stable "default" session instead of
    # letting HiveMind assign a random session_id per (re)connection
    ovos_bus = FakeBus()
    ovos_bus.session_id = data.get("session_id", "default")

    # one identity, fully configured, then handed to the client — previously a
    # second, unconfigured NodeIdentity was passed, discarding site_id et al.
    identity = NodeIdentity(JsonStorage(identity_file))
    identity.access_key = key
    identity.password = password
    identity.site_id = data.get("site_id", "unknown")
    identity.name = data.get("name", "Home Assistant")

    return HiveMessageBusClient(
        key=key,
        password=password,
        port=port,
        host=host,
        useragent=USER_AGENT,
        self_signed=self_signed,
        internal_bus=ovos_bus,
        identity=identity,
    )


def _connect(
    bus: HiveMessageBusClient,
    site_id: str | None = None,
    handshake_max_retries: int | None = None,
) -> None:
    """Open the connection, binding the client's own internal bus.

    ``connect()`` binds a throwaway internal bus by default, so inbound BUS
    messages land on a bus nobody listens to — the ``on_mycroft`` handlers the
    entities register live on ``bus.internal_bus``. Passing that same bus is what
    routes replies (listener state, speak status, service alive/ready) back to
    the entities, and keeps the pinned "default" session across reconnects.

    ``handshake_max_retries`` bounds the handshake wait ``connect()`` performs
    internally; ``None`` blocks the calling thread until the handshake, which
    never comes while the server is away, not even after ``close()``. The wait
    is not what reconnects: the client's own worker does that until it closes.
    """
    bus.connect(
        bus.internal_bus,
        site_id=site_id,
        handshake_max_retries=handshake_max_retries,
    )


def _watch_for_weak_password(
    bus: HiveMessageBusClient, password: str, report: Callable[[], None]
) -> None:
    """Call ``report`` when the server or the client refuses a weak password.

    The server says so when it closes the connection. With a protocol 2 server
    the client refuses the handshake itself, only logs that, and tries again.
    """

    def refused(reason: str) -> None:
        if "password below strength" in reason:
            report()

    def offered(message) -> None:
        offer = message.payload
        if not offer.get("password") or offer.get("max_protocol_version", 1) >= 3:
            return
        if os.environ.get("HIVEMIND_DISABLE_PASSWORD_STRENGTH_CHECK"):
            return
        try:
            check_password_strength(password, 40)  # the minimum of the client
        except WeakPasswordError:
            report()

    bus.emitter.on("auth_rejected", refused)
    bus.on(HiveMessageType.HANDSHAKE, offered)


async def get_bus(hass: HomeAssistant, entry: ConfigEntry) -> HiveMessageBusClient:
    """Build the bus client off the event loop."""
    return await hass.async_add_executor_job(
        _build_bus, _identity_path(hass, entry.data["access_key"]), dict(entry.data)
    )


async def async_setup_entry(hass: HomeAssistant, entry: HiveMindConfigEntry) -> bool:
    """Set up HiveMind from a config entry."""
    bus = await get_bus(hass, entry)
    entry.runtime_data = HiveMindData(bus=bus)
    # kept for backwards compatibility with platform setup code
    entry.hm_bus = bus
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = entry

    @callback
    def _weak_password() -> None:
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"weak_password_{entry.entry_id}",
            is_fixable=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key="weak_password",
            translation_placeholders={"name": entry.title},
        )
        hass.async_add_executor_job(bus.close)  # no retry can succeed

    _watch_for_weak_password(
        bus,
        entry.data["password"],
        lambda: hass.loop.call_soon_threadsafe(_weak_password),
    )

    async def _connect_later() -> None:
        try:
            await hass.async_add_executor_job(_connect, bus, None, 0)
            _LOGGER.info("Connected to HiveMind bus")
        except Exception as err:  # noqa: BLE001 - connect() retries internally
            _LOGGER.warning(
                "Initial HiveMind connection failed, will retry in background: %s",
                err,
            )

    hass.loop.create_task(_connect_later())

    await hass.config_entries.async_forward_entry_setups(
        entry, _platforms(entry.data.get("device_type", "voice_assistant"))
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HiveMindConfigEntry) -> bool:
    """Tear down the entry: unload platforms and close the bus connection."""
    platforms = _platforms(entry.data.get("device_type", "voice_assistant"))
    unloaded = await hass.config_entries.async_unload_platforms(entry, platforms)
    if unloaded:
        data = entry.runtime_data
        if data.reconnect:
            data.reconnect.cancel()  # it must not start after the close
        bus = data.bus
        await hass.async_add_executor_job(bus.close)
        ir.async_delete_issue(hass, DOMAIN, f"weak_password_{entry.entry_id}")
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unloaded
