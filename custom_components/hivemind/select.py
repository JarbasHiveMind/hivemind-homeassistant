"""Select: how the listener waits for speech."""

from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HiveMindConfigEntry
from .entity import VOICE, BusFields, HiveMindEntity, add_described


@dataclass(frozen=True, kw_only=True)
class HiveMindSelectDescription(BusFields, SelectEntityDescription):
    """A choice, and the message and field that set it."""

    set_message: str
    set_field: str


def _listening_mode(data: dict) -> str | None:
    mode = data.get("mode", "wakeword")
    return None if mode == "sleeping" else mode  # the mode comes back after the sleep


SELECTS = (
    HiveMindSelectDescription(
        key="listen-mode",
        name="Listening Mode",
        device_types=VOICE,
        options=["wakeword", "continuous", "hybrid"],
        initial="wakeword",
        poll="recognizer_loop:state.get",
        read={"recognizer_loop:state": _listening_mode},
        set_message="recognizer_loop:state.set",
        set_field="mode",
        icon="mdi:microphone-message",
        icons={
            "hybrid": "mdi:microphone-plus",
            "continuous": "mdi:microphone-settings",
        },
    ),
)


class HiveMindSelect(HiveMindEntity, SelectEntity):
    """A setting of the device with some options."""

    @property
    def current_option(self) -> str:
        return self._value

    async def async_select_option(self, option: str) -> None:
        description = self.entity_description
        self._send(description.set_message, {description.set_field: option})


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HiveMindConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    add_described(HiveMindSelect, SELECTS, entry, async_add_entities)
