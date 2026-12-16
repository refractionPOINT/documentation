# Service Network Blocking

The `net_service_deny` action takes network access away from one systemd service: all of it, or the right to bind the ports a record names. Every other program on the host keeps its network. Use it when a flaw is reached through one service whose network access, or one of whose listeners, the host can do without until the fix is installed.

It works on Linux hosts that run systemd. **The sensor restarts the service** when it is running, at apply and again at removal. It needs sensor version 5.5.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [linux]
action:
  type: net_service_deny
  args:
    unit: tomcat.service              # a .service unit
    deny:                             # "all", or 1 to 32 ports
      - {proto: tcp, port: 8009}
    allow_remote_access_loss: false   # optional, see below
```

- `unit` is required: a systemd unit name ending in `.service`, at most 255 characters.
- `deny` is required. `deny: all` takes every network access from the service: the sensor sets systemd's `IPAddressDeny=any` for it. A list of 1 to 32 entries, each a `proto` (`tcp` or `udp`) and a `port` (1 to 65535), takes from the service the right to bind those ports: the sensor sets systemd's `SocketBindDeny=` for each. A list may not name a port twice.
- `allow_remote_access_loss` is optional and `false` by default.

A malformed record is refused with `action_args_invalid`.

### Units a record may not name

- The sensor's own unit: `self_protected`.
- `systemd-*` units, `dbus` and `dbus-*`: `unit_protected`.
- The units that carry the host's network and the sensor's link to the cloud: `unit_protected`. They are `NetworkManager`, `networking`, `network`, `wpa_supplicant`, `connman`, `iwd`, `dhcpcd`, `dhclient`, `ifup`, `netplan-wpa`, `wicked` and `wickedd`, and every unit whose name is one of these followed by `-`.
- `ssh`, `sshd` and `dropbear`, and a list that names TCP 22 for any unit, need `allow_remote_access_loss: true`. Without it the record is refused with `remote_access_loss_not_allowed`.

Names are compared in lower case, without `.service` and without an `@instance` part. When the name is an alias, the sensor finds the unit it stands for on the host and judges that unit by the same rules, with the same codes. The drop-in goes under the real unit's name.

## What the host needs

systemd accepts and prints these two settings on a host that cannot enforce them, and then ignores them. The sensor therefore checks the host first, and answers `unsupported` rather than apply a setting that does nothing:

| Condition | Answer |
| --- | --- |
| The host does not run systemd. | `not_systemd` |
| systemd is older than 235 for `deny: all`, or older than 249 for a port list. | `systemd_too_old` |
| systemd does not print the unit's setting as a list, so it could never be read back. systemd 237 (Ubuntu 18.04) prints `IPAddressDeny=[unprintable]`. | `systemd_too_old` |
| No cgroup v2 hierarchy is mounted (at `/sys/fs/cgroup`, or `/sys/fs/cgroup/unified` on a hybrid host). RHEL 8 and its rebuilds run without one by default. | `enforcement_unavailable` |
| A port list, on a systemd built without `+BPF_FRAMEWORK`. | `enforcement_unavailable` |
| The unit already has an `IPAddressAllow=` or `SocketBindAllow=` entry that lets part of the request through. systemd lets the allow list win, and the sensor does not rewrite it. The answer names the entry. | `enforcement_unavailable` |

A unit that is not installed is `not_applicable` with `unit_not_found`.

## How the sensor applies it

1. It writes `/etc/systemd/system/<unit>.d/zz-limacharlie-mitigation-<id>.conf`. The file starts with a header that names the mitigation and says how to undo it by hand, then holds `[Service]` and the `IPAddressDeny=any` or `SocketBindDeny=` lines.
2. It runs `systemctl daemon-reload`, and **restarts the unit when it is running**. A stopped unit is not started: the setting applies when it next starts.
3. When the reload or the restart fails, it deletes the drop-in, reloads again, and the apply is `failed` with `command_failed`.

The drop-in is a file on disk, so the mitigation holds across reboots and while the sensor is not running.

## How the sensor verifies it

- The drop-in is in place, with the content the sensor wrote.
- The host can still enforce the setting: cgroup v2, and the BPF framework for a port list.
- What systemd prints for the unit (`systemctl show`) covers the request: for `deny: all`, `IPAddressDeny` covers every IPv4 and every IPv6 address; for a port list, `SocketBindDeny` covers each port for both IPv4 and IPv6. And the unit's allow list (`IPAddressAllow` or `SocketBindAllow`) lets none of it through.

Whether the unit runs is reported in the evidence but does not decide the result.

## Blocks, monitor mode and in-use

- **No blocks are reported** for this action.
- **No monitor mode.** A request for one is answered `monitor_unsupported`.
- The in-use check (`unit_connections`) looks at the processes of the running unit. For `deny: all` it answers yes when one of them has an established TCP connection. For a port list it answers yes when one of them has an established TCP connection on one of the TCP ports listed, and unknown when the unit listens on nothing over TCP or serves over UDP only. A stopped unit answers no. With `when_in_use: skip`, a host that answers yes is skipped. The restart at apply ends those connections.

## Drift and removal

Drift (`host_changed`) is the effect gone, whatever removed it: the drop-in changed or deleted, systemd no longer printing the deny, an allow entry added later that lets part of it through, or the host no longer able to enforce it. A read the sensor cannot make (systemd does not answer) is not drift.

Removal deletes the drop-in and the directory the apply created for it, when that directory is empty. It then reloads systemd and restarts the unit if it runs now or ran before the apply. A unit that ran before the apply and is down after the removal is `failed` with `unit_down_after_restart`. A drop-in someone changed is left in place, and the removal is answered `drift` with `host_changed`.

The sensor rolls the mitigation back before it is uninstalled, and when the sensor is deleted. A mitigation whose expiry passes while the sensor is not running is removed when the sensor next runs.

## Limits

- The service restarts at apply and at removal, and loses its connections each time.
- A port list refuses binding the ports. It does not limit what the service sends or receives on any other socket.
- It needs systemd 235 for `deny: all` and 249 for a port list, a cgroup v2 hierarchy, and for a port list a systemd built with the BPF framework.
- An allow entry in the unit's own configuration defeats the deny. One present at apply makes the answer `unsupported`. One added later is reported as drift.
- Only the named service is restricted: another service, or a program started outside it, keeps its network.

## Related pages

- [Mitigations](../mitigations.md)
- [Events](events.md)
- [Port blocking](net-port-deny.md)
- [Service sandboxing](service-sandbox.md)
- [Linux service disabling](service-disable.md)
