# Service Sandboxing

The `service_sandbox` action tightens the systemd sandbox of one service on a Linux host. It takes from the service what an exploit of it, or a kernel bug reached through it, needs and the service does not: new privileges, write access to the system, capabilities, namespaces, address families, system call groups.

**The sensor restarts the service**, at apply and again at removal. It needs sensor version 5.6.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [linux]
action:
  type: service_sandbox
  args:
    unit: jenkins.service
    set:                                       # 1 to 16 directives of the table, each once
      NoNewPrivileges: true
      ProtectSystem: strict                    # the file system is read-only for the service
      RestrictNamespaces: [user, net]          # namespaces to deny
      CapabilityBoundingSet: [CAP_SYS_ADMIN]   # capabilities to drop
      SystemCallFilter: ["@mount", "@module"]  # system call groups to deny
    read_write_paths: [/var/lib/jenkins/, /var/log/jenkins/]   # optional, only with ProtectSystem: strict
    allow_remote_access_loss: false
```

`unit` is a `.service` unit. A record writes every directive it wants: nothing is added for it. Every value only tightens, and every list is a **deny** list.

### Directives

| Directive | Record value | Effect |
| --- | --- | --- |
| `NoNewPrivileges` | `true` | The service and its children cannot gain privileges. |
| `ProtectSystem` | `true`, `full` or `strict` | `/usr` and `/boot` read-only; `full` also `/etc`; `strict` the whole file system. |
| `ProtectHome` | `read-only`, `tmpfs` or `true` | `/home`, `/root` and `/run/user` read-only or empty. |
| `PrivateTmp`, `PrivateDevices` | `true` | A private `/tmp` and `/var/tmp`; a private `/dev` without `CAP_MKNOD` and `CAP_SYS_RAWIO`. |
| `ProtectKernelTunables`, `ProtectControlGroups`, `ProtectKernelModules`, `ProtectKernelLogs`, `ProtectClock`, `ProtectHostname` | `true` | Kernel tunables and control groups read-only; the matching capabilities dropped; a hostname of its own. |
| `RestrictSUIDSGID`, `LockPersonality`, `RestrictRealtime`, `MemoryDenyWriteExecute` | `true` | A system call filter for each. |
| `RestrictNamespaces` | list of `cgroup`, `ipc`, `mnt`, `net`, `pid`, `user`, `uts` | The namespaces listed cannot be created. |
| `RestrictAddressFamilies` | list of `alg`, `can`, `inet`, `inet6`, `netlink`, `packet`, `rds`, `rxrpc`, `tipc` | The families listed are refused. A record may not list `unix` (`family_protected`): the service could no longer notify systemd or reach the journal. Any other family, or one of these in another spelling such as `AF_INET`, is refused with `action_args_invalid`. |
| `CapabilityBoundingSet` | list of `CAP_*` names | The capabilities listed are dropped. |
| `SystemCallFilter` | list of groups: `@clock`, `@cpu-emulation`, `@debug`, `@module`, `@mount`, `@obsolete`, `@privileged`, `@raw-io`, `@reboot`, `@swap` | The groups listed are refused. |

When the unit sets neither its own `SystemCallFilter` nor `SystemCallErrorNumber`, the drop-in also writes `SystemCallErrorNumber=EPERM`: a refused call fails and the service lives, instead of being killed (systemd's default). Otherwise the unit's own action applies to these groups, and the reply says which.

### Two directives to name with care

`validate` warns (`sandbox_breaks_common_services`) on a record that:

- sets `MemoryDenyWriteExecute`: it stops every Java service and every Node or other just-in-time compiler at start;
- denies `@privileged`: services that drop privileges, nginx's workers among them, fail while the unit stays active.

`ProtectSystem: strict` makes the whole file system read-only for the service. nginx and Java services fail to start under it with no further change. Their own log and state directories go in `read_write_paths` (0 to 16 absolute directories ending in `/`, accepted only with `strict`). `/` and the broad system directories are refused. They are the service's own places, so the approver judges them. Each directory must exist on the host: systemd fails to start a unit whose read-write path is missing. A record naming a missing directory is `failed` with `target_missing`, naming the path, in both plan and apply. Nothing is written and the unit is not restarted. The sensor does not add systemd's `-` prefix, which would start the unit but leave that path without protection.

### Units a record may not name

- The sensor's own unit.
- `systemd-*`, `dbus.service`, `dbus-broker.service`, `polkit.service`, `user@*.service`, `getty@*`, `serial-getty@*`, and the container and node runtimes `docker.service`, `containerd.service`, `podman.service`, `crio.service`, `kubelet.service` and `snapd.service`: sandboxing one breaks every workload it runs.
- `ssh`, `sshd`, `sshd@*`, `dropbear` and the cloud guest agents many fleets are reached through (`google-guest-agent`, `amazon-ssm-agent`, `walinuxagent`, `waagent`) need `allow_remote_access_loss: true`.
- The units that carry the host's network: `NetworkManager`, `networking`, `network`, `wpa_supplicant`, `connman`, `iwd`, `dhcpcd`, `dhclient`, `ifup`, `netplan-wpa`, `wicked` and `wickedd`. Without them the host could lose its link to LimaCharlie. They are refused with `unit_protected`.
- A unit whose main process is a container runtime: `unsupported`.

## Only tightens

Before it writes, the sensor reads each directive's effective value from systemd. A scalar directive is written only when the record's value is stricter than the effective one. When it is equal or stricter already, nothing is written for it and the reply lists it as `already`. A unit that already sets `ProtectSystem=strict` cannot take `read_write_paths` from the sensor (`unsupported`).

A directive that the host's systemd is too old to know is `unsupported` with `systemd_too_old`, naming it. Nothing is written. After a reload, systemd must give back the value written, or the apply is undone with the same answer.

List directives are judged by their **effect on the process**, never by the order of files: list settings merge across drop-ins in either order, and a later drop-in in `/run`, or an empty assignment, resets ours. If another setting wins, the apply is undone and the sensor names the unit's setting that wins.

## How the sensor applies it

1. It writes `/etc/systemd/system/<unit>.d/zz-limacharlie-mitigation-<id>.conf`, with a header that names the mitigation and says how to undo it, and runs `daemon-reload`.
2. When the unit runs, it clears a failed state, **restarts the unit**, and waits the restart grace. A reload would not do: the sandbox reaches the process only through a restart. A unit that is not running after the restart gets the drop-in deleted and a restart, and the apply fails with `unit_down_after_restart`.
3. A stopped unit is written and checked against the merged systemd view, never started. When it starts later, the first regular check that sees a main process started after the apply runs the same checks. A failure there (the effects, the security label or the listeners fail the same checks as at apply) removes the drop-in, restarts the unit, and marks the mitigation `failed` with `verify_failed` and a drift report. A unit that is stopped at apply time and first started by the next boot is checked the same way: the sensor records the boot, so a new boot is never mistaken for a restart that drifted.

One entry per unit per sensor. A second is refused (`target_exists`), because two drop-ins would decide a scalar by file order. At most 16 `service_sandbox` entries per sensor, 16 directives per record and 32 entries per list.

## How the sensor verifies it

When the unit runs, the sensor reads, on the new main process:

- Each directive's effect: no-new-privileges, the capability set, the system call filter, the read-only mounts and namespaces. For directives whose only process effect is a system call filter, it also reads the merged systemd value, because any filter sets the same flag.
- **The security label is unchanged** (the SELinux or AppArmor label). A sandbox that moves a service to a broader domain is a loosening. For example, `NoNewPrivileges` stops nginx's SELinux transition on Rocky Linux 8.
- **The service still serves.** Before the restart the sensor records the TCP ports the unit's processes listen on. After it, each must come back within the unit's start timeout or 120 seconds, whichever is longer, and never more than 10 minutes. The main process and every port must then stay up for a 30-second settle window. A listener counts as serving only when it accepts a connection: the sensor connects to it and reads its accept queue, because the kernel completes the handshake whether or not the application ever calls `accept()`. A unit that listens only on UDP or unix sockets gets the main-process check only.

Any of these missing after the restart fails the apply (`verify_failed`) and undoes it.

## Blocks, monitor and in-use

- **No blocks are reported.** A refused write, a missing capability or a refused system call happens inside the service and raises no event the sensor reads. The status carries `block_reporting: none`.
- **No monitor mode.** systemd has no audit mode for a sandbox: a read-only mount or a dropped capability refuses at once. A request for monitor mode is answered `monitor_unsupported`.
- The in-use check counts the unit's connections. The restart drops them.

## Drift and removal

Drift is judged on every regular check from the merged systemd values and the process, with no restart: every scalar still at least as strict, every list directive still denying each entry the record names, every process effect still on the main process, the main process started after the apply, and its label unchanged. Any failing is reported as drift (another drop-in, a drop-in in `/run`, an empty assignment, or a process someone restarted around it).

Removal deletes the drop-in (a drop-in someone edited is left in place and reported), reloads, clears the failed state and restarts the unit if it was running. A unit that is down after the removal is `failed` with `unit_down_after_restart`. After removal, the process's capability set, no-new-privileges flag, system call filter and mount namespace are the same as before the apply. The mitigation, and the sensor's record of which start it has checked, survive a reboot, and it is removed when the sensor is uninstalled.

## Limits

- The service restarts at apply and at removal.
- What the sandbox breaks shows only when the service does that thing, since there is no monitor. `MemoryDenyWriteExecute` stops every Java service at start, which the restart check undoes. `ProtectSystem: strict` needs the service's writable directories.
- A failure that happens after the service accepted a connection (a refused write on its first request) is not detected.
- A child the service starts inherits the sandbox. That is the point, and a source of breakage.
- Services that run in containers are not sandboxed by this.

## Related pages

- [Mitigations](../mitigations.md)
- [Events](events.md)
