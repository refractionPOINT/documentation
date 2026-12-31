# Kernel Driver Disabling

The `driver_disable` action sets the start type of a Windows kernel driver to Disabled, so that it can no longer be loaded. Use it for a flaw in a driver the host does not need. A driver that is already loaded stays loaded until the host restarts: the action never unloads one.

It works on Windows only, on Windows 10 version 1607, Windows Server 2016 and later. An older Windows answers `unsupported` with `platform_unsupported`. It needs sensor version 5.5.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [windows]
action:
  type: driver_disable
  args:
    driver: CldFlt                    # the driver's service name
    allow_remote_access_loss: false   # default false
```

- `driver` is the name the Service Control Manager knows the driver by, not the file name of its image: a letter or digit, then up to 79 letters, digits, `.`, `_` or `-`. A record names one driver.
- `allow_remote_access_loss` is needed for the remote access drivers named below.

A name that ends in `_` and 4 to 8 hexadecimal digits, the form of a per-user instance, is refused (`action_args_invalid`), and so is any other problem with the form of an argument.

### Drivers a record may not name

- **The sensor's own driver** (`self_protected`). A driver whose image is the sensor's is refused on the host in the same way.
- **Protected drivers** (`unit_protected`): `HTTP`, `Tcpip`, `Tcpip6`, `AFD`, `NDIS`, `FltMgr`, `rdbss`, `mrxsmb`, `mrxsmb20`, `WdFilter`, `WdNisDrv`, `WdBoot`, `CI`, `ksecdd`, `cng`, `Ntfs`, `volmgr`, `partmgr` and `disk`.
- **Remote access drivers** are accepted only with `allow_remote_access_loss: true` (otherwise `remote_access_loss_not_allowed`): `srv2`, `srvnet`, `NetBT` and `TermDD`.
- **A boot-start or system-start driver.** The host answers `refused` with `driver_boot_start`: disabling one could make the host unbootable.
- **A Win32 service.** A name that is a service and not a driver on the host is `refused` with `target_not_regular`: use [`windows_service_disable`](windows-service-disable.md).

## How the sensor applies it

Before it changes anything, the sensor checks the host. Each answer below writes nothing.

- **The driver is installed.** One that is not is `not_applicable` with `unit_not_found`. One that cannot be read is `failed` with `host_read_failed`.
- **There is something to do.** A driver that is already Disabled and not loaded is `not_applicable` with `target_disabled`.

The sensor then sets the driver's start type to Disabled through the Service Control Manager. It does not stop or unload the driver. What the answer is depends on whether the driver is loaded:

- **Not loaded.** The mitigation is applied and verified at once.
- **Loaded.** The answer is `pending_reboot` with `driver_in_use`. The driver will not load from the next boot. Until then it stays loaded, and the Service Control Manager can still start it. A load that happens while the sensor applies the change is answered the same way.

The start type is the driver's own configuration, so the mitigation holds while the sensor is stopped and through a reboot.

## How the sensor verifies it

The sensor reads the driver back from the Service Control Manager: its start type must be Disabled and it must not be loaded. A driver that was loaded at the apply is expected to stay loaded for the rest of that boot, and the mitigation stays `pending_reboot` until the host restarts.

After a restart the sensor reads it again. Disabled and not loaded, the mitigation is confirmed. A driver that is loaded after a reboot although it is disabled means something loads it another way: the mitigation is reported `failed` with `driver_loaded_at_boot`, and a drift event is sent. The start type stays Disabled until the mitigation is removed.

## Blocks, monitor mode and in-use

Once applied, a refused load raises no event the sensor reads, so no block is reported.

The action can run in [monitor mode](monitor.md). The sensor then changes nothing, and its own kernel driver counts every load of an image with the file name of the driver's image. That file name is the last part of the driver's image path, or `<driver>.sys` when the driver has no image path.

- A driver that is loaded when monitoring starts, or found loaded after a boot since, is a would-block (`kind: driver_loaded`) with the `driver`, its `image_path` and `at` (`monitor_start` or `boot`).
- Each load since is a would-block (`kind: driver_load`) with the `driver`, the `image_file` and the number of `loads`.
- When the sensor's driver loses the watch, because it was loaded again, the sensor places it again and the host's window starts again. A driver state that cannot be read on a check marks the window `observer_unavailable`, and the host classifies as `incomplete`, never clean.
- The request is answered `unsupported` with `monitor_unavailable` when the sensor's kernel driver is not loaded or is an older one that does not count image loads, when the driver cannot be read, or when its image file name is not one the sensor's driver can watch (1 to 64 visible ASCII characters).

A would-block is reported as a [`mitigation.would_block` event](events.md). It names the driver and its image, not the program that asked for the load, so the culprit's process stays empty.

The in-use check (`driver_loaded`) answers yes when the driver is loaded. For a file system minifilter the answer names the volumes it is attached to. The answer is no when the driver is not loaded or not installed. With `when_in_use: skip`, a host where the driver is loaded is skipped. With `when_in_use: apply` it is disabled there and answers `pending_reboot`.

## Drift and removal

A driver whose start type is no longer Disabled, that is no longer installed, or that is loaded although it was not at the apply is reported as drift. The sensor does not disable it again.

Removal first reads the driver. If it is no longer installed or cannot be read, or its start type is neither Disabled nor the one it had, the removal changes nothing and answers `drift` with `host_changed`. A driver whose start type someone already put back is left as it is. Otherwise the sensor restores the start type the driver had. If the driver was loaded at the apply and is not loaded now, the sensor also tries to start it. When it is still not loaded after that, the removal is answered `pending_reboot`, and completes after the next boot.

The mitigation survives a reboot and is removed when the sensor is uninstalled, and when the sensor is deleted. It is described under `HKLM\SOFTWARE\LimaCharlie\Mitigation\<id>`, in a `Description` value with the start type the driver had and whether it was loaded, and the manual undo:

```batch
sc config <name> start= <auto or demand>
sc start <name>
```

Then delete that key.

## Limits

- The action never unloads a driver. On a host where the driver is loaded, the mitigation has no effect until the host restarts.
- A boot-start or system-start driver cannot be disabled.
- One driver per record.
- No block is reported once the driver is disabled. Monitor mode counts loads and does not name what asked for them.
- Monitor mode needs the sensor's kernel driver. It matches a load by the image's file name, so another image with the same file name is counted too.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
- [Windows Service Disabling](windows-service-disable.md)
- [Scheduled Task Disabling](scheduled-task-disable.md)
