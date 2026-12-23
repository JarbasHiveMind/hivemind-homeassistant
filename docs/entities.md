# Entities
<!-- agent-hint
covers: each entity, the device types that have it and how it behaves
source: tests/entities.json
generated: no
verify: python3 -c "import json,re;e=json.load(open('tests/entities.json'));n={(k.split('.')[0],v['name'].replace('Living-Room ','').replace(' (Living-Room)','')) for d in e.values() for k,v in d.items()};t=open('docs/entities.md').read().split('\n## List')[1].split('\n## Names')[0];r={(p,a) for a,p in re.findall(r'^\| ([^|]+?) \| ([a-z_]+) \|',t,re.M)};exit(r!=n)"
see: troubleshooting.md
-->

Each server is one device in Home Assistant. The entities that it has depend on the
`device_type`.

## List

| Entity | Platform | Device types | Purpose |
| :--- | :--- | :--- | :--- |
| SSH Service | switch | all | turns SSH on the device on and off (PHAL system plugin) |
| Connection Status | binary_sensor | all | on while the client is connected to the server |
| ovos-PHAL Alive | binary_sensor | all | whether ovos-PHAL answers that it is alive |
| ovos-PHAL Ready | binary_sensor | all | whether ovos-PHAL answers that it is ready |
| Reconnect to HiveMind | button | all | opens a new connection |
| Stop | button | all | sends `mycroft.stop` |
| Reboot Device | button | all | reboots the device (PHAL system plugin) |
| Restart OVOS | button | all | restarts OVOS (PHAL system plugin) |
| Shutdown Device | button | all | shuts the device down (PHAL system plugin) |
| Volume Mute | switch | `media_player`, `voice_assistant` | mutes the output volume |
| Speaking | binary_sensor | `media_player`, `voice_assistant` | on while the device speaks |
| ovos-audio Alive | binary_sensor | `media_player`, `voice_assistant` | whether ovos-audio answers that it is alive |
| ovos-audio Ready | binary_sensor | `media_player`, `voice_assistant` | whether ovos-audio answers that it is ready |
| OCP Player | media_player | `media_player`, `voice_assistant` | playback, volume and transport of OCP (OVOS Common Play) |
| Speak | notify | `media_player`, `voice_assistant` | makes the device speak a text |
| ovos-core Alive | binary_sensor | `voice_assistant` | whether ovos-core answers that it is alive |
| ovos-core Ready | binary_sensor | `voice_assistant` | whether ovos-core answers that it is ready |
| ovos-listener Alive | binary_sensor | `voice_assistant` | whether ovos-listener answers that it is alive |
| ovos-listener Ready | binary_sensor | `voice_assistant` | whether ovos-listener answers that it is ready |
| ovos-gui Alive | binary_sensor | `voice_assistant` | whether ovos-gui answers that it is alive |
| ovos-gui Ready | binary_sensor | `voice_assistant` | whether ovos-gui answers that it is ready |
| Start Listening | button | `voice_assistant` | starts a listening cycle |
| Microphone Mute | switch | `voice_assistant` | mutes the microphone |
| Sleep Mode | switch | `voice_assistant` | puts the device to sleep and wakes it |
| Listening Mode | select | `voice_assistant` | `wakeword`, `continuous` or `hybrid` |
| Listen State | sensor | `voice_assistant` | state of the listener, for example `wakeword`, `recording` or `sleeping` |

## Names and IDs

Home Assistant shows each entity with the device name first and the name of the server last,
with spaces as hyphens, for example `Living-Room Speaking (Living-Room)`. The entity ID that
Home Assistant makes from it is, for example, `binary_sensor.living_room_speaking_living_room`.

The unique ID of an entity comes from the config entry, not from the name. Two servers can
have the same name.

## State and connection

Each entity, apart from **Connection Status** and **Reconnect to HiveMind**, is *unavailable*
while the client is not connected. An entity shows a lost connection in less than a second. It
shows a connection again after the client connects again. In one test, with a script that
answered in place of the OVOS device, this took 5 to 7 seconds.

Some entities show a new state at once, before the device answers: **Volume Mute**,
**Sleep Mode**, with **Listen State**, and the media player. The next poll corrects them.

## Media player

The media player sends `ovos.common_play.*` messages for playback. It plays a URL or a Home
Assistant media source, and it maps the Home Assistant media types music, video, movie,
episode, TV show, channel and game to OCP media types. Other types play as music. Enqueue
`add` adds to the playlist, and every other value plays at once. OVOS has no message that
repeats one track, so **repeat one** repeats the playlist.

![Home Assistant entities](https://github.com/user-attachments/assets/f4a56e28-96e1-470e-99cc-0f9e8707b37f)

![Media player entity](https://github.com/user-attachments/assets/9bb3bdba-bce0-47f5-b837-6f934eff67ef)

## Notify

```yaml
action: notify.send_message
target:
  entity_id: notify.living_room_speak_living_room
data:
  message: The kettle is ready
```

The integration sends the message as a `speak` message. It does not use the title.

---
[← Configuration](configuration.md) · [Home](index.md) · [Troubleshooting →](troubleshooting.md)
