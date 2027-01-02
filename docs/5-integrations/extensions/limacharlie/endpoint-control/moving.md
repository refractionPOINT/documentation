# Moving from App Control and Network Control

Endpoint Control replaces four record types with two:

| Old | New |
| --- | --- |
| `app_control_policy`, `network_control_policy` | `endpoint_control_policy` |
| `app_control_rule`, `network_control_rule` | `endpoint_control_rule` |

Sensors get their policies from the new records only. The extension, its price, the permissions, the sensor events, the alerts and their names stay the same. Your sensors need no update.

**We converted your records for you.** Before a region started to read the new records, every organization there with enabled App Control or Network Control records got new ones, and we compared what both do. Where the result couldn't be the same by itself, the new records were settled by hand first. No organization was switched with a part missing, so its machines stayed covered. The old records are still there, unchanged, but they have no effect any more, and they are read-only. Change the new ones from now on. Saving or deleting an old one is refused with `HIVE_REPLACED`, which names the new type.

## What you need to do

- **Every organization that had old records:** look at [what changed in yours](#see-what-changed). Some records got another name, and a few things are reported that weren't before. D&R rules and scripts that name a policy or a rule may need the new name.
- **Records in Git or in a file:** put the new records there, and take the four old types out as a whole, with their headings. Old records that stay in the file as they were do no harm, but a sync that would change one, or delete one with `--force`, is refused and fails. You can get the new ones as YAML with `limacharlie sync pull`, as in [Policies and rules as code](as-code.md#with-limacharlie-sync).
- **Scripts:** see [Files and scripts](#files-and-scripts).

### See what changed

Ask for the conversion again. It writes nothing, and shows your old records in the new form with a comparison:

```bash
limacharlie extension request --name ext-app-control --action convert \
  --data '{"write": false}' --impersonate --output yaml
```

It needs `app_control.get` and `ext.request`. Read `renamed` and `differences`. The answer has:

| Field | Meaning |
| --- | --- |
| `records`, `yaml` | The new records. `yaml` is ready to put in Git. |
| `programs_identical` | Whether sensors get exactly the same program policies as before. |
| `network_compared` | How many connections were tried against the old and the new records. |
| `differences` | Where the result isn't the same. `needs_a_person` means that you must decide. `accepted` is for your information. |
| `renamed` | Records that got another name, because an old app record and an old network record had the same one. |
| `standing_down` | How many machines have a policy now that no converted record covers. |
| `converted` | `true` when the organization has all of these records, with the same content, and nothing needs a person. It is `false` when records were settled by hand, and also after you change the new ones. |

With `"write": true` it also saves the new records that are missing, which needs `app_control.set`. It saves nothing while something needs a person, or when a new record with the same name and other content exists. It never changes an old record.

### Records that you keep elsewhere

We couldn't see old records that no organization had, such as a template that you didn't use yet. Old types can't be saved any more, so write those in the new form, with the tables below.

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
| Git Sync repositories and `limacharlie sync` files | Put the new records in, and take the four old types out as a whole. Turn on the [two new hives](as-code.md), and turn off the old ones. |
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
