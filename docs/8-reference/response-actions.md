# Response Actions

## Overview

Actions in LimaCharlie Detection & Response () rules define what happens after a detection is triggered. Common actions include generating reports, tagging sensors, isolating networks, and the frequently used `task` action, which sends commands to an Endpoint Agent to interrogate or take action on the endpoint. This is useful for tasks like gathering system information or isolating a compromised endpoint. Suppression settings manage repetitive alerts by limiting action frequency, ensuring efficient automation and response workflows.

> For more information on how to use Actions, read Detection & Response rules.

## Suppression

Suppression is valuable to help manage repetitive or noisy alerts.

### Reduce Frequency

In some cases, you may want to limit the number of times a specific Action is executed over a certain period of time. You can achieve this through `suppression`. This feature is supported in every Actions.

A suppression descriptor can be added to an Action like:

```yaml
- action: report
  name: evil-process-detected
  suppression:
    max_count: 1
    period: 1h
    is_global: true
    keys:
      - '{{ .event.FILE_PATH }}'
      - 'evil-process-detected'
```

The above example means that the `evil-process-detected` detection will be generated up to once per hour per `FILE_PATH`. Beyond the first `report` with a given `FILE_PATH`, during the one hour period, new `report` actions from this rule will be skipped.

The `is_global: true` means that the suppression should operate globally within the Org (tenant), if the value was `false`, the suppression would be scoped per-Sensor.

A suppression descriptor has these fields:

