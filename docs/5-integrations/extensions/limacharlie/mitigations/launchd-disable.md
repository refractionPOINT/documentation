# launchd Daemon Disabling

The `launchd_disable` action turns launchd system daemons off on a Mac: it disables each job in launchd's `system` domain and unloads the ones that are loaded. Use it for a flaw in a daemon the host does not need, such as a file sharing or remote management service, or a third-party helper daemon.

It works on macOS only. It needs sensor version 5.5.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [macos]
action:
  type: launchd_disable
  args:
    label: com.example.vulnerable-agent     # a job of the system domain
    also: [com.example.vulnerable-helper]   # optional, at most 8 more, distinct
    allow_remote_access_loss: false         # default false
```

- `label` is the launchd label of the job: 1 to 255 letters, digits, `.`, `_` or `-`, starting with a letter or digit, with at least one `.`.
- `also` names more jobs to turn off with it, in the same form: at most 8, each listed once.
- `allow_remote_access_loss` is needed for the remote access jobs named below.

There is no `domain` argument, and a record that carries one, or any other argument, is refused (`action_args_invalid`), as is any other problem with the form of an argument. The action works on the `system` domain only.

### Jobs a record may not name

- **The sensor's own jobs**, `com.refractionpoint` and every label below it, in any case (`self_protected`). A job whose program or property list is the sensor's is refused on the host in the same way.
- **Apple's daemons** (`unit_protected`). A label under `com.apple` is refused unless it is exactly one of these five: `com.apple.screensharing`, `com.apple.smbd`, `com.apple.AEServer`, `com.apple.ftp-proxy` and `com.apple.tftpd`.
- **Remote access jobs** are accepted only with `allow_remote_access_loss: true` (otherwise `remote_access_loss_not_allowed`): `com.apple.screensharing` and `com.openssh.sshd`. Turning one off can lock out the tools you manage hosts with.

## How the sensor applies it

The sensor first reads the state of each job: its override in `launchctl print-disabled system`, whether it is loaded (`launchctl print system/<label>`), and its property list. For a loaded job that is the file launchd names. Otherwise the sensor looks for `<label>.plist` in `/Library/LaunchDaemons` and `/System/Library/LaunchDaemons`, then for a property list there whose `Label` is the label, reading at most 1024 of them. Each answer below writes nothing.

- **A job that is absent or already off is left out.** A label with no property list that is not loaded, and one that is already off and not loaded, are not acted on. A job is off when its override says `disabled`, or, with no override, when its property list says `Disabled`. When no label is left, the answer is `not_applicable`, with `target_disabled` if a job was already off and `target_missing` otherwise.
- **A job that was started by hand.** A loaded job with no override whose property list says `Disabled` is `unsupported` with `override_not_restorable`: launchd has no command that would put that state back at removal.
- **launchctl must answer.** Output the sensor cannot read, or a loaded job whose property list cannot be found or read, is `failed` with `host_read_failed`.

For each job it acts on, the sensor runs `launchctl disable system/<label>` and then, if the job is loaded, `launchctl bootout system/<label>`. Every `launchctl` call is given 10 seconds. A command that fails is `failed` with `command_failed`, and a bootout that System Integrity Protection refuses is `unsupported` with `sip_protected`. In both cases the sensor puts back the jobs it had already turned off.

launchd keeps the override in its own database, which survives a reboot, so the mitigation holds through a reboot and while the sensor is stopped.

## How the sensor verifies it

The sensor reads launchd back: every job it acted on must read `disabled` in `launchctl print-disabled system`, and `launchctl print system/<label>` must no longer find it. A change that does not read back is undone, and the answer is `failed` with `verify_failed`.

## Blocks, monitor mode and in-use

- **No blocks are reported, and no monitor mode.** The sensor sees no event when launchd leaves a disabled job unstarted. A request for monitor mode is answered `monitor_unsupported`.
- The in-use check (`launchd_connections`) answers yes when the processes of a loaded job hold an established TCP connection on a port the job listens on, loopback included. The job's processes are its own process, the processes running its program, and their descendants. Its ports are the ones those processes listen on and the `Sockets` of its property list. The answer is `unknown` for a loaded job that listens on UDP only or on nothing over TCP, and no when no job of the record is loaded. The check stops looking after 2 seconds: if it found no connection by then, the answer is `unknown`. With `when_in_use: skip`, a host that answers yes is skipped.

## Drift and removal

A job that is loaded again, or whose override no longer reads `disabled`, is reported as drift. The sensor does not turn it off again.

Removal first reads every job. A job is either as the apply left it (`disabled` and not loaded), back as it was before the apply (its override and its loaded state both), or in a third state. A job in a third state, for example one loaded again while launchd still holds the `disabled` override the apply wrote, makes the removal change nothing and answer `drift` with `host_changed`. When every job is back as it was, the removal puts nothing back. Otherwise the sensor puts each job back, the last one first. A job that was enabled before gets `launchctl enable system/<label>`, and one that was loaded is loaded again with `launchctl bootstrap system <plist>`. A job that was loaded and does not come back fails the removal with `unit_down_after_restart`.

launchd has no command that deletes an override. A job that had an explicit override before gets the same one back. A job that had none, and whose property list did not say `Disabled`, is left with an explicit `enabled` override, which has the same effect.

The mitigation survives a reboot and is removed when the sensor is uninstalled, and when the sensor is deleted.

## Limits

- The `system` domain only. A per-user launch agent is outside the action.
- Of Apple's own daemons, only the five listed can be turned off.
- A job is found by its label. One whose property list is in neither `/Library/LaunchDaemons` nor `/System/Library/LaunchDaemons`, and that is not loaded, is treated as absent.
- No block is reported, and the action cannot be monitored first. Use an [audit](../mitigations.md#how-a-mitigation-reaches-a-host) to see which hosts have the job in use.
- The in-use check sees TCP connections only.
- Nothing stops the job from being enabled or loaded again. That is reported as drift, not prevented.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
- [macOS Preference Setting](preference-set.md)
- [Linux Service Disabling](service-disable.md)
