---
description: Discover the exact versioned provider operations supported by a Workflows region and package.
---

# Operation catalog

In **Workflows**, open **Library** and select **Catalog**. Search for an
operation and check its inputs, outputs, approval requirement and receipt
support before adding it to a project.

Use `GET /v1/workflows/{oid}/catalog` to inspect the operations and limits supported by the
package-based service. The SDK and toolchain expose the same contract for
validation. A provider integration also needs the trusted regional adapter,
package pin, binding and current grants.

## Native operations

| Operation | Kind | Purpose |
| --- | --- | --- |
| `sensor.get@1` | Read | Fetch the permitted sensor observation through `lc@1` |
| `entity.resolve@1` | Read | Look up a hostname or sensor ID in the organization's current Cloud Security index through `lc@1` |
| `mail.message@1` | Read | Get a message identity, verdict and update time from Email Security |
| `mail.quarantine@1` | Effect | [Request quarantine after approval](actions.md#review-an-email-and-check-quarantine) under the organization's policy |
| `mail.action@1` | Read | Check the action audit and evidence of provider placement |
| `quota.sensor_plan@1` | Read | Check weighted usage and whether a sensor quota increase fits your limits |
| `quota.sensor_raise@1` | Effect | [Request an approved sensor quota increase](actions.md#request-a-sensor-quota-increase) through `lc@1` |
| `adapter.disable@1` | Effect | Turn off a named cloud adapter through `lc@1` |
| `adapter.enable@1` | Effect | Turn on a named cloud adapter through `lc@1` |
| `okta.user@1` | Read | Check an account by immutable user ID through a shared directory connection |
| `okta.suspend@1` | Effect | [Request an account suspension](actions.md#review-an-account-suspension) after approval |
| `jira.inspect@1` | Read | Compare one status or public comment on a linked case and Jira issue |
| `jira.sync@1` | Effect | [Apply an approved change](actions.md#sync-a-linked-case-and-jira-issue) in the selected direction |
| `cases.create@1` | Effect | Create a case with a business key and atomic receipt |
| `cases.receipt@1` | Read | Look up a prior keyed case creation through `cases@1` |

These are the native operations in the current package catalog. The older
inline-workflow connector list is not a list of available package operations.
A provider name in a policy or a usable API credential does not enable an
unregistered adapter.

Adapter on/off actions change configuration independently. They have no receipt
lookup or automatic restoration. See [Turn adapters off or on](actions.md#turn-adapters-off-or-on)
for permissions, composition and uncertain outcomes.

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

## Read an operation descriptor

The descriptor identifies the adapter and version, input and output schemas,
read or effect kind, approval requirements and receipt behavior. An effect can
name a separate lookup operation. Check all of these before relying on recovery.

Use declared aliases in source. Organization-specific resource selection stays
in the binding profile and policy. For `lc@1` and `cases@1`, use the organization identity. For `okta@1` and `jira@1`, use
a shared connection and grant the exact hostname and operations in policy.

## Integrating another provider

Define the provider interaction before implementing workflow logic:

- What is the exact destination and credential scope?
- Which fields can a read return and which may be retained?
- What identifies the business operation across reruns?
- Can the destination atomically return or look up a receipt?
- Which failures prove that nothing was sent, and which are uncertain?
- Does it support callbacks, preconditions or conditional restore?
- What quotas, timeouts and request costs apply?

A synthetic fixture validates decisions against assumed responses. It does not
certify a provider's real idempotency, callback or restore semantics. Test the
actual adapter separately before granting it to a release. Do not route an
unsupported write through a Python activity's read channel.