| Field | Required | Type | Description |
|---|---|---|---|
| `keys` | Yes | list of strings | The uniqueness key. Each string supports templating (see below). Must not be empty. |
| `max_count` | One of `max_count` or `min_count` | integer | Maximum number of times the Action runs per key per period. |
| `min_count` | One of `max_count` or `min_count` | integer | Number of activations per key per period before the Action runs (see [Threshold Activation](#threshold-activation)). |
| `period` | Yes | duration string | Length of the suppression window, from `1s` to `720h` (30 days), such as `30m`, `1h` or `168h`. See the formats below. |
| `is_global` | No | boolean | `true` for one counter per Org, `false` (default) for one counter per Sensor. |
| `count_path` | No | string | Path to an integer in the event to increment the counter by, instead of `1` (see [Variable Count](#variable-count)). |

!!! warning "`period` is a duration string, not a number"
    Write `period: 1h`, not `period: 3600`. A number is rejected, even though the `ttl` of the `add tag` Action is an integer number of seconds. There is no `d` (day) unit: write 7 days as `168h` and 30 days as `720h`.

The `keys` parameter is a list of strings that support [templating](../4-data-queries/template-transforms.md). Together, the unique combination of values of all those strings (ANDed) will be the uniqueness key this suppression rule uses. By adding to the keys the `{{ .event.FILE_PATH }}` template, we indicate that the `FILE_PATH` of the event generating this `report` is part of the key, while the constant string `evil process-detected` is just a convenient way for us to specify a value related to this specific detection. If the `evil process-detected` component of the key was not specified, then *all* actions that also just specify the `{{ .event.FILE_PATH }}` would be contained in this suppression. This means that using `is_global: true` and a complex key set, it is possible to suppress some actions across multiple Actions across multiple D&R rules.

Key templates support three namespaces:

- `{{ .event.* }}` — fields from the event payload
- `{{ .routing.* }}` — routing metadata (sid, hostname, etc.)
- `{{ .mtd.* }}` — detection metadata from lookup operators (e.g., GeoIP country, threat intel category)

The `.mtd` namespace contains the metadata returned by lookup operators in the detection. This allows suppression keys to incorporate derived values. For example, using the [IP Geolocation](../5-integrations/api-integrations/ip-geolocation.md) lookup to key suppression on the resolved country:

```yaml
detect:
  event: SSH_LOGIN                     # macOS endpoints only
  op: and
  rules:
    - op: is
      path: event/LOGIN_SUCCESSFUL     # refused attempts send 0
      value: 1
    - op: lookup
      path: event/LOGIN_SOURCE_ADDRESS
      resource: lcr://api/ip-geo

respond:
  - action: report
    name: first-login-from-country
    suppression:
      max_count: 1
      period: 720h
      is_global: true
      keys:
        - 'first-country'
        - '{{ .event.LOGIN_USERNAME }}'
        - '{{ (index .mtd "api_ip-geo").country.iso_code }}'
```

The metadata key name is the resource name without its `lcr://` or `hive://lookup/` prefix, and with `/` replaced by `_`: `lcr://api/ip-geo` gives `api_ip-geo`, and `hive://lookup/my-list` gives `my-list`. Read a name that contains a hyphen with `index`, as above.

!!! warning
    A wrong name is not an error. It renders as the constant text `<no value>`, so the value drops out of the key and different values are suppressed together. See [Metadata Key Naming](../3-detection-response/behavioral-detection.md#metadata-key-naming).

See [Behavioral Detection](../3-detection-response/behavioral-detection.md) for more patterns.

> Supported Time Period Formats
>
> LimaCharlie supports the following formats for time periods: **ns**, **us** (or **µs**, both are accepted), **ms**, **s**, **m**, **h** (nanoseconds, microseconds, milliseconds, seconds, minutes, and hours, respectively). Units can be combined, as in `1h30m`. There is no day unit; the longest period is `720h`.

### Threshold Activation

The other way to use suppression is using the `min_count` parameter. When set, the specific action will be suppressed until `min_count` number of activations have been received in that period.

Here's an example of this:

```yaml
- action: report
  name: high-alerts
  suppression:
    min_count: 3
    max_count: 3
    period: 24h
    keys:
      - 'high-alerts'
```

The above example means the `high-alerts` detection will be generated at most once per 24 hours, and only after the rule the action belongs to has matched 3 times within that period.

This could be useful if you wanted to create higher order alerts that trigger a different type of detection, or send a page alert to a SOC, when more than X alerts occurred on a single host per period.

> Note: Set `max_count` to the same value as `min_count` to run the action once per period. With `min_count` alone, the action runs on every match from the threshold on, until the period ends.

### Variable Count

It is also possible to increment a suppression by a value that's not one (`1`). This is achieved using the `count_path` parameter, which is a path (like `event/record/v`) pointing to an integer that should be used to increment the suppression counter.

This is useful for things like billing alerts, where we set a threshold activation (meaning "alert me if above X") where the threshold is reached by increments of billable values.

Here's an example of this:

```yaml
detect:
    event: billing_record
    op: is
    path: event/record/k
    target: billing
    value: ext-strelka:bytes_scanned

respond:
    - action: report
      name: strelka-bytes-reached
      suppression:
        count_path: event/record/v
        is_global: true
        keys:
          - strelka-bytes-usage
        max_count: 1048576
        min_count: 1048576
        period: 24h
```

The above will alert (generate a detection in this case) when 1MB (1024 x 1024 x 1) of bytes have been billed by the Strelka Extension based on the `bytes_scanned` SKU, per 24h.

It does so by incrementing the suppression counter by the billed value (found in `event/record/v`), resetting after 24h, and if the value of 1MB is reached, alert once and only once.

## Available Actions

Actions allow you to specify "what" happens after a detection is found.

### add tag, remove tag

```yaml
- action: add tag
  tag: vip
  entire_device: false # defaults to false
  ttl: 30 # optional
```

Adds or removes Tags on the sensor.

#### Optional Parameters

The `add tag` action can optionally take a `ttl` parameter that is a number of seconds the tag should remain applied to the sensor.

The `add tag` action can optionally have the `entire_device` parameter set to `true`. When enabled, the new tag will apply to the entire Device ID, meaning that every sensor that shares this Device ID will have the tag applied (and relevant TTL). If a Device ID is unavailable for the sensor, it will still be tagged.

This can be used as a mechanism to synchronize and operate changes across an entire device. A D&R rule could detect a behavior and then tag all sensors on the device so they may act accordingly, like start doing full pcap.

For example, this would apply the `full_pcap` to all sensors on the device for 5 minutes:

```yaml
- action: add tag
  tag: full_pcap
  ttl: 300
  entire_device: true
```

### add var, del var

Add or remove a value from the [sensor variables](../3-detection-response/sensor-variables.md) associated with a sensor. Variables set here can be referenced in detection rules using the `[[variable_name]]` syntax.

```yaml
- action: add var
  name: my-variable
  value: <<event/VOLUME_PATH>>
  ttl: 30 # optional
```

The `add var` action can optionally take a `ttl` parameter that is a number of seconds the variable should remain in state for the sensor. The `value` parameter supports lookback syntax (`<<path>>`) to extract values from the triggering event.

For detailed usage, including how to read variables in detection rules, see [Sensor Variables](../3-detection-response/sensor-variables.md).

### extension request

Perform an asynchronous request to an extension the Organization is subscribed to.

```yaml
- action: extension request
  extension name: dumper # name of the extension
  extension action: dump # action to trigger
  extension request:     # request parameters
    sid: '{{ .routing.sid }}'
    pid: event.PROCESS_ID
```

The `extension request` parameters will vary depending on the extension (see the relevant extension's schema). The `extension request` parameter is a [transform](../4-data-queries/template-transforms.md).

#### Writing the request values

The transform decides what each value becomes, and a fixed string is the easy one to get wrong:

| You write | The request carries |
|---|---|
| `sid: '{{ .routing.sid }}'` | The result of the template. |
| `pid: event.PROCESS_ID` | The value found at that path in the event. A string with no `{{ }}` is read as a path, not as text. |
| `verdict: malicious` | Nothing. `malicious` is read as a path, the event has no such field, and the key is **left out of the request without an error**. |
| `verdict: '{{ "malicious" }}'` | The text `malicious`. This is how you send a fixed string. |
| `score: 90`, `force: true` | The number or boolean as written. |
| `rationale: [ "Matched my rule", "{{ .routing.hostname }}" ]` | The list. A string inside a list is literal text unless it contains `{{ }}`. |

The path rule applies to nested objects too. A template that names a field the event does not have is not an error either: it renders as the text `<no value>`. A missing key and a wrong value both fail quietly, so test a new rule on an event you can inspect and confirm its effect.

An extension that rejects the request (a missing required field, an unknown parameter, a value outside its allowed set) is not reported when the rule is saved. The rejection is recorded as an organization error when the rule fires. The error names the action and, for a platform-level rejection, the rule. A refusal from the extension carries `EXTENSION_ERROR` followed by the extension's message. Errors from one extension share a single entry in `limacharlie org errors`, the newest replaces the previous one, and an identical message is recorded once per 15 minutes.

You can also specify a `based on report: true` parameter. When true (defaults to false), the transform for the `extension request` will be based on the latest `report` action's report instead of the original event. This means you MUST have a `report` action *before* the `extension request`.

### isolate network

Isolates the sensor from the network in a persistent fashion (if the sensor/host reboots, it will remain isolated). Only works on platforms supporting the `segregate_network` [sensor command](endpoint-commands.md#segregate_network).

```text
- action: isolate network
```

When the network isolation feature is used, LimaCharlie will block connections to all destinations other than the LimaCharlie cloud (so that you can perform an investigation, take remediation actions, and then ultimately remove the isolation to resume normal network operation). The host will maintain internet connectivity to allow for you to perform those actions.

> The `segregate_network` command is stateless, so if the endpoint reboots, it will not be in effect. The isolate network command in D&R rules is stateful, so it sets a flag in the cloud to make sure the endpoint remains isolated even after reboots.

### seal

Seals the sensor, turning on its tamper resistance: local users, administrators included, can no longer stop, replace or uninstall it. Works on Windows, macOS and Linux (macOS and Linux need sensor version 5.5.0 or later).

```text
- action: seal
```

The sensor keeps the seal on the host, so it holds across restarts and reboots, including while the host is offline. It is also recorded in the cloud, which applies it again when a sensor connects without it. See [Tamper Resistance](../2-sensors-deployment/endpoint-agent/tamper-resistance.md).

### unseal

Removes the seal from a sensor, so that it can be stopped or uninstalled locally again.

```text
- action: unseal
```

### output

Forwards the matched event to an Output identified by `name` in the `tailored` stream.

This allows you to create highly granular Outputs for specific events.

The `name` parameter is the name of the Output.

Example:

```yaml
- action: output
  name: my-output
```

### re-enroll

Enrolls the sensor again, which gives it a new Sensor ID, and makes it reconnect. It takes no parameters and has no effect if the sensor is not connected.

```yaml
- action: re-enroll
```

It is meant for sensors installed on a cloned machine image. See [De-duplicate Cloned Sensors](../3-detection-response/examples.md#de-duplicate-cloned-sensors).

### rejoin network

Removes the isolation status of a sensor that had it set using `isolate network`.

```text
- action: rejoin network
```

### report

```yaml
- action: report
  name: my-detection-name
  priority: 3   # optional
  metadata:     # optional & free-form
    author: Alice (alice@wonderland.com)
  detect_data:  # additional free-form field that can be used for extraction of specific elements
```

Reports the match as a detection. Think of it as an alert. Detections go a few places:

- The `detection` Output stream
- The organization's Detections page (if `insight` is enabled)
- The D&R rule engine, for chaining detections

The `name`, `metadata` and `detect_data` parameters support [string templates](../4-data-queries/template-transforms.md). Their contexts differ:

- `name` is templated against the original event, for example `suspicious login by {{ .event.USER_NAME }} on {{ .routing.hostname }}`.
- `metadata` and `detect_data` are templated against the detection itself, so you refer to `.detect.event.USER_NAME` and not `.event.USER_NAME`, and to metadata from operators such as `lookup` or `ask ai` as `.mtd.<key>`.

The `metadata` is generally used to populate information about the rule, its author, remediation etc.

The `detect_data` is generally used to extract specific parts of the detected event into a known format that can be common across multiple detection, like extracting the `domain` or `hash` field for example.

#### Limiting Scope

There is a mechanism for limiting scope of a `report`, prefixing `name` with `__` (double underscore). This will cause the detection
generated to be visible to chained D&R rules and Services, but the detection will *not* be sent to the Outputs for storage.

This is a useful mechanism to automate behavior using D&R rules without generating extra traffic that is not useful.

#### Optional Parameters

The `priority` parameter, if set, should be an integer. It will be added to the root of the detection report as `priority`.

The `metadata` parameter, if set, can include any data. It will be added to the root of the detection report as `detect_mtd`. This can be used to include information for internal use like reference numbers or URLs.

### task

```yaml
- action: task
  command: history_dump
  investigation: susp-process-inv
```

Sends a task in the `command` parameter to the sensor that the event under evaluation is from.

An optional `investigation` parameter can be given to create a unique identifier for the task and any events emitted from the sensor as a result of the task.

The `command` parameter supports [string templates](../4-data-queries/template-transforms.md) like `artifact_get {{ .event.FILE_PATH }}`.

> To view all possible commands, see [Endpoint Agent Commands](endpoint-commands.md)

### undelete sensor

Un-deletes a sensor that was previously deleted. A sensor can be restored for
30 days after it was deleted; see [Restore window](#restore-window) below.

```yaml
detect:
    target: deployment
    event: deleted_sensor
    op: is
    path: routing/event_type
    value: deleted_sensor
respond:
    - action: undelete sensor
```

This can be used in conjunction with the `deleted_sensor` event to allow sensors to rejoin the fleet.

Sensors created by Adapters do not need this action: they never produce the
`deleted_sensor` event and are restored automatically when the adapter
reconnects. See
[Deleting an Adapter's Sensor](../2-sensors-deployment/adapters/usage.md#deleting-an-adapters-sensor).

Two things to know when relying on this:

- The [`deleted_sensor`](platform-events.md#deleted_sensor) event that triggers
  the rule normally fires only once per sensor per 24-48 hours, so the rule has
  to be in place *before* the sensor is deleted. Adding it afterwards means
  waiting out the window.
- The event type is `deleted_sensor`, lowercase. A rule matching on
  `event: DELETED_SENSOR` loads without error and never fires, because the
  `event:` selector is compared case-sensitively and is not affected by
  `case sensitive: false`.

#### Restore window

A deleted sensor can be restored for 30 days after its deletion, by this action
or by the restore option of the web app and the API. Deleting a sensor that is
already deleted does not restart the 30 days. A sensor that was already deleted
when the restore window was introduced gets 30 days from that point.

Once the 30 days have passed:

- The sensor can no longer be restored. This action leaves it deleted, and the
  sensor keeps being refused when it tries to connect.
- The refusal is reported as an error on the organization, rate limited rather
  than once per sensor. It does not count as a failure of the rule, so the rule keeps restoring
  the sensors that are still inside their 30 days.
- The sensor's tags are removed within hours, except tags in the reserved `acl:` namespace
  used by [Resource ACLs](../7-administration/access/resource-acls.md).
- To bring the endpoint back, enroll it again with an installation key. It
  joins as a new sensor, with a new Sensor ID.

### wait

Adds a delay (up to 1 minute) before running the next response action.

This can be useful if a previous response action needs to finish running (i.e. a command or payload run via `task`) before you can execute the next action.

> The `wait` action will block processing any events from that sensor for the specified duration of time. This is because D&R rules are run at wire-speed and in-order.

The `duration` parameter supports two types of values:

- A string describing a duration, like `5s` for 5 seconds or `10ms` for 10 milliseconds, as defined by [this function call](https://pkg.go.dev/time#ParseDuration).
- An integer representing a number of seconds.

Example:

```yaml
- action: wait
  duration: 10s
```

and

```yaml
- action: wait
  duration: 5
```

### add hive tag

Adds a tag to a Hive record. This can be used to mark some Hive records like D&R rules automatically.

```yaml
- action: add hive tag
  hive name: dr-general
  record name: my-rule
  tag: high-hit
```

Unless the rule is not expected to hit often, you likely want to couple this with a `suppression` statement to avoid doing a lot of tagging of the same rules like:

```yaml
- action: add hive tag
  hive name: dr-general
  record name: my-rule
  tag: high-hit
  suppression:
    max_count: 1
    period: 1h
    is_global: true
    keys:
      - 'high-hit'
      - 'hive-tag'
```

### remove hive tag

Removes a tag from a Hive record.

```yaml
- action: remove hive tag
  hive name: dr-general
  record name: my-rule
  tag: high-hit
```

### webhook accept, webhook reject

Marks a request sent to a [webhook adapter](../2-sensors-deployment/adapters/tutorials/webhook-adapter.md) as accepted or rejected, before the sender gets an answer. Both actions only work in rules with [`target: webhook`](../3-detection-response/alternate-targets.md#webhook-target), and take no parameters.

```yaml
- action: webhook accept
```

```yaml
- action: webhook reject
```

- `webhook reject` wins when rules disagree: one matching reject rule rejects the request.
- A rejected request is still ingested. The sender is told that it was rejected, and its events are marked.
- `webhook accept` matters when the webhook sets `default_reject`, which rejects every request that no rule accepts.
- The webhook must have `dr_rules` enabled. See [Accepting and rejecting requests with D&R rules](../2-sensors-deployment/adapters/tutorials/webhook-adapter.md#accepting-and-rejecting-requests-with-dr-rules-dr_rules).

### start ai agent

Spawns a Claude AI session to perform automated investigation, analysis, or response actions. See [AI Sessions](../9-ai-sessions/index.md) for full documentation.

This action supports two modes: **inline mode** (all parameters in the rule) and **definition mode** (referencing a pre-configured AI agent from the Hive via `definition: hive://ai_agent/<name>`).

#### Inline Mode

```yaml
- action: start ai agent
  prompt: "Investigate this detection and provide a summary..."
  anthropic_secret: hive://secret/my-anthropic-key
  lc_api_key_secret: hive://secret/lc-api-key
```

#### Definition Mode

```yaml
- action: start ai agent
  definition: hive://ai_agent/my-triage-bot
```

This action launches a fully-managed Claude Code session that can investigate events, query LimaCharlie data via the auto-installed `limacharlie` CLI, and generate reports.

Pass event fields to the session in `data:`, not by interpolating them into `prompt`. The platform marks `data:` as untrusted for the model; it does not mark text in `prompt`. See [Untrusted event data](../9-ai-sessions/dr-sessions.md#untrusted-event-data).

#### Required Parameters (Inline Mode)

| Parameter | Description |
|-----------|-------------|
| `prompt` | Instructions for Claude. Supports [template strings](../4-data-queries/template-transforms.md). |
| `anthropic_secret` | Your Anthropic API key. Use `hive://secret/<name>` to reference a [Hive Secret](../7-administration/config-hive/secrets.md). |
| `lc_api_key_secret` | LimaCharlie API key for org-level API access. Use `hive://secret/<name>`. The session does not start without one: the action fails with `lc_api_key is required for AI Sessions API authentication`. |

#### Required Parameters (Definition Mode)

| Parameter | Description |
|-----------|-------------|
| `definition` | Reference to a pre-configured AI agent in the Hive: `hive://ai_agent/<name>`. |

#### Optional Parameters

| Parameter | Description |
|-----------|-------------|
| `name` | Session name. Supports template strings. (Both modes; in definition mode it defaults to the agent record's key.) |
| `lc_uid_secret` | LimaCharlie User ID. Required when `lc_api_key_secret` is a user API key. Use `hive://secret/<name>`. (Inline mode only.) |
| `idempotent_key` | Unique key to prevent duplicate sessions. Supports template strings. (Both modes.) |
| `debounce_key` | Serializes sessions: only one active session per key. New requests queue behind the active session and re-fire when it ends. Supports template strings. (Both modes.) |
| `prompt` | In definition mode, extra instructions appended to the agent record's own prompt. See [Per-rule Augmentation](../9-ai-sessions/dr-sessions.md#per-rule-augmentation). (Required in inline mode, see above.) |
| `data` | Extract event fields to include in the prompt as JSON. Values follow the same [transform rules](#writing-the-request-values) as `extension request`: use `{{ }}` templates. The platform marks this block as untrusted; event fields interpolated into `prompt` are not marked. See [Untrusted event data](../9-ai-sessions/dr-sessions.md#untrusted-event-data). (Both modes; in definition mode it is merged with the record's own `data`.) |
| `profile` | Inline session configuration (tools, model, limits, external MCP servers). (Inline mode only.) |
| `profile_name` | Has no effect on sessions that a D&R rule starts. Use an inline `profile` instead. |

#### Example: Inline Mode

```yaml
detect:
  event: NEW_PROCESS
  op: contains
  path: event/COMMAND_LINE
  value: mimikatz

respond:
  - action: report
    name: mimikatz-detected
  - action: start ai agent
    prompt: |
      A Mimikatz-related process was detected.
      Investigate the process tree, check for credential dumping activity,
      and provide a detailed incident report.
    anthropic_secret: hive://secret/anthropic-key
    lc_api_key_secret: hive://secret/lc-api-key
    idempotent_key: "{{ .routing.event_id }}"
    data:
      hostname: "{{ .routing.hostname }}"
      process: "{{ .event.FILE_PATH }}"
      command_line: "{{ .event.COMMAND_LINE }}"
    profile:
      allowed_tools:
        - Bash
        - Read
        - Grep
      max_turns: 50
      max_budget_usd: 5.0
      one_shot: true
```

#### Example: Definition Mode

```yaml
respond:
  - action: start ai agent
    definition: hive://ai_agent/l1-triage-bot
    debounce_key: "triage-{{ .routing.sid }}"
```

For detailed configuration options, see [D&R-Driven AI Sessions](../9-ai-sessions/dr-sessions.md).

### start workflow

Experimental. Starts one run of a [workflow](../3-detection-response/workflows/index.md), or queues the event for the run that owns its key. It needs no `report` and works on every target. The workflow's policy must list this rule in `dr_rules`, and the rule's writer needs `workflow.exec`. A match on an event restricted by a resource ACL starts a workflow only when the rule's `acl_scopes` covers every scope on it, by name or with `*` through the scopes of the rule's author; otherwise the start is refused with `acl_restricted`. Content that couldn't be read for its scopes never starts one; see [From a D&R rule](../3-detection-response/workflows/triggers.md#from-a-dr-rule). Where the action is disabled, saving the rule fails with `start workflow is not enabled in this environment`.

```yaml
- action: start workflow
  workflow: score-entity
  key: '{{ .routing.hostname }}'
  delay: '{{ if ge .priority 4 }}0s{{ else }}15m{{ end }}'
  flush: '{{ if ge .priority 4 }}true{{ end }}'
  inputs:
    detect_id: '{{ .detect_id }}'
    priority: {$path: priority}
```

| Field | Rules |
| --- | --- |
| `workflow` | Required. A literal workflow name. |
| `inputs` | Strings holding `{{` are templates and render strings. `{$path: ...}` copies one value with its JSON type. Keys are literal. A missing field leaves that input out, and the workflow's inputs schema decides whether a run begins: see [Fields that can be missing](../3-detection-response/workflows/triggers.md#fields-that-can-be-missing). `secret`, `pivot` and `pivots` are refused. |
| `key` | Batches events per entity: the event joins the run that owns this key in the source organization, or starts one. 1 to 256 bytes with no control characters, used exactly as rendered. A key that renders empty, or names a field that the event doesn't have, never starts a run, and the workflow's health counts it. Saving the rule fails when the key's fixed text can never be valid, such as the newline a YAML `\|` block adds. |
| `delay` | `0s` to `168h` in whole seconds. A new keyed run waits this long while its queue fills. White space around the value is ignored. |
| `flush` | `true`, `false`, or a template rendering `true`, `false` or nothing. The start is due now and wakes the owner of its key. |
| `org` | A literal organization ID. Starts the workflow in that home organization, in the same region, instead of the rule's own. The writer needs `workflow.exec` there too, so an organization API key cannot save the rule: see [Save the rule in each tenant](../3-detection-response/workflows/multi-org.md#save-the-rule-in-each-tenant). The home policy must list the rule's organization in `source_orgs`. |

On `target: detection` the detection's fields are at the top level (`.priority`, `.routing.hostname`, `.detect_id`, `$path: priority`), and its original event is under `detect/`. A detection has `priority` only when its rule set it, and a `$path` has no default. So put this example in a rule that matches only such detections, with `op: exists` and `path: priority`. Otherwise a detection without `priority` starts the workflow without that input, and no run begins when the workflow's inputs schema requires it. See [Workflow triggers](../3-detection-response/workflows/triggers.md#from-a-dr-rule).

---

## See Also

- [D&R Rules Overview](../3-detection-response/index.md)
- [Detection Operators](detection-logic-operators.md)
- [Endpoint Commands](endpoint-commands.md)
- [AI Sessions](../9-ai-sessions/index.md)
- [Workflows](../3-detection-response/workflows/index.md)
