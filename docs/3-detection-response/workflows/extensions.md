---
description: Call an action of any extension the organization is subscribed to, as a read that may run again or as a request sent once, with Secrets, approvals and clear refusals.
---

# Call an extension

A workflow can call an action of any extension that its organization is
subscribed to, also one that the organization or a partner wrote. Use
`extension.read@1` for an action that only reads, and `extension.request@1`
for any other. The step names the extension and the action, and `data` holds
the action's parameters, in the extension's own form.

Where LimaCharlie has an operation of its own, such as `cases.create@2` or
`notify.person@2`, use that operation instead. See
[Actions that no workflow may call](#actions-that-no-workflow-may-call).

## Example: open a ticket once per alert

The workflow looks for an open ticket on the host. When there is none, it
opens one, keyed by the alert's ID, so a second run for the same alert opens
no second ticket:

```python
from limacharlie.workflow import Failed, workflow


@workflow
async def main(w, alert):
    found = await w.read("find_ticket", "open_ticket",
                         args={"extension": "ext-servicedesk", "action": "find_ticket",
                               "data": {"host": alert["host"]}},
                         timeout_s=40)
    if w.branch("already_open", found.get("data", {}).get("number", "") != ""):
        return {"ticket": found.get("data", {}).get("number", ""), "why": "already open"}
    try:
        made = await w.effect("create_ticket", "extension.request@1", connection="lc", target=alert["host"],
                              args={"extension": "ext-servicedesk", "action": "create_ticket",
                                    "data": {"summary": alert["summary"], "host": alert["host"],
                                             "api_key": "hive://secret/servicedesk"}},
                              operation_key=alert["detect_id"], timeout_s=160)
    except Failed as failure:
        return {"ticket": "", "why": failure.get("response", {}).get("message", "")}
    return {"ticket": made.get("data", {}).get("number", ""), "why": ""}
```

`ext-servicedesk` stands for any extension. Its `find_ticket` action is
marked as one that only reads, and `api_key` is a parameter that it declares
as a [secret](#secrets).

```toml
effects = ["extension.request@1"]

[connections.lc]
adapter = "lc@1"
operations = ["extension.read@1", "extension.request@1"]

[reads.open_ticket]
operation = "extension.read@1"
binding = "lc"
projection = ["/data/number"]
max_calls = 1
```

The policy grants each action:

```json
{
  "identity": "hive://secret/wf-identity",
  "extensions": ["ext-servicedesk/find_ticket", "ext-servicedesk/create_ticket"]
}
```

- When the extension says that it did nothing, the step fails with
  `extension_refused`, and `failure.get("response", {}).get("message", "")`
  has the extension's own words, in at most 1,024 bytes. Treat them as text
  from outside.
- The answer's fields can change with the extension, so read them with
  `.get` and a default.

## Grant the calls

- The policy's `identity` needs the permission `ext.request`.
- The policy's `extensions` lists each action that the workflow calls,
  written out as `ext-servicedesk/create_ticket`. A name with a wildcard is
  refused.
- The organization has to be subscribed to the extension. With
  configuration as code, put the subscription before the policy: a release
  that names an action the organization cannot call is refused with
  `REFERENCE_INVALID` on `extensions`.

**The extension acts with its own key.** The policy's identity decides only
that the workflow may ask. What the extension then does, it does with the
permissions it got when the organization subscribed to it, and those can be
more than the identity's. So an entry in `extensions` grants what the action
can do, not only the call.

## Read or request

**`extension.read@1`** calls an action that the extension marks as one that
only reads (`is_read_only` in its request schema). It is a read like any
other: the flow lists it under `[reads]` with a `projection`, code can ask it,
and it goes out again when no answer came. An action without the mark ends
`extension_not_read_only`: call it with `extension.request@1`. LimaCharlie
checks the mark at the release and again before each try.

**`extension.request@1`** calls any other action, **once**. Nothing repeats
it. When no answer says how it ended, the step waits for a person with
`outcome_unknown`. That person asks the extension's side what happened, and
[settles the step](operations.md#reconcile-an-unknown-write). The extension
keeps no receipt that Workflows could look up.

**Applied means accepted.** An extension can answer first and work on, or go
on in a request that it sends to itself later. The step ends with the first
answer. What came of the rest is in the extension's own reports.

A read has 30 seconds for one call, and a request 150 seconds. A step
without `timeout_s` has 10 seconds more: 40 for a read and 160 for a request.

## What the code names

`extension` and `action` are text in quotes. A value of the run in their
place does not build (`invalid_extension_call`). `data` can come from the run,
whole or in part. When it comes whole, the build and the release cannot check
its names, and the reviewer sees `run_chooses`.

An activity's code can call `ctx.read` with `extension.read@1` too. The read's
entry in `workflow.toml` then lists the actions that the code may ask, at
most 16:

```toml
[reads.ticket_lookup]
operation = "extension.read@1"
binding = "lc"
projection = ["/data/number", "/data/status"]
extensions = ["ext-servicedesk/find_ticket"]
```

An activity sends at most 8 KiB of `data`. The code of an activity cannot
call an action whose parameters must be text in quotes; see
[Actions that need an approval](#actions-that-need-an-approval).

## Business keys

The `operation_key` counts for one action of one extension in one workflow.
So an alert's ID can be the key of a ticket in two services. The same key
with the same data is not sent twice, in any run of the workflow, and with
other data the step ends `operation_conflict`. The extension does not get the
key. A key is free again when the action was surely not done. Without a key,
the action is done once per run; see
[Business keys and receipts](actions.md#business-keys-and-receipts).

## Actions that need an approval

Some actions can do what a native operation does only with an approval, so
they need one too. Describe the call with `w.intent`, ask, then send it:

```python
plan = w.intent("suspend", "extension.request@1", connection="lc", target=alert["login"],
                args={"extension": "ext-okta", "action": "suspend_user", "data": {"login": alert["login"]}},
                operation_key=alert["detect_id"])
ok = await w.approval("ask", plan, timeout_s=3600)
done = await w.effect("apply", plan, approval=ok, timeout_s=160)
```

The one-call `w.effect` of such an action does not build. The person who
approves sees all of `data`, with the names of the Secrets in it. A denial or
no answer ends the run unless the flow
[handles it](language.md#continue-after-a-denial-or-no-answer).

These actions need an approval. The build names any other action that needs
one.

| Extension | Actions |
| --- | --- |
| `limacharlie-cli` | All |
| `ext-git-sync` | `apply` |
| `ext-reliable-tasking` | `task` |
| `ext-velociraptor` | `collect` |
| `ext-okta` | `api_call`, `deactivate_user`, `suspend_user` |
| `ext-microsoft-response` | `api_call`, `disable_user`, `isolate_machine`, `wipe_device` |
| `ext-sentinelone` | `api_call`, `isolate_agent` |
| `ext-cloudflare` | `api_call`, `move_email_message`, `move_email_messages` |
| `ext-email-security` | `move_to_spam`, `quarantine_campaign`, `quarantine_message`, `trash_campaign`, `trash_message` |
| `ext-cases` | `edit_note` |
| `ext-cloud-cli` | `run`, with the `tool` `az`, `m365` or `okta` |

- Some parameters decide what runs and what it may do, so they must be text
  in quotes: `tool` of `run` of `ext-cloud-cli`, and `name` and `credentials`
  of `run_playbook` of `ext-playbook`, which needs no approval. The code of
  an activity cannot call these two actions.
- An extension that the organization wrote itself is not in the table,
  whatever it does. The reviewer of the release sees each action, and you can
  put a `w.approval` before any call.
- When an action is added to the table, it needs an approval from then on,
  also in releases that exist. A step without one then ends, and nothing is
  sent.

## Actions that no workflow may call

- Actions that act as the person who asks (`is_impersonated`): no person asks
  in a workflow. Among them are all actions of `ext-infrastructure`; those of
  `ext-mitigation` except `activate_own_draft`; those of `ext-email-security`
  on messages, samples, campaigns and feedback; `find_hosts` and
  `get_hash_data` of `binlib`; `run_varist_scan` of `ext-varist`; and the
  observation actions of `ext-app-control`. They end
  `extension_impersonated`.
- Actions for many organizations at once, such as `fleet_summary` of
  `ext-deception`. They end `extension_fleet_action`.
- Actions that LimaCharlie does with an operation of its own. They end
  `extension_use_operation`, and the build names the operation to use.
  Of `ext-cases`, these are `create_case` and `ingest_detection`
  (`cases.create@2`), `add_case_note` (`cases.note@2`), `update_case`
  (`cases.update@2`), `get_create_case_receipt` (`cases.receipt@2`) and
  `get_case_note_receipt` (`cases.note_receipt@2`). Its other actions are
  not refused, and `edit_note` needs an approval. All actions of
  `ext-feedback` are refused, for `notify.person@2`. The operation keeps a
  case exactly once and shows a reviewer what it does, which a call of the
  extension cannot.

## Secrets

A parameter that the extension declares as a
[secret](../../6-developer-guide/extensions/schema-data-types.md#secrets)
takes only a reference, `hive://secret/<name>`, as the whole value or as the
texts of a list. LimaCharlie puts the value in its place, so neither the
workflow nor the run's history ever has it. Write the reference as text in
quotes.

- A reference that comes from the run is refused with
  `extension_secret_refused`. So are a reference in any other parameter, a
  value where a reference belongs, and a secret inside an object.
- A credential written out in the code does not build, and neither does a
  text with a reference somewhere inside it: nothing would put the value
  there.
- A credential that the run holds is not sent (`credential_in_data`).
- Saving the policy gives the warning `secret_unreadable` with `field`
  `extensions` when a Secret that the calls name is missing, disabled or
  expired. See [Warnings on a policy that is taken](releases.md#warnings-on-a-policy-that-is-taken).
- A Secret with an access tag that keeps it from the policy's identity ends
  the step `access_denied`, and one that does not exist `invalid_request`.

## The answer

| Field | Content |
| --- | --- |
| `data` | What the extension answered, in its own form |
| `omitted` | Why `data` is missing: `too_large`, `too_deep` or `inexact_number`. The action was done all the same. |
| `withheld_fields`, `withheld_more` | What looks like a credential and was left out; see [Fields that hold credentials](http.md#fields-that-hold-credentials) |

- `projection`, in a read or in the `w.effect` of a request, names the
  members that the flow gets.
- An answer over 256 KiB is `too_large`. So is one over 64 KiB, counted
  differently for the two operations. For a read, only what its `projection`
  names counts. For a request, the whole answer counts, because Workflows
  keeps it for the `operation_key` and another step with that key can name
  other members. A `projection` does not make it smaller.
- More than 32 levels is `too_deep`. A whole number above 2^53 is
  `inexact_number`, because it would change on its way; an extension gives
  such an ID as text.
- The answer is text from outside, like that of `http.send@1`. It is marked
  so for an AI.
- The run, and whatever shows its values, then counts as content of every
  access tag that the identity holds, also when the extension refused.
  Nobody can tell from outside what restricted content an answer has.

## When a call is refused

The step ends with one of these reasons. Except for `extension_refused`,
nothing reached the extension.

| Reason | Meaning |
| --- | --- |
| `extension_refused` | The extension says that it did nothing. `response.message` has its words. |
| `extension_not_found` | The organization is not subscribed to such an extension, or the extension was deleted. |
| `extension_action_unknown` | The extension has no such action any more. |
| `extension_parameter_unknown` | The action has no such parameter, or lacks one that it needs. |
| `extension_secret_refused` | A parameter has a Secret where none may be, or lacks its reference; see [Secrets](#secrets). |
| `extension_not_read_only` | `extension.read@1` only: the extension does not mark the action as one that only reads. |
| `extension_impersonated` | The action acts as the person who asks. |
| `extension_fleet_action` | The action is for many organizations at once. |
| `extension_use_operation` | LimaCharlie does this with an operation of its own: rebuild the workflow with it. |
| `extension_misconfigured` | The extension is not set up for this region, or its configuration in this organization names something that is not there. |
| `extension_not_reached` | The extension could not be reached, or LimaCharlie could not check or prepare the call just then. The extension got nothing. A read goes out again within its retries. A request is over: nothing was done, the key is free, and `except Failed` or another run can send it again. |
| `access_denied` | The identity may not call the extension, or an access tag keeps a Secret from it. |
| `invalid_request` | The request is not one the extension can take, such as a Secret that does not exist. |
| `destination_busy` | The extension is overloaded or not available just then. The step waits within its own time. |
| `capacity_busy` | Too many calls of the organization are under way. The step waits for its turn within its own time. |

Any other outcome is unknown. An unknown read goes out again within its
retries. An unknown request waits for a person (`outcome_unknown`).

**For extension authors.** An extension that wants a refusal to end the step,
and not to wait for a person, sets `not_applied` in its response, through the
[lc-extension SDK](https://github.com/refractionPOINT/lc-extension/blob/master/common/messages.go).
Set it only when the request surely changed nothing. Without it, every error
of an extension is unknown, because an extension can fail in the middle of
its work. Mark an action that only reads with `is_read_only` in its
[request schema](https://github.com/refractionPOINT/lc-extension/blob/master/common/request_schema.go),
so that workflows can call it with `extension.read@1`.

## What is checked, and when

| Check | Build | Release | Before each send |
| --- | --- | --- | --- |
| The extension and the action are text in quotes, no native operation does the same, and an approval is there where one is needed | Yes | Yes | Yes |
| Secrets stand alone in a parameter, and no credential is written out | Yes | Yes | Yes |
| The policy lists the action | | Yes | Yes |
| The organization is subscribed | | Yes | Yes |
| The extension has the action, and it does not act as a person or for many organizations | | Yes | Yes |
| `extension.read@1`: the action only reads | | Yes | Yes |
| The parameters exist, and none that is needed is missing | | When the code writes them | Yes |

A release is refused with `REFERENCE_INVALID` on `extensions` when a check
fails, and with `ENGINE_UNAVAILABLE` when the subscriptions or a schema
cannot be read just then. Before a send, what cannot be read makes the step
wait with `destination_busy`, except for an extension that was deleted: its
step ends at once with `extension_not_found`. Nothing goes out unchecked.

## Limits

| Limit | Value |
| --- | --- |
| `data` of one request | 64 KiB and 32 levels. The code of an activity sends at most 8 KiB. |
| Time of one call | 30 seconds for a read, 150 seconds for a request |
| Calls under way | 12 requests and 8 reads of one organization. More wait for their turn, and end `capacity_busy` when the step's time runs out. |
| Different calls of one package | 128, of at most 64 actions |
| Actions of one activity read | 16 |

## What a reviewer sees

The [release review](releases.md#optional-review) lists each call in
`extension_calls`: the extension and the action, the names of its
parameters, the names of its Secrets, whether it reads (`read`) or needs an
approval (`approval`), and `run_chooses` or `code_chooses` where the run or an
activity's code fills `data`. The history of a run has the action, the sizes
and the time, and nothing of `data` or of the answer.

The lists of approvals that wait (`pending_approvals`), of what a run changed
(`run changes`) and of [held actions](operations.md#decide-what-to-send) name
the `extension` and the `action` of each request. The author wrote both, so
they stay there when the targets are withheld. What the extension said when it
refused a step is in [`run io`](data.md#step-values).

## Tests

A replay sends nothing, and neither does `limacharlie workflow test`. A call
without an observation stops the case and names the extension and the
action. In pytest, fake the read with `fakes.reads["open_ticket"]` and the
request with `fakes.effects["extension.request@1"]`, with the answer's
fields, such as `{"data": {"number": "SD-1042"}}`. A test holds the answer to
the same limits and refusals as a run. Raise
`Fault("failed", "extension_refused", response={"message": "The queue is closed."})`
for the extension's refusal. A JSON suite gives it like this:

```json
{"status": "failed", "code": "extension_refused", "value": {"message": "The queue is closed."}}
```
