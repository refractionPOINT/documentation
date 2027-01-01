# When a policy stops

When no enabled policy covers an area on a machine any more, Endpoint Control turns that area off there. Nothing is blocked or reported until a policy covers it again.

That happens when:

- you delete or disable the policy, or its metadata `expiry` passes;
- the policy's `platforms`, `tags` or `exclude_tags` no longer fit the machine;
- somebody changes the machine's tags;
- you remove an area from the policy.

If another policy covers the area, the machine gets that one instead. The two areas are separate, so a machine can lose its program rules and keep its network rules.

An online machine changes at its next sync, usually within 5 minutes. **An offline machine keeps its policy, and keeps blocking, until it comes back.** The only exception is a network policy with a [maximum age](policies.md#maximum-age).

## See how many machines it touches

`limacharlie endpoint-control policy delete` counts first, and deletes nothing without `--confirm`. Use it to see the number:

```bash
limacharlie endpoint-control policy delete --key workstations
```

*Lose protection* counts the machines that no other policy covers in that area. *Get another policy* counts those that change to another one.

The same count comes with `policy disable`, and with a `policy set` that changes which machines or areas the policy is for. It doesn't come with a change of `mode`, with tag changes, or with `limacharlie hive`, `limacharlie sync` and Git Sync.

!!! warning "A tag is enough"
    Whoever can change a machine's tags can take it out of a policy. To hear about it, use the event below.

## Stop blocking without losing the policy

| You want to | Do this |
| --- | --- |
| Stop blocking, and keep seeing what would be blocked | Set `mode: audit`. |
| Turn an area off on the machines of this policy | Set `mode: 'off'`. The policy still covers them, so no other policy takes over. |
| Turn an area off everywhere, at once | Save one more policy with the lowest `priority`, no `platforms` and no tags, and that area with `mode: 'off'`. See below. |
| Take one machine out | Remove its tag, or give it a tag that the policy excludes. |

This policy turns the network area off on every machine, and leaves programs alone:

```yaml
priority: -2147483648
network:
  mode: 'off'
  inbound: allow
  outbound: allow
```

`inbound` and `outbound` are required, and mean nothing while the mode is `off`. Delete this policy when you are done, and your other policies count again.

The quotes around `off` matter: many YAML tools read a bare `off` as `false`, and the record is refused.

## Know when a machine was turned off

Each time a sensor is turned off in an area because nothing covers it, the extension sends an `endpoint_control_stand_down` event. It is in the timeline of the extension's own sensor, `ext-app-control`, and not in that of the machine.

| Field | Meaning |
| --- | --- |
| `sid` | The sensor that was turned off. |
| `area` | `programs` or `network`. |
| `previous_generation` | The version of the policy that it had. |
| `cause` | Why, in a sentence. |

To get a detection for each one:

```yaml
detect:
  event: endpoint_control_stand_down
  op: exists
  path: event/sid
respond:
  - action: report
    name: endpoint-control-turned-off
```

A machine that gets a policy with `mode: 'off'` gives no such event, because a policy still covers it.

The extension sends these events through a cloud adapter and an installation key that it makes for itself. If your sensor list has no `ext-app-control` sensor, the subscription may be older than the permissions this needs. Machines are still turned off, but you get no events. Give the extension a new key with its current permissions:

```bash
limacharlie extension rekey --name ext-app-control
```

You need the `billing.ctrl` and `user.ctrl` [permissions](../../../../8-reference/permissions.md). The extension makes its adapter within about a day.

## When a machine is not turned off

Endpoint Control only turns a machine off when your records prove that no policy covers it. Sensors keep the policy they have when:

- **The records can't be read**, for example because of an outage.
- **A policy or rule in that area is invalid, or can't be read** by the extension. An organization error names it.
- **A Lookup can't be read.**

A bad record also stops updates. A bad rule holds back the policies it names, or all of them if it names none. A bad policy holds back its areas for the whole organization, because nobody can tell which machines it is for. Sensors keep what they have until you fix or disable the record. So look at the organization errors when a change doesn't arrive:

```bash
limacharlie org errors
```

## Before you unsubscribe

**Unsubscribing doesn't turn machines off.** Nobody is left to tell them, so they keep the policy they have and go on blocking.

1. Delete or disable your policies, or set their modes to `off`.
2. Wait until the machines have synced. [Check](check.md#what-the-sensor-runs) that they report mode `0`. A machine that is offline keeps its policy.
3. Unsubscribe.

## See also

- [Policies](policies.md)
- [Lockdown and install mode](lockdown.md)
- [Checking a machine](check.md)
