---
description: The Python subset a flow supports, every step type with its arguments, key batches, tables, flags and retries.
---

# Write a workflow

A project has two kinds of code. `flow.py` holds the orchestration: the
compiler reads it without running it and turns it into a plan of named
steps that survives restarts. Activities hold ordinary Python and run in an isolated
sandbox. Put decisions about *when* things happen in the flow, and
computation in activities.

```python
from limacharlie.workflow import workflow
from workflow_types import Inputs, Outputs, ProjectFlow as Flow


@workflow
async def score(w: Flow, first: Inputs) -> Outputs:
    flags = await w.flags("flags", table="runtime_config")
    more = await w.collect("batch", max_items=256, timeout_s=60)
    result = await w.activity(
        "score",
        "score_entity",
        {"first": first, "more": more, "flags": flags},
        retry={"max_attempts": 3, "backoff_s": 5, "on": ["lost", "exception"]},
    )
    if w.branch("shadow", result["shadow"]):
        w.value("not_saved", True)
    else:
        saved = await w.table_write(
            "save",
            ops=[{"table": "entity_scores", "key": trigger["key"], "op": "merge",
                  "value": {"score": result["score"]}}],
        )
    return result
```

This flow needs a `key` on every start, manual ones included, because
`trigger["key"]` fails the run when there is none.

## The Python subset

The compiler accepts only the following and refuses anything else with an
error at its source location.

- Module level: a docstring, imports and `async def` functions that take
  exactly `(w, inputs)`. The entry function needs `@workflow`. The others are
  the bodies of `w.map`, `w.spawn` and `w.group`. Constants, classes and
  plain helper functions are refused: write a constant where it is used, or
  put it in `config`.
- A function can also start with a docstring. The canvas shows its first
  line, up to 200 bytes, on the steps of a `w.map`, `w.spawn` or `w.group`
  body. The first docstring line of an activity's function describes its
  step the same way.
- Statements: `x = await w.<op>("step_id", ...)`, `await w.<op>(...)`,
  `x = <expression>`, `if w.branch("step_id", <condition>): ...` with or
  without `else: ...`, and `return <expression>`.
