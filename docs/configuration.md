# Configuration
<!-- agent-hint
covers: the fields of the form, the device types and the files that the integration keeps
source: custom_components/hivemind/config_flow.py, custom_components/hivemind/__init__.py
generated: no
verify: python3 -c "import re;s=open('custom_components/hivemind/config_flow.py').read().split('HIVEMIND_SCHEMA = {')[1].split('}')[0];k=set(re.findall(r'vol\.\w+\(\"(\w+)\"',s));t=open('docs/configuration.md').read().split('\n## Fields')[1].split('\n## Device types')[0];exit(set(re.findall(r'^\| \x60(\w+)\x60',t,re.M))!=k)"
see: entities.md
-->

You configure the integration only in the Home Assistant form. There is no YAML.

## Fields

| Key | Default | Meaning |
| :--- | :--- | :--- |
| `device_type` | `voice_assistant` | which entities Home Assistant makes |
| `name` | none | name of the device in Home Assistant |
| `host` | none | host name, IP address, or `ws://` or `wss://` address of the server |
| `port` | `5678` | WebSocket port of the server |
| `access_key` | none | access key of the client |
| `password` | none | password of the client |
| `site_id` | `unknown` when empty | OVOS site id |
| `allow_self_signed` | `false` | accept a self-signed TLS certificate |

The form removes spaces at the start and end of `name`, `host`, `access_key` and `site_id`. It
does not change the password. A `wss://` address uses TLS.

A server with the same host, port and access key as a saved entry is refused.

## Device types

| Type | For a device that | Entities |
| :--- | :--- | :--- |
| `agent` | takes and gives text only | 9 |
| `media_player` | also plays audio and speaks | 15 |
| `voice_assistant` | also listens: microphone, VAD, wake word, STT | 26 |

[Entities](entities.md) lists the entities of each type.

## Files of the integration

The integration keeps a HiveMind identity for each access key in
`<config>/hivemind/<hash of the access key>/_identity.json`, with its key files. This folder is
outside `custom_components`, so an update of the integration keeps it. The server remembers the
key of the first connection, so keep this folder when you move Home Assistant.

---
[← Permissions](permissions.md) · [Home](index.md) · [Entities →](entities.md)
