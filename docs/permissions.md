# Permissions
<!-- agent-hint
covers: why the client is an admin and which message types it needs
source: tests/entities.json, tests/test_all_entities.py
generated: no
verify: diff <(sed -n 's/^ *--allow \([^ ]*\).*/\1/p' docs/permissions.md | sort) <(sed -n 's/^| `\([^`]*\)`.*/\1/p' docs/permissions.md | sort)
see: configuration.md
-->

The integration sends OVOS bus messages. It needs a client that is an admin and that has each
message type allowed.

## Why the client is an admin

The integration uses the OVOS session `default`, which is the session of the device itself. For a
client that is not an admin, `hivemind-core` changes that session to a different one, and parts of
OVOS ignore the message. The server gives no error in that case.

## Add the client

The server starts each client with no allowed type, also an admin. Give one `--allow` for each
type:

```bash
hivemind-core add-client --admin true --name homeassistant \
  --allow mycroft.stop \
  --allow mycroft.skills.is_alive \
  --allow mycroft.skills.is_ready \
  --allow mycroft.voice.is_alive \
  --allow mycroft.voice.is_ready \
  --allow mycroft.mic.listen \
  --allow mycroft.mic.mute \
  --allow mycroft.mic.unmute \
  --allow mycroft.mic.get_status \
  --allow recognizer_loop:sleep \
  --allow recognizer_loop:wake_up \
  --allow recognizer_loop:state.get \
  --allow recognizer_loop:state.set \
  --allow mycroft.gui_service.is_alive \
  --allow mycroft.gui_service.is_ready \
  --allow speak \
  --allow mycroft.audio.is_alive \
  --allow mycroft.audio.is_ready \
  --allow mycroft.audio.speak.status \
  --allow ovos.common_play.play \
  --allow ovos.common_play.status \
  --allow ovos.common_play.player.status \
  --allow ovos.common_play.track_info \
  --allow ovos.common_play.get_track_length \
  --allow ovos.common_play.get_track_position \
  --allow ovos.common_play.playlist.queue \
  --allow ovos.common_play.resume \
  --allow ovos.common_play.pause \
  --allow ovos.common_play.stop \
  --allow ovos.common_play.previous \
  --allow ovos.common_play.next \
  --allow ovos.common_play.set_track_position \
  --allow ovos.common_play.playlist.clear \
  --allow ovos.common_play.shuffle.set \
  --allow ovos.common_play.shuffle.unset \
  --allow ovos.common_play.repeat.set \
  --allow ovos.common_play.repeat.unset \
  --allow mycroft.PHAL.is_alive \
  --allow mycroft.PHAL.is_ready \
  --allow mycroft.volume.get \
  --allow mycroft.volume.set \
  --allow mycroft.volume.increase \
  --allow mycroft.volume.decrease \
  --allow mycroft.volume.mute \
  --allow mycroft.volume.unmute \
  --allow system.reboot \
  --allow system.shutdown \
  --allow system.mycroft.service.restart \
  --allow system.ssh.status \
  --allow system.ssh.enable \
  --allow system.ssh.disable
```

Without `--password`, the server makes a strong password. The command prints the Node ID, the
access key and the password.

To allow types later, name them and then the Node ID or the access key, as the last argument:

```bash
hivemind-core allow-msg speak mycroft.stop <node_id>
```

`hivemind-core list-clients` shows the Node ID of each client.

## Message types

### ovos-core

| Message type |
| :--- |
| `mycroft.stop` |
| `mycroft.skills.is_alive` |
| `mycroft.skills.is_ready` |

### ovos-dinkum-listener

| Message type |
| :--- |
| `mycroft.voice.is_alive` |
| `mycroft.voice.is_ready` |
| `mycroft.mic.listen` |
| `mycroft.mic.mute` |
| `mycroft.mic.unmute` |
| `mycroft.mic.get_status` |
| `recognizer_loop:sleep` |
| `recognizer_loop:wake_up` |
| `recognizer_loop:state.get` |
| `recognizer_loop:state.set` |

### ovos-gui

| Message type |
| :--- |
| `mycroft.gui_service.is_alive` |
| `mycroft.gui_service.is_ready` |

### ovos-audio

| Message type |
| :--- |
| `speak` |
| `mycroft.audio.is_alive` |
| `mycroft.audio.is_ready` |
| `mycroft.audio.speak.status` |

#### OCP (OVOS Common Play)

| Message type |
| :--- |
| `ovos.common_play.play` |
| `ovos.common_play.status` |
| `ovos.common_play.player.status` (the older OCP audio service) |
| `ovos.common_play.track_info` |
| `ovos.common_play.get_track_length` |
| `ovos.common_play.get_track_position` |
| `ovos.common_play.playlist.queue` |
| `ovos.common_play.resume` |
| `ovos.common_play.pause` |
| `ovos.common_play.stop` |
| `ovos.common_play.previous` |
| `ovos.common_play.next` |
| `ovos.common_play.set_track_position` |
| `ovos.common_play.playlist.clear` |
| `ovos.common_play.shuffle.set` |
| `ovos.common_play.shuffle.unset` |
| `ovos.common_play.repeat.set` |
| `ovos.common_play.repeat.unset` |

### PHAL

| Message type |
| :--- |
| `mycroft.PHAL.is_alive` |
| `mycroft.PHAL.is_ready` |

#### ovos-phal-plugin-alsa

| Message type |
| :--- |
| `mycroft.volume.get` |
| `mycroft.volume.set` |
| `mycroft.volume.increase` |
| `mycroft.volume.decrease` |
| `mycroft.volume.mute` |
| `mycroft.volume.unmute` |

#### ovos-phal-plugin-system

| Message type |
| :--- |
| `system.reboot` |
| `system.shutdown` |
| `system.mycroft.service.restart` |
| `system.ssh.status` |
| `system.ssh.enable` |
| `system.ssh.disable` |

A type that you do not allow is refused: the server drops the message, and the entity does
not get an answer. See [Troubleshooting](troubleshooting.md#a-command-has-no-effect).

## Security

- The integration controls the OVOS device, with system reboot, shutdown and SSH among the
  controls. Connect only a Home Assistant that you trust to your server.
- To remove a control, do not allow its message type.

---
[← Setup](setup.md) · [Home](index.md) · [Configuration →](configuration.md)
