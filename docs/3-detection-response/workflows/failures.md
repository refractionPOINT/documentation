---
description: Catch a failed step with except Failed, do something else or tell someone, and know which failures no handler can catch.
---

# When a step fails

A step fails when the ticket system refuses a ticket, a sensor does not
exist, or an activity's code raises. Without a handler, the run ends
`failed` at that step. With `except Failed`, the flow does something else:
it opens a case instead, tells someone, or goes on without the missing
answer.

!!! warning "An unknown outcome is not a failure"
    When Workflows cannot know whether a write happened, no handler runs. A
    timeout, a 5xx or a lost connection after the request went out may
    have created the ticket. The run waits for a person, who checks the
    destination and [settles the step](operations.md#settle-it-as-applied-or-not-applied).
    If they answer `not_applied`, the handler runs then.
    So `except Failed` covers "refused" and "could not connect", not every
    outage. With an [`idempotency_header`](http.md#when-the-outcome-is-unknown)
    on the connection, Workflows sends the same request again for about 8
    minutes before a person decides.

## Example: open a ticket, or keep the work in LimaCharlie

The workflow opens a ticket in an outside system. When that system refuses
the ticket or cannot be reached, it opens a case and tells the SOC lead why:

```python
from limacharlie.workflow import workflow


@workflow
async def main(w, event):
    try:
        await w.effect("open_ticket", "http.send@1", connection="tickets", target=event["host"],
                       args={"method": "POST", "path": "/v2/tickets",
                             "json": {"title": event["title"], "host": event["host"]}},
                       operation_key=event["detect_id"], timeout_s=300)
    except Failed as failure:
        opened = await w.effect("open_case", "cases.create@2", connection="cases", target=event["host"],
                                args={"severity": "high", "summary": event["title"]}, timeout_s=30)
        await w.effect("tell_soc", "notify.person@2", connection="feedback", target="soc-lead",
                       args={"channel": "soc-lead", "text": failure.detail}, timeout_s=30)
        return {"tracked_in": "case", "case": opened["case_number"], "why": failure.reason}
    return {"tracked_in": "ticket"}
```

- `Failed` works without an import, like `Denied` and `NoAnswer`. Importing
  it from `limacharlie.workflow`, or writing `workflow.Failed`, works too.
- The handler is a path of the plan, like the handlers of
  [`Denied` and `NoAnswer`](language.md#continue-after-a-denial-or-no-answer).
  The reviewer and the canvas see it.
- The run ends `completed`, and the run list shows that it handled a failure.
- The case and the message have no `operation_key`, so each is done once per
  run, and a new run for the same detection opens its own case and sends its
  own message. For at most
  one case per detection, also across runs, use the detection ID instead.
  That key is then [shared](actions.md#business-keys-and-receipts) with
  every other workflow of the organization that opens a case through the
  same account: one that sends other content under it ends with
  `operation_conflict`.

## What the handler gets

`as failure` is optional: `except Failed:` works too. The name has a value
inside the handler only.

| Field | Content |
| --- | --- |
| `failure.step` | The ID of the step that failed |
| `failure.reason` | Its reason, such as `http_refused` or `sensor_not_found` |
| `failure.status` | The HTTP status that the service answered with, such as 500, also when `failure.reason` is `unknown`. It is 0 only when there was no answer. |
| `failure.detail` | One sentence of at most 256 bytes, the one the run page shows. Workflows writes it from the reason and the names in the plan, so it holds no text from the destination. Put this one in messages. |
| `failure.attempts` | The attempts the step made |
| `failure.get("response", {})` | For `http_refused`: the status and the kept body. This is the destination's text, under the same rules as an [`http.get@1` result](http.md#what-the-code-can-send). For `extension_refused`: `message`, the [extension's own words](extensions.md#when-a-call-is-refused). |
| `failure.get("merged_into", 0)` | For `case_merged` only: the case it was merged into |

Read `response` and `merged_into` with `.get`. Reading them directly fails
the build. The handler never gets the exception, the step's arguments, the
connection's credential or Secret names.

To act on one reason, branch on it:
`w.branch("gone", failure.reason == "sensor_not_found")`.

## What `except Failed` catches

`Failed` catches a step that is over, with nothing uncertain in it, for a
reason that no person decided. [Retries](language.md#retry) run first, and
the handler sees the last attempt's reason, once.

| Step | Reasons |
| --- | --- |
| `w.activity` | `user_error`, `import_error`, `timeout`, `oom`, `output_too_large`, `number_too_large`, `read_limit`, `lease_expired`, `infrastructure` |
| `w.read`, `w.effect` | Every [refusal](actions.md#when-a-destination-refuses) except `operation_conflict`; `not_sent`, `not_applied`, `send_window_passed`, `destination_busy`, `gateway_refused`, `request_refused`, `capacity_busy` |
| `w.read` | `unknown`, and `deadline` of the step |
| `w.ask` | What `w.read` catches, and the reasons of [Ask an AI agent](requests.md#ask-an-ai-agent) |
| `w.poll` | What `w.read` catches, and `not_ready` when the time ran out, unless an `except NoAnswer` comes first |
| Table steps, `w.reference` | `table_invalid`, `reference_in_use` |
| Any of them | `input_too_large` |
| `w.map`, `w.group`, `w.join`, `w.subflow` | `too_many_items`, `result_limit` of the map, `child_outcome` |

`not_applied` is a write whose outcome was unknown, until a person
[answered](operations.md#settle-it-as-applied-or-not-applied) that it did not
happen, or a check proved it. The handler then runs, if the run still has
time.

When Workflows sends a write again after a lost answer, and the service
refuses the second send, a 422 for example, that says nothing about the
first send. The step waits for a person, and the handler runs only after
they answer `not_applied`.

A read changes nothing, so a read that ends `unknown` is caught. A slow
service ends a read as `unknown` or as `deadline`, depending on timing, so a
read with `except Failed` and no `except NoAnswer` catches both. With both
handlers, `NoAnswer` keeps the timeouts. A write whose outcome is unknown is
never caught.

## What no handler catches

Any other reason ends the run as it does without a handler.

| What happened | What happens instead |
| --- | --- |
| A write may have happened: a timeout, 3xx, 408 or 5xx after sending, a lost connection, a refused resend | The step waits for a person (`needs_resolution`) |
| A person denied the change | `except Denied`, or `blocked`. Always `blocked` when the [policy no longer allows the run](operations.md#when-the-policy-changed-while-the-run-waited). |
| A person denied the same change earlier in the run (`denied_by_person`) | The run fails |
| A person denied, or cancelled a child, somewhere below a map, group or child | The run ends as it would without a handler. A parent cannot ask again for what a person refused in a child. |
| Nobody answered an approval, signal or collect, or a child timed out | `except NoAnswer`, or `timed_out` |
| The run was cancelled, reached its deadline, or lost a permission | The run ends |
| The deadline of a map, group or join | `timed_out`. Items may still be sending, so put the `try` inside the item. |
| The inputs of a `w.group` are too large | The group fails when it starts, before the step that the `try` holds. The run fails. |
| The flow is wrong: a missing field, an invalid key, an output that does not fit the schema | The run fails. Read an optional field with `.get("field", default)`. |
| An approval that was used up or expired (`approval_mismatch`), the run budget, missing evidence, a used operation key | `blocked` or failed |

## Rules

- A `try` holds exactly one awaited step: `w.activity`, `w.read`, `w.ask`,
  `w.effect`, `w.map`, `w.group`, `w.join`, `w.subflow`, `w.table_read`,
  `w.table_get`, `w.table_write`, `w.flags` or `w.reference`. Around any
  other step the build refuses `Failed` with `invalid_try`:
  - `w.approval`, `w.signal` and `w.collect` fail only by a denial or no
    answer, and those have their own handlers.
  - `w.claim` fails only on a limit.
  - `w.restore` must leave the run failed when the change was not undone.
  - `w.spawn` reports at its `w.join`, so put the `try` around the join.
- `else` and `finally` are refused. Steps after the `try` run on both paths.
- `return await` inside a `try` is refused too. Name the step inside the
  `try`, and return it after the `try`.
  For a cancelled run, use `w.on_cancel`.
- A handler may `return`, and its steps follow the usual rules. After the
  `try`, the step's name has a value only when every handler returns.
- A bare `raise` ends the function `failed` with the reason of the step that
  failed. It must be the last statement of the handler itself. Inside an
  `if` it is refused: return from the branch that goes on, and `raise` after
  it. `raise X` is refused.
- An effect in the handler with the same operation and the same
  `operation_key` as the step that failed, but another action, is refused
  with `reused_key`. A left-out key counts as `w.run_id`. One key names one
  action. Give the second action its own key, or send the same plan of
  `w.intent` again: after a
  [refusal with a reason](actions.md#business-keys-and-receipts), the key is
  free for the same change. The same goes for an effect in a function that
  the handler runs, when its key is made only of `config`, `trigger`,
  `w.run_id` and constants. Keys that differ in the code but are equal in the
  data are still blocked when the run sends.
- An approval covers one send. A handler that sends again with it is
  `blocked` with `approval_mismatch`. Ask for a new approval instead.
- Every step of a handler passes the policy, the budget and the approval
  rules like any other step. Declare and grant what it uses.
- A step that fails inside the handler ends the function with its own
  reason. The run page still shows the first failure as handled.

## Go on without an answer

A name has a value after the `try` only when every handler returns. To go
on with a default value, put the `try` in a function and run it with
`w.group`:

```python
from limacharlie.workflow import workflow


async def ask_reputation(w, alert):
    try:
        found = await w.read("reputation", "reputation",
                             args={"path": "/v1/ip/{ip}", "params": {"ip": alert["ip"]}},
                             timeout_s=120, retry={"max_attempts": 3, "backoff_s": 5})
    except Failed as failure:
        return {"known": False, "missing": failure.reason, "answer": {}}
    return {"known": True, "missing": "", "answer": found}


@workflow
async def main(w, alert):
    reputation = await w.group("ask_reputation", fn=ask_reputation, inputs=alert, timeout_s=600)
    verdict = await w.activity("decide", "decide", {"alert": alert, "reputation": reputation})
    opened = await w.effect("open_case", "cases.create@2", connection="cases", target=alert["host"],
                            args={"severity": verdict["severity"], "summary": verdict["summary"]},
                            timeout_s=30)
    return {"case": opened["case_number"], "with_reputation": reputation["known"]}
```

A read changes nothing, so this catches any outage of the reputation
service, and nothing can be done twice.

## Tell someone, and still fail the run

Containment that did not happen must not look fine. Tell someone, then
`raise`:

```python
from limacharlie.workflow import workflow


@workflow
async def main(w, event):
    isolate = w.intent("describe_isolation", "sensor.isolate@1", connection="lc", target=event["sid"],
                       args={"sid": event["sid"]}, operation_key=event["detect_id"])
    try:
        ok = await w.approval("ask", isolate, timeout_s=3600)
    except Denied:
        return {"result": "a person said no"}
    except NoAnswer:
        return {"result": "nobody answered"}
    try:
        await w.effect("isolate", isolate, approval=ok, timeout_s=60)
    except Failed as failure:
        await w.effect("page_on_call", "notify.person@2", connection="feedback", target="on-call",
                       args={"channel": "on-call", "text": failure.detail}, timeout_s=30)
        raise
    return {"result": "isolated"}
```

The run ends `failed`. Its `failed_at` and reason are those of `isolate`,
so the [policy alert](#when-nobody-wrote-a-handler) and every rule on
`workflow_run_failed` see that reason. A run that ended by `raise` cannot be
[recovered](operations.md#recover-a-failed-run) from its failed step,
because the handler already acted. Start a new run.

An offline sensor is not a failure: `sensor.isolate@1` succeeds, and the
sensor applies it when it reconnects.

## Maps, children and spawned steps

| Where | What happens |
| --- | --- |
| A `try` inside a map's function | The usual place. That item is `completed`, and its handler decides what it returns. |
| A `try` around `w.map(mode="all")` or `"quorum"` | The handler runs after every item has ended. Items that succeeded keep their effects. To know which ones failed, use `mode="settled"`. |
| `w.map(mode="settled")` | Unchanged. Failed items are values, the map does not fail, and they are not handled failures. |
| `w.spawn` | Put the `try` around its `w.join`. |
| A child workflow | The parent catches the child's failure as `child_outcome`, unless a person's denial or cancel ended it. |
| `raise` in a map's function or a child | That item or child fails, and the parent sees `child_outcome`. |
| A `try` inside a handler | Allowed. `raise` belongs to the innermost handler. |

## What people see

A run that handled a failure ends `completed`, not plain green:

- The run list says "completed, 1 failure handled", and can list only those
  runs (`run list --handled-failures`). The run has `handled_failures`: the
  `count`, and the `step_id`, `use` and
  `reason` of the first, with the `status` when an outside service's answer
  ended that step. A handler that ends in `raise` did not handle its
  failure, and is not counted. A child run counts its own.
- The canvas shows the failed step in amber, marked "failed, handled", with
  its reason, and the edge the run took says "if it fails".
- For an `http_refused` or `extension_refused`, `run io` shows what the
  service or the extension said, as the handler got it, when the policy
  allows [step values](data.md#step-values).
- In a test, a replay's trace and `run.step(id)`, the step is `failed` with
  its reason as `reason`, the branch `error`, and `failure` set to the
  reason. A read that got no answer in time is `timed_out`, with the branch
  `timed_out`. Without a handler, `branch` and `failure` are absent.
- The run's history event for that step says what the run did: it went on,
  so the event is `completed` with reason `error`, and `failure` has the
  reason.
- The handler's first step is `<step>_failed`, and a `raise` is
  `<step>_raise`.
- [Health](operations.md#numbers) counts these runs in
  `handled_failures_last_hour` and `handled_failures_last_day`, apart from
  `failures_last_hour` and `failures_last_day`.
- The [health event](operations.md#health-events) `workflow_failure_handled`
  goes once per run when it ends, with `state`, `failed_step`, `reason` and
  `count`. An event has no `use`, so `failed_step` is only the `step_id` of
  the run's `handled_failures`. One D&R rule on it covers every tenant.
- No policy alert is sent for a handled failure. The author decided what to
  do.
- A [capture](data.md#capture-evidence-deliberately) keeps the reason of the
  failed step, and a replay enters the handler with it. What the service said
  in an `http_refused` is kept as far as `capture_fields` names
  `<step>.status` and `<step>.json`, and the case of a `case_merged` when it
  names `<step>.merged_into`. Without them the replay is `incomplete` and
  names the step.

## When nobody wrote a handler

A failure that no handler catches ends the run. Two things report it:

- Every top-level run that ends `failed`, `timed_out` or `blocked` emits
  `workflow_run_failed` into the `deployment` stream, with no setting. A run
  that a person denied is [no failure](operations.md#a-run-that-a-person-denied)
  and emits nothing. A
  child's failure shows in its parent. A run whose action has an outcome that
  nobody knows has not failed: it emits `workflow_run_unclear`. A ready D&R
  rule on these and the other events is in
  [Hear about failures without a channel](operations.md#hear-about-failures-without-a-channel).
- With `monitor.failures` and `monitor.channel` in the policy, one message
  per failed run goes to a [Feedback](../../5-integrations/extensions/limacharlie/feedback.md)
  channel. The policy also needs `identity`, and
  `ext-feedback/send_notification` in `extensions`. The same channel hears
  when [a person has to settle an action](governance.md#when-a-person-has-to-settle-an-action).
  See [Monitors](governance.md#monitors-and-health-thresholds).

Set both the handler and the alert. The alert reports what no handler can
catch: a revoked permission, an unknown outcome, and a failure in the
handler itself. A denial by a person is
[no failure](operations.md#a-run-that-a-person-denied) and sends nothing:
handle it with `except Denied` where a handler can catch it. A denial below
a map, group or child, or one made after the policy changed, ends the run
`blocked` with `denied`, and no handler sees it. Find such runs with
`workflow run list --state blocked`. `limacharlie workflow init` writes
`deployment/grants.json`, a start for the policy with `monitor.failures`,
`monitor.approvals` and the Feedback grant. Set `identity` and `monitor.channel` in it, or delete
what you don't need: `workflow render` refuses the file while it still has
the placeholders. The console's activation form does not set an alert: a
workflow activated there tells nobody when a run fails until its policy has
`monitor.failures` and `monitor.channel`. In the console, **Settings** >
**Monitors** shows which workflows have alerts. Select a workflow there to turn
on **Alert on failed runs** and choose a **Notification channel (optional)**:
without a channel, no message goes out. A message goes out only when
the channel, the identity and the Feedback grant are all set, and Feedback can
deliver to the channel. Health has `failure_alert_configured` for it. That flag checks neither the secret that the identity names nor the output
behind the channel, so keep both in place: without them, no message goes out.
A D&R rule on
[`workflow_message_undelivered`](operations.md#when-a-message-to-somebody-is-lost)
tells you when an alert reached nobody.

The handler's own message has no rate limit: during an outage, it sends one
message per run. The policy alert has one.

## Test a handler

In pytest, make the step fail with a fake that raises a
[`Fault`](testing.md#write-a-pytest-test). `run.handled(id)` gives what the
handler got from that step, the fields of
[What the handler gets](#what-the-handler-gets), or `None` when no handler
took over. A handler that ends in `raise` took over too, so check
`run.state` as well. This tests the isolation example above:

```python
from limacharlie.workflow.testing import Fakes, Fault, project

wf = project(".")
EVENT = {"sid": "8f3c2a1e-0d4b-4c6e-9a7f-2b5d1e8c4f60", "detect_id": "d1"}


def gone(intent):
    raise Fault("failed", "sensor_not_found")


def test_failed_isolation_pages_and_fails():
    fakes = Fakes()
    fakes.approvals["ask"] = True
    fakes.effects["sensor.isolate@1"] = gone
    fakes.effects["notify.person@2"] = {"notification_id": "n1"}
    run = wf.run(inputs=EVENT, fakes=fakes)
    assert run.state == "failed", run
    assert run.handled("isolate")["reason"] == "sensor_not_found"
    assert run.ran("page_on_call")
```

Without the `raise`, `run.state` would be `completed`. `run.step("isolate")`
is `failed` with the reason `sensor_not_found` and the branch `error`. An
HTTP refusal can
carry its response:
`Fault("failed", "http_refused", response={"status": 422, "json": {"error": "closed project"}})`.
The handler reads it with `failure.get("response", {})`.

A JSON suite fails the step with an observation, and asserts the handler with
`handled`: `at` names the step that failed, and `equals` its reason, or
`null` when no handler took over. A handler that ends in `raise` took over
too:

```json
{"kind": "handled", "at": {"step_id": "open_ticket", "path": [], "attempt": 1}, "equals": "http_refused"}
```

`workflow test` and pytest name the `Failed` handlers that no test or suite
case ran, under "workflow handlers that no case ran". It is a note, and
fails nothing. See [Tests and local runs](testing.md).

## Older packages

To use `except Failed` in a workflow built before it existed, run
`limacharlie workflow lock --upgrade` with a current CLI and build it again.
Until then, the old package keeps running as it is.
