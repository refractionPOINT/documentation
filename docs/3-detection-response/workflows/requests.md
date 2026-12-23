---
description: Ask a person to approve a change, wait for an answer from a person or another system, and know what AI agents, private actions and callbacks can do today.
---

# People and external decisions

A workflow can wait up to 30 days for a person or another system. Nothing runs
while it waits. Raise [`limits.run_seconds`](governance.md#run-limits) for a
wait longer than 24 hours.

| You need | Use | Answered with |
| --- | --- | --- |
| A person's yes or no before a change | `w.approval` | **Approvals** in the console, or `run decide` |
| An answer with a value | `w.signal` | `run signal` or the API |
| An answer from a system that knows only its own ID, such as a ticket number | `w.reference`, then `w.signal` | `POST /answers`, or a signed answer |
| A person to look at a run | A `notice` from the Feedback extension | Nothing to answer: the link opens the run |

## Ask for an approval

Use an approval for one change to another service:

```python
change = w.intent("suspend", "okta.suspend@1", connection="okta",
                  target=event["user_id"], args=event["request"],
                  operation_key=event["event_id"])
ok = await w.approval("ask", change, timeout_s=86400)
done = await w.effect("apply", change, approval=ok, timeout_s=10)
```

The person sees the operation, the target, the arguments and the business key.
The approval is valid for this change in this run only. If they deny it, the
run ends `blocked`. If nobody answers in time, it ends `timed_out`. To do
something else instead, such as telling a lead, see
[Continue after a denial or no answer](language.md#continue-after-a-denial-or-no-answer). See
[Approvals](operations.md#approvals) for how to decide and who can.

A message about a pending approval, in chat or by email, does not decide it.
The person must use the console, the CLI or the API with their own account.

### Tell people an approval waits

An approval that nobody sees times out. Set `monitor.approvals: true` in the
policy, next to `monitor.failures`:

```json
{
  "identity": "hive://secret/wf-identity",
  "extensions": ["ext-feedback/send_notification"],
  "monitor": {"failures": true, "approvals": true, "channel": "soc-alerts"}
}
```

When a run starts to wait for an approval, the
[Feedback](../../5-integrations/extensions/limacharlie/feedback.md) extension
sends a message to `monitor.channel`, by Slack, email, Telegram or Microsoft
Teams, with the kind `approval` of
[`send_notification`](../../5-integrations/extensions/limacharlie/feedback.md#send_notification-parameters).
The message shows the action, such as "Isolate a sensor", the sensor's
name (or its ID), how many approvals wait, and when the first one expires.
None of it is the author's text, and it never holds the action's arguments
or the run's inputs. Its one link opens the run in the
console. It has no buttons: the person decides in the console, where their
own `workflow.approve` permission is checked. The chat account is not a
LimaCharlie user, so nobody can decide from the chat.

- `approvals` is off when it is absent or `false`. It uses the same
  `channel`, `identity` and grant as `failures`, and is enough on its own
  for a valid `monitor`.
- It is a live setting: changing it in the policy needs no new release, and
  applies to runs already under way. A paused policy sends no message.
- Without a `channel`, there is no message. Workflows still records a
  `workflow_monitor_alert` event and a monitor entry with the reason
  `approval`.
- A channel that refuses or does not answer never delays or fails the run.
- Without it, nobody is told, and the console says "nobody is told when
  this waits for approval".
- Approvals in a map, a group or a child run count too. For a child run, the
  child's own policy decides when it sets `approvals`. Otherwise the nearest
  run above it that sets it decides.
- Approvals under the same deciding policy, in one tree of runs, that start
  to wait within 10 seconds send one message with their count. Its link
  opens the run that asks, or the nearest run that lists them all.
- An approval that was answered, expired or cancelled before the message
  leaves is not counted. When none is left, no message goes out.
- Right before the message goes out, Workflows checks the run, the runs
  above it and each approval again. A run that was stopped sends nothing. When
  one of the approvals ends before the message could go out, the message is
  made again without it.
- There are no reminders. Decide in the flow what happens when nobody
  answers: see [Continue after a denial or no answer](language.md#continue-after-a-denial-or-no-answer).
- Each approval is in at most one message, and a replay sends none.
- A channel that refuses the message does not delay or fail the run. The
  rate limit of the other monitor messages applies.
- The target is the host name or target ID that the platform knows, never
  text from the flow. A host name can hold anything, so the extension
  rewrites it like [workflow text](#send-your-own-text).

## Ask a question

Use a signal when the workflow needs a value and not a permission:

```python
answer = await w.signal("ask_owner", "owner_answer", timeout_s=86400)
```

The step returns the JSON value that was sent. The sender can send any value,
so pass it to an activity, where the input schema checks it. A signal does not
replace an approval. See [Send a signal](operations.md#send-a-signal).

## Answer from another system

A ticket system knows its ticket number, not a run ID or a job ID. When one
workflow opens tickets for hundreds of tenants, the ticket system cannot
look up which run waits for which ticket. Bind the ticket number to the run
with `w.reference`, then wait with `w.signal`. The ticket system answers by
that number:

```python
from limacharlie.workflow import workflow


@workflow
async def main(w, event):
    await w.reference("link_ticket", "ticket", event["ticket"])
    try:
        update = await w.signal("wait_ticket", "ticket_update", timeout_s=14400)
    except NoAnswer:
        return {"state": "no update"}
    return {"state": update.get("state", "")}
```

`await w.reference(id, kind, value)`, or with `kind=` and `value=`, binds
the workflow, `kind` and `value` to this run. It does not wait and takes no
`timeout_s` or `retry`. It needs nothing in `workflow.toml`.

- `kind` is fixed text in the code, because an answer names it. A computed
  kind fails the build with `invalid_reference`.
- `value` is 1 to 256 bytes with no control character. A constant that
  breaks this fails the build with `invalid_reference`. A computed value that
  breaks it fails the step with `invalid_input`.
- A run binds at most 32 references.
- In a `w.map` item, the reference binds that item: an answer reaches the
  item's next `w.signal` of that name. Two items with two tickets never take
  each other's answers.
- If another live run holds the same reference, the step fails with
  `reference_in_use`, and so does the run. Running the same step again binds
  nothing new.
- The binding ends with the run.
- A job that waits in `w.signal` lists `reference_kinds`, the fixed kinds
  its line bound. An answer to any of them reaches that wait. The values are
  run data: see them with `run io` on the `w.reference` step, where the
  policy lets you inspect values.
- To continue when another run holds the reference, put `w.reference` in a
  `try` with `except Failed`: the handler gets `reference_in_use`. A `try`
  around it with only `except NoAnswer` or `except Denied` fails the build
  with `invalid_try`: a reference never waits for an answer.

The other system answers with an API key that has `workflow.run.get` and
`workflow.exec`, the permissions of a signal:

```bash
echo '{"state": "resolved"}' > reply.json
limacharlie --oid "$OID" workflow run answer --workflow ticket-sync --kind ticket \
  --reference T-17 --name ticket_update --value-file reply.json
```

The command makes an idempotency key and prints it before it sends, unless
you give `--idempotency-key`. When no step waits for the name yet, the
receipt has `kept: true`, and the command says so. With the API, it is
`POST /answers`:

```bash
curl -s -X POST "https://api.limacharlie.io/v1/workflows/$OID/answers" \
  -H "Authorization: Bearer $JWT" -H "Content-Type: application/json" \
  -d '{"workflow": "ticket-sync", "kind": "ticket", "reference": "T-17",
       "name": "ticket_update", "value": {"state": "resolved"},
       "idempotency_key": "T-17-resolved-1"}'
```

`name` is the name in `w.signal`. `value` is any JSON value up to 64 KiB.
The same idempotency key with the same answer is taken once.

A system without a LimaCharlie key signs the answer with the policy's
[webhook secret](triggers.md#signed-webhooks) instead.
`POST /v1/workflows/{oid}/answers/webhook` takes the answer itself as the
body: one JSON value of at most 64 KiB, `Content-Type: application/json`, no
compression and no query string. Send these headers once each:

| Header | Value |
| --- | --- |
| `X-Workflow-Timestamp` | Unix seconds, within 300 seconds of the current time |
| `X-Workflow-Id` | A delivery ID, 1 to 128 of `A-Z a-z 0-9 _ -`. It is also the idempotency key. |
| `X-Workflow-Slug` | The workflow |
| `X-Workflow-Kind` | The `kind` the workflow bound |
| `X-Workflow-Reference` | The `value` the workflow bound, with no leading or trailing space or tab |
| `X-Workflow-Signal` | The name of the wait |
| `X-Workflow-Signature` | The lowercase hex HMAC-SHA256, keyed by the secret, of the string below |

```text
a1.<ts>.<oid>.<len(workflow)>:<workflow>.<len(id)>:<id>.<len(kind)>:<kind>.<len(reference)>:<reference>.<len(signal)>:<signal>.<body>
```

`len(x)` is the UTF-8 byte length in decimal, and `body` the exact request
bytes. The prefix `a1` differs from the `v2` of a signed start, so a signed
start can never be used as an answer, and an answer never as a start.

The CLI has no command for a signed answer. In Python, `answer_headers(...)`
from `limacharlie.sdk.workflows` signs an answer without sending it, and
`Workflows.answer_webhook(...)` sends one.

**When nothing waits.** The permission or signature is checked first. Then
an unknown reference, a run that ended, a name the run does not wait for
and an answer already taken all get the same `404 NO_SUCH_WAIT`, so a guess
learns nothing. [Health](operations.md#numbers) counts them as
`unmatched_answers_last_hour`.

**When the answer is early.** An answer that arrives after `w.reference` ran,
while a wait of that name is still ahead in the run, is kept for that wait,
as an [early signal](operations.md#send-a-signal-before-the-wait). Its
receipt then has `kept: true`. An answer that arrives before `w.reference`
ran gets the 404: let the other system retry it.

To test it, a JSON suite gives the `w.signal` step its answer as a `signal`
observation. A `reference` observation with
`{"status": "failed", "code": "reference_in_use"}` tests a reference that
another run holds.

**What it cannot do.** An answer never decides an approval: that needs a
person with their own account. An answer is a signal, so once the run uses
an answer sent with your key, [you cannot approve](operations.md#who-can-decide)
the run's changes.

## Ask someone to look at a run

The [Feedback](../../5-integrations/extensions/limacharlie/feedback.md)
extension's `send_notification` action sends a message about a run to one of
its Slack, Telegram, Microsoft Teams or email channels. The kind `notice` asks
someone to look at a run:

```bash
limacharlie --oid "$OID" extension request --name ext-feedback \
  --action send_notification \
  --data "{\"channel\": \"slack-ops\", \"workflow\": \"score-entity\", \"kind\": \"notice\", \"run_id\": \"$RUN_ID\"}"
```

- `run_id` is required. `step` is optional, and the message shows it.
- The text is fixed: "A workflow run asks you to look at it". Its one link,
  **Open in LimaCharlie**, opens the run in the console.
- A `notice` takes no text or link of your own: any other field is refused,
  and so is a `web` channel. To send your own text, use the kind `message`
  below.
- Nobody can answer or decide from the message. Approvals and signals are
  answered in the console, the CLI or the API.

The caller needs `ext.request`, and the organization needs the Feedback
extension with that channel.

A workflow sends the same notice itself with
[`notify.person@1`](actions.md#notify-a-person).

### Send your own text

A fixed notice tells people only to open the run. For an MSSP, the tenant's
on-call contact often needs one line they can act on without logging in,
such as which host was isolated. `notify.person@2` sends a `text` that the
workflow writes:

```python
from limacharlie.workflow import workflow


@workflow
async def main(w, event):
    tell = w.intent("tell", "notify.person@2", connection="feedback", target="soc-lead",
                    args={"channel": "soc-lead", "text": event["summary"]},
                    operation_key=event["detect_id"])
    sent = await w.effect("notify", tell, timeout_s=30)
    return sent
```

```toml
effects = ["notify.person@2"]

[connections.feedback]
adapter = "feedback@1"
operations = ["notify.person@2"]
```

Grant `ext-feedback/send_notification` in the policy's `extensions`, and
give the identity `ext.request`. The result is `notification_id`. A channel
that does not allow text refuses the step with `channel_refuses_text`. An
older Feedback extension refuses it with `request_refused`. A lost reply is
never sent again: the step waits for a person, who checks the channel and
[reconciles the step](operations.md#reconcile-an-unknown-write). A test
report shows the step's `message`, the text as people will read it, next to
the text the code wrote.

Outside a workflow, the kind `message` of `extension request` does the
same. It needs `run_id` and `text`, and `step` is optional:

```bash
limacharlie --oid "$OID" extension request --name ext-feedback \
  --action send_notification \
  --data "{\"channel\": \"soc-lead\", \"workflow\": \"score-entity\", \"kind\": \"message\", \"run_id\": \"$RUN_ID\", \"text\": \"Host desk-42 was isolated.\"}"
```

- A channel takes a message only when its configuration sets
  `allow_workflow_text: true`. Every other channel refuses it with
  `CHANNEL_REFUSES_TEXT`, and nothing is sent. The fixed notices keep working
  either way. Allow it on a new channel or an existing one, and take it back
  with `--no-allow-workflow-text`:

    ```bash
    limacharlie --oid "$OID" feedback channel add --name ops-slack --type slack \
      --output-name slack-soc --allow-workflow-text
    limacharlie --oid "$OID" feedback channel update --name ops-slack --allow-workflow-text
    ```

- `text` is plain text of 1 to 1,000 characters. A text with no visible
  character is refused.
- The message starts with "Written by the workflow *name*, not by
  LimaCharlie", then the text, then the one link to the run.
- No link, domain, IP address or mention in the text can be clicked or
  notifies anyone. The extension rewrites them: `https://evil.example` becomes
  `hxxps://evil[.]example`, `10.0.0.5` becomes `10[.]0[.]0[.]5` and `@here`
  becomes `[@]here`. Hidden characters are removed.
- Mail apps can still link phone numbers, street addresses and dates by
  themselves.
- An error that starts with `failed to send` may still have reached people.
  It is not sent again.

## AI answers

No operation can ask an AI agent today, so the policy fields `ai_agents`,
`ai_max_steps` and `ai_max_budget_usd` have no effect yet. To use the answer of
a model, have your own agent start the workflow with its answer as input, or
send it as a signal. Check the answer in an activity before you act on it, and
keep an approval in front of the change.

## Private actions

No operation can reach a private network today, so the policy field
`private_actions` has no effect yet. An activity has no network access. Have a
system inside your network start the workflow or send it a signal.

## Callbacks

No operation uses callbacks today. The `callback` job state and the callback
endpoint exist for operations that will. To wait for another system, use a
signal.
