"""The base of every HiveMind entity, and the fields that its tables add."""

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import partial
from types import MappingProxyType
from typing import Any

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from ovos_bus_client.message import Message

from . import HiveMindConfigEntry, connection_signal
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

VOICE = ("voice_assistant",)
AUDIO = ("media_player", *VOICE)
ALL = ("agent", *AUDIO)

_EMPTY = MappingProxyType({})


@dataclass(frozen=True, kw_only=True)
class BusFields:
    """What an entity asks from the device and reads from its messages."""

    device_types: tuple[str, ...] = ALL
    poll: str | None = None
    # message type -> the value in its data; None changes nothing
    read: Mapping[str, Callable[[dict], Any]] = _EMPTY
    initial: Any = False
    icons: Mapping[Any, str] = _EMPTY  # by value, before `icon`


class HiveMindEntity(Entity):
    """An entity of the device behind one HiveMind connection."""

    # availability follows the connection, and nothing else writes the state of
    # a button or a notify entity, which Home Assistant does not poll by default
    _attr_should_poll = True

    def __init__(self, entry: HiveMindConfigEntry, description) -> None:
        self.entity_description = description
        self.bus = entry.runtime_data.bus
        self._connection_signal = connection_signal(entry)
        self._value = description.initial
        name = entry.data.get("name", "unnamed device").replace(" ", "-")
        self._attr_name = f"{description.name} ({name})"
        self._attr_unique_id = f"{entry.entry_id}-{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=name,
            manufacturer="JarbasAI",
            model="HiveMindBus",
        )

    async def async_added_to_hass(self) -> None:
        refresh = partial(self.async_schedule_update_ha_state, True)
        self.async_on_remove(
            async_dispatcher_connect(self.hass, self._connection_signal, refresh)
        )
        for message_type, read in self.entity_description.read.items():
            self._listen(message_type, partial(self._show, read))
        refresh()

    def _listen(self, message_type: str, handler: Callable[[Message], None]) -> None:
        """Call the handler, on the thread of the client, until the entity is removed."""
        self.bus.on_mycroft(message_type, handler)
        self.async_on_remove(partial(self.bus.remove, message_type, handler))

    def _show(self, read: Callable[[dict], Any], message: Message) -> None:
        value = read(message.data)
        if value is not None:
            self._value = value
            self.schedule_update_ha_state()

    async def async_update(self) -> None:
        if self.available and self.entity_description.poll:
            self._send(self.entity_description.poll)

    def _send(self, message_type: str, data: dict | None = None) -> None:
        _LOGGER.debug("Sending %s %s", message_type, data)
        try:
            self.bus.emit_mycroft(Message(message_type, data))
        except Exception as err:  # the errors of the client and of its websocket
            raise HomeAssistantError(f"Message not sent to HiveMind: {err}") from err

    @property
    def available(self) -> bool:
        return self.bus.handshake_event.is_set()

    @property
    def icon(self) -> str | None:
        return self.entity_description.icons.get(self._value, self.entity_description.icon)


def add_described(
    entity_class: type[HiveMindEntity],
    descriptions: tuple,
    entry: HiveMindConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add one entity for each description that fits the device type of the entry."""
    device_type = entry.data.get("device_type", "voice_assistant")
    async_add_entities(
        entity_class(entry, description)
        for description in descriptions
        if device_type in description.device_types
    )
