"""Buttons: reconnect, and commands for the device."""

import asyncio
import itertools
import logging
from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HiveMindConfigEntry
from .entity import VOICE, BusFields, HiveMindEntity, add_described

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class HiveMindButtonDescription(BusFields, ButtonEntityDescription):
    """A button, and the message that it sends."""

    message: str = ""


RECONNECT = HiveMindButtonDescription(
    key="reconnect-button", name="Reconnect to HiveMind", icon="mdi:dots-hexagon"
)

BUTTONS = (
    HiveMindButtonDescription(
        key="stop-button",
        name="Stop",
        message="mycroft.stop",
        icon="mdi:stop-circle",
    ),
    HiveMindButtonDescription(
        key="reboot-button",
        name="Reboot Device",
        message="system.reboot",
        icon="mdi:restart-alert",
    ),
    HiveMindButtonDescription(
        key="restart-button",
        name="Restart OVOS",
        message="system.mycroft.service.restart",
        icon="mdi:restart",
    ),
    HiveMindButtonDescription(
        key="shutdown-button",
        name="Shutdown Device",
        message="system.shutdown",
        icon="mdi:power",
    ),
    HiveMindButtonDescription(
        key="listen-button",
        name="Start Listening",
        device_types=VOICE,
        message="mycroft.mic.listen",
        icon="mdi:microphone",
    ),
)


class HiveMindButton(HiveMindEntity, ButtonEntity):
    """Sends one message to the device."""

    async def async_press(self) -> None:
        self._send(self.entity_description.message)


class HiveMindConnectionButton(HiveMindEntity, ButtonEntity):
    """Reconnects, so it is also available without a connection."""

    available = True

    async def async_press(self) -> None:
        """Reconnect to HiveMind. A press during a reconnect changes nothing."""
        entry = self.platform.config_entry
        data = entry.runtime_data
        if data.reconnect and not data.reconnect.done():
            return
        data.reconnect = entry.async_create_background_task(
            self.hass, self._reconnect(), "hivemind reconnect"
        )

    async def _reconnect(self) -> None:
        """Replace the socket and keep the bound protocol.

        ``connect()`` again would bind a second protocol, and each one answers
        the server's handshake messages.
        """
        await self.hass.async_add_executor_job(self.bus.close)
        for attempt in itertools.count():
            self.bus.client = self.bus.create_client()
            try:
                self.bus.run_in_thread()
                return
            except RuntimeError:
                # close() gives up on a worker in a connect that gets no
                # answer. It ends with that connect.
                if attempt == 0:
                    _LOGGER.warning(
                        "HiveMind does not answer. Waiting for the last "
                        "connection attempt to end before reconnecting"
                    )
                await asyncio.sleep(1)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HiveMindConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([HiveMindConnectionButton(entry, RECONNECT)])
    add_described(HiveMindButton, BUTTONS, entry, async_add_entities)
