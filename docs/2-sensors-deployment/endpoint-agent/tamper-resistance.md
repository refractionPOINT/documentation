# Tamper Resistance

An attacker who gains administrator rights on a host will often try to switch off its security tools first. The LimaCharlie sensor is built to make that hard to do, and, paired with the alerts described below, hard to do unnoticed.

## Sealing a sensor (Windows)

Sealing locks the installed sensor down. Once a sensor is sealed, local users, administrators included, can no longer stop, replace or uninstall it with the usual Windows tools, such as the Services console, `sc.exe` or the sensor's own uninstall command.

Only your LimaCharlie organization can lift the seal. To remove a sealed sensor, uninstall it from the cloud with the [`uninstall`](../../8-reference/endpoint-commands.md#uninstall) command, or unseal it first and then remove it locally.

The seal is recorded in the cloud and applied again every time the sensor connects, so it holds across restarts and reboots. You can seal sensors:

- in the web app, with the **Seal** control on the sensor's page,
- with the CLI: `limacharlie endpoint-policy seal --sid <SID> --confirm`, and `limacharlie endpoint-policy unseal --sid <SID> --confirm` to lift it,
- automatically, with the [`seal` response action](../../8-reference/response-actions.md#seal) in a D&R rule, for example on every new Windows sensor or on sensors that carry a given tag.

Sealing does not change what the sensor collects or how it responds to tasks.

## Signed components

Every component the cloud sends to the sensor is cryptographically signed by LimaCharlie, and the sensor checks that signature before running it.

## Make tampering loud

No local protection stops every attacker who has full control of a machine. Pair sealing with detection, so that an attempt is reported even when it succeeds:

- alert on commands that stop, uninstall or block the sensor, its service or its files,
- alert on sensors that [stop sending data](../troubleshooting/non-responding-sensors.md).

Both alerts are raised in LimaCharlie's cloud, where an attacker on the host cannot erase them.
