---
description: Make external reads and writes explicit, with reviewed intents, stable business keys and destination receipts.
---

# Actions and connectors

A workflow reads from and writes to other services through **operations**,
such as `cases.create@2`. The [catalog](connectors.md) lists them. To use one:

1. Declare the operation and its connection in
   [`workflow.toml`](projects.md#connections-reads-and-effects).
2. In the policy, grant the operation in `operations`.
3. For `lc@1`, `cases@1` and `feedback@1`, set `identity` in the policy to the
    Secret that holds the API key. Do not list the alias in the profile. For
    `okta@1`, `jira@1` and `http@1`, set up a [shared connection](#connections).
    `jira@1` needs `identity` too, because its operations read and write the
    LimaCharlie case with that key.

    One command makes the key and stores it as an enabled Secret. It needs
    `apikey.ctrl` and `secret.set`. The [operation reference](operation-reference.md)
    lists the permissions of each operation:

    ```bash
    limacharlie --oid "$OID" api-key create --name wf-identity \
      --permissions "org.get,sensor.get,insight.det.get" --store-secret wf-identity
    ```

    Then use `"identity": "hive://secret/wf-identity"`. Whoever writes the
    policy needs `secret.get`. A Secret that you make with
    `limacharlie secret set` is disabled until you add `--enabled`, and a
    policy that names a disabled Secret is refused.

4. Some operations go through an extension. Grant its action in the policy's
    `extensions` too:

    | Operation | Extension action |
    | --- | --- |
    | `cases.create@2` | `ext-cases/create_case` |
    | `cases.receipt@2` | `ext-cases/get_create_case_receipt` |
    | `cases.note@2` | `ext-cases/add_case_note` |
    | `cases.note_receipt@2` | `ext-cases/get_case_note_receipt` |
    | `notify.person@1`, `notify.person@2`, `notify.fleet@1` | `ext-feedback/send_notification` |
    | `extension.request@1`, `extension.read@1` | Each action that the workflow calls; see [Call an extension](extensions.md) |

    Writing the policy without the grant is refused with `GRANT_EXCEEDED`, and
    so is the start of a run under a policy that lacks it.

## Reads and writes

A read is one step, `w.read`, or a `ctx.read` in an activity. The code gets
only the fields listed in the `projection`. A projection can name a whole list
or object, such as `/items` of `sensor.list@2`. To read a long list page by
page, see [Page through a list](language.md#page-through-a-list).

Some fields of an answer are optional. When the answer has none, the field is
absent, never `null`. `merged_into` of `cases.get@1` is there only for a merged
case, and `status` only when `found` is true. Read such a field with a default,
`case.get("merged_into", 0)`. The build refuses a step that takes it directly,
`case["merged_into"]`, and its hint says so. Use `.get` in an activity too. A
field that the operation requires is always there: an answer without it fails
the read.

A read of something that does not exist, such as a sensor that is not in the
organization, answers `found: false` and does not fail. There is one exception:
`lookup.get@1` fails when the Lookup itself is not there, so a check against a
list never passes because the list is gone.

A write that no person approves is one call. `w.effect` names the step, the
operation, the connection, the target, the arguments and the business key,
checks the permissions and limits, and sends the change:

```python
opened = await w.effect(
    "open_case",
    "cases.create@2",
    connection="cases",
    target=alert["host"],
    args={"severity": "high", "summary": words["summary"]},
    operation_key=words["case_key"],
    timeout_s=30,
)
```

A write that a person approves takes three steps, because the person reads the
change before it is sent:

1. `w.intent` describes the change: the operation, the target, the arguments
   and the business key. It sends nothing.
2. `w.approval` asks a person. The approval is valid for this change only.
3. `w.effect` checks the permissions and limits again, then sends the change.

The build refuses the one call for an operation, or arguments, that need an
approval. See [Change something outside](language.md#change-something-outside)
for the other uses of `w.intent`.

These operations always need an approval: `cases.merge@2`, `jira.sync@1`,
`mail.quarantine@2`, `mail.quarantine_copies@2`, `okta.suspend@1`,
`quota.sensor_raise@1` and `sensor.isolate@1`. Two more need one depending on
their arguments:

- `sensor.tag@1`, when it adds or removes a tag that starts with `acl:` or
  `lc:`. Tags are compared trimmed and in lower case.
- `cases.note@2`, when `public` is true. A customer reads a public note.

The build checks the arguments. When a deciding argument comes from a value,
such as `"add": [event["tag"]]`, the build cannot tell, so it asks for an
approval. Write the tags or `public` as constants to go without one. The
platform checks the actual arguments again before it sends the change. No
policy setting removes these approvals.

Approving a release does not approve these changes. An activity cannot send a
change. It returns data, and the flow decides.

## When a destination refuses

A destination can refuse a read or a write for good: it did nothing, and asking
again gets the same answer. The step fails at once with the reason, and its
`retry` does not apply. Each operation lists the reasons it may give under
`refusals` in the [catalog](connectors.md). Any other refusal is `conflict`.

| Reason | Meaning |
| --- | --- |
| `access_denied` | The identity lacks a permission, or the organization is on hold. |
| `invalid_request` | The destination does not take these arguments |
| `case_not_found` | A write names a case that the organization does not have |
| `case_changed` | `cases.update@2`, `cases.merge@2`: a case changed after the workflow read it |
| `case_got_detections` | `cases.merge@2`: a case got new detections after the workflow read it, and nothing else changed as far as Cases can tell. Nothing was merged. |
| `case_merged` | The case was merged into another case. Nothing was written. |
| `invalid_transition` | `cases.update@2`: the case cannot go to that status from the one it has |
| `detection_not_found` | `cases.link@1`: the organization has no such detection |
| `sensor_not_found` | A sensor write names a sensor that the organization does not have, or that was [deleted](#deleted-sensors) |
| `unauthorized_acl_tag` | `sensor.tag@1`, `adapter.disable@3`, `adapter.enable@3`: the change touches an `acl:` tag the identity may not write |
| `adapter_not_found` | The organization has no adapter with that name |
| `adapter_changed` | `adapter.disable@3`, `adapter.enable@3`: the adapter changed after the workflow read its version. Nothing was changed. See [Turn adapters off or on](#turn-adapters-off-or-on). |
| `cloud_security_not_enabled` | `entity.resolve@2`, `entity.get@1`, `entity.activity@1`: the organization does not have Cloud Security. See [People and machines](#people-and-machines). |
| `too_many_candidates` | `entity.resolve@2`: more than 2,000 people and machines fit the value. Ask for something more specific. |
| `time_needs_permission` | `entity.resolve@2` with `at_ms`: the identity lacks `insight.evt.get`. Without `at_ms`, the read says who has the address now. |
| `entity_too_large` | `entity.get@1`, `entity.activity@1`: Cloud Security knows more of this entity than one read takes |
| `lookup_too_large` | `lookup.get@1`: the lookup is larger than one read returns |
| `lookup_value_too_large` | `lookup.get@1`: the entry is larger than one read returns |
| `search_not_free` | `search.query@2`: the search would be billed, so it never started |
| `query_refused` | `search.query@2`: the search service cannot run the query, for example because of a mistake in its syntax |
| `cursor_expired` | `search.query@2`: the page that the cursor names is no longer there. Read the search again from its beginning. |
| `too_many_addresses` | `ip.locate@1`: the read has more addresses than one read takes with the fields that it asks for. Nothing was looked up. See [Where IP addresses are](#where-ip-addresses-are). |
| `ip_data_not_loaded` | `ip.locate@1`: the location data was still not there when the step stopped waiting for it. A fault of the platform, not of the workflow. Unlike the other reasons, it doesn't last: a later run can read again. |
| `tenant_inactive` | `cases.create@2`, `cases.note@2`, `cases.receipt@2`, `cases.note_receipt@2`: the organization is not active in Cases |
| `ambiguous_detection` | `cases.create@2`: several cases hold the detection already, because people can link a detection to more than one case. Nothing was created, and the step fails without naming the cases. A flow handles it with `except Failed`. |
| `case_closed` | `cases.merge@2`: one of the cases is closed. Nothing was merged. |
| `merge_too_large` | `cases.merge@2`: the source cases hold more than 3,000 detections together. Nothing was merged. |
| `mail_not_enabled` | `mail.copies@1`, `mail.copies_action@1`, `mail.quarantine@2`, `mail.quarantine_copies@2`: Email Security is not set up in the organization |
| `message_not_found` | `mail.quarantine@2`: the organization has no such email, or has it no longer. Nothing was moved. |
| `message_changed` | `mail.quarantine@2`: the email changed after the workflow read it. Read it again. Nothing was moved. |
| `not_one_group` | `mail.quarantine_copies@2`: the listed messages are not copies of one email. Nothing was quarantined. |
| `too_many_copies` | `mail.quarantine_copies@2`: the email has more than 5,000 copies, and the listed ones are not all among the newest. Nothing was quarantined. |
| `agent_not_found`, `agent_disabled`, `agent_changed`, and those that start with `ai_` | `ai.ask@1`; see [Ask an AI agent](requests.md#ask-an-ai-agent) |
| `extension_refused` and those that start with `extension_` | `extension.request@1`, `extension.read@1`; see [Call an extension](extensions.md#when-a-call-is-refused) |

In a `map` with `mode="settled"`, the item carries the reason, so the code can
read again or skip that item: `{"state": "failed", "reason": "case_changed"}`.
With `case_merged`, the item also has `merged_into`, the number of the case that
remains, when Cases names one. A `ctx.read` that is refused ends its step with
the reason, and the activity cannot catch it.

Some results say why in `detail`, with a `detail_code` for a client that
shows its own words. A code can have its cause after a dot, such as
`token_refused.invalid_client`. The table has what is before it:

| `detail_code` | Operations | Meaning |
| --- | --- | --- |
| `message_not_found` | `mail.action@1` | The organization has no email with this `msg_uuid`, or it has expired |
| `mail_not_enabled` | Every `mail.` operation | Email Security is not enabled for the organization |
| `service_not_configured` | `notify.person@1` and `@2`, `notify.fleet@1` | The notification service is not set up to send. Nothing is wrong with the workflow. |
| `identity_denied` | A read that does not give `access_denied` | The workflow's identity lacks a permission that the step needs, or the organization is on hold. Grant the permission to the identity's API key. |
| `lookup_not_found` | `lookup.get@1` | The organization has no Lookup with this name, or the workflow's identity cannot see it. The step ends `conflict`. Create the Lookup, correct the name in the workflow, or check its access tags and its expiry. |
| `channel_login_refused` | `notify.person@1` and `@2`, `notify.fleet@1` | Nobody got the message: the channel's service refused the login. Check the login, token or webhook URL in the channel's output. |
| `channel_sender_refused` | `notify.person@1` and `@2`, `notify.fleet@1` | Nobody got the message: the mail server does not take the sender. Set `from_email` in the channel's output to an address that it may send for. |
| `channel_recipient_refused` | `notify.person@1` and `@2`, `notify.fleet@1` | Nobody got the message: the recipient was refused. Check the recipient in the channel's output, and that it takes messages from this sender. |
| `channel_message_refused` | `notify.person@1` and `@2`, `notify.fleet@1` | Nobody got the message: the service does not take it. Check its length, and the sender and recipient in the channel's output. |
| `channel_unreachable` | `notify.person@1` and `@2`, `notify.fleet@1` | Nobody got the message: the service could not be reached. Check the address and the port in the channel's output, or try again later. |
| `channel_busy` | `notify.person@1` and `@2`, `notify.fleet@1` | Nobody got the message: the service takes no messages at the moment. Workflows [sends it again](#when-a-message-reaches-nobody). |
| `extension_not_subscribed` | `notify.person@1` and `@2`, `notify.fleet@1`, `cases.create@2`, `cases.note@2` | Nothing was sent: the organization is not subscribed to the extension that this needs. Subscribe it to Feedback for messages, or to Cases for cases. The step ends `not_sent`. On a read of `cases.receipt@2` or `cases.note_receipt@2`, the answer is `unknown`. |
| `channel_not_found` | `notify.person@1` and `@2`, `notify.fleet@1` | Nobody got the message: Feedback has no channel with this name in the organization. Correct the name, or add the channel to Feedback. The step ends `invalid_request` before anything is sent. |
| `channel_unusable` | `notify.person@1` and `@2`, `notify.fleet@1` | Nobody got the message: this Feedback channel cannot deliver it. Use a Slack, email, Telegram or Microsoft Teams channel, and check the channel's output. The step ends `invalid_request` before anything is sent. |
| `detection_not_stored` | `detection.get@1`, `event.around@2`, `cases.link@1` | The detection is not stored yet, which is normal in the first minutes after it was made. See [Detections, events and searches](#detections-events-and-searches). |
| `service_error` | `http.get@1`, `http.query@1`, `http.send@1` | An outside service answered the last call with an error: a 5xx, a 408 or, to a read, a 429. `call.status` is the status. It says nothing about whether an action was made. See [Outcomes](http.md#outcomes). |
| `service_asked_to_wait` | `http.get@1`, `http.query@1`, `http.send@1` | The outside service had asked to wait, so nothing goes out through the connection until the time in `detail`. See [When the service says 429](http.md#when-the-service-says-429). |
| `credential_incomplete` | `http.get@1`, `http.query@1`, `http.send@1` | Nothing was sent: the Secret of the connection is not what its `kind` needs. See [When the sign-in fails](http.md#when-the-sign-in-fails). |
| `token_refused` | `http.get@1`, `http.query@1`, `http.send@1` | Nothing was done: the connection cannot sign in, because its token service, AWS or Google refused it. See [When the sign-in fails](http.md#when-the-sign-in-fails). |
| `token_unavailable` | `http.get@1`, `http.query@1`, `http.send@1` | Nothing was sent: the token service of the connection did not answer or was busy. It is asked again while the step has time, and then the step ends `destination_busy`. |
| `cloud_call_refused` | `http.get@1`, `http.query@1`, `http.send@1` | Nothing was sent: this call is not made to [AWS](http.md#sign-in-to-aws) or [Google](http.md#sign-in-to-google-cloud-and-google-workspace). `detail` says why. |
| `query_call_refused` | `http.query@1` | Nothing was sent: the call doesn't fit the connection's entry. The cause after the dot says why. See [Reads sent by POST](http.md#the-step). |
| `handoff_slow` | Every read and action | On a step that still waits: the platform was too slow to hand the request over. It is tried again, and nothing was sent. See [Step types](language.md#step-types). |
| `not_checked` | Every action | On a step that waits for a person: the action went out and got no answer, and Workflows no longer checks what happened, because the run, its part or the step ran out of time, or the run was cancelled or stopped. Look at the target yourself before you [settle it](operations.md#reconcile-an-unknown-write). |
| `restored_no_handler` | Any step of a run from before a restore | The region was restored from a backup, and nobody can tell what the run did in between, so no handler or `timed_out` branch takes over and nothing after this step runs. Look at what was done and decide what is left to do. See [After a restore](operations.md#after-a-restore). |
| `maker_unknown` | `cases.merge@2`, `cases.add_entity@1` | On a step that succeeded: the reply was lost, and the case is as asked, but who made the change is not known |
| `case_existed` | `cases.create@2` | On a step that succeeded: the detection had a case already, which was not changed. The summary and the severity of the step were not used. |
| `searches_busy` | `search.query@2` | On a step that waits, or one that ended `destination_busy`: the places of the organization for searches were taken. See [Detections, events and searches](#detections-events-and-searches). |
| `search_service_busy` | `search.query@2` | The same, but the search service had no room for any organization. The step tries again after a pause that grows each time. |
| `calls_per_second`, `cases_calls_per_second`, `new_cases_per_minute`, `history_reads_per_second`, `cases_busy` | Every call to LimaCharlie | On a step that waits for its turn, or a read in an activity that ended `capacity_busy`: the workflows of the organization reached one of the [limits of calls to LimaCharlie](#limits-of-calls-to-limacharlie). |

Three more reasons are about timing and versions, not about the request:

- `destination_busy`: the destination asked to be tried later, before it
  wrote anything, such as the per-organization rate limit of
  `cases.create@2` and `cases.note@2`, a busy adapter or mail
  service, or a channel that takes no messages
  at the moment (`channel_busy`) for the `notify.` operations. The `notify.`
  operations, `cases.create@2` and `cases.note@2` also answer it when the
  platform could not get a token for the extension at the moment, or sends
  the extension nothing for a while because too many requests to it failed
  or are under way, and
  `http.get@1`, `http.query@1` and `http.send@1` when the token service of the
  connection is away (`token_unavailable`). Workflows sends
  the same change again under the same key, under the same approval while it
  is valid, and uses no `retry`. It waits as it does for a
  [429](http.md#when-the-service-says-429): 10 seconds first, then longer
  each time. Only when the step's time limit comes does the
  step end with `destination_busy`. It counts as `not_sent`, and the run
  fails. A search that waits for a place is the exception: it waits as long
  as its run has time, not its step. See
  [Detections, events and searches](#detections-events-and-searches).
- `gateway_refused`: the API gateway is older than the engine and does not take
  the action yet. Nothing was written.
- `request_refused`: the extension is older than the engine and does not take
  the action or one of its fields yet. Nothing was written.

The last two end the step at once. They count as `conflict`, and the run
fails.

### When what was approved changed

An approval can wait for hours, and a case, an email or an adapter can
change meanwhile. These operations send the versions that the workflow read,
and the destination refuses the change when one of them is no longer the
same. Nothing is done then, and the step fails with the reason:

| Operation | Takes | Reason |
| --- | --- | --- |
| `cases.merge@2` | `expected_last_updated_at` of the target case and of each case in `sources`, from `cases.get@1` | `case_got_detections` when the cases only got new detections, `case_changed` for any other change or when Cases cannot tell |
| `mail.quarantine_copies@2` | `decided_on`: the `msg_uuid` and `updated_at` of the message whose verdict was read | `message_changed` when the message in `decided_on` changed after the decision, or is gone |
| `adapter.disable@3`, `adapter.enable@3` | `expected_version`, from `adapter.get@1` | `adapter_changed`, also when somebody else already switched the adapter. See [Turn adapters off or on](#turn-adapters-off-or-on) |

To go on, read again and ask again. This flow merges a duplicate case. When a
case changed during the approval, it reads both cases again and asks once
more:

```python
from limacharlie.workflow import Failed, Flow, workflow


async def read_and_merge(w, asked):
    # The versions that were read are part of what the person approves.
    cases = await w.activity("read_cases", "read_cases", asked)
    merge = w.intent(
        "describe_merge",
        "cases.merge@2",
        connection="cases",
        target=asked["case_number"],
        args=cases["args"],
        operation_key=cases["key"],
    )
    approved = await w.approval("approve_merge", merge, timeout_s=14400)
    try:
        await w.effect("merge", merge, approval=approved, timeout_s=60)
    except Failed as failure:
        # Nothing was merged: a case changed while the approval was open.
        if w.branch("cases_changed", failure.reason in ("case_changed", "case_got_detections")):
            return "changed"
        raise
    return "merged"


@workflow
async def merge_duplicate(w: Flow, asked: dict) -> dict:
    first = {"request": asked["request"], "case_number": asked["case_number"], "duplicate": asked["duplicate"], "attempt": 1}
    outcome = await w.group("merge_cases", fn=read_and_merge, inputs=first, timeout_s=15000)
    if w.branch("ask_again", outcome == "changed"):
        # Reads the cases again and asks a person again, with a key of its own.
        second = {"request": asked["request"], "case_number": asked["case_number"], "duplicate": asked["duplicate"], "attempt": 2}
        outcome = await w.group("merge_cases_again", fn=read_and_merge, inputs=second, timeout_s=15000)
    return {"outcome": outcome}
```

The activity reads both cases and builds the arguments and the key:

```python
def read_cases(ctx, inputs):
    target = ctx.read("case", {"case_number": inputs["case_number"]}, key="target")
    source = ctx.read("case", {"case_number": inputs["duplicate"]}, key="source")
    if not target["found"] or not source["found"]:
        raise ValueError("one of the cases does not exist")
    return {
        "args": {
            "case_number": inputs["case_number"],
            "expected_last_updated_at": target["last_updated_at"],
            "sources": [{"case_number": inputs["duplicate"], "expected_last_updated_at": source["last_updated_at"]}],
        },
        # Other versions are another request, so each attempt has its own key.
        "key": f"merge/{inputs['request']}/{inputs['attempt']}",
    }
```

- Give the second try an operation key of its own. The versions are part of
  the request, so the old key with new versions ends the step with
  `operation_conflict`, which `except Failed` does not catch.
- Read the cases after the workflow's own last note or change to them. Every
  write to a case, also the workflow's own, gives it a new `last_updated_at`.
- When every source is in the target already, nothing is sent and nothing is
  compared: `changed: false`. When only some of them are,
  somebody else merged them, and the step ends with `case_changed`.
- A person's denial is different: the same merge is then refused for the rest
  of the run, also with newer versions. See
  [Continue after a denial or no answer](language.md#continue-after-a-denial-or-no-answer).
- Limit the tries. A case that keeps getting detections can change during
  every approval.
- For an adapter, read it with `adapter.get@1` before the approval, and again
  right after `adapter.disable@3`, because the switch does not return the new
  version. Pass that second version to `adapter.enable@3`. A change between
  the switch and that read is not noticed.
- The `version` that `adapter.get@1` answers means nothing by itself: compare
  it or pass it on, never take it apart. Every change of the adapter's record
  gives a new one, also a change that was undone again, and so does a restart.
  `adapter.get@1` needs `cloudsensor.get.mtd`, and answers `found: false` for
  an adapter that is not there.
- An older Cases service that cannot compare versions refuses the merge with
  `request_refused`. It never merges without the comparison.

### Refusals of each operation

These are the reasons each operation may give. An operation that is not in
the list never refuses for good: it ends `conflict`, `not_sent` or
`unknown`. In pytest, `Fault("failed", code)` takes only these codes for the
operation, and the error lists the codes it takes.

| Operation | Refusals |
| --- | --- |
| `adapter.disable@3` | `access_denied`, `adapter_changed`, `adapter_not_found`, `destination_busy`, `invalid_request`, `unauthorized_acl_tag` |
| `adapter.enable@3` | `access_denied`, `adapter_changed`, `adapter_not_found`, `destination_busy`, `invalid_request`, `unauthorized_acl_tag` |
| `adapter.get@1` | `access_denied` |
| `adapter.restart@1` | `access_denied`, `adapter_changing`, `adapter_disabled`, `adapter_not_found`, `adapter_runs_once`, `destination_busy`, `gateway_refused`, `just_started`, `not_applied` |
| `ai.ask@1` | `access_denied`, `agent_changed`, `agent_disabled`, `agent_not_found`, `ai_answer_cut`, `ai_answer_invalid`, `ai_key_rejected`, `ai_limit_reached`, `ai_refused`, `ai_request_refused`, `ai_unavailable`, `rate_limited` |
| `cases.add_entity@1` | `access_denied`, `case_merged`, `case_not_found`, `destination_busy`, `invalid_request`, `request_refused` |
| `cases.create@2` | `ambiguous_detection`, `destination_busy`, `gateway_refused`, `operation_conflict`, `request_refused`, `tenant_inactive` |
| `cases.find_by_entity@1` | `access_denied`, `invalid_request`, `request_refused` |
| `cases.get@1` | `access_denied` |
| `cases.link@1` | `access_denied`, `case_merged`, `case_not_found`, `destination_busy`, `detection_not_found`, `invalid_request` |
| `cases.list@1` | `access_denied`, `invalid_request`, `request_refused` |
| `cases.merge@2` | `access_denied`, `case_changed`, `case_closed`, `case_got_detections`, `case_merged`, `case_not_found`, `destination_busy`, `invalid_request`, `merge_too_large`, `request_refused` |
| `cases.note@2` | `case_merged`, `case_not_found`, `destination_busy`, `gateway_refused`, `invalid_request`, `operation_conflict`, `request_refused`, `tenant_inactive` |
| `cases.note_receipt@2` | `access_denied`, `gateway_refused`, `request_refused`, `tenant_inactive` |
| `cases.notes@1` | `access_denied`, `invalid_request` |
| `cases.receipt@2` | `access_denied`, `gateway_refused`, `request_refused`, `tenant_inactive` |
| `cases.update@2` | `access_denied`, `case_changed`, `case_merged`, `case_not_found`, `destination_busy`, `invalid_request`, `invalid_transition` |
| `entity.activity@1` | `access_denied`, `cloud_security_not_enabled`, `destination_busy`, `entity_too_large`, `invalid_request` |
| `entity.get@1` | `access_denied`, `cloud_security_not_enabled`, `destination_busy`, `entity_too_large`, `invalid_request` |
| `entity.resolve@2` | `access_denied`, `cloud_security_not_enabled`, `destination_busy`, `invalid_request`, `time_needs_permission`, `too_many_candidates` |
| `event.around@2` | `access_denied` |
| `extension.read@1` | `access_denied`, `capacity_busy`, `destination_busy`, `extension_action_unknown`, `extension_fleet_action`, `extension_impersonated`, `extension_misconfigured`, `extension_not_found`, `extension_not_reached`, `extension_not_read_only`, `extension_parameter_unknown`, `extension_refused`, `extension_secret_refused`, `extension_use_operation`, `invalid_request` |
| `extension.request@1` | `access_denied`, `capacity_busy`, `destination_busy`, `extension_action_unknown`, `extension_fleet_action`, `extension_impersonated`, `extension_misconfigured`, `extension_not_found`, `extension_not_reached`, `extension_parameter_unknown`, `extension_refused`, `extension_secret_refused`, `extension_use_operation`, `invalid_request` |
| `http.get@1` | `address_refused`, `capacity_busy`, `http_refused`, `invalid_request`, `no_ipv4_address`, `redirect_refused` |
| `http.query@1` | `address_refused`, `capacity_busy`, `http_refused`, `invalid_request`, `no_ipv4_address`, `redirect_refused` |
| `http.send@1` | `address_refused`, `capacity_busy`, `http_refused`, `invalid_request`, `no_ipv4_address`, `rate_limited` |
| `ip.locate@1` | `ip_data_not_loaded`, `too_many_addresses` |
| `lookup.get@1` | `lookup_too_large`, `lookup_value_too_large` |
| `mail.copies@1` | `access_denied`, `mail_not_enabled`, `request_refused` |
| `mail.copies_action@1` | `access_denied`, `mail_not_enabled` |
| `mail.message@2` | `access_denied` |
| `mail.message@3` | `access_denied` |
| `mail.quarantine@2` | `access_denied`, `destination_busy`, `mail_not_enabled`, `message_changed`, `message_not_found` |
| `mail.quarantine_copies@2` | `access_denied`, `destination_busy`, `invalid_request`, `mail_not_enabled`, `message_changed`, `not_one_group`, `request_refused`, `too_many_copies` |
| `notify.fleet@1` | `access_denied`, `destination_busy`, `invalid_request`, `request_refused` |
| `notify.person@1` | `access_denied`, `destination_busy`, `invalid_request`, `request_refused` |
| `notify.person@2` | `access_denied`, `channel_refuses_text`, `destination_busy`, `invalid_request`, `request_refused` |
| `search.query@2` | `access_denied`, `cursor_expired`, `destination_busy`, `invalid_request`, `query_refused`, `search_not_free` |
| `sensor.isolate@1` | `access_denied`, `destination_busy`, `invalid_request`, `sensor_not_found` |
| `sensor.list@2` | `invalid_request` |
| `sensor.rejoin@1` | `access_denied`, `destination_busy`, `invalid_request`, `sensor_not_found` |
| `sensor.tag@1` | `access_denied`, `destination_busy`, `invalid_request`, `sensor_not_found`, `unauthorized_acl_tag` |

## Limits of calls to LimaCharlie

Workflows make at most 32 calls a second to LimaCharlie for each
organization that the calls go to. These are the reads and actions of steps
and the reads in the code of activities. Calls over HTTP are not among them:
they have [limits of their own](http.md#limits). Some services have less
room, so some calls also have a lower limit:

| `detail_code` | Calls | At most |
| --- | --- | --- |
| `calls_per_second` | All calls to LimaCharlie that go to one organization | 32 a second |
| `cases_calls_per_second` | Calls to Cases: every `cases.` operation, `jira.inspect@1`, `jira.sync@1`, and `extension.read@1` and `extension.request@1` to `ext-cases` | 5 a second |
| `new_cases_per_minute` | `cases.create@2`, which opens a case | 15 in ten seconds, about 90 a minute |
| `history_reads_per_second` | Reads of stored events and detections: `event.around@2`, `detection.get@1`, `ioc.prevalence@1` and `entity.activity@1` | 5 a second |
| `cases_busy` | Calls to Cases by the workflows of all organizations in the region | 10 a second |

The lower limits count for the organization whose workflow calls, also when
it acts on another organization.

A step above a limit waits as `ready` with reason `capacity` and the
`detail_code` of that limit. It makes its call when its turn comes, for as
long as its run has time. Nothing is lost, and there is nothing to do. Steps
don't get their turn strictly in the order in which they began to wait. A
`cases.create@2` that first asks for an approval uses one place when it asks
and another when it opens the case.

The code of an activity that reads from LimaCharlie waits the same way, within
the activity's own time. When that time ends first, the read fails with
`capacity_busy` and the same `detail_code`.

## Business keys and receipts

The `operation_key` of an action stops the same change from being sent twice.
Build it from the event you handle, such as the detection ID. An event that a
sensor or adapter sends again can make a new detection, so where that matters use
the event's own content; see [What can start twice](triggers.md#what-can-start-twice).

A `w.effect` without `operation_key` acts once per run: its key is the run's
ID, `w.run_id`. So a workflow started twice for the same alert acts twice.
Leave the key out only when each run should make its own change, such as its
own message. For once per alert, write the alert's ID as the key.

The build refuses a left-out key with `shared_key` where the run could use it
for two actions:

- The step runs for each item of a `w.map`.
- Its function is started from more than one place.
- Another step of the same operation has no key either, or has
  `operation_key=w.run_id`. This counts also when only one of the two can run,
  on two sides of a branch.

The build sees `w.run_id` only where it is written as the key. A run ID that
reaches the step through the inputs of a function or a `w.value` is not seen,
and the second action then ends with `operation_conflict`.

All `http.send@1` calls of one workflow share one set of keys, also when they
go to different services. So the same key for two services, such as the
alert's ID, is a conflict. Add a word for the service to each key, such as
`ticket/` and the alert's ID. A flow cannot join text, so let an activity make
the key.

A key belongs to the organization, the account that the connection acts as,
and the operation, not to one workflow. Two workflows that send the same operation
through the same account with the same key share it, also under other
connection names. Keys of `http.send@1` and `extension.request@1` are the
exceptions: they belong to one workflow. An `extension.request@1` key also
counts for one action of one extension only; see
[Call an extension](extensions.md#business-keys).

- The same key with the same request returns the first result.
- The same key with a different request is refused, and the step ends with
  `operation_conflict`.
- When the destination refused a change with a reason of its own, such as
  `http_refused`, `gateway_refused` or `request_refused`, it did nothing. The
  key is then free for the same change: a later step, map item or run with
  the same key and the same request sends it. A later step needs an approval
  of its own.
- After a refusal with `conflict`, which gives no reason, the key cannot be
  used again. Use a new key for the next proposal.
- The connection is part of the request. If you changed its `host`, `kind`,
  `header` or `secret`, or recreated it or its Secret, a key used with the
  release before that also ends with `operation_conflict`, even for
  the same change. The same goes for the policy's `identity`, when you name
  another Secret or recreate it. Workflows does not send the change again. Check
  the destination. If the change is still needed, use a new key.
- After a lost reply, the write may or may not have happened. Workflows never
  sends it again by itself, except `cases.create@2` and `cases.note` (see
  below), and an `http.send@1` whose connection names an
  [`idempotency_header`](http.md#when-the-outcome-is-unknown). The run, and
  any parent run, waits as `needs_resolution`: you have to
  [reconcile it](operations.md#reconcile-an-unknown-write).

`cases.create@2` and `cases.note@2` settle a lost reply on their own. The
Cases extension creates one case, or adds one note, per operation key, so
Workflows looks the key up about 35 seconds later, and again after 1, 2 and
4 minutes. A receipt is the original result,
and the step goes on with it. No receipt means that Workflows sends the same
change again under the same key. Meanwhile the run stays `active`, the step is
`ready` with the reason `outcome_unknown`, `next_check_ms` on the job says when
the next check is, and nobody can resolve it by hand. A check counts when it
goes out, so one that is slow or never answers uses up its turn. Nothing is
sent again later than 15 minutes after the first request, also when the
engine was away meanwhile. Workflows then looks once more, and ends the step
`not_applied` only when nothing is found and no request can still arrive:
Cases ends every request within 5 minutes. The step needs a person when the checks are used up, the run
is cancelled, stops or reaches a deadline, the approval is no longer valid,
the policy of the run or of a parent run leaves no call for the check, or the
15 minutes passed without an answer. A check that cannot be made now, for
example because the policy cannot be read, is tried again until the step's
or the run's deadline. When the run was cancelled or stopped, or a time limit
ended the checks, nothing is sent or looked up any more, and the step has the
`detail_code` `not_checked`: look at the case yourself before you settle it.

The 15 minutes count from the first request, for every run that began to
wait for the write within them, whichever run sent it last. A later run never
adds time. When the write turns up, every run that waits for it gets the
receipt; a run that was cancelled or ran out of time meanwhile gets no result
and starts no step. A step that
starts later with the same key never repeats a write whose outcome is
unknown: it waits for the same answer, and gets the first receipt when the
write was applied. When its look at that answer cannot go out, because the
platform has no token for it or the destination is busy, it looks again
within its own time limit, and waits for a person only then. It never sends
the write again. Only once the write is known not to have happened does it
send, with 15 minutes of its own. When the write goes to a person, a run that
waits for it waits for the same person, also past its own time limit. Its own
`workflow_run_unclear` does not name the other run. Settle the run that sent
the write: a reconcile in the waiting run is refused with that run's ID. One
answer settles all of them. For every other write, check the destination
yourself after a lost reply.

One known limit: when the map or join of the step ran out of time, or the
run was stopped, the write goes to a person as soon as the first lookup finds
no receipt, although a request may still be on its way. Workflows does not
look once more, as it does when it is too late to send again. Check the case
before you settle it.

## Native Cases creation

Cases runs in the United States and stores its data there. A workflow in
an organization of another region that uses one of these operations sends
that step's data to the United States. See
[Where data runs](index.md#where-data-runs).

`cases.create@2` creates a case using a stable operation key. Grant it and the
extension action `ext-cases/create_case`. Reading the receipt of the run's own
operation key needs no separate grant. Grant `cases.receipt@2` and
`ext-cases/get_create_case_receipt` only for a workflow that looks up receipts
itself. The identity must have the underlying Cases authority.

A workflow that reads `cases.receipt@2` or `cases.note_receipt@2` itself
passes the `operation_key` as the code wrote it for `cases.create@2` or
`cases.note`, in this workflow or another one of the organization. The
answer is whatever was written under that key: compare `request_sha256` or
the case when it matters which. When nothing is stored under the key now,
the answer is `found: false`.

Declare a connection with the adapter `cases@1` in the package. It needs no
entry in the profile. The case is created in the workflow's own organization
with the policy's `identity`. If you delete and recreate the Secret of that
identity, the next start makes a
[new release](releases.md#when-to-write-the-policy-again), which waits for its
approval when the policy requires review. A new value in it needs nothing.

A receipt proves that the case was created. It does not say whether the case
is still open: an analyst may have changed it since.

**The case that Cases opens by itself.** In its default `all`
[ingestion mode](../../5-integrations/extensions/limacharlie/cases.md#ingestion-mode),
Cases already opens a case for every detection of the organization. A case
that the workflow opens is then a second one. Only when the request passes
that `detection` and one case already holds it, also a closed one, does
`cases.create@2` return that case, with `created: 0`, the outcome `existing_detection` and the
`detail_code` `case_existed`. It does not change that case: the summary and
the severity of the request are not applied. Cases can be faster than the workflow, so this happens
when Cases opens cases by itself. To set them, read the case with
`cases.get@1` and change it with `cases.update@2`, or add your text with
`cases.note@2`. When several cases hold the detection, no case is made and
the step fails with `ambiguous_detection`, which doesn't name them: handle it
with `except Failed`.
To let the workflow decide which detections become cases, set
`ingestion_mode` to `tailored`: Cases then opens cases only for what is sent
to it.

`detection` is what the workflow knows of the detection, from its trigger or
from [`detection.get@1`](#detections-events-and-searches). Build it with
these fields only:

| Field | Required | Value |
| --- | --- | --- |
| `detection_id` | yes | The detection's ID |
| `cat` | yes | The detection's category, 1 to 512 characters |
| `source` | no | Up to 256 characters |
| `priority` | no | A whole number from 0 |
| `sid` | no | The sensor ID, up to 128 characters |
| `hostname` | no | Up to 512 characters |

Any other field fails the step, so don't pass the whole result of
`detection.get@1`, which also has `detect`, `detect_mtd`, `routing` and
`found`. Check `found` first: a detection that doesn't exist has no `cat`
that a case can take. Then take `detection_id`, `cat`, `source`, `priority`
and `sid` from it, and `hostname` from its `routing`. In an activity whose
read `detection` is `detection.get@1`:

```python
det = ctx.read("detection", {"detection_id": inputs["detection_id"]}, key="det")
if not det["found"]:
    return {"detection": None}
detection = {k: det[k] for k in ("detection_id", "cat", "source", "priority", "sid")}
detection["hostname"] = det["routing"].get("hostname", "")
```

The new case shows these values as the workflow gave them: Cases does not
compare them with the stored detection. An empty text counts as none.

`severity` is `critical`, `high`, `medium`, `low` or `info`. Without it,
the case takes its severity from the detection's `priority`, else `low`. A
rule's `detect_mtd.level` can hold any word, and a `severity` outside the
list fails the step. So a workflow that wants the severity from the level
maps it itself, with a fallback for any other word. `workflow validate` and a
local test refuse a fixed `severity` or `detection` that Cases would refuse.

To take the severity from the level, pass the level in the rule's `inputs`
with a `default`, because not every rule sets one:

```yaml
inputs:
  detection_id: "{{ .detect_id }}"
  level: '{{ default "" .detect_mtd.level }}'
```

Declare `level` in the input schema as optional text,
`"level": {"type": "string"}`. The template turns a number into text, while
a `$path` would keep it a number, which a text input refuses. Then map it in
an activity, with a severity for every other word:

```python
SEVERITIES = {"critical": "critical", "high": "high", "medium": "medium", "low": "low", "informational": "low"}
UNKNOWN_LEVEL = "high"

severity = SEVERITIES.get(inputs.get("level", "").strip().lower(), UNKNOWN_LEVEL)
```

Here an empty or unknown level gives `high`, so that a detection without a
level still gets looked at. This example gives `informational` the severity
`low`. To keep informational detections apart, map `info` and
`informational` to `info` instead. Choose what suits you.

## Turn adapters off or on

`adapter.disable@3` and `adapter.enable@3` change the enabled setting of one
cloud adapter in the bound organization through `lc@1`. Use the exact record
name as both the action's `target` and its `name` argument. Read the adapter
with `adapter.get@1` first, and pass its `version` as `expected_version`: see
[When what was approved changed](#when-what-was-approved-changed). Each deliberate action
has its own operation key. The identity needs `cloudsensor.get.mtd` and
`cloudsensor.set.mtd`, alongside the workflow's normal policy grants.

Workflows never turns the adapter back on by itself. Add a second step for
that, after a `w.sleep_until` or an approval if you want one. Cancelling a
workflow after it turned an adapter off does not turn it back on. A later enable action applies the
requested setting to the adapter's current configuration; it does not restore
an earlier copy of its settings.

Each action changes only the enabled setting, and fails if somebody changed
the record after the workflow read it. The result identifies the adapter and requested `enabled` value. `changed: false`
means a fresh read already showed that setting; `changed: true` means the
update was acknowledged. Neither result proves the adapter is healthy or
actively collecting data.

A refusal says why, and then nothing was changed: `adapter_not_found`,
`adapter_changed` when the record changed after the workflow read it,
`access_denied`, `unauthorized_acl_tag` or `invalid_request`. The step ends at
once. `destination_busy` is sent again within the step's time limit.

`adapter_changed` can also appear when nobody edited the adapter: the first
error that the adapter reports after its record was saved can count as a
change too. Nothing was switched. Run the workflow again.

These operations have no destination receipt lookup. An uncertain update stays
unresolved and is not automatically sent again. A later read showing the
desired setting cannot prove which caller changed it.

`adapter.list@1` lists one page of up to 100 adapters, with `name` and
`enabled`, and needs `cloudsensor.get.mtd`. Pass `cursor` back for the next
page. It has no last-seen time: `sensor.list@2` has one for the sensor of the
hostname the adapter reports. A name in the list can be up to 1,450 bytes.

## Restart an adapter

A cloud adapter that stops sending, for example after its API token was
rotated, usually needs a restart. An MSSP runs hundreds of such adapters,
and turning one off and on again leaves a window in which a failure keeps
it off. `adapter.restart@1` never turns the adapter off. It asks the host
that runs the adapter to let go of it, and a host takes it again:

```python
from limacharlie.workflow import workflow


@workflow
async def main(w, event):
    done = await w.effect("restart", "adapter.restart@1", connection="lc", target=event["adapter"],
                          args={"name": event["adapter"]}, operation_key=event["detect_id"],
                          timeout_s=600)
    return done
```

```toml
effects = ["adapter.restart@1"]

[connections.lc]
adapter = "lc@1"
operations = ["adapter.restart@1"]
```

The result is `{"name": ..., "restarted_at_ms": ...}`. The operation needs
no approval. The identity needs `cloudsensor.get.mtd` and
`cloudsensor.set.mtd`. Use the exact record name as both the target and the
`name` argument.

- The record stays enabled, and its configuration and etag do not change,
  so infrastructure as code sees no difference.
- It works on cloud adapters only, not on adapters that run on a customer's
  machine.
- Old and new can overlap while the old one drains, so a few events can
  arrive twice. A webhook adapter whose sender never confirms what it
  received may get all of its unconfirmed events again.

A refusal fails the step. Without an [`except Failed`](failures.md)
handler, the run ends `failed` with that reason. Every refusal means the
adapter was not touched:

| Reason | Meaning |
| --- | --- |
| `adapter_disabled` | Somebody turned it off. A restart never turns it on. |
| `just_started` | It started less than 30 seconds ago. This stops restart loops. |
| `adapter_changing` | A configuration edit is replacing it right now, and that edit restarts it anyway. |
| `adapter_runs_once` | An adapter that its host deletes when it stops cannot be restarted. |
| `adapter_not_found` | The record is missing, expired or not visible to the identity. |
| `access_denied` | The identity lacks a permission. |
| `gateway_refused` | The region's API gateway does not take this action yet. Nothing was sent. |

`destination_busy` (too many writes to the record) is not final: the step
waits and sends again within its deadline.

**When the reply is lost.** The restart is sent once and never again: a
second send could answer `just_started` for the restart that worked. The
platform notes which host held the adapter before it sent, then checks
after 35 seconds, 1, 2 and 4 minutes:

- A different holder means the restart was applied.
- The same holder at the end means it was not applied (`not_applied`), and
  the adapter never stopped.
- No holder at the end means a person has to look. The job's detail says
  "no host has taken the adapter yet; it stays on offer to every host", with
  `detail_code` `adapter_unheld` for a client that shows its own words. The
  hosts keep offering it, so another host normally takes it. Check that
  the adapter sends events again, then
  [reconcile the step](operations.md#reconcile-an-unknown-write). A
  `lookup` reads the lease again.

Cancelling the run, its deadline or a platform rollback never leaves the
adapter off: the restart either finishes by itself or never began.

**Outside a workflow.** The CLI restarts an adapter and shows who runs it,
with the same permissions:

```bash
limacharlie --oid "$OID" cloud-adapter restart --key my-webhook
limacharlie --oid "$OID" cloud-adapter lease --key my-webhook
```

`restart` answers with `holder_before` and says only that the restart was
asked for. It is done once `lease` shows `is_held: true` with another
`holder` than `holder_before`, usually within a minute. When no clear
answer comes, do not send it again: look at the lease.

## Sensors

All sensor operations use `lc@1`.

- `sensor.get@2` reads one sensor by `sid`: `hostname`, `platform`,
  `architecture`, `online`, `tags`, `isolated`, `isolation_requested` and
  `last_seen_ms`. `last_seen_ms` is when the sensor last connected, not its
  last event. `tags` are in lower case, as LimaCharlie stores them, and
  `tags_complete` is false when the sensor has more than 256 tags. If the tags
  cannot be read, the read ends with `unknown`. A sensor that is not in the
  organization, or that was [deleted](#deleted-sensors), is `found: false` and
  has no tags. Before you decide by a tag, such as one that says "never isolate",
  look at `found`. It needs `sensor.get`.
- `sensor.list@2` lists one page of the sensors a `selector` matches, in
  the order of their IDs, up to `limit` (1 to 100, 100 by default), with
  `online_only` if you want. Each item has `sid`, `hostname`, `platform`,
  `online` and `last_seen_ms`. Pass `cursor` back for the next page. It is
  empty after the last match. A page is shorter when long names do not fit
  one reply (64 KiB), or when a sensor was just deleted or went offline. The
  pages reach the first 20,000 matches. When more match, `truncated` is
  `true` on every page: narrow the selector. A selector that is not valid,
  or a cursor of another operation, is refused `invalid_request`. It needs
  `sensor.list` and `sensor.get`.
- `sensor.count@1` counts the sensors a `selector` matches, up to `at_most`
  (at most 2,000). `more: true` means at least that many match, so the count
  is not exact. It needs `sensor.list`.

### Deleted sensors

A sensor that somebody deleted can be restored for some weeks, and until then
LimaCharlie keeps its record. For a workflow it is not there: `sensor.get@2`
answers `found: false`, `sensor.list@2` leaves it out, and `sensor.isolate@1`,
`sensor.rejoin@1` and `sensor.tag@1` refuse it with `sensor_not_found`. So no run
reports an isolation that reached no host.

A restored sensor has the same ID, and is isolated if it was before. A rejoin
that a run tried in between was refused and is not sent again: rejoin the host
after the restore.

### Isolate and tag a sensor

`sensor.isolate@1`, `sensor.rejoin@1` and `sensor.tag@1` take the sensor's
`sid`, and the action's `target` must be the same `sid`. They need
`sensor.get` and `sensor.task`, and `sensor.tag@1` needs `sensor.tag` instead
of `sensor.task`.

- `sensor.isolate@1` cuts the sensor off the network and always needs an
  approval. `sensor.rejoin@1` brings it back and needs none. An offline sensor
  applies either one when it reconnects. The result says what was asked
  (`requested`), what the sensor reports (`isolated`), and whether this call
  changed it (`changed`).
- Rejoin only a host that this run isolated. `sensor.isolate@1` answers
  `changed: true` when the run isolated the host, and `changed: false` when
  it was isolated already, by somebody else or an earlier run. Then leave it
  alone: branch on `changed` before a `sensor.rejoin@1`. LimaCharlie does not
  check who isolated a host when a workflow rejoins it.
- Keep a list of hosts that must never be isolated in a
  [Lookup](../../7-administration/config-hive/lookups.md), and check it with `lookup.get@1` before the step. When the list is gone, that
  read [fails](#detections-events-and-searches), and the run does not go on to
  the isolation. Do not keep the list in a
  [table](data.md#shared-tables): if the region is
  [restored from a backup](operations.md#after-a-restore), a table goes back
  to the time of the backup, and a Lookup does not.
- `sensor.tag@1` adds tags with `add` and removes them with `remove`: 1 to 16
  tags in all, none in both lists and none with spaces around it. `ttl_s`
  (1 second to 1 year) makes the added tags expire. Use it only with `add`.
  LimaCharlie stores tags in lower case, so Workflows lowers both lists before
  anything else. The approval and the result show the stored form: adding
  `Demo-Check` answers `demo-check`. Adding `Vip` and removing `vip` in one step
  is refused with `invalid_operation`, and nothing is sent.
- Some adapters and USP sensors tagged through their installation key before
  September 2026 hold tags with capitals. They are listed in lower case, but
  LimaCharlie cannot remove them: such a removal is refused with
  `invalid_request` before anything is sent.

This flow isolates each host of a list once a person approves it. It asks at
most 4 approvals at once, see [Items of a map](language.md#items-of-a-map):

```python
async def contain(w, host):
    """Isolate one host once a person approves it."""
    plan = w.intent("isolate", "sensor.isolate@1", connection="lc", target=host["sid"],
                    args={"sid": host["sid"]}, operation_key=host["key"])
    ok = await w.approval("approve", plan, timeout_s=3600)
    done = await w.effect("apply", plan, approval=ok, timeout_s=60)
    return done


@workflow
async def main(w, event):
    results = await w.map("hosts", fn=contain, items=event["hosts"], key_pointer="/sid",
                          concurrency=4, mode="settled", timeout_s=28800)
    return {"hosts": results}
```

Build each `key` from the event and the host, so a second run for the same
detection does not ask again.

## People and machines

Cloud Security knows which email addresses, accounts, sensors and cloud
records belong to the same person or machine, and calls each of them an
[entity](../../cloud-security/entity-pivot.md). Three reads of `lc@1` give
that to a workflow:

- `entity.resolve@2`: who is behind this email address, hostname, IP address,
  sensor ID, account or cloud ID?
- `entity.get@1`: what belongs to them? Addresses, sensors, logons, cloud
  records, and the directory's MFA and admin roles.
- `entity.activity@1`: what happened around them? Flagged email, detections,
  sensors and open findings.

The organization needs Cloud Security, and the workflow's identity needs
`cloudsec.get`. More permissions are optional. Without one of them the read
still answers, and says what it could not look at. Only `at_ms` is refused:

| Optional permission | Without it |
| --- | --- |
| `insight.evt.get` | `logons_status` is `no_permission`: there are no logons, an IP address matches only what the inventory says of it now, short account names match less, `at_ms` is refused with `time_needs_permission`, and sensors known only from logons are left out |
| `insight.det.get`, `mailsec.get`, `sensor.get` | In `entity.activity@1`, `detections`, `email` or `sensors` has the status `no_permission` |

This flow finds the person behind an email address, and then reads what
belongs to them and what happened since the email:

```toml
[reads.person]
operation = "entity.resolve@2"
binding = "lc"
projection = ["/entity_id", "/outcome"]
max_calls = 1

[reads.card]
operation = "entity.get@1"
binding = "lc"
projection = ["/logons", "/logons_status", "/outcome", "/sensor_ids"]
max_calls = 1

[reads.activity]
operation = "entity.activity@1"
binding = "lc"
projection = ["/complete", "/detections", "/outcome"]
max_calls = 1
```

```python
try:
    who = await w.read("who", "person", args={"type": "email", "value": event["email"]}, timeout_s=60)
except Failed:  # such as text that is no email address
    return {"known": False, "sensors": [], "all_looked_at": False}
if w.branch("is_nobody", who["outcome"] != "matched"):
    return {"known": False, "sensors": [], "all_looked_at": False}
try:
    card = await w.read("card", "card", args={"entity_id": who.get("entity_id", "")}, timeout_s=60)
except Failed:  # such as a person with more records than one read takes
    return {"known": True, "sensors": [], "all_looked_at": False}
try:
    seen = await w.read("seen", "activity", timeout_s=60,
                        args={"entity_id": who.get("entity_id", ""), "since_ms": event["at_ms"],
                              "sources": ["detections"]})
except Failed:  # such as an email of more than 30 days ago
    return {"known": True, "sensors": card.get("sensor_ids", []), "all_looked_at": False}
return {"known": True, "sensors": card.get("sensor_ids", []), "all_looked_at": seen["complete"]}
```

### Find a person or a machine

`entity.resolve@2` takes one `value`. Give its `type` when you know it, such as
`email`, `hostname`, `ip`, `sensor_id` or `ad_account`; the
[reference](operation-reference.md#entityresolve2) lists all of them. Without
`type`, Cloud Security finds out what the value can be. `outcome` says how sure
the answer is:

| `outcome` | Meaning |
| --- | --- |
| `matched` | Exactly one confirmed entity. Only then the answer has `entity_id`, `kind` (`user` or `host`), `confidence` and `approximate`. |
| `ambiguous` | Several confirmed ones. The read never picks one of them. |
| `possible` | Only entities that it may be |
| `none` | Nobody |
| `not_ready` | Cloud Security is still building the first list of this organization |

- Branch on `outcome`, and read `entity_id` with a default as above. The build refuses
  `who["entity_id"]`, also inside the branch.
- `candidates` has up to 20 entities, the confirmed ones first.
  `confirmed_count` and `possible_count` count all of them.
- `approximate: true` says that the entity had the IP address at some time in
  the last 30 days, and not that it surely has it now.
- `at_ms` asks who had an IP address at that time. It looks at the 2 hours before
  it, and needs `insight.evt.get`. The data has one span for each sensor, address
  and day, so a match may have had the address at another time of that day. Check
  it before you act on the machine.
- A value that cannot be of its type is refused with `invalid_request`, and so is
  `at_ms` with anything but an IP address. Take the address out of
  `Ann <ann@example.com>` first. `CORP\ann` is an `ad_account` or an
  `ad_account_short`, not a `username`. Values that many machines share, such as the
  hostname `localhost`, are refused too. A flow handles it with `except Failed`.

### What belongs to them

`entity.get@1` takes an `entity_id`, and `logon_days` for logons further back than
30 days (up to 365).

- `emails` and `sensor_ids` hold confirmed ones only. `identifiers` has all of
  them, each with its `confidence`.
- `logons` are the machines where an account was in use, or the accounts that a
  machine saw, the latest first. `rel` is `active_on` when a sensor saw programs run
  as the account, and `logged_on` when it saw somebody log on. The second one needs
  `USER_LOGIN` or `SSH_LOGIN` events, so take both.
- `logons_status` is `ok`, `incomplete` or `no_permission`.
- `account` says whose account it is: `person` or `service`, as the directory or
  the cloud has it. A service that signs in with an ordinary user account counts
  as `person`. `account` is missing for a machine, and when no source says.
  Ask the person only on `person`, and when `account` is missing, let somebody
  look at it.
- `directory` has the MFA state (`on`, `off` or `unknown`), the admin roles, the job
  title and the manager. It is missing when the directory could not be read, and
  empty when it has no record.
- `related` has the people and machines that are linked to the entity, such as the owner
  of a machine. `cloud` has the linked cloud records. `open_findings` is missing for a record that
  was never checked.
- Each list has a limit. `left_out` counts what is not in the answer.
- `merged: true` says that the entity became part of another one. The answer is
  about that one, and has its `entity_id`.

### What happened around them

`entity.activity@1` takes an `entity_id`, the `sources` to look at (`email`,
`detections`, `sensors`, `findings`; all four by default) and a window from
`since_ms` to `until_ms` of at most 30 days. Without them, it is the last 30 days.
`since_ms` alone means until now, so a start more than 30 days ago is refused with
`invalid_request`: give `until_ms` too. `sensors` and `findings` are always of now.

Each source has a `status`:

| `status` | Meaning | `items` |
| --- | --- | --- |
| `ok` | It was looked at. `more: true` when there is more than the answer holds. | A list, which can be empty |
| `partial` | A part failed, but these were found | A list, never empty |
| `nothing_to_search` | The entity has nothing to look for there, such as a machine that has no email address | Missing |
| `no_permission` | The identity lacks the permission for this source | Missing |
| `not_enabled` | The organization does not have the product | Missing |
| `timed_out`, `unavailable` | No answer | Missing |

So an empty list means "looked, and found nothing", and nothing else does.
`complete` is true when that holds for the whole answer: all sources are `ok` or
`nothing_to_search`, and nothing was cut or hidden. It does not say that the entity
is clean. For example, a cloud record that was never checked has no findings either,
and sensors that the person only may have used are not searched.

`email` has flagged mail only, without sender and subject. Read those with
`mail.message@3`.

For all three reads:

- `hidden_by_scope: true` says that an `acl:` tag may hide something from the
  workflow's identity.
- `freshness` of the first two says when each source was last read, and `stale`
  whether that is too long ago.
- A logon is what the machine reports, matched by the name of the account.
  Somebody who controls the machine can make one up, also one with `confidence`
  `authoritative`. `entity.activity@1` counts such machines and their detections
  as the person's too. Ask for an [approval](requests.md#ask-for-an-approval) before you act on a person or
  a machine because of a logon.
- People outside the organization can choose names, accounts and hostnames. Use
  `ctx.printable` before you show them to a person, and don't let them decide
  alone.

## Cases

Cases runs in the United States and stores its data there. A workflow in
an organization of another region that uses one of these operations sends
that step's data to the United States. See
[Where data runs](index.md#where-data-runs).

The case operations use `cases@1`. Writes name the case with `case_number`, and
the action's `target` must be that same number.

- `cases.get@1` reads a case: `status`, `severity`, `classification`,
  `assignees`, `summary`, `conclusion`, `tags`, `detections_count` and
  `last_updated_at`. A case that does not exist is `found: false`, and then
  `status`, `severity`, `classification` and `last_updated_at` are absent. A
  merged case has `merged: true` and, when another case remains,
  `merged_into`. It needs `investigation.get`.
- `cases.notes@1` reads one page of up to 50 notes, newest first, private
  notes included. Pass `cursor` back for the next page, or `note_id` alone to
  read one note. A long note makes a page shorter. A note that a workflow
  wrote names the workflow and the run in `workflow`. It needs
  `investigation.get`.
- `cases.update@2` changes `status`, `severity`, `assignees`,
  `classification`, `summary`, `conclusion` or `tags` (the whole list), or
  reopens the case with `reopen: true`. Pass the `last_updated_at` that you
  read as `expected_last_updated_at`. If someone changed the case since, the
  update is refused with `case_changed`: read it again and decide again. A
  reopen takes no `status`; the build refuses both together. Assignees and
  tags count in characters, as the Cases API counts them: an assignee is 1 to
  256 characters and a tag 1 to 128, with no control character. Every value
  that `cases.get@1` reads can be written back. Tags that differ only in case
  are refused. It needs `investigation.get` and `investigation.set`.
- `cases.note@2` adds a note once per operation key, with `content` (up to
  8 KiB), `note_type` and `public`. A public note needs an approval. It goes
  through the Cases extension, like `cases.create@2`, and needs `ext.request`.
  It refuses a merged case: the step ends with `case_merged` and
  `merged_into`, the case that is left, and nothing is written. To keep the
  note, send it to that case under a key of its own. It has a receipt:
  `cases.note_receipt@2` looks it up by operation key.
- `cases.link@1` links a detection to a case. A detection can be in several
  cases. One that is already in this case answers `changed: false`. It never
  links to a merged case: the step ends with `case_merged`, with `merged_into`
  when the merges end in a case. It needs `insight.det.get`,
  `investigation.get` and `investigation.set`.
- `cases.find_by_entity@1` lists up to 100 cases that hold an entity, newest
  first, by its `type` (such as `ip`, `hash` or `user`) and `value`. IPs,
  domains, hashes and email addresses match in lower case, and `value` in the
  answer has that form. `more: true` says that there may be older ones. It
  needs `investigation.get`.
  - In place of a merged case it returns the case that is left, over up to 16
    merges, with that case's status now. `merged_from` lists the numbers of
    the merged cases that led to it, or is empty. Two merged cases that lead
    to the same case are one item. `verdict` and `added_at` are those of the
    case that is left when it holds the entity itself, else those of the
    newest merged case.
  - `merged: true` marks a merged case of which nothing is left: the case it
    went into was deleted, or the merges form a circle. It comes back as
    itself, and `cases.add_entity@1` on it, for example, is refused with
    `case_merged`.
  - Without `merged`, the Cases service is too old to say. A closed case may
    then be a merged one: read it with `cases.get@1` before you write to it.
- `cases.list@1` reads one page of the cases created from `created_from_ms` up
  to, and without, `created_until_ms`, newest first. `severity`, `status` and
  `tag` narrow it. Pass `cursor` back for the next page: a page can have fewer
  cases than `limit` (1 to 100, 100 by default), and only an empty `cursor`
  ends the list. Merged cases are left out. A range without a case gives an
  empty list. It needs `investigation.get`.
- `cases.add_entity@1` adds an entity to a case, with a `verdict` and a `note`
  if you want. An entity that the case has already keeps its verdict and note,
  and the answer has `changed: false`. A merged case takes none
  (`case_merged`). It needs `investigation.get` and `investigation.set`.
- `cases.merge@2` moves the detections of 1 to 20 cases (`sources`) into
  the case `case_number` and closes them, all or none. It takes the
  `last_updated_at` that the workflow read of each case, and refuses the merge
  when one of them [changed](#when-what-was-approved-changed). Notes, entities and files stay in the closed cases. It always needs an
  approval, and **cannot be undone**. A source that is in the target already
  is left out. When all of them are, nothing is sent (`changed: false`). It
  refuses a closed case (`case_closed`), a merged one (`case_merged`), and
  sources that hold more than 3,000 detections together (`merge_too_large`).
  It needs `investigation.get` and `investigation.set`.
- Cases records the workflow and the run as the source of a merge or an
  entity. After a lost reply, Workflows reads the case and never sends the
  write again. The step succeeds only when the case is as the step asked:
  all sources in the target for a merge, the entity with its verdict for an
  entity. What it cannot prove stays `unknown` for a person to
  [settle](operations.md#reconcile-an-unknown-write).
- `changed` then says who made the change, from the events of Cases: `true`
  when they name this run, `false` when they name somebody else, and absent
  when they don't say. An absent `changed` means that the case is as asked and
  nobody can tell who made it. The step has `detail_code: maker_unknown`.
  Read `changed` with `.get`: the build refuses anything else.
- `cases.receipt@2` and `cases.note_receipt@2` look up a receipt by operation
  key. A key without a receipt is an answer, `found: false`, and not a failure.
  `found: false` speaks of now: while the write may still be on its way, it
  proves nothing.

This flow resolves a case only when it exists:

```python
case = await w.read("case", "case", args={"case_number": event["case_number"]}, timeout_s=10)
if w.branch("found", case["found"]):
    await w.effect("resolve", "cases.update@2", connection="cases", target=event["case_number"],
                   args={"case_number": event["case_number"], "status": "resolved",
                         "expected_last_updated_at": case.get("last_updated_at", "")},
                   operation_key=event["detect_id"], timeout_s=60)
return {"found": case["found"]}
```

`last_updated_at` is optional, so read it with `.get` even inside the branch.

## Detections, events and searches

These reads use `lc@1`.

| Operation | Takes | Returns | Needs |
| --- | --- | --- | --- |
| `detection.get@1` | `detection_id` | `detection_id`, `cat`, `sid`, `source`, `priority`, `ts_ms`, `detect_mtd`, `routing`, `found`, and `detect`, the event that the rule matched | `insight.det.get` |
| `event.around@2` | `detection_id`, `before_s` and `after_s` (0 to 600), `limit` (1 to 200), and `event_types` (up to 4) | The sensor's events (`rows`) closest to the detection, with `sid`, `start_ms`, `end_ms`, `partial`, `complete_from_ms` and `complete_until_ms` | `insight.det.get`, `insight.evt.get` |
| `search.query@2` | `query`, `start_ms`, `end_ms`, `stream` (`event`, `detect` or `audit`), `limit` (1 to 100, 10 by default) and `cursor` for the next page | One page of `rows`, `count`, `cursor`, `stopped` and `missing`; see [Read a search in pages](#read-a-search-in-pages) | `insight.evt.get` |
| `ioc.prevalence@1` | `type` and `name` of an indicator | Hosts that saw it 0-1, 1-7, 7-30 and 30-365 days ago, and `seen` | `insight.evt.get` |
| `lookup.get@1` | `lookup` and `key` | `found` and the entry's `value` | `lookup.get`, `lookup.get.mtd` |

- `detection.get@1` answers `found: false` when the organization has no
  such detection. An ID from more than 2 days in the future is
  `found: false`, and so is text that is no detection ID, such as `test`: an
  ID is 32 hexadecimal digits, or a UUID with hyphens. `cases.link@1` then
  refuses `detection_not_found`. One from more than a year ago is not looked up and stays
  `unknown`.
- **A new detection.** A detection ID holds the time it was made. A workflow that a detection starts is often faster than
  the storage of that detection, so within 10 minutes of that time a miss is
  no answer yet. For the first 5 minutes, Workflows looks again by itself,
  more slowly each time. That uses none of the step's retries and none of
  `limits.provider_calls`, and each look has the step's whole time limit.
  Meanwhile the run is `active` and the step waits with the reason
  `detection_not_stored`. So the first step of a run can read its detection
  without a `retry`. After 5 minutes a miss is `unknown`, the step's retry
  policy applies, and the `detail_code` is `detection_not_stored`.
  `event.around@2` waits the same way, and so does `cases.link@1`, which ends
  `not_sent` after that time. A `w.poll` looks again at its own interval:
  give it a longer `timeout_s` to wait longer. A `ctx.read` in an activity
  gets the `unknown` at once.

    What the rule passes in `inputs`, such as the host name or the command
    line, is there at once and needs no read.
- Nothing is named `.` or `..`. For such a name, `detection.get@1` answers
  `found: false`, `lookup.get@1` fails with `lookup_not_found`, `cases.link@1`
  refuses `detection_not_found`, and `cases.notes@1` refuses such a `note_id`
  with `invalid_request`.
- `detection.get@1` returns the event that the rule matched in `detect`, as
  the detection holds it: `{"event": {...}, "routing": {...}}`. An event over
  48 KiB, or one that would make the answer pass 64 KiB, is left out whole,
  and `detect_omitted: "too_large"` says so. A read whose `projection` names
  `/detect` must name `/detect_omitted` too, or the build refuses the
  package. A
  detection without an event, or one that is not found, has neither field.
  For a larger event, let the rule pass what you need in `inputs`, such as
  `event: {$path: detect/event}`, within the size limits of a start; see
  [From a D&R rule](triggers.md#from-a-dr-rule). Or read the sensor's events
  around the detection with `event.around@2`.
- `event.around@2` returns the sensor's events closest to the detection, in
  the order of their time. Each row is one event as the sensor sent it, with
  `routing` (such as `event_type`, `event_time`, `this` and `parent`) and
  `event`. Every event from `complete_from_ms` up to, and
  without, `complete_until_ms` is in `rows`. Outside that range nothing is
  said. `partial: true` means that the range is shorter than the window you
  asked for. On a very busy sensor, one side can end at the detection: name
  the `event_types` that matter, up to 4, and the read reaches much further.
  An event stored late is found up to 10 minutes after it happened on a quiet
  sensor, and up to 3 minutes on a busy one. A window that has not passed yet
  ends now: read again later for the rest. `found: false` has the `reason`
  `detection_not_found` or `detection_has_no_sensor`. A detection ID is
  checked as for `detection.get@1`.
- `search.query@2` runs only a search that costs nothing, on its later pages
  too. A search is free
  when its window starts within the last 31 days less one hour, and the
  search service prices it at zero when Workflows asks before it runs it. A
  search that would be billed is refused with `search_not_free` before it
  starts. `query` is LCQL without the time range: `start_ms` and `end_ms` give
  it. Validate a query with `limacharlie search validate` first. A query
  that the search service cannot run, such as one with a syntax mistake,
  fails the step at once with `query_refused`.
- A query can count and group. Each group is then one row, and a page
  holds at most `limit` groups, up to 100. Sort the groups with
  `ORDER BY`, so the first ones are those you want. See the
  [counting examples](#count-events-with-a-search) below.

- `search.query@2`, `event.around@2` and `sensor.list@2` wait up to 30
  seconds for their query; other platform reads have 10. An organization runs at most 8 of
  them at once on one engine process, and fewer while it is busy. A step
  over that waits as `ready` with reason `capacity` until its turn, and its
  own timeout starts when it reads.
- **Searches leave room for people.** An organization can run only a few
  searches at the same time. Workflows use at most half of those places, and
  leave the other half for people. This holds for `search.query@2`.
  - A read step that finds no place waits as `ready` with reason
    `destination_busy` and the `detail_code` `searches_busy`. It holds
    nothing meanwhile, and waits for as long as its run has time, or the
    parallel group or subflow that it is in. The wait doesn't count against
    the step's `timeout_s` or its retries. When that time ends first, the
    step ends with `destination_busy`, and nothing was searched.
  - Steps that wait don't start strictly in the order in which they asked.
    A later step can get a place first.
  - When the search service itself has no room, for any organization, the
    `detail_code` is `search_service_busy`. The step waits the same way, but
    the pause between tries grows, up to about a minute.
  - Code in an activity that reads a search waits only within its own time,
    at most 120 seconds. When that time ends first, the step ends with
    `destination_busy` too. A `w.poll` that searches waits within its own
    `timeout_s`.
  - **When a rule can start many runs at once, search in a read step,** and
    pass the result to the activity. With places for 5 searches of 20
    seconds each, a burst of 60 runs needs 4 minutes, which is more than an
    activity has.
- `ioc.prevalence@1` counts each window apart. Do not add the windows up: a
  host can be in several. Hashes, domains and IPs match in any case.
- `lookup.get@1` answers `found: false` when the Lookup is there and does not
  have the key. When there is no such Lookup, because it was deleted, renamed,
  misspelled or expired, or an access tag hides it from the workflow's identity,
  the step fails with `conflict` and the `detail_code` `lookup_not_found`. If you
  catch that with [`except Failed`](failures.md), do not go on as if the key was
  not on the list. A disabled Lookup is read like any other.
- `lookup.get@1` compares a key exactly, with its case: `DC-1` does not find
  `dc-1`. Write host names in the Lookup as the sensors report them.
- `lookup.get@1` refuses a lookup or an entry that is larger than one read
  returns, with `lookup_too_large` or `lookup_value_too_large`. A key that the
  lookup holds both as a plain and as an optimized entry returns the
  optimized value, as the rest of the platform does.

For example, an activity that lists the hosts that ran a file in the last
day. A flow cannot build text, so the activity writes the query, and checks
the hash before it puts it there:

```toml
[reads.search]
operation = "search.query@2"
binding = "lc"
projection = ["/rows", "/stopped", "/missing"]
max_calls = 1
```

```python
import re


def complete(page):
    """True when this one page saw everything in its window"""
    missed = sum(c for name, c in page["missing"].items() if name != "other_reasons")
    return page["stopped"] == "end" and not missed


def hosts_that_ran(ctx, inputs):
    sha256 = inputs["hash"].lower()
    if not re.fullmatch(r"[0-9a-f]{64}", sha256):
        return {"hosts": [], "complete": False}
    query = (f'plat == windows | CODE_IDENTITY | event/HASH == "{sha256}" '
             '| routing/hostname as host routing/sid as sid')
    found = ctx.read("search", {"query": query, "start_ms": ctx.clock - 86_400_000,
                               "end_ms": ctx.clock, "limit": 100}, key="hosts")
    hosts = sorted({(row["data"]["host"], row["data"]["sid"]) for row in found["rows"]})
    return {"hosts": [{"host": h, "sid": s} for h, s in hosts], "complete": complete(found)}
```

The activity reads one page: its read has `max_calls = 1` and no `/cursor` in
the `projection`. When it is not `complete`, there may be more hosts. To get
them, set up the read as in [Read a search in pages](#read-a-search-in-pages).

Each row has `mtd`, with the event's `id`, its time `ts` in milliseconds and
its `stream`, and `data`. Without the last part of the query, `data` is the
whole event, with `routing` and `event`. With it, `data` holds the named
fields, `mtd.projection` is `true` and `mtd.ts` is `0`. Name
`routing/event_time` in the query when you need the time:

```json
{"rows": [{"mtd": {"id": "...", "ts": 0, "stream": "event", "projection": true},
           "data": {"host": "ws1", "sid": "..."}}],
 "stopped": "end",
 "missing": {"large_events": 0, "large_rows": 0, "read_errors": 0, "unreadable": 0,
             "too_slow": 0, "other": 0, "other_reasons": []}}
```

### Count events with a search

A query that counts and groups returns one row per group. This activity
lists the programs that started most often in the last day, with the same
`[reads.search]` and `complete` as above:

```python
def top_programs(ctx, inputs):
    query = ("* | NEW_PROCESS | * | event/FILE_PATH as path COUNT(event) as n "
             "GROUP BY(path) ORDER BY(n desc)")
    found = ctx.read("search", {"query": query, "start_ms": ctx.clock - 86_400_000,
                               "end_ms": ctx.clock, "limit": 100}, key="top")
    top = [{"path": row["data"]["path"], "count": row["data"]["n"]} for row in found["rows"]]
    return {"top": top, "complete": complete(found)}
```

Each row is one group, such as
`{"n": 17267, "path": "/usr/bin/getconf"}` in `data`.

- `data` holds the group's fields and its count. `mtd.ts` is `0`, because a
  group has no single time.
- The page keeps the first groups in the order of `ORDER BY`, up to `limit`
  and 48 KiB. Without it, the order is not defined, and neither is which
  groups you get.
- With more groups than one page holds, `stopped` is `limit` and the
  `cursor` reads the next ones. When `missing` counts something, the search
  passed over some events, so a count can be low.
- A count reads every event of the window, while a plain search stops at its
  first rows. Keep the window as short as the question allows: the step's
  wait for its query, above, applies to counts too.

To count alerts, search the `detect` stream. A detection's own fields are at
the top level, so its name is `cat`, not `event/cat`. This activity counts
the alerts of the last day by rule and host:

```python
def alerts_by_rule_and_host(ctx, inputs):
    query = ("* | * | * | cat as rule routing/hostname as host COUNT(event) as n "
             "GROUP BY(rule host) ORDER BY(n desc)")
    found = ctx.read("search", {"query": query, "stream": "detect", "start_ms": ctx.clock - 86_400_000,
                               "end_ms": ctx.clock, "limit": 100}, key="alerts")
    groups = [{"rule": row["data"]["rule"], "host": row["data"]["host"], "alerts": row["data"]["n"]}
              for row in found["rows"]]
    return {"groups": groups, "complete": complete(found)}
```

Each row is one rule on one host, such as
`{"rule": "suspicious-script", "host": "build-04", "n": 343}` in `data`.
An alert without a host, such as one from a cloud adapter, has an empty
`host`. The search needs `insight.evt.get`, like any other.

### Read a search in pages

`search.query@2` reads one page of a search: up to `limit` rows (1 to 100, 10
by default) and 48 KiB of them. Pass `cursor` back, with the same `query`,
`start_ms`, `end_ms` and `stream`, for the next page. It is empty when nothing
is left. `limit` may change between pages.

A flow cannot loop, so read the pages in an activity. This one reads up to 4
pages, with `max_calls = 4` in its `[reads.logons]`, and says whether the
search saw everything in its window:

```toml
[reads.logons]
operation = "search.query@2"
binding = "lc"
max_calls = 4
```

```python
def failed_logons(ctx, inputs):
    rows, count, cursor, missing = [], 0, "", 0
    for n in range(4):  # 4 full pages and their cursors fit in the 256 KiB of a step
        args = {"query": inputs["query"], "start_ms": inputs["start_ms"],
                "end_ms": inputs["end_ms"], "limit": 50}
        page = ctx.read("logons", args | ({"cursor": cursor} if cursor else {}), key=f"page-{n}")
        count += len(page["rows"])
        rows = rows or page["rows"]  # the first page with rows: 48 KiB at most, the output has 128 KiB
        missing += sum(c for name, c in page["missing"].items() if name != "other_reasons")
        cursor = page["cursor"]
        if not cursor:
            break
    return {"count": count, "rows": rows, "complete": page["stopped"] == "end" and not missing}
```

`stopped` says why the page ends:

| `stopped` | Meaning | `cursor` |
| --- | --- | --- |
| `end` | The whole window was read | Empty |
| `limit` | The page is full | Goes on after its last row |
| `time` | The time of this read was over, or the page had rows already and found no place to search on. There may be more, and the page can have few rows or none. | Goes on there |
| `cut` | The search service ended the search early and can't go on: too many groups, too much memory or too many rows | Empty |

`missing` counts what this page passed over: `large_events` (events the search
does not look at because of their size), `large_rows` (rows over 48 KiB),
`read_errors`, `unreadable` and `too_slow` (batches of events that could not be
fetched, could not be read, or took too long). `other` counts reasons without a
count of their own, and `other_reasons` names up to 8 of them. When all are 0
and the last page says `end`, the search saw everything in its window.

- **A cursor is for the activity that reads the pages, not for later.** It
  lasts an hour, and 15 minutes at most in the middle of a result of the search
  service. After that, the next page ends with `cursor_expired`, and so does a
  cursor whose workflow identity changed its access scopes since the search
  began. Read the search again from its beginning then.
- **A cursor works only for the same search:** the same organization, workflow
  identity, query, window and stream. Any other use is refused with
  `invalid_request`. What is in it is encrypted.
- **A retried activity** gets the pages it read already, with their cursors, and
  goes on after the last one. When that one is too old by then, the next page
  ends the step with `cursor_expired`, and no retry runs. Keep the retries of
  such a step close together, or search in a new step to begin again.
- Rows come in the order in which the search service finds them. A page that
  starts a new part of the search needs a place for searches. Before it has
  any rows, it waits for one; see
  [Detections, events and searches](#detections-events-and-searches). With
  rows already, it ends with `stopped: time`, and its cursor goes on there.
- The whole answer of each page, cursor included, counts toward the 256 KiB
  that a step may read. Name the fields that the workflow needs in the query,
  so that the rows are small. The query and the cursor count toward the 8 KiB
  of the arguments of a read.
- An activity returns at most 128 KiB, less than 4 full pages hold. Return a
  count, a summary or the fields that the flow needs, not every row. Bound
  what you keep by whole pages or by bytes, not by a number of rows: a page
  holds 48 KiB, however few rows that is. The example returns the count of all
  rows and the rows of the first page that has any.

## Where IP addresses are

`ip.locate@1` tells where public IP addresses are and whose network they
belong to. It uses `lc@1` and needs `org.get`, with no approval, no extension
and no key of another service. The data is the same as in the
[IP geolocation API](../../5-integrations/api-integrations/ip-geolocation.md#through-the-rest-api):
the free monthly city and network data of DB-IP. No address is sent to
another service.

- `ips` takes up to 1,000 IPv4 and IPv6 addresses as text. `fields` names
  what each entry may have: `ip`, `scope`, `country_code`, `country`,
  `continent_code`, `is_eu`, `region`, `city`, `latitude`, `longitude`, `asn`
  and `as_org`. Without `fields`, an entry may have all of them.
- `results` has exactly one entry for each address, in the same order, also
  for an address that is in the list twice. Text that is not an address
  doesn't fail the read: its entry has `scope: invalid` and nothing else, so
  find its text by its place in the list.
- `scope` is `public`, `private`, `reserved` (loopback, multicast,
  documentation and the like) or `invalid`. Only a public address has a
  location.
- **What is not known is left out**, never `null` or empty. Read each field
  with a default, such as `place.get("city", "")`. The build refuses
  `results[0]["city"]`.
- A location says about where a network is used, not where a person is. The
  country is the most reliable part. A city is an estimate that can be missing
  or wrong, so don't block anything on a city.
- `data_version` is the month of the data, such as `2026-12`. `attribution`
  holds `text` and `url`, the credit that the license of the data
  ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) asks for: "IP
  Geolocation by DB-IP", with a link to <https://db-ip.com>. Show it, as a link,
  in any page or message where a person sees a location.

**How many addresses one read takes depends only on `fields`**, never on the
addresses. So a list that passes a test doesn't fail later because its answer
is larger.

| `fields` | Addresses in one read |
| --- | --- |
| `country_code` and `asn` | 1,000 |
| `ip`, `scope`, `country_code` and `asn` | 560 |
| `country_code` and `as_org` | 440 |
| `country_code`, `asn` and `as_org` | 380 |
| `scope`, `country_code`, `city`, `latitude` and `longitude` | 280 |
| All, or no `fields` | 100 |

For other fields, the `limits` of the operation in the
[catalog](connectors.md#read-a-catalog-entry) give the count: `results_bytes` divided by the sum of the `<field>_bytes` of the fields,
rounded down to a ten, and at most `addresses` (1,000).

A read with more addresses is refused with `too_many_addresses`, in a test
and in a run alike, and nothing is looked up. Ask only for the fields you
need. For a longer list, split it in an activity and read each part with
`ctx.read`. The arguments of this read can have 64 KiB, which 1,000 valid
addresses always fit. Longer text that is no address can pass that, and the
step then fails with `user_error`. The other [limits of a read](language.md#what-ctx-gives-an-activity)
still apply, such as 256 KiB of answers for all the reads of a step. With
`country_code` and `asn`, that is 6,000 addresses in one step: 6 reads of
1,000.

When the data is not loaded yet, the step waits for it with the reason
`ip_data_not_loaded`, for up to 2 minutes and never past the step's time
limit. That uses none of the step's retries. A read in an activity waits the
same way. If the data is still not there, the step fails with
`ip_data_not_loaded`. That doesn't happen in normal operation.

This flow of a login workflow asks for an alert when a sign-in comes from
outside the United States and Canada, and skips it otherwise. A private
address has no country, so the flow checks `scope` first:

```toml
[reads.where]
operation = "ip.locate@1"
binding = "lc"
projection = ["/attribution", "/results"]
max_calls = 1
```

```python
where = await w.read("where", "where", args={"ips": [event["src_ip"]], "fields": ["scope", "country_code"]},
                     timeout_s=30)
place = where["results"][0]
if w.branch("abroad", place.get("scope", "") == "public"
            and place.get("country_code", "") not in ["US", "CA"]):
    return {"alert": True, "country": place.get("country_code", ""), "credit": where["attribution"]}
return {"alert": False}
```

Whatever shows `country` to a person shows `credit` with it.

This activity adds the country and the network owner of a list of addresses
to a ticket, up to 880 of them in 2 reads of 440. It skips text longer than
an address can be, so the arguments of a read stay within 64 KiB, and stops
before its output nears the 128 KiB that an activity may return:

```toml
[reads.owners]
operation = "ip.locate@1"
binding = "lc"
projection = ["/attribution", "/results"]
max_calls = 2
```

```python
def owners(ctx, inputs):
    ips = [ip for ip in inputs["ips"] if len(ip) <= 45][:880]
    lines, size, credit = [], 0, {}
    for n, start in enumerate(range(0, len(ips), 440)):
        part = ips[start:start + 440]
        found = ctx.read("owners", {"ips": part, "fields": ["country_code", "as_org"]}, key=f"part-{n}")
        credit = found["attribution"]
        for ip, one in zip(part, found["results"]):
            line = ctx.printable(f'{ip}: {one.get("country_code", "?")} {one.get("as_org", "")}', 200)
            size += len(line.encode()) + 4
            if size > 96 * 1024:
                return {"lines": lines, "credit": credit, "complete": False}
            lines.append(line)
    return {"lines": lines, "credit": credit, "complete": len(ips) == len(inputs["ips"])}
```

Pass `lines` and `credit` to the step that writes the ticket, within the
size that its write takes, and show `credit` as a link below the lines.

## Notify a person

The Feedback extension runs in the United States. A workflow in an
organization of another region that sends a message sends its contents to
the United States. See [Where data runs](index.md#where-data-runs).

`notify.person@1` sends a fixed notice to a channel of the
[Feedback extension](../../5-integrations/extensions/limacharlie/feedback.md).
The notice has a title and a link to the run, or to a step with `step`. It
holds no text from the workflow: the details are on the run page. This is the
same notice that [`extension request`](requests.md) sends.

Declare a connection with the adapter `feedback@1`, grant
`ext-feedback/send_notification` in `extensions`, and give the identity
`ext.request`. The action's `target` must be the `channel`:

```python
await w.effect("notify", "notify.person@1", connection="feedback", target="soc",
               args={"channel": "soc"}, operation_key=event["detect_id"], timeout_s=30)
```

`notify.person@2` also sends text that the workflow writes. See
[Send your own text](requests.md#send-your-own-text).

`notify.fleet@1` sends a fixed notice that a workflow needs attention, with a
link to the [page of all organizations](multi-org.md#a-view-over-all-organizations)
in place of one run. `kind` is `failure`, `approval` or `limit`, and
`workflow` names the workflow. It goes through the same connection and grant
as `notify.person@1`, and the action's `target` must be the `channel`.

### When a message reaches nobody

When the Feedback extension knows that nobody got a message, for example
after a refused login or recipient, `notify.person@1`, `notify.person@2` and
`notify.fleet@1` end at once with `not_sent`, and no person has to settle
them. The [`detail_code`](#when-a-destination-refuses) says what to check.
The operation key stays free, so the same message can go out again once the
cause is fixed.

- An organization that is not subscribed to Feedback sends nothing: the step
  ends `not_sent` with the `detail_code` `extension_not_subscribed`.
- A channel that Feedback lacks, or that cannot deliver, is refused before
  anything is sent: the step ends `invalid_request` with the `detail_code`
  `channel_not_found` or `channel_unusable`.
- `channel_busy` is different: Workflows sends the same message again within
  the step's time limit, under the same approval while it is valid, and the
  step ends `destination_busy` only when the time runs out. It never sends
  again after a send whose outcome was unclear.
- Any other failure, or an answer that takes longer than 10 seconds, leaves
  the outcome unknown: people may have got the message, and a person has to
  [settle it](operations.md#reconcile-an-unknown-write).
- A mail that some of its recipients got counts as sent.
- An alert or an approval message that reached nobody shows
  `message: not_sent` in [`workflow monitors`](governance.md#monitors-and-health-thresholds),
  with the same `detail_code`.
  It is not sent again, except a message that only lacked a token of the
  platform, which is tried for two minutes, and the notice about workflows
  that need a rebuild. The approval waits on.
- Workflows keeps only the code and its sentence, not what the service
  answered, because that can hold addresses.

## Sync a linked case and Jira issue

`jira.inspect@1` and `jira.sync@1` read the linked case.
Cases runs in the United States and stores its data there. A workflow in
an organization of another region that uses one of these operations sends
that step's data to the United States. See
[Where data runs](index.md#where-data-runs).

Use this when an existing LimaCharlie case and Jira Cloud issue should share a
status change or a public note. Each run transfers one change in one direction.
You choose the trigger, direction and status mapping.

Bind `jira@1` to a shared connection using `basic` authentication and your
tenant's exact hostname under `atlassian.net`. Store the email address and API
token together in a Secret, separated by a colon. Grant the connection,
hostname and operations in policy. The policy must also set `identity` to a
Secret with a LimaCharlie API key that has access to the case: `jira.inspect@1`
and `jira.sync@1` read and write the case with it. Without `identity`, the
policy is refused with `REFERENCE_INVALID` on `identity`. Keep credentials and comment bodies out of the event.

1. Call `jira.inspect@1` with the case number, case UUID, Jira project ID and
   issue ID. Set `origin` to `cases` or `jira`.
2. For `field: status`, supply `case_status` and `jira_status`. Include
   `transition_id` only when writing to Jira. For `field: comment`, supply
   `source_id` with the case event UUID or Jira comment ID instead.
3. Check the returned decision. Only `send` proposes a write. A `matched`
   or `echo` result needs no action. Keep `local_only` content at its source.
   Review a `conflict` on both records. For `pending`, investigate the
   outstanding operation before making a manual change.
4. For `send`, pass the original `link`, returned `plan` and stable `event_id`
   to `jira.sync@1`. Use the issue ID as the target and the event ID as the
   operation key. Obtain approval for this exact change.

Only single-paragraph plain text can transfer between public case notes and
explicitly public Jira Service Management comments. The Jira APIs must agree
on the text and visibility. Role-restricted and group-restricted comments
stay private. Sync cannot create tickets, delete comments or change visibility.

Its writes to Cases name the run that made them, so the workflow does not
[start again on its own change](triggers.md#avoid-loops). A status change
carries that source, and a new note goes through the Cases extension's
`add_case_note` under the sync's operation key. So grant
`ext-cases/add_case_note` in the policy too: without it, a sync sends
nothing. A run that started under a policy without that grant ends the sync
step `blocked` with `authorization_revoked`, and the job's detail names the
grant. Add it, then start the run again. An edit of a note's text carries the source as well. An older Cases
extension ignores it there, and an edit that the sync copies from Jira can
then start the workflow again. That start finds the pair in step and
answers `echo`.

Workflows rechecks both records before writing and reads them after delivery.
Cases checks the previous update time or note edit count on the write. Jira
can still change between the last check and the write. Workflows saves the
paired IDs and revisions so a reflected update can be recognized.

For a new status sync, Workflows compares the two statuses with the last
confirmed pair. An unrelated comment or label edit between syncs does not
count as a status change. If both statuses changed, review the conflict.
If a record changes after you inspect it but before delivery, inspect it
again and approve the new plan.

An uncertain delivery blocks further writes on that pair. Workflows never
resubmits it automatically. After checking both records, an operator can
[release the hold](operations.md#release-a-hold-for-future-changes).
Existing plans then expire. Workflows keeps the link between paired comments.

**Check both sides before approving a new sync.** After you release a status
update or comment edit, Workflows compares current values until it confirms
a new write to that field. A `matched` result sends nothing and does not
restore conflict detection. If both sides change later, the plan can say
`send` instead of `conflict`. Approving it could overwrite the other edit.
Compare the latest status or comment on both records and resolve any
differences before approving the direction of the change.

If a comment creation lost its reply, the original source comment stays
blocked to avoid creating a duplicate. Other comments can sync with separate
approval.

## Review an account suspension

Use `okta@1` for an account identified by its immutable user ID. To configure
a shared connection, store the raw API token in a secret. In
`workflow_connection`, set `kind` to `api_key`, `header` to `Authorization`,
`host` to your directory hostname and `secret` to the secret reference.
The adapter supplies the `SSWS` prefix. Never put the token in a workflow
input. Use a hostname directly under `okta.com`, `okta-emea.com` or
`oktapreview.com`.

Map the package alias to the connection name in the binding profile and
in `shared_connections` in the policy. Include the hostname in `http_hosts`.
Grant `okta.user@1` and `okta.suspend@1` on that alias and in policy.
You can rotate the token at any time: put the new value in the same Secret.
After you change the connection's hostname or recreate it, the next start
makes a [new release](releases.md#when-to-write-the-policy-again), which waits
for its approval when the policy requires review.

1. Read the user with `okta.user@1`. Check the directory ID, operator ID,
   account ID, status and revision. Only an active account other than the
   operator qualifies.
2. Create a suspension intent. Use the user ID as the target and the event
   ID as the operation key. Pass `org_id`, `principal_id`, `user_id`,
   `expected_status` set to `ACTIVE`, `expected_revision` exactly as read
   and `event_id`. To have another person review the intent, name them in
   the policy's `approvers`; see [Who can decide](operations.md#who-can-decide).
3. After approval, the adapter checks those identities and the account
   version again. A change at the provider can still occur between this
   check and the suspension request.
4. Read the user again. Report suspension only after observing `SUSPENDED`
   in the same directory. An acknowledged request alone leaves the outcome
   unconfirmed. If the reply is lost, check the account and resolve the
   uncertain operation before making another request.

Workflows never automatically reactivates an account.

## Review an email and check quarantine

Use the three mail operations on the same `lc@1` connection. Grant
`mailsec.get` to read messages and actions. Quarantine also needs
`mailsec.act` and an approval for the exact message and request.

1. Call `mail.message@2` with the permanent `msg_uuid`. The workflow gets
   the message ID, provider, mailbox ID, verdict and update time. Email
   Security can audit this detail read even though the workflow receives
   no message body. For a message the organization does not have, or has
   no longer, it answers `found: false` with `msg_uuid` alone. A refusal of
   the identity ends the step at once with `access_denied`, and a lost answer
   is `unknown`, so the step's `retry` applies. `mail.message@3` also returns `sender`, `sender_domain`
   and `subject` as the message claims them. Anybody can write those, so do
   not decide on them alone. A long subject is cut (`subject_cut: true`), and
   a sender that is too long or holds control characters is left out. Grant
   it on the same connection as the other mail operations.
2. Decide what to recommend. For example, if a user clicked a malicious
   link, prioritize reviewing their sign-in activity. Supply interaction
   evidence from a trusted event. Missing evidence leaves the interaction
   unknown.
3. To propose quarantine, set the target to the message ID. Pass `msg_uuid`,
   `provider`, `mailbox_id`, the exact `updated_at` as `expected_updated_at`,
   a reason, and a stable `event_id` that also serves as the operation key.
   Set `placement` to `organization_policy`. Reviewers should check the
   organization's fallback policy before approving. The destination can
   use a folder fallback. Workflows rechecks the message before sending,
   but a mailbox change can still race the request. `mail.quarantine@2`
   needs `mailsec.get` too. Its refusals mean
   nothing was moved, and the step ends at once: `message_changed` when
   the email is not the one that was approved, `message_not_found`,
   `mail_not_enabled` or `access_denied`.
4. Check `mail.action@1` with the original arguments as `request` and
   the returned `action_id`. After a lost reply, an empty action ID requests
   a bounded search for the matching audit entry. An inconclusive search
   leaves the outcome unknown. Avoid submitting a second request.

The initial response describes dispatch. Only `quarantine_observed` reports
that Microsoft confirmed the requested placement at `completed_at`. The
message may have moved since. `already_quarantined` means the message was
already there. `fallback` describes the configured folder path.
`unconfirmed` leaves placement unresolved, even when the action returned
`ok`.

### Quarantine every copy of an email

A phishing email often reaches many mailboxes. `mail.copies@1` lists its
copies, and `mail.quarantine_copies@2` quarantines exactly the listed ones
after one approval. All three need Email Security in the organization, else
they refuse with `mail_not_enabled`. The reads need `mailsec.get`, and the
quarantine `mailsec.act` and `mailsec.get`.

1. Read the copies with `mail.copies@1` and the `msg_uuid` of one of them. It
   lists up to 200: the one you asked for first, then the newest. `total`
   counts them all, and `more: true` says that the list does not have every
   one. `mailbox_id` and `mailbox_address` are in lower case. To leave a
   mailbox out, compare in lower case too (`mailbox.lower()`): an ID in mixed
   case matches nothing, and that mailbox is quarantined as well. An email without a `group_id` has no known copies, and the list holds
   only itself. Quarantine it with `mail.quarantine@2`.
2. Propose `mail.quarantine_copies@2` with the `copies` as listed, the
   `group_id`, a `reason`, a stable `event_id`, and `decided_on`: the
   `msg_uuid` and `updated_at` of the message whose verdict you judged, as
   `mail.message@3` read them. The intent's `target` is the `group_id`, and
   its `operation_key` is the `event_id`. The approval covers exactly that
   list, with every mailbox, placement and version. Another list, also the
   same in another order, needs another approval, and a copy that arrives
   later is not in it.
   - `mail.copies@1` lists no verdicts and is read after the verdict. When
     its list does not have the judged message at exactly that version, the
     message changed since you judged it. Any change counts, also a move by
     its owner. That is normal: nobody is asked and nothing is sent. When the
     plan has both as fixed values, the build says so. Workflows checks it where `w.intent(...)` builds the
     action, before the approval, so a `try` around the step does not see it.
   - Compare the `updated_at` of the message with the one in the list in the
     activity that prepares the arguments, and branch on it in the flow: read
     and judge the message again, or ask a person.
   - In a `w.map` with `mode="settled"`, only that item ends, with the reason
     `decision_outdated`. An `except Failed` around a `w.group` or `w.subflow`
     that builds the intent runs its handler, with the reason `child_outcome`.
   - Otherwise the run fails with `decision_outdated`, also in a test, where
     `run.detail` says why.
   - The approval has `decided_on` in its `fields`, and
     `copies_without_verdict`: how many of the listed copies have no verdict
     that anybody read.
3. Before the job starts, Workflows checks the list against Email Security:
   copies of one email (`not_one_group`), in the mailboxes that the reviewer
   saw (`invalid_request`). It looks for them among the 5,000 newest copies
   (`too_many_copies`). For an email with more, use the group action of Email
   Security.
   - It also reads the message in `decided_on` again, also after a long
     approval. When it changed or is gone, no copy moves: the step ends with
     `message_changed`, and an `except Failed` around the effect catches it. Read the message, decide again and ask for a
     new approval, with an `event_id` and an operation key of their own, for
     example with the new `updated_at` in them. With the old ones the step ends
     `operation_conflict`, which `except Failed` does not catch.
4. The result says that Email Security accepted the job (`bulk_id`), not that
   an email moved. Read `mail.copies_action@1` with the `bulk_id` until its
   `state` is no longer `running`. Each copy is `ok`, `skipped` (nothing to
   do), `changed` (it changed after it was listed, and was left alone),
   `failed`, `alert_only` (the organization's email policy moved nothing,
   which is not a success), `not_found` or `pending`. `stalled` means that
   the job makes no progress, and `interrupted` that it ended early: the
   copies still `pending` were not done.

After a lost reply, Workflows looks up the job of this list and never sends it
again. When it cannot find it, the write stays `unknown` for a person to
[settle](operations.md#reconcile-an-unknown-write).

## Request a sensor quota increase

Use `quota.sensor_plan@1` to check whether the organization needs more
sensor capacity. Planning requires `sensor.list` and makes no billing change.
The usual billing rules apply to a quota change. Grant `billing.ctrl` only to an identity
that should be able to request one.

For example, suppose weighted usage is 98 and the enforced quota is 100.
With `headroom` of 10, the organization needs room for 108. An `increment`
of 20 produces a proposed quota of 120. Set `ceiling` to the highest quota
you allow and `cooldown_seconds` to the minimum time between acknowledged
requests. The plan returns `limit` if one increment cannot cover the need
or would exceed the ceiling.

Only continue when the plan returns `raise`. Declare both operations on
the same `lc@1` connection. Set the `quota.sensor_raise@1` intent target to
`sensor_quota` and use the same stable source event identifier for `event_id`
and the operation key. Copy the four planning settings, `revision`, `desired`
and the observed `quota` as `expected_quota`. Get approval for that intent
before applying it. Workflows checks usage and quota again before submission.

The result reports the absolute quota `requested`. Check enforcement separately.
An exact repeat of the event can return its original acknowledgement. If a
reply is lost, further workflow increases for the organization pause. Check
the billing record before taking any manual action. A matching quota alone
cannot identify who changed it. If enforcement falls below the last
acknowledged request, the plan reports `drift`. Independent billing clients
can still change the quota.

After checking billing, an operator can [release the hold](operations.md#release-a-hold-for-future-changes).
This invalidates prior plans and starts the original cooldown again. The
last acknowledged quota stays unchanged. Read a fresh plan and obtain
new approval before requesting a new increase.

## Connections

`okta@1`, `jira@1` and [`http@1`](http.md) use a shared connection: a `workflow_connection` record
with the host, the kind of credential and a reference to a
[Secret](../../7-administration/config-hive/secrets.md). Never put the
credential itself in the record.

1. Create the Secret, which needs `secret.set`, then the
   `workflow_connection` record. Do not use the Secret of the policy's
   `identity`.
2. In the profile, map the package's alias to the record:
   `connections: {directory: main}`.
3. In the policy, grant the same pair, `shared_connections: {directory: main}`,
   and list the hostname in `http_hosts`.

The policy's own `connections` field, which describes a connection inline,
does not work with any operation of today's catalog.

To rotate the credential, put the new value in the same Secret. The next read or
write uses it, also in runs that already started, and there is nothing else to
do. After you change the
connection's `host`, `kind`, `header` or `secret`, or recreate the connection
or its Secret, the next start makes a
[new release](releases.md#when-to-write-the-policy-again), which waits for its
approval when the policy requires review. You then
[cannot roll back](releases.md#when-a-rollback-is-refused) to a release made
before the change.

A connection record does not add a new service. Only the operations in the
[catalog](connectors.md) can use it.

### Who the workflow acts as

A workflow acts as the account whose credential is in the Secret. A new value
can belong to another account of the same host, and no policy write or review
is needed for it.

- **Jira.** Jira writes do not check the account. Anyone who can change the
  Secret of the connection decides which Jira account the workflows write as.
- **Okta.** A suspension goes out only from the account and directory that read
  the user in the plan. With a token of another account it ends as `conflict`:
  read the user again, then propose the suspension with a new operation key and
  ask for a new approval.

Give `secret.set` only to people and keys that may decide this.

## Check a connection

This tries a connection of a release with its real credentials:

```bash
limacharlie --oid "$OID" workflow connection check --workflow score-entity \
  --release-sha256 "$RELEASE" --connection okta --operation okta.user@1 \
  --consent --idempotency-key "$KEY"
```

The release must be live. You need `workflow.get`, `workflow_policy.get`,
`workflow.exec` and `workflow.evidence.get`. What the check does depends on the
connection:

- **A connection to a product in the catalog**, such as Okta: the check runs one
  read, and the package must declare that read on the connection. A successful
  check proves that the host answers and accepts the credential. It does not
  prove that a write will be accepted.
- **A connection to an [outside service](http.md)**: the check does not call the
  service. `--operation` is `http.get@1` when the package declares a read on the
  connection, `http.query@1` when it declares an `http.query@1` read, or
  `http.send@1` when `operations` of the connection in
  `workflow.toml` lists it. When something is wrong, the answer has a `code` and
  a `message` that says what to correct. When it is `ok`, `checked` says what
  that stands on:

  - `signed_in`: the service took the credential. With `kind: oauth2` or
    `google_service_account`, the check gets an access token. With `aws` and a
    `role_arn`, it takes the role. With `aws` alone, it asks AWS whose key it
    is, if the policy's `http_hosts` has `sts.<region>.amazonaws.com`.
  - `form_only`: the Secret has the right form, and nobody was asked whether the
    service takes it. This is so for every other connection.

An answer of `unavailable` without a `code` says nothing about the connection:
Workflows could not check it at that moment, for example because the calls to
its host had all their places in use. Try again. A check that only reads the
Secret needs no place.

A check is refused while an [emergency stop](governance.md#emergency-stop)
holds the workflow, while the workflow is paused, and while an update
[waits for its review](releases.md#while-an-update-waits-for-its-review).

## Restores and callbacks

No operation supports an automatic restore or a callback today. `w.on_cancel`
and `w.restore` exist in the language for operations that will. To undo a
change, add a step that makes the opposite change, such as `sensor.rejoin@1`
after a `sensor.isolate@1` that answered `changed: true`. That step is part of the flow: it does not run after
a cancel, an emergency stop, a revocation or the run's deadline. See
[What stays behind](operations.md#what-stays-behind). To wait for another
system, use a [signal](operations.md#send-a-signal).
