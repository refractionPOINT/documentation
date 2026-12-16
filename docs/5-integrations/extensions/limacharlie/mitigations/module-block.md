# Kernel Module Blocking

The `module_block` action stops `modprobe` from loading a kernel module on a Linux host, and unloads the module when nothing uses it. Use it when a flaw is in a module the host does not need, such as a network protocol or a file system that the kernel loads the first time something asks for it.

It works on Linux. It needs sensor version 5.5.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [linux]
action:
  type: module_block
  args:
    module: esp4          # the module to block
    also: [esp6, rxrpc]   # optional: up to 8 more modules, blocked with it
```

- `module` is required: one kernel module name, 1 to 56 characters of `A-Z a-z 0-9 _ -`.
- `also` is optional: at most 8 more names, each under the same rule. A name listed twice is refused, and `-` and `_` count as the same character, as they do for the kernel.

A name outside these bounds, or any other argument, is refused with `action_args_invalid`. The record language protects no module name: which modules a host can lose is for the approver to judge, and [monitor mode](monitor.md) shows what asks for them.

A mitigation covers its modules together: it is applied only when every module it names can be blocked.

## How the sensor applies it

The sensor first reads the host. It writes nothing and gives one of these answers when it finds:

| What the sensor finds | Answer |
| --- | --- |
| A module is built into the kernel (the kernel's `modules.builtin` lists it). No `modprobe` rule can block it. | `not_applicable` with `module_builtin` |
| Another `.conf` file in `/etc/modprobe.d`, `/run/modprobe.d`, `/usr/local/lib/modprobe.d`, `/usr/lib/modprobe.d` or `/lib/modprobe.d` has an `install` line for a module whose command is anything other than `true` or `false` (alone, or as `/bin/true`, `/bin/false`, `/usr/bin/true` or `/usr/bin/false`), or a file there cannot be read. Of two files with the same name, only the one in the first directory of that list is read. | `failed` with `module_rule_conflict`, naming the file |
| The running kernel has none of the modules: not loaded, not built in, and not in its `modules.dep`. | `not_applicable` with `target_missing` |
| `/proc/modules` or the kernel's `modules.builtin` cannot be read, as in some containers and on WSL2, so a block could not be verified. | `failed` with `host_read_failed` |
| A file with other content already has the name of the sensor's rule file. | `failed` with `module_rule_conflict` |
| A symbolic link is in the rule file's path. | `refused` with `symlink_in_path` |

When the kernel has some of the modules and not others, the rule is written for all of them, and the answer says which ones this kernel does not have.

Then:

1. It writes `/etc/modprobe.d/zz-limacharlie-mitigation-<id>.conf`, mode 0644, and creates `/etc/modprobe.d` when the host has none. The file starts with a header that names the mitigation and says how to undo it (delete the file), followed by two lines per module.
2. It unloads each named module that is loaded and that nothing uses: a reference count of 0 and no holders. An unload is never forced.

```text
install esp4 /bin/false
blacklist esp4
```

A module that is loaded and in use stays loaded. The answer is then `pending_reboot` with `module_in_use`: the module is blocked from now on, and `modprobe` does not load it at the next boot. A module that comes into use between the sensor's look and the unload is answered the same way. When the kernel refuses an unload for another reason, the answer is `pending_reboot` with `module_unload_refused`.

After the reboot the sensor looks again. A module that is still loaded then makes the mitigation `failed` with `module_loaded_at_boot`: it is loaded from the initramfs, which only rebuilding the initramfs can change, and the sensor does not rebuild it. The rule file stays in place, where it still refuses later loads, until the mitigation is removed.

The rule is a file that `modprobe` reads, so it holds through a reboot and while the sensor is stopped.

## How the sensor verifies it

A module counts as blocked only on positive evidence of every part:

- the rule file is in place and its SHA-256 is that of the content the sensor writes;
- `/proc/modules` was read and does not list the module;
- the kernel's `modules.builtin` was read and does not list it;
- no other `install` rule for it is in conflict.

What cannot be read is never taken as "not loaded". The mitigation is verified when every module is blocked, and the reply's evidence has one entry per module: `blocked`, `loaded`, `builtin`, `refcnt`, `holders` and `conflicts`.

## Blocks, monitor mode and in-use

**Blocks.** An enforced record reports a block when the kernel itself asks for a blocked module, by its name or by an alias of it (the sensor matches aliases through the kernel's `modules.alias`). The sensor's report carries the `module`, the name `requested`, a `process` and a `source`: `module_request` where the sensor reads the kernel's module requests, and `modprobe_exec` where it does not and sees the kernel's `modprobe` helper start instead. A `modprobe` that a user runs is refused by the same rule, but it is not reported as a block.

**Monitor mode.** The action can run in [monitor mode](monitor.md): the sensor writes no rule, unloads nothing, and counts what the rule would have refused. That is the kernel's own requests, as above, and a `modprobe` or `kmod modprobe` command that names the module, run by a user (`modprobe_user`). A removal (`-r`), a dry run and the options that only print are not counted. A user's command is judged from its command line, so the count can be high.

- A host where neither the kernel's module requests nor complete process events reach the sensor answers `unsupported` with `monitor_unavailable`.
- When the sensor's queue of module requests or process events drops records, the window is marked incomplete (`queue_lost`), never clean.
- A monitored module block can be [tested](monitor.md#run-a-test).

**In-use.** The in-use check (`module_refs`) answers yes when a named module is loaded and has references beyond the holders this record also blocks, or is held by a module the record does not block. For the IPsec modules (`esp4`, `esp6`, `ah4`, `ah6`, `ipcomp`, `ipcomp6`, `xfrm_user`, `af_key`) it also answers yes when the host holds IPsec security associations.

## Drift and removal

The sensor checks the mitigation when it starts and on its regular check. Each of these is drift:

- the rule file was removed or changed;
- another `install` rule for a named module appeared;
- a named module is loaded while the rule file is in place, for example one loaded with `insmod`.

Drift is reported once, as a [`mitigation.drift` event](events.md), and the sensor repairs nothing: it does not rewrite the file or unload the module. If a later check finds the block in force again, the mitigation is active again. A check that cannot read `/proc/modules` or `modules.builtin` concludes nothing (`host_read_failed`); it is not drift.

Removal deletes the rule file, and `/etc/modprobe.d` too when the apply created it and it is empty. A rule file that someone changed is left in place, and the removal answers `drift` with `host_changed`. The sensor does not load the modules again: the kernel loads one on demand once the rule is gone.

The mitigation survives a reboot. The sensor removes it at its expiry, when the sensor is uninstalled, and when the sensor is deleted.

## Limits

- A module built into the kernel cannot be blocked.
- A module in use stays loaded, and usable, until the host restarts. The sensor never forces an unload and never restarts the host.
- A module the initramfs loads comes back at every boot (`module_loaded_at_boot`).
- The rule binds `modprobe`. A module loaded another way, such as with `insmod`, is not refused, and shows as drift at the sensor's next check.
- Only loads the kernel asks for are reported as blocks.
- On a host where `/proc/modules` or the kernel's `modules.builtin` cannot be read, nothing is written.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
- [Kernel feature blocking](kernel-feature-deny.md)
- [Kernel parameter setting](sysctl-set.md)
