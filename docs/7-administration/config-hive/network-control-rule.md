# Config Hive: Network Control Rules

!!! warning "Preview"
    Network Control is a preview feature. This hive exists in every region. Enforcement needs endpoint agent 5.6.0 or later, and kernel driver 5.6.0 or later on Windows. See [Turning it on in an organization](../../5-integrations/extensions/limacharlie/network-control.md#turning-it-on-in-an-organization).

The `network_control_rule` hive holds the allow, deny and monitor rules of [Network Control](../../5-integrations/extensions/limacharlie/network-control.md). Each rule is one record. The record name is the **rule id**, which is what events report in `NETWORK_CONTROL_MATCHED_RULE_ID`. A rule says what traffic to match and what to do with it, and it can be limited to specific [policies](network-control-policy.md).

Like the policy hive, `network_control_rule` is partitioned by organization. A record is at most 256 KiB.

The rule id is at least one byte and at most 64, with no control characters, and is never exactly `default`, which events use for a policy default.

## Format

```json
{
    "order": 100,
    "action": "allow",
    "direction": "outbound",
    "protocols": ["tcp"],
    "ports": ["443", "8000-8100"],
    "remote_nets": {"cidrs": ["10.0.0.0/8", "2001:db8::/32"], "lookups": ["corp-ranges"]},
    "remote_domains": {"domains": ["github.com", "*.githubusercontent.com"], "lookups": ["saas-allow"]},
    "apps": [{"kind": "path", "value": "C:\\Program Files\\Git\\"}, {"kind": "signer", "value": "GitHub, Inc."}],
    "users": ["S-1-5-21-1-2-3-1001", "group:S-1-5-32-544", "1000", "group:27", "bob", "CORP\\alice", "group:wheel"],
    "schedule": {"tz": "America/New_York", "windows": [{"days": ["mon", "tue", "wed", "thu", "fri"], "start": "09:00", "end": "17:00"}]},
    "not_before": "2026-12-15T00:00:00Z",
    "not_after": "2027-01-15T00:00:00Z",
    "policies": ["pilot"]
}
```

That record uses every field, so read it as a catalogue, not as a sensible rule. A real rule usually has four or five fields.

### Required fields

| Field | Required | Description |
| --- | --- | --- |
| `order` | Yes | Integer from `0` to `4294967295`. The lowest `order` is evaluated first. Ties are broken by the rule id, byte by byte. There is no default: position is the meaning, so you always choose it. |
| `action` | Yes | `allow`, `deny` or `monitor`. See [Actions](#actions). |
| `direction` | Yes | `inbound`, `outbound` or `both`. |

### Conditions

Every condition is optional. A rule matches a flow only when all the conditions it names match. A condition that is left out matches anything.

| Field | Description |
| --- | --- |
| `protocols` | List drawn from `tcp`, `udp` and `icmp`, with no repeats. `icmp` covers both ICMP and ICMPv6. Empty or omitted means all three, unless the rule has `ports`. Other IP protocols are never judged and always pass. |
| `ports` | At most 256 entries. Each is a string `"N"` or a range `"L-H"`, or a JSON integer, from `0` to `65535`, with `L` no greater than `H`. An outbound rule matches the **remote** port and an inbound rule the **local** port. Ports apply to TCP and UDP only: **a rule that names `ports` never matches ICMP**, so ICMP is matched only by a rule without `ports`. To allow or deny ping, write a rule with `protocols: ["icmp"]` and no `ports`. Listing `icmp` in `protocols` together with `ports` is refused when you save. Omitted means any port. |
| `remote_nets` | The remote address ranges. An object `{"cidrs": [...], "lookups": [...]}` with at least one entry in total. Omitted means any remote. See [Remote addresses](#remote-addresses). |
| `remote_domains` | The remote names. An object `{"domains": [...], "lookups": [...]}` with at least one entry in total. **Outbound only**: refused unless `direction` is `outbound`. See [Remote domains](#remote-domains). |
| `apps` | One to 1,024 program selectors `{"kind": ..., "value": ...}`. Omitted means any program. See [Applications](#applications). |
| `users` | One to 1,024 user entries. Omitted means any user. See [Users](#users). |
| `schedule` | When the rule is active. Omitted means always. See [Schedules](#schedules). |
| `not_before`, `not_after` | RFC 3339 times, whole seconds, after 1970. The rule is active from `not_before` and until `not_after`. When both are set, `not_before` must be earlier. The sensor enforces them even when offline. Leave a field out, or set it to `null`, for no limit on that side. An empty string (`""`) is refused, so a tool that writes every field must omit it or send `null`. |
| `policies` | List of `network_control_policy` record names the rule applies to. Empty or omitted means every policy. At most 64 entries of at most 128 bytes, without padding or repeats. A name that matches no policy is accepted, because the policy may be created later. |

A `remote_nets` and a `remote_domains` in the same rule are an **OR**: the rule matches a remote that is in either.

Keywords are case-sensitive and must be lowercase exactly as shown. A wrongly cased value is refused and the error names the canonical spelling. Unknown fields are refused when you save the record.

Two things live in the record's metadata rather than in its data:

- A comment explaining why the rule exists goes in the metadata `comment`.
- A temporary rule takes a metadata `expiry`. An expired record is dropped. See [A temporary exception](#a-temporary-exception).

Only enabled records apply. Records created without metadata are enabled by default in this hive. Setting any metadata on create, such as a comment, tags or an expiry, without also passing `--enabled` stores the record disabled.

## Actions

| Action | Effect |
| --- | --- |
| `allow` | The flow passes, and no later rule is looked at. |
| `deny` | The flow is blocked in an `enforcing` policy, and reported as a would-be denial in the permissive modes. No later rule is looked at. |
| `monitor` | Never decides. The sensor reports a would-be denial with reason `MONITOR` naming this rule, and judging carries on with the next rule. The flow passes only if a later allow rule, or an `allow` or `monitor` default, lets it through: under an enforcing `deny` default it is blocked, and reported as that default. It is reported only if the flow reaches this rule, that is, no earlier allow or deny decided it. |

Rules are evaluated in `order`, lowest first, and the first allow or deny that matches decides. This is not "deny wins": a deny with a high `order` never sees a flow that an earlier allow already let through. A monitor rule that comes after the deciding rule is never reached, so place it where you want to measure. See [Soaking before enforcing](#soaking-before-enforcing). A monitor report never raises a user notification and is never a resident-flow report. In `permissive` and `permissive_sync` policies (and while a lapsed lease has demoted a point), every deny is treated as a monitor, so it is reported and the flow passes.

## Remote addresses

`remote_nets.cidrs` holds up to 4,096 entries. Each is an IPv4 or IPv6 address, or a prefix like `10.0.0.0/8`.

- A bare address means that single host (`/32` or `/128`).
- Host bits are accepted and cleared: `10.1.2.3/8` is `10.0.0.0/8`.
- An IPv4-mapped IPv6 prefix of `/96` or longer means the IPv4 prefix. A dual-stack connection to `::ffff:203.0.113.5` is judged as `203.0.113.5`.

`remote_nets.lookups` holds up to 16 [Lookup](lookups.md) names. Their keys, which must be addresses or prefixes, are added to the rule's address list. Use a Lookup for a long or shared list: a Lookup is synced and edited like any other record, and any number of rules can reference it.

Inbound, the remote address is the peer's. Outbound, it is the destination's.

## Remote domains

`remote_domains.domains` holds up to 1,024 entries.

- `example.com` matches exactly that name.
- `*.example.com` matches that name and everything below it.
- Case is ignored. A name may have one trailing dot and is at most 253 bytes. Labels are 1 to 63 bytes of letters, digits, `_` and `-`. `*` is allowed only as a leading `*.`.
- The name that is matched is the one the application asked for, and any alias (CNAME) in the answer that points on to another name. The name a chain of aliases ends at is not matched. When `www.example.com` is an alias of `d1.cdn.example.net`, a rule on `www.example.com` or `*.example.com` matches the address and a rule on `*.cdn.example.net` does not. Write the names your applications ask for, not a provider's canonical names. Only the addresses in A and AAAA records are learned.

`remote_domains.lookups` holds up to 16 Lookup names whose keys are domains in the same form.

A domain rule matches the addresses the name **resolved to**, learned from the host's DNS answers. It has limits you need to know before relying on it. Read [Domain rules and their limits](../../5-integrations/extensions/limacharlie/network-control.md#domain-rules-and-their-limits).

!!! warning "A domain deny is best effort"
    On a host that learns no domains (a Mac with a local or VPN-client resolver, a Windows domain controller resolving through itself, a Linux host without a privileged stub, a Linux container or pod with a network namespace of its own, kernel 5.8, any application using DNS over HTTPS), a domain rule matches nothing, so a domain `deny` lets the traffic through. Use `remote_nets` for anything that must be blocked, and check `NO_RESOLVERS` and `NO_DOMAINS` in the status.

## Applications

Each selector is `{"kind": ..., "value": ...}`, matched through the same matcher as [Application Control rules](app-control-rule.md#rule-kinds), so the kinds, their platforms and the Linux limits are the same. A program matches the rule's `apps` when it matches any one selector:

| Kind | Matches |
| --- | --- |
| `path` | An exact file path. If the value ends with `\` or `/`, it matches every file under that directory. |
| `signer` | The Authenticode subject of the signing certificate on Windows, or the Apple Team ID on macOS. |
| `signing_id` | The macOS code-signing identifier. |
| `signer_root` | The SHA-256 thumbprint of any certificate in the validated chain (Windows). 64 hex characters. |
| `sha256` | The SHA-256 of the file. 64 hex characters. |

A value is at most 1,024 bytes with no leading or trailing whitespace. Digests are case-insensitive. A 40-character value in a `sha256` or `signer_root` is refused as looking like a SHA-1.

`apps` narrows which programs the rule applies to, not which sites. On Linux, `path` and `sha256` are the kinds that can match. A rule with `apps` never matches ICMP on Linux.

A program the sensor has not identified yet is held for up to 1.5 seconds when that could change the answer: its TCP connections on Windows, and any flow on macOS when the policy is enforcing. After that it is judged as unidentified, which `apps` and `users` rules do not match. On Linux, and for UDP and ICMP on Windows, nothing is held: the flow is decided at once as an unidentified program. Such a decision has the reason `PENDING_CLASS` in the event. A `deny` rule scoped by `apps` or `users` does not match an unidentified flow, so under a default allow that flow passes.

On Linux every program is unidentified when it starts, until the sensor has identified its process shortly after. Only an `apps` selector that is an exact `path` is known from a program's first connection. A `path` that names a directory, a `sha256` and every `users` entry apply once the process is identified, so a rule that depends on one of them does not match the connections a program opens as soon as it starts, such as those of a command run from a shell. Under a deny default, an `allow` scoped that way leaves those first connections blocked, with reason `PENDING_CLASS`. A process that has been running for a while is matched normally.

## Users

Each entry is non-empty, with no padding or control characters. The case of ASCII letters in names is ignored.

| Entry | Matches |
| --- | --- |
| `S-1-5-21-...` | The user with that Windows SID. |
| `group:S-1-5-32-544` | Any user whose token has that group SID. |
| `1000` | The POSIX user id. A number must fit in 32 bits. |
| `group:27` | The POSIX group id. |
| `bob` | The account name. `bob` matches `DOM\bob`, and `DOM\bob` matches only itself. |
| `group:wheel` | The group name, on macOS and Linux. On Windows a `group:` name never matches: name a Windows group by its SID. |

A POSIX group entry matches the effective group **and every supplementary group**, as a Windows group SID matches any group in the token. On POSIX, names are turned into ids when the policy is installed, so a name that does not exist on a host never matches there.

On Linux a `users` entry applies to a process once the sensor has identified it, shortly after it starts, so it does not match the connections a program opens as soon as it starts. See [Applications](#applications).

## Schedules

```json
{"tz": "America/New_York", "windows": [{"days": ["mon", "tue", "wed", "thu", "fri"], "start": "09:00", "end": "17:00"}]}
```

- `windows` holds 1 to 64 windows.
- `days` holds 1 to 7 of `sun`, `mon`, `tue`, `wed`, `thu`, `fri` and `sat`, with no repeats. They are the days a window **starts** on.
- `start` is `"HH:MM"` from `00:00` to `23:59`. `end` is `"HH:MM"` from `00:01` to `24:00`, exclusive.
- `end` earlier than `start` runs past midnight into the next day. `start` equal to `end` is refused: for a full day, write `00:00` to `24:00`.
- `tz` is an IANA zone name of at most 64 bytes. Empty or omitted uses the host's own zone.

Whether a window holds is the wall clock of the host's zone at that instant. A boundary inside a skipped hour at a daylight-saving change is reached when the clock jumps over it. A zone the host does not know is read as UTC, and the status says `UNKNOWN_TIME_ZONE`. A host with no clock reads every schedule and every validity time as open.

## Lookups in rules

A rule can name Lookups instead of listing every address or domain. Lookups are LimaCharlie's own named lists, they are synced and edited like any other hive, and the rule stays small.

- To **save** a rule that references a Lookup you need `lookup.get` or `lookup.get.<name>` for that Lookup, in addition to `app_control.set`. Otherwise a rule could copy the contents of a list you may not read onto sensors. The Lookup does not have to exist yet when you save, so you can write the rule before the Lookup, for instance from infrastructure as code.
- The cloud reads each Lookup when it builds a policy. A Lookup that is missing, disabled or unreadable, or that has a key that is not an address (for `remote_nets`) or a name (for `remote_domains`), stops **only the policies whose rules use it**. Their sensors keep their current policy, and an organization error is logged.
- A rule whose `remote_nets` and `remote_domains` both resolve to nothing, for example because its Lookup is empty, is left out of the policy. No organization error reports it, so check the sensor's rule count (`NETWORK_CONTROL_N_RULES`) if a rule seems to have no effect. The same applies to a rule whose `policies` list names a policy that does not exist. A rule limited to an empty list matches nothing. It never widens to any remote.
- **A rule cannot use an ACL-scoped Lookup.** A Lookup that carries any `acl:` scope tag is never copied into a Network Control policy, because the policy reaches sensors outside that scope. Because a Lookup need not exist when the rule is saved, this is checked when the policy is built, not at save. A rule that names one is handled like a missing Lookup: that policy stops updating, its sensors keep their current policy, and an organization error names the rule and the Lookup. Use a Lookup without an `acl:` tag instead.
- The keys come from the Lookup's `lookup_data`. A lookup stored only in the optimized form is read from its indicators.
- An organization's enabled rules can reference at most 64 distinct Lookups.
- The extension reads each Lookup with its own key in the organization, which needs `lookup.get` too. A subscription made before the extension asked for it does not have it, and policies whose rules use a Lookup stop updating until you re-key the subscription. See [Let the extension read Lookups](../../5-integrations/extensions/limacharlie/network-control.md#3-let-the-extension-read-lookups).

## How rules are evaluated

The sensor takes the flow's direction, protocol and port, then walks the rules that apply to its policy in order and stops at the first allow or deny whose conditions all match. A monitor rule that matches before the deciding rule is remembered and reported. If no rule decides, the policy's default does. The full description, with defaults and modes, is on the [overview page](../../5-integrations/extensions/limacharlie/network-control.md#how-it-works).

## Permissions

Managing records in the `network_control_rule` hive requires:

- `app_control.get` to read rules.
- `app_control.set` to create, edit and delete rules and their metadata.
- `lookup.get` (or `lookup.get.<name>`) on every Lookup a rule references, to save it.

See [Permissions](../../8-reference/permissions.md#application-control).

## Examples

The examples use the `limacharlie network-control` commands, which are in the CLI from version 5.20.0. With an older CLI, use `limacharlie hive` with `--hive-name network_control_rule`. Pass `--oid <oid>` if your CLI is not already pointed at the organization. They build on the `servers-default-deny` policy from the [policy page](network-control-policy.md#a-default-deny-outbound-policy).

### Default-deny outbound with DNS to the configured resolvers

A default-deny outbound host needs three things: DNS to its resolvers, an allow for each destination it needs, and, on a cloud VM, the [metadata service](../../5-integrations/extensions/limacharlie/network-control.md#cloud-vm-metadata-service). Keep the resolver addresses in a Lookup so every tenant can set its own.

The Lookup `corp-dns-resolvers`, with the addresses of the servers in `/etc/resolv.conf` or the adapter settings. The addresses below are placeholders:

```yaml
hives:
    lookup:
        corp-dns-resolvers:
            data:
                lookup_data:
                    10.0.0.2: {}
                    10.0.0.3: {}
            usr_mtd:
                enabled: true
```

The rule that allows DNS to them. DNS uses UDP and, for large answers, TCP:

```json
{
    "order": 20,
    "action": "allow",
    "direction": "outbound",
    "protocols": ["udp", "tcp"],
    "ports": [53],
    "remote_nets": {"lookups": ["corp-dns-resolvers"]},
    "policies": ["servers-default-deny"]
}
```

```bash
limacharlie network-control rule set \
  --key allow-dns-resolvers \
  --input-file dns.json \
  --enabled \
  --comment "DNS to the configured resolvers only"
```

An allow for a SaaS endpoint by name. It only works because DNS to the resolvers is allowed, so the sensor can see the answers:

```json
{
    "order": 100,
    "action": "allow",
    "direction": "outbound",
    "protocols": ["tcp"],
    "ports": [443],
    "remote_domains": {"domains": ["github.com", "*.githubusercontent.com"]},
    "policies": ["servers-default-deny"]
}
```

Saved as `allow-github-https`. The same rules written as infrastructure as code:

```yaml
hives:
    network_control_rule:
        allow-dns-resolvers:
            data:
                order: 20
                action: allow
                direction: outbound
                protocols: [udp, tcp]
                ports: [53]
                remote_nets:
                    lookups: [corp-dns-resolvers]
                policies: [servers-default-deny]
            usr_mtd:
                enabled: true
                comment: DNS to the configured resolvers only
        allow-github-https:
            data:
                order: 100
                action: allow
                direction: outbound
                protocols: [tcp]
                ports: [443]
                remote_domains:
                    domains: [github.com, "*.githubusercontent.com"]
                policies: [servers-default-deny]
            usr_mtd:
                enabled: true
```

Git Sync and `limacharlie sync` do not carry the Network Control hives yet. The record shape above is what they will read.

### Cloud metadata allows

On a cloud VM, add the records for its cloud ahead of the others. The console's **Add cloud metadata rules** picker saves them for you, under the rule ids `cloud-metadata-gcp`, `cloud-metadata-gcp-dns`, `cloud-metadata-aws`, `cloud-metadata-aws-dns`, `cloud-metadata-aws-time`, `cloud-metadata-azure`, `cloud-metadata-azure-wireserver`, `cloud-metadata-azure-dns` and `cloud-metadata-azure-health-probes`. The [overview](../../5-integrations/extensions/limacharlie/network-control.md#cloud-vm-metadata-service) has the same records ready to save for Google Cloud, AWS and Azure. As an example, for Google Cloud, saved as `cloud-metadata-gcp`:

```json
{
    "order": 10,
    "action": "allow",
    "direction": "outbound",
    "protocols": ["tcp"],
    "ports": ["80"],
    "remote_nets": {"cidrs": ["169.254.169.254/32"]}
}
```

```bash
limacharlie network-control rule set \
  --key cloud-metadata-gcp \
  --input-file gcp-metadata.json \
  --enabled \
  --comment "GCE metadata server: ssh keys, guest agent, identity tokens"
```

### Soaking before enforcing

A `monitor` rule never decides. It only reports, and judging carries on with the later rules and the default. So it keeps traffic flowing only where something later lets the flow through. **Under an enforcing `deny` default, a monitor rule does not keep traffic flowing**: a flow that nothing later allows falls to the default and is blocked, and it is reported as the default's deny, not as `MONITOR`.

There are two ways to soak, depending on what you are about to enforce.

**Soaking a default-deny.** Set the policy's default to `monitor` instead of `deny`. Everything the default would have blocked passes and is reported as a would-be denial that names the rule id `default`. Change it to `deny` when the reports are quiet. The [policy page](network-control-policy.md#staged-rollout-by-tag) has the policy.

**Soaking a new deny rule.** You want to block outbound SMB (TCP 445) but are not sure what depends on it. Write the rule as `monitor` in a policy whose default lets the flow through, so a flow that reaches the rule is reported and still passes. This policy is `enforcing` with `default_outbound: allow`, so everything else is untouched:

```json
{
    "priority": 30,
    "tags": ["netctl-smb-soak"],
    "mode": "enforcing",
    "default_inbound": "allow",
    "default_outbound": "allow"
}
```

Saved as the policy `smb-soak`. Then the rule:

```json
{
    "order": 200,
    "action": "monitor",
    "direction": "outbound",
    "protocols": ["tcp"],
    "ports": [445],
    "policies": ["smb-soak"]
}
```

```bash
limacharlie network-control rule set \
  --key soak-smb-out \
  --input-file soak-smb.json \
  --enabled \
  --comment "Soak: would blocking outbound SMB break anything?"
```

Read the reports with the D&R rule on `NETWORK_CONTROL_DENIED` from the [overview](../../5-integrations/extensions/limacharlie/network-control.md#reading-would-be-denials), or filter on `NETWORK_CONTROL_MATCHED_RULE_ID` equal to `soak-smb-out`. Add allows with a lower `order` for the legitimate destinations: a flow that an earlier allow decides never reaches the monitor rule, so it is not reported. When the reports are quiet, change the action to `deny`:

```json
{
    "order": 200,
    "action": "deny",
    "direction": "outbound",
    "protocols": ["tcp"],
    "ports": [445],
    "policies": ["smb-soak"]
}
```

Only the deny blocks now. A `deny` rule is also reported in a `permissive` policy, with reason `RULE`, without blocking anything. Use `monitor` when the policy is enforcing and you need the rule to report without blocking.

### Blocking inbound ssh except from the office

An ordered pair. The allow comes first and the deny catches the rest. Inbound ports are the **local** port.

```json
{
    "order": 40,
    "action": "allow",
    "direction": "inbound",
    "protocols": ["tcp"],
    "ports": [22],
    "remote_nets": {"cidrs": ["192.0.2.0/24"]}
}
```

Saved as `allow-ssh-office`, and:

```json
{
    "order": 50,
    "action": "deny",
    "direction": "inbound",
    "protocols": ["tcp"],
    "ports": [22]
}
```

Saved as `deny-ssh-other`. `192.0.2.0/24` is a documentation range: use your own.

### One program only

Allow a backup agent, identified by its signer, to reach its server, and no other program to reach that server:

```json
{
    "order": 90,
    "action": "allow",
    "direction": "outbound",
    "protocols": ["tcp"],
    "ports": [8443],
    "remote_domains": {"domains": ["backup.example.com"]},
    "apps": [{"kind": "signer", "value": "C=US, S=California, O=Example Corp, CN=Example Corp"}]
}
```

Take the exact signer string from a real event rather than typing it. The entries of `apps` are alternatives: a program matches if any one of them matches, so adding a `path` entry would widen the rule, not narrow it.

### A temporary exception

Give a vendor a time-limited allow. Set the expiry with the CLI `--expiry` flag, which takes Unix epoch **seconds**. This one expires in seven days.

```json
{
    "order": 95,
    "action": "allow",
    "direction": "outbound",
    "protocols": ["tcp"],
    "ports": [443],
    "remote_nets": {"cidrs": ["198.51.100.0/24"]},
    "policies": ["servers-default-deny"]
}
```

`network-control rule set` has no `--expiry` flag, so this one uses `hive set`.

```bash
limacharlie hive set \
  --hive-name network_control_rule \
  --key temp-allow-vendor \
  --input-file temp-rule.json \
  --enabled \
  --expiry "$(python3 -c 'import time; print(int(time.time()) + 7 * 86400)')" \
  --comment "Vendor access, time limited"
```

The hive stores expiry in milliseconds, so `hive get` shows the value times 1000, and in infrastructure as code `usr_mtd.expiry` is in milliseconds too. When the record expires, the hive drops it, and the next sync removes the allow from sensors.

`not_before` and `not_after` give a rule a validity window that the sensor enforces itself, even offline. Use them when the window must not depend on the cloud being reachable. A metadata `expiry` removes the record at the cloud, and reaches sensors on their next sync.

### Listing and reading rules

```bash
limacharlie network-control rule list
limacharlie network-control rule get --key allow-dns-resolvers
```

## What is refused when you save

The hive refuses a record the cloud could not render or the sensor could not apply:

- A missing `order`, `action` or `direction`, or a keyword spelled in any other case.
- An unknown field.
- A rule id that is empty, over 64 bytes, contains control characters, or is `default`.
- `ports` together with `icmp` in `protocols`, a port outside `0` to `65535`, a range with its low end above its high end, or more than 256 entries.
- `remote_domains` on a rule whose direction is not `outbound`.
- A `remote_nets` or `remote_domains` object with no entries, a CIDR or domain that does not parse, or more than the entry limits.
- A selector with a bad kind, an empty or padded value, or a `sha256` or `signer_root` that is not 64 hex characters.
- A user entry that is empty, padded, contains control characters, or a number over 32 bits.
- A schedule with an empty or too long window list, a bad day, a time out of range, `start` equal to `end`, or a `tz` that is not an IANA zone.
- `not_before` that is not earlier than `not_after`, a time that is not RFC 3339, or an empty string for either field (omit it or use `null`).
- A `policies` list with repeats, a padded name, or over 64 entries.
- A reference to a Lookup you cannot read.

## Limits

- Record name (the rule id): 64 bytes.
- Record size: 256 KiB.
- Port entries per rule: 256.
- CIDRs per rule inline: 4,096. Domains inline: 1,024. Lookups per list: 16.
- Selectors per rule: 1,024. Users per rule: 1,024. Schedule windows: 64.
- `policies` entries per rule: 64.
- Rules applying to a single policy: 1,024. See the [overview](../../5-integrations/extensions/limacharlie/network-control.md#limits) for the per-policy limits on lists.

## See Also

- [Network Control](../../5-integrations/extensions/limacharlie/network-control.md)
- [Network Control policies](network-control-policy.md)
- [Application Control rules](app-control-rule.md)
- [Lookups](lookups.md)
- [Config Hive overview](index.md)
