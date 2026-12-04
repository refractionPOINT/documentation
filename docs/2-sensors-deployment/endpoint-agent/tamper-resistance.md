# Tamper Resistance

An attacker who gains administrator rights on a host will often try to switch off its security tools first. The LimaCharlie sensor is built to make that hard to do, and, paired with the alerts described below, hard to do unnoticed.

## Sealing a sensor

Sealing locks the installed sensor down on Windows, macOS and Linux. Once a sensor is sealed, local users, administrators and root included, can no longer stop, replace or uninstall it with the usual operating system tools, such as the Services console or `sc.exe` on Windows, `launchctl` on macOS, `systemctl stop` on Linux, or the sensor's own uninstall command. Attempts the sensor blocks are reported to the cloud.

Sealing macOS and Linux sensors requires sensor version 5.5.0 or later.

The seal stays in effect across restarts and reboots, including while the host is offline. It is also recorded in the cloud and applied again every time the sensor connects. You can seal sensors:

- in the web app, with the **Seal** control on the sensor's page,
- with the CLI: `limacharlie endpoint-policy seal --sid <SID> --confirm`, and `limacharlie endpoint-policy unseal --sid <SID> --confirm` to lift it,
- automatically, with the [`seal` response action](../../8-reference/response-actions.md#seal) in a D&R rule, for example on every new sensor or on sensors that carry a given tag.

Sealing does not change what the sensor collects or how it responds to tasks.

### Removing a sealed sensor

Only your LimaCharlie organization can lift the seal. Any of these releases it:

- unsealing the sensor (web app, CLI or `unseal` response action),
- uninstalling it from the cloud with the [`uninstall`](../../8-reference/endpoint-commands.md#uninstall) command,
- deleting the sensor, or the organization it belongs to: the sensor releases its seal the next time it reaches LimaCharlie,
- an offline unseal code, described below.

### Unsealing a host that cannot reach LimaCharlie

If a sealed host cannot reach LimaCharlie, request an unseal code for that sensor through the API:

```text
POST https://api.limacharlie.io/v1/{sid}/seal/unseal_token?lifetime=<seconds>
```

The call needs the `sensor.task` permission. The code works for that one sensor only and expires after `lifetime` seconds (24 hours by default, 7 days at most). Every code issued is recorded in your organization's audit log.

Then, on the host, run the installed sensor binary with the code, as root or as an elevated administrator:

```text
rphcp --unseal <code>
```

The running sensor checks the code and lifts the seal. If your organization still wants the sensor sealed, it is sealed again once it reconnects, so also unseal it in the cloud if the change should be permanent.

### Platform notes

- **macOS:** deploy the sensor through your MDM with a profile that prevents users from removing its system extension and grants it Full Disk Access, so that neither can be switched off from System Settings.
- **Linux:** the strength of the seal depends on the kernel's capabilities. The sensor reports the protection it achieved in its seal status.
- **All platforms:** a determined administrator with full control of the machine, for example through a recovery boot or kernel-level access, can still get around local protections. That is what the alerts below are for.

## Signed components

Every component the cloud sends to the sensor is cryptographically signed by LimaCharlie, and the sensor checks that signature before running it.

## Make tampering loud

No local protection stops every attacker who has full control of a machine. Pair sealing with detection, so that an attempt is reported even when it succeeds:

- alert on commands that stop, uninstall or block the sensor, its service or its files,
- alert on sensors that [stop sending data](../troubleshooting/non-responding-sensors.md).

Both alerts are raised in LimaCharlie's cloud, where an attacker on the host cannot erase them.
