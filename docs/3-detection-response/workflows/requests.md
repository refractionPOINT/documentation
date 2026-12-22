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

## Ask a question

Use a signal when the workflow needs a value and not a permission:

```python
answer = await w.signal("ask_owner", "owner_answer", timeout_s=86400)
```

The step returns the JSON value that was sent. The sender can send any value,
so pass it to an activity, where the input schema checks it. A signal does not
replace an approval. See [Send a signal](operations.md#send-a-signal).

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

The kind `message` carries a `text` that you write, for example a summary for
the tenant's on-call contact. It needs `run_id` and `text`, and `step` is
optional:

```bash
limacharlie --oid "$OID" extension request --name ext-feedback \
  --action send_notification \
  --data "{\"channel\": \"soc-lead\", \"workflow\": \"score-entity\", \"kind\": \"message\", \"run_id\": \"$RUN_ID\", \"text\": \"Host desk-42 was isolated.\"}"
```

- A channel takes a message only when its configuration sets
  `allow_workflow_text: true`. Every other channel refuses it with
  `CHANNEL_REFUSES_TEXT`, and nothing is sent. The fixed notices keep working
  either way.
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
