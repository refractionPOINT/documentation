---
description: Ask a person to approve a change and say why, choose who may approve, remind and escalate, ask your own AI agent, and wait for an answer from a person or another system.
---

# People and external decisions

A workflow can wait up to 30 days for a person or another system. Nothing runs
while it waits. Raise [`limits.run_seconds`](governance.md#run-limits) for a
wait longer than 24 hours. A run that reaches `run_seconds` while it waits
ends then: a `NoAnswer` handler does not run, and what the run did stays done.

| You need | Use | Answered with |
| --- | --- | --- |
| A person's yes or no before a change | `w.approval` | **Approvals** in the console, or `run decide` |
| An answer with a value | `w.signal` | The console, `run signal` or the API |
| An answer from a system that knows only its own ID, such as a ticket number | `w.reference`, then `w.signal` | `POST /answers`, or a signed answer |
| A person to look at a run | A `notice` from the Feedback extension | Nothing to answer: the link opens the run |
| The opinion of an AI model on some data | `w.ask` | Your organization's AI agent |

## Ask for an approval

Use an approval for one change to another service:

```python
change = w.intent("suspend", "okta.suspend@1", connection="okta",
                  target=event["user_id"], args=event["request"],
                  operation_key=event["event_id"])
ok = await w.approval("ask", change, timeout_s=28800)
done = await w.effect("apply", change, approval=ok, timeout_s=10)
```

The step returns the approval, which the effect takes as `approval=`.
`ok["approved_by"]` lists all who approved, in the order of their votes,
each as `user:<user ID>` or `apikey:<key ID>`, never an email address. They
are the people that the run's history names for that decision, and whoever
may read the run's data may read them. A flow that reads a field the approval
doesn't have fails the build. Pass `ok` itself to `approval=`: an object that
the flow builds, a copy or one of its members fails the build too. Who denied
an approval is in the denial: see
[Continue after a denial or no answer](language.md#continue-after-a-denial-or-no-answer).

Let a wait end before the run does. A run ends after
[24 hours by default](governance.md#run-limits), whatever the `timeout_s` of its
steps, and then nothing in the flow handles that nobody answered. For a longer
wait, raise `run_seconds` in the policy.

The person sees the operation, the target, the arguments and the business key.
The approval is valid for this change in this run only. If they deny it, the
run ends `blocked`, and the same change is refused later in this run and in
the runs it starts. If nobody answers in time, it ends `timed_out`. To do
something else instead, such as telling a lead, see
[Continue after a denial or no answer](language.md#continue-after-a-denial-or-no-answer). See
[Approvals](operations.md#approvals) for how to decide and who can.

To need more than one person, set `quorum`, from 1 to 5:

```python
ok = await w.approval("ask", change, timeout_s=3600, quorum=2)
```

Each vote must come from a different person. One denial ends the approval.
An organization API key counts as a person of its own. So automation can give
one of the votes, and somebody who has both a login and an organization API
key with `workflow.approve` can vote twice. Give organization API keys
`workflow.approve` only when automation should approve, or name the people in
[`approvers`](#choose-who-may-approve).

A message about a pending approval, in chat or by email, does not decide it.
The person must use the console, the CLI or the API with their own account.

### Say why the run asks

The person sees what the change is. `reason` tells them why the run wants it:

```python
ok = await w.approval("ask", change, timeout_s=28800,
                      reason="Suspend {user}: {count} sign-ins from new countries in an hour.",
                      facts={"user": event["login"], "count": judged["count"]})
```

- `reason` is text in the code, at most 300 bytes. Values of the run come in
  only through `facts`: at most 8, each a text, a number or a boolean. Each
  fact has a `{place}` in the reason, and each place has a fact. Write `{{`
  and `}}` for braces. The build refuses anything else with `invalid_reason`.
- Workflows makes the text once, when it asks. A value is cut at 100 bytes and
  the whole text at 1,000. The console shows each value in quotes, apart from
  the author's words, so text from an event cannot pass for them.
- The reason is part of what the person approves. No message carries it: chat
  and email show only the fixed notice.
- `run approval` has it in `reason`: the `text`, and its `parts` in order. A
  part with a `name` is a value of the run. For people with
  `workflow.approve`, `run list` has the text in `pending_approvals`.
- In a test, `run.step("ask").approval_reason` is the text that the person reads.

### Choose who may approve

By default everybody with `workflow.approve` may decide; see
[Who can decide](operations.md#who-can-decide), which also says how to have a
second person look at each action. `approvers` in the policy narrows that to
named people:

```json
{"approvers": ["lead@example.com", "oncall@example.com",
  "key:0f1e2d3c4b5a69788796a5b4c3d2e1f00f1e2d3c4b5a69788796a5b4c3d2e1f0"]}
```

- An entry is a user's email address, or `key:<id>` for an API key of the
  organization, up to 32. Addresses match in any case. A user's address also
  covers the API keys of that user, so name a user's own key by the address.
- For `key:<id>`, run `limacharlie auth whoami` with that API key and use its
  `key_id`: `key:<key_id>`. `GET /v1/who` gives the same. `key_hash` from the
  list of API keys is another value: the policy takes it without a word, and
  that key can then never decide.
- To check an entry, open a waiting approval with that key or as that person:
  [`may_decide`](operations.md#whether-you-may-decide) says whether they may,
  and why not.
- The list only narrows. Each person still needs `workflow.approve`.
- Nothing checks the entries. A misspelled address, or a person without
  `workflow.approve`, cannot decide, and the approval runs out.
- It is a live control: a change needs no new release or review, and holds for
  approvals that wait already. A vote that was cast stays, also when its voter
  leaves the list.
- So whoever may write the policy (`workflow_policy.set`) administers the
  workflow: they can name themselves in `approvers`, and turn off the review
  of new releases. Give `workflow_policy.set` only to those who may decide
  that.
- A child run uses the list of its own policy. Without one, it uses the list
  of the nearest run above it that has one. Two lists are never joined, so a
  child's list can let in people whom the parent's list does not name.
- When the list has fewer entries than the approval needs votes, the step ends
  with `too_few_approvers`, and nobody is asked.
- Somebody not on the list is refused with `DECIDER_NOT_ALLOWED` and the
  `cannot_decide` reason `not_listed`. The approval's `deciders` lists who may
  decide, and the approval says
  [whether you may now, and if not, why](operations.md#whether-you-may-decide).
  `run list --waits-on caller` leaves out the approvals that are not yours.
- For a [restricted run](operations.md#restricted-runs), an approver also has
  to hold every scope of the run. Otherwise the decision is refused with
  `ACL_CONTENT_RESTRICTED`, so add the approvers to the scopes too.

```bash
limacharlie --oid "$OID" workflow policy update contain-host \
  --approver lead@example.com --approver oncall@example.com
```

`--approver` sets the whole list, and `--unset approvers` removes it.

In an organization that [Git Sync](../../5-integrations/extensions/limacharlie/git-sync.md#workflows)
manages, set `approvers` in the policy file in Git. The file in Git wins: a
list set with the CLI or in the console lasts only until the next pull writes
the policy again. Without the list, everybody with `workflow.approve` may decide
again.

`approvers` needs a recent client. Use version 5.25.0 or later of the Python
SDK and CLI, or go-limacharlie from commit `8ffd262` on. Version 5.24.0 and
earlier cannot write such a policy. A CLI built from the main branch between
the two can remove the list during a rollback without saying so, and
then everybody with `workflow.approve` may decide.

From 5.25.0 on, the CLI and the Python SDK never remove a field that
they do not know: a write that would is refused, names the field and says to
update. `limacharlie workflow save` reads the stored record first for this, so
it needs `workflow.get` too. go-limacharlie does the same from commit
`a9283f8` on, with `WorkflowLaterFieldsError`.

### Tell people an approval waits

The Feedback extension runs in the United States. A workflow in an
organization of another region that sends a message sends its contents to
the United States. See [Where data runs](index.md#where-data-runs).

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
  for a valid `monitor`. `approval_channel` sends these messages to another
  channel.
- It is a live setting: changing it in the policy needs no new release, and
  applies to runs already under way. A pause changes nothing here: the run
  waits all the same, and the message goes out.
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
- To tell people again, or to tell someone else later, see
  [Remind and escalate](#remind-and-escalate). Decide in the flow what
  happens when nobody answers in the end: see
  [Continue after a denial or no answer](language.md#continue-after-a-denial-or-no-answer).
- Each approval is in at most one message, and a replay sends none.
- A channel that refuses the message does not delay or fail the run. The
  rate limit of the other monitor messages applies.
- The target is the host name or target ID that the platform knows, never
  text from the flow. A host name can hold anything, so the extension
  rewrites it like [workflow text](#send-your-own-text).

### Remind and escalate

```json
{
  "approvers": ["oncall@example.com"],
  "monitor": {
    "approvals": true,
    "channel": "soc-alerts",
    "approval_channel": "soc-approvals",
    "approval_reminders_seconds": [3600, 14400],
    "approval_escalation": {"after_seconds": 28800, "channel": "soc-leads",
                            "approvers": ["lead@example.com"]}
  }
}
```

- `approval_channel` takes every message about approvals and questions.
  Without it they go to `channel`.
- `approval_reminders_seconds` are up to 5 times, in seconds after the
  request, each later than the one before. At each one, an approval that still
  waits is told again, with the reason `reminder`.
- `approval_escalation` tells its `channel` `after_seconds` after the request,
  with the reason `escalation`. Its `approvers` may decide from then on, along
  with the policy's `approvers`, whether or not the message went out. They
  need the policy's `approvers`: without that list, everybody may decide from
  the start.
- The policy write refuses reminders and an escalation without
  `approvals: true`, and escalation `approvers` without the policy's
  `approvers`. It does not compare the times with the approval's `timeout_s`:
  what falls due after the approval has ended is never sent. `workflow
  validate` and `workflow render` warn about it (`no_effect`), and about
  more votes than `approvers` has people, or a run limit that ends before
  a step stops waiting.
- `workflow policy update` has no options for reminders, the escalation or
  `questions`. Set them in the policy file, or pass the whole `monitor` with
  `policy update --file`.
- Each message goes out at most once, and only while the approval waits. While
  the policy is paused the run still waits, so reminders and the escalation
  go out. Disabling the policy, or turning `approvals` off, ends the reminders and the
  escalation of what waits.
- Reminders that fall due together, for example after an outage, are one
  message. An escalation replaces a reminder due at the same time in the same
  channel. A message leaves up to about 10 seconds after its time.
- A new time or channel holds for approvals that wait already, unless their
  first message went out before the policy had reminders or an escalation.

`questions` does for the waits of `w.signal` what `approvals` does for
approvals. It names up to 16 signals, and their messages have the reason
`question`:

```json
{"monitor": {"approvals": true, "questions": ["owner_answer"], "channel": "soc-alerts"}}
```

The message has fixed text: it does not show the question or the form of the
answer. Send the question itself with
[`notify.person@2`](#send-your-own-text) before the wait. `workflow validate`
and `workflow render` refuse a name in `questions` that no `w.signal` of
the flow waits for (`question_unknown`).

## Ask a question

Use a signal when the workflow needs a value and not a permission:

```python
answer = await w.signal("ask_owner", "owner_answer", timeout_s=28800)
```

The step returns an object with two fields:

- `value`: the JSON value that was sent, such as `answer["value"]["owner"]`.
- `answered_by`: who sent it, as `user:<user ID>` or `apikey:<key ID>`, or
  `None` when it came through the policy's
  [webhook secret](#answer-from-another-system), which proves only that the
  sender knows the secret. An answer of `null` has `value` `None` and still
  names who sent it.

A field of an output schema has one type, so a flow can't return
`answered_by` as it is when it may be `None`. Branch on it instead:

```python
if w.branch("nobody_named", answer["answered_by"] is None):
    who = "webhook"
else:
    who = answer["answered_by"]
```

A flow that reads any other field of `answer` fails the build. The sender can
send any value, so pass it to an activity, where the input schema checks it. A signal does not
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
    return {"state": update["value"].get("state", "")}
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
person with their own account.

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
    sent = await w.effect("notify", "notify.person@2", connection="feedback", target="soc-lead",
                          args={"channel": "soc-lead", "text": event["summary"]},
                          operation_key=event["detect_id"], timeout_s=30)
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

## Ask an AI agent

`w.ask` sends one question to an AI agent of your organization and gives the
flow an answer in the form of your schema. The question runs on the provider,
the API key and the model of an `ai_agent` record that you set up, never on
another one. Your provider bills you for it. LimaCharlie adds no charge for
the question.

```python
try:
    said = await w.ask("judge", "verdict", data={"host": event["hostname"], "command": event["command"]},
                       timeout_s=60, retry={"max_attempts": 3, "backoff_s": 5})
except Failed as failure:
    return {"verdict": "unsure", "why": failure.reason}
if w.branch("is_bad", said["verdict"] == "malicious"):
    ...
```

Declare the question in `workflow.toml`:

```toml
include = ["flow.py", "prompts/*.md", "schemas/*.json"]

[asks.verdict]
agent = "analyst"
instructions = "prompts/verdict.md"
answer = "schemas/verdict.json"
max_output_tokens = 400
```

- `agent` is a name of your own. The profile binds it to the record:
  `"agents": {"analyst": "soc-analyst"}`.
- `instructions` is a file of UTF-8 text, at most 16,384 bytes. Put what
  changes from run to run in `data`, never in the instructions.
- `answer` is a JSON schema of at most 8,192 bytes that describes an object.
  Every field is in `required`, a text has `maxLength` or `enum`, and a list
  has `maxItems`. Use `enum` for a value that a branch compares.
- `max_output_tokens` is 1 to 32,768. Both files must match `include`.
- `data` is an object of at most 65,536 bytes, and the answer has at most
  16,384. The model has no tools and does not remember earlier questions.
  `timeout_s` is 1 to 60, and 60 by default.

The policy allows the question:

```json
{
  "identity": "hive://secret/workflow-key",
  "operations": ["ai.ask@1"],
  "ai_agents": ["soc-analyst"],
  "limits": {"ai_tokens": 40000}
}
```

- The API key in `identity` needs `ai_agent.exec`.
- `limits.ai_tokens` is the most tokens that one run may use, up to
  2,147,483,647. The platform sets no cap of its own. Before a
  question goes out, Workflows sets aside one token for each byte that it
  sends (the instructions, the schema, the data and the record's own prompt),
  2,048 more, and `max_output_tokens`. It then corrects that with what the
  provider counted. A question that does not fit in what is left fails with
  `ai_limit_reached`, and nothing is sent. When the provider's count never
  comes, what was set aside stays used.
- Each job shows its last question in `ask`: the agent, the model that
  answered and the tokens it used. The run's events have one entry for every
  attempt that may have reached the provider, also one that failed or whose
  reply was lost. `estimated: true` says that the count is what Workflows set
  aside, because the provider's count never came. Neither holds the data, the
  instructions or the answer.
- `limacharlie workflow policy draft` writes these fields, with a limit that
  is enough to ask each question once. `limacharlie workflow validate` says
  what is missing.
- The release pins the record as it is then. When somebody changes the record
  in any way, tags and comment included, or recreates it, the next start makes
  a [new release](releases.md#when-to-write-the-policy-again). With
  `require_review` that release waits for its approval, so a reviewed workflow
  never runs on another model without a new review. A disabled record blocks
  the workflow until somebody enables it again. A run under way
  ends at the question with `agent_changed` or `agent_disabled`.

**The answer is data**, like the answer of an HTTP call. Your code decides
what to do with it. `data` can hold text that someone outside wrote, such as a
command line or an email subject, and that text can talk the model into an
answer. Say in the instructions that the data is untrusted, keep the choices
few, and put a `w.approval` before a change that hurts when the answer is
wrong. The [release review](releases.md#optional-review) lists the changes
that may depend on an answer in `ai_steps`, and each job and
[change](operations.md#see-what-a-run-changed) names its questions in
`ai_asks`.

| `reason` | What happened | Asked again |
| --- | --- | --- |
| `rate_limited` | The provider was busy for as long as the step could wait | Within the step's time, then with `retry` |
| `ai_unavailable` | The provider did not answer in time, or had an error | With `retry` |
| `ai_answer_invalid` | The answer does not fit the schema, also after the step [asked once more](#when-an-answer-does-not-fit) | With `retry` |
| `ai_answer_cut` | The answer reached `max_output_tokens` | No |
| `ai_refused` | The model declined to answer | No |
| `ai_request_refused` | The provider refused the request, for example for an unknown model, or the record names none | No |
| `ai_key_rejected` | The provider refused the record's key | No |
| `ai_limit_reached` | The run could pass `limits.ai_tokens`. Nothing was sent. | No |
| `agent_not_found`, `agent_disabled`, `agent_changed` | The record is gone, turned off, or not the one that the release pinned | No |
| `access_denied` | The identity lacks `ai_agent.exec` | No |

Every attempt uses tokens. `except Failed` takes each of these reasons, and
`except NoAnswer` a question that still got no answer after its retries. Write
one of them: a provider is sometimes down, and the run then fails. No test
asks a real model: `fakes.asks` answers the question, see
[Write a pytest test](testing.md#write-a-pytest-test).

### When an answer does not fit

Workflows checks every answer against your schema. Most AI providers hold
their model to the fields, the types and the values of an `enum`, but not to
`maxLength`, and some not to `maxItems`. So a model can write a text that is
too long. Workflows never cuts it. The step asks the model once more, and
tells it which field broke which limit.

- The second question uses your tokens like the first one, and counts toward
  `limits.ai_tokens`. It does not use up a `retry`, but it has to fit in the
  time of the same attempt.
- A step asks once more only once, also when it has a `retry`. The questions
  of later retries also tell the model what was wrong.
- When the second answer does not fit either, or when no tokens, no call or
  at most 10 seconds are left for it, the step ends with `ai_answer_invalid`.
  The run's history says which field broke which limit, for example "`/why`
  has 342 characters, and at most 300 are allowed", and never shows the
  answer itself.
- When the second question gets no answer for another reason, such as
  `rate_limited`, the step ends with that reason, and its detail in the
  history starts with "asked again because".
- In an `except Failed` handler, `failure.detail` stays the fixed sentence of
  the reason.

Leave room in your limits. Say in the instructions how long a text should
be, and set `maxLength` to about twice that: for a reason of about 300
characters, set 600. When you set `limits.ai_tokens`, leave room for the
second question.

## Private actions

No operation can reach a private network today, so the policy field
`private_actions` has no effect yet. An activity has no network access. Have a
system inside your network start the workflow or send it a signal.

## Callbacks

No operation uses callbacks today. The `callback` job state and the callback
endpoint exist for operations that will. To wait for another system, use a
signal.
