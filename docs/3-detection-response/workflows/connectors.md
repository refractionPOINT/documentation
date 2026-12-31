---
description: Discover the exact versioned provider operations supported by a Workflows region and package.
---

# Operation catalog

In **Workflows**, open **All workflows**, select **More actions** and then
**Operation catalog**. Search for an
operation and check its inputs, outputs, approval requirement and receipt
support before adding it to a project.

`limacharlie workflow catalog` prints the same list, with the limits of your
region. Without an account, or with `--offline`, it prints the catalog that
ships with the CLI. `limacharlie workflow schema cases.create@2` shows one
operation offline: its inputs and outputs, the permissions of the API key,
the extension that the policy must grant, its limits, refusals and failures.
Without `@2` it shows the newest version. See [Actions and connectors](actions.md) for how to declare and grant
an operation.

## Native operations

| Operation | Kind | Purpose |
| --- | --- | --- |
| `sensor.get@2` | Read | [Read a sensor](actions.md#sensors): hostname, platform, online state, tags, isolation and when it last connected |
| `sensor.list@2` | Read | List one page of up to 100 sensors that a selector matches |
| `sensor.count@1` | Read | Count the sensors a selector matches, up to `at_most` |
| `sensor.isolate@1` | Write, needs approval | [Isolate a sensor](actions.md#isolate-and-tag-a-sensor) from the network |
| `sensor.rejoin@1` | Write | Return an isolated sensor to the network |
| `sensor.tag@1` | Write, needs approval for `acl:` and `lc:` tags | Add or remove tags on a sensor |
| `detection.get@1` | Read | [Read a detection](actions.md#detections-events-and-searches) by its ID, with the event that the rule matched |
| `event.around@2` | Read | [Read the sensor's events closest to a detection](actions.md#detections-events-and-searches), and how far they reach |
| `search.query@2` | Read | Read a search over a time window page by page, only when it is free |
| `ioc.prevalence@1` | Read | Count the hosts that saw an indicator, in four time windows |
| `ip.locate@1` | Read | [Tell where IP addresses are](actions.md#where-ip-addresses-are) and whose network they belong to, for up to 1,000 addresses in one read |
| `lookup.get@1` | Read | Read one entry of a lookup |
| `entity.resolve@1` | Read | Look up a hostname or sensor ID in the organization's current Cloud Security index through `lc@1` |
| `mail.message@2` | Read | Get a message identity, verdict, mailbox and update time from Email Security, and `found: false` for a message the organization does not have, or has no longer |
| `mail.message@3` | Read | The same as `mail.message@2`, with the sender and the subject as the message claims them |
| `mail.copies@1` | Read | [List up to 200 copies](actions.md#quarantine-every-copy-of-an-email) of one email in the organization's mailboxes |
| `mail.quarantine_copies@2` | Write, needs approval | [Quarantine exactly the listed copies](actions.md#quarantine-every-copy-of-an-email) of one email, unless the message whose verdict was read [changed meanwhile](actions.md#when-what-was-approved-changed) |
| `mail.copies_action@1` | Read | Read what a quarantine of copies did with each copy |
| `mail.quarantine@2` | Write, needs approval | [Quarantine an email](actions.md#review-an-email-and-check-quarantine) under the organization's policy. A refusal says why, and nothing was moved. |
| `mail.action@1` | Read | Check the action audit and evidence of provider placement |
| `quota.sensor_plan@1` | Read | Check weighted usage and whether a sensor quota increase fits your limits |
| `quota.sensor_raise@1` | Write, needs approval | [Request an approved sensor quota increase](actions.md#request-a-sensor-quota-increase) through `lc@1` |
| `adapter.list@1` | Read | List one page of cloud adapters and whether each is enabled |
| `adapter.get@1` | Read | Read whether one cloud adapter is enabled, and the version of its record |
| `adapter.disable@3` | Write | Turn off a named cloud adapter, only if nobody [changed the adapter](actions.md#when-what-was-approved-changed) since the workflow read its version |
| `adapter.enable@3` | Write | Turn on a named cloud adapter, only if nobody [changed the adapter](actions.md#when-what-was-approved-changed) since the workflow read its version |
| `adapter.restart@1` | Write | [Restart a cloud adapter](actions.md#restart-an-adapter) without turning it off |
| `okta.user@1` | Read | Check an account by immutable user ID through a shared directory connection |
| `okta.suspend@1` | Write, needs approval | [Request an account suspension](actions.md#review-an-account-suspension) after approval |
| `jira.inspect@1` | Read | Compare one status or public comment on a linked case and Jira issue |
| `jira.sync@1` | Write, needs approval | [Apply an approved change](actions.md#sync-a-linked-case-and-jira-issue) in the selected direction |
| `cases.create@2` | Write | Create a case once per business key, with what the workflow knows of the detection |
| `cases.receipt@2` | Read | Look up a case created earlier with a business key, with `found: false` for a key without a receipt |
| `cases.list@1` | Read | List one page of the cases created in a time range |
| `cases.find_by_entity@1` | Read | List up to 100 cases that hold an entity, such as an IP, a hash or a user |
| `cases.get@1` | Read | [Read a case](actions.md#cases): status, severity, assignees, tags and the case it was merged into |
| `cases.notes@1` | Read | Read one page of a case's notes, newest first |
| `cases.update@2` | Write | [Change a case](actions.md#cases), only if nobody changed it since the workflow read it |
| `cases.note@2` | Write, needs approval when public | Add a note to a case once per business key. A merged case is refused with `case_merged`, which names the case that is left. |
| `cases.note_receipt@2` | Read | Look up a note added earlier with a business key, with `found: false` for a key without a receipt |
| `cases.link@1` | Write | Link a detection to a case |
| `cases.add_entity@1` | Write | [Add an entity to a case](actions.md#cases) |
| `cases.merge@2` | Write, needs approval | Merge up to 20 cases into one, only if none of the cases [changed](actions.md#when-what-was-approved-changed) since the workflow read them. It cannot be undone. |
| `notify.person@1` | Write | [Send a notice](actions.md#notify-a-person) with a link to the run to a Feedback channel, through `feedback@1` |
| `notify.person@2` | Write | [Send the workflow's own text](actions.md#notify-a-person), marked as written by it, with a link to the run |
| `notify.fleet@1` | Write | Send a notice that a workflow needs attention, with a link to the page of all organizations |
| `ai.ask@1` | Read | [Ask an AI agent](requests.md#ask-an-ai-agent) of the organization one question, with `w.ask` |
| `http.get@1` | Read | [Read from an outside HTTPS service](http.md) with a shared connection's credential |
| `http.query@1` | Read | [Send a search or another read by `POST`](http.md#reads-sent-by-post) that the connection lists as an entry |
| `http.send@1` | Write | [Send to an outside HTTPS service](http.md): `POST`, `PUT`, `PATCH` or `DELETE` |

These are all the operations there are today. A credential for another service
does not add one: reach other services with `http.get@1`, `http.query@1` and
`http.send@1`. The
[operation reference](operation-reference.md) lists the arguments, results,
limits, permissions and refusals of each one.

An operation keeps its version. A change of what an operation does comes as
a new version next to the old one, and a project picks one of them.

## Resolve a host

Use `entity.resolve@1` with Cloud Security enabled and an identity that has
`cloudsec.get`. Pass one identifier, such as `{"type":"hostname","value":"desk-42"}`.
For `sensor_id`, use the sensor's lowercase UUID.

Include `index_ready`, `match_count`, `possible_count`, `entity_id` and
`observed_at_ms` in your read projection. You get an entity ID only when
the index is ready and exactly one strong match exists. Possible matches
never supply an ID. If a later observation has an empty ID, your workflow
can keep the last known identity and record the new observation separately.

Use `confidence` (`direct`, `corroborated` or `none`) and `approximate` to
decide whether to act. `stale_source_count` covers all contributing sources,
including those for possible matches. A failed lookup means the evidence
is unavailable. A successful lookup with zero matches means the index
returned no strong candidate.

The lookup uses current data, even for older events. Keep the event time
and whether it came from a backfill in your workflow input. If you count
backfills separately, use the event time for those counts and store the
prior identity in your own workflow state. Replaying a
captured read preserves its original lookup time in `observed_at_ms`.

## Read a catalog entry

Each entry in the catalog has:

- the adapter it uses, such as `lc@1`, and its input and output schemas,
- whether it reads or writes, and whether a write needs an approval,
- `receipt`: whether a write can be looked up after a lost reply, and with
  which operation,
- `permissions`: what the identity needs,
- `limits`, for some operations: sizes that the operation keeps to, such as
  the bytes of each field in an answer of `ip.locate@1`; see
  [Where IP addresses are](actions.md#where-ip-addresses-are),
- `refusals`: the reasons the destination may give when it refuses the read
  or the write. See [When a destination refuses](actions.md#when-a-destination-refuses).

`lc@1`, `cases@1` and `feedback@1` use the policy's `identity`. `okta@1` and
`jira@1` use a [shared connection](actions.md#connections). `jira@1` needs the
policy's `identity` as well: without it, the policy is refused with
`REFERENCE_INVALID` on `identity`.

## Use another service

An activity has no network access, and a policy cannot add an operation.
To reach another HTTPS service, use [`http.get@1`, `http.query@1` and
`http.send@1`](http.md) with a connection the policy grants. You can also involve another system
without calling it:

- **It starts the workflow.** Send a [signed webhook](triggers.md#signed-webhooks)
  or call the API.
- **It answers the workflow.** Wait with `w.signal` and let the other system
  [send the signal](operations.md#send-a-signal) with an API key, or
  [answer by its own reference](requests.md#answer-from-another-system).
- **It acts on the result.** Write the result to a [table](data.md#shared-tables)
  and read it with the API, or create a case with `cases.create@2`.
