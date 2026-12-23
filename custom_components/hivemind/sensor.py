"""Sensor: the state of the listener."""

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HiveMindConfigEntry
from .entity import VOICE, BusFields, HiveMindEntity, add_described


@dataclass(frozen=True, kw_only=True)
class HiveMindSensorDescription(BusFields, SensorEntityDescription):
    """A sensor that reads its state from bus messages."""


SENSORS = (
    HiveMindSensorDescription(
        key="listen-state",
        name="Listen State",
        device_types=VOICE,
        device_class=SensorDeviceClass.ENUM,
        options=[
            "wakeword", "continuous", "recording", "sleeping", "wake_up",
            "confirmation", "before_cmd", "in_cmd", "after_cmd",
        ],
        initial="wakeword",
        poll="recognizer_loop:state.get",
        read={
            "recognizer_loop:state": lambda data: data.get("state", "wakeword"),
            "recognizer_loop:sleep": lambda data: "sleeping",
            "recognizer_loop:awoken": lambda data: "wake_up",
        },
        icon="mdi:music-box",
        icons={
            "continuous": "mdi:microphone-settings",
            "sleeping": "mdi:sleep",
            "wakeword": "mdi:microphone-message",
            "recording": "mdi:record-rec",
            "before_cmd": "mdi:chat-sleep",
            "in_cmd": "mdi:chat-processing",
            "after_cmd": "mdi:chat",
            "wake_up": "mdi:chat-alert",
        },
    ),
)


class HiveMindSensor(HiveMindEntity, SensorEntity):
    """A value that the device reports."""

    @property
    def native_value(self) -> str:
        return self._value


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HiveMindConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    add_described(HiveMindSensor, SENSORS, entry, async_add_entities)
