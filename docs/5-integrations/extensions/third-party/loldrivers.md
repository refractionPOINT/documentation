# LOLDrivers

[LOLDrivers](https://www.loldrivers.io/) is a public list of Windows drivers that attackers use. It covers legitimate drivers with known vulnerabilities, which attackers load to gain kernel access or turn off security tools, and drivers that are malicious themselves.

The LOLDrivers extension keeps a copy of that list in your organization as a [lookup](../../../7-administration/config-hive/lookups.md), so your D&R rules can check whether a driver is on it. The extension is free.

## Enabling the Extension

Open the [LOLDrivers extension page](https://app.limacharlie.io/add-ons/extension-detail/loldrivers), select your organization and click **Subscribe**. Or use the CLI:

```bash
limacharlie --oid YOUR_OID extension subscribe --name loldrivers
```

There is nothing to configure. The extension creates the lookup when you subscribe and updates it every 12 hours.

## What It Creates

A lookup named `loldrivers`, tagged `ext:loldrivers`. Its keys are the MD5, SHA1 and SHA256 hashes of the drivers that LOLDrivers marks as verified.

Each entry has this metadata, copied from LOLDrivers:

| Field | Contents |
|-------|----------|
| `Id` | The ID of the driver's entry on LOLDrivers |
| `Category` | `vulnerable driver` or `malicious` |
| `MitreID` | The MITRE ATT&CK technique |
| `Commands` | How the driver is loaded and used |
| `Resources` | Links to more information |
| `Tags` | File names of the driver |

Don't edit the lookup: the next update replaces it. To add your own hashes, create a second lookup.

The extension creates no detection rule. Add one as shown below.

## Detecting the Drivers

This rule creates a detection when a Windows endpoint reports a binary whose hash is on the list:

```yaml
detect:
  event: CODE_IDENTITY
  op: and
  rules:
    - op: is windows
    - op: lookup
      path: event/HASH
      resource: hive://lookup/loldrivers
respond:
  - action: report
    name: Known vulnerable or malicious driver
```

`event/HASH` is the SHA256 of the file. The metadata of the matching entry is added to the detection, under `mtd/loldrivers`.

- [CODE_IDENTITY](../../../8-reference/edr-events.md#code_identity) events must be collected from your endpoints. The event is sent the first time a file is seen at a path, typically when it is executed or loaded, and not on every load.
- The rule checks new events only. A driver that was reported before you added the rule is checked again the next time the event is sent.
- A vulnerable driver can belong to software you use. Check the detection before you act on it, and add a [false positive rule](../../../3-detection-response/false-positives.md) if the driver is expected.

## Removing the Extension

Unsubscribing deletes the `loldrivers` lookup. Disable or delete the rules that use it.

## See Also

- [Lookups](../../../7-administration/config-hive/lookups.md)
- [Using Extensions](../using-extensions.md)
