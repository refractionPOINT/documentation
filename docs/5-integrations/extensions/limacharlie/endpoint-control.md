# Endpoint Control

Endpoint Control decides which programs may run on your Windows, macOS and Linux machines, and what the network allows. The LimaCharlie sensor enforces both, on the machine itself.

You write two kinds of records:

- A **policy** says which machines it is for, whether it blocks or only reports, and what happens when no rule decides.
- A **rule** says what one app, or any app, may do.

Endpoint Control replaces the App Control and Network Control products and their four record types. If you have records of those types, see [Moving from App Control and Network Control](endpoint-control/moving.md).

## Where to find what

| You want to | Read |
| --- | --- |
| Say which machines are covered, and how strictly | [Policies](endpoint-control/policies.md) |
| Allow or block an app, an address or a domain | [Rules](endpoint-control/rules.md) |
| Understand why something was blocked | [How a decision is made](endpoint-control/decisions.md) |
| Know what happens to one program on one machine | [Checking a machine](endpoint-control/check.md) |
| Control programs: updaters, running programs, large files | [Programs](endpoint-control/programs.md) |
| Control connections: cloud machines, domains, status | [Network](endpoint-control/network.md) |
| Prepare a Linux machine | [Linux](endpoint-control/linux.md) |
| Contain a machine, or install software on it | [Lockdown and install mode](endpoint-control/lockdown.md) |
| Delete a policy or undo one | [When a policy stops](endpoint-control/stopping.md) |
| See what sensors reported, and allow it | [Observations](endpoint-control/observations.md) |
| Get a detection when something is blocked | [Alerts](endpoint-control/alerts.md) |
| Keep policies and rules in Git | [Policies and rules as code](endpoint-control/as-code.md) |
| Give an auditor evidence | [Compliance evidence](endpoint-control/compliance-evidence.md) |

## Requirements

