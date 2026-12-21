---
description: The Python subset a flow supports, every step type with its arguments, key batches, tables, flags and retries.
---

# Write a workflow

A project has two kinds of code. `flow.py` holds the orchestration: the
compiler parses it, never imports it, and lowers it to a durable plan of
named steps. Activities hold ordinary Python and run in an isolated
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
- A function can also start with a docstring.
- Statements: `x = await w.<op>("step_id", ...)`, `await w.<op>(...)`,
  `x = <expression>`, `if w.branch("step_id", <condition>): ... else: ...`
  and `return <expression>`.
- Expressions: literals, names, `a["key"]`, `a.key` or `a.get("key", default)`
  with literal keys, dicts with literal string keys, lists, one comparison
  (`==`, `!=`, `<`, `<=`, `>`, `>=`), `not`, and `and` or `or` of two operands.
- Every step ID is a literal string, unique in its scope. Aliases,
  operations and table names are literals too.
- No loops, no arithmetic and no function calls other than `w.<op>` and
  `.get`. Iterate with `w.map` and compute in an activity. Do not rebind a name inside a
  branch that was bound before it, and return after the `if`, not inside it.
- Await every operation except `w.value`, `w.intent` and `w.on_cancel`.

`a["key"]` and `a.key` fail the run when the key is absent. Use
`a.get("key", default)` for a key that can be missing. The default is a
literal, or a list or dict of literals, and is `None` when you leave it out.
It works on any object the flow reads: inputs, `config`, `trigger`, flags and
step results.

