# Artifact

The Artifact Extension provides low-level collection capabilities which can be configured to run automatically via Detection & Response rules, Sensor collections, or pushed via REST API. When enabled, an Artifact Collection menu will be available within the LimaCharlie web UI.

> Billing for Artifacts
>
> Note that while the Artifact extension is free to enable, ingested artifacts do incur a charge. At list price, storing artifacts costs [[price:artifact_storage]] per GB-month, measured daily on the bytes stored, and downloading or exporting them costs [[price:artifact_export]] per GB. The [Pricing API](../../../7-administration/billing/pricing-api.md) returns the prices that apply to you as the `artifact_storage` and `artifact_export` products.

## Enabling the Artifact Extension

To enable the Artifact extension, navigate to the [Artifact extension page](https://app.limacharlie.io/add-ons/extension-detail/ext-artifact) in the marketplace. Select the Organization you wish to enable the extension for, and select **Subscribe.**

![artifact 1](../../../assets/images/artifact-1.png)

After clicking **Subscribe**, the Artifact extension should be available almost immediately.

> Note that the Artifact extension first requires enabling the [Reliable Tasking extension](reliable-tasking.md).

## Using the Artifact Extension

When enabled, you will see an **Artifact Collection** option under **Sensors** menu for the respective organization.

![artifact 2](../../../assets/images/artifact-2.png)

Within the Artifact Collection page, you can configure:

- Artifact collection rules for files.
- Artifact collection rules to stream Windows Event Log (WEL) events.
- Artifact collection rules to stream Mac Unified Log (MUL) events.
- PCAP capture rules to capture network traffic (Only available on Linux)

The following screenshot provides examples of capturing Windows Security and Sysmon Windows Event Logs via Artifact Collection. Rather than using an Adapter, capturing WEL events via the `wel://` pattern adds the corresponding events to the sensor telemetry, creating a real-time stream of Windows Event Log data. However, you can also specify the pattern to collect the specific `.evtx` files.

![artifact 3](../../../assets/images/artifact-3.png)

## Configuration as Code

The rules are stored in the `ext-artifact` record of the `extension_config` hive. Manage that record to deploy the same rules to many organizations, with [git-sync](git-sync.md), the [Infrastructure extension](infrastructure.md), the REST API or the CLI.

This example streams two Windows Event Logs, collects the Linux authentication logs of sensors tagged `server`, and captures the DNS traffic of Linux sensors tagged `pcap`:

```yaml
version: 3
hives:
  extension_config:
    ext-artifact:
      data:
        log_rules:
          windows-event-logs:
            patterns:
              - wel://Security:*
              - wel://Microsoft-Windows-Sysmon/Operational:*
            filters:
              platforms:
                - windows
          linux-auth-logs:
            patterns:
              - /var/log/auth.log*
            days_retention: 30
            is_delete_after: false
            filters:
              platforms:
                - linux
              tags:
                - server
        capture_rules:
          dns-traffic:
            patterns:
              - iface: eth0
                filter: udp port 53
            days_retention: 7
            filters:
              platforms:
                - linux
              tags:
                - pcap
      usr_mtd:
        enabled: true
```

Saving the record replaces all its rules, so include the ones you already have. Read them with `limacharlie extension config-get --name ext-artifact`.

To check a configuration without saving it, put what goes under `data` in a file and validate it:

```bash
limacharlie hive validate \
  --hive-name extension_config \
  --key ext-artifact \
  --input-file my-artifact-config.yaml
```

### Artifact Collection Rules

Each entry under `log_rules` is one rule, named by its key.

| Field | Type | Required | Description |
|---|---|---|---|
| `patterns` | list of strings | Yes | What to collect. See the pattern types below. |
| `filters.platforms` | list of strings | Yes | `windows`, `linux` or `macos`. |
| `filters.tags` | list of strings | No | The sensor must have all of these tags. |
| `days_retention` | integer | No | How many days to keep the collected files. Set it for every rule that collects files. |
| `is_delete_after` | boolean | No | Delete the file from the host once it is uploaded. |
| `is_ignore_cert` | boolean | No | Ignore TLS certificate errors when the sensor uploads the file. |

A pattern is one of:

- `wel://LOG_NAME:FILTER` streams a Windows Event Log as `WEL` events in the sensor's timeline. The filter `*` takes every event. See [Windows Event Logs](../../../2-sensors-deployment/tutorials/windows-event-logs.md).
- `mul://PREDICATE` streams the macOS Unified Logs that match the predicate. See [macOS Unified Logs](../../../2-sensors-deployment/tutorials/macos-unified-logs.md).
- Any other value is a file path, such as `/var/log/auth.log*`. About every 6 hours, LimaCharlie looks for matching files on each sensor. It uploads those that are new or were modified since the last upload, and stores each one as an artifact.

`days_retention`, `is_delete_after` and `is_ignore_cert` apply only to file paths. Streamed logs are events, and follow the organization's data retention. If the organization uses the [Exfil extension](exfil.md), its Event Collection Rules must include `WEL` or `MUL` for them to arrive.

### PCAP Capture Rules

Each entry under `capture_rules` is one rule, for Linux sensors only.

| Field | Type | Required | Description |
|---|---|---|---|
| `patterns` | list of objects | Yes | Each has `iface`, the exact name of the network interface, and `filter`, a [libpcap filter expression](https://www.tcpdump.org/manpages/pcap-filter.7.html). |
| `days_retention` | integer | Yes | How many days to keep the captures. |
| `filters.platforms` | list of strings | Yes | `linux`. |
| `filters.tags` | list of strings | No | The sensor must have all of these tags. |

The sensor uploads a capture as an artifact of type `pcap` each time it reaches about 30 MB. The sensor's own traffic to LimaCharlie is left out. To list the interfaces of a host, send it the [`pcap_ifaces`](../../../8-reference/endpoint-commands.md#pcap_ifaces) sensor command.

Captures are billed like any other artifact, so use a narrow filter and tags to limit them. The [Zeek extension](../third-party/zeek.md) can turn them into logs.
