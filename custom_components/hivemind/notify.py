"""Notify: speak a text on the device."""

from dataclasses import dataclass

from homeassistant.components.notify import NotifyEntity, NotifyEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HiveMindConfigEntry
from .entity import AUDIO, BusFields, HiveMindEntity, add_described


@dataclass(frozen=True, kw_only=True)
class HiveMindNotifyDescription(BusFields, NotifyEntityDescription):
    """A way to send a text to the device."""


NOTIFIERS = (
    HiveMindNotifyDescription(
        key="notify", name="Speak", device_types=AUDIO, icon="mdi:robot-outline"
    ),
)


class HiveMindNotifier(HiveMindEntity, NotifyEntity):
    """Speaks a notification."""

    _attr_has_entity_name = True

    async def async_send_message(self, message: str, title: str | None = None) -> None:
        self._send("speak", {"utterance": message})


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HiveMindConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    add_described(HiveMindNotifier, NOTIFIERS, entry, async_add_entities)
