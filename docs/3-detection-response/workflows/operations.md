---
description: Follow durable runs, decide exact intents and reconcile external effects without duplicating uncertain work.
---

# Runs and operations

A run records its artifact, release and binding identities, revision, state and
deadline. It does not follow later candidate edits. Read its jobs and ordered
events to understand what actually happened, including child work and outstanding
external effects.

API paths below are relative to `/v1/workflows/{oid}`. Use the matching SDK's
schemas rather than constructing requests from the retired inline format.

## Run states

| State | Interpretation |
| --- | --- |
| `accepted` | Admission acknowledged; execution is not yet complete |
| `active` | Work can advance |
| `waiting` | Waiting for a durable dependency, decision or time |
| `completed` | The run completed successfully |
| `partial` | The run has a partial outcome; inspect jobs and effects |
| `failed`, `blocked`, `timed_out` | Execution failed, authority or another requirement blocked it, or a deadline ended |
| `cancelling`, `restoring` | Cancellation or required restoration is still being processed |
| `cancelled` | The run stopped through cancellation |
| `needs_resolution` | An outcome or obligation still needs reconciliation |

A run state alone is not proof that every external change was undone. Inspect
unresolved effects and restore obligations before considering an incident closed.
A grant change can block privileged work even when a run's package remains pinned.

## Find and inspect runs

Open **Runs** and filter by workflow, release or state. Open the run ID
to see which artifact ran. **Jobs** shows each attempt. Select **Events**
to filter the timeline to a job, or **Source** to find the step in the
package. Job search covers the current page. Use **Inspect** on the run
or a job for fields the policy permits.

With the API, use `POST /runs/search`, then `GET /runs/{run_id}`. Jobs and events are separate
paginated reads under that run. Preserve returned cursors; do not treat the first
page as the complete history. An occurrence includes its step, branch path and
attempt, so repeated labels do not identify the same work.

Operational history is distinct from captured field values. Use
[inspection and evidence](data.md) only with the necessary policy and permissions.
An empty projection does not mean a provider returned no data.

## Approvals

Open **Approvals**, select a waiting run and find its approval job. Check
the operation, destination, arguments and business key. Expand **Details**
before deciding, especially if the summary flags missing or extra fields.
Check the expiry and vote count, then select **Approve** or **Deny**.

With the API, fetch the pending approval before deciding. A decision request binds the run, job,
occurrence, approval ID, intent digest and expected revision. Keep its
idempotency key with the exact decision.

An old approval cannot authorize a changed intent, another branch or a later
run. A denied, expired or cancelled approval does not permit the effect to run.
A release review and a run approval are separate decisions.

## Send a signal

A signal resumes a named waiting occurrence. It carries the run and job IDs,
occurrence, expected revision, signal name, typed value and idempotency key.
It requires run-read and execute permissions. A signal is not a provider receipt
and does not bypass an intent approval or resolve an unknown write.

## Reconcile an unknown write

An external service can commit a change even if its reply is lost. Keep the
operation unresolved while the result is `unknown`. Never start a duplicate
run to find out what happened.