- `try:` around one awaited step, with `except Denied:`, `except NoAnswer:`
  or `except Failed:` handlers. See
  [Continue after a denial or no answer](#continue-after-a-denial-or-no-answer)
  and [When a step fails](failures.md#rules). A bare `raise` may end a
  `Failed` handler.
- Expressions: literals, names, `a["key"]`, `a.key` or `a.get("key", default)`
  with literal keys, a fixed index such as `a[0]`, dicts with literal string
  keys, lists, one comparison (`==`, `!=`, `<`, `<=`, `>`, `>=`), `x is None`
  and `x is not None`, `x in [...]` and `x not in [...]`, `not`, `and` and
  `or`. See [Conditions](#conditions).
- Every step ID is a literal string, unique in its scope. Aliases,
  operations and table names are literals too.
- No loops, no arithmetic and no function calls other than `w.<op>` and
  `.get`. Iterate with `w.map` and compute in an activity.
- A side of an `if` may give a name from before it a new value. A name that
  only one side assigns has no value after the `if`, unless it had one
  before. Both sides may `return`, also with `elif`. Then nothing can follow
  the `if`.
- An `except` handler cannot give a name from before it a new value, also
  not in a `try` or branch inside it: the build refuses it with
  `branch_rebinding_unsupported`. Use a new name, or choose the value in an
  activity. The flow's input parameter is never assigned again.
- Await every operation except `w.value`, `w.intent` and `w.on_cancel`.

`a["key"]` and `a.key` fail the run when the key is absent. Use
`a.get("key", default)` for a key that can be missing. The default is a
literal, or a list or dict of literals, and is `None` when you leave it out.
It works on any object the flow reads: inputs, `config`, `trigger`, flags and
step results.

Three names are always in scope: the input parameter, `config` (the
release's frozen profile configuration) and `trigger`. `trigger["kind"]`
is `manual`, `dr`, `webhook`, `schedule`, `key` (a successor started by
leftover keyed events) or `subflow`. `trigger["late_ms"]` is how
many milliseconds later than asked a D&R start or a scheduled run began, and
0 for every other run; see [When a start can't begin at once](triggers.md#when-a-start-cant-begin-at-once).
`key`, `source_oid` and `rule` are absent when they do not apply, so read them with a default:
`trigger.get("key", "") != ""` is true only in a keyed run. `source_oid` is
the organization the event came from, stamped by the platform, so a flow in a
[home organization](multi-org.md#send-detections-to-a-home-organization)
knows which tenant it is handling.

`w.run_id` and `w.org` name the run and its organization, for example to
put a link to the run in what the workflow writes. A `map` body reads the
values of its run, and a child workflow reads its own. No step can be named
`run`. A replay gives the values of the recorded run. A
[suite case](testing.md#the-json-suite) can set them in `run`. Otherwise it
gets fixed values, so its expected outputs stay the same.

### Conditions

- `and` and `or` stop at the first side that decides, as in Python:
  `m is not None and m["score"] > 3` reads no score when `m` is `None`.
  Chain as many sides as you need.
- Each side of `and`, `or` and `not` is a condition, `True` or `False`. A
  side that is another value, such as `event.get("a") or "b"`, fails the
  build when the build can see it, and fails the run otherwise. For a
  default, write `event.get("a", "b")`. For a value that must be set,
  compare it: `m.get("verdict", "") == "bad"`.
- `is` compares only with `None`.
- `in` and `not in` take a list written in the code, of 1 to 64 texts,
  numbers, `True`, `False` or `None`: `event["severity"] in ["high",
  "critical"]`. A list from data needs an activity.
- `True` is not `1` and `False` is not `0`, in `==` and in `in`.
- `a[0]` reads the first item of a list. A flow counts from the start
  only: there is no negative index and no slice. An index past the end
  fails the run, and so does an index on text. On an object, `a[0]`
  reads the key `"0"`.

Older packages keep the rules they were built with and keep running. To use
these rules, [update the project](projects.md#update-a-project) with
`limacharlie workflow lock --upgrade` and build it again. If you installed `workflow-tool` from files, first
[install the newest one](projects.md#without-downloads).

## Step types

| Need | Step |
| --- | --- |
| Name a value, choose a branch | `w.value("id", expr)`, `w.branch("id", condition)` |
| Run Python | `await w.activity("id", "alias", inputs, timeout_s=..., retry={...})` |
| Read platform or provider data | `await w.read("id", "alias", args={...}, timeout_s=..., retry={...})` |
| Read again until an answer is ready | `await w.poll("id", "alias", args={...}, until=..., every_s=..., timeout_s=...)` |
| Ask an AI agent of the organization | `await w.ask("id", "alias", data={...}, timeout_s=..., retry={...})`; see [Ask an AI agent](requests.md#ask-an-ai-agent) |
| Change something outside | `await w.effect("id", "operation", connection=..., target=..., args={...}, operation_key=..., timeout_s=...)`. When the operation needs an approval: `plan = w.intent(...)`, `ok = await w.approval("id", plan, ...)`, then `await w.effect("id", plan, approval=ok, ...)`; see [Change something outside](#change-something-outside) |
| Wait | `await w.signal("id", "name", timeout_s=...)`, `await w.sleep("id", seconds=...)`, `await w.sleep_until("id", epoch_ms, timeout_s=...)` |
| Drain the key queue | `await w.collect("id", max_items=..., timeout_s=...)` |
| Read live flags | `await w.flags("id", table="alias")` |
| Read or write table records | `await w.table_get(...)`, `await w.table_read(...)`, `await w.table_write(...)` |
| Fan out | `await w.map(...)`, `await w.spawn(...)` with `await w.join(...)`, `await w.group(...)` |
| Call another workflow | `await w.subflow("id", "child_alias", inputs=..., timeout_s=...)` |
| Own a key, or hand this run's input to the run that owns it | `await w.claim("id", key=...)`; see [Group alerts by a key](#group-alerts-by-a-key) |
| Let another system answer by its own ID | `await w.reference("id", "kind", value)`, then `await w.signal(...)`; see [Answer from another system](requests.md#answer-from-another-system) |
| Take a change back | The opposite action as its own step, such as `sensor.rejoin@1` after `sensor.isolate@1`. It does not run after a cancel, a stop, a revocation or the run's deadline. |

`timeout_s` is a literal number of seconds, 1 to 2,592,000 (30 days). Reads,
effects, flags and table steps default to 10 seconds, except calls of an
extension: 40 for `extension.read@1` and 160 for `extension.request@1`. `w.ask` defaults to 60,
its most. An activity defaults to
its `timeout_seconds` in `workflow.toml` and cannot be given more. How fast an
activity computes depends on what else runs on the same machine, so set its
`timeout_seconds` to at least three times what it takes when it runs alone,
such as in a test. Every other
step that waits needs one. The run's own deadline still applies, 24 hours unless
the policy sets [`limits.run_seconds`](governance.md#run-limits). The step ID is
what you see in run history, the canvas, `run io`, test failures and suite
assertions, so keep it stable when you edit the flow.

For a read or an action, `timeout_s` is about the outside service: it counts
from when the request was handed over. If LimaCharlie itself is slow before
anything was sent, the step waits with the `detail_code` `handoff_slow` and
is tried again, each time with all of `timeout_s` for the service. It does so
for 10 minutes, or for `timeout_s` when that is longer, so a step with a
limit of 10 seconds can take about 10 minutes longer. The deadlines of its
approval and of the run still end it earlier, and so do a cancel, a stop or a
revocation: then nothing is sent. A Python step keeps its
own limit. Each time the step waits for something else, such as a limit, its
turn or a paused region, the clock starts again at the next try. When that
time is over and no request went out, the step ends `send_window_passed`: nothing was sent, its approval
is not used up, and its `retry` or `except Failed` applies. A handler may
send the same request under that approval while the approval is valid. A
changed request, or an approval that expired, asks again.

- A permission that comes too late ends the same way, but does not start
  the clock.
- A `w.poll` ends `unknown` instead.
- A request that was handed over but could not leave in time keeps its clock
  running through every wait, also through a paused region.
- A step whose request a service already got ends with what that service
  said last, such as `rate_limited` or `destination_busy`, and its approval
  was used.

`w.sleep` waits 1 to 2,592,000 seconds and takes no `timeout_s`. The
platform stores its due time once, so a retry does not restart the wait.
Only the run's deadline ends it sooner, as `timed_out` with `deadline`.

An activity's timeout covers only the time its code runs. Waiting for a free
sandbox does not use it up; see [Steps that wait for a sandbox](operations.md#steps-that-wait-for-a-sandbox).
Every other step counts from the moment it starts to wait.

## Activities

```python
out = await w.activity("score", "score_entity", {"first": event, "more": batch},
                       timeout_s=30,
                       retry={"max_attempts": 4, "backoff_s": 5, "on": ["lost", "exception"]})
```

Declare the activity in `workflow.toml` under `[activities.<alias>]`; see
[Workflow projects](projects.md#workflowtoml). Its entry is
`def activity(ctx, inputs)` and returns JSON. The third argument of
`w.activity` is a dict literal whose keys become the inputs, or a value whose
fields match the input schema, such as the `item` of a map.

A field that a whole value lacks stays absent in `inputs` when the schema
does not require it. It is not `None`, so read it with `inputs.get("name")`.
When the schema requires it, the step fails and `detail` names the field, for
example ``Step `each/check`: `/host` of `input` is missing.`` You find `detail` in
`workflow run events`, `workflow run jobs` and, in a test, `run.detail`. It is
not in `workflow run get`. It never shows a value.

`object_id` is a reserved name. An activity fails with `user_error` when a key
of its input, its output, or the `args` or result of a `ctx.read` has that name,
at any depth.

An activity cannot write files, also not in `/tmp`. Opening a file to write,
create, truncate or append fails with `PermissionError`, and so does a library
that writes a cache or a temporary file. Keep data in memory and return it,
read with `ctx.read`, and keep state between runs in a [table](#tables). Reading
the files of the package works.

### What `ctx` gives an activity

| Member | Use |
| --- | --- |
| `ctx.read(alias, args, key=...)` | Read a declared projection |
| `ctx.log(level, message, fields)` | Write a log line. It is kept only when the policy captures `activity.log`. |
| `ctx.clock` | The time at which the step was scheduled, in milliseconds since 1970 |
| `ctx.random` | A Python `random.Random` with its own seed for each run, step and `map` item |
| `ctx.utc(ms=None)` | `ctx.clock`, or another time in milliseconds, as text such as `2026-12-30T05:40:12Z` |
| `ctx.printable(text, max_bytes=None, *, quote=False)` | Text that others wrote, made safe for people to read |

**Time and random numbers.** Use `ctx.clock` and `ctx.random` instead of `time`,
`datetime.now` and `random`. A test and a replay then get the same values again.

- `ctx.clock` is the start of the run for its first step, and the end of the
  step before for any other. In a `map`, the first step of an item gets the time
  when that item started. Waiting for a sandbox does not change it.
- A retry gets a new `ctx.clock`, but the same random numbers. An ID that you
  make with `ctx.random` stays the same when the step runs again.
- `ctx.utc()` writes `ctx.clock` as UTC text, and `ctx.utc(ms)` writes another
  time. Fractions of a second are dropped. A time outside the years 1 to 9999,
  such as microseconds passed by mistake, a bool or a text raises
  `ValueError`.
- The sandbox runs in UTC and has no system time zone data. For
  `zoneinfo.ZoneInfo("Europe/Paris")`, add the `tzdata` package to the
  project's [dependencies](projects.md#dependencies): `zoneinfo` reads it
  when the system has none. A local test uses your machine's data, so it
  passes without `tzdata` and the release then fails.

**Text that others wrote.** A command line, a file name or an email subject
can hide characters that turn the text around or that nobody sees.
`ctx.printable(text)` makes such text safe to put in a message or a case:

- Each character that nobody sees, or that changes the direction of the text,
  becomes a space. Letters of every language and emoji stay.
- The result is one line. With `quote=True` it keeps its lines and starts each
  with `>` and a space, so the text reads as a quote in Markdown.
- `max_bytes`, a whole number of at least 16, is the most UTF-8 bytes of the
  whole result. Any other value raises `ValueError`. A longer result ends in
  `(cut)`, and no character is cut in half.
- It removes characters, nothing more: Markdown and links in the text still
  work where you show it.

```python
note = "Command line:\n" + ctx.printable(cmd, 2000, quote=True)
```

Only an activity has `ctx`, so a flow can't call `ctx.utc` or
`ctx.printable`. They call nothing and count toward no limit. They
give the same result in a replay and in a test. The one exception: a local
test on another Python version can treat a very new Unicode character
differently from the sandbox.

**Reads.** `key` names a read within the step, so a retry of the step reuses the
result it already has. Always use a key with the same `args`. The result of one
read is at most 64 KiB, and those of all reads of a step 256 KiB together,
across all its attempts. Over that, the step fails with `read_limit`, and
`retry` does not run it again. A failed `ctx.read` ends the attempt, and the
activity cannot catch it. A read that the destination
[refuses](actions.md#when-a-destination-refuses) ends the step with the
refusal's reason, such as `access_denied`, and `retry` does not apply.

**Limits.** An activity that goes over one of these fails with `user_error`:

| Limit | Value |
| --- | --- |
| `ctx.read` and `ctx.log` calls in one attempt | 65 together, at most 16 of them reads |
| Keys in one step | 8, and at most the `max_calls` of each read. A key counts once, however many attempts use it. |
| One read | A key of 1 to 128 bytes, and `args` of 8 KiB, or 64 KiB for `ip.locate@1` |
| `level` of a log line | `debug`, `info`, `warning` or `error` |
| `message` of a log line | 16 KiB |
| `fields` of a log line | 64 fields. A value is text, a number, a boolean or `None`, not a list or a dict. A name is at most 64 bytes and does not say that it holds a secret, such as `password` or `token`. |
| `message` and `fields` together | 32 KiB |

Log one summary, not one line per item: a recording keeps only
[16 KiB of log lines for each attempt](data.md#capture-evidence-deliberately).

### Page through a list

`sensor.list@2`, `adapter.list@1`, `cases.notes@1` and `search.query@2`
return one page at a time. A flow cannot loop, so read the pages in an
activity with `ctx.read` and pass each page's `cursor` back until it is empty.
See [Read a search in pages](actions.md#read-a-search-in-pages).

```toml
[reads.sensors]
operation = "sensor.list@2"
binding = "lc"
projection = ["/cursor", "/items", "/truncated"]
max_calls = 8

[activities.offline_hosts]
entry = "activities.hosts:offline_hosts"
inputs = "schemas/selector.json"
outputs = "schemas/hosts.json"
reads = ["sensors"]
timeout_seconds = 60
class = "small"
```

```python
def offline_hosts(ctx, inputs):
    hosts, cursor = [], ""
    for n in range(8):
        args = {"selector": inputs["selector"], "limit": 100}
        if cursor:
            args["cursor"] = cursor
        page = ctx.read("sensors", args, key=f"page-{n}")
        hosts += [s["sid"] for s in page["items"] if not s["online"]]
        cursor = page["cursor"]
        if not cursor:
            break
    return {"hosts": hosts, "complete": not cursor and not page["truncated"]}
```

- Each page needs its own `key`, and a retry must read the same `args` with it.
- One step reads at most `max_calls` pages (8 at most), each up to 64 KiB, and
  256 KiB in all. Four full pages of 64 KiB use up the step, and the next read
  fails it with `read_limit`. Ask for smaller pages with `limit` or
  `page_size` when the items are large.
- Bound the loop by the pages you may read, and say in the result whether the
  list ended (`complete` above). Do not treat a partial list as the whole one.
  `sensor.list@2` reaches the first 20,000 matches, and sets `truncated` on
  every page when more match.
- Return only what the flow needs. The activity's output is at most 128 KiB.

## Retry

A `w.activity` step takes `retry={"max_attempts": N, "backoff_s": B, "on": [...]}`.
A `w.read` step takes the same without `on`.

| Field | Values |
| --- | --- |
| `max_attempts` | 1 to 4 |
| `backoff_s` | 1 to 60. Retry *n* waits `min(60, backoff_s * 2^(n-1))` seconds. |
| `on` | `lost` (the platform lost the step) and `exception` (the activity code raised). Activities only; reads take no `on`. |

Without `on`, only lost steps are retried. Add `"exception"` to retry when
the activity's code raises: it runs again with the same input. The final
failure keeps the last traceback summary, and history and the canvas show
the attempt count. A retry never repeats an effect. Writes have their own
[receipt and reconcile rules](actions.md#business-keys-and-receipts).

What an activity step reports, and when it is retried:

| What happened | State and reason | Retried with |
| --- | --- | --- |
| The code raised, or broke a [limit](#what-ctx-gives-an-activity) | `failed`, `user_error` | `exception` |
| A `ctx.read` was refused by the policy | `failed`, `user_error` | `exception` |
| A `ctx.read` got no usable answer | `failed`, `infrastructure` | `lost` |
| The `ctx.read` results of the step are over 256 KiB | `failed`, `read_limit` | never |
| The code passed `ctx.read` a number past 2^53-1. Send it as text. | `failed`, `number_too_large` | never |
| The destination refused a `ctx.read` | `failed`, the [refusal's reason](actions.md#when-a-destination-refuses) | never |
| The sandbox was lost while the code ran, and again on the platform's reruns | `failed`, `lease_expired` | `lost` |
| Three sandboxes in a row failed to start, and again on the platform's reruns | `failed`, `infrastructure` | `lost` |
| The code used more memory than its class has: Python raised `MemoryError`, or the sandbox was stopped for it | `failed`, `oom` | never |
| The code ran past its timeout | `failed`, `timeout` | never |
| The run reached its deadline first | `timed_out`, `deadline` | never |

### When the platform loses a step

A planned stop of the platform, such as an update or a change of scale,
interrupts nothing and makes nothing run again. The platform starts no new
steps on a part that is told to stop, and lets those that run end where they
are, with their reads, writes and questions to an AI. Only what is lost
without notice, such as a crash or a lost machine, runs again.

When a sandbox fails to start, or the platform fails before the step's code could start,
the step is offered again at once as the same attempt, up to three starts in
all. These starts are not reruns and don't wait. A step that waits for a
free sandbox uses none of them.

When three starts fail, the machine running the sandbox goes away, or the
sandbox stops without answering, the platform runs the same attempt again,
with the same attempt number, the same inputs, the same `ctx.clock` and
random numbers, and the answers to the reads that the lost attempt already
made. A read that was still under way can be sent again. Only a step whose
code had not delivered its result yet runs again: a delivered result counts
once. It does this at most twice per step: the first time at once, the
second after 1 minute, and only when that still fits before the step's and
the run's deadlines. These reruns don't count against `max_attempts` or the
policy's `max_activity_attempts`. The run's history shows them as `ready` with
the reason `platform_rerun`. If the reruns are lost too, the step fails as the
table says, and your `retry` applies.

Code that ends its own process, with `os._exit` or a crash in a package in C,
is not lost: the step fails with `user_error` and the class `ProcessEnded`, and
the platform doesn't run it again. See
[Why a run failed](operations.md#why-a-run-failed). When the platform can't
tell whether the code ended by itself, it treats the step as lost.

The platform never reruns what your code did: an exception, a `MemoryError`, a
timeout, an output that is too large, a module that did not import, or a
`ctx.read` that failed. One exception: the platform can't tell a lost machine
from code that ends its own process, or that the kernel stops for memory
before Python raises `MemoryError`. Both end without an answer, so both run
again, up to twice.

So the code of a step can run twice. It has no network of its own, so it
cannot change anything outside twice. A step that changes something outside
is never rerun this way. An action that may have gone out stays
`outcome_unknown`.

Give the run a few minutes more than its activities need, so that a rerun
still fits before the run's deadline.

In a test case, a `lease_expired` or `infrastructure` fault stands for a loss
that the reruns didn't recover. Tests don't add the time the reruns would take.

## Ask until it is ready

A sandbox, a scan or an export answers "running" at first. `w.poll` asks a
declared read again until the answer meets a condition. This flow submits a
file and waits up to 30 minutes for the verdict, checking every 30 seconds:

```toml
[reads.job]
operation = "http.get@1"
binding = "sandbox"
projection = ["/json", "/status"]
max_calls = 1
```

```python
from limacharlie.workflow import workflow


@workflow
async def main(w, event):
    job = await w.effect("submit_file", "http.send@1", connection="sandbox", target=event["sha256"],
                         args={"method": "POST", "path": "/v1/jobs", "json": {"sha256": event["sha256"]}},
                         operation_key=event["detect_id"], projection=["/json/id", "/status"],
                         timeout_s=300)
    try:
        report = await w.poll("wait_for_verdict", "job",
                              args={"path": "/v1/jobs/{id}", "params": {"id": job["json"]["id"]}},
                              until=lambda answer: answer["json"]["state"] == "done",
                              every_s=30, timeout_s=1800)
    except NoAnswer:
        return {"verdict": "none in 30 minutes"}
    return {"verdict": report.get("json", {}).get("verdict", "unknown")}
```

`until` is a condition over the answer, which it reads under the step's own
ID, and over values the flow already has. The step's value is the first
answer that meets it. A poll works for every declared read.

- `every_s` is the time from an answer to the next check, 5 to 86,400
  seconds. `timeout_s` covers all checks together and must be longer than
  `every_s`. Both are numbers in the source.
- One poll makes at most 1,000 checks, so `timeout_s` divided by `every_s`
  can be at most 1,000. A poll takes no `retry`.
- The time starts when the poll first has a place among the run's parallel
  jobs. Until then only the run's own deadline counts, so the poll keeps its
  whole `timeout_s` however long it waits for that first place. After that,
  waiting for a place again or for its turn to call uses the time up, so a
  poll whose connection is at its limits can end `timed_out` without a
  check.
- While it waits, the poll uses no worker, sandbox or call, and takes no place
  among the run's parallel jobs. The wait survives an engine restart. A check
  that was under way is made again.
- Each check asks the live policy and counts as one provider call against the
  run's limit. A revoked permission ends the step.
- A check without a usable answer, a 429 or a full call limit is not the end:
  the next check asks again, later if the service said so in `Retry-After`.
  Any other refusal fails the step at once.
- A field that the answer lacks, or that holds another type, means not ready.
- When the next check does not fit in the time left, the step ends
  `timed_out` at once. The reason is `not_ready` when a check got a usable
  answer, else `unknown`. Both go to `except NoAnswer`, or without it to
  `except Failed`. The job's `detail` names a field that the last answer
  lacked, never a value.

The console shows one step. `at.attempt` is the number of the check, up to
1,000, and the job's `next_check_ms` says when the next one is. The history
has the first wait and the end of the step, not every check.

To test a poll, see [Tests of a poll](testing.md#tests-of-a-poll).

## Change something outside

```python
adapter = await w.read("read_adapter", "adapter", args={"name": event["adapter"]}, timeout_s=10)
done = await w.effect("turn_off", "adapter.disable@3", connection="lc",
                      target=event["adapter"],
                      args={"name": event["adapter"], "expected_version": adapter.get("version", "")},
                      operation_key=event["detect_id"], timeout_s=10)
```

`w.effect` sends one change and returns its result. The operation is fixed
text. `operation_key` identifies the business event, so a repeated run does not
write twice. Without it, the action is done once per run; see
[Business keys and receipts](actions.md#business-keys-and-receipts).
`timeout_s` is 10 seconds when you leave it out, and 160 for
[a call of an extension](extensions.md).

In the run's history, the action has a step of its own: `turn_off_intent`,
the plan that `turn_off` sends. No other step can have that ID, so the ID of
such a `w.effect` is at most 57 characters.

A reviewed operation needs an approval, because a person reads the change
before it is sent. Describe it first with `w.intent`, which sends nothing,
then ask, then pass the approval to the effect:

```python
change = w.intent("isolate", "sensor.isolate@1", connection="lc", target=event["sid"],
                  args={"sid": event["sid"]}, operation_key=event["detect_id"])
ok = await w.approval("ask", change, timeout_s=3600,
                      reason="Isolate {host}: it ran {name}.",
                      facts={"host": event["hostname"], "name": event["file"]})
done = await w.effect("apply", change, approval=ok, timeout_s=60)
```

The build refuses the one call for an operation, or arguments, that need an
approval. `w.intent` is also for a plan that something else uses: a second
`w.effect` of the same plan, `w.restore`, `w.on_cancel`, or a flow that reads
the plan. A plan that no person approves and nothing else uses is refused with
`separate_intent`: write the action in `w.effect` itself.

`reason` and `facts` tell the person why the run asks; see
[Say why the run asks](requests.md#say-why-the-run-asks). `w.approval` tells nobody by itself. The request waits in **Approvals** in the
console, in `run list` and in `pending_approvals`, until someone looks. To
send a message when a run starts to wait, set
[`monitor.approvals`](requests.md) in the policy, with a channel.

The [operation catalog](connectors.md) lists which operations need one. A
denied approval ends the run as `blocked`, and a late one as `timed_out`,
unless the flow [handles them](#continue-after-a-denial-or-no-answer).
Declare the operation, the connection and the approval's step ID in
[`workflow.toml`](projects.md#connections-reads-and-effects).

## Continue after a denial or no answer

One workflow runs in hundreds of tenants. In some of them an analyst will
deny the isolation, and in others nobody will answer overnight. Without
handling, those runs stop as `blocked` or `timed_out`, and somebody has to
find them. Catch both cases in the flow and do the next useful thing:

```python
from limacharlie.workflow import workflow


@workflow
async def main(w, event):
    plan = w.intent("isolate", "sensor.isolate@1", connection="lc", target=event["sid"],
                    args={"sid": event["sid"]}, operation_key=event["detect_id"])
    try:
        ok = await w.approval("ask", plan, timeout_s=14400)
    except Denied:
        return {"result": "denied"}
    except NoAnswer:
        await w.effect("remind", "notify.person@1", connection="feedback", target="soc-lead",
                       args={"channel": "soc-lead"}, operation_key=event["detect_id"], timeout_s=30)
        return {"result": "no answer"}
    await w.effect("apply", plan, approval=ok, timeout_s=60)
    return {"result": "isolated"}
```

```toml
effects = ["notify.person@1", "sensor.isolate@1"]
approvals = ["ask"]

[connections.lc]
adapter = "lc@1"
operations = ["sensor.isolate@1"]

[connections.feedback]
adapter = "feedback@1"
operations = ["notify.person@1"]
```

- `Denied` and `NoAnswer` need no import.
- The `try` holds exactly one awaited step. `Denied` fits only `w.approval`.
  `NoAnswer` fits `w.approval`, `w.signal`, `w.collect`, `w.subflow`,
  `w.read`, `w.ask` and an effect that waits for a callback.
- For a read, `NoAnswer` means its time ran out, or it was still lost after
  its retries, also when the last try got an error answer and the step is
  `failed`. A destination that refuses the read fails the step. Catch
  that with [`except Failed`](failures.md).
- `except Denied as denial:` gives the handler the denial: `denial["denied_by"]`
  is who denied, and `denial["approved_by"]` the list of those who had
  approved before, often empty, each as `user:<user ID>` or `apikey:<key ID>`. Only
  `Denied` and [`Failed`](failures.md) take a name: `except NoAnswer as x`
  fails the build.
- A handler may `return`. Inside a handler, the step's name has no value.
  Using `ok` there fails the build: "`ok` has no value here: the step `ask`
  did not answer." After the `try`, the name has a value only when every
  handler returns.
- Inside a handler, a `try` cannot give its step a name bound before the
  handler. The value would be lost where the handler ends, so the build
  refuses it with `branch_rebinding_unsupported`. Use a new name. A handler
  that assigns a new name, such as `why = "denied"`, builds.
- Without the matching `except`, the step ends as before: `blocked` with
  `denied`, or `timed_out`.
- When the live policy no longer allows the run, a denial ends the run as
  `blocked` with `denied`, and `except Denied` does not run. See
  [When the policy changed](operations.md#when-the-policy-changed-while-the-run-waited).
- Cancelling the run, the run's deadline and a revoked permission never go
  to a handler. They end the run as before. Keep the step's `timeout_s`
  shorter than the run's deadline, 24 hours by default, or the deadline
  comes first.
- Run history and the canvas show the step as `blocked` (denied) or
  `timed_out`, and the path the run took.

**A denial holds for the rest of the run.** A later approval or send of the
same action in this run, or in any run it starts (its children, their
children, and so on), ends `failed` with `denied_by_person` before anyone is
asked or anything is sent. The refused job has `denied_at`, the step at
which the person denied the change, and `denied_run_id` when that was in a
run above this one. The same action is:

- the same operation, in any version;
- the same destination: for LimaCharlie's own services, the organization's
  service, through whatever connection or identity; for an outside service,
  the host and the Secret;
- the same arguments that say what is done, as the service reads them.

These do not make another action: the connection name, the target shown to
the reviewer, the operation key, the state the step read before (such as
`expected_last_updated_at`, a revision or an expected status), the `reason`
of a quarantine and the `ai_client` of a new case. Any other changed value
makes another action, and a different change, such as tagging the sensor
instead, can still be asked for.

The target of `cases.create@2` and `http.send@1` is only a label. A workflow
that opens a case for each host must name the host in the case's summary or
detection. Otherwise denying the case of one host refuses those of the
other hosts that were not sent yet. In a test, two connections of an outside
service are two destinations.

**A denial in a child does not bind the run that started it.** The parent can
still ask for the same change, or send it if that step needs no approval. When
the parent must respect the child's answer, have the child return it and check
it in the parent. When one answer must hold for all children, ask for the
approval in the parent, before it starts them.

To test the handlers, set `fakes.approvals["ask"] = False` for a denial, and
raise `Fault("timed_out")` from the approval fake for no answer. A signal
with no fake times out. In a JSON suite, a denial is the approval result
`{"status": "ok", "value": false}` and no answer is
`{"status": "timed_out", "code": "deadline"}`.

## Batch events per key with `collect`

A start that carries a `key` joins the queue of the run that owns
`(workflow, source organization, key)`, or starts a run that becomes the
owner. See [Keyed starts](triggers.md#keyed-starts). The owner drains its
queue with `collect`:

```python
more = await w.collect("batch", max_items=256, timeout_s=60)
```

- Without `until_ms`, `collect` returns what is queued now. Use it this way
  after a start `delay`: the run sleeps while the queue fills, then drains it.
- With `until_ms=T`, it waits until `max_items` events are queued, `T`
  passes or a flushed event arrives. A flushed event that is already queued
  ends the wait at once.
- Set `timeout_s` longer than the wait you ask for. If it passes first, the
  step times out and takes nothing: the events stay queued for the next run.
- It returns the queued inputs in arrival order, at most `max_items` (1 to
  256) and `max_bytes` (16 KiB to 512 KiB). The event that started the run is
  the run's input, not part of the batch.
- With [`require_review`](releases.md#while-an-update-waits-for-its-review),
  `collect` takes only events that an approved policy allows, and leaves the
  others in the queue. It can then return fewer than `max_items` before `T`,
  but never none: without an allowed event it waits on. An approval doesn't
  wake it. It takes what it may at `T`, or when later events of the key
  arrive.
- `release=True` (the default) ends the run's ownership of the key when the
  step completes. Later events start a successor, and events already queued
  start one at once. `release=False` keeps the key for another `collect`.
  Ownership always ends when the run ends.
- In a run started without a key, `collect` returns `[]` and records the
  reason `unkeyed`. After a `collect` that released the key, a later one
  returns `[]` with the reason `released`.
- A recording keeps the inputs each `collect` took, within the capture
  limits, so a run that collected events can be replayed. A batch over those
  limits marks the capture partial, with the reason.

### Empty a burst into one record

A test suite on one build host raises thousands of alerts in a few minutes.
A flow has no loop, but it doesn't need one to count them all into one
record:

- One run can hold several `collect` steps, each taking up to 256 events.
- Events still queued when the run lets go of the key start the next run at
  once, without the rule's delay.
- Every run adds to the same table record.

```python
from limacharlie.workflow import workflow


@workflow
async def main(w, alert):
    first = await w.collect("first", max_items=256, max_bytes=131072, release=False, timeout_s=60)
    second = await w.collect("second", max_items=256, max_bytes=131072, release=False, timeout_s=60)
    third = await w.collect("third", max_items=256, max_bytes=131072, timeout_s=60)
    tally = await w.activity("tally", "tally", {"alert": alert, "batches": [first, second, third]})
    await w.table_write("add", ops=[{"table": "bursts", "key": trigger["key"], "op": "incr",
                                     "column": "alerts", "by": tally["count"]}])
    return tally
```

```python
def tally(ctx, inputs):
    return {"count": 1 + sum(len(batch) for batch in inputs["batches"])}
```

`workflow.toml` declares the table alias (`[tables] bursts = "write"`) and
the `tally` activity. The `workflow_table` record that the alias maps to
needs a number column for `incr`, such as `columns: {alerts: number}`.

Start the workflow with a [keyed start](triggers.md#keyed-starts) whose key
is the host and whose `delay` is a minute, such as `delay: 1m`. The first run
waits that minute while alerts queue, then takes its own alert and up to 768
queued ones, and adds their number to the host's record. Each `collect`
takes at most 128 KiB, so the three batches and the alert fit in the 512 KiB
of one activity input. With larger alerts a run takes fewer. The runs after
it start without the delay and drain what is left. A burst of 3,000 alerts
gives at least four runs and one record that says 3,000. The activity is where you
would also count by rule or keep the first and last time. Size
`queue.max_per_key` for the burst, as [Keyed starts](triggers.md#keyed-starts)
explains.

The count is exact only while every run completes. A `collect` takes its
events out of the queue, so a run that fails after it does not pass them on,
and the record then counts fewer.

## Group alerts by a key

Three alerts about one person should give one case, not three. For an MSSP,
three cases for one incident in each of hundreds of tenants is the noise the
workflow should remove. Claim a key, such as the user, as the first step. The
first run owns the group, and later runs hand it their alert and stop. The
owner opens one case, and alerts that arrive later go into the same case:

```python
from limacharlie.workflow import workflow


async def respond(w, alert):
    plan = w.intent("isolate", "sensor.isolate@1", connection="lc", target=alert["sid"],
                    args={"sid": alert["sid"]}, operation_key=alert["detect_id"])
    try:
        ok = await w.approval("ask", plan, timeout_s=3600)
    except Denied:
        return {"isolated": False}
    except NoAnswer:
        return {"isolated": False}
    await w.effect("apply", plan, approval=ok, timeout_s=60)
    return {"isolated": True}


@workflow
async def main(w, alert):
    group = await w.claim("same_user", key=alert["user_key"])
    if w.branch("already_handled", group["joined"]):
        return {"result": "joined", "run": group["run_id"]}
    await w.sleep("gather", seconds=5)
    first = await w.collect("take_first", max_items=256, release=False, timeout_s=60)
    text = await w.activity("summary", "describe", {"alert": alert, "more": first})
    filed = await w.effect("open_case", "cases.create@2", connection="cases", target=alert["user_key"],
                           args={"severity": "high", "summary": text["text"]}, timeout_s=30)
    answer = await w.group("respond", fn=respond, inputs=alert, timeout_s=7200)
    rest = await w.collect("take_late", max_items=256, timeout_s=60)
    if w.branch("late_alerts", rest != []):
        late = await w.activity("late_summary", "describe", {"alert": alert, "more": rest})
        await w.effect("add_late", "cases.note@2", connection="cases", target=filed["case_number"],
                       args={"case_number": filed["case_number"], "content": late["text"]},
                       operation_key=alert["detect_id"], timeout_s=30)
    return {"result": "owner", "run": w.run_id, "isolated": answer["isolated"]}
```

```python
# activities/alerts.py
def describe(ctx, inputs):
    alerts = [inputs["alert"]] + inputs["more"]
    names = sorted({a.get("title", "alert") for a in alerts})
    return {"text": f"{len(alerts)} alerts about {inputs['alert']['user_key']}: " + ", ".join(names)}
```

```toml
effects = ["cases.create@2", "cases.note@2", "sensor.isolate@1"]
approvals = ["ask"]

[connections.lc]
adapter = "lc@1"
operations = ["sensor.isolate@1"]

[connections.cases]
adapter = "cases@1"
operations = ["cases.create@2", "cases.note@2"]

[activities.describe]
entry = "activities.alerts:describe"
inputs = "schemas/describe_in.json"
outputs = "schemas/describe_out.json"
reads = []
timeout_seconds = 10
class = "small"
```

The owner runs in this order:

1. `w.claim` makes it the owner. A run that comes later joins it and stops.
2. `w.sleep` gives the alerts of the same incident a few seconds to arrive.
3. `w.collect(release=False)` takes them, and the run keeps the key. Alerts
   that arrive from now on queue for it.
4. The run opens the case and does the work. Here a person decides on the
   isolation.
5. The last `w.collect`, with `release=True` (the default), takes the alerts
   that came meanwhile and lets go of the key. The note adds them to the same
   case.

Late alerts reach the case at the end of the run, so after the person has
answered.

**Claim first.** The claim is what makes later runs join. Do nothing before
it that you can do after it.

**Give the flow one end.** Every way out after the first `collect` must pass
the last one. A `return` in between skips it. Put "ask, then act or not" in a
[`w.group`](#fan-out-and-joins) that returns the answer, as `respond` does
above. Without the last `collect`, the run ends with the key's alerts still
waiting. Exactly one new run then starts with them, and it opens a second
case.

**When the event does not hold the key.** Work it out in an activity, then
claim at once:

```python
    who = await w.activity("resolve", "resolve_user", {"alert": alert})
    group = await w.claim("same_user", key=who["user_key"])
```

```python
# activities/users.py
def resolve_user(ctx, inputs):
    alert = inputs["alert"]
    user = alert.get("user") or alert.get("user_name") or alert.get("actor", "")
    return {"user_key": user.strip().lower()}
```

Runs that must finish the activity first claim one after the other. When
the first run has already let go of the key, a later one becomes a new owner
and opens its own case. Keep that activity short. Each alert still pays for
its own activity, so when the D&R rule already knows the key, a
[keyed start](triggers.md#keyed-starts) is cheaper.

### What a claim returns

`w.claim` returns `joined` and `run_id`:

- **Free key.** This run becomes the owner: `joined` is `false` and
  `run_id` is this run.
- **Another live run owns the key.** This run's own input goes into the
  owner's queue: `joined` is `true` and `run_id` is the owner. The owner's
  `collect` takes it, and a waiting `collect` wakes up.
- **Events wait under this key for capacity.** This run becomes the owner
  and collects them.

`w.claim` does not wait and takes no `timeout_s` or `retry`. It needs
nothing in `workflow.toml`, and it has nothing for `try` to catch: putting
it in a `try` fails the build with `invalid_try`. The key is 1 to 256 bytes
with no control character. A constant key that breaks this fails the build
with `invalid_claim`, and a computed one fails the step with `invalid_input`.

The owner keeps the key until a `w.collect` with `release=True` or the end
of the run. A `collect` takes what is queued when it runs, so the owner waits
first, with `w.sleep` or with `until_ms`.

The claim and the end of the owner are ordered, so no alert is lost or taken
twice. Either the alert is queued before the owner lets go, and the owner or
its successor takes it, or the joining run becomes the new owner. When the
owner ends with alerts still queued, a successor starts from the first one,
claims the same key, finds it owns it, and goes on. A run that fails or is
cancelled hands its waiting alerts to a new run the same way. The successor
starts only if the policy still allows every start that the alert came by:
the rule, the person, the parent workflow, also through earlier claims.
Otherwise the alert is dropped.

**Limits.**

- Keys are scoped by source organization, like trigger keys, so two tenants
  never share a group.
- A run holds one key at a time. A claim of another key lets go of the
  first, including the key the run started with.
- The input handed over must fit a queued event, 16 KiB. A key queues up to
  `queue.max_per_key` alerts, 1,000 unless the
  [policy](triggers.md#keyed-starts) sets another number. A full queue or a
  larger input fails the step, and so the run. Nothing is dropped silently.
- A `collect` takes at most `max_items` alerts, up to 256, and 512 KiB.
  What the last one leaves goes to a new run, which opens its own case.
- A `collect` takes the alerts of the key the run held when it began to
  wait. If the run lets go of that key meanwhile, the `collect` returns an
  empty list at once. Alerts of the new key stay queued for a later
  `collect`. A run without a key gets an empty list at once too.
- A claim of a key that no run owns takes the alerts waiting there, except
  those older than `queue.ttl_seconds`, which are dropped.
- The queue keeps the order of claims, not event time. Sort by the event's
  own time in an activity when it matters.
- An alert keeps at most 16 starts that it came by, besides that of the run
  that holds it. Each rule counts as one, and every other kind of start as
  one. A claim that would hand on an alert with more fails the step with
  `budget_exceeded`, and `detail` says why. The run keeps the alert, and
  nothing is dropped.
- The input of a child run counts as sent by its parent workflow, not by what
  started the parent.

**Who can approve.** Everyone whose input a joining run carried counts as
someone whose input the owner used, so none of them can approve the owner's
changes. A joining run that is cancelled after it joined does not take its
alert back.

An answer from another system can arrive before the owner waits for it.
See [Send a signal before the wait](operations.md#send-a-signal-before-the-wait).

### Test a group

In pytest, `fakes.claims["same_user"] = {"joined": True, "run_id": "<owner run ID>"}`
makes the run join. In the JSON suite, give the `w.claim` step a `claim`
observation:

```json
{"kind": "claim", "at": {"step_id": "same_user", "path": [], "attempt": 1}, "op": "claim",
 "offset_ms": 0, "result": {"status": "ok", "value": {"joined": true, "run_id": "<owner run ID>"}}}
```

Without one, the run owns the key. An `event` observation, such as
`{"kind": "event", "offset_ms": 1000, "value": {...}}`, is the input of a
run that joins the owner's queue at that time. To test a late alert, give
it an offset after the first `collect`, and give the approval a later offset
than the alert. A `collected` assertion counts what each `collect` took.

## One case until an hour of quiet

A noisy rule fires on one host all afternoon. You want one case while it
keeps firing, and a new one when it fires again after an hour of quiet. A
single run cannot wait for that: a flow has no loop, and `collect` waits for
a fixed time. Keep the open case in a table record instead, and let the TTL
end it:

```yaml
hives:
  workflow_table:
    noisy-host-open-cases:
      data:
        columns: {case_number: number}
        ttl_seconds: 3600
        ttl_from: write
      usr_mtd:
        enabled: true
```

Start the workflow with a [keyed start](triggers.md#keyed-starts) whose key
is the host, such as `key: '{{ .routing.hostname }}'`. Alerts for one host then
queue for one run at a time:

```python
from limacharlie.workflow import workflow


@workflow
async def main(w, alert):
    await w.sleep("gather", seconds=60)
    more = await w.collect("batch", max_items=256, release=False, timeout_s=60)
    text = await w.activity("summary", "describe", {"alert": alert, "more": more})
    seen = await w.table_get("look_up", "open_cases", trigger["key"])
    if w.branch("case_is_open", seen["value"] != {}):
        number = seen["value"]["case_number"]
        await w.effect("add_alerts", "cases.note@2", connection="cases", target=number,
                       args={"case_number": number, "content": text["text"]}, timeout_s=30)
        await w.table_write("keep_open", ops=[{"table": "open_cases", "key": trigger["key"], "op": "put",
                                               "value": {"case_number": number}}])
        return {"case_number": number, "new_case": False}
    filed = await w.effect("open_case", "cases.create@2", connection="cases", target=alert["hostname"],
                           args={"severity": "medium", "summary": text["text"]}, timeout_s=30)
    await w.table_write("remember", ops=[{"table": "open_cases", "key": trigger["key"], "op": "put",
                                          "value": {"case_number": filed["case_number"]}}])
    return {"case_number": filed["case_number"], "new_case": True}
```

```toml
triggers = ["dr"]
effects = ["cases.create@2", "cases.note@2"]

[connections.cases]
adapter = "cases@1"
operations = ["cases.create@2", "cases.note@2"]

[tables]
open_cases = "write"
```

- `w.sleep` lets the alerts of the next minute arrive, and `collect` takes
  them, so a burst gives one note, not one per alert. A run that follows
  another starts without the rule's `delay`, which is why the wait is a
  `w.sleep`.
- `release=False` keeps the key until the run ends. Alerts that come
  meanwhile start the next run only after this one wrote the table, so two
  runs never open two cases.
- Every write of the record restarts its hour (`ttl_from: write`). An hour
  without alerts lets it expire, and the next alert opens a new case.
- An analyst may close the case within the hour. To start a new one then,
  read the case with `cases.get@1` and branch on its `status`.

To test the hour, run again on the same `Fakes` with a later clock; see
[Run again later](testing.md#run-again-later).

**Which grouping to use.** Use this table recipe for "one case per host, or
per user, while it keeps firing": it is the recommended way to stop a noisy
rule from opening a case per alert. Use [Group alerts by a key](#group-alerts-by-a-key)
when one run must decide something for the whole incident, such as an
approval to isolate, and the group ends with that run.

## Tables

A table is a `workflow_table` Hive record. The flow refers to it by alias:
declare the alias in `workflow.toml` (`[tables] alias = "read"` or
`"write"`), map the alias to the record name in the profile
(`tables: {alias: record-name}`) and grant the record in the policy
(`tables: {record-name: read}`). The policy names the record, not the alias.
See [Shared tables](data.md#shared-tables) for the record fields.

```python
rec = await w.table_get("prev", "entity_scores", trigger["key"])  # {table, key, value, etag?}
recs = await w.table_read("many", keys=[{"table": "t", "key": "a"}, {"table": "t", "key": "b"}])
res = await w.table_write("save", ops=[
    {"table": "entity_scores", "key": trigger["key"], "op": "merge", "value": {"score": out["score"]}},
    {"table": "counters", "key": "scored", "op": "incr", "column": "n", "by": 1},
])
if w.branch("lost_race", not res["ok"]):
    ...
```

- `table_get` returns `{}` as the `value` of a record that does not exist.
- Operations: `put` replaces a record, `merge` is a shallow upsert, `incr`
  adds `by` to a `number` column (creating the record if absent), and
  `delete` removes it.
- Preconditions: `if_etag` or `if_absent`, never both.
- One write holds up to 32 operations over at most 4 tables, each
  `(table, key)` once, also when two aliases name the same table. It is all or
  nothing. A failed precondition writes
  nothing and returns `{"ok": false, "conflicts": [{table, key, reason}]}`
  with the reason `etag_mismatch`, `exists`, `absent` or `table_full`.
  Branch on `res["ok"]`. A type error fails the step with `table_invalid`.
- The write commits in the same transaction as the step, so table state and
  run progress move together, exactly once.
- A per-operation `ttl_seconds` (at least 60) can only shorten the table's TTL.
- Writers to one key take turns. Keep a key under about 10 writes per
  second, or split a counter across several keys.

## Flags

`w.flags` reads one table record at run time and returns its value, or `{}`
when the record is absent. The `key` argument defaults to `"flags"`.

```python
flags = await w.flags("flags", table="runtime_config")
if w.branch("shadow", flags.get("shadow", False)):
    ...
```

Give every flag a default with `.get`, so the flow still runs before anyone
has written the record. `flags["shadow"]` fails the run when the flag is not
set.

Each call reads the live value and records it in history, so a replay sees
the same value. Two calls in one run can see different values. Read once at
the start to pin a run to one value. Flipping a flag is a table write, not a
release; see [Flags and live configuration](data.md#flags-and-live-configuration).
Configuration that must be reviewed and frozen belongs in the profile's
`config` instead.

## Fan-out and joins

```python
async def one(w, item):
    r = await w.activity("check", "check_one", item)
    return r

results = await w.map("each", fn=one, items=event["items"], key_pointer="/id",
                      concurrency=8, mode="settled", timeout_s=600)
h = await w.spawn("bg", fn=one, inputs=event, timeout_s=600)
r = await w.join("bg_done", h, timeout_s=600)
r2 = await w.group("inline", fn=one, inputs=event, timeout_s=600)
```

`map` runs the function once per item. A `spawn` handle must reach a `join`;
`group` is a spawn and join in one step. The function sees only its own input,
`config` and `trigger`. When it needs more, put it in the item.

### Items of a map

- `items` is a list of at most 256. A longer one fails the step with
  `too_many_items`, which [`except Failed`](failures.md) can catch. `detail` names the step, the count and the limit. The
  build refuses a list written in the flow that is too long.
- `key_pointer` points at a text of 1 to 128 bytes that is different in every
  item. Use `""` when the items themselves are texts. The build refuses a map
  whose schema shows keys that are not text, such as objects with
  `key_pointer=""`. A missing or repeated key fails the step, and so the run,
  with `invalid_fanout` before any item starts.
- `concurrency` is 1 to 16. The map also runs no more items at once than the
  policy's `max_parallel_jobs`. The whole run, with its nested maps and child
  workflows, runs at most 16 steps at a time.
- An item that waits for an approval keeps its place until it ends. A map
  over 40 hosts that each need an approval therefore asks at most
  `concurrency` approvals at once, and never more than 16 in a run. The next
  approval is asked when an earlier item ends: approved, denied or out of
  time. Give the map a `timeout_s` long enough for the approvers to work
  through all the items.

For more than 256 items, let an activity split the list into parts. Give each
part a key and a list, `map` over the parts, and `map` over the list in their
function.

- A list that is too long or a bad key then fails only its part. With
  `mode="settled"` on the outer map the run goes on, so check the results of the
  parts. Keys are compared within one part, not across parts.
- A run and its child workflows start at most 4,096 steps. Each item counts as
  one more than the steps in it, so with one step per item that is about 2,000
  items. Over that, the run ends as `blocked`, also with `mode="settled"`. For
  more items, start several runs.
- The activity that splits the list can return at most 128 KiB.

### Results of a map

`w.map` returns a list with one entry per item, in the order of the items:

```json
[
  {"state": "completed", "value": {"hostname": "ws1"}},
  {"state": "failed", "reason": "unknown"}
]
```

A completed item has a `value` and no `reason`. Any other item has a `reason`
and no `value`, and its `state` is `failed` or `timed_out`. When a destination
[refused](actions.md#when-a-destination-refuses) the item's step, `reason` is
the refusal's, such as `case_changed`. With `case_merged`, the item also has
`merged_into` when Cases names the case that remains:
`{"state": "failed", "reason": "case_merged", "merged_into": 9}`. `w.join`, `w.group`
and `w.subflow` return the plain value instead.

`mode` says what failed items do to the map:

| `mode` | The map completes when |
| --- | --- |
| `all` | Every item completed. Otherwise the step fails with `child_outcome`. |
| `settled` | Every item ended, however it ended |
| `quorum` with `quorum=N` | At least N items completed. Otherwise the step fails with `child_outcome`. |

A failed item does not stop the others in any mode. These stop or hold a map
whatever its mode:

- An item that is `blocked`, for example by a denied approval, ends the run as
  `blocked`. When a person denied an approval in it, the reason is `denied`,
  unless another item ended without success for another reason: then it is
  `child_outcome`.
- When the map's `timeout_s` passes, the run ends `timed_out` with `deadline`,
  and the results of the finished items are lost. For a map inside an item of
  another map, only that item ends this way. Give the map more time than its
  slowest items need, with their retries. The items stop first: each at its
  next step, an item with a call on its way when the answer comes, and an
  item with a write nobody knows once a person settled it. No step
  after the map runs before they all stopped. A `join` that runs out of time
  stops its spawned function the same way.
- Results over 512 KiB together fail the step with `result_limit`. So do
  results that bring the run over 256
  [values that look like credentials](http.md#fields-that-hold-credentials),
  or 128 KiB of them.
- An item with a write whose outcome is unknown holds the map. The run is
  `needs_resolution` until you
  [resolve the write](operations.md#reconcile-an-unknown-write), also after
  `timeout_s` has passed.

### Let some items fail

Use `mode="settled"`, and pass the items to the activity next to the results.
Both lists have the same order, so the activity can say which item failed and
why. Together they must fit in the 512 KiB of an activity input:

```python
async def look_up(w, item):
    host = await w.read("host", "sensor", args={"sid": item["sid"]}, timeout_s=10)
    return host


@workflow
async def inventory(w, event):
    hosts = await w.map("hosts", fn=look_up, items=event["sensors"], key_pointer="/sid",
                        concurrency=8, mode="settled", timeout_s=600)
    out = await w.activity("report", "report", {"sensors": event["sensors"], "hosts": hosts})
    return out
```

```python
def report(ctx, inputs):
    found, failed = [], []
    for sensor, host in zip(inputs["sensors"], inputs["hosts"]):
        if host["state"] == "completed":
            found.append(host["value"]["hostname"])
        else:
            failed.append({"sid": sensor["sid"], "reason": host["reason"]})
    return {"found": found, "failed": failed}
```

In the input schema of the activity, an entry requires only `state`:

```json
{
  "type": "object",
  "properties": {
    "state": {"type": "string"},
    "reason": {"type": "string"},
    "value": {
      "type": "object",
      "properties": {"hostname": {"type": "string"}},
      "required": ["hostname"],
      "additionalProperties": false
    }
  },
  "required": ["state"],
  "additionalProperties": false
}
```

## Subflow

```python
info = await w.subflow("enrich", "enrichment", inputs={"host": event["host"]}, timeout_s=600)
```

`w.subflow` calls a child workflow and returns its output. When the child does
not complete:

| The child | The parent |
| --- | --- |
| Failed, was cancelled, completed only in part, or timed out in one of its own steps | The step fails with `child_outcome` |
| Ended `blocked` because a person denied an approval | Ends `blocked` with `denied`, which is [no failure](operations.md#a-run-that-a-person-denied) |
| Ended `blocked` for another reason | Ends `blocked` with `child_outcome` |
| Is `needs_resolution` | Waits as `needs_resolution`. [Resolve the write in the child](operations.md#when-a-child-run-needs-a-resolution). When the child continues and ends, the parent goes on by itself. |
| Has not ended when its time is up: the step's `timeout_s`, or `limits.run_seconds` in the child's policy (24 hours by default) if that is shorter | Ends `timed_out` with `child_timeout`, and stops the child |

The time that a child waits for a resolution counts too. An unknown write in the
child still needs a resolution after the parent has ended.

To set one up:

1. In the child's `workflow.toml`, include `subflow` in `triggers`, and set
   `allow_subflow: true` in its policy.
2. Publish the child to every organization that gets the parent, and activate
   it there. `workflow build` and `workflow validate` print its
   `artifact_sha256` offline, and so does `workflow publish`. This is not the
   `package_sha256` that the records use. A parent built where the child is
   missing is refused with `CHILD_PACKAGE_MISSING` (field `children.<alias>`),
   which does not say which organization lacks it.
3. In the parent's `workflow.toml`, add the child under `[children]`. The
   alias is the child's workflow name:
   `enrichment = "<artifact_sha256 of the child>"`. Then run
   `limacharlie workflow lock` again.
4. Add `workflow.test-children.json` to the parent project and to `include`.
   It holds one test configuration per child, for example
   `{"enrichment": {}}`. The regional build needs it, even when every test
   case [fakes the child](testing.md#child-workflows).
5. In the parent's profile, set `children` to the same alias and
   `artifact_sha256`.

Writing the parent's policy pins the child release that is active at that
moment. To move the parent to a new child package, repeat steps 2 to 5 and
publish the parent. To move it to a new child configuration, write the
parent's policy again. A changed connection, Secret or AI agent of the child
needs no write: the next start makes new releases of the child and the parent,
which wait for their approval where a policy requires review. When the parent is cancelled or reaches its deadline,
the child stops too. Children can nest 4 levels deep.

**A paused child** holds every workflow that starts it, at any depth:

- The parent is `blocked` with the reason `POLICY_PAUSED`, and `blocking_child`
  names the child. A start of the parent is refused with `POLICY_PAUSED` and the
  field `children.<alias>`.
- A run of the parent that is under way ends when it comes to the step of the
  child: `blocked`, with `authorization_revoked`. Runs of the child that had
  begun go on.
- The parent's schedule stays armed. The slots during the pause start nothing.
- When the pause ends, the parent is ready again, with no write and no review.
- Until then, a changed policy of the parent is refused with
  `CHILD_NOT_READY`. You can still pause the parent or roll it back.

Every child run is a run of its own: it counts toward the child's
`max_starts_per_hour` and the monthly run limits. A `map` over 200 items that
calls a child starts 200 more runs.

## Compile diagnostics

Every error names the place and says what to write instead, on your machine and
in the [regional build](testing.md#the-regional-build-gate). When the `hint`
tells you to run a command, `command` holds that command by itself, without
the values that only you know. The most common codes:

| Code | Fix |
| --- | --- |
| `await_required`, `await_forbidden` | Await every operation except `value`, `intent` and `on_cancel`. |
| `literal_required` | Step IDs, aliases, operations and table names are literal strings. |
| `unsupported_syntax`, `lowering_failed` | Use the named Flow operations. Move logic into an activity. |
| `unknown_operation`, `invalid_arguments` | Check the call against this page. |
| `invalid_module` | Keep only a docstring, imports and `async def name(w, inputs)` in the module. |
| `undefined_name` | Use the input, `config`, `trigger` or a name assigned above. |
| `branch_name` | The name is assigned on one side of a branch or in an `except` handler only. Assign it on both sides (`else:` included), or before the branch, to use it after. |
| `invalid_get` | Use `x.get("key", default)` with a literal key and a literal default. |
| `duplicate_step` | Give every step in a scope its own ID. A `w.effect` that names its operation also uses the ID with `_intent` after it. |
| `shared_key` | Give the `w.effect` an `operation_key` that names this one action, such as a word for the action and the alert's ID, put together in an activity. Without one, it acts once per run, and the run could use that key twice; see [Business keys and receipts](actions.md#business-keys-and-receipts). |
| `separate_intent` | Write the action in `w.effect` itself. A plan of `w.intent` is for an action that a person approves, or that something else uses; see [Change something outside](#change-something-outside). |
| `reserved_name` | `input`, `config` and `trigger` are taken. Pick another step ID or name. |
| `timeout_required`, `invalid_timeout` | Add `timeout_s=<seconds>` to the step, as a literal integer. |
| `invalid_collect` | Pass `max_items` (1 to 256) and `timeout_s`. `max_items`, `max_bytes` and `release` are literals. |
| `invalid_table_key`, `invalid_table_op` | Write each key or operation as a dict literal with a literal table alias. |
| `flow_rebinding` | The flow's input parameter cannot be assigned again. Use another name. |
| `branch_rebinding_unsupported` | An `except` handler cannot change a value for the steps after it. Use a new name inside it, or choose the value in an activity. |
| `unreachable` | The statement comes after a `return` or a `raise`, or after an `if` whose sides all return. Remove it or move it before. |
| `missing_return` | End the flow with `return <value>`. |
| `invalid_retry` | Use `retry={"max_attempts": N, "backoff_s": B, "on": [...]}`, with `max_attempts` 1 to 4 and `backoff_s` 1 to 60. Reads take no `on`, and a poll takes no `retry`. |
| `invalid_every` | Write `every_s` of `w.poll` as an integer from 5 to 86,400. |
| `invalid_group` | `fn=` names another `async def` in the module. |
| `invalid_try` | Put one awaited step in the `try`. Give it a name there and return it after the `try`: `return await` inside a `try` is refused. `except Failed` fits only [some steps](failures.md#rules), and `else` and `finally` are refused. |
| `reused_key` | Give another action in a `Failed` handler its own `operation_key`, or send the same plan of `w.intent` again. |
| `activity_abi` | Use `def activity(ctx, inputs)` with no defaults or decorators. |
| `unknown_activity`, `undeclared_read`, `undeclared_child`, `undeclared_table` | Declare the alias in `workflow.toml`. An activity also lists its `reads`. |
| `undeclared_ask` | Declare the question under `[asks.ALIAS]`, and ask it with `w.ask`, not `w.read`. |
| `invalid_ask` | Pass `data` as an object, and `timeout_s` from 1 to 60. |
| `invalid_reason` | Write the `reason` of an approval as text in the code. Each `{place}` has a fact, and each fact a place. |
| `read_key_required` | Pass `key=` to `ctx.read`. |
| `table_write_denied` | Declare the table as `"write"`. |
| `invalid_project` | Fix `workflow.toml`. |
| `unexpected_file` | The file is not part of the package. Add it to `include` only if the flow or an activity uses it. Otherwise keep it where it is. |
| `invalid_package` | A declaration does not match its use, for example a `timeout_s` over the activity's `timeout_seconds`, or a schema is not closed. The message names the file and the field. |
| `package_refused` | A Python package can't work in a step. The message names the package and what is wrong; see [When a build refuses a package](packages.md#when-a-build-refuses-a-package). |
| `invalid_plan` | A reviewed effect has no `approval=`, a `map` has a fixed list of more than 256 items, or a value is out of its limits. |
| `invalid_pylock`, `invalid_wheel` | If `pylock.toml` is damaged, for example after a merge conflict, first restore a good version from Git. Then run `limacharlie workflow deps add` without a name, with `--find-links` for a [private wheel](projects.md#shared-code-in-a-private-wheel). It locks the packages of `pyproject.toml` again. If the message names two modules, rename yours. If you write `pylock.toml` yourself, correct it there and run `limacharlie workflow lock`. |
| `older_generation` | A warning beside other errors: the project is [locked for an older toolchain](projects.md#update-a-project). If the step uses something newer, run `limacharlie workflow lock --upgrade`. |
| `plan_limit` | Keep the plan within 512 steps and 8 nested scopes. |
| `suite_version`, `invalid_suite` | Suites are version 3. The message names the case and the step. |
| `not_decided_locally` | The case calls a child workflow. [Fake the call](testing.md#child-workflows), or let the regional build run it. |
