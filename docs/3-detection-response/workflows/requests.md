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
run ends `blocked`. If nobody answers in time, it ends `timed_out`. See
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