Open the original job in **Runs**. Enter an audit ticket ID or another
reference in **Evidence**. **Look up receipt** checks for a verified result.
**Applied** and **Not applied** record your finding. Neither a finding nor
a [hold release](#release-a-hold-for-future-changes) verifies the write.

Use `POST /runs/{run_id}/effects/{effect_id}/reconcile` with the exact occurrence,
job, revision and evidence reference. Use `lookup` to check
for a late reply saved by Workflows or to request a receipt from an adapter that supports remote lookup. It never
repeats the original write. For quota increases and ticket sync, Workflows can
verify a saved late reply against the original request. Neither operation
supports remote receipt lookup. A missing receipt does not prove that the
change failed.

Use `applied` or `not_applied` to record a finding with evidence. A finding
alone cannot resume the original run or turn an uncertain write into a
verified success. Recovery requires run-read, approval and execute permissions
and still checks current authority.

### Release a hold for future changes

A lost reply can pause all workflow quota increases for one organization or
all syncs on one ticket pair. Only the original job shows `held_reservation`
(`sensor_quota` or `ticket_pair`). A duplicate run cannot release the hold.

1. Check the billing record or the linked case and ticket. Wait until the original
   request can no longer be in flight. If a saved reply exists, use `lookup`.
2. If the reply is unavailable and you have verified that a new change is
   safe, sign in as a user with `workflow.run.get`, `workflow.approve` and
   `workflow.exec`. An API key cannot release a hold.
3. On the original job, enter the reference in **Evidence**. Confirm that
   you checked the destination, select **Release hold** and confirm the
   specific quota change or ticket pair. For the API, use the same
   reconcile endpoint with `outcome` set to `release_reservation`.
   Provide the original job ID, occurrence, current revision, a nonblank
   `evidence_ref` such as an audit ticket ID, and a new idempotency key.
   Reuse that key and request if you lose the response.
4. Check that the hold is gone. Inspect the destination again and get
   separate approval for any new change.
   For a [ticket sync](actions.md#sync-a-linked-case-and-jira-issue),
   compare both records before approving. Until the next confirmed write
   to the released field, Workflows can miss edits made on both sides.

Workflows records the operator, evidence reference and original action. It
leaves the operation `unknown` and the original run in `needs_resolution`.
Releasing the hold never sends the original request again, marks it successful
or resumes the run. A later reply cannot take ownership of a newer request.

## Recover a failed run

Recovery is conditional on the recorded job and occurrence, current revision and
a stable command key. It does not re-run an arbitrary whole workflow with a new
set of business keys. Read the failure and any unresolved effect first.

A provider can finish an action while Workflows is checking whether the run
may use the result. If that permission check expires, Workflows can repeat
the check without sending the action again. If the checks keep expiring,
the run can fail with `infrastructure` even though the action succeeded.
Check the receipt before deciding what to do next. An uncertain write still
requires reconciliation.

If a run recovery request loses its reply, read its receipt or retry with the
same command identity. A new key is a new command. For a decision made during
organization deletion, [look up the decision receipt](#recover-an-interrupted-review).

## Cancel and restore

Cancellation stops further eligible work. Calls already handed to external
systems can still complete. Their receipts and any supported restore obligations
remain relevant after the main run stops.

A restore uses its own recorded ownership and preconditions. Do not assume every
action has a safe inverse. A lost reply or concurrent change can require manual
resolution instead of an automatic restore.

## Operations summary

The operations, monitor and obligation search endpoints provide bounded views
for operators. Follow pagination and inspect exact runs when diagnosing an
aggregate. Monitor alerts are notifications, not authority to restart a run or
submit another effect.

## Test changes and roll back

Use [tests and replay](testing.md) for decisions against fixtures or captured
observations. A replay does not repeat the original writes. Managed-code replay
can remain `evaluating` while its isolated work runs; read the same replay ID to
completion instead of creating another replay.

Rollback selects a prior reviewed release for future starts through a new
conditional policy transition. It is not cancellation of existing runs or undo
of their external effects. See [Release a package](releases.md).

## Delete an organization with Workflows

Cancelling stops further eligible work on one run. Rolling back changes the
release for future runs. [Deleting the organization](../../7-administration/org-lifecycle.md#deleting-an-organization)
permanently blocks access and new workflow work. In-flight work may finish
while shutdown and data cleanup continue in the background after you see
**Organization deleted**. Cleanup also covers uploads that arrive later.

### Review pending actions

Select **Delete Organization** from **Edit Organization** in the organizations
list or from the **Danger zone** in **Billing & Usage**. Check the organization
name and confirm. If a review opens, deletion has already started. Closing the
dialog pauses the review without reversing deletion.

Only the administrator requesting deletion can review actions, confirm decisions
or look up receipts. LimaCharlie checks your current `billing.ctrl` and
`user.ctrl` permissions on the organization each time. If your session ends,
sign back in with the same account. If access is denied, check both permissions.
If the deletion confirmation expires, reopen the dialog and confirm deletion
again.

1. Select **Review** for an item. Check the run, operation, scope and recorded
   result, if any. Use **Next** for more items. If the evidence changes, start
   again from the first page.
2. Read what will stop. One item can cover every occurrence of the action
   across runs. Others cover only a check for provider acceptance, an undo
   request, or a verification and its associated unsent undo.
3. Select **Stop checking this action and continue deletion** only if you
   accept that scope. Each item needs separate confirmation.

Stopping checks preserves known results. A sent request can still complete,
even if its outcome stays unknown. Your decision never resends or reverses the
action. Workflows will skip any unsent undo covered by that decision.

### Recover an interrupted review

If the reply to your confirmation is lost, the web app checks the decision
receipt without resubmitting your choice. To resume that lookup, reopen the
dialog in the same tab with the same account. If the decision remains
unconfirmed, select **Look up receipt**. A missing receipt leaves the decision
uncertain. If recovery is unavailable, check that the tab can use session
storage.

Confirming **Start a new review** clears only this tab's saved lookup and
closes the dialog. Any recorded decision stands. Confirm organization deletion
again and make a fresh decision for each item still listed.

**Decision recorded** confirms only your choice to stop checking. The action
may still succeed and deletion may still be pending. If the web app cannot
confirm deletion, check the organizations list before trying again.
