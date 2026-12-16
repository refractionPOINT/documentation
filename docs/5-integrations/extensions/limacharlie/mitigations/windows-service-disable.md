# Windows Service Disabling

The `windows_service_disable` action sets Windows services to the start type Disabled and stops them. Use it for a flaw in a service the host does not need, where the workaround is to turn the service off until a patch is installed.

It works on Windows only, on Windows 10 version 1607, Windows Server 2016 and later. An older Windows answers `unsupported` with `platform_unsupported`. It needs sensor version 5.5.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [windows]
action:
  type: windows_service_disable
  args:
    service: Spooler                  # the service name, not the display name
    also: [Fax]                       # optional, at most 8 more, distinct
    allow_remote_access_loss: false   # default false
```

- `service` is the name of a Win32 service: a letter or digit, then up to 79 letters, digits, `.`, `_` or `-`. It is the service name, not the display name.
- `also` names more services to disable with it, in the same form: at most 8, each listed once, compared without regard to case. It is how a record names the running services that depend on the first one.
- `allow_remote_access_loss` is needed for the remote access services named below.

A per-user service instance, whose name ends in `_` and 4 to 8 hexadecimal digits, is refused (`action_args_invalid`): name the service itself. Any other problem with the form of an argument is refused the same way.

### Services a record may not name

- **The sensor's own service** (`self_protected`). A service whose program is the sensor's is refused on the host in the same way.
- **Protected services** (`unit_protected`): `RpcSs`, `RpcEptMapper`, `DcomLaunch`, `LSM`, `SamSs`, `EventLog`, `Winmgmt`, `BFE`, `MpsSvc`, `WinDefend`, `Sense`, `WdNisSvc`, `SecurityHealthService`, `wscsvc`, `wuauserv`, `UsoSvc`, `WaaSMedicSvc`, `TrustedInstaller`, `msiserver`, `CryptSvc`, `KeyIso`, `Dnscache`, `Dhcp`, `nsi`, `NlaSvc`, `netprofm`, `LanmanWorkstation`, `Netlogon`, `W32Time`, `gpsvc`, `ProfSvc`, `Schedule`, `Power`, `PlugPlay`, `BrokerInfrastructure`, `SystemEventsBroker`, `CoreMessagingRegistrar` and `UserManager`. A service that Windows starts with launch protection (`SERVICE_LAUNCH_PROTECTED`) is refused on the host with the same code.
- **Remote access services** are accepted only with `allow_remote_access_loss: true` (otherwise `remote_access_loss_not_allowed`): `TermService`, `WinRM`, `sshd` and `LanmanServer`. Disabling one can lock out the tools you manage hosts with.
- **A kernel driver.** A name that is a driver on the host is `refused` with `target_not_regular`: use [`driver_disable`](driver-disable.md).

## How the sensor applies it

Before it changes anything, the sensor checks the host. Each answer below writes nothing.

- **Every service is installed.** One that is not is `not_applicable` with `unit_not_found`. One that cannot be read is `failed` with `host_read_failed`.
- **There is something to do.** When every service is already Disabled and stopped, the answer is `not_applicable` with `target_disabled`.
- **No running service is left without what it depends on.** When a running service of the record has running dependents that the record does not name, the answer is `refused` with `service_dependents_running`, and the detail names them: add them to `also`. A dependent that a record may not name is answered with its own refusal instead, so `also` never reaches a protected service.

The sensor then sets the start type of every service to Disabled through the Service Control Manager, keeping its delayed start setting. It stops the ones that run, a dependent before the service it depends on, and waits up to 30 seconds in all for them to stop. A service that refuses the stop, or has not stopped in that time, fails the apply (`command_failed`): the sensor puts every start type back and starts again what was running.

Service triggers are not edited. A Disabled service is not started by a trigger either. The start type is the service's own configuration, so the mitigation holds while the sensor is stopped and through a reboot.

## How the sensor verifies it

The sensor reads each service back from the Service Control Manager: its start type must be Disabled and it must not be running. A change that does not read back is undone, and the answer is `failed` with `verify_failed`.

## Blocks, monitor mode and in-use

Once applied, a start of the service is refused by Windows and raises no event the sensor reads, so no block is reported.

The action can run in [monitor mode](monitor.md). The sensor then changes nothing and counts the starts that enforce would have prevented:

- A service that is running when monitoring starts is a would-block at once (`kind: service_running`), with the `service` and the `pid` of its process: enforce would stop it now.
- Each later start is a would-block (`kind: service_start`) with the `service`, the `pid` of its process and `observed_by`: `notification`, `event_log`, `poll` or `start_pending`. The sensor takes the Service Control Manager's status notifications for each service (`notification`). On a server edition it also reads the System log's "entered the running state" records (event 7036, `event_log`), which a client edition does not write. Its regular check reads the service itself, which catches a start that the notifications never named (`poll`). A start still pending when the record is promoted, and not counted yet, is counted then (`start_pending`).
- A window in which a trace was lost classifies as `incomplete`, never clean. A start that only the log or the regular check saw marks it `notification_missed`. A notification that could not be registered again marks it `notification_rearm_failed`, a sensor thread kept from its notifications for more than 50 ms `watcher_starved`, a System log that wrapped or was cleared `event_log_gap`, and notifications or a log that could not be read on a check `observer_unavailable`.
- When the sensor restarts, its notifications start again from nothing. On a server edition the System log covers the stretch in between. On a client edition nothing does, so the host's window starts again from the restart.
- A service that is not installed or cannot be read, notifications that cannot be registered, or, on a server edition, a System log that cannot be read answer the request `unsupported` with `monitor_unavailable`.

A would-block is reported as a [`mitigation.would_block` event](events.md). It names the service and the process ID of the service, not the program that asked for the start, so the culprit's process stays empty.

The in-use check (`service_connections`) answers yes when a service of the record holds an established TCP connection, inbound or outbound, loopback included. A connection is attributed to a service by the service's own process or, in a shared `svchost`, by the connection's service tag. `LanmanServer` also answers yes with an open SMB session, and `TermService` with an active remote session. The answer is `unknown` when a service runs and nothing can be attributed to it, and no when none of them runs. With `when_in_use: skip`, a host that answers yes is skipped.

## Drift and removal

A service whose start type is no longer Disabled, that runs although it is Disabled, or that is no longer installed is reported as drift. The sensor does not disable or stop it again.

Removal first reads every service. If one is no longer installed or cannot be read, runs although it is Disabled, or has a start type that is neither Disabled nor the one it had, the removal changes nothing and answers `drift` with `host_changed`. Otherwise it restores the start type and the delayed start setting of each service that is still Disabled, and leaves one that someone already put back. It then starts the services that were running before the apply, each after the services it depends on, and waits up to 30 seconds in all. A service that was running and does not come back fails the removal with `unit_down_after_restart`.

The mitigation survives a reboot and is removed when the sensor is uninstalled, and when the sensor is deleted. It is described under `HKLM\SOFTWARE\LimaCharlie\Mitigation\<id>`, in a `Description` value that lists every service with the start type it had and whether it was running, with the manual undo:

```batch
sc config <name> start= <the start type before>
sc start <name>
```

Start only the services that were running, then delete that key.

## Limits

- Win32 services only. A kernel driver has its own action, [`driver_disable`](driver-disable.md).
- A stop ends the service's work in progress and drops its connections. Check the in-use answer of an [audit](../mitigations.md#how-a-mitigation-reaches-a-host), or run the record in monitor mode first.
- Nothing stops an administrator from setting the start type back. That is reported as drift, not prevented.
- No block is reported once the service is disabled. In monitor mode a would-block names the service, not what started it.
- In monitor mode on a client edition of Windows, the notifications are the only trace of a start, and a start they miss is caught only if the service is still running at the next regular check.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
- [Kernel Driver Disabling](driver-disable.md)
- [Scheduled Task Disabling](scheduled-task-disable.md)
- [Registry Value Setting](registry-set.md)
- [Linux Service Disabling](service-disable.md)
