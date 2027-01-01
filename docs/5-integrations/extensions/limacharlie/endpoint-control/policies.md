# Endpoint Control policies

A policy says which machines it is for, and what Endpoint Control does on them. It has two areas, **programs** and **network**, and covers at least one of them. What a single app may do is in [rules](rules.md).

Each policy is one record in the `endpoint_control_policy` hive. The record name is the policy's name. Rules refer to it, and events show it (`APP_CONTROL_POLICY_LABEL`, `NETWORK_CONTROL_POLICY_LABEL`).

## Write a policy

--8<-- "includes/endpoint-control-convert-first.md"

```yaml
priority: 100
platforms: [windows, macos, linux]
tags: [workstations]
exclude_tags: [lab]
show_tray_icon: false
programs:
  mode: audit
  default: block
  trust_os_vendor: true
  on_enable: report
  notify_users: false
network:
  mode: audit
  inbound: allow
  outbound: allow
  notify_users: false
  max_age_sec: 0
```

```bash
limacharlie endpoint-control policy set --key workstations --input-file policy.yaml --enabled
```

That policy has every field. Most need only a few of them. A new policy is enabled, unless you save it with a comment, tags or an expiry and leave out `--enabled`.

### Which machines

| Field | Meaning |
| --- | --- |
| `priority` | A whole number, 0 when left out. The lowest number is checked first. Equal numbers go by policy name. |
| `platforms` | Any of `windows`, `macos` and `linux`. Empty or left out means all three. |
| `tags` | The sensor must have all of them. Empty or left out means any sensor. |
| `exclude_tags` | The sensor must have none of them. |
| `show_tray_icon` | `true` shows the sensor's icon on Windows and macOS, in a policy that has a `programs` area. It opens the history of the notifications. Default `false`. |

`tags` and `exclude_tags` hold at most 64 tags each, of at most 256 bytes. A tag can't be in both.

### Programs

