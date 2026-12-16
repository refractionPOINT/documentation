# Config Hive: Network Control Policies

!!! warning "Preview"
    Network Control is a preview feature. This hive exists in every region. Enforcement needs endpoint agent 5.6.0 or later, and kernel driver 5.6.0 or later on Windows. See [Turning it on in an organization](../../5-integrations/extensions/limacharlie/network-control.md#turning-it-on-in-an-organization).

The `network_control_policy` hive holds the policies of [Network Control](../../5-integrations/extensions/limacharlie/network-control.md). A policy decides which sensors it covers, whether it blocks or only reports, and what happens to traffic that no rule mentions. The rules themselves live in the [`network_control_rule`](network-control-rule.md) hive.

Both hives are partitioned by organization, like the other Config Hive types. Each policy is one record. The record name is the policy name: at least one byte and at most 128, with no NUL or control characters. Rules refer to it by that name, and the sensor echoes it into every event the policy produces as `NETWORK_CONTROL_POLICY_LABEL`.

A record is at most 64 KiB.

## Format

```json
{
    "priority": 10,
    "platforms": ["windows", "macos", "linux"],
    "tags": ["netctl-pilot"],
    "mode": "enforcing",
    "default_inbound": "allow",
    "default_outbound": "deny",
    "notify_users": false,
    "max_age_sec": 0
}
```

| Field | Required | Description |
| --- | --- | --- |
| `priority` | No | Integer, default `0`, 32-bit signed. A lower number is evaluated first. Policies with the same priority are ordered by record name, ascending. |
| `platforms` | No | List of `windows`, `macos` and `linux`, with no repeats. A sensor matches if it runs any one of them. **Empty or omitted means all three platforms.** This differs from Application Control, where empty leaves Linux out. |
| `tags` | No | List of sensor tags. A sensor matches only if it carries all of them. Empty or omitted matches any sensor. At most 64 tags, each at most 256 bytes, with no blank or padded entries and no repeats. |
| `mode` | Yes | `off`, `permissive`, `permissive_sync` or `enforcing`. See [Modes](#modes). |
| `default_inbound` | Yes | `allow`, `deny` or `monitor`. What happens to inbound flows that no rule decided. There is no default value, so you always choose on purpose. See [Defaults](#defaults). |
| `default_outbound` | Yes | `allow`, `deny` or `monitor`. The same for outbound flows. |
| `notify_users` | No | Boolean, default `false`. Show the logged-in user a notification when the sensor blocks an outbound flow (Windows and macOS). An inbound block never notifies, nor does a block whose program the sensor could not name. The notification comes with the `NETWORK_CONTROL_DENIED` event, so repeats folded into a summary do not notify again. Reports and would-be denials never notify. |
| `max_age_sec` | No | `0` (default, the policy never ages) or a number from `7200` to `31536000`. After that many seconds from signing, the sensor demotes the policy to `permissive`. See [Maximum age](#maximum-age). |

Keywords are case-sensitive and must be lowercase exactly as shown. A wrongly cased value is refused and the error names the canonical spelling. Unknown fields are refused when you save the record.

## Which policy a sensor gets

A sensor receives one policy. LimaCharlie takes the enabled policies, orders them by `priority` and then by record name, and gives the sensor the first one whose `platforms` and `tags` both match. Policies later in the order are ignored for that sensor.

- A sensor that matches no policy is left alone. It keeps the last policy it was sent.
- A policy with no `platforms` and no `tags` matches every sensor on Windows, macOS and Linux. Give a broad policy the highest `priority` number so narrower policies are checked first.
- Disabled records are skipped.

Because the first match wins, you stage a rollout by putting narrow policies (a pilot tag) ahead of a broad one. See [Staged rollout by tag](#staged-rollout-by-tag).

The rules for a policy are the enabled, unexpired rules in [`network_control_rule`](network-control-rule.md) whose `policies` list is empty or names the policy.

## Modes

| Mode | Behavior |
| --- | --- |
| `off` | The sensor judges nothing. |
| `permissive` | The sensor judges every new flow and reports each one it would deny. It blocks nothing. |
| `permissive_sync` | Behaves like `permissive`. The [console](../../5-integrations/extensions/limacharlie/network-control.md#modes) shows both as **Audit** and preserves the stored value when you edit other fields. |
| `enforcing` | The sensor blocks the flows the policy denies. |

A would-be denial is a `NETWORK_CONTROL_DENIED` event with `NETWORK_CONTROL_IS_ENFORCED` set to `0`. See the [overview](../../5-integrations/extensions/limacharlie/network-control.md#reading-would-be-denials).

## Defaults

The default for a direction is the answer for a flow that no rule decided.

| Value | Effect |
| --- | --- |
| `allow` | The flow passes. |
| `deny` | The flow is blocked in `enforcing` mode and reported in the permissive modes. |
| `monitor` | The default allows the flow and reports it as a would-be denial that names the rule id `default`, whatever the mode. It never raises a user notification. |

The common pattern, and the one for servers, is `default_inbound: allow` with `default_outbound: deny`: block outbound traffic that nobody allowed, and leave inbound to the host's firewall.

!!! warning "Default-deny outbound needs allows"
    An `enforcing` policy with `default_outbound: deny` and no outbound allow rule leaves the host able to reach nothing, not even DNS. On a cloud VM it also cuts the [metadata service](../../5-integrations/extensions/limacharlie/network-control.md#cloud-vm-metadata-service), which can stop new logins. Allow DNS to your configured resolvers first. Nothing is added for you.

!!! warning "Default-deny inbound can lock you out"
    `default_inbound: deny`, like an inbound `deny` rule, blocks every new inbound flow that no rule allows: ssh, RDP, WinRM, monitoring probes and, on cloud VMs, the platform's load balancer and health-check traffic. Before you enforce it, allow your management ports from your admin ranges, and the cloud's health-check sources. The sensor's own traffic is exempt, so it keeps syncing, and the way back is `mode: off`.

A `monitor` default lets you enforce the rules you already trust while you watch what the default would have blocked. Change it to `deny` when the reports are quiet.

## Maximum age

In the network policy editor, **Advanced settings > Offline enforcement timeout** sets `max_age_sec`. Choose **Never** (the default, `0`), a preset, or **Custom** for a duration between 2 hours and 365 days.

This timeout applies to the signed copy on the sensor. It leaves the Hive record in place. Hive expiry (`usr_mtd.expiry`) removes the cloud record and cannot directly stop enforcement on a disconnected sensor.

- The age runs from the moment the cloud signed the policy.
- Past the age, the sensor demotes the policy to `permissive` and the status says `POLICY_STALE`.
- From half the age, the sensor asks the cloud for a new signature, so an online host with an unchanged policy keeps enforcing.
- A host that is offline cannot be answered, so it ages out when the age says it should.

Choose it as a recovery path. If a policy could cut a host off from the network so that no corrected policy can reach it, a maximum age lets the host fall back to permissive on its own. The cost is a long-offline laptop dropping to permissive. `7200` (two hours) is the lowest value. `0` is the choice for servers that should never relax.

## Disarming a policy

A sensor that no longer matches any policy keeps the policy it holds, as does a sensor whose policy is disabled or deleted. To stand enforcement down, set the policy to `mode: off` and let sensors sync before you delete anything. See [Standing down](#standing-down) for an example.

## Permissions

Managing records in the `network_control_policy` hive requires:

- `app_control.get` to read policies.
- `app_control.set` to create, edit and delete policies and their metadata.

Network Control reuses the Application Control permissions. See [Permissions](../../8-reference/permissions.md#application-control).

## Examples

The examples use the `limacharlie network-control` commands, which are in the CLI from version 5.20.0. With an older CLI, use `limacharlie hive` with `--hive-name network_control_policy`. Pass `--oid <oid>` if your CLI is not already pointed at the organization. Records created without metadata are enabled by default in this hive, and the examples pass `--enabled` anyway so the intent is visible. Setting any metadata on create, such as a comment, tags or an expiry, without also passing `--enabled` stores the record disabled.

### A default-deny outbound policy

Save this as `servers-default-deny.json`. It covers every sensor that carries the tag `netctl-enforce`, on any platform, blocks outbound traffic that no rule allowed and leaves inbound to the host's own firewall.

```json
{
    "priority": 10,
    "tags": ["netctl-enforce"],
    "mode": "enforcing",
    "default_inbound": "allow",
    "default_outbound": "deny",
    "notify_users": false,
    "max_age_sec": 0
}
```

```bash
limacharlie network-control policy set \
  --key servers-default-deny \
  --input-file servers-default-deny.json \
  --enabled
```

It needs rules to be useful: an allow for DNS to your resolvers, one for each destination the host needs, and the [cloud metadata rules](../../5-integrations/extensions/limacharlie/network-control.md#cloud-vm-metadata-service) on a cloud VM. The [rule page](network-control-rule.md#default-deny-outbound-with-dns-to-the-configured-resolvers) has a matching set.

The same record as infrastructure as code:

```yaml
hives:
    network_control_policy:
        servers-default-deny:
            data:
                priority: 10
                tags:
                    - netctl-enforce
                mode: enforcing
                default_inbound: allow
                default_outbound: deny
                notify_users: false
                max_age_sec: 0
            usr_mtd:
                enabled: true
                comment: Default-deny outbound for servers
```

Git Sync and `limacharlie sync` do not carry the Network Control hives yet. The record shape above is what they will read.

### Staged rollout by tag

Three policies move sensors through the rollout by tag. A sensor that carries `netctl-enforce` is blocked on violations. A sensor with `netctl-soak` runs in `monitor` for the default, so the default's would-be denials are reported but nothing is blocked by it. Every other sensor only reports.

```json
{
    "priority": 10,
    "tags": ["netctl-enforce"],
    "mode": "enforcing",
    "default_inbound": "allow",
    "default_outbound": "deny"
}
```

Saved under the key `netctl-1-enforce`.

```json
{
    "priority": 20,
    "tags": ["netctl-soak"],
    "mode": "enforcing",
    "default_inbound": "allow",
    "default_outbound": "monitor"
}
```

Saved under the key `netctl-2-soak`. Rules that deny still block here. Only what the default would have blocked is reported without being blocked.

```json
{
    "priority": 100,
    "mode": "permissive",
    "default_inbound": "allow",
    "default_outbound": "deny"
}
```

Saved under the key `netctl-3-observe`.

Priority 10 is checked first, so a sensor tagged both `netctl-enforce` and `netctl-soak` is enforcing. To promote a machine, add the next tag and remove the old one using [sensor tags](../../2-sensors-deployment/sensor-tags.md). The change reaches the sensor on its next sync. The record names are only labels, and the `priority` values decide the order.

### Standing down

Deleting a policy, or unsubscribing from the extension, does not disarm sensors that already hold a policy. To stand enforcement down, set the policy to `mode: off` and let sensors sync before you delete anything.

```bash
limacharlie network-control policy set \
  --key servers-default-deny \
  --input-file servers-off.json \
  --enabled
```

where `servers-off.json` is the same policy with `"mode": "off"`.

### Validating before saving

```bash
limacharlie hive validate \
  --hive-name network_control_policy \
  --key servers-default-deny \
  --input-file servers-default-deny.json
```

## Limits

- Record name: 128 bytes.
- Record size: 64 KiB.
- Tags per policy: 64, each at most 256 bytes.
- Rules that apply to a single policy: 1,024 after the rules are joined. See the [limits](../../5-integrations/extensions/limacharlie/network-control.md#limits) for the rest.

## See Also

- [Network Control](../../5-integrations/extensions/limacharlie/network-control.md)
- [Network Control rules](network-control-rule.md)
- [Application Control policies](app-control-policy.md)
- [Sensor tags](../../2-sensors-deployment/sensor-tags.md)
- [Config Hive overview](index.md)
