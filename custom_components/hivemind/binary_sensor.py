"""Binary sensors: the connection, speech, and the health of each OVOS service."""

from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HiveMindConfigEntry
from .entity import ALL, AUDIO, VOICE, BusFields, HiveMindEntity, add_described


@dataclass(frozen=True, kw_only=True)
class HiveMindBinarySensorDescription(BusFields, BinarySensorEntityDescription):
    """A binary sensor that reads its state from bus messages."""


CONNECTION = HiveMindBinarySensorDescription(
    key="connection-status",
    name="Connection Status",
    device_class=BinarySensorDeviceClass.CONNECTIVITY,
)

# service, name, device types
SERVICES = (
    ("PHAL", "ovos-PHAL", ALL),
    ("audio", "ovos-audio", AUDIO),
    ("skills", "ovos-core", VOICE),
    ("voice", "ovos-listener", VOICE),
    ("gui_service", "ovos-gui", VOICE),
)

BINARY_SENSORS = (
    HiveMindBinarySensorDescription(
        key="speaking-status",
        name="Speaking",
        device_types=AUDIO,
        device_class=BinarySensorDeviceClass.RUNNING,
        poll="mycroft.audio.speak.status",
        read={"mycroft.audio.is_speaking": lambda data: data.get("speaking", False)},
        icons={True: "mdi:account-voice", False: "mdi:account-voice-off"},
    ),
    *(
        HiveMindBinarySensorDescription(
            key=f"{check}-sensor-{service}",
            name=f"{name} {check.capitalize()}",
            device_types=device_types,
            device_class=BinarySensorDeviceClass.RUNNING,
            poll=f"mycroft.{service}.is_{check}",
            read={
                f"mycroft.{service}.is_{check}.response":
                    lambda data: data.get("status", False)
            },
            icons={True: "mdi:check-circle", False: "mdi:alert-circle"},
        )
        for service, name, device_types in SERVICES
        for check in ("alive", "ready")
    ),
)


class HiveMindBinarySensor(HiveMindEntity, BinarySensorEntity):
    """A state that the device reports."""

    @property
    def is_on(self) -> bool:
        return self._value


class HiveMindConnectionSensor(HiveMindEntity, BinarySensorEntity):
    """The connection itself, so it is also available without one."""

    available = True

    @property
    def is_on(self) -> bool:
        return self.bus.handshake_event.is_set()

    @property
    def icon(self) -> str:
        return "mdi:lan-connect" if self.is_on else "mdi:lan-disconnect"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HiveMindConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([HiveMindConnectionSensor(entry, CONNECTION)])
    add_described(HiveMindBinarySensor, BINARY_SENSORS, entry, async_add_entities)
