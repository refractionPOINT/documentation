# Endpoint Control rules

A rule says what an app may do: whether it runs, whether it may install other programs, and what it may connect to. A rule can also be for any app, to open or close something for the whole machine.

Each rule is one record in the `endpoint_control_rule` hive. The record name is the rule's id, and events show it. Which machines a rule reaches depends on the [policies](policies.md).

Rules have no order. **A block always wins**, whatever the other rules say. [How a decision is made](decisions.md) has the details.

## Write a rule

Save this as `rule.yaml`. It blocks one file by its hash, in every policy:

```yaml
apps:
  - sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
run: block
```

```bash
limacharlie endpoint-control rule set --key block-tool-x --input-file rule.yaml --enabled \
  --comment "Tool X, blocked after the January review"
```

A change reaches an online machine at its next sync, usually within 5 minutes. A new rule is enabled, unless you save it with a comment, tags or an expiry and leave out `--enabled`.

## Fields

| Field | Meaning |
| --- | --- |
| `apps` | Required. `any`, or a list of 1 to 1,024 [ways to name an app](#naming-apps). A program that matches one of them matches the rule. |
| `run` | `allow` or `block`: whether these apps may run. Needs named apps. |
| `trusted_installer` | `true`: what these apps start, and what those processes write, may run. See [Trusted installers](#trusted-installers). Needs named apps. |
| `network` | What these apps, or any app, may connect to. See [The network part](#the-network-part). |
| `include_children` | Required when `network` is set for named apps, and refused otherwise. Write `false`: the network part is for the app, and not for the programs it starts. |
| `policies` | The names of the policies that the rule is for, at most 64. Empty or left out means every policy. |
| `exclude_tags` | The rule doesn't apply on sensors that have one of these tags. |
| `users`, `schedule`, `active_from`, `active_until` | [Limit the network part](#limit-a-rule-to-users-or-times) to some users or times. |

A rule needs at least one of `run`, `trusted_installer` and `network`. `run: block` stands alone, because a program that can't run installs nothing and connects to nothing.

A name in `policies` that doesn't exist is accepted, so you can write the rule first. Check the spelling: until the policy exists, the rule applies to nothing there.

## Naming apps

Each entry in `apps` has exactly one of these keys:

| Key | What it matches | Where |
| --- | --- | --- |
| `path` | The full path of the program. A value that ends in `\` or `/` matches everything under that directory. | Windows, macOS, Linux |
| `signer` | The subject of the signing certificate on Windows, or the Apple Team ID on macOS. | Windows, macOS |
| `signing_id` | The macOS code-signing identifier. | macOS |
| `signer_root` | The SHA-256 thumbprint of any certificate in the program's validated chain. | Windows |
| `sha256` | The SHA-256 of the file. | Windows, macOS, Linux |

- **Copy the signer from an event** instead of typing it. It is `APP_CONTROL_SIGNER` in an `APP_CONTROL_DENIED` event, and [Observations](observations.md) shows it too. A signer of 128 bytes or more is left out of the events in `rehearsal` and `enforcing`. Take it from a machine in `audit`.
- **Paths have no wildcards.** `*` and `?` are ordinary characters. Upper and lower case are the same for ASCII letters.
- **Allow a directory only if ordinary users can't write to it.** Whatever they put there may run.
- **A hash is one exact file.** It stops matching at the next update. That is right for blocking a known bad file, and wrong for software that updates itself. The sensor also [can't hash every large file](programs.md#programs-the-sensor-cannot-hash).
- **Use the SHA-256 thumbprint** in `signer_root`, 64 characters long. Windows shows the shorter SHA-1 first, and that is refused.
- **On Linux only `path` and `sha256` match**, because Linux programs carry no signature. See [Rules on Linux](linux.md#rules-on-linux).

A value has at most 1,024 bytes.

!!! tip "YAML and backslashes"
    Put Windows paths between single quotes: `'C:\Program Files\Example\'`. Between double quotes, each backslash must be written twice.

## Programs

Software from one company, and everything in a directory that only administrators can change:

```yaml
apps:
  - signer: 'C=US, S=California, L=San Francisco, O=Example Corp, CN=Example Corp'
  - path: 'C:\Program Files\'
run: allow
policies: [workstations]
```

`run: allow` only changes something under a policy with `default: block`. With `default: allow`, everything that isn't blocked runs anyway.

### Trusted installers

An update brings new files, and a hash or path rule doesn't know them. Name the updater as a trusted installer, and the sensor allows:

- every program that the updater starts, and everything those programs start;
- every file that those processes write, when it runs later. The sensor remembers the content of the file, so a copy may run and a changed file may not.

```yaml
apps:
  - signer: 'C=US, S=California, L=San Francisco, O=Example Corp, CN=Example Corp'
run: allow
trusted_installer: true
policies: [workstations]
```

- Name the `policies` it is for. Without them, the rule also counts during a [lockdown](lockdown.md#what-keeps-running).
- `trusted_installer` doesn't allow the updater itself. That is what `run: allow` is for in this rule.
- It trusts a lot, so name the updater as narrowly as you can. `sha256` is refused, because the updater's own hash changes at its next update.
- Blocks still win, and it changes nothing under `default: allow`.
- Delete the rule, and everything it trusted loses that trust.

[Programs](programs.md#self-updating-software-and-trusted-installers) has the limits. On Linux, name the [package managers](linux.md#package-managers-as-trusted-installers).

## The network part

`network` has four parts, and needs at least one of them:

| Field | Meaning |
| --- | --- |
| `allow` | A list of what may be reached, or may connect. |
| `block` | A list of what may not. |
| `report` | A list of what to report. It never decides: the connection passes or not because of the rest. |
| `default` | `allow` or `block`: what happens to the other **outbound** connections of these apps. Needs named apps. |

An app that may only talk to its own service:

```yaml
apps:
  - path: 'C:\Program Files\Example\agent.exe'
include_children: false
network:
  default: block
  allow: ['*.example.com', 203.0.113.0/24]
policies: [workstations]
```

An address that nobody may reach:

```yaml
apps: any
network:
  block: [198.51.100.7]
```

### Entries

An entry is a text or an object. A text is one remote: an address, a range or a domain. An object can say more, and everything in it is optional:

| Key | Meaning | When left out |
| --- | --- | --- |
| `remote` | A list of addresses, ranges, domains and [Lookups](#lookups). One match is enough. | Any address |
| `ports` | A list like `[443, '8000-8100']`, at most 256 entries. For outbound traffic it is the remote port, for inbound the local one. | Any port |
| `protocols` | Any of `tcp`, `udp` and `icmp`. | Any of the three. With `ports`: `tcp` and `udp`. |
| `direction` | `outbound`, `inbound` or `both`. | `outbound` |
| `except` | In `block` entries only. What the block [doesn't cover](#exceptions-to-a-block). | No exception |

A connection matches an entry when it matches everything that the entry names.

- A range is written like `10.0.0.0/8` or `2001:db8::/32`.
- `example.com` is that one name. `*.example.com` is that name and everything below it.
- To match any address, leave `remote` out. The words `any` and `*` are refused there, and so are URLs and `host:port`.
- Domains only work for outbound traffic, and have [limits you need to know](network.md#domain-rules-and-their-limits). Don't rely on a domain in a `block` entry. Block the addresses.
- `ports` can't go with `icmp`. To allow ping, write an entry with `protocols: [icmp]` and no ports.

Inbound SSH and RDP from your own range only, in a policy with `inbound: block`:

```yaml
apps: any
network:
  allow:
    - direction: inbound
      remote: [192.0.2.0/24]
      protocols: [tcp]
      ports: [22, 3389]
```

### Exceptions to a block

Because a block always wins, an `allow` can't make a hole in it. Write the hole into the block:

```yaml
apps: any
network:
  block:
    - remote: [203.0.113.0/24]
      except:
        remote: [203.0.113.10]
        ports: [443]
```

This blocks the range, except port 443 of one address. An exception holds when **everything** it names matches. Port 80 of that address stays blocked, and so does port 443 of the others.

`except` takes `remote`, `ports`, `protocols` and `apps`. Its `remote` takes addresses and ranges only. A block with an `except.remote` can't name domains or Lookups.

SMB is blocked, except for the backup agent:

```yaml
apps: any
network:
  block:
    - protocols: [tcp]
      ports: [445]
      except:
        apps:
          - path: /opt/backup/agent
policies: [servers]
```

`except.apps` has conditions that are only checked when the policy is built. If one isn't met, the policy isn't delivered, its sensors keep the one they have, and an organization error says why:

- The policy's default for that direction must be `allow`. With `block` or `report`, write `allow` entries for the apps that may connect.
- An app in `except.apps` can't also be named by a rule with `default: block`. If the two are different apps, name both by the same kind of key, so that the difference can be seen.
- Two blocks that cover the same connections must except the same apps.

### Lookups

Put a long or shared list in a [Lookup](../../../../7-administration/config-hive/lookups.md), and name it in `remote`:

```yaml
apps: any
network:
  block:
    - remote:
        - lookup: blocked-destinations
```

The keys of the Lookup are addresses, ranges and domains. Change the Lookup, and machines get the change within a few minutes.

- You need `lookup.get` or `lookup.get.<name>` for every Lookup that the rule names. The Lookup doesn't have to exist yet.
- The extension reads the Lookup with its own key. An old subscription may need a [new key](network.md#let-the-extension-read-lookups).
- **If a Lookup is missing, disabled or unreadable, or has a key that isn't an address, a range or a domain, the policies that use it aren't updated.** Their sensors keep what they have, and an organization error names the Lookup.
- A Lookup with an `acl:` tag can't be used, because the policy could reach sensors outside that scope.
- An entry whose Lookups are all empty matches nothing. It never turns into "any address".
- A Lookup with domains only fits an entry for outbound traffic.

### DNS to your own resolvers

Under `outbound: block`, a machine needs this rule before any other. Name your resolvers in a Lookup, so that each organization can have its own:

```yaml
hives:
  lookup:
    corp-dns-resolvers:
      data:
        lookup_data:
          10.0.0.2: {}
          10.0.0.3: {}
      usr_mtd: {enabled: true}
  endpoint_control_rule:
    allow-dns:
      data:
        apps: any
        network:
          allow:
            - remote: [{lookup: corp-dns-resolvers}]
              protocols: [udp, tcp]
              ports: [53]
        policies: [servers]
      usr_mtd: {enabled: true}
    allow-github:
      data:
        apps: any
        network:
          allow:
            - remote: [github.com, '*.githubusercontent.com']
              protocols: [tcp]
              ports: [443]
        policies: [servers]
      usr_mtd: {enabled: true}
```

`allow-github` works because of `allow-dns`: the sensor learns the addresses of a domain from the DNS answers that the machine gets. The addresses above are placeholders. Use those from `/etc/resolv.conf` or the network settings.

## Limit a rule to users or times

These fields are for rules that have only a `network` part. They are refused with `run` or `trusted_installer`, so split such a rule in two.

```yaml
apps: any
network:
  allow:
    - remote: [vendor.example.com]
      protocols: [tcp]
      ports: [443]
users: ['CORP\support']
schedule:
  tz: America/Vancouver
  windows:
    - days: [mon, tue, wed, thu, fri]
      start: '09:00'
      end: '17:00'
active_from: '2027-01-15T00:00:00Z'
active_until: '2027-02-15T00:00:00Z'
policies: [servers]
```

Outside its users or times, the whole network part is as if it weren't there, its `default` included.

!!! tip "Quotes around times"
    Put times between quotes in YAML. Without them, many YAML tools turn `17:00` into a number.

**`users`** has at most 1,024 entries. Case doesn't matter in names.

| Entry | Matches |
| --- | --- |
| `bob`, `CORP\alice` | The account. `bob` matches it in every domain, `CORP\alice` only in that one. |
| `S-1-5-21-...` | The Windows user with that SID. |
| `group:S-1-5-32-544` | A member of that Windows group. On Windows, a group must be named by its SID. |
| `'1000'`, `'group:27'` | The user id or group id on macOS and Linux. |
| `group:wheel` | The group with that name on macOS and Linux. |

**`schedule`** has 1 to 64 windows. `days` are the days on which a window starts. An `end` before the `start` runs into the next day. A full day is `'00:00'` to `'24:00'`. `tz` is a zone name like `Europe/Paris`. Without it, the machine's own zone counts. A machine that doesn't know the zone uses UTC, and its status says `UNKNOWN_TIME_ZONE`.

**`active_from` and `active_until`** are times with a date and a zone, in whole seconds. The sensor keeps to them even when it is offline.

On Linux a new process is unknown for a moment, so a rule with `users` can miss the first connections of a program. See [Programs the sensor doesn't know yet](network.md#programs-the-sensor-does-not-know-yet).

## A temporary rule

Give the record an expiry. It is in Unix **seconds** for the CLI flag, which the generic Hive command has:

```bash
limacharlie hive set \
  --hive-name endpoint_control_rule \
  --key temp-vendor-setup \
  --input-file temp-rule.yaml \
  --enabled \
  --expiry "$(python3 -c 'import time; print(int(time.time()) + 7 * 86400)')" \
  --comment "Vendor installer, for one week"
```

After a week the rule no longer applies, and machines drop it at their next sync. In the `usr_mtd` of a file, the expiry is in milliseconds.

The expiry works for every rule. For a network rule that must end on time even on an offline machine, use `active_until`.

## Names and ids

A rule name has 1 to 64 bytes. It can't be `default`, which events use for a policy's own default, and it can't contain `~`.

A rule that says several things reaches the sensor in parts. The first part has the rule's name, and the next ones have `~2`, `~3` and so on behind it. So `APP_CONTROL_MATCHED_RULE_ID` and `NETWORK_CONTROL_MATCHED_RULE_ID` can say `office~3`. That is the rule `office`.

The name of such a rule can have at most 58 bytes. These rules can become several parts:

- more than one app with `run` or `trusted_installer`, or both of these fields;
- a `network` with more than one entry, with a `default`, or with an `except`.

The number of a part can change when you edit a rule. In a D&R rule, compare the id without it:

```yaml
op: matches
path: event/NETWORK_CONTROL_MATCHED_RULE_ID
re: '^office(~[0-9]+)?$'
```

## Limits for one rule

| What | At most |
| --- | --- |
| Record | 256 KiB |
| Apps in `apps` | 1,024 |
| Apps in all its `except` parts together | 1,024 |
| Entries written as objects | 256 |
| Addresses and ranges | 4,096 |
| Domains | 1,024 |
| Different Lookups | 16 |
| Ports in one entry | 256 |
| Users | 1,024 |
| `policies`, and `exclude_tags` | 64 each |

Need more addresses or domains? Put them in a Lookup. The limits for [one policy](network.md#limits) count all the rules that apply to it.

## See also

- [How a decision is made](decisions.md)
- [Checking a machine](check.md)
- [Policies](policies.md)
