# Setup
<!-- agent-hint
covers: how to add the client, install the integration and add a server in Home Assistant
source: custom_components/hivemind/strings.json, custom_components/hivemind/manifest.json, hacs.json
generated: no
verify: python3 -c "import json,re;d=json.load(open('custom_components/hivemind/strings.json'))['config']['step']['user']['data'];t=open('docs/setup.md').read().split('\n## 3.')[1].split('\n## 4.')[0];r=re.findall(r'^\| \*\*(.+?)\*\* \|',t,re.M);exit(set(r)!=set(d.values()))"
see: permissions.md
-->

This page takes you from a `hivemind-core` server to the entities in Home Assistant.

## Requirements

- A running `hivemind-core` server that Home Assistant can reach, next to the OVOS device.
- Home Assistant 2024.6.0 or later (`hacs.json`).

## 1. Add the client on the server

The integration needs an **admin** client with the message types that it sends. Run the
command in [Permissions](permissions.md#add-the-client) and keep the access key and the
password that it prints.

## 2. Install the integration

**HACS:** open HACS, add `https://github.com/JarbasHiveMind/hivemind-homeassistant` as a custom
repository (category *Integration*), install **HiveMind**, and restart Home Assistant.

**By hand:** from a clone of the repository:

```bash
mkdir -p /config/custom_components
cp -r custom_components/hivemind /config/custom_components/
```

Restart Home Assistant.

The integration needs `hivemind_bus_client>=1.3.7a1` and `ovos_utils>=0.15.4a1`. Both are
prereleases, and Home Assistant installs them when you add the integration. To install them by
hand, into the Python environment of Home Assistant:

```bash
pip install "hivemind_bus_client>=1.3.7a1" "ovos_utils>=0.15.4a1"
```

`pip` needs no prerelease flag here, because each requirement names a prerelease.

## 3. Add the integration

Open **Settings > Devices & services > Add integration > HiveMind**. The form has these fields:

| Field | What you give |
| :--- | :--- |
| **Device type** | what the OVOS device can do, see [Configuration](configuration.md#device-types) |
| **Name** | a name for the device in Home Assistant |
| **Host** | the host name or IP address of the server, or a `ws://` or `wss://` address |
| **Port** | the port of the server, default `5678` |
| **Access key** | the access key from step 1 |
| **Password** | the password from step 1 |
| **Site ID** | optional, the site of the device |
| **Allow self-signed certificates** | accept a self-signed TLS certificate |

The form connects to the server before it saves the entry. When it fails, it shows the reason,
see [Troubleshooting](troubleshooting.md#errors-in-the-form).

## 4. Check the result

Home Assistant shows one device for the server, with the entities of the device type. The
**Connection Status** sensor is on. See [Entities](entities.md).

## Change or remove a server

The integration has no form to change a saved entry. To change the host, the port, a
credential or the device type, delete the entry and add it again. A server that you delete
and add again gets new entities, with new unique IDs. Changes that you made to the old
entities, such as a name or an area, do not carry over.

## Update and downgrade

An update of the integration can migrate an entry. An older version of the integration cannot
load an entry that a later version migrated.

---
[Home](index.md) · [Permissions →](permissions.md)
