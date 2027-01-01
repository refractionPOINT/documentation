# Output Stream Structures

LimaCharlie routes data through several output streams. The four main ones (`event`, `detect`, `audit` and `deployment`) each have a different structure and purpose, and are documented below. Understanding these structures is essential for:

- Configuring output destinations correctly
- Building parsers in external systems (SIEM, data lake, etc.)
- Filtering and transforming data before sending it
- Integrating with webhooks, APIs, and automation platforms

## Overview of Output Streams

| Stream Type | Purpose | Typical Volume | Common Destinations |
|-------------|---------|----------------|---------------------|
| `event` | Real-time telemetry from sensors/adapters | High | SIEM, data lake, long-term storage |
| `detect` | Alerts from D&R rules | Low-Medium | SIEM, SOAR, incident response platforms |
| `audit` | Platform management actions | Low | Compliance logging, audit trails |
| `deployment` | Sensor lifecycle events | Very Low | Asset management, deployment tracking |

Outputs can also use the `log` stream (artifacts and logs), the `tailored` stream (events forwarded by a D&R [`output`](../../8-reference/response-actions.md#output) action) and the `billing` stream. This page does not describe their structures. They appear here only because an output on any of them can report dropped records through `output_drop`.

## 1. Event Stream Structure

**Purpose**: Capture real-time telemetry from endpoints and cloud adapters

**Stream Name**: `event`

### Structure

All events follow a canonical two-level structure:

```json
{
  "routing": {
    "oid": "8cbe27f4-aaaa-aaaa-aaaa-138cd51389cd",
    "sid": "bb4b30af-aaaa-aaaa-aaaa-f014ada33345",
    "event_type": "NEW_PROCESS",
    "event_time": 1656959942437,
    "event_id": "8cec565d-14bd-4639-a1af-4fc8d5420b0c",
    "hostname": "workstation-01",
    "iid": "7d23bee6-aaaa-aaaa-aaaa-c8e8cca132a1",
    "did": "b97e9d00-aaaa-aaaa-aaaa-27c3468d5901",
    "ext_ip": "203.0.113.45",
    "int_ip": "10.0.1.25",
    "plat": 268435456,
    "arch": 2,
    "moduleid": 2,
    "this": "a443f9c48bef700740ef27e062c333c6",
    "parent": "42217cb0326ca254999554a862c3298e",
    "tags": ["production", "critical-assets"]
  },
  "event": {
    "FILE_PATH": "C:\\Windows\\System32\\cmd.exe",
    "COMMAND_LINE": "cmd.exe /c whoami",
    "PROCESS_ID": 4812,
    "USER_NAME": "Administrator",
    "PARENT": {
      "FILE_PATH": "C:\\Windows\\explorer.exe",
      "PROCESS_ID": 2156
    }
  }
}
```

### Routing Object Fields

| Field | Type | Description |
|-------|------|-------------|
| `oid` | string (UUID) | Organization ID |
| `sid` | string (UUID) | Sensor ID - uniquely identifies the endpoint |
| `event_type` | string | Type of event (NEW_PROCESS, DNS_REQUEST, etc.) |
| `event_time` | integer | Unix timestamp in milliseconds |
| `event_id` | string (UUID) | Unique event identifier |
| `hostname` | string | Hostname of the sensor |
| `iid` | string (UUID) | Installation Key ID |
| `did` | string (UUID) | Device ID (hardware identifier) |
| `ext_ip` | string | External IP address |
| `int_ip` | string | Internal IP address |
| `plat` | integer | Platform (Windows=268435456, Linux=...) |
| `arch` | integer | Architecture (x86, x64, ARM) |
| `moduleid` | integer | Sensor module that generated the event |
| `this` | string | Identifier of the event itself, unique to each event. Only a process's own `NEW_PROCESS` or `EXISTING_PROCESS` event carries the identifier of that process here |
| `parent` | string | Identifier of the process that produced the event, when one is known. On a `NEW_PROCESS` or `EXISTING_PROCESS` event, the identifier of the parent process |
| `target` | string | Identifier of the process acted on, in events where one process acts on another (optional) |
| `tags` | array[string] | Sensor tags at event time |
| `replayed` | boolean (optional) | `true` only on an event a sensor sent again under [durable telemetry delivery](../../2-sensors-deployment/endpoint-agent/durable-delivery.md); absent otherwise |

### Event Object Fields

The `event` object varies by `event_type`. Common event types include:

- **NEW_PROCESS**: `FILE_PATH`, `COMMAND_LINE`, `PROCESS_ID`, `USER_NAME`, `PARENT`
- **DNS_REQUEST**: `DOMAIN_NAME`, `IP_ADDRESS`, `DNS_TYPE`, `DNS_FLAGS`
- **NETWORK_CONNECTIONS**: `NETWORK_ACTIVITY` (array of connections)
- **FILE_MODIFIED**: `FILE_PATH`, `PROCESS_ID`, `PARENT`
- **WEL** (Windows Event Logs): `EVENT` (nested Windows event structure)

[See complete Event Structure Reference](../../8-reference/event-schemas.md#event-structure-reference)

### Use Cases

- **SIEM Integration**: Parse `routing/event_type` to route to different indexes
- **Compliance**: Store all events for audit and forensic analysis
- **Threat Hunting**: Query historical events for IOCs
- **Analytics**: Build behavioral baselines from event patterns

---

## 2. Detection Stream Structure

**Purpose**: Alerts generated when D&R rules match events

**Stream Name**: `detect`

### Structure

Detections include the original event's routing, the triggering event data, and detection-specific metadata:

```json
{
  "cat": "Suspicious PowerShell Execution",
  "source": "8cbe27f4-aaaa-aaaa-aaaa-138cd51389cd.7d23bee6-aaaa-aaaa-aaaa-c8e8cca132a1.bb4b30af-aaaa-aaaa-aaaa-f014ada33345.10000000.2",
  "routing": {
    "oid": "8cbe27f4-aaaa-aaaa-aaaa-138cd51389cd",
    "sid": "bb4b30af-aaaa-aaaa-aaaa-f014ada33345",
    "event_type": "NEW_PROCESS",
    "event_time": 1656959942437,
    "hostname": "workstation-01",
    "this": "a443f9c48bef700740ef27e062c333c6",
    "parent": "42217cb0326ca254999554a862c333c6"
  },
  "detect": {
    "routing": {
      "oid": "8cbe27f4-aaaa-aaaa-aaaa-138cd51389cd",
      "sid": "bb4b30af-aaaa-aaaa-aaaa-f014ada33345",
      "event_type": "NEW_PROCESS",
      "event_time": 1656959942437,
      "hostname": "workstation-01",
      "this": "a443f9c48bef700740ef27e062c333c6",
      "parent": "42217cb0326ca254999554a862c333c6"
    },
    "event": {
      "FILE_PATH": "C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe",
      "COMMAND_LINE": "powershell.exe -enc SGVsbG8gV29ybGQ=",
      "PROCESS_ID": 5124
    }
  },
  "detect_id": "f1e2d3c4-aaaa-aaaa-aaaa-123456789abc",
  "namespace": "production",
  "priority": 7,
  "mtd": {
    "custom_field": "value"
  },
  "detect_mtd": {
    "rule_name": "detect-encoded-powershell"
  },
  "detect_data": {
    "suspicious_process": "C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe",
    "encoded_command": "SGVsbG8gV29ybGQ=",
    "process_hash": "a443f9c48bef700740ef27e062c333c6"
  },
  "link": "https://app.limacharlie.io/orgs/8cbe27f4-aaaa-aaaa-aaaa-138cd51389cd/sensors/bb4b30af-aaaa-aaaa-aaaa-f014ada33345/timeline?time=1656959942&selected=a443f9c48bef700740ef27e062c333c6",
  "author": "security-team",
  "source_rule": "detect-encoded-powershell",
  "rule_tags": ["windows", "powershell", "encoded"],
  "gen_time": 1656959942500
}
```

### Detection Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `cat` | string | Yes | Detection name/category |
| `source` | string | Yes | The sensor the event came from, as `OID.IID.SID.PLATFORM.ARCHITECTURE`, with the platform and architecture in hexadecimal. The rule that matched is in `source_rule` |
| `routing` | object | Yes | Inherited from triggering event |
| `detect` | object | Yes | Copy of the whole event that triggered the detection, with its `routing` and `event` objects |
| `detect_id` | string (UUID) | Yes | Unique detection identifier |
| `namespace` | string | No | Organizational namespace |
| `priority` | integer | No | Detection priority (0-10) |
| `mtd` | object | No | General metadata |
| `detect_mtd` | object | No | Detection-specific metadata |
| `detect_data` | object | No | **Structured IOCs extracted from event** |
| `link` | string | No | Web app address of the triggering event in the sensor's Timeline |
| `author` | string | No | Rule author |
| `source_rule` | string | No | Rule name that generated this |
| `rule_tags` | array[string] | No | Tags from the rule |
| `gen_time` | integer | No | Unix timestamp (ms) of generation |

### Key Field: detect_data

The `detect_data` field contains **structured IOCs** extracted by the D&R rule. This is extremely valuable for:

- Automated enrichment (lookup IPs, domains, hashes)
- SOAR playbook inputs
- Threat intelligence platform integration
- Case management systems

Example `detect_data` for different detection types:

**Malware Detection**:

```json
"detect_data": {
  "file_path": "C:\\Users\\admin\\Downloads\\malware.exe",
  "file_hash": "5d41402abc4b2a76b9719d911017c592",
  "process_id": 4812,
  "parent_process": "explorer.exe"
}
```

**Network IOC**:

```json
"detect_data": {
  "destination_ip": "198.51.100.42",
  "destination_port": 8443,
  "domain": "malicious.example.com",
  "bytes_sent": 1048576
}
```

### Use Cases

- **Incident Response**: Feed high-priority detections to SOAR platforms
- **Alerting**: Send to Slack, email, or case management systems
- **Triage**: Filter by `priority` and `cat` for analyst review
- **Enrichment**: Extract IOCs from `detect_data` for threat intel lookups

---

## 3. Audit Stream Structure

**Purpose**: Platform management and operational events

**Stream Name**: `audit`

### Structure

Audit logs track actions within the LimaCharlie platform. For the list of events and their fields, see [Audit Events](../../8-reference/audit-events.md).

```json
{
  "oid": "8cbe27f4-aaaa-aaaa-aaaa-138cd51389cd",
  "ts": "2024-06-05 14:23:18",
  "etype": "hive_set",
  "msg": "hive set on dr-general : detect-encoded-powershell in 8cbe27f4-aaaa-aaaa-aaaa-138cd51389cd",
  "origin": "user@company.com",
  "time": 1717597398000,
  "ident": "user@company.com",
  "entity": {
    "hive_name": "dr-general",
    "hive_partition": "8cbe27f4-aaaa-aaaa-aaaa-138cd51389cd",
    "hive_record_name": "detect-encoded-powershell"
  }
}
```

### Audit Fields

| Field | Type | Description |
|-------|------|-------------|
| `oid` | string (UUID) | Organization ID |
| `ts` | string | UTC timestamp formatted as `YYYY-MM-DD HH:MM:SS` |
| `etype` | string | Event type, for example `hive_set`, `hive_del`, `tag_sensor`, `add_user` or `output_enabled` |
| `msg` | string | Human-readable audit message |
| `origin` | string | Where the action came from, usually the same identity as `ident`. Not set on every record |
| `time` | integer | Unix timestamp in milliseconds |
| `ident` | string | Identity performing the action (email, API key name) |
| `entity` | object | Object the action was performed on |
| `mtd` | object | Characteristics of the action, such as `tags` for tag changes. Not set on every record |
| `component` | string | Component name (for error messages) |
| `error` | string | Error message (if applicable) |

### Entity Object Examples

**D&R Rule**:

```json
"entity": {
  "hive_name": "dr-general",
  "hive_partition": "8cbe27f4-aaaa-aaaa-aaaa-138cd51389cd",
  "hive_record_name": "detect-lateral-movement"
}
```

**Sensor**:

```json
"entity": {
  "sid": "bb4b30af-aaaa-aaaa-aaaa-f014ada33345"
}
```

**Output**:

```json
"entity": {
  "output_name": "splunk-events"
}
```

### Use Cases

- **Compliance**: Track all configuration changes for SOC 2, ISO 27001
- **Security Monitoring**: Detect unauthorized platform changes
- **Troubleshooting**: Audit trail for configuration issues
- **User Activity**: Monitor API usage and user actions

---

## 4. Deployment Stream Structure

**Purpose**: Sensor deployment and lifecycle events

**Stream Name**: `deployment`

### Structure

Deployment events track sensors connecting to the cloud and changes to the state of the Organization's deployment:

```json
{
  "routing": {
    "oid": "8cbe27f4-aaaa-aaaa-aaaa-138cd51389cd",
    "iid": "7d23bee6-aaaa-aaaa-aaaa-c8e8cca132a1",
    "sid": "bb4b30af-aaaa-aaaa-aaaa-f014ada33345",
    "plat": 268435456,
    "arch": 2,
    "ext_ip": "203.0.113.10",
    "int_ip": "10.0.0.12",
    "hostname": "workstation-01",
    "event_type": "enrollment",
    "event_time": 1656959942000
  },
  "event": {
    "public_ip": "203.0.113.10",
    "internal_ip": "10.0.0.12",
    "host_name": "workstation-01"
  }
}
```

### Deployment Event Types

| Event Type | Description | Example Event Data |
|------------|-------------|-------------------|
| `enrollment` | A sensor enrolled for the first time | `public_ip`, `internal_ip`, `host_name` |
| `sensor_clone` | A sensor ID may have been cloned | `previous_hostname`, `new_hostname` |
| `deleted_sensor` | A sensor that was deleted tried to connect | `denied_for` |
| `sensor_over_quota` | A sensor was refused because the Organization's sensor quota was reached | `public_ip`, `internal_ip`, `host_name` |
| `sensor_crash` | A sensor reported a crash | `crash_context` |
| `installation_key_exhausted` | An enrollment was refused because the installation key's quota is used up | `iid`, `total_quota`, `remaining_quota` |
| `quota_changed` | The Organization's sensor quota changed | `new_quota`, `old_quota` |
| `cloud_adapter_error` | A cloud adapter failed with an error | `adapter_name`, `error` |
| `cloud_adapter_disabled` | A cloud adapter was disabled after failing for a long time | `adapter`, `error` |
| `output_drop` | One or more records were dropped by an output that could not keep up or whose retries were exhausted | `output`, `module`, `stream`, `count`, `bytes` |

### `output_drop` Events

An output drops records when it cannot keep up (its in-flight queue is saturated)
or when a send still fails after the platform's bounded retry budget. Sending one
deployment event per dropped record would flood the stream under sustained
pressure, so drops are aggregated and the platform publishes one summary event per
output about once a minute.

```json
{
  "routing": {
    "oid": "8cbe27f4-aaaa-aaaa-aaaa-138cd51389cd",
    "sid": "00000000-0000-0000-0000-000000000000",
    "event_type": "output_drop",
    "event_time": 1709308800123,
    "event_id": "f3e7a1c2-aaaa-aaaa-aaaa-9d2b8f4c5e10",
    "tags": []
  },
  "event": {
    "output": "splunk-events",
    "module": "webhook_bulk",
    "stream": "event",
    "count": 1742,
    "bytes": 9483120
  }
}
```

#### Event body fields

| Field | Type | Description |
|-------|------|-------------|
| `output` | string | Name of the output that dropped data |
| `module` | string | Output module type (`webhook`, `s3`, `kafka`, etc.) |
| `stream` | string | Stream the dropped records belonged to: `event`, `detect`, `audit`, `log`, `tailored` or `billing`. Never `deployment` (see below) |
| `count` | integer | Number of drops observed in the aggregation window, not every record lost. A failed batch upload can show up as one drop or none, and records skipped while the output is disabled are not counted. See [Output Delivery Guarantees](delivery.md#finding-out-about-failures) |
| `bytes` | integer | Total serialized bytes dropped in the window. May be 0 for saturation drops where the record is dropped before serialization. |

#### Behavior notes

- **Aggregated, not per-record.** Drops are coalesced over a window of about one
  minute per output. An output that fails on every record normally produces one
  event a minute, and `count` holds the whole window's drops. A final summary can
  come sooner when an output stops.
- **Best-effort.** The summary events can themselves be lost, so they can miss
  some drops.
- **Drops on the deployment stream itself are not reported.** A broken
  deployment-stream output would otherwise emit drop events that get dropped in
  turn, forever.
- **Live tail outputs are not reported.** Transient outputs whose names start
  with `tmp_live_` are excluded.

`output_drop` events arrive on the deployment stream next to the sensor lifecycle
events. You can filter them, alert on them, or route them with
[D&R rules](../../3-detection-response/alternate-targets.md#target-deployment)
(`target: deployment`, `event: output_drop`) like any other deployment event,
for example to page on-call when a high-value output starts losing data.

### Use Cases

- **Asset Tracking**: Monitor endpoint agent deployment status
- **Compliance**: Ensure all required endpoints have sensors
- **Alerting**: Detect sensor crashes, cloned sensors, exhausted quotas and failing cloud adapters
- **Output Health**: Catch outputs that are dropping data (`output_drop`) before users notice missing telemetry downstream

---

## Output Configuration Examples

### Sending Event Stream to Splunk

```yaml
name: splunk-events
module: webhook_bulk
type: event  # Event stream
dest_host: https://splunk.company.com:8088/services/collector/raw
auth_header_name: Authorization
auth_header_value: Splunk YOUR-HEC-TOKEN
```

### Sending Detections to Slack

```yaml
name: slack-critical-alerts
module: slack
type: detect  # Detection stream
slack_api_token: xoxb-your-slack-token
slack_channel: security-alerts
cat: Suspicious PowerShell Execution  # Only detections with this exact name
```

### Audit Logs to S3

```yaml
name: compliance-audit-logs
module: s3
type: audit  # Audit stream
bucket: company-security-audit-logs
dir: limacharlie/audit/
key_id: YOUR-ACCESS-KEY
secret_key: YOUR-SECRET-KEY
```

---

## Filtering and Transforming Streams

**IMPORTANT**: Filter parameters use **newline-separated string format**, not YAML arrays. Each item must be on its own line within a multiline string.

### Event Type Filtering

Filter specific event types using whitelist/blacklist:

```yaml
# Only send NEW_PROCESS and TERMINATE_PROCESS events
event_white_list: |
  NEW_PROCESS
  TERMINATE_PROCESS

# Or exclude certain events
event_black_list: |
  DNS_REQUEST
  CONNECTED
```

**Format Notes**:

- Use the pipe (`|`) operator for multiline strings in YAML
- Each event type on its own line
- No hyphens or list syntax
- Empty lines and whitespace are automatically trimmed

### Category Filtering

Filter detections by category, which is the detection's name (`cat`):

```yaml
# Only send detections with these exact names
cat_white_list: |
  Suspicious PowerShell Execution
  Encoded Command Line

# Or exclude detections with these exact names
cat_black_list: |
  New Service Installed
```

### Tag-Based Filtering

Filter events from sensors with specific tags:

```yaml
# Only send events from tagged sensors (single tag)
tag: production

# Exclude events from multiple tags
tag_black_list: |
  dev
  test
  staging
```

**Note**: The `tag` parameter accepts a single tag string. To filter multiple tags, use `tag_black_list` to exclude unwanted tags.

### Rule Tag Filtering

Filter detections by D&R rule tags (detection stream only):

```yaml
# Only send detections from specific rule tags
rule_tag_white_list: |
  compliance
  ransomware
  lateral-movement

# Or exclude certain rule tags
rule_tag_black_list: |
  low-confidence
  experimental
```

**Use Case**: Rule tags help organize detections by threat type, compliance requirement, or confidence level.

### Common Options

These options work the same way on almost every destination, next to the destination's own settings. The [exceptions](#exceptions) are listed below. Write the values as strings, for example `is_flat: "true"`.

These options choose which records are sent:

| Option | Applies to | What it does |
|--------|------------|--------------|
| `sid` | Every stream except `audit` | Only send records from the sensor with this Sensor ID |
| `cat` | `detect` | Only send detections with this exact name |
| `inv_id` | `event`, `detect` | Only send records with this [investigation ID](../../8-reference/routing.md). If the record's investigation ID contains a `/`, only the part before the first `/` is compared |
| `sample_rate` | All streams | Send 1 record out of this many. For example, `10` sends one record in 10. The other records are not sent |

`sample_rate` counts records before any filter is applied. With `sample_rate: "10"` and an `event_white_list` for `DNS_REQUEST`, LimaCharlie takes one record in 10 of the whole stream, then sends those that are `DNS_REQUEST` events.

These options change the format of the records. Turn one on with `true` or `1`:

| Option | Applies to | What it does |
|--------|------------|--------------|
| `is_prefix_data` | `event` | Wrap each event in an object whose only key is the event type: `{"NEW_PROCESS": {"routing": {...}, "event": {...}}}` |
| `is_no_routing` | Records with an `event` part: `event`, `deployment`, `log`, `billing` | Send only the content of `event`, without `routing`. Detections and audit records are not changed |
| `is_flat` | All streams | Flatten the record to a single level. Nested keys are joined with `/` and list items get a `_` and their position, for example `event/PARENT/FILE_PATH` and `routing/tags_0` |
| `is_payload_as_string` | `event`, `detect` | Send the content of `event`, or of `detect` for detections, as a string of JSON instead of an object |

They are applied in the order of the table, and a [`custom_transform`](../../4-data-queries/template-transforms.md) is applied last. This matters when you combine them:

- With `is_prefix_data`, `is_no_routing` and `is_payload_as_string` have no effect on events.
- With `is_no_routing`, `is_payload_as_string` has no effect on events.
- With `is_flat`, `is_payload_as_string` has no effect.
- With `is_flat`, a `custom_transform` sees the flattened keys.

For example, this output sends one in 10 of a single sensor's `DNS_REQUEST` events, as flat records:

```yaml
name: dns-sample
module: s3
type: event
bucket: my-bucket-name
key_id: YOUR-ACCESS-KEY
secret_key: YOUR-SECRET-KEY
sid: bb4b30af-aaaa-aaaa-aaaa-f014ada33345
event_white_list: DNS_REQUEST
sample_rate: "10"
is_flat: "true"
```

#### Exceptions

| Destination | Difference |
|-------------|------------|
| Tines, Torq | `is_flat`, `is_prefix_data` and [`is_delete_on_failure`](delivery.md#after-a-failure) are not accepted |
| Datadog | `is_delete_on_failure` is not accepted |
| Slack | `is_flat` is not accepted. The other format options only change what a [`custom_transform`](destinations/slack.md#custom-transforms) works on |
| Microsoft Teams, Telegram | `is_flat` is not accepted. The other format options have no effect when `message` is set |
| SMTP | The format options have no effect when `is_readable` or `template` is set |

LimaCharlie refuses to save an output with an option its destination does not accept, with the error `invalid output parameter`.

---

## Best Practices

### 1. Choose the Right Stream

- **event**: Long-term storage, SIEM, threat hunting, compliance
- **detect**: Real-time alerting, SOAR, incident response
- **audit**: Compliance logging, change tracking, security monitoring
- **deployment**: Asset management, sensor lifecycle tracking

### 2. Optimize Event Stream Volume

Event streams can be high-volume. Consider:

- Filtering by `event_type` to send only relevant events
- Using separate outputs for different event types
- Sampling high-frequency events with [`sample_rate`](#common-options) if full fidelity isn't needed

### 3. Parse Detection IOCs

Always extract and process `detect_data` - it contains pre-parsed IOCs ready for enrichment and response.

### 4. Retain Audit Logs Separately

Audit logs are critical for compliance and should be stored in tamper-proof, long-term storage separate from operational data.

### 5. Monitor Deployment Stream

Use deployment events to track sensor health and detect:

- Cloned sensors (`sensor_clone`) and deleted sensors that still connect (`deleted_sensor`)
- Sensors refused because a quota is used up (`sensor_over_quota`, `installation_key_exhausted`)
- Sensor crashes (`sensor_crash`) and failing cloud adapters (`cloud_adapter_error`, `cloud_adapter_disabled`)

---

## Related Documentation

- [The `routing` Section](../../8-reference/routing.md) - Deep dive into the metadata envelope shared by events and detections
- [Event Structure Reference](../../8-reference/event-schemas.md#event-structure-reference)
- [Detection Structure](../../3-detection-response/tutorials/writing-testing-rules.md)
- [LimaCharlie Data Structures](../../1-getting-started/core-concepts.md#limacharlie-data-structures)
- [Output Destinations](destinations/amazon-s3.md) - Configuration guides for specific destinations
- [Testing Outputs](testing.md) - How to validate output configurations
