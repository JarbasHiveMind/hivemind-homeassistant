"""Switches: SSH, volume mute, microphone mute and sleep mode."""

from dataclasses import dataclass

from homeassistant.components.switch import (
    SwitchDeviceClass,
    SwitchEntity,
    SwitchEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HiveMindConfigEntry
from .entity import AUDIO, VOICE, BusFields, HiveMindEntity, add_described


@dataclass(frozen=True, kw_only=True)
class HiveMindSwitchDescription(BusFields, SwitchEntityDescription):
    """A switch, and the messages that turn it on and off."""

    device_class: SwitchDeviceClass = SwitchDeviceClass.SWITCH
    turn_on: str
    turn_off: str


# The client shows each message that it sends to its own handlers too, so a
# switch that reads its own command changes at once.
SWITCHES = (
    HiveMindSwitchDescription(
        key="ssh-switch",
        name="SSH Service",
        poll="system.ssh.status",
        read={
            "system.ssh.status.response": lambda data: data.get("enabled", False),
            "system.ssh.enabled": lambda data: True,
            "system.ssh.disabled": lambda data: False,
        },
        turn_on="system.ssh.enable",
        turn_off="system.ssh.disable",
        icon="mdi:remote-desktop",
    ),
    HiveMindSwitchDescription(
        key="volume-mute-switch",
        name="Volume Mute",
        device_types=AUDIO,
        poll="mycroft.volume.get",
        read={
            "mycroft.volume.get.response": lambda data: data.get("muted", False),
            "mycroft.volume.mute": lambda data: True,
            "mycroft.volume.unmute": lambda data: False,
        },
        turn_on="mycroft.volume.mute",
        turn_off="mycroft.volume.unmute",
        icons={True: "mdi:volume-mute", False: "mdi:volume-high"},
    ),
    HiveMindSwitchDescription(
        key="mic-mute-switch",
        name="Microphone Mute",
        device_types=VOICE,
        poll="mycroft.mic.get_status",
        read={"mycroft.mic.get_status.response": lambda data: data.get("muted", False)},
        turn_on="mycroft.mic.mute",
        turn_off="mycroft.mic.unmute",
        icons={True: "mdi:microphone-off", False: "mdi:microphone"},
    ),
    HiveMindSwitchDescription(
        key="sleep-switch",
        name="Sleep Mode",
        device_types=VOICE,
        poll="recognizer_loop:state.get",
        read={
            "recognizer_loop:state": lambda data: data.get("state") == "sleeping",
            "recognizer_loop:sleep": lambda data: True,
            "recognizer_loop:wake_up": lambda data: False,
            "recognizer_loop:awoken": lambda data: False,
        },
        turn_on="recognizer_loop:sleep",
        turn_off="recognizer_loop:wake_up",
        icons={True: "mdi:sleep", False: "mdi:sleep-off"},
    ),
)


class HiveMindSwitch(HiveMindEntity, SwitchEntity):
    """A setting of the device that is on or off."""

    @property
    def is_on(self) -> bool:
        return self._value

    async def async_turn_on(self, **kwargs) -> None:
        self._send(self.entity_description.turn_on)

    async def async_turn_off(self, **kwargs) -> None:
        self._send(self.entity_description.turn_off)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HiveMindConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    add_described(HiveMindSwitch, SWITCHES, entry, async_add_entities)
