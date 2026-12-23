# Troubleshooting
<!-- agent-hint
covers: errors in the form, the repair issue, lost connections and commands with no effect
source: custom_components/hivemind/strings.json, custom_components/hivemind/__init__.py, custom_components/hivemind/entity.py
generated: no
verify: python3 -c "import json,re;d=json.load(open('custom_components/hivemind/strings.json'));k=set(d['config']['error'])|set(d['config']['abort']);t=open('docs/troubleshooting.md').read().split('\n## Errors in the form')[1].split('\n## ')[0];exit(set(re.findall(r'^\| \x60(\w+)\x60',t,re.M))!=k)" && grep -q 'Message not sent to HiveMind' custom_components/hivemind/entity.py && grep -q 'HiveMind refused the connection' custom_components/hivemind/__init__.py
see: contributing.md
-->

Start with the **Connection Status** sensor, the Home Assistant log, and the log of
`hivemind-core`.

## Errors in the form

| Key | Meaning | What to do |
| :--- | :--- | :--- |
| `cannot_connect` | no answer from the server | check the host, the port, and that `hivemind-core` runs |
| `invalid_auth` | the server answered and refused the client | check the access key, the password and the port |
| `weak_password` | the server says that the password is too weak | make a new client, see [Weak password](#weak-password) |
| `already_configured` | an entry with this host, port and access key exists | use that entry, or delete it first |

`hivemind-core list-clients` shows the access key and the password of each client.

## Weak password

A server refuses a password that is too weak. The form shows the error. For a saved entry,
Home Assistant shows a repair issue: *The HiveMind password of ... is too weak*, and the
client does not try again.

1. On the server, remove the client: `hivemind-core delete-client <node_id>`.
2. Add it again without `--password`, with the types of
   [Permissions](permissions.md#add-the-client). The server makes a strong password.
3. Delete the entry in Home Assistant and add it again with the new access key and password.

## Refused access key

The server removed the client, or the access key is wrong. The Home Assistant log says
`HiveMind refused the connection` or `HiveMind refused this identity`, and the client does not
try again by itself. Correct the client on the server, then press **Reconnect to HiveMind**.
To use a different access key or password, delete the entry and add it again.

## Wrong password

With a wrong password, the client tries for less than a minute. Then the server refuses it, the
log of the server says `too many failed handshakes`, and the client stops. Correct the password
on the server, then press **Reconnect to HiveMind**.

## Pinned key

The server keeps the key of the first connection of a client. When you move or restore Home
Assistant without the `<config>/hivemind` folder, run
`hivemind-core reset-noise-pin <node_id>` on the server. Then press **Reconnect to HiveMind**.

## Reconnect

The client connects again by itself after a lost connection. **Reconnect to HiveMind** closes
the connection and opens a new one. It is available without a connection. A press while a
reconnect runs does nothing. If an earlier connection attempt gets no answer,
the log says `HiveMind does not answer`, and the reconnect waits for that attempt to end.

## Unavailable entities

An entity is *unavailable* while the client has no connection to the server, see
[Entities](entities.md#state-and-connection). An action on an unavailable entity does nothing
and gives no error. Check that the server runs, and then the **Connection Status** sensor.

A missing entity is a device type question: see [Entities](entities.md#list).

## A command has no effect

| What you see | Cause | What to do |
| :--- | :--- | :--- |
| the error `Message not sent to HiveMind` | the client could not send | check the connection, then try again |
| no error, and the server log says `policy denied` with a message type | the client does not have the type | [allow the type](permissions.md#add-the-client) |
| no error, no `policy denied`, and the device ignores the command | the client is not an admin | `hivemind-core make-admin <node_id>` on the server, then press **Reconnect to HiveMind** |
| no error, and nothing on the device | the OVOS service or plugin that handles the message does not run | check the **Alive** and **Ready** sensors and the OVOS logs |

A switch that shows the new state does not prove that the server accepted the command, see
[Entities](entities.md#state-and-connection).

---
[← Entities](entities.md) · [Home](index.md) · [Contributing →](contributing.md)
