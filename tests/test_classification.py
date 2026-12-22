"""Which error the config flow shows, with the real client against a localhost socket."""

import base64
import hashlib
import json
import socket
import struct
import threading

import pytest

from custom_components.hivemind import config_flow

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def _upgrade(conn):
    head = conn.recv(8192).decode()
    key = next(
        line.split(":", 1)[1].strip() for line in head.split("\r\n")
        if line.lower().startswith("sec-websocket-key")
    )
    accept = base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()
    conn.sendall(
        "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
        f"Connection: Upgrade\r\nSec-WebSocket-Accept: {accept}\r\n\r\n".encode()
    )


def _frame(opcode, data):
    size = bytes([len(data)]) if len(data) < 126 else b"\x7e" + struct.pack("!H", len(data))
    return bytes([0x80 | opcode]) + size + data


def _silent_websocket(conn):
    _upgrade(conn)


def _refuses_the_key(conn):
    """What hivemind-core does for an unknown access key."""
    _upgrade(conn)
    conn.sendall(_frame(8, struct.pack("!H", 1008) + b"invalid api key"))


def _greets_then_stalls(conn):
    """A server that answers, but whose handshake never completes."""
    _upgrade(conn)
    conn.sendall(_frame(1, json.dumps({"msg_type": "hello", "payload": {}}).encode()))


@pytest.fixture
def serve(socket_enabled):
    """Start a localhost server that runs `handle` on each connection."""
    servers, opened = [], []

    def start(handle):
        server = socket.create_server(("127.0.0.1", 0))

        def accept():
            try:
                while True:
                    conn, _ = server.accept()
                    opened.append(conn)
                    if handle:
                        handle(conn)
            except OSError:
                pass

        thread = threading.Thread(target=accept, daemon=True)
        thread.start()
        servers.append((server, thread))
        return server.getsockname()[1]

    yield start
    for server, thread in servers:
        server.shutdown(socket.SHUT_RDWR)  # close() alone does not wake accept()
        thread.join()
        server.close()
    for conn in opened:
        conn.close()


async def _error(hass, port):
    return await config_flow.validate_connection(hass, {
        "host": "ws://127.0.0.1", "port": port, "access_key": "key",
        "password": "a-Long-Passphrase-Xq7v-2026", "name": "x",
    })


async def test_closed_port_is_cannot_connect(hass, socket_enabled):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    assert await _error(hass, port) == "cannot_connect"


@pytest.mark.parametrize("handle", [None, _silent_websocket], ids=["tcp", "websocket"])
async def test_silent_server_is_cannot_connect(hass, serve, handle):
    assert await _error(hass, serve(handle)) == "cannot_connect"


@pytest.mark.parametrize("handle", [_refuses_the_key, _greets_then_stalls])
async def test_server_that_answers_is_invalid_auth(hass, serve, handle):
    assert await _error(hass, serve(handle)) == "invalid_auth"
