---
description: Operating Workflows runs - states, approvals, signals, recovery, reconciling unknown writes, cancellation, search, the operations summary, sample impact, history simulation, offline replay, reviews, revisions, rollback and story import.
---

# Runs and operations

!!! warning "Experimental"
    Workflows is available to selected organizations during the experimental rollout. See [Workflows](index.md).

API paths on this page are relative to `https://api.limacharlie.io/v1/workflows/{oid}` and take a JWT in `Authorization: Bearer`. Bodies are JSON.

## Run states

| State | Meaning |
| --- | --- |
| `ready`, `preparing`, `running` | Queued, about to send an action, or running a step |
| `retry` | A transient failure; the step will be tried again |
| `waiting` | In a `wait` step, or waiting for a `signal` or an [AI answer](requests.md#ai-answers) |
| `approval` | Waiting for approval or denial |
| `completed` | Every selected step finished |
| `failed` | A step failed and had no [error route](language.md#error-routes) |
| `denied` | An approval was denied |
| `blocked` | The policy no longer allows the step, or a credential or permission was refused. Nothing after it ran. |
| `unknown` | A write was sent but its outcome is not known |
| `expired` | An approval or signal timed out, or a step could not be sent within five minutes of being due |
| `cancelled` | Someone cancelled the run |

## Outcomes

A run changes state, records history and accepts its next step in one atomic update, so it survives restarts without repeating finished steps.

- **Reads** get up to four attempts with backoff for transient failures such as timeouts, `429` and `5xx`.
- **Writes** are sent once. A `429` is retried because the service rejected it before acting. A refusal such as `400`, `404`, `409` or `422` fails the step. Any other answer, a lost connection or a timeout after sending ends the run `unknown`.
- **`unknown` is never retried automatically.** Check the target system to see whether the action happened before starting another run. Each external request carries the run's operation ID in `X-LC-Workflow-Operation` to help you find it. Then [record what you found](#reconcile-an-unknown-write).
- `401` and `403` end the run `blocked`. So does a disabled source or policy, a changed policy that no longer allows the step, or an identity key that lost a permission. Policies and secrets are read again before each effect.

## Approvals

An `approval` step pauses the run until it is decided or `timeout_seconds` passes (then the run is `expired`). `GET /runs/{run_id}` shows the pending `approval_id`, the step and the next action. Each approval ID decides its step once.

| Where | How | Permissions |
| --- | --- | --- |
| Console | **Workflows**, **Approvals** tab, then **Review**, **Approve** or **Deny** | `workflow.approve`, `workflow.run.get` |
| CLI | `limacharlie workflow run approve RUN_ID --step S --approval-id A` (or `run deny`) | same |
| API | `POST /runs/{run_id}/decision` with `{"step": "review", "approval_id": "...", "decision": "approve"}` or `"deny"` | same |

When an approval precedes `sensor.isolate`, the console names the sensor to be isolated. If a decision's answer is lost, read the run before deciding again.

The approval before a [protected action](actions.md#actions-that-need-approval), such as `sensor.release`, can only be decided by a signed-in user, not an API key.

With [`required_approvals`](language.md#approval-quorum) above 1, `GET /runs/{run_id}` also shows `approvals_required` and `approvals_received`, and the run stays in `approval` until enough different users approve with the same `approval_id`. For these multi-person approvals, an API key cannot approve (`403`) and a second approval by the same user is a conflict (`409`). An authorized API key can approve at a quorum of one, or deny at any quorum, except when the approval has a [prompt](requests.md), the run needs a human decision after an AI step, or the approval protects [an endpoint release, rule change, bulk email action or cloud finding resolution](actions.md#actions-that-need-approval). In all these cases only a signed-in user can approve or deny. An identity that submitted an AI answer cannot decide an approval in the same run. One authorized denial ends the run `denied`.

## Send a signal

Read the run with `limacharlie workflow run get RUN_ID`. For the example below, save only the `data` object to `answer.json`, then run `limacharlie workflow run signal RUN_ID --step callback --signal-id SIGNAL_ID --data-file answer.json`.

While a run waits on a [`signal` step](language.md#signal), `GET /runs/{run_id}` shows state `waiting`, the `step` and a `signal_id`. Send the object with both:

```http
POST /runs/{run_id}/signal
{"step": "callback", "signal_id": "<signal_id from the run>", "data": {"verdict": "benign"}}
```

```json
{"run_id": "<run_id>", "state": "ready", "sha256": "<source digest>"}
```

- It needs `workflow.run.get` and `workflow.exec`. The sender needs a LimaCharlie credential; a [signed webhook](triggers.md#signed-webhooks) starts runs and cannot signal one.
- `data` is a JSON object of up to 64 KiB. Do not put secrets in it.
- Each `signal_id` is accepted once. A wrong step or ID, a repeat or a late signal is a conflict (`409`).
- A signal with a [prompt](requests.md) requires a signed-in user. If the prompt lists assignees, only a listed user can answer.
- A step with a [`responder`](requests.md#private-actions) accepts a signal only from that API key (`403` for anyone else).
- The request is not retried for you. If the answer is lost, read the run: if it no longer shows that `signal_id`, do not send it again.

## Recover a failed run

Recovery runs the failed step of a `failed` run again, in the same run, with the same inputs, earlier outputs and approved source. Use it after you fix the cause of a failed read, for example an outage in the service it reads.

1. `GET /runs/{run_id}` and note `step` and `seq`.
2. Send them back. `expected_seq` is `seq` as a string:

    ```http
    POST /runs/{run_id}/recover
    {"step": "lookup", "expected_seq": "4"}
    ```

The answer is a receipt with `run_id`, `state` and `sha256`.

- It needs `workflow.run.get`, `workflow.exec` and `workflow.approve`, and counts against the same rate limit as run starts.
- Only a read that the service refused or that ran out of retries, or a `transform` that could not build its output, can be recovered. A read is an HTTP `GET`, a sensor or connector read, a read-only `lc` action, a read-only `parallel` step or a `transform`. A `transform` sees the same values again, so it normally fails the same way.
- Writes are never sent again. `unknown`, `expired`, `denied`, `blocked`, `cancelled` and `completed` runs cannot be recovered.
- The policy must still allow the run. A stale `seq`, another step or a run that cannot be recovered is refused.
- The request is not retried for you. If the answer is lost, read the run before trying again.

### Recover several runs

The CLI recovers one run at a time. For the example above, use `limacharlie workflow run recover RUN_ID --step lookup --expected-seq 4` after checking that the failed step and sequence still match.

In the failed runs queue, select up to ten runs and choose **Recover**. Review each failed step. The console skips steps it cannot identify as safe to retry in bulk. For a connector or a native action, open the individual run to check whether the action is a read.

Confirm the eligible runs. The console checks each run again and skips any that moved. Each accepted request counts toward the run quota. Open the run to check how it ended. If a request lost its reply, check that run before trying again.

## Reconcile an unknown write

After you check the target system, record whether a write whose outcome was `unknown` happened. Reconciling sends nothing and starts nothing. It keeps the run's `unknown` state and adds one event to its history that nobody can change.

1. `GET /runs/{run_id}` and note `seq`.
2. Send it back with what you found:

    ```http
    POST /runs/{run_id}/reconcile
    {"expected_seq": "9", "outcome": "not_applied"}
    ```

The answer is a receipt with `run_id`, `state` and `sha256`. The history shows reason `reconciled_applied` or `reconciled_not_applied`. The equivalent CLI command for the verified outcome above is `limacharlie workflow run reconcile RUN_ID --expected-seq 9 --outcome not_applied`.

- `outcome` is `applied` or `not_applied`.
- It needs `workflow.run.get`, `workflow.exec` and `workflow.approve`, and counts against the same rate limit as run starts.
- Only a run that ended `unknown` because of a write can be reconciled, and only once. A stale `seq` or a second reconcile is a conflict (`409`).
- The request is not retried for you. If the answer is lost, read the run before trying again.

## Cancel

`limacharlie workflow run cancel RUN_ID`, **Cancel run** in the console, or `POST /runs/{run_id}/cancel` with `{}` (needs `workflow.cancel`). The run stops before its next step; nothing it already did is undone. A write already sent cannot be recalled, so cancelling during one ends the run `unknown`.

## Find and inspect runs

With `workflow.run.get`, open **Runs** and filter by state, exact workflow name or a step ID the run visited. For example, to investigate failed deliveries in the [inventory workflow](quickstart.md#start-from-a-dr-rule), choose **Failed**, enter `inventory` for the workflow and `send` for the step, then select **Apply filters**. The step filter matches a visit, not the failure location. Open a run and check the recorded reason to find where it failed. Step filtering only covers runs recorded after step indexing became available; older runs remain available by ID.

Select two runs and choose **Compare** to see their states, reasons, step outcomes and durations side by side. Choose **Only steps that differ** to focus on differences. This comparison uses traces and never reads input or output values.

On the overview, expand **Breakdown of loaded runs** to see counts by workflow and state. Select a workflow or state to search all retained runs matching that filter. The search can include older runs that the overview hasn't loaded.

### Follow the executed path

Open a run to see its state and recorded steps. With `workflow.get`, the console looks for the [saved revision](#revisions-and-rollback) whose digest matches the run. The read-only canvas shows the **Executed version** and marks the steps the run reached. **Open current definition** can take you to a newer version. If the executed version is unavailable or you can't read it, use the recorded steps and history instead.

Select a node or a row in the step trace to check the outcome and reason. The trace records step outcomes without any input or output values. A step with no recorded visit has no confirmed outcome. If a step appears more than once, select the visit you want. Check **History** for individual events such as retries and decisions.

Look under **Configured values and references** to see where a step gets its inputs. For example, `$lookup.info.hostname` tells you where `send` gets the hostname. To see the actual hostname, [inspect the run](data.md#inspect-run-fields) while its inspection window is open. The policy must allow that field, and you need additional permissions. Selecting a node alone never requests values.

In **History**, **By** shows a person's email when you can resolve it. For API key events, the console shows the key name recorded at the time of the action. Anyone who can read the run can see that name, which can include the owner's email. Use the copy button to get the stable actor ID, especially when a replacement key has the same name. If a name is unavailable, including on older key events, the console shows a short ID. The API keeps the ID in `actor` and returns the key name in `actor_name` when available.

### Search and read runs through the API

`POST /runs/search` (needs `workflow.run.get`) returns up to 50 runs, newest first, with a `cursor` for more. All filters are optional:

```json
{"state": "failed", "workflow": "inventory", "step": "send", "cursor": "<from the previous page>"}
```

`step` finds runs that visited that step after step indexing became available. For example, `limacharlie workflow run list --step send --state completed` finds finished runs that reached `send` and completed successfully. Use `invoke.report` for a child step named `report` under a subflow step named `invoke`. Older runs remain available by ID. `limacharlie workflow run list --state approval` lists runs waiting for an approval.

`GET /runs/{run_id}` returns the run state, its ordered history (`events`) and a `trace` with `step`, `use`, `state`, `reason` and `duration_ms`. The trace groups consecutive events for the same step into one row. History and traces never contain inputs or outputs.

## Operations summary

Run `limacharlie workflow operations --workflow inventory --window 24h` for the last day. Omit `--workflow` for all workflows.

`POST /operations` (needs `workflow.run.get`) counts recent runs by workflow and state. Both fields are optional: `workflow` narrows to one name, and `window` is `1h`, `24h` (the default), `7d` or `30d`, by run creation time.

```http
POST /operations
{"window": "7d"}
```

```json
{
  "window": "7d",
  "as_of": "2026-01-15T18:00:00Z",
  "partial": false,
  "total": 3,
  "states": {"completed": 2, "failed": 1},
  "workflows": [
    {"workflow": "inventory", "total": 3, "states": {"completed": 2, "failed": 1},
     "last_run": "2026-01-15T17:42:10Z", "p50_ms": 820, "p95_ms": 2400}
  ]
}
```

- At most the 5,000 most recent runs in the window are counted. When there are more, `partial` is `true` and every number covers only those runs. Use a shorter window or name a workflow.
- `p50_ms` and `p95_ms` measure creation to end for finished runs, including time spent in waits, signals and approvals. They are omitted when no counted run has finished.
- The answer holds no run inputs or outputs.

## Mock steps in a simulation

In a `POST /simulate` request, supply `source`, `inputs` and a flat `mocks` object. Use the step ID for a standalone external action. For a remote action in a parallel step, join the step and child IDs with a dot. For a remote action in a `foreach` step, append a dot and the zero-based item index.

For example, this part of a request supplies a result for the `user` branch of `fetch`, the first iteration of `lookup`, and the decision for an approval named `review`.

```json
{
  "mocks": {
    "fetch.user": {"id": "u1"},
    "lookup.0": {"id": "u1"},
    "review": {"decision": "approve"}
  }
}
```

The key `fetch.user` is a single string. For an approval, supply only `decision`, with the value `approve` or `deny`. If the simulation reaches a step without a required mock, it stops with state `blocked` and reason `missing_mock`. A skipped step needs no mock.

When the catalog lists `draft_reads` and the step that blocked is a [supported read](#supported-reads), the last entry of `steps` also carries a `read_request`. It names the action and the arguments the step would send, fully resolved from your inputs, mocks, expressions and conditions.

```json
{"step": "who", "use": "lc", "state": "blocked", "reason": "missing_mock",
 "read_request": {"action": "entity.resolve",
                  "arguments": {"identifiers": [{"value": "alice@corp.example", "type": "email"}]}}}
```

For a built-in `sensor.get` step, `use` is `sensor.get` and so is `action`. A step the console cannot read live (a write, an unsupported action, or a step inside `parallel`, `foreach` or `subflow`) blocks the same way without a `read_request`. `POST /simulate` itself never performs the read or resolves a credential. [Live reads in a draft test](#test-a-draft-with-live-reads) use this field.

## Test a draft with live reads

A normal test uses a mock for each external step. When the catalog lists `draft_reads`, you can also test a draft with real data from your organization before you save or approve it.

| Choice | Version | Real calls | Whose access | Creates a run |
| --- | --- | --- | --- | --- |
| **Run test** | Your draft | None. Every external step uses a mock. | None | No |
| **Test with live reads**, **Run this node** | Your draft | Only [supported reads](#supported-reads), after you confirm. Writes still use mocks. | Yours, as the signed-in user | No |
| [**Preview**](data.md#preview-one-read) | The approved version | One read step | The policy's identity or connection credential | No |
| [**Start run**](triggers.md#manual-and-api-starts) | The approved version | Every step | The policy's identity | Yes, and it counts toward [monthly run limits](governance.md#monthly-run-limits) |

### Look up an email address from a previous step

The **Prepare** step produces one string. **Resolve identifiers** expects a list of objects, so put the reference in the `value` field of the first object. Replace the example address with an address you expect to find in your organization.

```json
{
  "schema": 1,
  "inputs": {},
  "steps": [
    {"id": "prepare", "use": "transform", "with": {"email": "alice@corp.example"}},
    {"id": "who", "use": "lc", "action": "entity.resolve",
     "with": {"identifiers": [{"type": "email", "value": "$prepare.email"}]}}
  ]
}
```

1. Run a normal test without a mock for `who`. **Waiting for mock data** means the simulator reached the lookup and needs a result. It has made no lookup yet.
2. Select **Test with live reads**. Review the request and confirm the lookup.
3. Check the live result for matches. An empty match list is a valid response. Check the address and the entities available in your organization.
4. To keep the result in the test itself, select **Use result as mock**. A normal test then uses it without another lookup.

To check one step, select it on the canvas and choose **Run this node**. The console reads that step live again, even when it already has a mock or a pinned output. Earlier steps keep their mocks and pinned outputs. The console performs any earlier supported reads that have neither. Nothing after the selected step is read.

To use the lookup's output in a later step, see [Use data from an earlier step](language.md#use-data-from-an-earlier-step-in-the-editor).

### Inspect a node's output

After a test, select a node on the canvas and choose **View output in Data**. The **Node output** view in the left Data panel shows its result as an expandable **Tree** or the complete **JSON**. Scroll inside the result to read long responses, or select **Copy JSON** to copy the whole output.

Use **Output from node** to inspect another node. The output you select stays visible when you select a different node on the graph, so you can read an earlier result while configuring the next step. Switch to **Available fields** to map a value into an input. A stale sample is labelled; a node without output shows an explanation instead of an empty JSON block.

### Live, mocked and simulated values

In **Available data**, a label on each step identifies the source of its values. A field preview can also carry an **Example** label.

| Label | The value came from |
| --- | --- |
| Live | A read made with your access |
| Mocked | A mock in the test |
| Test | The simulator, for example the output of a `transform` |
| Fixed | Values written in a transform |
| Declared | Fields from the workflow or action definition |
| Example | A built-in sample value that illustrates the field’s format |
| Replay | The selected replay |

To avoid repeating a live read while you edit later steps, select **Pin for this session** on a current live result. **Run test** and **Test with live reads** send it to the simulator as a temporary mock. A mock you enter yourself takes precedence. Select **Unpin** to stop reusing it.

Changing the step, an earlier step, an input or an earlier mock can mark a sample **Stale**. Stale samples no longer answer tests. Choose **Run this node** to refresh the live result. Leaving the editor or reloading clears the samples and pins.

The editor excludes results that use pins from test baselines and assistant requests. **Use result as mock** explicitly copies a result into the test, where you can review and save it.

### What a live read does and does not do

- **It runs only when you ask.** Every live read follows an explicit confirmation. Ordinary **Run test** stays fully simulated, and nothing is read when you open, edit or save a draft.
- **It uses your access.** The browser calls the LimaCharlie API as you, with your own permissions in the organization you are viewing. The workflow's policy, identity and connections are not used, and no new permission is needed. A read you are not allowed to make fails. Testing itself needs `workflow.set`, as for any simulation.
- **It changes nothing.** Only the [supported reads](#supported-reads) below are made. Writes, approvals and every other step still use mocks or wait for one. No run is created, nothing is saved, and the draft is not saved for you.
- **It is limited.** One selection makes at most 10 live reads. Each response is limited to 128 KiB. You can cancel a test in progress. If a read fails, the console shows the reason and does not retry it.
- **It follows the real path.** The simulator decides which steps run, with the live results in place of mocks, so conditions and branches behave as they would on that data.
- **It keeps results private.** The editor sends live results back to the simulator as temporary mocks so later steps can use them. Pinned outputs last only for your session, and leaving or reloading the editor clears them. They do not go into run history, saved tests or the [AI assistant](#turn-a-failed-test-into-a-regression-test). Only **Use result as mock** copies a result you have reviewed into the test, where it is handled like any mock you type. A result that looks like a credential is not shown or copied. Never keep personal data or secrets in a mock.

### Supported reads

The console can read the built-in `sensor.get` step and the following top-level `lc` actions.

| Product area | Actions |
| --- | --- |
| Entities | `entity.resolve`, `entity.search`, `entity.get`, `entity.sightings`, `entity.activity`, `entity.blast_radius` |
| Cloud Security | `cloud.finding.get`, `cloud.finding.list`, `cloud.graph.neighbors`, `cloud.asset.sensors` |
| Email Security | `email.message.get`, `email.message.list`, `email.message.similar`, `email.campaign.get`, `email.campaign.members`, `email.bulk.status` |
| Sensors | `sensor.search`, `sensor.online`, `sensor.tags.get`, `sensor.isolation.get` |
| Threat intelligence and lookups | `domain.details`, `insight.ioc.search`, `lookup.get` |
| Events and detections | `detection.get`, `detection.list`, `event.get`, `event.list` |
| Detection rules | `rule.get`, `rule.list` |

Use mocks for other external actions, including writes, HTTP requests, extension actions, connectors, `email.bulk.preview`, billable searches and replays, AI steps and tables. Reads inside `parallel`, `foreach` or `subflow` also require mocks.

## Turn a failed test into a regression test

After testing a draft, open the [AI assistant](language.md#edit-a-draft-with-the-ai-assistant). To use **Explain this failure** or **Suggest regression tests**, allow the assistant to see the last test's problems and step states. This option excludes input values, mocks, outputs, live reads, pinned results and inspected run values. Sharing the definition is a separate choice.

Choose **Validate and test** to check the suggested cases. You can save a case when it has an expectation, passes against the current draft and can run again in the Test tab. If you change the draft, check the cases again. Choose a suite and confirm to append the selected cases. The console keeps existing cases, gives duplicate names a number and stores the step states as a baseline. These cases stay in the browser until you share them.

## Try sample inputs before a change

Run `limacharlie workflow test --file wf.json --fixtures fixtures.json` to check expected outcomes. Use `limacharlie workflow impact --file wf.json --samples-file samples.json` for aggregate results. To sample detections locally instead, use `limacharlie workflow impact --file inventory.json --from-detections --since 7d --map sid=routing/sid`. This needs `insight.det.get` and samples up to 32 valid inputs. Use [historical simulation](#test-a-change-against-past-detections) to compare two versions over a scanned time range.

`POST /impact` simulates one source against 1 to 32 sample inputs and reports which paths they take. Use it to see the effect of a changed condition before you ask for approval. Nothing is saved or run, no external service is called and no table is read or written.

```http
POST /impact
{
  "source": "{\"schema\":1,\"inputs\":{\"score\":\"number\"},\"steps\":[{\"id\":\"check\",\"use\":\"branch\",\"when\":{\"expr\":\"input.score >= 50\"},\"then\":\"high\",\"else\":\"$end\"},{\"id\":\"high\",\"use\":\"transform\",\"with\":{\"priority\":\"high\"}}]}",
  "samples": {"0": {"score": 80}, "1": {"score": 10}}
}
```

```json
{
  "sha256": "<digest of the source>",
  "total": 2,
  "states": {"completed": 2},
  "steps": [
    {"step": "check", "use": "branch", "visited": 2, "skipped": 0, "blocked": 0,
     "branches": {"yes": 1, "no": 1}},
    {"step": "high", "use": "transform", "visited": 1, "skipped": 1, "blocked": 0}
  ],
  "results": [
    {"id": "0", "state": "completed"},
    {"id": "1", "state": "completed"}
  ]
}
```

- `samples` keys are your own labels, `"0"` to `"31"`. Each value holds the declared inputs.
- `mocks` is optional, works as in `POST /simulate` and is shared by all samples.
- A sample that could not finish has state `invalid`, `blocked` or `denied` with a `reason`, for example `missing_mock`. A blocked or denied result also names the `step`.
- `visited` counts an action as attempted, including the first one that blocked. It does not mean anything ran.
- The answer holds no inputs, mocks, arguments or outputs.
- It needs `workflow.set`, takes a body of up to 1 MiB and counts against the same rate limit as run starts. It is not retried for you.

The service does not collect samples. To test with real detections, read those you have access to with the Detections API, map each to the workflow's inputs yourself, and remove anything the workflow does not need. A set of samples shows only how those inputs behave, not how often a path will occur in production.

## Test a change against past detections

When the catalog lists `history`, open **Test** in the workflow editor and find **Test on past events**. Choose a rule by name or enter its YAML, then choose the stream and time range. The rule supplies the inputs. [Add mocks](#mock-steps-in-a-simulation) for the workflow steps that need them. Turn on **Compare with the approved version** to see which outcomes change and where the two paths first diverge.

Choose **Estimate cost** and check the event count and price before choosing **Run simulation**. Changing the source, mocks or scope requires another estimate. A partial result covers only the matches processed so far. The simulation does not trigger the actions, but scanning stored events can incur Replay charges.

A history simulation shows what a changed source would have done for the detections a D&R rule matched in the past. It runs the [Replay](../../5-integrations/services/replay.md) service over your stored events. Each time the rule's `start workflow` action names the workflow, the inputs it renders are simulated through a `candidate` source and, optionally, a `baseline` source such as the approved one. Nothing is started, no action is called and no table is read or written.

Through the API, add a `workflow_simulation` block to a [Replay request](../../5-integrations/services/replay.md#rest-api) sent to your organization's `replay` URL:

```json
{
  "oid": "<oid>",
  "rule_source": {"rule_name": "register-device"},
  "event_source": {"stream": "detect",
                   "sensor_events": {"start_time": 1765065600, "end_time": 1765670400}},
  "is_dry_run": true,
  "workflow_simulation": {
    "workflow": "inventory",
    "candidate": {"source": "<draft source>", "mocks": {"lookup": {"info": {"hostname": "test-host"}}, "send": {}}},
    "baseline": {"source": "<approved source>", "mocks": {"lookup": {"info": {"hostname": "test-host"}}, "send": {}}},
    "max_simulations": 20000,
    "samples": 2
  }
}
```

| Field | Rules |
| --- | --- |
| `workflow` | Only `start workflow` actions that name this workflow are simulated. Other workflows are only counted. |
| `candidate` | Required. The exact source and its [mocks](#mock-steps-in-a-simulation), at most 128 KiB of source |
| `baseline` | Optional, same shape. Normally the approved source. |
| `max_simulations` | Distinct inputs simulated per Replay shard, 1 to 100,000 (default 20,000). Repeated inputs are not simulated again. |
| `samples` | 0 to 3 references to past events per result bucket |

- Send it first with `is_dry_run: true` to get the cost estimate. The scan is billed as any Replay request. The answer to a dry run holds both digests and zero counts.
- It needs `workflow.set` on top of what Replay needs (`insight.evt.get` for stored events). `query` (LCQL) and `trace` are refused, and so are sources with errors. A source error answers `400` with its `sha256` and issues, and nothing is scanned.
- Mocks are static. Each read returns the same mocked output for every detection, so a branch on a read's output always takes the same way. Policy checks, start limits and endpoint load are not simulated.

This excerpt shows the aggregate results in the response’s `workflow_simulation` block.

```json
{
  "version": 1, "workflow": "inventory",
  "triggers": 1234, "simulated": 1234, "not_simulated": 0, "distinct_inputs": 310,
  "refused": {"inputs_missing": 3, "acl_restricted": 2},
  "other_workflows": 17,
  "candidate": {"sha256": "<digest>", "outcomes": {"completed": 1134, "blocked:missing_mock": 100},
                "steps": [{"step": "send", "use": "http.post", "kind": "write", "visited": 410, "mocked": 310, "blocked": {"missing_mock": 100}}]},
  "baseline": {"sha256": "<digest>", "outcomes": {"completed": 1234}, "steps": []},
  "comparison": {"same": 1134, "changed": 100,
                 "transitions": [{"from": "completed", "to": "blocked:missing_mock", "count": 100}],
                 "first_divergence": {"route": 70, "lookup": 30}},
  "samples": {"transition:completed>blocked:missing_mock": [{"detect_id": "<id>", "ts": 1765100000000}]},
  "partial": false
}
```

- `triggers` counts the rule's starts of this workflow whose inputs Replay could render and encode. `refused` counts those that would have failed before any run, by reason: `inputs_missing`, `inputs_ambiguous`, `inputs_too_large`, `inputs_too_complex`, `inputs_unsupported`, `inputs_render`, `inputs_unencodable` and `acl_restricted`.
- Use `workflow_simulation.refused` for the selected workflow. The general Replay counter `stats.n_workflow_refused` counts refusals across workflows while a rule renders inputs or checks access. The simulation also checks whether it can encode the inputs for a live start, so the two totals can differ. Both kinds of replay keep scanning after a refusal.
- `outcomes` keys are a state or a state with its reason, such as `blocked:missing_mock`. The `blocked` counts on individual steps also give the reasons. For each source they add up to `simulated`. `visited` on a write step counts the detections that would have attempted it.
- `comparison` counts inputs whose outcome or step path differs between the sources. `first_divergence` names the first step where they differ. Up to 256 transitions are listed, and the rest are summed in one `other` row.
- `samples` are references to past events (a detection ID or event ID and a time), never their content. The block holds no inputs, outputs, mocks or event values.
- `partial: true` means the counts are floors: some inputs were over `max_simulations`, or Replay stopped early. Narrow the window or the sensors and run it again.
- Check the source digests before comparing results. The same set of inputs can count once on each worker, so `distinct_inputs` is an upper bound.
- When Replay does not support history simulation, the answer has no `workflow_simulation` block. Do not read that as zero matches.

## Replay a run offline

With `limacharlie workflow run replay RUN_ID`, the service simulates the recorded run without calling its actions. Add `--file candidate.json` to try a different source.

Replay shows the path recorded by a finished or running workflow. It uses the stored transitions and original plan. It does not evaluate expressions on private inputs, make calls, resolve secrets or start a new run. It needs `workflow.run.get` and `workflow.set`.

```http
POST /runs/{run_id}/replay
{}
```

- To display the replay on an editor canvas, pass the exact executed `source`. A different source returns `409`.
- The answer has the shape of a simulation without input or output values. A run that has not completed shows where it stopped.
- Replay refuses custom mocks. To explore a different outcome or a changed draft, use `POST /simulate` with sample inputs. For a simulated action failure, set the mock to `{"$error":"action_failed"}`.

## Review a source before approval

Ask for review with `limacharlie workflow review request inventory --source-file inventory.json`. Use `limacharlie workflow review list inventory --source-file inventory.json` to read the discussion. The `review` commands also include `comment`, `resolve`, `withdraw`, `approve` and `changes`. Review the exact bytes before recording a decision.

A review is a discussion attached to one workflow name and one source digest. It records who asked, what was said and what a reviewer concluded.

!!! warning "A review approves nothing to run"
    Approving a review never writes or changes a policy, and a policy can be saved without any review. Only a policy that pins the digest allows the source to run.

| Call | Body | Permissions |
| --- | --- | --- |
| `POST /reviews/search` | `workflow`, `sha256` | `workflow.get` |
| `POST /reviews` | `workflow`, `sha256`, `action`, optional `message` and `thread` | `workflow.get`, `workflow.set` |
| `POST /reviews/decide` | `workflow`, `sha256`, `decision` (`approve` or `changes`), optional `message` | `workflow.get`, `workflow_policy.set` |

`action` is `request`, `comment`, `resolve` or `withdraw`.

```http
POST /reviews
{"workflow": "inventory", "sha256": "<digest>", "action": "request", "message": "Please check the new branch."}
```

```http
POST /reviews/decide
{"workflow": "inventory", "sha256": "<digest>", "decision": "changes", "message": "Narrow the condition."}
```

Each call returns the discussion:

```json
{
  "events": [
    {"id": "<event id>", "at": "2026-01-15T17:00:00Z", "actor": "user:<id>", "action": "request",
     "message": "Please check the new branch."}
  ],
  "partial": false
}
```

- A decision needs an open review. The requester cannot approve their own request, and only the requester can withdraw it.
- A `comment` needs a `message`. To reply, set `thread` to the `id` of the first comment of the thread. `resolve` takes that `thread`, and a resolved thread takes no more replies.
- A changed source has a new digest and starts with an empty discussion. The service does not check that a digest matches a stored source, so compare it with `limacharlie workflow digest` before you decide.
- A message is at most 2 KiB. Never write secrets in one. Messages that look like common credentials are refused, but this check cannot recognize every secret.
- Each digest holds up to 100 events, each organization can add up to 2,000 a day, and events are deleted after 90 days. Past a limit, new events are refused (`409`). Do not use reviews as your audit archive.
- Writes are not retried for you. If an answer is lost, read the discussion before sending again.

## Revisions and rollback

Use `limacharlie workflow revisions inventory` to list saved digests. Running `limacharlie workflow rollback inventory --sha256 DIGEST` restores a draft. Check the policy separately to see which version is live.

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
- Deleting a definition prevents new starts. Active runs keep a copy of the definition, but the runtime checks that the stored definition and policy still exist. Deleting either can block a run at its next authorization check. Wait for active runs to finish before deleting a definition.
- The console asks you to confirm the risk of interruption if it finds active runs or cannot check them. By default the policy stays in place. If you can read runs and read and delete policies, you can also select **Also delete this workflow's policy** when no active runs are found. The console deletes the definition first, then checks for active runs, a new definition with the same name and changes to the policy before deleting the policy. These are separate operations. If a check fails, the policy stays in place.
- An ended run and its history can be deleted 30 days after it ends. Idempotency keys and webhook delivery IDs are remembered only while the run is kept.
