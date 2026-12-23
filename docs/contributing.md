# Contributing
<!-- agent-hint
covers: the layout of the code, how to add an entity and how to run the tests
source: custom_components/hivemind/entity.py, tests/
generated: no
verify: for f in custom_components/hivemind/entity.py tests/entities.json tests/test_all_entities.py tests/e2e/test_ha_integration_e2e.py requirements_test.txt requirements_test_e2e.txt; do test -f $f || exit 1; grep -v '^verify:' docs/contributing.md | grep -qF $f || exit 1; done; for c in BusFields HiveMindEntity add_described; do grep -q "$c" custom_components/hivemind/entity.py && grep -v '^verify:' docs/contributing.md | grep -q $c || exit 1; done
see: index.md
-->

This page is for people who change the integration.

## The code

| File | Content |
| :--- | :--- |
| `custom_components/hivemind/__init__.py` | setup, connection and migration of an entry |
| `custom_components/hivemind/config_flow.py` | the form and the connection check |
| `custom_components/hivemind/entity.py` | the base of each entity |
| `binary_sensor.py`, `button.py`, `media_player.py`, `notify.py`, `select.py`, `sensor.py`, `switch.py` | one platform each, in the same folder |

## The tables

Most entities are one row of a table in their platform, a *description*. `BusFields` in
`entity.py` holds the fields that all of them share:

| Field | Meaning |
| :--- | :--- |
| `device_types` | the device types that get the entity: `ALL`, `AUDIO` or `VOICE` |
| `poll` | the message type that the entity sends on each Home Assistant update |
| `read` | for each incoming message type, a function from the message data to the state; `None` changes nothing |
| `initial` | the state before the first message |
| `icons` | icon for each state, used before `icon` |

A platform adds its own fields, for example `message` for a button, or `turn_on` and
`turn_off` for a switch. `HiveMindEntity` gives the name, the unique ID, the availability and
the sending of messages. `add_described` adds the rows that fit the device type of the entry.
The media player reads its messages in its own code. The connection sensor and the Reconnect
button are single descriptions, outside the tables.

## Add an entity

1. Add a row to the table of the platform, for example `SWITCHES` in `switch.py`. Give it a
   `key` that no other row has. The unique ID is the entry ID and the `key`: never change the
   `key` of an entity that exists, because users lose its history and automations.
2. For a new platform, add it to `_platforms` in `__init__.py`.
3. Add the entity to `tests/entities.json`, for each device type that has it: its ID, name,
   device, icons, answers and messages. `tests/test_all_entities.py` compares the file with
   what the entity does.
4. Add each new message type to [Permissions](permissions.md#message-types) and to the
   command on that page. The same test fails when the page and the messages differ.
5. Add the row to [Entities](entities.md#list).

## Tests

```bash
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python --prerelease=allow -r requirements_test.txt
.venv/bin/python -m pytest tests -q
```

The default run uses a fake bus and needs no network. The test in
`tests/e2e/test_ha_integration_e2e.py` runs the integration against a real `hivemind-core` on
the loopback interface. It needs `requirements_test_e2e.txt`:

```bash
uv pip install --python .venv/bin/python --prerelease=allow -r requirements_test_e2e.txt
.venv/bin/python -m pytest tests/e2e -o norecursedirs= -q
```

It connects, checks the connection sensor, and presses **Stop**.

---
[← Troubleshooting](troubleshooting.md) · [Home](index.md)
