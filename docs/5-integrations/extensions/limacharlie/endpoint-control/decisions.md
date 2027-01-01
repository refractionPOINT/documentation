# How a decision is made

Use this page to work out why something was blocked, or what a new rule will change. To ask about one program or connection, use [`endpoint-control check`](check.md).

Programs and network are decided separately. Each time, two questions come first:

1. **Which policy?** The first enabled policy, by `priority` and then by name, that matches the machine and has the area. If there is none, nothing is blocked or reported. See [Which policy a machine gets](policies.md#which-policy-a-machine-gets).
2. **Which rules?** The rules that are enabled and not expired, that name this policy or no policy, and whose `exclude_tags` the machine doesn't have.

Rules have no order. It makes no difference which one was written first.

## Programs

When a program starts, the sensor stops at the first line that fits:

1. A rule with `run: block` matches: **blocked**.
2. A rule with `run: allow` matches: allowed.
3. The program belongs to the operating system, and the policy has `trust_os_vendor: true`: allowed.
4. A [trusted installer](rules.md#trusted-installers) started it or wrote it: allowed.
5. The policy's `default`: `allow` or `block`.

On Windows and macOS the sensor's own programs always run. A block that matches one of them has no effect.

## Network

A few things are never judged, such as loopback and the sensor's own traffic. See [Traffic that is always allowed](network.md#traffic-that-is-always-allowed). For every other new connection, the sensor stops at the first line that fits:

1. Any `block` entry matches, in any rule that is for this app or for `any` app: **blocked**.
2. The connection is outbound, and a rule that **names** this app has a `default`:
    - an `allow` entry matches, in any rule that names this app: allowed;
    - otherwise that `default` decides. If one rule says `block` and another `allow`, it is blocked.
3. Any other `allow` entry matches: allowed.
4. The policy's `inbound` or `outbound` decides: `allow`, `block`, or `report`, which allows and reports.

`report` entries are not in this list, because they never decide. A connection that matches one is reported and goes on to the line that decides it. Each connection gives at most one event. If an enforcing policy blocks it, that is the block. In `audit`, it is the report.

Two results that people don't expect:

- **An app with `default: block` can't use the rules for `any` app.** Take a rule that allows DNS for any app, and an app whose own rule has `default: block`. The app gets no DNS, because line 2 decides before line 3. Put what the app needs in its own `allow` list.
- **`default` is about outbound traffic only.** What connects *to* the app is settled by `block` entries, `allow` entries and the policy's `inbound`.

`users`, `schedule` and the active times count as part of matching. Outside them, the rule's entries and its `default` don't exist.

## An example

One policy, and three rules that name no policy:

```yaml
hives:
  endpoint_control_policy:
    workstations:
      data:
        priority: 100
        tags: [workstations]
        programs: {mode: enforcing, default: block}
        network: {mode: enforcing, inbound: allow, outbound: allow}
      usr_mtd: {enabled: true}
  endpoint_control_rule:
    example-agent:
      data:
        apps: [{path: 'C:\Program Files\Example\agent.exe'}]
        run: allow
        include_children: false
        network:
          default: block
          allow: [10.0.0.0/8, '*.example.com']
      usr_mtd: {enabled: true}
    no-legacy-range:
      data:
        apps: any
        network:
          block:
            - remote: [10.9.0.0/16]
              except: {remote: [10.9.1.1]}
      usr_mtd: {enabled: true}
    watch-smb:
      data:
        apps: any
        network:
          report:
            - protocols: [tcp]
              ports: [445]
      usr_mtd: {enabled: true}
```

| What happens on a machine tagged `workstations` | Result | Why |
| --- | --- | --- |
| `agent.exe` starts | Runs | `example-agent` allows it. |
| An unsigned tool in a Downloads folder starts | Blocked | No rule fits, and the policy's `default` is `block`. |
| `agent.exe` connects to `10.1.2.3` | Passes | Its own `allow` list has the address. |
| `agent.exe` connects to `10.9.2.2` | Blocked | `no-legacy-range` blocks it. A block wins over the `allow` list. |
| `agent.exe` connects to `10.9.1.1` | Passes | The block excepts that address, and the app's list allows it. |
| `agent.exe` connects to `198.51.100.1` | Blocked | Its own `default` is `block`. |
| A browser connects to `198.51.100.1` | Passes | No rule fits, and the policy's `outbound` is `allow`. |
| A browser connects to `198.51.100.1` on port 445 | Passes, and is reported | `watch-smb` reports it, and the policy allows it. |

A program that `agent.exe` starts is a program of its own. It needs its own rule to run, and the network part of `example-agent` isn't for it.

## What the mode changes

The steps above are the same in every mode except `off`. Only the effect of "blocked" differs:

| Mode | A program or connection that the policy blocks |
| --- | --- |
| `audit` | Goes through, and is reported. |
| `rehearsal` | The same, after the sensor did all the work of blocking. Programs only. |
| `enforcing` | Is blocked, and reported. |

Sometimes a sensor in an enforcing policy can't block. See what fails open for [programs](programs.md#when-the-sensor-does-not-run) and for the [network](network.md#what-fails-open-and-what-fails-closed).

## Find the policy and rule behind an event

| Event field | Says |
| --- | --- |
| `APP_CONTROL_POLICY_LABEL`, `NETWORK_CONTROL_POLICY_LABEL` | The policy. |
| `APP_CONTROL_MATCHED_RULE_ID`, `NETWORK_CONTROL_MATCHED_RULE_ID` | The rule, with [`~2`, `~3`](rules.md#names-and-ids) and so on for its later parts. For the network, `default` means the policy's own default. |
| `APP_CONTROL_REASON`, `NETWORK_CONTROL_REASON` | The kind of decision, as a number. The [EDR events reference](../../../../8-reference/edr-events.md#app_control_denied) has the lists. |
| `APP_CONTROL_IS_ENFORCED`, `NETWORK_CONTROL_IS_ENFORCED` | `1` if it was really blocked, `0` if it was only reported. |

The events use older words in places. `deny` is a block, `monitor` is a report, and `allowlist` and `blocklist` stand for `default: block` and `default: allow`.