| For | You need |
| --- | --- |
| Everything | The `ext-app-control` extension, subscribed in the organization. |
| Programs on Windows and macOS | Endpoint agent **5.4.0** or later. |
| Programs on Linux | Endpoint agent **5.4.4** or later, and a [suitable kernel](endpoint-control/linux.md#requirements). |
| Network | Endpoint agent **5.6.0** or later. Windows also needs kernel driver **5.6.0** or later. See [Platform support](endpoint-control/network.md#platform-support). |
| Seeing what is blocked | The [Exfil extension](exfil.md), subscribed and with its configuration enabled. See [Collect the events](#collect-the-events). |

A sensor that is too old for an area ignores that area. [Upgrade](../../../2-sensors-deployment/endpoint-agent/versioning-upgrades.md) sensors before you rely on a policy.

## Turn it on

Open the `ext-app-control` extension in the Add-Ons marketplace, choose the organization and select **Subscribe**. Or use the CLI:

```bash
limacharlie extension subscribe --name ext-app-control
```

Nothing changes on a machine until a policy matches it.

Endpoint Control costs [[price:app_control]] per endpoint per month, billed on the organization's sensor quota once subscribed. That is the standard list price. The [Pricing API](../../../7-administration/billing/pricing-api.md) returns the price that applies to you, as the `app_control` product.

The extension installs a few managed D&R rules: `ext-app-control-sync`, which delivers policies each time a sensor syncs, and rules whose names start with `ext-app-control-observe`, which feed [Observations](endpoint-control/observations.md). Leave them in place. The extension puts them back when they change, and removes them when you unsubscribe.

### Collect the events

Policies are enforced without any events. But without them you don't see what is blocked, or what would be.

- **Programs.** The extension keeps its own rule, `ext-app-control-events`, in the Exfil configuration. You only need to subscribe to [Exfil](exfil.md) and keep its configuration enabled. Don't edit or delete that rule. `limacharlie endpoint-control status` says whether these events are collected, and what is missing.
- **Network.** The three `NETWORK_CONTROL_*` events are in Exfil's default lists. An organization that subscribed to Exfil before they were added must [add them](endpoint-control/network.md#collect-the-events).

## Your first policy

!!! warning "Do you have App Control or Network Control records?"
    [Convert them](endpoint-control/moving.md#convert-an-organization) before you save any new policy. With the first new policy, the old records stop counting, and every machine that no new policy covers is turned off at its next sync.

This policy blocks nothing. It reports every program that isn't part of the operating system and that no rule allows, on machines tagged `ec-pilot`. Save it as `workstations.yaml`:

```yaml
priority: 100
tags: [ec-pilot]
programs:
  mode: audit
  default: block
```

```bash
limacharlie endpoint-control policy set --key workstations --input-file workstations.yaml --enabled
```

Put the tag on a few machines. An online sensor gets the policy at its next sync, usually within 5 minutes. Then read [Observations](endpoint-control/observations.md), or list what was reported:

```bash
limacharlie endpoint-control observations list --policy workstations --sort-by hosts
```

Allow what belongs there. This rule allows everything that one company signed. Save it as `example-corp.yaml`:

```yaml
apps:
  - signer: 'C=US, S=California, L=San Francisco, O=Example Corp, CN=Example Corp'
run: allow
```

```bash
limacharlie endpoint-control rule set --key example-corp --input-file example-corp.yaml --enabled
```

## Roll out in steps

Start where nothing can be blocked, and go on when the reports are quiet. A policy can name a tag, so a machine moves to the next step when you change its tags. [Staged rollout by tag](endpoint-control/policies.md#staged-rollout-by-tag) has the records.

1. **Audit.** Write the policy with the settings you want in the end, and `mode: audit`. Add the rules you already know you need.
2. **Fix the rules.** Read what would be blocked, and add a rule for each thing that belongs there. For programs, prefer a `signer`, which survives updates. For a one-off case, use a [temporary rule](endpoint-control/rules.md#a-temporary-rule).
3. **Rehearse (programs only).** Give a pilot group a policy with `mode: rehearsal`. The sensor does all the work of blocking, then lets the program run. For the network, `outbound: report` in an enforcing policy does a similar job. See [Try a default before you enforce it](endpoint-control/network.md#try-a-default-before-you-enforce-it).
4. **Enforce on the pilot group.** Add a policy with a lower `priority` number, a tag and `mode: enforcing`.
5. **Widen.** Tag more machines. Keep a broad `audit` policy with the highest `priority` number, so that the other machines keep reporting.

To step back, set the `mode` to `audit` or `off`, or remove the tag. See [When a policy stops](endpoint-control/stopping.md).

!!! warning "Blocking all outbound traffic also blocks DNS"
    An enforcing policy with `outbound: block` stops every connection that no rule allows. That includes DNS and, on a cloud machine, the [metadata service](endpoint-control/network.md#cloud-vm-metadata-service), which some machines need to accept logins. Allow both first. Nobody adds these rules for you.

## In the console

Policies, rules, observations and the state of your fleet are under **Sensors > Endpoint Control**. A sensor's **Overview** shows the policies that match it.

Some of these pages also do things that have no command of their own, such as starting [install mode](endpoint-control/lockdown.md#install-mode) or [blocking a file](endpoint-control/programs.md#block-a-file-by-its-hash) from an event. They write ordinary policies, rules and tags, which you can read and change like any other.

## From the CLI

| Command | What it does |
| --- | --- |
| `limacharlie endpoint-control policy` | `list`, `get`, `set`, `delete`, `enable`, `disable` and `tag` for policies. |
| `limacharlie endpoint-control rule` | The same for rules. |
| `limacharlie endpoint-control check` | What happens to a program or a connection on a machine, and why. |
| `limacharlie endpoint-control observations`, `readiness`, `signers` | What sensors reported, what enforcing would block, and the signers seen. |
| `limacharlie endpoint-control status` | Whether the program events are collected. |

Add `--ai-help` to a command for its full reference. The commands replace `limacharlie app-control` and `limacharlie network-control`.

Policies and rules are also [Config Hive](../../../7-administration/config-hive/index.md) records, in the hives `endpoint_control_policy` and `endpoint_control_rule`. The generic `limacharlie hive` commands work on them.

## Permissions

| Permission | What it lets you do |
| --- | --- |
| `app_control.get` | Read policies and rules. With `ext.request`: check a machine, count the machines that a change touches, and read Observations. |
| `app_control.set` | Create, change and delete policies and rules. With `ext.request`: triage and allow observations. |
| `lookup.get` or `lookup.get.<name>` | Save a rule that names that Lookup. |
| `sensor.tag` | Put a machine in or out of a policy by changing its tags. |

The Owner, Administrator and Operator roles have `app_control.get`, `app_control.set` and `ext.request`. Viewer has `app_control.get` but not `ext.request`, so it reads policies and rules, and not Observations.

!!! note "Tags decide who is protected"
    Anyone with `sensor.tag` can move a machine into a policy or out of one, lockdown included. So can a D&R rule that adds or removes tags. Give out both with that in mind.

For a sensor with an `acl:` tag, add the extension's key (`_ext-app-control-<uuid>`) to that scope. Until then the sensor gets no policy and no policy change. See [Resource ACLs: Extensions](../../../7-administration/access/resource-acls.md#extensions).

## Limits

| Limit | Value |
| --- | --- |
| Policy name | 128 bytes |
| Rule name | 64 bytes, or 58 for a rule that a sensor [receives in parts](endpoint-control/rules.md#names-and-ids) |
| Record size | 64 KiB for a policy, 256 KiB for a rule |
| Program rules in one policy | 10,000. Each app in a rule counts. |
| Network rules in one policy | 1,024. See [how they are counted](endpoint-control/network.md#limits). |
| Lookups named by the rules of an organization | 64 |

The first two and the record size are checked when you save. The others depend on all your records together, so they are checked when a policy is built for sensors. A policy that goes over one isn't delivered, its sensors keep the policy they have, and an organization error says which limit it is. Look at the organization errors after a large change.

## See also

- [Permissions](../../../8-reference/permissions.md#endpoint-control)
- [EDR events](../../../8-reference/edr-events.md#app_control_denied)
- [Sensor tags](../../../2-sensors-deployment/sensor-tags.md)
- [Lookups](../../../7-administration/config-hive/lookups.md)
