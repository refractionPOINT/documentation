# Kernel Parameter Setting

The `sysctl_set` action sets one kernel parameter (a `sysctl` key) on a Linux host, now and at every boot. Use it when a switch the kernel already has closes or narrows a flaw, such as `kernel.dmesg_restrict` or `kernel.unprivileged_bpf_disabled`.

A kernel parameter applies to the whole host, and this action cannot be monitored first. Where the switch only takes a kernel feature away from unprivileged users, [Kernel feature blocking](kernel-feature-deny.md) can refuse the same feature to some programs only, and can be monitored.

It works on Linux. It needs sensor version 5.5.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [linux]
action:
  type: sysctl_set
  args:
    key: kernel.dmesg_restrict   # the parameter, as dotted names
    value: "1"                   # a string: a number goes in quotes
```

- `key` is required: the parameter's name written with dots, as `sysctl` prints it, at most 256 bytes.
- `value` is required: a string of 1 to 256 bytes on one line, with no control or hidden characters.

Both are strings. A missing argument, an argument of another type or any other argument is refused with `action_args_invalid`.

### Keys a record may not set

- A key must start with `kernel`, `fs`, `net`, `user`, `vm` or `dev`. Any other first name is refused with `sysctl_root_not_allowed`.
- `kernel.modules_disabled`, `kernel.core_pattern`, `kernel.modprobe`, `kernel.hotplug`, `kernel.poweroff_cmd` and every key under `kernel.usermodehelper.` or `fs.binfmt_misc.` are refused with `sysctl_key_forbidden`. Each either stops module loading for good or names a program the kernel runs as root.
- A key that is not two or more names joined by dots is refused with `action_args_invalid`. A `/` is not accepted in a key.

## How the sensor applies it

The sensor first reads the host. It writes nothing and gives one of these answers when it finds:

| What the sensor finds | Answer |
| --- | --- |
| The kernel has no such parameter: nothing is at its path under `/proc/sys`. | `not_applicable` with `target_missing` |
| The parameter's file under `/proc/sys` cannot be read. | `failed` with `host_read_failed` |
| A symbolic link is in the drop-in's path. | `refused` with `symlink_in_path` |
| A `.conf` file in `/etc/sysctl.d`, `/run/sysctl.d`, `/usr/local/lib/sysctl.d`, `/usr/lib/sysctl.d` or `/lib/sysctl.d` whose name sorts after the sensor's sets the key to another value. That file would win at boot. | `failed` with `sysctl_overridden`, naming the file |

When `/etc/sysctl.conf` sets the key to another value, the record is still applied and the answer carries a `sysctl_overridden` warning: the boot keeps the mitigation's value, but a `sysctl --system` run applies `/etc/sysctl.conf` last and puts its value back, which the sensor's next check reports as drift.

Then:

1. It writes `/etc/sysctl.d/99-zz-limacharlie-mitigation-<id>.conf`, mode 0644, and creates `/etc/sysctl.d` when the host has none. The file starts with a header that names the mitigation and gives the command that undoes it, with the value the host had. One line follows: `<key> = <value>`.
2. It writes the value to the parameter's file under `/proc/sys`, so it is in force at once.

The sensor never runs `sysctl --system`, which would apply every other file again as a side effect. When the kernel refuses the value, the drop-in is deleted and the answer is `failed` with `host_write_failed`.

Nothing is restarted. The drop-in is a file the host reads at boot, so the value is set again at every boot, whether or not the sensor is running.

### One-way values

Three values cannot be set back without a reboot:

| `key` | `value` |
| --- | --- |
| `kernel.yama.ptrace_scope` | `3` |
| `kernel.kexec_load_disabled` | `1` |
| `kernel.unprivileged_bpf_disabled` | `1` (`2` can be changed back) |

When applying one of them changes the host's value, the sensor's answer marks the change as not reversible. Its removal deletes the drop-in and writes nothing back, because the kernel would refuse: the removal is answered `pending_reboot`, and the earlier value returns when the host restarts.

## How the sensor verifies it

The sensor reads the drop-in back, whose SHA-256 must be that of the content it wrote, and reads the live value under `/proc/sys`, which must be the record's value. Values are compared word by word, so spacing between the fields of a multi-field parameter does not matter. The reply's evidence has `live`, `dropin` and `dropin_sha256`.

## Blocks, monitor mode and in-use

- **No blocks are reported.** The kernel applies the parameter, and what it then refuses raises no event from the sensor.
- **No monitor mode.** The sensor sees no event for each thing the parameter would change. A request for monitor mode is answered `monitor_unsupported`.
- **The in-use check depends on the key.** Any key not in the table has no check.

| `key` | What the check looks for |
| --- | --- |
| `user.max_user_namespaces` | Processes in a user namespace other than the initial one (`userns_procs`). |
| `kernel.unprivileged_userns_clone`, `kernel.apparmor_restrict_unprivileged_userns` | The same, for user namespaces owned by a non-root user (`userns_procs`). |
| `kernel.unprivileged_bpf_disabled` | Non-root processes that hold bpf program, map or link descriptors (`bpf_fds`). |
| `kernel.yama.ptrace_scope` | Processes being traced: by any tracer for the value `3`, by a non-root tracer for `1` or `2` (`ptrace_tracees`). |
| `net.ipv6.conf.*.disable_ipv6` | Established TCP connections over IPv6 with a peer that is not loopback (`ipv6_traffic`). |

## Drift and removal

The sensor checks the mitigation when it starts and on its regular check. It is drift when the drop-in was removed or changed, or when the live value is no longer the record's, whether someone set it back with `sysctl -w` or another file was applied over it. Drift is reported once, as a [`mitigation.drift` event](events.md), and the sensor repairs nothing: it does not write the value again. If a later check finds the value and the drop-in in place again, the mitigation is active again.

Removal deletes the drop-in, and `/etc/sysctl.d` too when the apply created it and it is empty, then writes back the value the host had before the apply. The host's other `sysctl` files take over again at the next boot, as they would have without the mitigation. When the drop-in was changed by someone, or the live value is neither the record's nor the one the host had, the removal changes nothing and answers `drift` with `host_changed`. A value that cannot be written back is `failed` with `rollback_failed`.

The mitigation survives a reboot. The sensor removes it at its expiry, when the sensor is uninstalled, and when the sensor is deleted.

## Limits

- The parameter is set for the whole host, not for some programs or users.
- A key is names joined by dots, so a parameter under a name that itself contains a dot, such as a VLAN interface's, cannot be named.
- A one-way value stays in force until the host restarts, even after the mitigation is removed.
- Anything that writes the parameter later wins until the sensor's next check, which reports it and does not put the value back.
- Only the files of the `sysctl.d` directories and `/etc/sysctl.conf` are read for a competing value. A value that something else sets at boot is found only as drift.
- There is no monitor mode and no block report, so what the parameter breaks shows only when a program runs into it. The in-use check covers the keys in the table and no others.

## Related pages

- [Mitigations](../mitigations.md)
- [Events](events.md)
- [Kernel feature blocking](kernel-feature-deny.md)
- [Kernel module blocking](module-block.md)
