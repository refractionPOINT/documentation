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

`run list` returns every retained run that matches, newest first. The
filters `--workflow`, `--state`, `--release-sha256` and `--source-oid`
combine. Jobs and events are separate paged reads. A page can be short or
empty and still have a `cursor`: only a missing cursor ends a list. An
occurrence is its step ID, branch or iteration path and attempt, so a
repeated label does not identify the same work.

When a step failed because a value was missing or did not fit its schema,
its job and its event have a `detail` that names the field, never the value.

Each activity job carries its timing: `queue_ms` (waiting for a sandbox),
`boot_ms`, `dispatch_ms`, `exec_ms` (the code) and `e2e_ms`.

### Steps that wait for a sandbox

Each activity runs in its own sandbox. When none is free, the step waits. The
console shows it as **Waiting for a slot**, the run graph counts it in
`queued`, and its `queue_ms` grows.

- Waiting does not use up the step's timeout or a retry attempt. The timeout
  starts when the sandbox has the code and its input.
- Only the end of the run, or of the `map`, `group` or child workflow around
  the step, ends the wait. The job is then `timed_out` with the reason
  `deadline`, or `cancelled`.

### Job states

A job ends as `completed`, `failed`, `blocked`, `partial`, `timed_out` or
`cancelled`. `needs_resolution` means that someone must act. While it waits,
the state says for what: `timer`, `signal`, `approval`, `callback`,
`collect`, `subflow` (a child workflow), `joining` (the items of a fan-out)
or `restore_wait`. `reason` gives the cause.

## The canvas

The console draws the compiled plan as a read-only canvas. Open a workflow
and select **Canvas**: branches are diamonds with their `then` and `else`
edges, `map` and `spawn` are containers, `collect`, timers, reads, tables
and effects each have their own shape, and a reviewed operation carries a
shield. Select a step to open its source. Any entry in **Release history**
opens that release's canvas.

The canvas never changes a workflow. In the project editor it also follows
the [Assistant](projects.md#build-a-workflow-with-the-assistant) while it
writes the code.

A run's canvas overlays its state on each step: the dominant state, counts
for fan-out, attempts, timing and the branch actually taken. It is computed
on the server per step, so a 256-item `map` is one node with counts. While a
run is active, the picture can be up to 5 seconds old.

```bash
limacharlie --oid "$OID" workflow run graph --run-id "$RUN_ID"
limacharlie --oid "$OID" workflow run io --run-id "$RUN_ID" --job-id "$JOB_ID"
```

`run graph` lists the steps with `states` (a count per state), `queued`,
`attempts`, `branches`, the average `timing`, up to 5 `job_ids` and the last
`reason`.

`run io` returns a step's input and output, when the policy allows it; see
[Step values](data.md#step-values). To review the plan before deploying,
render it offline with [`workflow graph`](testing.md#render-the-plan).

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
| `workflow_limit_reached`, `workflow_limit_cleared` | A limit starts refusing work, then goes a minute without refusing any. `limit` is `max_active`, `max_starts_per_hour`, `max_events_per_hour`, `max_events_per_source_hour` (with `source_oid`), `run_budget` or `queue_full` (a keyed event was refused because its queue is full). |
| `workflow_queue_full` | The number of queued events reached `monitor.queue_depth`. An early warning: nothing is refused yet. Going back under sends `workflow_limit_cleared` with `limit: queue_full` and `reason: queue_depth`. When a real refusal clears, that event has no `reason`. |
| `workflow_events_dropped` | Queued keyed events were dropped, with a `count` and a `reason`; see below |
| `workflow_backlog`, `workflow_backlog_cleared` | The backlog reached `monitor.backlog_runs`, or went back under it |
| `workflow_lag`, `workflow_lag_cleared` | The lag reached `monitor.lag_seconds`, or went back under it |
| `workflow_activation_changed` | The state, reason or release in the [activation status](releases.md#check-activation-status) changed |
| `workflow_monitor_alert` | A [monitor](governance.md#monitors-and-health-thresholds) alert, with its `reason` |
| `workflow_trigger_refused` | A start from one of your D&R rules was refused. It goes to the organization that owns the rule, with `home_oid`, `workflow`, `rule` and `reason`, at most once a minute per rule and reason. |

Failure events cover runs you or a trigger started; a failed child shows in
its parent. Failures and limit events need no configuration. Threshold
events need the matching `monitor` field. Events fire on changes, not on
every check.

| `workflow_events_dropped` reason | Cause |
| --- | --- |
| `expired` | The events waited longer than `queue.ttl_seconds` |
| `denied` | The policy no longer allows the rule or the source organization that sent them |
| `invalid_input` | The live release's input schema no longer accepts them |
| `missing` | The stored event could not be found |
| `summary` | More than 60 drops in a minute, added up in one event |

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
Credentials in the text show as `[redacted]`, and a text over 2 KiB is cut
and says so.

With the API, fetch the pending approval before deciding. A decision request binds the run, job,
occurrence, approval ID, intent digest and expected revision. Keep its
idempotency key with the exact decision.

### Who can decide

A user or an API key with `workflow.run.get` and `workflow.approve` can
decide, with one exception: nobody approves a run they started or gave
input to. Workflows compares people, not credentials:

- A user and all of that user's API keys are one person. Starting a run
  with your API key and approving it in the console is refused.
- An organization API key is its own person, separate from every user and
  from every other organization API key. An automation can start a run with
  one key, and a person or a different organization key can approve it.
- Giving input means that the run used a queued event you sent with a `key`,
  a signal you sent or a callback you delivered. It also covers the inputs
  a child or parent workflow used. It applies to the whole run, even when
  the input did not lead to this approval.
- D&R rules, webhooks and schedules are not people, so they rule nobody out.

Each person votes once. If an approval needs several votes, each must come
from a different person. One **Deny** ends the job as `blocked` with the
reason `denied`. If more than 64 people gave input to a run, or Workflows
cannot tell who sent one of the inputs, nobody can decide its approvals and
they wait until they expire. Keep people who approve out of the group that
sends keyed events by hand.

An old approval cannot authorize a changed intent, another branch or a later
run. A denied, expired or cancelled approval does not permit the effect to run.
A release review and a run approval are separate decisions.

## Send a signal

A signal resumes a named waiting occurrence. It carries the run and job IDs,
occurrence, expected revision, signal name, value and idempotency key. The
value is any JSON value up to 64 KiB. It needs `workflow.run.get` and
`workflow.exec`. Once the run uses your signal, you
[cannot approve its writes](#who-can-decide). A signal is not a provider receipt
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
   safe, release the hold as a user or an API key with `workflow.run.get`,
   `workflow.approve` and `workflow.exec`.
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
same command identity. A new key is a new command.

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
stops all its workflows for good and removes its runs, schedules, queues,
tables, history and packages in the background.

Deletion does not wait for pending approvals, unknown writes or restores,
and it cannot recall a request already sent to an external service. Settle
[unknown writes](#reconcile-an-unknown-write) and finish restores first if
the outcome matters.
