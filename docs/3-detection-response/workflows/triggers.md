---
description: Start runs manually, from D&R rules, signed webhooks, schedules or parent workflows, and batch events per entity with keyed starts.
---

# Triggers

A trigger supplies inputs to the release the live policy selects. It never
bypasses the policy, revocation, admission limits or input validation.
Declare each trigger in `workflow.toml` (`triggers = [...]`) and allow it in
the policy.

| Trigger | Declare | Allow in the policy |
| --- | --- | --- |
| API, CLI and console | `manual` | `allow_manual: true` |
| D&R rule | `dr` | the rule name in `dr_rules` |
| Signed webhook | `webhook` | `webhook_secret: hive://secret/<name>` |
| Schedule | `schedule` | `allow_schedule: true` |
| Parent workflow | `subflow` | `allow_subflow: true` |

A rule starts a workflow for a sensor with an `acl:` tag only when its
`acl_scopes` cover every scope of the sensor: see [Sensors with an `acl:`
tag](#sensors-with-an-acl-tag).

## Manual and API starts

```bash
limacharlie --oid "$OID" workflow run start score-entity --input-file event.json --idempotency-key "$RUN_KEY"
```

`POST /v1/workflows/{oid}/runs` takes `workflow`, an `inputs` object and
`idempotency_key`, plus the optional keyed fields below. It needs
`workflow.exec`. The response is a receipt with the run ID and the release.
Keep the key with the exact request and repeat it to recover a lost reply;
a new key can start another run. A receipt is not a result: read the run to
follow it. One caller can start 36,000 runs an hour in an organization.

While no workflow engine of the region is ready, such as during an update,
a start is refused with `unavailable` and nothing happens. Send the same
request again with the same idempotency key; see [Errors](api.md#errors).

## Keyed starts

A start with a `key` batches events per entity. The key space is
`(workflow, source organization, key)`. Each key has a queue, and at most
one run owns a key at a time.

To group alerts into one case in the workflow itself, also when the event
does not carry the key, [claim the key](language.md#group-alerts-by-a-key).

- If a run owns the key, the event's inputs join that run's queue. The
  receipt's `outcome` is `queued` and carries the owner's `run_id`.
- If no run owns the key, a new run starts and becomes the owner. `outcome`
  is `started`.
- If no run owns the key and the workflow is at `max_active`, the event
  waits in the queue as a pending key, and a run starts when capacity frees
  up. `outcome` is `pending`, with no run yet. Keyed events are never
  refused because of active-run capacity, only because of the event and
  queue limits below.

| Field | Values | Effect |
| --- | --- | --- |
| `key` | 1 to 256 bytes, no control characters | The entity, usually a hostname, user or sensor ID |
| `delay_seconds` | 0 to 604,800 | A new run waits this long while its queue fills |
| `start_at_ms` | Epoch milliseconds, at most 7 days ahead | A new run waits until then. Not with `delay_seconds`. |
| `flush` | `true` | The start is due now, ignoring any delay. On an owned key, it wakes the owner now. |

One keyed event is at most 16 KiB. A run that starts from a pending key, or
that follows an earlier owner, starts without the delay and takes the
oldest queued event as its input. A delayed run counts as active for
`max_active`. The delay does not use up the policy's `run_seconds`, which
starts when the delay ends; see [Run limits](governance.md#run-limits).

The flow drains the queue with [`w.collect`](language.md#batch-events-per-key-with-collect).
A key is always scoped to its source organization, so the same hostname in
two tenants never lands in one batch.

```bash
limacharlie --oid "$OID" workflow run start score-entity --input-file event.json \
  --idempotency-key "$RUN_KEY" --key ws1 --delay 15m
limacharlie --oid "$OID" workflow queue list score-entity
```

`--delay` takes `90`, `90s`, `15m`, `1h30m` or `2d`. `queue list` pages the
queue: each entry has the source organization, key, depth, first event
time, flush and pending flags, and the owner run. Entries of
[restricted runs](operations.md#restricted-runs) are left out for callers
outside the scope, and `withheld` counts them.

These policy fields bound keyed starts. All are live controls.

| Field | Default | Meaning |
| --- | --- | --- |
| `queue.max_per_key` | 1,000 | The most unprocessed events per key |
| `queue.max_total` | 100,000 | The most unprocessed events for the workflow |
| `queue.ttl_seconds` | 86,400 | How long an event waits when no run owns its key, before it is dropped |
| `max_events_per_hour` | none | Keyed events plus starts per hour |
| `max_events_per_source_hour` | none | The same, per source organization, so one tenant cannot use up the whole `max_events_per_hour` |

A queued event never expires while a run owns its key, so a long `delay` or
`collect` loses nothing. Behind a very long run, an event is processed late,
not dropped. When no run owns the key, the event expires after
`queue.ttl_seconds`, counted from its arrival or from when the last run let go of
the key, whichever is later. A run lets go when it ends or at a
[`collect` that releases the key](language.md#batch-events-per-key-with-collect). A `workflow_events_dropped` health
event then says how many were dropped. The queue stays bounded by
`max_per_key` and `max_total`: a full queue refuses new events. A change of these
settings applies to events that arrive after it.

A start over a limit is refused, never dropped silently. The API answers
`budget_exceeded` (HTTP 429) with the reason `QUEUE_FULL` or
`LIMIT_REACHED`, the policy field and its value, for example
`queue.max_total is reached: 100000 events may wait for the workflow`. A
[health event](operations.md#health-events) names the limit too. A paused workflow refuses keyed events at the gate, so it
does not build a queue. When the owner run fails or is cancelled, its
ownership ends and leftover events start a successor run with
`trigger.kind = "key"`.

Size the queue for the largest burst. Set `queue.max_per_key` to the
largest burst you expect for one key, minus what the workflow takes out
meanwhile. If you don't know it, use 10,000, the highest value. Keep
`queue.max_total` above what all keys can hold at once. To see refusals,
`workflow health get` counts them per limit in `refusals_last_hour`, with
`queue_full` for full queues. `monitor.queue_depth` warns before
anything is refused: `workflow_queue_full` comes when that many events wait
in all the workflow's queues together. It counts every key, so to hear
before one hot key fills, set it below `queue.max_per_key`. See
[Health events](operations.md#health-events). To empty a burst into one
record, see [Empty a burst into one record](language.md#empty-a-burst-into-one-record).

## From a D&R rule

The `start workflow` response action starts a run, or queues an event for
one. It needs no `report` and works on every [D&R target](../alternate-targets.md).
The rule name must be in the policy's `dr_rules`, and the rule's writer
needs `workflow.exec`. Write the full name, such as `general.my-rule`.
Hive stores that form. A bare name still means the `general` namespace, but
Git Sync then writes the policy again at every sync, because the stored
record differs from your file.

Saving the rule does not check that the workflow exists, so check the name.
When the rule fires for a workflow that does not exist or has no live
release, no run starts, and the rule's organization gets a
[`workflow_trigger_refused`](operations.md#health-events) event
with `reason` `NOT_ACTIVE`. [Git Sync](../../5-integrations/extensions/limacharlie/git-sync.md#workflows)
warns about such a rule when it syncs it.

```yaml
detect:
  target: detection
  op: exists
  path: cat
respond:
  - action: start workflow
    workflow: score-entity
    key: '{{ .routing.hostname }}'
    delay: '{{ if ge .priority 4 }}0s{{ else }}15m{{ end }}'
    flush: '{{ if ge .priority 4 }}true{{ end }}'
    inputs:
      detect_id: '{{ .detect_id }}'
      priority: {$path: priority}
```

Critical detections start scoring at once. A low-priority detection starts
a run that waits 15 minutes while more detections for the same host queue
up. A later critical detection for that host wakes it.

On `target: detection` the detection's fields are at the top level: write
`.priority`, `.routing.hostname`, `.detect_id` and `$path: priority`, not
`.detect.priority`. The detection's original event is under `detect/`, for
example `$path: detect/event/COMMAND_LINE`.

`detection.get@1` does not return that event, so pass what the workflow
needs in `inputs`. One line passes the whole event with its JSON types:

```yaml
    inputs:
      detect_id: '{{ .detect_id }}'
      event: {$path: detect/event}
```

The rendered inputs must fit in 64 KiB. Over that, the rule cannot make the
start, and the rule's organization gets an error that names the rule. With a
`key`, Workflows refuses inputs over 16 KiB, and the rule's organization gets
[`workflow_trigger_refused`](operations.md#health-events). For events that
can be large, pass chosen fields instead, and cut long ones. This passes the
first 4,000 characters of the command line and says whether it was cut:

```yaml
    inputs:
      command: '{{ printf "%.4000s" (default "" .detect.event.COMMAND_LINE) }}'
      command_cut: '{{ $c := default "" .detect.event.COMMAND_LINE }}{{ ne (printf "%.4000s" $c) $c }}'
```

The cut counts characters and the limits count bytes, up to 4 per
character. See [Shorten a long value](../../4-data-queries/template-strings.md#shorten-a-long-value).
A workflow can also read the events around the detection later with
[`event.around@2`](actions.md#detections-events-and-searches).

| Field | Rules |
| --- | --- |
| `workflow` | A literal workflow name |
| `inputs` | Strings holding `{{` are templates and render strings. `{$path: ...}` copies one value with its JSON type. Keys are literal. A missing field [fails the action](#fields-that-can-be-missing). `secret`, `pivot` and `pivots` are refused. |
| `key` | Template or literal, 1 to 256 bytes. A key that renders empty fails the action; it never falls back to an unkeyed start. |
| `delay` | A duration in whole seconds, `0s` to `168h`, literal or templated |
| `flush` | `true`, `false`, or a template that renders `true`, `false` or nothing |
| `org` | A literal home organization ID. See [Send detections to a home organization](multi-org.md#send-detections-to-a-home-organization). |

The rendered inputs are at most 64 KiB, or 16 KiB with a `key`. A key cannot
hold control characters and is used exactly as rendered. Write it in quotes
on one line: a YAML `|` block adds a newline to every key, so saving the rule
fails. White space around a rendered `delay` or `flush` is ignored.

<a id="refused-starts"></a>
When Workflows refuses a start, it sends `workflow_trigger_refused` to the
rule's organization. Its `reason` is a [`reason_code`](api.md#errors) such as
`RULE_NOT_ALLOWED`, `NOT_ACTIVE`, `POLICY_PAUSED`, `INPUT_INVALID` or
`LIMIT_REACHED`. A workflow in a
[home organization](multi-org.md#send-detections-to-a-home-organization)
gives fewer reasons.

When the rule itself cannot make the start, nothing is sent to Workflows, and
the rule's organization gets an error that names the rule
(**Platform Logs > Errors** in the web app, or `limacharlie org errors`). The
causes are:

- The event does not have a field that `inputs`, `key`, `delay` or `flush`
  refers to, or a template failed.
- A `$path` matches more than one value, or holds one that is not JSON.
- The inputs are over 64 KiB, or over 256 values or 8 levels.
- The key rendered empty, over 256 bytes or with a control character.
- The rendered `delay` or `flush` is not one of the allowed values.
- The sensor has an `acl:` tag that the rule's `acl_scopes` do not cover.

A rule that keeps failing is switched off for a while, as for any other action.
Refusals because of an `acl:` tag do not count towards that.

The platform derives the start's idempotency key from the rule and the
document that fired it, so a re-evaluated detection does not queue twice.
See the [response-action reference](../../8-reference/response-actions.md#start-workflow).

### Sensors with an `acl:` tag

A [resource ACL](../../7-administration/access/resource-acls.md) keeps the
events and detections of a sensor to the members of a scope. A rule starts a
workflow for such a sensor only when its `acl_scopes` cover every `acl:` tag
the sensor has. `acl_scopes` stands next to `detect` and `respond`:

```yaml
detect:
  target: detection
  op: exists
  path: cat
respond:
  - action: start workflow
    workflow: score-entity
    inputs:
      detect_id: '{{ .detect_id }}'
acl_scopes:
  - soc
```

Two things have to know the scope, and they are separate:

1. **The rule**, so that it may start the workflow. Name the scopes in
   `acl_scopes`, which needs membership in each of them or `acl.set`. A rule
   that an organization API key saves can list
   [`'*'`](../../7-administration/access/resource-acls.md#rules-written-by-an-api-key)
   instead: the scopes that this key holds when the rule fires. Without them
   the start is refused, and the organization's error says which scopes are
   missing.
2. **The workflow's `identity`**, so that its steps may read the content. Add
   the name of its API key as an `api_key` member of each
   [scope record](../../7-administration/access/resource-acls.md#scope-records).
   The key also needs its usual permissions. A key outside the scope still
   reads the sensor's name, tags and online status with `sensor.get@2`. It
   does not see the sensor's detections, and cannot read its events or isolate
   it. For `detection.get@1` such a detection is not there: when it is new,
   the step waits and then ends with
   [`detection_not_stored`](actions.md#detections-events-and-searches).

The run is then [restricted to the same scopes](operations.md#restricted-runs).
Everybody else with `workflow.run.get` sees that it ran, when, and how it
ended, but not what it is about. Only members of the scopes can approve its
actions. So add the people who read and approve these runs to the scopes too.

Some events of such a sensor do not carry its `acl:` tags yet: deployment events
(`enrollment`, `sensor_crash`, `sensor_over_quota` and `deleted_sensor`) and
[artifact](../../5-integrations/extensions/limacharlie/artifact.md) events, with
the detections of artifact rules. A rule that matches one starts the workflow
without `acl_scopes`, and the run gets no scope from it.

!!! warning "The scope does not follow what the workflow sends out"
    A message, a ticket, a table record or a case that the workflow writes is
    open to everybody who can read it there. Put no restricted content in
    them that those people may not see.

For many organizations with one configuration, use the same scope names and
the same name for the workflow's API key everywhere: scope records match a key
by its name. The identity that applies the configuration needs `acl.set`, or
membership in each scope, in every organization. Only an organization API key
can save a new or changed rule with `'*'`. [Git
Sync](../../5-integrations/extensions/limacharlie/git-sync.md) does not carry
scope records, so create those with the API or the CLI.

A start in a [home
organization](multi-org.md#send-detections-to-a-home-organization) follows the
same rule. The scopes are those of the rule's organization, and a user needs
both: `workflow.run.get` in the home organization, and membership in the scope
in the rule's organization. See [Who holds a scope](operations.md#who-holds-a-scope).

### When a start can't begin at once

When the workflow engine does not answer, Workflows keeps the start and runs
it once the engine is back, as long as it is not older than the policy allows.

In a burst of alerts that comes faster than Workflows takes it, some starts
also wait. They can arrive minutes late, and out of order within a key.
An alert can also wait up to 25 seconds behind an earlier one with the same
key that is already late, and then arrives late itself. Alerts with other keys
don't wait for it.

Tens of thousands of starts can wait for one organization. Past that they are
refused, and the rule's organization gets a
[`workflow_trigger_refused`](operations.md#health-events) event with the
reason `CAPACITY_BUSY` and their number in `count`.

The policy's `max_start_delay_seconds` says how late a start may still begin:
0 to 21,600 seconds (6 hours), 7,200 (2 hours) by default. With 0, a start
that could not begin on time is refused. No start ever begins more than 6
hours late. Change it like any [live control](governance.md#live-controls).

After an outage, or in a flood of alerts, the starts that wait begin bit by
bit and not in order. With many thousands of them, some can get older than
this limit before their turn. They are refused as `START_TOO_OLD`, and both
organizations are told, as below. If your alerts are still worth handling
after more than two hours, raise the limit. If many alerts belong together,
give them a [key](#keyed-starts): events of a key that already has a run join
it, and don't wait for a turn of their own.

After an outage, the late alerts of a key can come in more and smaller runs
than usual, because their delay is already over when they arrive.

- A late start is checked when it arrives, against the policy, release,
  limits and budgets in force then. A paused or inactive workflow, or a rule
  that is no longer allowed, refuses it. Lifting a pause does not bring back
  the starts refused during it.
- `delay_seconds` counts from the match, not from the late arrival. A start
  whose delay is not over yet begins on time.
- A start older than `max_start_delay_seconds` is refused with the reason
  `START_TOO_OLD`. The rule's organization gets a
  [`workflow_trigger_refused`](operations.md#health-events) event for it.
- The workflow's organization gets one
  [`workflow_starts_late`](operations.md#health-events) event per workflow
  and outage, not one per start. In it, `too_old` counts the starts that
  were too old.
- `run get` shows `late_ms`, how many milliseconds later than asked the run
  began. It is absent for a run that began on time.

A flow reads the same number as `trigger["late_ms"]`. It is always a number:
0 for a run that began on time, for every start that neither comes from a
D&R rule nor from a [schedule](#late-and-missed-slots), and in a child run. Use it to skip an action that is no use any
more. This flow pages the on-call person only when the alert is less than 10
minutes old:

```python
from limacharlie.workflow import workflow


@workflow
async def main(w, alert):
    page = w.intent("page", "http.send@1", connection="pager", target=alert["host"],
                    args={"method": "POST", "path": "/v1/pages", "json": {"host": alert["host"]}},
                    operation_key=alert["detect_id"])
    if w.branch("fresh", trigger["late_ms"] < 600000):
        await w.effect("page_on_call", page, timeout_s=30)
    return {"paged": trigger["late_ms"] < 600000}
```

Read it by that name. A flow that returns or passes on the whole `trigger`
finds `late_ms` there only when it also reads `trigger["late_ms"]`. A replay
gives the value of the recorded run. In a test, set `late_ms` in the trigger
of a `dr` or `schedule` start; see [Write a pytest test](testing.md#write-a-pytest-test).

### When an organization starts very many runs

A region can hold back an organization that starts very many runs at once,
so that one burst does not take all the starts the region has. Some of its
starts then begin later. Nothing is refused for good, except as below.

- The starts of an organization are shared between its workflows. A
  workflow with up to 60 starts a minute never waits because another
  workflow of the same organization is busy.
- A start by a D&R rule waits in the queue for late starts and can begin in
  another order. Its run shows how late it began in `late_ms`.
- A start by a webhook, a person or an API key is accepted, and its run
  begins later: `not_before_ms` says when. The run's time limit counts from
  then. A run that waits counts as active, also for `max_active`.
- An event with a key that a run already has joins that run as always, also
  while the workflow is held back. For a new key, the run begins later, so
  the events of the key keep their order.
- Schedules and child runs never wait.
- A start that the policy refuses, for example because the workflow is
  paused, is refused as always and does not wait. A pause also ends the
  starts that already wait: they do not run after it.
- No start waits longer than `max_start_delay_seconds` (2 hours by
  default). A rule's start that would wait longer is dropped: the rule's
  organization gets a [`workflow_trigger_refused`](operations.md#health-events)
  event with `START_TOO_OLD`, and the start counts in `too_old`. A webhook or
  API start that would wait longer is refused with `CAPACITY_BUSY`: nothing
  happened, and the sender can send it again.
- With `max_start_delay_seconds: 0`, nothing that is held back waits: a
  rule's start is dropped at once, and a webhook or API start is refused with
  `CAPACITY_BUSY`. Use it when an action is only worth doing on time.

The workflow's [health](operations.md#numbers) shows how many starts had to
wait in the last hour, in `starts_held_last_hour`, and the
[`workflow_starts_late`](operations.md#health-events) event has
`reason: start_pace`, with `count`, `late_ms` and `too_old`. Waiting does
not change the health `state`, which stays `ok`. `starts_dropped_last_hour`
counts the starts that were dropped. No number says how many starts wait
right now.

### Fields that can be missing

Not every detection has a hostname. A template that names a field the event
does not have fails the action, and no run starts. Give it a fallback with
`default`:

| Where | Write | Result when the field is missing |
| --- | --- | --- |
| `inputs` | `'{{ default "" .detect.event.USER_NAME }}'` | Empty text |
| `key` | `'{{ default .cat .routing.hostname }}'` | Batches by detection name |
| `key` | `'{{ default "no-host" .routing.hostname }}'` | One shared batch for every event without a host |

`default ""` does not work in `key`: an empty key fails the action. A `$path`
has no fallback, so use a template for a field that can be missing.

### Avoid loops

Health events are also D&R inputs. Do not start the same workflow from its
own `workflow_*` events; see [Health events](operations.md#health-events).

A start from a D&R rule whose event a run of this same workflow caused,
such as a case update it wrote, is skipped. Health counts these as
`own_writes_skipped_last_hour`. The start is skipped only when that run
exists, belongs to this workflow, and still runs or ended at most 7 hours
ago. The mark that names the run is written by whoever wrote the event:
anybody who may edit cases can write a change that names a recent run as
its source, and so skip a start. A workflow that must see every change
should not start from such a rule. Loops across two workflows are still
possible, and their start limits bound them.

### What can start twice

A health event of Workflows, such as `workflow_run_failed`, can arrive twice.
A rule that starts a workflow from it, or from a detection made from it, still
starts one run, unless the inputs hold a value that differs each time, such as
the detection's `gen_time`. A rule that counts events, a stateful rule or a
suppression, can count a repeated one twice.

An event that a sensor or an adapter sends again after a lost connection can
also start a second run.

A [business key](actions.md#business-keys-and-receipts) made from the
detection ID stops a second write for the same detection. A resent event
can make a new detection with a new ID, though. Where that matters, build the key
from the event's own content, such as the ticket number or a hash, never from
the time. The second run then writes nothing again.

## Signed webhooks

A sender can start a webhook-enabled workflow with a shared secret of at
least 32 bytes. Put the secret in
[Secrets](../../7-administration/config-hive/secrets.md) and set the policy's
`webhook_secret` to `hive://secret/<name>`. Keep its value out of the
project, command lines and logs.

`POST /v1/workflows/{oid}/webhooks/{workflow}` with the exact input JSON
bytes, `Content-Type: application/json` and the headers below. The body is
a JSON object of at most 64 KiB, or 16 KiB with a key, sent without a
`Content-Encoding`. The URL takes no query string. Send each header at most
once.

| Header | Value |
| --- | --- |
| `X-Workflow-Timestamp` | Unix seconds in decimal, within 300 seconds (5 minutes) of the current time, before or after |
| `X-Workflow-Id` | A stable delivery ID, 1 to 128 of `A-Z a-z 0-9 _ -` |
| `X-Workflow-Signature` | The signature below |
| `X-Workflow-Key` | Optional key for a [keyed start](#keyed-starts), 1 to 256 bytes, with no leading or trailing space or tab |
| `X-Workflow-Delay` | Optional delay in seconds, 1 to 604,800. Leave the header out for no delay. |
| `X-Workflow-Flush` | `1` to flush. Leave the header out otherwise. |

The signature (version 2) is the lowercase hex HMAC-SHA256, keyed by the
secret, of:

```text
v2.<ts>.<oid>.<len(workflow)>:<workflow>.<len(id)>:<id>.<len(key)>:<key>.<delay>.<flush>.<body>
```

- `ts` is the timestamp header and `oid` the lowercase organization ID.
- `len(x)` is the UTF-8 byte length of `x` in decimal. An absent key is `0:`.
- `delay` is decimal seconds, `0` when absent. `flush` is `1` or `0`.
- `body` is the exact request bytes, last.

Because the key, delay and flush are signed, a captured request cannot be
moved to another key or delay. Use the CLI or SDK helper rather than
building the string by hand:

```bash
limacharlie --oid "$OID" --output json workflow webhook sign score-entity --secret-file key.bin \
  --delivery-id "$DELIVERY_ID" --file event.json --key ws1 --delay 15m > signed.json
limacharlie --oid "$OID" workflow webhook send --file signed.json
```

The key file holds the exact secret bytes with no trailing newline. In
Python, `limacharlie.sdk.workflows.webhook_headers` returns the headers.

A request whose timestamp is more than 300 seconds off is refused, so keep
the sender's clock in sync.

The delivery ID identifies the request. An identical delivery returns the
original receipt, and changed content under the same ID is a conflict. The
content is the input, key, delay and flush. The timestamp and signature can
differ.

### When a webhook gets no success

Workflows keeps no webhook that it could not accept. When the answer is not
2xx, or no answer comes, the sender must send the delivery again. During a
short interruption of the service the answer is 502, 503 or 504, and a
sender that never sends again can lose a start.

- Send the same body with the same `X-Workflow-Id`. That is one start, also
  when the first request arrived after all.
- Sign each new try with a new timestamp. An old request sent again
  unchanged is refused once its timestamp is 5 minutes old.
- After a 429, wait `retry_after_ms` when the answer has it, then send again.
- After another 4xx, such as a bad signature or input the workflow does not
  take, the same request fails again. Fix the cause first.

When a webhook is refused because of the policy, the inputs or a limit, the
sender gets only the `error_code` and a general sentence. A webhook proves
the secret, not a permission to read the workflow. To see the policy,
queues and limits, use `workflow status get` and `workflow queue list` in
the organization.

One sender IP address can send 36,000 webhooks an hour to an organization,
and 360,000 an hour to all organizations together.

Reformatting the JSON after signing breaks the signature. A webhook starts
a run; it is not an approval, a signal or a provider callback.

## Schedules

Add `"schedule"` to `triggers` in `workflow.toml` and a `[schedule]` table:

```toml
[schedule]
cron = "0 9 * * 1-5"
timezone = "America/Los_Angeles"
missed = "skip"
inputs = { flag = true }
```

Use a five-field cron expression of digits, `*`, `/`, `,` and `-` only:
names such as `MON-FRI` or `JAN`, `?`, `L` and `@daily` are refused. Write
`1-5` for Monday to Friday. The day of the week goes from 0 to 6, with 0 for
Sunday, and `7` is refused. When both the day of the month and the day of the
week are set, a day that matches either one counts. Use an IANA time zone,
such as `Europe/Paris`, and inputs that match the input schema.

`limacharlie workflow lock`, `validate`, `build` and `test` check the schedule
as the service does. `lock` and `validate` print the next three starts on
stderr:

```text
Next starts, in America/Los_Angeles: Mon 2026-12-28 09:00 (2026-12-28 17:00 UTC), ...
```

Without time zone data on your computer, they say that the zone is not
checked; `pip install tzdata` adds it. Publishing does not check the
schedule: activating the release refuses a wrong one with `CONFIG_INVALID`
and the field `schedule`. `missed` says what happens to a late slot; see
[Late and missed slots](#late-and-missed-slots). Publish, then set
`allow_schedule: true` in the policy. A policy write that passes the platform's
check arms, moves or stops the schedule about 2 seconds later. If the release
is not live yet, Workflows looks again 7, 22 and 82 seconds after the write.
Any other policy write, such as a pause, a resume, a disable or a delete,
reaches Workflows within seconds. If that notice is lost, a rescan about
every 10 minutes catches it. Read
the schedule with
`limacharlie workflow schedule get --workflow NAME`: its `state` is
`scheduled` or `disabled`, also right after the first write.
Each slot has a stable delivery identity, and admission limits still apply.

A scheduled run gets the `inputs` of `[schedule]`, the same for every slot.

### Late and missed slots

A slot is a time at which the schedule is due. Workflows can reach it late:
after an outage, or because many organizations share the time. `missed`
says what happens then:

- `once`: the run always starts, however late. After several missed slots
  there is one run, for the first of them, and the next run is at the next
  slot.
- `skip`: a slot still starts while it is at most 15 minutes late, or half the
  time to the next slot if that is less. That is 15 minutes for a daily or
  hourly schedule, 5 minutes for one every 10 minutes, and 30 seconds for one
  every minute. Later than that, the slot is skipped, and Workflows goes on
  with the first slot that is not too late, which may be one of just now.

Skipped slots are reported. The organization gets one
[`workflow_starts_late`](operations.md#health-events) event with
`trigger: "schedule"` and `too_old`, the number of slots skipped in a row.
Past 1,000, it means at least 1,000. `max_start_delay_seconds` and
`START_TOO_OLD` never apply to a schedule.

A paused or disabled policy has no slots, so a resume makes up for nothing:
the schedule goes on with its next slot.

`trigger["late_ms"]` of a scheduled run is its start minus its slot, and
`run get` shows the same `late_ms`. A few seconds are normal, so treat a run
as late only from a minute on. A daily report that catches up late finds its
day from it: pass the number to the first step, where `ctx.clock` minus
`late_ms` is the slot. Declare `report_day` as an activity whose input schema
has an integer `late_ms`:

```python
from limacharlie.workflow import workflow


@workflow
async def main(w, inputs):
    day = await w.activity("day", "report_day", {"late_ms": trigger["late_ms"]})
    return day
```

```python
import datetime


def report_day(ctx, inputs):
    slot = datetime.datetime.fromtimestamp((ctx.clock - inputs["late_ms"]) / 1000, datetime.UTC)
    return {"day": (slot - datetime.timedelta(days=1)).date().isoformat()}
```

A replay reads the same `late_ms`.

## Subflows

A parent calls a child with [`w.subflow`](language.md#subflow). The
parent's package pins the exact child package, its release pins the child's
release, and the child's policy must set `allow_subflow: true`.
