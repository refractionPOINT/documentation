---
description: Operating Workflows runs - states, retries and unknown outcomes, approvals, cancellation, search, traces, offline replay, source revisions, rollback and story import.
---

# Runs and operations

!!! warning "Experimental"
    Workflows is experimental and not available in every region. See [Workflows](index.md).

API paths on this page are relative to `https://api.limacharlie.io/v1/workflows/{oid}` and take a JWT in `Authorization: Bearer`. Bodies are JSON.

## Run states

| State | Meaning |
| --- | --- |
| `ready`, `preparing`, `running` | Queued, about to send an action, or running a step |
| `retry` | A transient failure; the step will be tried again |
| `waiting` | In a `wait` step |
| `approval` | Waiting for a person to approve or deny |
| `completed` | Every selected step finished |
| `failed` | A step failed and had no [error route](language.md#error-routes) |
| `denied` | An approval was denied |
| `blocked` | The policy no longer allows the step, or a credential or permission was refused. Nothing after it ran. |
| `unknown` | A write was sent but its outcome is not known |
| `expired` | An approval timed out, or a step could not be sent within five minutes of being due |
| `cancelled` | Someone cancelled the run |

## Outcomes

A run changes state, records history and accepts its next step in one atomic update, so it survives restarts without repeating finished steps.

- **Reads** get up to four attempts with backoff for transient failures such as timeouts, `429` and `5xx`.
- **Writes** are sent once. A `429` is retried because the service rejected it before acting. A refusal such as `400`, `404`, `409` or `422` fails the step. Any other answer, a lost connection or a timeout after sending ends the run `unknown`.
- **`unknown` is never retried automatically.** Check the target system to see whether the action happened before starting another run. Each external request carries the run's operation ID in `X-LC-Workflow-Operation` to help you find it.
- `401` and `403` end the run `blocked`. So does a disabled source or policy, a changed policy that no longer allows the step, or an identity key that lost a permission. Policies and secrets are read again before each effect.

## Approvals

An `approval` step pauses the run until a person decides or `timeout_seconds` passes (then the run is `expired`). `GET /runs/{run_id}` shows the pending `approval_id`, the step and the next action. Each approval ID is single use.

| Where | How | Permissions |
| --- | --- | --- |
| Console | **Workflows**, **Runs and approvals**, **Approvals** tab, then **Review**, **Approve** or **Deny** | `workflow.approve`, `workflow.run.get` |
| CLI | `limacharlie workflow run approve RUN_ID --step S --approval-id A` (or `run deny`) | same |
| API | `POST /runs/{run_id}/decision` with `{"step": "review", "approval_id": "...", "decision": "approve"}` or `"deny"` | same |

When an approval precedes `sensor.isolate`, the console names the sensor to be isolated. If a decision's answer is lost, read the run before deciding again.

## Cancel

`limacharlie workflow run cancel RUN_ID`, **Cancel run** in the console, or `POST /runs/{run_id}/cancel` with `{}` (needs `workflow.cancel`). The run stops before its next step; nothing it already did is undone. A write already sent cannot be recalled, so cancelling during one ends the run `unknown`.

## Find and inspect runs

`POST /runs/search` (needs `workflow.run.get`) returns up to 50 runs, newest first, with a `cursor` for more. All filters are optional:

```json
{"state": "failed", "workflow": "inventory", "step": "send", "cursor": "<from the previous page>"}
```

`step` finds runs that visited that step after step indexing became available. Use `invoke.report` for a child step named `report` under a subflow step named `invoke`. Older runs remain available by ID. `limacharlie workflow run list --state approval` lists runs waiting for an approval.

`GET /runs/{run_id}` returns the run state, its ordered history (`events`) and a `trace`: one row per step reached, with `step`, `use`, `state`, `reason` and `duration_ms`. History and traces never contain inputs or outputs. In the console, open a run from the **Runs** tab to see the same history.

## Replay a run offline

Replay re-simulates a finished or running run with its stored inputs, to understand a result or test new mocks. It sends nothing, resolves no secret, stores nothing and starts no run. It needs `workflow.run.get` and `workflow.set`.

```http
POST /runs/{run_id}/replay
{"mocks": {"lookup": {"info": {"hostname": "test-host"}}, "send": {}}}
```

- Replay uses the exact source the run executed. If you pass `source`, it must be those exact bytes; any other source is refused with `409`. To try a changed definition, use `POST /simulate` with your own inputs instead.
- Action outputs are not replayed. Supply a mock for each external step, as for a simulation; a step without one stops the replay as `blocked` with a `missing_mock` issue. Use `{"$error":"action_failed"}` to exercise a definitive refusal and its error route. For `foreach` items use mock keys `<step>.<index>`; for `parallel` branches, `<step>.<branch>`; for approvals, `{"decision": "approve"}`.
- The answer has the same shape as a simulation, without step outputs.
- Runs started before replay was available may have no stored source; pass the approved source to replay them.

## Revisions and rollback

The `workflow` record can keep earlier sources next to the current one:

```json
{"source": "<current source>", "revisions": ["<earlier source>", "<older source>"]}
```

- The runtime runs the source whose digest equals the policy's `sha256`, taken from `source` or from `revisions`. This lets an author save a new draft while the approved source keeps running until a policy writer pins the new digest.
- `revisions` holds up to 10 earlier sources, byte for byte. The source and all revisions together are at most 512 KiB. Keep the approved source when trimming.
- A write that omits `revisions` keeps none. If the policy approves a source that is no longer stored, new starts are refused until the policy pins the saved source. Runs already started keep their definition.
- To roll back, write the earlier source back as `source` (moving the current one into `revisions`), then have a policy writer review it and pin its digest, unless the policy already approves it. A rollback never changes the policy by itself.
- Compute a digest locally with `limacharlie workflow digest --file wf.json`.

## Import a story export

The console's **Import** page and `limacharlie workflow import-story --file story.json --source-out draft.json` convert a story JSON exported from another automation tool into a draft source. Nothing is saved, approved or run: review the draft, simulate it and save it yourself. Requests are limited to 1 MiB.

| Converts | Does not convert |
| --- | --- |
| A tree with primary links and supported equality conditions | Actions with multiple parents and unsupported link types |
| Message transforms, literal values, field paths, array indexes, supported loops and delays | Arbitrary formulas and interpolated strings |
| An initial webhook as an object input and a single supported schedule on the first action | Webhook paths, secrets, listener configuration and multiple schedules |
| Supported HTTP requests with named credential requirements | Embedded credentials and calls to another story |

The import report lists up to 64 blocking issues. If any remain, `compatible` is false and the response contains no draft. Review the inventory, warnings, required connections and hosts before using a converted source. Remove secrets from the export first. The importer cannot recognize every secret.

## Disable, delete and retention

- Disable a source or policy with `limacharlie hive disable --hive-name workflow --key NAME` (or `workflow_policy`), which needs `workflow.set.mtd` (or `workflow_policy.set.mtd`). New starts stop and existing runs are blocked before their next effect. Enable it again with `hive enable`.
- Deleting a source does not delete its policy. Runs already started keep the definition they started with.
- An ended run and its history can be deleted 30 days after it ends. Idempotency keys and webhook delivery IDs are remembered only while the run is kept.
