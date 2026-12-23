# HiveMind for Home Assistant
<!-- agent-hint
covers: the reading order of the docs and one line for each page
source: docs/
generated: no
verify: diff <(ls docs/*.md | grep -v index.md | xargs -n1 basename | sort) <(grep -o '([a-z0-9-]*\.md)' docs/index.md | tr -d '()' | sort -u)
see: ../README.md
-->

Control an OpenVoiceOS device from Home Assistant through a `hivemind-core` server.

```mermaid
flowchart LR
  A[Home Assistant action] --> E[entity of the integration]
  E --> C[HiveMind client]
  C -- encrypted WebSocket --> S[hivemind-core: admin client and allowed types]
  S --> B[OVOS messagebus]
  B --> O[OVOS service]
  O -- answer --> B
  B --> S
  S --> C
  C --> E
```

The integration is a HiveMind **client**. It does not only send sentences: it sends OVOS bus
messages, so its client must be an admin with the message types of
[Permissions](permissions.md).

## Quickstart

1. [Add an admin client](permissions.md#add-the-client) on the server.
2. [Install the integration](setup.md#2-install-the-integration) and add it in Home Assistant.
3. Use the entities of the device, for example the notify entity, to make it speak.

## Pages

| Page | What you get there |
| :--- | :--- |
| [Setup](setup.md) | the client, the installation and the first connection |
| [Permissions](permissions.md) | the admin client and the message types |
| [Configuration](configuration.md) | the fields of the form and the device types |
| [Entities](entities.md) | each entity and what it does |
| [Troubleshooting](troubleshooting.md) | errors and what to do |
| [Contributing](contributing.md) | the code, how to add an entity, the tests |

## Related projects

- [hivemind-player-protocol](https://github.com/HiveMindInsiders/hivemind-player-protocol) makes a device a standalone HiveMind OCP player.
- [ovos-skill-music-assistant](https://github.com/HiveMindInsiders/ovos-skill-music-assistant) lets OVOS search media in Music Assistant sources.
- [ovos-media-plugin-mass](https://github.com/HiveMindInsiders/ovos-media-plugin-mass) lets OVOS control Music Assistant players.
