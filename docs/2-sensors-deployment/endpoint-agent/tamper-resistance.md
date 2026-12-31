# Tamper Resistance

An attacker who gains administrator rights on a host will often try to switch off its security tools first. The LimaCharlie sensor is built to make that hard to do, and, paired with the alerts described below, hard to do unnoticed.

## Sealing a sensor

Sealing locks the installed sensor down on Windows, macOS and Linux. Once a sensor is sealed, local users, administrators and root included, can no longer stop, replace or uninstall it with the usual operating system tools, such as the Services console or `sc.exe` on Windows, `launchctl` on macOS, `systemctl stop` on Linux, or the sensor's own uninstall command. Attempts the sensor blocks are reported to the cloud. What is enforced varies by platform and, on Linux, by how the sensor is deployed: see [Platform notes](#platform-notes).

Sealing macOS and Linux sensors requires sensor version 5.5.0 or later.

The seal stays in effect across restarts and reboots, including while the host is offline. It is also recorded in the cloud and applied again every time the sensor connects. You can seal sensors:

- in the web app, with the **Seal** control on the sensor's page,
- with the CLI: `limacharlie endpoint-policy seal --sid <SID> --confirm`, and `limacharlie endpoint-policy unseal --sid <SID> --confirm` to lift it,
- automatically, with the [`seal` response action](../../8-reference/response-actions.md#seal) in a D&R rule, for example on every new sensor or on sensors that carry a given tag.

Sealing does not change what the sensor collects or how it responds to tasks, with one exception. From sensor version 5.5.0, a sealed sensor only installs an on-disk agent that enforces the seal, which is version 5.5.0 or later: an [`upgrade_core`](../../8-reference/endpoint-commands.md#upgrade_core) to a lower version, every 5.3 and 5.4 release included, is answered with `ERROR` `5` (access denied) in `SERVICE_UPGRADE_REP` and nothing is installed. Unseal the sensor first to install such a version.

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

The `--unseal` option is part of the [on-disk agent](components.md) from version 5.5.0 (no 5.3 or 5.4 release has it), and it is accepted only from the installed binary, not from a copy of it elsewhere. The organization's sensor version does not change the on-disk agent: a sensor can be sealed on a host whose on-disk agent is older, and that host has no `--unseal` option until the agent is [upgraded](service-upgrades.md).

### Platform notes

- **macOS:** deploy the sensor through your MDM with a profile that prevents users from removing its system extension and grants it Full Disk Access, so that neither can be switched off from System Settings.
- **Linux:** what the seal enforces depends on the kernel and on how the sensor is deployed. The protection that refuses signals, debugger attachment and changes to the sensor's files is enforced in the kernel with eBPF, and only for a sensor installed as the host's systemd service. It is complete where the BPF LSM is active, partial on a kernel built with the BPF LSM but not running it, and absent on a kernel that cannot load it (no eBPF or BTF, or without the BPF LSM's hooks, such as Ubuntu 18.04's 5.4). A sensor that runs in a container (Docker, a Kubernetes DaemonSet), on a host without systemd, or that is started by hand does not get it either: there the seal is recorded and the sensor's own uninstall command is refused, but stopping or removing the sensor with operating system tools is not blocked. The sensor reports the protection it achieved in its seal status.
- **All platforms:** a determined administrator with full control of the machine, for example through a recovery boot or kernel-level access, can still get around local protections. That is what the alerts below are for.

## Signed components

Every component the cloud sends to the sensor is cryptographically signed by LimaCharlie, and the sensor checks that signature before running it.

## Make tampering loud

No local protection stops every attacker who has full control of a machine. Pair sealing with detection, so that an attempt is reported even when it succeeds:

- alert on commands that stop, uninstall or block the sensor, its service or its files,
- alert on sensors that [stop sending data](../troubleshooting/non-responding-sensors.md) or [go offline](../troubleshooting/non-responding-sensors.md#alert-when-an-endpoint-agent-goes-offline).

Both alerts are raised in LimaCharlie's cloud, where an attacker on the host cannot erase them.