Three names are always in scope: the input parameter, `config` (the
release's frozen profile configuration) and `trigger`. `trigger["kind"]`
is `manual`, `dr`, `webhook`, `schedule`, `key` (a successor started by
leftover keyed events) or `subflow`. `key`, `source_oid` and `rule` are
absent when they do not apply, so read them with a default:
`trigger.get("key", "") != ""` is true only in a keyed run. `source_oid` is
the organization the event came from, stamped by the platform, so a flow in a
[home organization](multi-org.md#send-detections-to-a-home-organization)
knows which tenant it is handling.

## Step types

| Need | Step |
| --- | --- |
| Name a value, choose a branch | `w.value("id", expr)`, `w.branch("id", condition)` |
| Run Python | `await w.activity("id", "alias", inputs, timeout_s=..., retry={...})` |
| Read platform or provider data | `await w.read("id", "alias", args={...}, timeout_s=..., retry={...})` |
| Change something outside | `w.intent(...)`, then `await w.effect(...)`; `await w.approval(...)` first when the operation needs one |
| Wait | `await w.signal("id", "name", timeout_s=...)`, `await w.sleep_until("id", epoch_ms, timeout_s=...)` |
| Drain the key queue | `await w.collect("id", max_items=..., timeout_s=...)` |
| Read live flags | `await w.flags("id", table="alias")` |
| Read or write table records | `await w.table_get(...)`, `await w.table_read(...)`, `await w.table_write(...)` |
| Fan out | `await w.map(...)`, `await w.spawn(...)` with `await w.join(...)`, `await w.group(...)` |
| Call another workflow | `await w.subflow("id", "child_alias", inputs=..., timeout_s=...)` |
| Compensation | `w.on_cancel("id", intent)`, `await w.restore("id", intent, timeout_s=...)` |

`timeout_s` is a literal number of seconds, 1 to 2,592,000 (30 days). Reads,
effects, flags and table steps default to 10 seconds, and an activity
defaults to its `timeout_seconds`. Every other step that waits needs one. The
run's own deadline still applies, 24 hours unless the policy sets
[`limits.run_seconds`](governance.md#run-limits). The step ID is what you see in run
history, the canvas, `run io`, test failures and suite assertions, so keep
it stable when you edit the flow.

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
`def activity(ctx, inputs)` and returns JSON. `ctx.read(alias, args, key=...)`
reads a declared projection through the broker, and
`ctx.log(level, message, fields)` writes a log line that is kept only when
the policy captures `activity.log`. The third argument is a dict literal
whose keys become the inputs, or a value whose fields match the input schema,
such as the `item` of a map.

A field that a whole value lacks stays absent in `inputs` when the schema
does not require it. It is not `None`, so read it with `inputs.get("name")`.
When the schema requires it, the step fails and `detail` names the field, for
example ``Step `each/check`: `/host` of `input` is missing.`` You find `detail` in
`workflow run events`, `workflow run jobs` and, in a test, `run.detail`. It
never shows a value.

`key` names a read within the step, so a retry of the step reuses the result
it already has. A step can use up to 8 keys. A failed `ctx.read` ends the
attempt, and the activity cannot catch it.

## Retry

A `w.activity` or `w.read` step takes `retry={"max_attempts": N, "backoff_s": B, "on": [...]}`.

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
| The code raised | `failed`, `user_error` | `exception` |
| The sandbox was lost while the code ran | `failed`, `lease_expired` | `lost` |
| Three sandboxes in a row failed to start | `failed`, `infrastructure` | `lost` |
| The code ran past its timeout | `failed`, `timeout` | never |
| The run reached its deadline first | `timed_out`, `deadline` | never |

## Change something outside

```python
off = w.intent("turn_off", "adapter.disable@1", connection="lc",
               target=event["adapter"], args={"name": event["adapter"]},
               operation_key=event["detect_id"])
done = await w.effect("do_turn_off", off, timeout_s=10)
```

`w.intent` describes one change and sends nothing. `w.effect` sends it.
`operation_key` identifies the business event, so a repeated run does not
write twice; see [Business keys and receipts](actions.md#business-keys-and-receipts).

A reviewed operation needs an approval, which waits for a person and is
passed to the effect:

```python
ok = await w.approval("ask", change, timeout_s=3600)
done = await w.effect("apply", change, approval=ok, timeout_s=10)
```

The [operation catalog](connectors.md) lists which operations need one. A
denied approval ends the run as `blocked`, and a late one as `timed_out`.
Declare the operation, the connection and the approval's step ID in
[`workflow.toml`](projects.md#connections-reads-and-effects).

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
- `release=True` (the default) ends the run's ownership of the key when the
  step completes. Later events start a successor, and events already queued
  start one at once. `release=False` keeps the key for another `collect`.
  Ownership always ends when the run ends.
- In a run started without a key, `collect` returns `[]` and records the
  reason `unkeyed`. After a `collect` that released the key, a later one
  returns `[]` with the reason `released`.
- Queued inputs are not kept for replay, so a capture of a run that collected
  events is incomplete.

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
  `(table, key)` once. It is all or nothing. A failed precondition writes
  nothing and returns `{"ok": false, "conflicts": [{table, key, reason}]}`
  with the reason `etag_mismatch`, `exists`, `absent` or `table_full`.
  Branch on `res["ok"]`. A type error fails the step with `table_invalid`.
- The write commits in the same transaction as the step, so table state and
  run progress move together, exactly once.
- A per-operation `ttl_seconds` (at least 60) can only shorten the table's TTL.
- One key serializes its writers. Keep a key under about 10 writes per
  second, or shard a counter across several keys.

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

`map` freezes an array and runs the function once per item, keyed by
`key_pointer`. `mode` is `all`, `settled` or `quorum` (with `quorum=N`).
A `spawn` handle must reach a `join`; `group` is a spawn and join in one
step. The run shares its parallel-job budget across nested scopes and
children. Decide what partial completion, timeout and cancellation mean for
the business decision. A child with an unresolved write is not undone
because its parent stopped waiting.

## Subflow

```python
info = await w.subflow("enrich", "enrichment", inputs={"host": event["host"]}, timeout_s=600)
```

`w.subflow` calls a child workflow and returns its output. The step fails
when the child fails, times out, is cancelled or completes only in part. A
child that ends `blocked` or `needs_resolution` ends the parent the same way.
When the step's `timeout_s` passes first, the parent ends `timed_out`.

To set one up:

1. In the child's `workflow.toml`, include `subflow` in `triggers`, and set
   `allow_subflow: true` in its policy.
2. Publish the child to every organization that gets the parent, and activate
   it there. `workflow publish` prints its `artifact_sha256`. This is not the
   `package_sha256` that the records use.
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
parent's policy again. When the parent is cancelled or reaches its deadline,
the child stops too. Children can nest 4 levels deep.

Every child run is a run of its own: it counts toward the child's
`max_starts_per_hour` and the monthly run limits. A `map` over 200 items that
calls a child starts 200 more runs.

## Compile diagnostics

Every error names the place and says what to write instead. The most common
codes:

| Code | Fix |
| --- | --- |
| `await_required`, `await_forbidden` | Await every operation except `value`, `intent` and `on_cancel`. |
| `literal_required` | Step IDs, aliases, operations and table names are literal strings. |
| `unsupported_syntax`, `lowering_failed` | Use the named Flow operations. Move logic into an activity. |
| `unknown_operation`, `invalid_arguments` | Check the call against this page. |
| `invalid_module` | Keep only a docstring, imports and `async def name(w, inputs)` in the module. |
| `undefined_name` | Use the input, `config`, `trigger` or a name assigned above. |
| `branch_name` | A name assigned inside a branch cannot be used after it. Choose the value in an activity. |
| `invalid_get` | Use `x.get("key", default)` with a literal key and a literal default. |
| `duplicate_step` | Give every step in a scope its own ID. |
| `reserved_name` | `input`, `config` and `trigger` are taken. Pick another step ID or name. |
| `timeout_required`, `invalid_timeout` | Add `timeout_s=<seconds>` to the step, as a literal integer. |
| `invalid_collect` | Pass `max_items` (1 to 256) and `timeout_s`. `max_items`, `max_bytes` and `release` are literals. |
| `invalid_table_key`, `invalid_table_op` | Write each key or operation as a dict literal with a literal table alias. |
| `flow_rebinding`, `branch_rebinding_unsupported` | Bind a new name. |
| `branch_return_unsupported`, `return_after_branch_required`, `unreachable`, `missing_return` | Return once, after the `if`. |
| `invalid_retry` | Use `retry={"max_attempts": N, "backoff_s": B, "on": [...]}`. Reads take no `on`. |
| `invalid_group` | `fn=` names another `async def` in the module. |
| `activity_abi` | Use `def activity(ctx, inputs)` with no defaults or decorators. |
| `unknown_activity`, `undeclared_read`, `undeclared_child`, `undeclared_table` | Declare the alias in `workflow.toml`. An activity also lists its `reads`. |
| `read_key_required` | Pass `key=` to `ctx.read`. |
| `table_write_denied` | Declare the table as `"write"`. |
| `invalid_project` | Fix `workflow.toml`. |
| `unexpected_file` | The file is not part of the package. Add it to `include` only if the flow or an activity uses it. Otherwise keep it where it is. |
| `invalid_package` | A declaration does not match its use, or a schema is not closed. The message names the file and the field. |
| `invalid_plan` | A reviewed effect has no `approval=`, or a value is out of its limits. |
| `invalid_pylock`, `invalid_wheel` | Run `limacharlie workflow lock` again. |
| `plan_limit` | Keep the plan within 512 steps and 8 nested scopes. |
| `suite_version`, `invalid_suite` | Suites are version 3. The message names the case and the step. |
| `not_decided_locally` | The case calls a child workflow. [Fake the call](testing.md#child-workflows), or let the regional build run it. |
