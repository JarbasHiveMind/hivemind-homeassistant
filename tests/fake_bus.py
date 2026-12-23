"""A fake HiveMessageBusClient for tests that need no real server.

It records emitted messages and lets a test fire bus events into the handlers
the entities registered, so entity state logic can be exercised deterministically.
"""

import threading

from hivemind_bus_client.message import HiveMessage, HiveMessageType
from ovos_bus_client.message import Message
from pyee import EventEmitter


class FakeHiveBus:
    """Drop-in stand-in for HiveMessageBusClient (the bits the integration uses)."""

    def __init__(self, *, connected: bool = True) -> None:
        self.handshake_event = threading.Event()
        self.connected_event = threading.Event()
        # whether a later connect() call is allowed to complete the handshake
        self._connectable = connected
        if connected:
            self.handshake_event.set()
            self.connected_event.set()
        self._host = "ws://testserver"
        self.site_id = "test"
        # the real client exposes the pinned internal bus that connect() binds
        self.internal_bus = self
        self.protocol = object()
        self.crypto_key = b"k"
        self.handlers: dict[str, list] = {}
        self.emitted: list = []
        self.emitter = EventEmitter()

    # -- registration ---------------------------------------------------------
    def on_mycroft(self, event: str, handler) -> None:
        self.handlers.setdefault(event, []).append(handler)

    def remove(self, event: str, handler) -> None:
        if handler in self.handlers.get(event, []):
            self.handlers[event].remove(handler)

    # -- emission -------------------------------------------------------------
    def emit_mycroft(self, message) -> None:
        self.emit(HiveMessage(HiveMessageType.BUS, message))

    def emit(self, message) -> None:
        self.emitted.append(message.payload)
        # the real client shows each message to its own handlers first
        self.inject(message.payload.msg_type, message.payload.data)

    # -- lifecycle ------------------------------------------------------------
    def connect(self, *args, **kwargs) -> None:
        if self._connectable:
            self.handshake_event.set()
            self.connected_event.set()

    def create_client(self) -> None:
        return None

    def run_in_thread(self) -> None:
        self.connect()

    def close(self) -> None:
        self.handshake_event.clear()
        self.connected_event.clear()

    def wait_for_handshake(self, timeout: float = 0) -> bool:
        return self.handshake_event.is_set()

    # -- test helpers ---------------------------------------------------------
    def inject(self, event: str, data: dict | None = None) -> None:
        """Fire a bus event into every handler registered for it."""
        for handler in list(self.handlers.get(event, [])):
            handler(Message(event, data or {}))

    def handler_count(self, event: str) -> int:
        return len(self.handlers.get(event, []))
