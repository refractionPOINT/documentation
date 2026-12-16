# Scheduled Task Disabling

The `scheduled_task_disable` action disables one scheduled task on a Windows host, so that the Task Scheduler no longer runs it. Use it where a flaw is reached through a task the host does not need. An instance of the task that is already running is not stopped.

It works on Windows only, on Windows 10 version 1607, Windows Server 2016 and later. An older Windows answers `unsupported` with `platform_unsupported`. It needs sensor version 5.5.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [windows]
action:
  type: scheduled_task_disable
  args:
    task: \Microsoft\Windows\WindowsAI\Recall\PolicyConfiguration
```

- `task` is the task's full path in the Task Scheduler, starting with `\`. It has 1 to 8 components and at most 512 bytes of printable ASCII. A component is 1 to 255 characters, is not `.`, and has none of `< > : " / | ? *`.

`task` is the only argument, and a record names one task. Any other argument, `also` and `allow_remote_access_loss` included, is refused (`action_args_invalid`), and so is any other problem with the form of `task`.

### Tasks a record may not name

- **A path with a `..` component** (`path_traversal`).
- **The sensor's own tasks** (`self_protected`).
- **Protected tasks** (`unit_protected`): a task, at any depth, in one of these folders:

| Folder |
| --- |
| `\Microsoft\Windows\WindowsUpdate\` |
| `\Microsoft\Windows\UpdateOrchestrator\` |
| `\Microsoft\Windows\WaaSMedic\` |
| `\Microsoft\Windows\Windows Defender\` |
| `\Microsoft\Windows\InstallService\` |
| `\Microsoft\Windows\SoftwareProtectionPlatform\` |

## How the sensor applies it

Before it changes anything, the sensor checks the host. Each answer below writes nothing.

- **The task exists.** One that does not is `not_applicable` with `target_missing`. One that cannot be read is `failed` with `host_read_failed`.
- **There is something to do.** A task that is already disabled is `not_applicable` with `target_disabled`.

The sensor then disables the task through the Task Scheduler, by setting the task's enabled flag to off. It never edits the task's files, and it does not stop an instance that is running. If the Task Scheduler refuses the change, the answer is `failed` with `host_write_failed` and nothing is left behind.

The flag is part of the task, so the mitigation holds while the sensor is stopped and through a reboot.

## How the sensor verifies it

The sensor reads the task back from the Task Scheduler: it must exist and be disabled. The reply also carries the number of instances still running. A change that does not read back is undone, and the answer is `failed` with `verify_failed`.

## Blocks, monitor mode and in-use

Once applied, the Task Scheduler does not run the task, and a run that did not happen raises no event the sensor reads. No block is reported.

The action can run in [monitor mode](monitor.md). The sensor then changes nothing, and reads the task's last run time on every regular check:

- A task with an instance running when monitoring starts is a would-block at once (`kind: task_running`), with the `task` and the number of `instances`. With none running, a last run time in the very second monitoring starts is counted as a `task_run`.
- A last run time that changed since the previous read is a would-block (`kind: task_run`), with the `task` and the `last_run_time`. It means at least one run: several runs between two reads count as one, and the report says so with `count_lower_bound: true`. The time has whole seconds, so a value in the second of the read is left for the next check. A task deleted and created again reads as a change.
- When the last run time cannot be read, the request is answered `unsupported` with `monitor_unavailable`. If it stops being readable later, the window is marked `observer_unavailable`, and the host classifies as `incomplete`, never clean.

A would-block is reported as a [`mitigation.would_block` event](events.md). It names the task, not the program the task runs or what started it, so the culprit's process stays empty.

The in-use check (`task_running`) answers yes when the task has a running instance, and `unknown` when the Task Scheduler does not answer. With `when_in_use: skip`, a host that answers yes is skipped.

## Drift and removal

A task that is enabled again, or that no longer exists, is reported as drift. The sensor does not disable it again.

Removal enables the task again when it is still disabled. A task that someone already enabled is left as it is. A task that no longer exists or cannot be read makes the removal change nothing and answer `drift` with `host_changed`.

The mitigation survives a reboot and is removed when the sensor is uninstalled, and when the sensor is deleted. It is described under `HKLM\SOFTWARE\LimaCharlie\Mitigation\<id>`, in a `Description` value with the task's path and the manual undo:

```batch
schtasks /Change /TN "<path>" /ENABLE
```

Then delete that key.

## Limits

- One task per record, named by its full path. There is no folder or wildcard form.
- A running instance is not stopped: a run in progress goes on to its end.
- The action disables the task. It does not block the program the task runs.
- Nothing stops the task from being enabled again. That is reported as drift, not prevented.
- No block is reported once the task is disabled. In monitor mode the count of runs is a lower bound, and the report does not name what started a run.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
- [Windows Service Disabling](windows-service-disable.md)
- [Kernel Driver Disabling](driver-disable.md)
