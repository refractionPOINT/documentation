# Linux Service Disabling

The `service_disable` action stops a systemd unit on a Linux host and masks it: it links the unit's name to `/dev/null`, which systemd refuses to start, whoever asks. Use it for a flaw in a service the host does not need, where the workaround is to turn the service off until a patch is installed. Name with it the socket, path and timer units that would start it again.

It works on Linux hosts that run systemd. A host without systemd answers `unsupported` with `not_systemd`. It needs sensor version 5.5.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [linux]
action:
  type: service_disable
  args:
    unit: cups.service                # the unit to stop and mask
    also: [cups.socket, cups.path]    # optional: up to 16 more units, masked with it
    allow_remote_access_loss: false   # default false
```

- `unit` is required: a systemd unit name ending in `.service`, `.socket`, `.path` or `.timer`, at most 255 characters of letters, digits, `:`, `_`, `.`, `\` and `-`. An instance of a template unit (`name@instance.service`) is accepted.
- `also` is optional: at most 16 more unit names under the same rule, usually the units that would start `unit` again. A name listed twice, or `unit` listed again, is refused.
- `allow_remote_access_loss` is optional, a boolean, `false` by default. It is needed for the remote access units below.

A name outside these bounds, or any other argument, is refused with `action_args_invalid`.

### Units a record may not name

These rules apply to `unit` and to every name in `also`. A name is compared without its suffix and instance, and without regard to case.

- **The sensor's own unit** (`self_protected`): a name that starts with `limacharlie`.
- **System units** (`unit_protected`): `systemd-*`, `dbus` and `dbus-*`.
- **Network units** (`unit_protected`), which carry the host's network and the sensor's link to the cloud: `NetworkManager`, `networking`, `network`, `wpa_supplicant`, `connman`, `iwd`, `dhcpcd`, `dhclient`, `ifup`, `netplan-wpa`, `wicked` and `wickedd`, and each of these followed by `-` and more, such as `NetworkManager-wait-online`.
- **Remote access units** are accepted only with `allow_remote_access_loss: true` (otherwise `remote_access_loss_not_allowed`): `ssh`, `sshd` and `dropbear`, with any of the four suffixes.

On the host, a name that is an alias is followed to the unit it names (`systemctl show -p Id`). An alias of a unit that a record may not name is refused with that unit's code, and the detail names both.

## How the sensor applies it

The sensor first reads the host. It writes nothing and gives one of these answers when it finds:

| What the sensor finds | Answer |
| --- | --- |
| The host does not run systemd. | `unsupported` with `not_systemd` |
| `unit` is not installed. | `not_applicable` with `unit_not_found` |
| `/etc/systemd/system/<unit>` is a unit file, or a link to anything other than `/dev/null`: the unit under another name, or a linked unit file. `systemctl` cannot mask over it. | `failed` with `unit_file_present`, naming the path |
| A symbolic link is in the path to `/etc/systemd/system/<unit>`. | `refused` with `symlink_in_path` |
| `systemctl` does not give a unit's state. | `failed` with `command_failed` |

A unit named in `also` that is not installed is skipped. A unit named through an alias is masked as the unit it names, and the answer's `resolved` says which; an alias and its unit named together are masked once. A unit that was already masked is left as it is.

Then the sensor runs `systemctl mask --now` on each unit to mask, the `also` units first, so that nothing starts the service again once it stops, and `unit` last. That stops each unit that runs. When a mask fails, the units already masked are unmasked again, the units that ran are started again, and the answer is `failed` with `command_failed`.

The mask is systemd's own configuration, so it holds through a reboot and while the sensor is stopped.

## How the sensor verifies it

For each unit of the record, the sensor reads systemd's state and the link in `/etc/systemd/system`:

- the unit's file state is `masked`;
- the unit is not active, activating or reloading;
- `/etc/systemd/system/<unit>` links to `/dev/null`.

An `also` unit that is not installed has nothing to check. `unit` itself must be installed and masked, never assumed so. The reply's evidence has each unit's `state` (`load`, `enabled` and `active`) and its `link`.

## Blocks, monitor mode and in-use

**Blocks.** Once applied, a start of a masked unit is refused by systemd and raises no event the sensor reads, so no block is reported.

**Monitor mode.** The action can run in [monitor mode](monitor.md). The sensor then masks nothing, stops nothing, and counts the starts that enforce would have prevented:

- A unit that is running when monitoring starts is a would-block at once (`kind: unit_running`): enforce would stop it now.
- Each later start is a would-block (`kind: unit_start`). The sensor reads systemd's own job records of the units in the journal, on every regular pass, from where it last stopped: a start that succeeded (`job: started`), and a start that failed, including one systemd refused as repeated too quickly (`job: failed`), which a mask would have refused too. A would-block names the unit and the time of the record, not the program that asked for the start.
- A window in which records may have been missed is not clean. A reboot since the last read marks it `boot_changed`: the window starts again, and a journal kept only in memory lost what came before the boot. Records rotated or vacuumed away before they were read mark it `journal_cursor_lost`, and a journal that could not be read `journal_unreadable`. A promotion to enforce waits up to 2 seconds for the journal to hold systemd's records of the change, then reads it once more; when it did not get there, the final counts carry `event_log_gap`.
- A unit whose state `systemctl show` does not give, or a journal that `journalctl` cannot read, answers the request `unsupported` with `monitor_unavailable`.

A would-block is reported as a [`mitigation.would_block` event](events.md).

**In-use.** The in-use check (`unit_connections`) answers yes when a running unit of the record has an established TCP connection on a port that its processes listen on, loopback included. A unit's processes are the processes of its control group. The answer is `unknown` when a running unit listens on nothing over TCP, serves over UDP only, or its processes cannot be read, and no when no unit of the record is running. With `when_in_use: skip`, a host that answers yes is skipped.

## Drift and removal

The sensor checks the mitigation when it starts and on its regular check. Each of these is drift:

- a mask link was removed, or now points elsewhere;
- a unit is no longer masked, or it runs.

Drift is reported once, as a [`mitigation.drift` event](events.md), and the sensor repairs nothing: it does not mask or stop the unit again. If a later check finds the mask in force again, the mitigation is active again. A check where `systemctl` does not give a unit's state concludes nothing (`host_read_failed`); it is not drift.

Removal deletes each mask link the mitigation made that still points to `/dev/null`, then runs `daemon-reload`. It deletes the link itself rather than running `systemctl unmask`, which on some systemd versions also deletes a unit file under `/run/systemd/system`. It then enables again the units that were enabled before the apply (`systemctl enable`, or `enable --runtime` for a unit that was enabled until the next boot only), and starts the units that were running. A unit that was running and is not running 3 seconds after its start fails the removal with `unit_down_after_restart`. Any other step that fails is `failed` with `rollback_failed`.

A link that someone already removed is left as it is. When a mask link was replaced by anything other than a link to `/dev/null`, the removal changes nothing and answers `drift` with `host_changed`. A unit that was masked before the apply stays masked.

The mitigation survives a reboot. The sensor removes it at its expiry, when the sensor is uninstalled, and when the sensor is deleted.

## Limits

- A stop ends the service's work in progress and drops its connections. Check the in-use answer of an [audit](../mitigations.md#how-a-mitigation-reaches-a-host), or run the record in monitor mode first.
- Only the units the record names are masked. A socket, path or timer unit that `also` does not name is left running.
- The sensor does not look for running units that depend on the ones it stops.
- The mask binds systemd. A program that runs the same executable outside systemd is not stopped by it.
- Nothing stops an administrator from unmasking the unit. That is reported as drift, not prevented.
- No block is reported once the unit is masked. What tried to start it is only seen in monitor mode, as a unit and a time.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
- [Windows Service Disabling](windows-service-disable.md)
- [Service Sandboxing](service-sandbox.md)
- [Service Network Blocking](net-service-deny.md)
- [Service Environment Setting](unit-environment.md)
