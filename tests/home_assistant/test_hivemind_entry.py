"""The integration inside a running Home Assistant, against a real hivemind-core server.

The container of https://github.com/OpenVoiceOS/ha-testbed loads the integration. The server runs
here, and each test reads the result at the server.
"""
import json
import os
import time
import urllib.request

import pytest

if "TESTBED_HA" not in os.environ:
    pytest.skip("needs the ha-testbed container", allow_module_level=True)

from hivescope.topology import TopologyBuilder

HA = os.environ["TESTBED_HA"]
CONTROL = os.environ["TESTBED_CONTROL"]
RUNNER = os.environ.get("TESTBED_RUNNER", "127.0.0.1")  # this computer, seen from the container
KEY = "ha-key"
PASSWORD = "SAT-e2e-Xq7v-Long-Passphrase-2026-hivemind"
FLOWS = "/api/config/config_entries/flow"


def http(url, body=None, token="", method=None):
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    data = None if body is None else json.dumps(body).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data, headers, method=method), timeout=60) as reply:
        return json.load(reply)


def eventually(check, seconds=20):
    end = time.monotonic() + seconds
    while not (result := check()) and time.monotonic() < end:
        time.sleep(0.1)
    return result


@pytest.fixture(scope="module")
def token():
    return http(CONTROL + "/token")["token"]


@pytest.fixture
def server():
    builder = TopologyBuilder()
    master = builder.add_master("M0", use_loopback=True)
    # the integration uses the "default" session, which hivemind-core allows only to an admin
    master.register_satellite(KEY, password=PASSWORD, is_admin=True, allowed_types=["speak", "mycroft.stop"])
    builder.start_all()
    yield master
    builder.stop_all()


def add_entry(server, token, password=PASSWORD):
    """Fill in the form of the integration, as a user does."""
    port = int(server.network_protocol.url.strip("/").rsplit(":", 1)[1])
    flow = http(HA + FLOWS, {"handler": "hivemind"}, token)
    return http(f"{HA}{FLOWS}/{flow['flow_id']}", {
        "device_type": "voice_assistant", "name": "Kitchen speaker", "host": f"ws://{RUNNER}", "port": port,
        "access_key": KEY, "password": password, "site_id": "kitchen", "allow_self_signed": False}, token)


@pytest.fixture
def entry(server, token):
    result = add_entry(server, token)
    assert result["type"] == "create_entry", result
    entry_id = result["result"]["entry_id"]
    assert eventually(lambda: state(token, "binary_sensor") == "on")
    yield entry_id
    http(f"{HA}/api/config/config_entries/entry/{entry_id}", token=token, method="DELETE")


def entity(token, domain):
    """The entity of the device in one domain."""
    for item in http(HA + "/api/states", token=token):
        if item["entity_id"].startswith(f"{domain}.") and "kitchen_speaker" in item["entity_id"]:
            return item
    return None


def state(token, domain):
    item = entity(token, domain)
    return item and item["state"]


def received(server, msg_type):
    return [m.data for m in server.agent_protocol.injected if m.msg_type == msg_type]


def test_a_notification_is_spoken_on_the_device(server, entry, token):
    target = entity(token, "notify")["entity_id"]
    http(HA + "/api/services/notify/send_message", {"entity_id": target, "message": "dinner is ready"}, token)
    assert eventually(lambda: received(server, "speak"))
    assert [data["utterance"] for data in received(server, "speak")] == ["dinner is ready"]


def test_the_connection_sensor_follows_the_server(server, entry, token):
    server.network_protocol.stop()
    assert eventually(lambda: state(token, "binary_sensor") != "on", 60)


def test_a_wrong_password_is_refused_in_the_form(server, token):
    result = add_entry(server, token, password="Another-Long-Passphrase-Zq81-not-this-one")
    assert (result["type"], result.get("errors")) == ("form", {"base": "invalid_auth"})
