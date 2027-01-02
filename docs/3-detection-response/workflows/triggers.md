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

## Manual and API starts

```bash
limacharlie --oid "$OID" workflow run start score-entity --input-file event.json --idempotency-key "$RUN_KEY"
```

`POST /v1/workflows/{oid}/runs` takes `workflow`, an `inputs` object and
`idempotency_key`, plus the optional keyed fields below. It needs
`workflow.exec`. The response is a receipt with the run ID and the release.
Keep the key with the exact request and repeat it to recover a lost reply;
a new key can start another run. A receipt is not a result: read the run to
follow it. When the run begins later, the receipt has `not_before_ms`, when
it begins, and `reason`, why it waits: `delayed` for a
[delay](#keyed-starts) you asked for, `start_pace` when the region
[holds the organization back](#when-an-organization-starts-very-many-runs).
One caller can start 36,000 runs an hour in an organization.

With `--wait SECONDS`, `run start` waits until the run has ended, at most
that long, and prints the run with `ok`. The exit status is 0 only when the
run completed, and 4 otherwise. When the time is up first, `wait` says why
(`wait_timeout`, `unavailable`, `limit_reached` or `refused`), and the run goes
on. While the run waits for a person, stderr names the command for it.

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

The receipt of every start, with a key or without, also names the `workflow`.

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
outside their scope, and `withheld` counts them.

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
[health event](operations.md#health-events) names the limit too. An alert
from a D&R rule above `max_events_per_hour` or `max_events_per_source_hour`
waits instead; see [Alerts above an hourly limit](#alerts-above-an-hourly-limit).
Starts without a key that wait for a place also count in `queue.max_total`;
see [Starts that wait for a place](#starts-that-wait-for-a-place).
A paused workflow refuses keyed events at the gate, so it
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
  path: priority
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

The rule matches only detections that have a `priority`, because a
detection has one only when the rule that raised it set it. A `$path` has no
default: a detection without `priority` would start no run, because the
inputs schema of `score-entity` requires it. See
[Fields that can be missing](#fields-that-can-be-missing).

On `target: detection` the detection's fields are at the top level: write
`.priority`, `.routing.hostname`, `.detect_id` and `$path: priority`, not
`.detect.priority`. The detection's original event is under `detect/`, for
example `$path: detect/event/COMMAND_LINE`.

The rule sees the detection as the rule that raised it made it: `cat`,
`detect`, `detect_id`, `routing`, `source` and `gen_time`, and, when that rule
set them, `priority`, `author`, `source_rule`, `rule_tags`, `link`, `mtd`,
`detect_mtd` and `detect_data`. A detection that you read back from search,
the API or `detection.get@1` was stored, and storing adds fields such as
`ts`. A rule never sees those: `$path: ts` never has a value, so the input
is always [missing](#fields-that-can-be-missing). For the time, use `routing/event_time`
or `gen_time`. Test a rule with a detection as it was raised, not one read
back from storage.

A new or changed rule usually takes effect a few seconds after you save it.
That holds for every D&R rule, not only for those that start workflows. An
event that arrives before then doesn't start the workflow, and isn't caught up
later. When you test a new rule, wait about 10 seconds before you send the
test event, or send it again.

A new organization has no sensor to raise a detection. To try a rule there,
write it on the `audit` target, which fires on changes to the organization
itself. This rule fires when somebody saves a Secret, also a new value of
one, and passes the Secret's name:

```yaml
detect:
  target: audit
  event: hive_set
  op: is
  path: entity/hive_name
  value: secret
respond:
  - action: start workflow
    workflow: my-workflow
    inputs:
      record: '{{ .entity.hive_record_name }}'
```

Name the rule in the policy's `dr_rules`, then save any Secret, for example
with `limacharlie secret set`, to start a run.

`detection.get@1` returns the event that the rule matched, unless it is too
large (`detect_omitted`). Passing what the workflow needs in `inputs` saves
that read, and nothing is left out for size within the limits of a start. One
line passes the whole event with its JSON types:

```yaml
    inputs:
      detect_id: '{{ .detect_id }}'
      event: {$path: detect/event}
```

Command lines, mail and many log events can hold passwords, tokens and
personal data. Whatever a rule passes in is stored with the run, and the
people who may read the workflow's runs and their data can see it. Pass only
the fields the workflow needs.

The rendered inputs must fit in 64 KiB, or 16 KiB with a `key`. A larger
start is [refused](#refused-starts). For events that can be large, pass
chosen fields instead, and cut long ones. This passes the first 4,000
characters of the command line and says whether it was cut:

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
| `inputs` | Strings holding `{{` are templates and render strings. `{$path: ...}` copies one value with its JSON type. Keys are literal. A missing field leaves that input out, and the workflow's inputs schema decides whether a run begins: see [Fields that can be missing](#fields-that-can-be-missing). A template can't call the functions `secret`, `pivot` or `pivots`: saving such a rule is refused. Read a Secret in the workflow instead. |
| `key` | Template or literal, 1 to 256 bytes. A key that renders empty, or names a field that the event doesn't have, never starts a run; it never falls back to an unkeyed start. See [Fields that can be missing](#fields-that-can-be-missing). |
| `delay` | A duration in whole seconds, `0s` to `168h`, literal or templated |
| `flush` | `true`, `false`, or a template that renders `true`, `false` or nothing |
| `org` | A literal home organization ID. See [Send detections to a home organization](multi-org.md#send-detections-to-a-home-organization). |

The rendered inputs are at most 64 KiB, or 16 KiB with a `key`. A key cannot
hold control characters and is used exactly as rendered. Write it in quotes
on one line: a YAML `|` block adds a newline to every key, so saving the rule
fails. White space around a rendered `delay` or `flush` is ignored.

<a id="refused-starts"></a>
A start that Workflows refuses sends `workflow_trigger_refused` to the rule's
organization. Its `reason` is a
[`reason_code`](api.md#errors) such as `RULE_NOT_ALLOWED`, `NOT_ACTIVE`,
`POLICY_PAUSED`, `INPUT_INVALID` or `LIMIT_REACHED`. A workflow in a
[home organization](multi-org.md#send-detections-to-a-home-organization)
gives fewer reasons.

A start is also refused when a value that the rule rendered can't be used, for
one of the reasons in this table. Then the workflow never starts for that
alert. The rule's organization gets a `workflow_trigger_refused` event with
that `reason`, and the refusal is in the organization's error list, under
**Platform Logs > Errors** in the web app or with `limacharlie org errors`,
which needs `audit.get`.

A rule can also start a workflow from a `workflow_trigger_refused` event, or
from a detection made from one. When that start is refused, for any reason, no
other event is sent: the refusal is only in the error list. This way a refusal
doesn't lead to one event after another. The exception is a start that
[waited too long](#when-a-start-cant-begin-at-once), with `START_TOO_OLD`:
it still sends one.

Each of our servers sends `workflow_trigger_refused` at most once a minute
for a rule and reason. An organization whose sensors are spread over several
servers can therefore get several in the same minute. Only a start given up
because Workflows didn't take it after several tries, with `ENGINE_UNAVAILABLE`,
`REGION_PAUSED` or `CAPACITY_BUSY`, is reported at most once in 10 minutes for
a rule and reason in the whole region. A rule that sends a message or opens a
ticket for each event needs its own `suppression`, as in the example below.

To hear about these, add a rule on the `deployment` stream. This one raises
at most one detection every 10 minutes for each rule, workflow and reason, so
your usual outputs carry it without a flood:

```yaml
detect:
  target: deployment
  event: workflow_trigger_refused
  op: exists
  path: event/rule
respond:
  - action: report
    name: workflow-start-refused
    suppression:
      max_count: 1
      period: 10m
      is_global: true
      keys:
        - workflow-start-refused
        - '{{ .event.rule }}'
        - '{{ .event.workflow }}'
        - '{{ .event.reason }}'
```

The event has `rule`, `workflow`, `reason` and `home_oid`, and with
`INPUT_INVALID` also `inputs_missing` or `key_missing`. To hear only about
a field that a workflow needs and an alert lacks, match `event/reason` against
`INPUT_INVALID` together with `op: exists` on `event/inputs_missing` or
`event/key_missing`, since `INPUT_INVALID` alone also covers an input of the
wrong type. Match `field_missing` for a `delay` or `flush`. See
[Fields that can be missing](#fields-that-can-be-missing). The rule in
[Hear about failures without a channel](operations.md#hear-about-failures-without-a-channel)
covers every Workflows event, with one detection for each event. When you use
both, take `workflow_trigger_refused` out of that rule's `events`.

`limacharlie workflow validate --rules` finds many of these rules before they
run: it warns with `field_may_be_missing` when a rule needs a field that an
alert may not have, for the `key`, `delay`, `flush` or an input that the
workflow requires, and with `field_not_live` when it reads a field, such as
`ts`, that only a stored alert has. An input that the workflow does not
require can be missing: the run begins without it, and `inputs_missing` of
the run names it. See
[Check the policy and the rules offline](releases.md#check-the-policy-and-the-rules-offline).

| Reason | Cause |
| --- | --- |
| `field_missing` | The event does not have a field that `delay` or `flush` refers to. For `inputs` and `key`, see [Fields that can be missing](#fields-that-can-be-missing). |
| `inputs_render`, `field_render` | A template failed |
| `inputs_ambiguous` | A `$path` matches more than one value |
| `inputs_unsupported` | A `$path` holds a value that is not JSON |
| `inputs_too_large`, `inputs_too_complex` | The inputs are over 64 KiB, or over 256 values or 8 levels |
| `key_invalid` | The key rendered over 256 bytes or with a control character. An empty key is [missing](#fields-that-can-be-missing). |
| `delay_invalid`, `flush_invalid` | The rendered `delay` or `flush` is not one of the allowed values |
| `acl_restricted` | The rule matched content restricted by a resource ACL, and its `acl_scopes` doesn't cover every scope on it. Also when part of the content couldn't be read for its scopes, or it has an `acl:` tag that isn't a valid scope name. |

The platform derives the start's idempotency key from the rule and the
document that fired it, so a re-evaluated detection does not queue twice.
A match on content restricted by a resource ACL starts a workflow only when the
rule's `acl_scopes` covers every scope on the content, by name, or with `*`
through the scopes that the rule's author holds; see
[Resource ACLs: D&R rules](../../7-administration/access/resource-acls.md#dr-rules).
Content of which a part couldn't be read for its scopes, or that has an `acl:`
tag that isn't a valid scope name, never starts one: no `acl_scopes` can allow
it. Every such start is refused with `acl_restricted`, which sends the event
and the error-list line of the other [refused starts](#refused-starts). See the [response-action reference](../../8-reference/response-actions.md#start-workflow).

Once started, the workflow reads with the API key of its `identity`. To read
the sensor's events and detections, that key has to be a member of each
scope: add its name as an `api_key` member of the
[scope record](../../7-administration/access/resource-acls.md#scope-records).
The run is then [restricted to the same scopes](operations.md#restricted-runs):
others with `workflow.run.get` see that it ran, but not what it is about, and
only members of the scopes can approve its actions.

### When a start can't begin at once

An alert whose workflow can't start right away is not lost. When the
workflow engine does not answer, Workflows keeps the start and runs it later,
once the engine is back. An alert above an hourly limit of the workflow waits
the same way; see [Alerts above an hourly limit](#alerts-above-an-hourly-limit).
So does a start by a rule, a webhook or a schedule that finds the workflow at
`max_active`; see [Starts that wait for a place](#starts-that-wait-for-a-place).

The policy's `max_start_delay_seconds` says how late a start may still begin:
0 to 21,600 seconds (6 hours), 7,200 (2 hours) by default. No start ever
begins more than 6 hours late. A start that is less than a minute late
counts as on time, whatever the setting, so `max_start_delay_seconds` from 1
to 59 does the same as 60. With `0`, such a start still runs, and one that
arrives later, for example after an outage, is refused with `START_TOO_OLD`.
`0` also means that a start never waits: when an hourly limit, `max_active`,
a full queue or the start pace holds a D&R start, it is refused at once with
`START_TOO_OLD`. A webhook or API start that the start pace holds is refused
with `CAPACITY_BUSY`; see
[When an organization starts very many runs](#when-an-organization-starts-very-many-runs). Change it like any [live control](governance.md#live-controls).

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
  and outage, not one per start.
- `run get` shows `late_ms`, how many milliseconds later than asked the run
  began. A run that [waited for a place](#starts-that-wait-for-a-place) has
  it too: for a webhook, counted from when the webhook was accepted. It is absent for a run that began on time, for one of an event that
  waited in the queue of its [key](#keyed-starts), and for one that
  [the start pace](#when-an-organization-starts-very-many-runs) let begin
  later, where `created_ms` and `not_before_ms` say it.

A flow reads the same number as `trigger["late_ms"]`. It is always a number:
the delay of a start by a D&R rule, of a [schedule](#late-and-missed-slots)
slot, or of a webhook that [waited for a place](#starts-that-wait-for-a-place),
and 0 for a run that began on time, for every other start, and in a child
run. Use it to skip an action that is no use any
more. This flow pages the on-call person only when the alert is less than 10
minutes old:

```python
from limacharlie.workflow import workflow


@workflow
async def main(w, alert):
    if w.branch("fresh", trigger["late_ms"] < 600000):
        await w.effect("page_on_call", "http.send@1", connection="pager", target=alert["host"],
                       args={"method": "POST", "path": "/v1/pages", "json": {"host": alert["host"]}},
                       operation_key=alert["detect_id"], timeout_s=300)
    return {"paged": trigger["late_ms"] < 600000}
```

Read it by that name. A flow that returns or passes on the whole `trigger`
finds `late_ms` there only when it also reads `trigger["late_ms"]`. A replay
gives the value of the recorded run. In a test, set `late_ms` in the trigger
of a `dr` or `schedule` start; see [Write a pytest test](testing.md#write-a-pytest-test).

### When an organization starts very many runs

Each organization has a part of the starts that a region can make, so that
one burst does not take them all. Nothing waits while the organization asks
for no more than its part. Above it, some starts begin later. Nothing is
refused for good, except as below. No policy raises the part: it protects the
other organizations.

- The part grows with what is asked for and what waits, usually within a few
  minutes, so a storm is worked off faster than it began. It stops growing at
  the region's largest size, and the parts of the other organizations stay
  theirs. It shrinks again after the storm.
- An organization above its part shares it evenly between its workflows. A
  workflow that asks for no more than its even share never waits, and what
  it leaves goes to the others. So an alert that comes once starts at once,
  whatever another workflow of the same organization does. Many quiet
  workflows that together ask for more than the part do wait, each for what
  is above its share.
- A start by a D&R rule waits in the queue for late starts and can begin in
  another order. Its run shows how late it began in `late_ms`.
- A start by a webhook is accepted, and its run begins later. `created_ms`
  says when it was accepted, `not_before_ms` when it begins at the latest,
  and until then the run's `reason` is `start_pace`, also when you asked for
  a delay too. The answer to the start has `reason` and `not_before_ms` as
  well. The run's time limit counts from its begin. A run that waits counts
  as active, also for `max_active`.
- Such a run begins sooner when there is room: the storm is over, or the
  part has grown. The oldest of each workflow go first, and the workflows
  share the room evenly. `not_before_ms` then says when the run began. It
  never begins before the time that you asked for.
- A few starts by hand or through the API begin at once, also during a
  storm: they don't stand behind the webhooks and the rules. Above a few a
  minute, for one workflow or for the organization, they wait like the
  webhooks.
- An event with a key that a run already has, or whose events wait, joins
  them as always. For a free key, the run begins later, so the events of the
  key keep their order. When that would be more than 10 minutes, a rule's
  event goes to the queue for late starts.
- Schedules, child runs and queued events never wait. They count, so the
  other starts get less, but never less than a quarter of the part. When they
  alone need more than that leaves, the organization goes above its part by
  that much.
- A start that the policy refuses, for example because the workflow is
  paused, is refused as always and does not wait. A pause also ends the
  starts that already wait: they do not run after it.
- No start waits longer than `max_start_delay_seconds` (2 hours by
  default, and at least a minute unless it is 0). A rule's start that would wait longer is dropped: the rule's
  organization gets a [`workflow_trigger_refused`](operations.md#health-events)
  event with `START_TOO_OLD`, and the start counts in `too_old`. A webhook or
  API start that would wait longer is refused with `CAPACITY_BUSY`: nothing
  happened, and the sender can send it again.
- With `max_start_delay_seconds: 0`, nothing that is held back waits: a
  rule's start is dropped at once, and a webhook or API start is refused with
  `CAPACITY_BUSY`. Use it when an action is only worth doing on time.
- The runs that are under way take turns as well: first the organizations,
  then the workflows of each. A very busy workflow can't take all the turns:
  the runs of the other organizations, and of the other workflows of its
  own, still get theirs.
  The answer to a start doesn't wait behind that work, and neither does a
  cancel, a pause or the revocation of an approval.

While starts wait, the workflow's [health](operations.md#numbers) has an
entry in `starts_waiting_for_limit` with `limit: start_pace`: how many wait
now, and since when. Rule starts that were dropped are in its
`expired_last_hour`, and
[`fleet attention --kind start_limit`](multi-org.md#a-view-over-all-organizations)
lists the workflow, for one to two hours after the last one.
`starts_held_last_hour` counts the starts that had to wait in the last hour,
and the [`workflow_starts_late`](operations.md#health-events) event has
`reason: start_pace`, with `count`, `late_ms` and `too_old`. A webhook's run
counts there with the time that its start got, also when it began sooner.
Waiting does not
change the health `state`, which stays `ok`. `starts_dropped_last_hour`
counts the rule starts that were dropped. Each of them also counts in
`lost_starts_last_hour` and makes `state` `alerting`, for as long as it is
counted: this clock hour and the one before. A webhook or API start refused
with `CAPACITY_BUSY` is in neither number.

### Alerts above an hourly limit

When a workflow reaches `max_starts_per_hour`, `max_events_per_hour` or
`max_events_per_source_hour`, further alerts from D&R rules wait. Starts by
webhooks and schedules wait for `max_starts_per_hour` too, in the workflow
itself, and every start by a rule, a webhook or a schedule waits for
`max_active`; see [Starts that wait for a place](#starts-that-wait-for-a-place).
A webhook above a limit of events is refused at once with `LIMIT_REACHED`,
and so is every start by a person or an API key.

- An alert waits at most `max_start_delay_seconds` (2 hours by default).
  Then it expires and never runs. The rule's organization, also a tenant,
  gets a [`workflow_trigger_refused`](operations.md#health-events) event
  with `START_TOO_OLD`: one per workflow, rule and reason, with `count`, not
  one per alert. With `max_start_delay_seconds: 0`, an alert above the
  limit is refused at once.
- New alerts go first. An alert that matched in the current hour may use the
  whole limit. Waiting alerts start when the limit leaves room that new
  alerts are not expected to need, judged by how many alerts matched in each
  of the last three hours. For `max_events_per_source_hour`, the last hours
  don't count: waiting alerts get only the share described next.
- After an outage or a burst, waiting alerts start only as fast as the limit
  leaves room. After one large burst, their share of the limit grows evenly
  through each UTC hour. For a burst in the 1:00 hour, waiting alerts may
  use a quarter of the limit at 2:15 and half of it at 2:30. That goes on for
  up to three hours, also when no new alert comes. Raise the limit for a
  while to let them in sooner.
- A new burst that follows a quiet hour can find the room taken by older
  alerts. An alert that finds none waits for the next hour.
- The hours are UTC clock hours. A start counts in the hour in which its run
  begins, in `starts_last_hour`, in the limits and in
  `monitor.volume_per_hour`.
- An alert with a key that a run already has joins that run, also when
  `max_starts_per_hour` is reached.

What you see:

- [Health](operations.md#numbers) has `starts_waiting_for_limit`, with one
  entry for each cause that holds alerts now or held alerts that were lost,
  and the lost ones in `expired_last_hour`. The same entries cover the
  [starts that wait for a place](#starts-that-wait-for-a-place). Each alert counts once: it waits,
  starts late or is lost, and `lost_starts_last_hour` has every one that was
  lost. An alert that finds several limits reached waits for the one that
  held it first. An alert that was lost counts with what held the workflow's
  alerts last. `limit`, with `scope` where a limit can be the workflow's own
  or the organization's, says what held them and what to do:

  | `limit` | What held the alerts | What to do |
  | --- | --- | --- |
  | `max_starts_per_hour`, `scope: workflow` | The hourly limit of this workflow | Raise it in the policy, or make the rule more exact |
  | `max_starts_per_hour`, `scope: organization` | The starts of an hour that the workflows without a limit of their own share | Give the workflow its own `max_starts_per_hour`, or find the workflow that used them up |
  | `max_events_per_hour`, `max_events_per_source_hour` | An hourly limit | Raise it, or make the rule more exact |
  | `start_pace` | The organization asked for [more than its part](#when-an-organization-starts-very-many-runs) | Nothing: they start later. To lose none, raise `max_start_delay_seconds` |
  | `max_active` | As many runs as the policy allows were under way | Raise it, or make the runs shorter |
  | `queue_full` | As many events and starts waited in the workflow as it allows, or in the [queue of one key](#keyed-starts) | Raise `max_active`, `queue.max_total` or `queue.max_per_key` |
  | `run_budget`, `scope: workflow` | The workflow used up its runs of the month | Raise the budget of the workflow |
  | `run_budget`, `scope: organization` | The organization used up its runs of the month | Raise the budget of the organization |
  | `platform_delay` | No limit, but a fault or a delay of the service | Nothing to change in the workflow. To make up for a lost alert, start the workflow by hand |
  | `stopped` | They waited, in the workflow, for a key or in the queue for late starts, and a [stop](governance.md#emergency-stop) ended them | Lift the stop, and start the workflow by hand for those that still matter |
  | `paused` | They waited in the workflow for a place, and the policy was paused. Events that wait for a key stay | The same, once the pause is over |

  `run_budget`, `platform_delay`, `stopped` and `paused` hold nothing, so
  their `waiting` is 0 and they have only lost starts. Alerts that Workflows keeps after a fault of the
  service are in no entry while they wait; they show under `platform_delay`
  only once they are lost. The event of a lost alert is still stored with its
  sensor, and so is the detection when the rule reports one: its values are
  the inputs for a start by hand.
- An alert that a limit refused at once counts as lost too: one above a
  used-up budget never waits, nor does an event for a key whose queue is
  full, and with `max_start_delay_seconds: 0` none does. These are in
  `refusals_last_hour` as well. A start by a webhook, a person or an API key
  that is refused is only in `refusals_last_hour`, because its caller has
  the answer.

- An entry can exist while the limit itself is not reached, for example
  after an outage, when old alerts wait because the room is kept for new
  ones.
- While the limit is reached, `state` is `alerting` from the first alert
  that has to wait, as for every other limit. When alerts wait although the
  limit is not reached, `state` stays `ok`, and becomes `alerting` once one
  of them expires.
- A waiting alert counts in `starts_held_last_hour`, never in
  `refusals_last_hour`. Each alert counts once: it waits, starts late or
  expires.
- [`workflow_limit_reached`](operations.md#health-events) comes with
  `starts_wait: true`. `workflow_limit_cleared` comes when the clock hour
  ends, or within about 5 minutes after somebody raises the limit.
- [`workflow_starts_late`](operations.md#health-events) has
  `reason: start_limit`, with the same fields as for other late starts:
  `count` for the alerts that began late, `too_old` for those that expired.
- `limacharlie workflow fleet attention --kind start_limit --all` lists the
  workflows with such alerts in all your organizations; see
  [A view over all organizations](multi-org.md#a-view-over-all-organizations).

### Starts that wait for a place

A start by a rule, a webhook or a schedule that finds the workflow at
`max_active` is accepted, and waits in the workflow until a run ends. It
waits up to `max_start_delay_seconds`, 2 hours by default. A stop, a pause,
a used-up run budget or a policy that no longer allows it ends it earlier;
see "What ends it" below. With `0`
nothing waits, as you chose:

- A rule's start is refused with `START_TOO_OLD`, and counts as lost.
- A webhook gets HTTP 429, `budget_exceeded` with the reason
  `LIMIT_REACHED` and the field `max_active`. Nothing is kept, so the sender
  has to send it again.
- A schedule slot is skipped, and the schedule goes on with its next slot.
  It counts in `refusals_last_hour` and comes with `workflow_limit_reached`
  (`limit: max_active`), not with `workflow_starts_late`.

| Start by | `max_active` | `max_starts_per_hour`, also the organization's | `max_events_per_hour`, `max_events_per_source_hour` |
| --- | --- | --- | --- |
| A D&R rule | Waits in the workflow | Waits in the [queue for late starts](#alerts-above-an-hourly-limit) | Waits in the queue for late starts |
| A webhook | Waits in the workflow | Waits in the workflow | Refused |
| A schedule | Waits in the workflow | Waits for the workflow's own limit; the organization's doesn't hold it | No such limit |
| A person or an API key (`run start`, "Run now") | Refused | Refused | Refused |
| An event with a `key` | Waits as a [pending key](#keyed-starts), whoever sent it | The event of a rule waits in the queue for late starts; others are refused | As for `max_starts_per_hour` |

- **The answer** to a start that waits in the workflow is a receipt with
  `outcome: pending` and `state: pending`, and no `run_id`: there is no run
  yet. The same request again, with the same idempotency key or delivery ID,
  gets the same answer and waits once.
- **When it starts:** as soon as a run ends, or shortly after the limit has
  room for another reason, such as a higher `max_active`. The start that
  waited longest goes first, together with the pending keys, and as many
  start at once as there is room for. While starts wait, a new one by a
  rule, a webhook or a schedule goes behind them, also when a place is free.
  This is not exact: after a quiet time, a new start can take a free place
  before them. A person or an API key always takes a free place at once.
  Each workflow has a list of its own, so no workflow holds up the starts of
  another. A rule's start that was in the queue for late starts and then
  finds the workflow at `max_active` joins this list, in the order of the
  matches.
- **What it starts with:** the policy and the release of the moment it
  begins. `late_ms` of the run says how much later than asked it began. Each
  slot of a schedule that waits is a run of its own, and its `late_ms`
  counts from its slot.
- **What ends it:** its time (`max_start_delay_seconds`), a
  [stop](governance.md#emergency-stop), a pause of the policy, or a used-up
  [run budget](governance.md#when-a-run-budget-is-reached). Each of these
  starts counts as lost, in `lost_starts_last_hour` and in the
  `expired_last_hour` of an entry of `starts_waiting_for_limit`: that of the
  limit it waited for, or `stopped`, `paused` or `run_budget`. A stop, a
  pause or a budget also sends
  [`workflow_events_dropped`](operations.md#health-events) with that reason.
  A start whose time is over sends
  [`workflow_starts_late`](operations.md#health-events) with
  `reason: start_limit` and counts in `too_old`, also while starts before it
  still wait. A start that the policy no longer allows, because its rule,
  its source organization or its trigger left the policy, or whose inputs
  the live release doesn't take, is dropped with the reason `denied` or
  `invalid_input`. It doesn't count as lost.
- **What doesn't end it:** anything that lets the workflow start nothing for
  now, such as a policy that is off or not valid, a missing release, or a
  review that it needs. The starts wait for that too, until their time is
  over. When only an update that waits for its
  [review](governance.md#review) allows a start, that start waits for the
  review, and the others go on without it. It begins shortly after the
  approval. When somebody denies the update, it ends as `denied` in
  `workflow_events_dropped`, also when the update is approved later.
- **How many can wait:** they count in `queued_events` of the
  [health](operations.md#numbers) and in `queue.max_total`. When that is
  reached, a webhook is refused with `QUEUE_FULL`, a slot of a schedule is
  lost, and a rule's start waits in the queue for late starts, with
  `limit: queue_full`. `workflow queue list` counts them in `queued`, but
  lists only keys.

#### Where each start shows

This table is where a waiting start shows, from the moment it waits to its
end. The [health](operations.md#numbers) numbers and the
[health events](operations.md#health-events) follow it.

| What happens | A D&R rule's start | A webhook | A schedule slot |
| --- | --- | --- | --- |
| It waits | Once in `starts_held_last_hour`. In the entry of its limit in `starts_waiting_for_limit` (`waiting`, `since_ms`), and in the [`start_limit` row](multi-org.md#a-view-over-all-organizations) of `fleet attention` | The same | The same |
| The first one waits for `max_active` or `queue_full` | `workflow_limit_reached` with `starts_wait: true`, once. `state` is `alerting`, with an open alert of that limit | The same | The same |
| The last one got its place | `workflow_limit_cleared` about a minute later. `state` goes back to `ok` unless a start was lost in the last hour or another alert is open | The same | The same |
| It begins late | `late_ms` of the run and `trigger["late_ms"]`, `late_starts_last_hour` and `last_late_start_ms`, and from a minute late, `count` and `late_ms` of `workflow_starts_late` with `reason: start_limit` | `late_ms` of the run and `trigger["late_ms"]`, and from a minute late, `count` and `late_ms` of `workflow_starts_late` | `late_ms` of the run and `trigger["late_ms"]` only |
| Its time is over | Lost: `lost_starts_last_hour`, `last_lost_start_ms`, and `expired_last_hour` and `last_lost_ms` of the entry of its limit. `too_old` of `workflow_starts_late` with `reason: start_limit`. `state` is `alerting` for this clock hour and the next. The rule's organization gets no `workflow_trigger_refused` | The same | The same |
| A stop, a pause or a used-up run budget ends it | Lost, as above, in the entry `stopped`, `paused` or `run_budget`, and `workflow_events_dropped` with that reason. No `workflow_starts_late` | The same | The same |
| The policy or the release no longer allows it | `workflow_events_dropped` with `denied` or `invalid_input` only. Not lost, and in no entry | The same | The same |
| `max_start_delay_seconds` is `0` | Refused with `START_TOO_OLD`: lost, and in `refusals_last_hour` | HTTP 429, in `refusals_last_hour` only | Skipped, in `refusals_last_hour`, with `workflow_limit_reached` |

`refusals_last_hour.max_active` never counts a start that waits in the
workflow. It counts the refusals in the last row, starts by people and API
keys, each try of a parent workflow to start a child that finds no place,
and a keyed event that finds no place. Such an event is not lost: it waits
as a pending key, and counts once, when it is the first of its key.

For an hourly limit, a start waits the same way, but `workflow_limit_cleared`
comes when the clock hour ends, or within about 5 minutes after somebody
raises the limit.

### Fields that can be missing

Not every detection has a hostname, and not every rule sets
`detect_mtd.level`. When a template such as `'{{ .detect_mtd.level }}'`, or a
`$path`, names a field that the event doesn't have, the start goes out without
that input. A field below a `null`, or below another missing field, is missing
too. The workflow's inputs schema then decides:

- **The schema doesn't require the input.** The run begins without it, and
  `run get` names it in `inputs_missing`, by its place in the rule, such as
  `host` or `source.sid`. A list with a missing item is left out as a whole.
  The names are the rule's own words, never a value of the event. A run shows
  the first names, up to 1 KiB together. Read such an input with a default in
  the flow, such as `event.get("host", "")`.
- **The schema requires it.** No run begins. The rule's organization gets
  `workflow_trigger_refused` with the reason `INPUT_INVALID` and
  `inputs_missing`, the inputs that the event had no value for. There is no
  failed run for each event.
- **The rule has a `key`, and the event has no value for it**, or the key
  renders empty. The start never runs, and is refused as above, with
  `INPUT_INVALID` and `key_missing: true`.

The workflow's [health](operations.md#numbers) has one line for each reason
in `rule_faults`, with a count, the rule of the last such start and the inputs
it was about: `input_missing`, `input_invalid` and `key_missing`.
`input_invalid` means that an input has another type or form than the schema
takes, or isn't in it, or that the inputs of a start with a `key` are over
16 KiB. Such large inputs are refused with `INPUT_INVALID` too. Inputs over
64 KiB never get this far: the rule refuses them first with
`inputs_too_large`. Inputs are looked at when the start is tried, so a start
that waits for an [hourly limit](#alerts-above-an-hourly-limit) until it is
too old counts as lost, not here.
[`fleet attention`](multi-org.md#a-view-over-all-organizations) lists the
workflow with the kind `rule_fault`. The counts say how often this happens,
not exactly how many events there were: a start sent again after a lost
answer counts again, and under heavy load starts that lack their key can be
dropped, since those never run. None of these is an error of the rule: they
aren't under **Platform Logs > Errors**, and they don't turn the rule off.

A template that renders `<no value>` counts as missing, so a field that holds
that text is left out too. For text that somebody else controls, use a
`$path`: it copies any text as it is. A `delay` or `flush` that names a missing
field still fails the action with `field_missing`, and so do the other
[refused starts](#refused-starts).

Give a field that can be missing a fallback with `default` when the workflow
needs a value:

| Where | Write | Result when the field is missing |
| --- | --- | --- |
| `inputs` | `'{{ default "" .detect_mtd.level }}'` | Empty text |
| `inputs` | `'{{ default "" .detect.event.USER_NAME }}'` | Empty text |
| `key` | `'{{ default .cat .routing.hostname }}'` | Batches by detection name |
| `key` | `'{{ default "no-host" .routing.hostname }}'` | One shared batch for every event without a host |

`{{ default "" .detect_mtd.level }}` also works when the detection has no
`detect_mtd` at all. An empty or unknown level still needs a fallback in the
workflow before it becomes the `severity` of
[`cases.create@2`](actions.md#native-cases-creation): a word outside that
list fails the step. The case page shows
[the mapping](actions.md#native-cases-creation).

`default ""` does not work in `key`: an empty key never starts a run. A
`$path` has no fallback, so use a template when you want one.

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

A webhook that finds the workflow at `max_active` or its
`max_starts_per_hour` is accepted and waits for a place. Its receipt has
`outcome: pending` and no `run_id` yet; see
[Starts that wait for a place](#starts-that-wait-for-a-place).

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
Each slot has a stable delivery identity. A slot that finds the workflow at
`max_active` or its `max_starts_per_hour` waits for a place; see
[Late and missed slots](#late-and-missed-slots).

A scheduled run gets the `inputs` of `[schedule]`, the same for every slot.

On the days the clocks change for daylight saving time, the hour field decides
what happens:

- **Fixed hours**, such as `30 2 * * *` or `0 8-18 * * 1-5`: one start for
  each local time. A time that the clocks skip starts right after the jump,
  and one that they repeat starts the first time only. Several skipped times
  are one start.
- **`*`, `*/n` or all 24 hours (`0-23`)**: the schedule goes on through the
  change. Nothing starts for the skipped hour, and the repeated hour counts
  twice. Any other range, such as `1-23/2`, is fixed hours.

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
`trigger: "schedule"` and `too_old`, the number of slots skipped in a row,
and no `reason`. Past 1,000, it means at least 1,000. A slot that waited for
a place until its time was over counts in `too_old` of an event with
`reason: start_limit` instead. `max_start_delay_seconds` and
`START_TOO_OLD` don't decide whether a slot is late.

A slot that came in time and finds `max_active` or the workflow's
`max_starts_per_hour` reached waits for a place, and the schedule goes on
meanwhile. It waits up to `max_start_delay_seconds`, and its run's
`late_ms` counts from the slot; see
[Starts that wait for a place](#starts-that-wait-for-a-place).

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
