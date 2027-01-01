# Moving from App Control and Network Control

Endpoint Control replaces four record types with two:

| Old | New |
| --- | --- |
| `app_control_policy`, `network_control_policy` | `endpoint_control_policy` |
| `app_control_rule`, `network_control_rule` | `endpoint_control_rule` |

Sensors get their policies from the new records only. The extension, its price, the permissions, the sensor events, the alerts and their names stay the same. Your sensors need no update.

If an organization has enabled old records and no new policy, its sensors keep the policy they have. They get no changes until you convert the records.

!!! warning "Convert before you save a first new policy"
    The first `endpoint_control_policy` record ends that, even a disabled one. From then on only the new records count, and every machine that they don't cover is [turned off](stopping.md) at its next sync. That includes a small test policy for a few machines, and the `lockdown` and `install-mode` policies. So convert all the old records first, with the steps below, and add new policies afterwards.

## Convert an organization

**1. Do a dry run.** It reads your old records and writes nothing:

```bash
limacharlie extension request --name ext-app-control --action convert \
  --data '{"write": false}' --impersonate --output yaml
```

**2. Read the answer.**

| Field | Meaning |
| --- | --- |
| `records`, `yaml` | The new records. `yaml` is ready to put in Git. |
| `programs_identical` | Whether sensors get exactly the same program policies as before. |
| `network_compared` | How many connections were tried against the old and the new records. |
| `differences` | Where the result isn't the same. `needs_a_person` means that you must decide. `accepted` is for your information. |
| `renamed` | Records that got another name, because an old app record and an old network record had the same one. |
| `standing_down` | The machines that still have a policy which no record covers any more. They will be [turned off](stopping.md). |

**3. Solve what needs a person.** Change the old record so that the difference goes away, and do the dry run again. Or correct the `yaml` and save all of its records yourself, instead of step 4. Save the rules first, and then the policies right after each other, because a machine that syncs while its policy is still missing is turned off.

**4. Write the records:**

```bash
limacharlie extension request --name ext-app-control --action convert \
  --data '{"write": true}' --impersonate --output yaml
```

It writes nothing while something needs a person, or when a new record with the same name and other content exists. Your old records aren't changed or deleted. You can run it again safely.

The dry run needs `app_control.get`, and writing needs `app_control.set`. Both need `ext.request`.

**5. Change your files and scripts.** See [below](#files-and-scripts).

## Policies

| Old field | New field |
| --- | --- |
| `priority`, `tags` | The same |
| `platforms` | The same, but **empty now means all three platforms**. An old app policy without platforms was for Windows and macOS. Write `platforms: [windows, macos]` to keep that. |
| `show_tray_icon` | The same |
| App policy: `mode` | `programs.mode`. `permissive` is now `audit`, `permissive_sync` is `rehearsal`. |
| App policy: `stance` | `programs.default`. `allowlist` is now `block`, `blocklist` is `allow`. |
| App policy: `trust_os_vendor`, `on_enable`, `notify_users` | The same, in `programs` |
| Network policy: `mode` | `network.mode`. `permissive` and `permissive_sync` are both `audit`. |
| Network policy: `default_inbound`, `default_outbound` | `network.inbound`, `network.outbound`. `deny` is now `block`, `monitor` is `report`. |
| Network policy: `notify_users`, `max_age_sec` | The same, in `network` |

An app policy and a network policy for the same machines can become one policy. They don't have to.

## Program rules

| Old field | New field |
| --- | --- |
| `action: allow` | `run: allow` |
| `action: deny` | `run: block` |
| `action: installer` | `trusted_installer: true` |
| `kind` and `value` | One entry in `apps`, such as `path: /usr/bin/curl` |
| `policies` | The same |

An old rule had one app. A new one can have many, so a list of rules for one product can become one rule.

## Network rules

| Old field | New field |
| --- | --- |
| `action` | Which list the entry is in: `allow`, `block` or `report` |
| `direction`, `protocols`, `ports` | The same, in the entry. `direction` may be left out for `outbound`. |
| `remote_nets`, `remote_domains` | `remote`, for addresses, ranges, domains and Lookups together |
| `apps` | `apps`, in the new form, with `include_children: false`. Without apps: `apps: any`. |
| `users`, `schedule` | The same |
| `not_before`, `not_after` | `active_from`, `active_until` |
| `order` | **Gone** |

Names, comments, tags, expiry and the enabled state stay as they are.

### Rules have no order any more

Before, the first rule that matched decided. Now a block always wins, and the order of records means nothing. That only matters where an allow came before a block for the same connection. There are two ways to say it now.

**"This app may go to these places and nowhere else"** is a rule with `default: block`:

```yaml
apps:
  - path: /opt/backup/agent
include_children: false
network:
  default: block
  allow: [backup.example.com]
```

**"Nobody may go there, except this"** is a block with an exception:

```yaml
apps: any
network:
  block:
    - direction: inbound
      protocols: [tcp]
      ports: [22]
      except:
        remote: [192.0.2.0/24]
```

A general block at the end of the list isn't needed. Set the policy's `outbound` or `inbound` to `block`, and use `allow` rules.

A `monitor` rule behind an allow was never reached. As a `report` it is, so you may see reports that you didn't see before.

## Files and scripts

| Where | What to change |
| --- | --- |
| Git Sync repositories and `limacharlie sync` files | Put the new records in, with the `yaml` from the dry run, and take the old ones out. Turn on the [two new hives](as-code.md). |
| Scripts with `limacharlie app-control` or `limacharlie network-control` | Use `limacharlie endpoint-control`. `limacharlie app-control observations`, `readiness`, `signers` and `status` are there under the same names. |
| Scripts that write records through the API | Write to the new hives, in the new form. |
| Policies that only exist to turn machines off | No longer needed. Deleting a policy [now turns machines off](stopping.md). Before, they kept the last policy they had. |
| D&R rules that compare a rule id | Allow for [`~2`, `~3`](rules.md#names-and-ids) and so on at the end. |

!!! warning "Deleting a policy now does something"
    If a script deletes or disables policies, or changes tags, and relied on machines keeping their last policy, change it first.

## Old words in events

Sensors still use the old words in events and in their status: `deny` for a block, `monitor` for a report, `allowlist` and `blocklist` for what a policy does by default, and `permissive` and `permissive_sync` for `audit` and `rehearsal`. Your D&R rules on these events keep working.

## See also

- [Policies](policies.md)
- [Rules](rules.md)
- [Policies and rules as code](as-code.md)