| Field | Meaning |
| --- | --- |
| `mode` | Required. `off`, `audit`, `rehearsal` or `enforcing`. See [Modes](#modes). |
| `default` | Required. What happens to a program that nothing else decides. `block` means that only approved software runs. `allow` means that everything runs except what a rule blocks. |
| `trust_os_vendor` | `true` (the default) allows the programs of the operating system: those of Windows itself, Apple's on macOS, and on Linux the files of [packages that the distribution signed](linux.md#os-vendor-trust-package-provenance). Other software that Microsoft signs needs a rule. |
| `on_enable` | What the sensor does about programs that already run when the policy arrives: `leave`, `report` (the default) or `terminate`. See [Programs that are already running](programs.md#programs-that-are-already-running). |
| `notify_users` | `true` tells the person at the computer when a program is blocked, on Windows and macOS. Default `false`. |

An `enforcing` policy with `default: block` must trust the OS vendor. With `trust_os_vendor: false` it is refused, because no sensor can apply it.

### Network

| Field | Meaning |
| --- | --- |
| `mode` | Required. `off`, `audit` or `enforcing`. See [Modes](#modes). |
| `inbound`, `outbound` | Both required. What happens to a connection in that direction that no rule decides: `allow`, `block`, or `report`, which allows it and reports it. |
| `notify_users` | `true` tells the person at the computer when an outbound connection is blocked, on Windows and macOS. Default `false`. |
| `max_age_sec` | How long a sensor may go on blocking without hearing from the cloud: `0` (the default) for no limit, or `7200` to `31536000` seconds. See [Maximum age](#maximum-age). |

Unknown fields are refused, and so is a word with the wrong case. The error says what to write instead.

## Which policy a machine gets

The two areas are settled separately. In each, a machine gets the first enabled policy, by `priority` and then by name, that matches it **and** has that area.

So a machine can have its programs decided by one policy and its network by another. Take these two:

| Policy | `priority` | `tags` | Areas |
| --- | --- | --- | --- |
| `servers` | 10 | `server` | `network` |
| `everyone` | 100 | none | `programs` and `network` |

A machine tagged `server` gets its network rules from `servers` and its program rules from `everyone`. Every other machine gets both from `everyone`.

- Two policies never mix within one area. The second one is ignored there, its rules included.
- **An area with `mode: 'off'` still counts.** If `servers` had it in its network area, the network would be off on servers. `everyone` would not take over. To let a later policy decide, leave the area out.
- A machine that no policy covers in an area has no Endpoint Control there.

## Modes

| Mode | Programs | Network |
| --- | --- | --- |
| `off` | Nothing is decided or reported. | The same. |
| `audit` | The sensor looks at each program after it starts and reports what the policy would block. Nothing is blocked or slowed down. | The sensor judges each new connection and reports what it would block. Nothing is blocked. |
| `rehearsal` | The sensor does everything it does when enforcing, then lets the program run. Use it as the last step before you enforce. | Not available: `audit` already uses the path that blocks. |
| `enforcing` | The sensor blocks what the policy says. | The same. |

!!! warning "Put quotes around `off`"
    In YAML, write `mode: 'off'`. Many YAML tools, the LimaCharlie CLI included, read a bare `off` as `false`, and the record is refused.

A report of something that was not blocked is the same event as a block, with `APP_CONTROL_IS_ENFORCED` or `NETWORK_CONTROL_IS_ENFORCED` set to `0`.

Events and the sensor's status give the mode as a number: `0` off, `1` audit, `2` rehearsal, `3` enforcing.

## Maximum age

A policy can cut a machine off so badly that a corrected policy can't reach it. `max_age_sec` is the way out: when the sensor has had no fresh copy of the network policy for that long, it stops blocking and only reports.

- The time runs from the moment the cloud signed the policy.
- From half of that time, the sensor asks for a new signature. A machine that is online keeps enforcing.
- A machine that is offline for longer falls back to `audit`, and its status says `POLICY_STALE`.

The cost is that a laptop that stays offline stops blocking. Use `0` for machines that should never relax. `7200`, two hours, is the shortest time.

The `expiry` in a record's metadata is something else: it removes the record in the cloud, and that only reaches machines that sync.

## Change a policy

A change reaches an online machine at its next sync, usually within 5 minutes.

Some changes take protection away from machines: deleting or disabling a policy, changing its `priority`, `platforms`, `tags` or `exclude_tags`, or removing an area. Before one of these, the CLI counts the machines and shows you the result:

```console
$ limacharlie endpoint-control policy delete --key workstations
Deleting policy 'workstations', out of 1200 sensors:
  programs: 40 lose protection, 12 get another policy, 0 are newly covered
  network: 0 lose protection, 0 get another policy, 0 are newly covered
Error: Nothing was deleted: this needs the --confirm flag.
```

Run it again with `--confirm` to go ahead. A change that takes protection from no machine doesn't need the flag, except a delete, which always does. If the machines can't be counted, nothing is changed.

Setting a `mode` to `off` or `audit` also ends blocking, and it is **not** counted. Neither is any change through `limacharlie hive`, `limacharlie sync` or Git Sync. [When a policy stops](stopping.md) says what happens on the machines.

## Examples

### Only approved software on Windows

```yaml
priority: 100
platforms: [windows]
programs:
  mode: enforcing
  default: block
```

Windows itself runs, and the programs that a [rule](rules.md) allows. Everything else is blocked. Try it with `mode: audit` first.

### Everything except what you block

```yaml
priority: 100
programs:
  mode: enforcing
  default: allow
```

Only programs with a `run: block` rule are blocked.

### Servers that reach only what they need

```yaml
priority: 10
tags: [server-locked]
network:
  mode: enforcing
  inbound: allow
  outbound: block
```

Inbound traffic is left to the machine's own firewall. Outbound, the machines need a rule for [DNS](rules.md#dns-to-your-own-resolvers), one for each destination, and on a cloud machine the [metadata rules](network.md#cloud-vm-metadata-service).

!!! warning "Blocking inbound traffic can lock you out"
    `inbound: block` stops new SSH, RDP and WinRM sessions, monitoring, and a cloud's health checks, unless a rule allows them. The sensor's own traffic always passes, so you can still fix the policy or set its mode to `off`.

### Staged rollout by tag

Three policies take a machine from reporting to blocking. These are the same rules and the same `default`, so each step shows what the next one does.

```yaml
hives:
  endpoint_control_policy:
    windows-1-enforce:
      data:
        priority: 10
        platforms: [windows]
        tags: [ec-enforce]
        programs: {mode: enforcing, default: block}
      usr_mtd: {enabled: true}
    windows-2-rehearse:
      data:
        priority: 20
        platforms: [windows]
        tags: [ec-rehearse]
        programs: {mode: rehearsal, default: block}
      usr_mtd: {enabled: true}
    windows-3-audit:
      data:
        priority: 100
        platforms: [windows]
        programs: {mode: audit, default: block}
      usr_mtd: {enabled: true}
```

A machine without a tag reports. Add `ec-rehearse`, then `ec-enforce`, to move it on. With both tags it enforces, because priority 10 is checked first. The names are only labels.

## Reserved names

The console uses two policy names for temporary states of single machines: `lockdown` and `install-mode`. Both are ordinary policies. Don't use the names for anything else. See [Lockdown and install mode](lockdown.md).

## See also

- [Rules](rules.md)
- [How a decision is made](decisions.md)
- [When a policy stops](stopping.md)
- [Sensor tags](../../../../2-sensors-deployment/sensor-tags.md)
