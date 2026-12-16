# Kernel Feature Blocking

The `kernel_feature_deny` action takes a kernel feature away from programs that do not need it, on Linux. Many kernel flaws are reached by an unprivileged user through a feature most hosts do not need that user to have: a user namespace, `io_uring`, the `bpf()` system call, the key system calls, `perf_event_open()`.

The host-wide switches for these (`user.max_user_namespaces`, `kernel.io_uring_disabled`, `kernel.unprivileged_bpf_disabled`, `kernel.perf_event_paranoid`) take the feature from everyone, cannot be monitored, and break the containers and sandboxes that need it. This action refuses the feature to non-root processes except the programs you name, or to named programs only.

It works on Linux. It needs sensor version 5.6.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [linux]
action:
  type: kernel_feature_deny
  args:
    feature: user_namespaces        # see the table
    callers: non_root               # non_root (default) or all
    allow:                          # host-wide form: every caller is refused except these programs (0 to 16)
      - {path: /usr/bin/podman}
```

The named form refuses only the programs listed:

```yaml
action:
  type: kernel_feature_deny
  args:
    feature: bpf
    only:                           # named form: only these programs are refused (1 to 16)
      - {path: /opt/gitea/gitea}
```

`allow` and `only` cannot both be set. With neither, the record is the host-wide form with an empty allow list. An entry is the absolute path of a binary, never a script.

## Features

| `feature` | What is refused | What it can break |
| --- | --- | --- |
| `user_namespaces` | Creating a user namespace (`clone`, `clone3` or `unshare` with `CLONE_NEWUSER`). | bubblewrap and flatpak, rootless podman (unless you name `/usr/bin/podman`), Chromium and Chrome where they have no setuid sandbox ("No usable sandbox"; name the browser's real binary, not its launcher script), `unshare -U`. Under `callers: non_root`, Docker, rootful podman, strict snaps, systemd units and `su` keep working. |
| `io_uring` | Creating an io_uring instance (`io_uring_setup`). | Programs that use io_uring as a non-root user (some databases and runtimes; most fall back). |
| `bpf` | The `bpf()` system call. | Non-root tracing and observability tools. |
| `keyctl` | Allocating a key or keyring (`add_key`, `request_key`, joining a new session keyring). Other key operations on keys that exist go through. | Kerberos credential caches of type KEYRING, eCryptfs, programs that keep secrets in the session keyring. |
| `perf_event_open` | `perf_event_open()`. | `perf` and profilers run as a user. |

A refused call fails with "operation not permitted", the answer the host's own switches give, and software takes its ordinary "not allowed" path. Other namespaces can be created by unprivileged callers only inside a user namespace they made first, so `user_namespaces` closes that class.

### Which form each feature takes

- `keyctl` and `bpf` take the **named form only** (`only` is required). Systemd's service starts, `runc` and `crun` allocate keys, and systemd, `runc` and `crun` call `bpf()`, so a host-wide deny of either would break service starts and containers whatever its allow list.
- `callers: all` also refuses root. It is accepted with the named form for every feature, and with the host-wide form for `user_namespaces` and `io_uring` only. The system's service manager is always exempt, so systemd units keep working under it. Docker and podman do not: a rule for all callers can break them (see [Container hosts](#container-hosts)). Rules for `non_root` callers, and `io_uring` for all callers, leave Docker, podman and snap alone.

## Who is judged

`callers: non_root` (the default) exempts a caller only when both its real and effective user ids, in the initial user namespace, are 0. Root needs no kernel bug to be root. A setuid-root program that a user runs (real user not root, effective user root) is still judged, like any other non-root caller. With `callers: all`, root is judged too.

Never judged, whatever the record says: kernel threads, the sensor's own process, and the system's service manager (PID 1, its helper that sets up a unit's sandbox, and `systemd-executor`, only when they run as root). Every user's own `systemd --user` manager is judged like any other program, so an unprivileged user cannot have a user namespace made for them through their own `PrivateUsers=yes` unit.

A container whose root is mapped to a non-zero host user id is judged under `non_root`. A container whose root is the host's root is judged only under `callers: all`.

### Entries

The sensor identifies an entry's program by the kernel's own key for the file. When the file is in a directory owned by root, the sensor also matches it by its name in that directory, so a package upgrade that replaces the binary by renaming keeps matching. A file in a directory a user can write is matched by its identity only.

- A script is refused: a process running a script has the interpreter as its program, so the entry would match nothing. The sensor says which interpreter. A launcher such as `/usr/bin/jenkins` is often a shell wrapper whose process is `java`: name the real binary.
- Naming an interpreter (a shell, Python, Perl) draws the validation warning `kernel_feature_shared_runtime`, because every script it runs would match.
- A path that does not exist yet is kept, since the program may be installed later. It starts matching on the first check after it exists.
- An allowed program that an upgrade replaced is refused until the sensor's next regular check re-keys it, at most 60 seconds. The refusals in that gap are reported as blocks.

### Container hosts

Docker and containerd with runc 1.2 or later start a container's first process (`runc init`) from a private copy of the runc binary, held on an overlay file system with a device of its own. The sensor identifies a program by the file's device and inode, so the copy does not match the key of `/usr/sbin/runc`, and naming runc in a rule neither refuses nor exempts the container's start.

- Use `callers: non_root` for `keyctl` and `bpf` on hosts that run containers, or do not name these two features there. In the sensor's tests, a `callers: all` rule that judges the container's init on these features refuses its session keyring and `docker run` fails (exit code 125), and the runtime cannot be exempted by naming it.
- A `user_namespaces` rule for all callers breaks Docker and podman unless the runtime is exempted. With runc 1.2 or later that exemption does not reach the container's init, so use `callers: non_root` there too, and check in [monitor mode](monitor.md) first.
- Rootless podman needs `/usr/bin/podman` named as an exception under a `user_namespaces` rule for non-root callers.

## Several records on one feature

Records are flat, so two CVEs may each restrict the same feature. A call is refused when any holder refuses it: the allow lists of host-wide records intersect (a program passes only if every one allows it), and the `only` lists of named records unite. A feature holds at most 8 records, at most 16 programs per record and 256 program keys per sensor, over every feature. Past these, the sensor refuses the record and writes nothing.

## What the sensor needs on the host

The sensor attaches small kernel programs, only while a record holds the feature, and detaches them when the last record goes. It uses the kernel's security hooks where it has them and a function-entry override otherwise, and it checks that the program runs. Where a feature is held through a system call wrapper, the sensor covers every system call ABI the kernel exposes, so a 32-bit program cannot slip past.

- When no program attaches and runs for the feature on this kernel, the sensor answers `unsupported` with `feature_enforcer_unavailable`, and says what it found. The same answer is given when a 32-bit ABI is enabled on the host and its entry point cannot be hooked: the record is never reported mitigated while a 32-bit call passes. The sensor asks again after 7 days.
- A 5.4 kernel, such as Ubuntu 20.04's, answers every feature `unsupported`.
- A feature the kernel does not have (`io_uring` on Rocky Linux 8) answers `not_applicable`.
- A host switch that already refuses the feature to every caller (`kernel.io_uring_disabled=2`, the default on RHEL 9 and 10 and derivatives, or `user.max_user_namespaces=0`) leaves nothing to do today. The record is still applied for the day the switch is lowered, and the status shows the switch.

## How the sensor verifies it

The sensor reads the rule's keys back and checks that the programs are attached. Then it runs a **self-probe**: it forks a child that stays root with full capabilities and makes the feature's call once. Verification succeeds only when the call failed with "operation not permitted" and the program's own probe counter moved. The probe runs as root so that the host's own switches for unprivileged callers cannot stop it before the sensor's hook. The sensor always judges its own probe child, whatever `callers` says and although root is otherwise not judged under `callers: non_root`, so the default form is verified the same way as `callers: all`. The probe's call is never reported as a block. After a removal, a new probe child must be allowed.

If a kernel program attached but never runs (as on Ubuntu 20.04 and 22.04, where BPF is not an active security module), the counter does not move and verification fails.

## Blocks, monitor mode and in-use

The action can run in [monitor mode](monitor.md): the sensor refuses nothing and counts each call a record would have refused. Counts are exact even when the event queue drops.

A block or a would-block is reported as a [`mitigation.blocked` or `mitigation.would_block` event](events.md) with `kind: kernel_feature`, the `feature`, the process (`pid`, `tid`, `comm`, `image` and `uid`) and the `hook` that judged. Repeated ones are folded per program and feature.

The in-use check looks for processes the rule would refuse that already use the feature: a user namespace other than the initial one (`userns_procs`), an io_uring descriptor (`io_uring_fds`), a bpf descriptor (`bpf_fds`) or a perf descriptor (`perf_fds`). `keyctl` has none.

## Limits

- A namespace or descriptor made **before** the rule keeps working. The rule refuses only new ones, and a process can still join (`setns`) a user namespace that existed before.
- Root, and containers whose root is the host's root, are judged only under `callers: all`.
- On hosts with runc 1.2 or later, naming the container runtime does not exempt a container's start from a `callers: all` rule ([Container hosts](#container-hosts)).
- If a failed program cannot be attached at first, the sensor remembers it until its kernel module restarts.
- The kernel programs belong to the sensor process. When that process exits for any reason (it is stopped, upgraded, restarted or killed), they are detached and calls are not judged until the sensor runs again. A sensor process that is merely paused (suspended but still alive) keeps them attached and judging.
- The mitigation is gone after an offline reboot until the sensor runs again.
- The cost is bounded. A host with no rule runs no kernel program. With a rule, `fork` and `clone` pay a small cost only on kernels that use the older hook (about 0.2 to 0.4 microseconds per call). A refused call costs the refused caller only.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
