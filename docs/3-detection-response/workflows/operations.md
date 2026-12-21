---
description: Follow runs on the canvas, watch health in the deployment stream, decide approvals and reconcile external effects without duplicating uncertain work.
---

# Runs and operations

A run records its release, inputs, trigger, state and deadline. It does not
follow later edits to the draft or the policy. Read its jobs and ordered
events to see what happened, including child work and outstanding external
effects.

API paths below are relative to `/v1/workflows/{oid}`.

## Run states

| State | Interpretation |
| --- | --- |
| `accepted` | Admission acknowledged; execution is not yet complete |
| `active` | Work can advance |
| `waiting` | Waiting for a delay, a `collect`, a decision, a signal or a time |
| `completed` | The run completed successfully |
| `partial` | The run has a partial outcome; inspect jobs and effects |
| `failed`, `blocked`, `timed_out` | Execution failed, authority or another requirement blocked it, or a deadline ended |
| `cancelling`, `restoring` | Cancellation or required restoration is still being processed |
| `cancelled` | The run stopped through cancellation |
| `needs_resolution` | An outcome or obligation still needs reconciliation |

A run state alone is not proof that every external change was undone.
Inspect unresolved effects and restore obligations before closing an
incident.

Each run also records `trigger` (`manual`, `dr`, `webhook`, `schedule`,
`key` or `subflow`), and for keyed starts its `key`, its `source_oid` and
`not_before_ms`, the time a delayed run becomes due.

## Find and inspect runs

```bash
limacharlie --oid "$OID" workflow run list --workflow score-entity --state failed
limacharlie --oid "$OID" workflow run get --run-id "$RUN_ID"
limacharlie --oid "$OID" workflow run jobs --run-id "$RUN_ID"
limacharlie --oid "$OID" workflow run events --run-id "$RUN_ID"
```

`run list` filters by workflow, release, state and `source_oid`. Jobs and
events are separate paged reads; follow the returned cursors to the end.
An occurrence is its step ID, branch or iteration path and attempt, so a
repeated label does not identify the same work. Each activity job carries
its timing: `queue_ms`, `boot_ms`, `dispatch_ms`, `exec_ms` and `e2e_ms`.

## The canvas

The console draws the compiled plan as a read-only canvas. Open a workflow
and select **Canvas**: branches are diamonds with their `then` and `else`
edges, `map` and `spawn` are containers, `collect`, timers, reads, tables
and effects each have their own shape, and a reviewed operation carries a
shield. Select a step to open its source. Any entry in **Release history**
opens that release's canvas.

A run's canvas overlays its state on each step: the dominant state, counts
for fan-out, attempts, timing and the branch actually taken. It is computed
on the server per step, so a 256-item `map` is one node with counts.

```bash
limacharlie --oid "$OID" workflow run graph --run-id "$RUN_ID"
limacharlie --oid "$OID" workflow run io --run-id "$RUN_ID" --job-id "$JOB_ID"
```

`run io` returns a step's input and output, each up to 64 KiB, only when the
release's policy sets `inspect_step_values: true`, the run is inside its
`inspect_seconds` window and you hold `workflow.evidence.get`. Otherwise it
returns `available: false` with the reason. To review the plan before
deploying, render it offline with
[`workflow graph`](testing.md#render-the-plan).

## Health

### Numbers

```bash
limacharlie --oid "$OID" workflow health get score-entity
limacharlie --oid "$OID" workflow health list
limacharlie --oid "$OID" workflow queue list score-entity
```

`health get` (`GET /health/{workflow}`, `workflow.run.get`) returns
`active`, `waiting`, `pending_keys`, `queued_events`, `oldest_pending_ms`,
`lag_ms`, `starts_last_hour`, `events_last_hour`, `failures_last_hour`,
`refusals_last_hour` per limit, the configured thresholds, a `state` of `ok`
or `alerting`, and the open alerts. `health list` pages every workflow of
the organization. The numbers are cheap to poll every minute for
dashboards.

### Health events

Workflows writes health events into the organization's `deployment`
stream, where D&R rules with `target: deployment` and
[outputs](../../5-integrations/outputs/index.md) with `stream: deployment`
receive them. Each event has the type `workflow_<kind>`:

| Event | When |
| --- | --- |
| `workflow_run_failed` | A run ends `failed`, `timed_out`, `blocked` or `needs_resolution`. At most 60 per minute per workflow. |
| `workflow_failures_suppressed` | Once a minute with the `count` of failures over that cap |
| `workflow_limit_reached`, `workflow_limit_cleared` | A limit starts or stops refusing work. `limit` is `max_active`, `max_starts_per_hour`, `max_events_per_hour`, `max_events_per_source_hour` (with `source_oid`), `run_budget` or `queue_full`. |
| `workflow_queue_full` | Keyed events are refused because a queue is full, or the queue crossed `monitor.queue_depth` |
| `workflow_events_dropped` | Queued keyed events expired at `queue.ttl_seconds`, with a `count` |
| `workflow_backlog`, `workflow_backlog_cleared` | The backlog crossed `monitor.backlog_runs` |
| `workflow_lag`, `workflow_lag_cleared` | The lag crossed `monitor.lag_seconds` |
| `workflow_activation_changed` | The activation status became `ready`, `blocked`, `denied` or `revoked` |
| `workflow_monitor_alert` | A [monitor](governance.md#monitors-and-health-thresholds) alert, with its `reason` |
| `workflow_trigger_refused` | In the **source** organization: a cross-organization start was refused |

Failures and limit events need no configuration. Threshold events need the
matching `monitor` field. Events fire on changes, not on every check.

```json
{
  "routing": {
    "oid": "8cbe27f4-aaaa-cccc-bbbb-138cd51389cd",
    "event_type": "workflow_run_failed",
    "event_time": 1767225600000
  },
  "event": {
    "event_id": "5b0e...",
    "workflow": "score-entity",
    "release_sha256": "9f1c...",
    "run_id": "r-01JH...",
    "state": "failed",
    "trigger": "dr"
  }
}
```

The event body can also carry `package_sha256`, `reason`, `source_oid`,
`key`, `limit`, `value`, `threshold`, `count` and `window_s`. Delivery is
at least once; use `event_id` to remove duplicates. Health delivery never
blocks or fails a run.

Alert when a workflow fails:

```yaml
detect:
  target: deployment
  event: workflow_run_failed
  op: is
  path: event/workflow
  value: score-entity
respond:
  - action: report
    name: workflow-score-entity-failed
```

Alert when any workflow hits a limit or drops queued events:

```yaml
detect:
  target: deployment
  op: or
  rules:
    - op: is
      path: routing/event_type
      value: workflow_limit_reached
    - op: is
      path: routing/event_type
      value: workflow_events_dropped
respond:
  - action: report
    name: workflow-capacity
```

Do not start a workflow from its own health events: a failing workflow
would feed itself. Start a different workflow, or add
[suppression](../../8-reference/response-actions.md#suppression) to the rule.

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

The operations, monitor, obligation and health endpoints provide bounded
views for operators. Follow pagination and inspect exact runs when diagnosing an
aggregate. Monitor alerts are notifications, not authority to restart a run or
submit another effect.

## Test changes and roll back

Use [tests and replay](testing.md) for decisions against fixtures or
captured observations. A replay does not repeat the original writes.

[Rolling back](releases.md#roll-back) selects a retained release for new
runs with one policy write. It does not cancel runs in progress or undo
their external effects.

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
