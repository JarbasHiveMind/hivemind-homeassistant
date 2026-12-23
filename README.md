# HiveMind Integration for Home Assistant
<!-- agent-hint
covers: what the integration does, how to install it and how to start
source: custom_components/hivemind/manifest.json, custom_components/hivemind/config_flow.py
generated: no
verify: test $(wc -l < README.md) -lt 80 && grep -q '"domain": "hivemind"' custom_components/hivemind/manifest.json && for f in $(grep -o '(docs/[a-z]*\.md)' README.md | tr -d '()'); do test -f $f || exit 1; done && grep -v '^verify:' README.md | grep -q 'add-client --admin true'
see: docs/index.md
-->

A Home Assistant custom integration (`domain: hivemind`). It connects Home Assistant to an
[OpenVoiceOS](https://openvoiceos.com) (OVOS) device through
[hivemind-core](https://github.com/JarbasHiveMind/HiveMind-core), and shows the device as
Home Assistant entities: a media player, a notify entity, sensors, switches, buttons and a
listening-mode selector. It controls playback, volume, microphone, sleep and system power,
and it sends text for the device to speak.

## Install

You need a running `hivemind-core` server next to the OVOS device.

**HACS:** add `https://github.com/JarbasHiveMind/hivemind-homeassistant` as a custom repository
(category *Integration*), install **HiveMind**, and restart Home Assistant.

**By hand:** copy `custom_components/hivemind` into the `custom_components` folder of your
Home Assistant configuration, and restart Home Assistant.

## Quickstart

1. On the server, add an admin client. It needs one `--allow` for each message type. Copy
   the full command from [Permissions](docs/permissions.md#add-the-client). The command
   starts like this:

   ```bash
   hivemind-core add-client --admin true --name homeassistant --allow speak --allow mycroft.stop
   ```

   ```text
   Node ID: 1
   Admin Privileges: True
   Friendly Name: homeassistant
   Access Key: <access key>
   Password: <password>
   Allowed Message Types: speak, mycroft.stop
   ```

2. In Home Assistant, open **Settings > Devices & services > Add integration > HiveMind**.
   Give a name (for example `Living Room`), the host of the server, the access key and the
   password.
3. Make the device speak:

   ```yaml
   action: notify.send_message
   target:
     entity_id: notify.living_room_speak_living_room
   data:
     message: The kettle is ready
   ```

## Documentation

| Page | What you get there |
| :--- | :--- |
| [Home](docs/index.md) | the path of a message and the pages |
| [Setup](docs/setup.md) | the client, the installation and the first connection |
| [Permissions](docs/permissions.md) | the admin client and the message types |
| [Configuration](docs/configuration.md) | the fields of the form and the device types |
| [Entities](docs/entities.md) | each entity and what it does |
| [Troubleshooting](docs/troubleshooting.md) | errors and what to do |
| [Contributing](docs/contributing.md) | the code, how to add an entity, the tests |

## License

[MIT](LICENSE)
