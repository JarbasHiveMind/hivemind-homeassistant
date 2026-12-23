"""The HiveMind integration."""

import asyncio
import hashlib
import logging
import os
from dataclasses import dataclass

from hivemind_bus_client.client import HiveMessageBusClient
from hivemind_bus_client.identity import NodeIdentity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send, dispatcher_send
from json_database import JsonStorage
from ovos_utils.fakebus import FakeBus

from .const import DOMAIN, USER_AGENT

_LOGGER = logging.getLogger(__name__)

_HANDSHAKE_SECONDS = 15


@dataclass
class HiveMindData:
    """Runtime data stored on the config entry."""

    bus: HiveMessageBusClient
    reconnect: asyncio.Task | None = None


type HiveMindConfigEntry = ConfigEntry[HiveMindData]


def connection_signal(entry: HiveMindConfigEntry) -> str:
    """The dispatcher signal for a lost or a new connection of the entry."""
    return f"{DOMAIN}_connection_{entry.entry_id}"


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
    therefore one Noise static key. A server that pins the first static key of
    an access key would otherwise lock the real connection out. The hash only
    makes the access key safe as a folder name.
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


async def get_bus(hass: HomeAssistant, entry: ConfigEntry) -> HiveMessageBusClient:
    """Build the bus client off the event loop."""
    return await hass.async_add_executor_job(
        _build_bus, _identity_path(hass, entry.data["access_key"]), dict(entry.data)
    )


async def async_migrate_entry(hass: HomeAssistant, entry: HiveMindConfigEntry) -> bool:
    """Build the IDs from the entry: before version 2, equal names shared them."""
    if entry.version > 2:
        return False  # from a later version of the integration
    if entry.version < 2:
        name = entry.data.get("name", "unnamed device").replace(" ", "-")
        site_id = entry.data.get("site_id", "unknown")
        suffix = f"-{name}-{site_id}".replace(" ", "")

        @callback
        def _new_id(entity: er.RegistryEntry) -> dict[str, str] | None:
            if not entity.unique_id.startswith("hm-"):
                return None  # done by a migration that did not reach its end
            key = entity.unique_id.removeprefix("hm-").removesuffix(suffix)
            return {"new_unique_id": f"{entry.entry_id}-{key}"}

        await er.async_migrate_entries(hass, entry.entry_id, _new_id)
        devices = dr.async_get(hass)
        entries = hass.config_entries.async_entries(DOMAIN)
        migrated = {(DOMAIN, other.entry_id) for other in entries}
        for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
            # an older Home Assistant shares a device of two entries: the first keeps it
            if not device.identifiers & migrated:
                devices.async_update_device(
                    device.id, new_identifiers={(DOMAIN, entry.entry_id)}
                )
                break  # one entry has one device
        hass.config_entries.async_update_entry(entry, version=2)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: HiveMindConfigEntry) -> bool:
    """Set up HiveMind from a config entry."""
    bus = await get_bus(hass, entry)
    entry.runtime_data = HiveMindData(bus=bus)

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

    def _refused(reason: str) -> None:
        if "password below strength" in reason:  # said by the server
            hass.loop.call_soon_threadsafe(_weak_password)

    bus.emitter.on("auth_rejected", _refused)

    waiting: asyncio.Task | None = None

    async def _show_connection() -> None:
        # not a wait in an executor thread, which would delay a shutdown
        for _ in range(_HANDSHAKE_SECONDS * 4):
            if bus.handshake_event.is_set():
                async_dispatcher_send(hass, connection_signal(entry))
                return
            await asyncio.sleep(0.25)

    @callback
    def _opened() -> None:
        nonlocal waiting
        if waiting:
            waiting.cancel()
        waiting = entry.async_create_background_task(
            hass, _show_connection(), "hivemind handshake"
        )

    # on the thread of the client; "open" comes before the handshake
    bus.emitter.on("open", lambda: hass.loop.call_soon_threadsafe(_opened))
    bus.emitter.on("close", lambda: dispatcher_send(hass, connection_signal(entry)))

    async def _connect_later() -> None:
        try:
            await hass.async_add_executor_job(_connect, bus, None, 0)
            _LOGGER.info("Connected to HiveMind bus")
        except ConnectionRefusedError as err:  # raised by the client, not the OS
            _LOGGER.error("HiveMind refused the connection: %s", err)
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
        await hass.async_add_executor_job(data.bus.close)
        ir.async_delete_issue(hass, DOMAIN, f"weak_password_{entry.entry_id}")
    return unloaded
