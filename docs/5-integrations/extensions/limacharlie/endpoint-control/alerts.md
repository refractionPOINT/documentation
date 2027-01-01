# Alerts

The extension can make detections for you when something is blocked or goes wrong. All of these alerts are **off** until you turn them on.

## Turn them on

Open the configuration of the `ext-app-control` extension in the console, or set its record in the `extension_config` hive:

```yaml
version: 3
hives:
  extension_config:
    ext-app-control:
      data:
        alert_policy_refused: true
        alert_break_glass: true
        alert_enforced_blocks: true
        alert_resident_terminated: true
        alert_network_control_policy_refused: true
        alert_network_control_enforced_denies: true
      usr_mtd:
        enabled: true
```

Leave out the ones you don't want. A change takes effect within about 5 minutes of the next sensor sync.

| Option | When | Detection | At most |
| --- | --- | --- | --- |
| `alert_policy_refused` | A sensor refuses a program policy. | `app-control-policy-refused` | Once in 30 days for each sensor and version of the policy |
| `alert_break_glass` | The Windows driver's break glass is set. | `app-control-break-glass` | Once a day for each sensor |
| `alert_enforced_blocks` | A program was blocked. | `app-control-enforced-block` | Once a day for each sensor and program |
| `alert_resident_terminated` | A running program was stopped when a policy arrived. | `app-control-resident-terminated` | Every time |
| `alert_network_control_policy_refused` | A sensor refuses a network policy. | `network-control-policy-refused` | Once in 30 days for each sensor and version of the policy |
| `alert_network_control_enforced_denies` | A connection was blocked. | `network-control-enforced-deny` | Once a day for each sensor, rule, address and port |

What was only reported, in `audit` or by a `report`, gives no alert.

**Break glass** exists on Windows only. The driver sets it when Windows starts in Safe Mode, or when a local administrator has set the driver's override in the registry. While it is set, the driver blocks nothing, whatever the policy says.

To hear about a machine that no policy covers any more, use the [`endpoint_control_stand_down` event](stopping.md#know-when-a-machine-was-turned-off).

## What a detection has

Detections have priority 3. The sensor's event is in `detect`. These values are in `detect_mtd`, as text. A value that the event doesn't have is empty.

| Detection | Values |
| --- | --- |
| `app-control-policy-refused` | `refused_generation`, `reason_code`, `reason`, `refused_at` |
| `app-control-break-glass` | `break_glass`, `enforced_generation`, `policy_label` |
| `app-control-enforced-block`, `app-control-resident-terminated` | `file_path`, `hash`, `policy_label`, `matched_rule_id`, `generation`, `is_enforced` |
| `network-control-policy-refused` | `refused_generation`, `reason_code`, `reason`, `detail` (always empty), `refused_at` |
| `network-control-enforced-deny` | `matched_rule_id`, `direction`, `destination_ip`, `destination_port`, `domain_name`, `file_path`, `policy_label`, `generation` |

`matched_rule_id` is the name of the rule, without the [`~2` or `~3`](rules.md#names-and-ids) that it can have in the event. Different parts of one rule count as the same rule.

## Refused program policies

A sensor that refuses a policy keeps the one it has. `reason_code` says why:

| Code | Reason |
| --- | --- |
| `21` | The signature is not valid. |
| `22` | The policy is for another sensor or organization. |
| `23` | The policy has expired. |
| `24` | The sensor doesn't know the key that signed it. |
| `25` | The sensor can't apply the policy. |
| `26` | The policy is not newer than the one it has. |
| `27` | The policy is older than the one it has. |
| `28` | The machine's clock is wrong. |

To see which policy a sensor has and which keys it accepts, send it [`app_control_policy`](../../../../8-reference/endpoint-commands.md#app_control_policy).

## Refused network policies

| Code | Reason | What the sensor does |
| --- | --- | --- |
| `1` | The policy is not valid. | Doesn't try again. Change the policy. |
| `2` | The sensor doesn't know the key that signed it. | Tries again at the next sync. |
| `3` | The policy is for another sensor or organization. | Doesn't try again. |
| `4` | The policy is older than the one it has. | Doesn't try again. |
| `5` | The machine's clock is wrong. | Tries again. Correct the clock. |
| `6` | The sensor can't apply the policy. | Doesn't try again. |

## How the rules are kept

The alerts are managed D&R rules in `dr-managed`, with names that start with `ext-app-control-alert-`. The extension adds and removes them when you change an option, puts them back if somebody changes them, and removes them when you unsubscribe. Detections you already have stay.

The extension's key needs `dr.list.managed`, `dr.set.managed` and `dr.del.managed` for this. To include sensors with an `acl:` tag, add the key to their [scope](../../../../7-administration/access/resource-acls.md#extensions).

## See also

- [Programs: read what would be blocked](programs.md#read-what-would-be-blocked)
- [Network: read what would be blocked](network.md#read-what-would-be-blocked)
