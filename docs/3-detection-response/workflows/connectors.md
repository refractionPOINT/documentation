---
description: Discover the exact versioned provider operations supported by a Workflows region and package.
---

# Operation catalog

In **Workflows**, open **Library** and select **Catalog**. Search for an
operation and check its inputs, outputs, approval requirement and receipt
support before adding it to a project.

`limacharlie workflow catalog` prints the same list, with the limits of your
region. See [Actions and connectors](actions.md) for how to declare and grant
an operation.

## Native operations

| Operation | Kind | Purpose |
| --- | --- | --- |
| `sensor.get@1` | Read | Fetch the permitted sensor observation through `lc@1` |
| `entity.resolve@1` | Read | Look up a hostname or sensor ID in the organization's current Cloud Security index through `lc@1` |
| `mail.message@1` | Read | Get a message identity, verdict and update time from Email Security |
| `mail.quarantine@1` | Write, needs approval | [Request quarantine after approval](actions.md#review-an-email-and-check-quarantine) under the organization's policy |
| `mail.action@1` | Read | Check the action audit and evidence of provider placement |
| `quota.sensor_plan@1` | Read | Check weighted usage and whether a sensor quota increase fits your limits |
| `quota.sensor_raise@1` | Write, needs approval | [Request an approved sensor quota increase](actions.md#request-a-sensor-quota-increase) through `lc@1` |
| `adapter.disable@1` | Write | Turn off a named cloud adapter through `lc@1` |
| `adapter.enable@1` | Write | Turn on a named cloud adapter through `lc@1` |
| `okta.user@1` | Read | Check an account by immutable user ID through a shared directory connection |
| `okta.suspend@1` | Write, needs approval | [Request an account suspension](actions.md#review-an-account-suspension) after approval |
| `jira.inspect@1` | Read | Compare one status or public comment on a linked case and Jira issue |
| `jira.sync@1` | Write, needs approval | [Apply an approved change](actions.md#sync-a-linked-case-and-jira-issue) in the selected direction |
| `cases.create@1` | Write | Create a case once per business key |
| `cases.receipt@1` | Read | Look up a case created earlier with a business key, through `cases@1` |

These are all the operations there are today. A credential for another service
does not add one.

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
  which operation.

`lc@1` and `cases@1` use the policy's `identity`. `okta@1` and `jira@1` use a
[shared connection](actions.md#connections).

## Use another service

You cannot call a service that is not in the catalog: an activity has no
network access, and a policy cannot add an operation. You can still involve
another system:

- **It starts the workflow.** Send a [signed webhook](triggers.md#signed-webhooks)
  or call the API.
- **It answers the workflow.** Wait with `w.signal` and let the other system
  [send the signal](operations.md#send-a-signal) with an API key.
- **It acts on the result.** Write the result to a [table](data.md#shared-tables)
  and read it with the API, or create a case with `cases.create@1`.
