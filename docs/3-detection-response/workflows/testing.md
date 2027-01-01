---
description: Test flows locally with pytest and in-memory fakes, keep a JSON suite as the regional build gate, and replay recorded runs.
---

# Tests and local runs

pytest is the dev loop. The JSON suite is the build gate: the region runs it
once for each package and refuses to activate a package whose suite failed.
`run.to_case` moves a pytest scenario into the suite.

Neither kind of test grants permission to change a live system. Reads,
actions and HTTP steps get fakes or the suite's observations, never the real
service. The code of an activity meets the limits of the sandbox in a local
test as on the platform: it can't open a connection, look up a host name,
write a file, or start a thread or another program, and gets the same errors.
When one of them fails the step, the failure says what to use instead. To call
another service, use an [HTTP step](http.md) with a connection in the flow.
Fakes, fixtures and the test itself can do all of this.

| Test | Where it runs | What it uses |
| --- | --- | --- |
| [pytest](#write-a-pytest-test) | Your machine | Fakes you write in Python |
| [JSON suite](#the-json-suite) | Your machine, and the region at publish | Observations in the suite file |
| [Package test](#the-regional-build-gate) | The region, on request | The same suite, with your configuration |
| [Replay](#replay-recorded-observations) | Your machine or the region | The recorded data of one real run |

You cannot run a D&R rule and a workflow together over past events. The
[Replay service](../../5-integrations/services/replay.md) tests the rule and
never starts a workflow. The tests on this page test the workflow.

## Run the tests

```bash
limacharlie workflow test --project .
limacharlie workflow test --project . -- -k shadow --cov=activities
limacharlie workflow test --project . --case scoring/single-low
```

`workflow test` runs the project's pytest tests with the
`limacharlie.workflow.testing` plugin, then every case of the JSON suite.
Options after `--` go to pytest. A path after `--` runs only the tests in
it. `--case SUITE/CASE` runs one suite case, `--no-suite` runs only pytest,
and `--junit FILE` writes a report.

- The flow runs in the simulator of the toolchain, the same one the
  regional build uses. Steps end with the same states and reasons as in a live
  run, with two differences. When an activity breaks its output schema, a
  [limit of `ctx`](language.md#what-ctx-gives-an-activity) or the reserved name
  `object_id`, the pytest test itself fails. Live, the step fails with
  `user_error`. And a test does not apply an activity's timeout or memory limit,
  or the size limits of `ctx.read`. Use a `Fault` to test those outcomes.
- The tests run with the packages of `pylock.toml`, in the versions of the
  lock. You install none of them. When your Python doesn't have exactly these,
  the first test after a change of the lock installs them into a folder of
  their own under `~/.limacharlie.d/workflow-packages`. Only the tests see it,
  and the packages of `limacharlie` stay as they are. Don't install the
  workflow's packages into the Python of `limacharlie`.
- The wheels come from the folder `wheels` of the project, or from the index by
  their SHA-256, and nothing is built from source. On a Mac, or with another
  Python than 3.13, some packages need another wheel of the same version: the
  command names them in one line. It takes such a wheel only from an index that
  also has the wheel of the lock. For a package of your own that has only a
  wheel for the platform, install a wheel for your computer into your Python
  yourself.
- After a change of the lock the folder is a new one. A folder that no test
  used for 30 days is removed. `workflow test` prints the folder as
  `packages_dir`.
- `--no-install` tests with what your Python has. It stops when a package there
  has another version than the lock, and a package that is missing fails where
  it is imported.
- The test runner is the `pytest` of your Python. When the lock has `pytest`,
  `pluggy` or `iniconfig` in another version, the command stops and says what
  to install.
- When a suite case fails, the output has a line for each difference, such as
  `output /score: expected 5, got 2`. Values that look like a credential show
  as `[redacted]`.
- A test does not know the [limits in your policy](governance.md#run-limits). A
  run in a test ends after 24 hours, also when your policy sets a longer
  `run_seconds`, so let a signal or a timer fire earlier in the test.
- The clock is virtual. Delays, timers, `collect` waits and table TTLs take
  no real time. [`ctx.clock`](language.md#what-ctx-gives-an-activity) follows it.
- `seed` stands for the run. The same `seed` gives the same `ctx.random` numbers
  in every test.
- Activities run in your own Python interpreter, so coverage, fixtures and
  `monkeypatch` work. Run tests only on code you trust: the plugin imports
  your activity modules. A Python version other than the runtime's 3.13 is
  allowed locally.
- Reads, questions to an AI, effects, approvals, signals, child workflows,
  keyed events and tables come from in-memory fakes. No test asks a real
  model. An unfaked read, question, effect or child fails the test with its
  step ID.
- Operation keys and denials work as in a live run. The same key for the
  same operation through another connection name ends `operation_conflict`,
  and an action that a person denied stays denied through another connection
  name of a LimaCharlie service and in another version of the operation. Two
  connection names of an outside service stay two. A test that reused a key
  that way can fail after you update the CLI.
- `workflow test` ends with the steps of your tests whose host stays
  isolated: those that isolate a host that the run does not reconnect. A signal with no fake times out, which is how
  you test that branch.

It needs `pytest` and a machine that is [set up](projects.md#set-up).

`workflow test --package FILE` runs only the JSON suite of a built package,
without pytest. It cannot run Python steps: a case with one ends with
`isolated_runtime_unavailable`. Test Python steps with `--project`.

## Write a pytest test

```python
from limacharlie.workflow.testing import Fakes, project

wf = project(".")
DR_KEYED = {"kind": "dr", "key": "ws1", "delay_seconds": 900}


def test_low_priority_waits_for_more_then_saves():
    fakes = Fakes()
    fakes.tables.define("runtime_config", {"columns": {"shadow": "boolean"}, "ttl_seconds": 0, "max_records": 64})
    fakes.tables.define("entity_scores", {"columns": {"score": "number"}})
    fakes.events.at(60_000, {"detect_id": "d2", "priority": 2})
    run = wf.run("score", inputs={"detect_id": "d1", "priority": 1}, trigger=DR_KEYED, fakes=fakes)
    assert run.state == "completed", run
    assert run.step("batch").output == [{"detect_id": "d2", "priority": 2}]
    assert fakes.tables["entity_scores"]["ws1"] == {"score": 3}


def test_shadow_mode_scores_without_saving():
    fakes = Fakes()
    fakes.tables["runtime_config"]["flags"] = {"shadow": True}
    run = wf.run("score", inputs={"detect_id": "d1", "priority": 1}, trigger=DR_KEYED, fakes=fakes)
    assert "ws1" not in fakes.tables["entity_scores"]
```

| API | Use |
| --- | --- |
| `project(path=".", *, package=None, wheels_dir=None)` | Build once, then call `.run(...)` |
| `Project.run(workflow=None, *, inputs, trigger=None, config=None, fakes=None, seed=1, cause=None)` | One offline run. See `trigger` below. `cause={"sid": ..., "hostname": ..., "detect_id": ...}` is the event of a `dr` start: the flow does not see it, and `run.about` does. |
| `Fakes(clock_ms=...)` | Holds `reads`, `asks`, `effects`, `approvals`, `activities`, `children`, `claims`, `references`, `signals`, `events`, `tables` and `table_faults` |
| `fakes.reads["alias"] = fn_or_value` | Answer a read. A function receives the arguments. |
| `fakes.asks["alias"] = fn_or_value` | Answer a [`w.ask`](requests.md#ask-an-ai-agent). A function receives `data`. The answer must fit the question's schema. Test a wrong answer too, and a `Fault("failed", "ai_answer_invalid")`. |
| `fakes.effects["cases.create@2"] = value` | Answer an effect by operation |
| `fakes.ok("cases.create@2", case_number=7)` | Answer a write as the platform does when it worked. It returns the fakes, so calls chain. `help(Fakes.ok)` lists the fields a test can choose for each write. |
| `fakes.approvals["step_id"] = value` | Answer an approval by step ID: `True`, `False`, or `Answered(...)` to say who decided |
| `fakes.activities["alias"] = fn_or_value` | Replace an activity instead of running its code |
| `fakes.children["alias"] = fn_or_value` | Answer a [child workflow](#child-workflows). A function receives the child's inputs. |
| `fakes.claims["step_id"] = {"joined": True, "run_id": ...}` | Let another run own the key of a `w.claim`. Without a fake, this run owns it. |
| `fakes.references["step_id"] = Fault("failed", "reference_in_use")` | Fail a [`w.reference`](requests.md#answer-from-another-system) because another run holds the reference. Without a fake, it is bound. |
| `fakes.events.at(offset_ms, value, flush=False)` | Queue a keyed event at a virtual time |
| `fakes.signals[name] = value`, `fakes.signals.at(offset_ms, name, value, by=None)` | Answer `w.signal`. `by` names who answered. |
| `fakes.tables.define(alias, definition)`, `fakes.tables[alias][key] = value` | Define, seed and read tables |
| `Fault(status, code)` | Use as a fake, or raise from one, to fail that step, for example `Fault("failed", "not_sent")`. An `http_refused` also takes `response={"status": 422, "json": {...}}`, what the service answered, and an `extension_refused` `response={"message": "..."}`, the extension's words. |
| `fakes.table_faults["step_id"] = Fault(...)` | Fail a table step |
| `run.state`, `run.output`, `run.intents`, `run.effects`, `run.logs` | Assertions |
| `run.step(id)` | A step that ran: `.state`, `.output`, `.reason`, `.branch` (`"then"` or `"else"`, or `"error"` when an [`except Failed`](failures.md) handler took over), `.failure` (the reason then) and `.attempts`. Raises `KeyError` for a step that did not run. |
| `run.ran(id)` | Whether a step ran, also when it failed: `assert not run.ran("save")` |
| `run.handled(id)` | What an [`except Failed`](failures.md) handler got from that step, as a dict with `step`, `reason`, `status`, `detail` and `attempts`, or `None` when none took over. A handler that ends in `raise` took over too. |
| `path=[{"scope": "each", "key": "ws1"}]` | Add it to `run.step` or `run.ran` for one item of a `map`: the ID of the map step and the key of the item |
| `run.detail` | Which value was missing, did not fit its schema or was over a limit, when that ended the run |
| `run.subject`, `run.about` | What people read of the run: its subject, and its sensor, detection, case and event |
| `run.changes` | What the run changed outside, with the `state` of each change. `host_isolated` marks the isolation of each host that the run did not reconnect. |
| `run.step(id).approval_reason` | The text that the person reads on that approval, values in quotes, such as `Isolate "ws-14": 40 files were renamed in a minute.` |
| `run.to_case(ref)`, `write_case(path, run, ref)` | Turn the run into a JSON suite case |

`trigger` takes `kind`, `key`, `source_oid`, `rule` for `kind: "dr"`, and
`late_ms` for `kind: "dr"` or `"schedule"`: the flow sees these in `trigger`,
and `late_ms` is 0 when you leave it out. It also takes `delay_seconds` or
`start_at_ms` (at most 7 days ahead) or `flush`, which say how long the
start is held.

Without `trigger`, the run is a `manual` start. A kind that is not in
`triggers` of `workflow.toml` is refused, so a workflow without `manual`
needs a trigger such as `{"kind": "dr"}` in its tests.

A read or effect fake returns the operation's **full** result, not only the
fields in the `projection`. For a write that worked, `fakes.ok` builds that
result from the request, receipt included, so it always fits:

```python
fakes = Fakes().ok("cases.create@2", case_number=7).ok("http.send@1", json={"id": "7"})
```

**Who decided.** `Answered` from `limacharlie.workflow.testing` says who
approved, denied or answered, so the flow can read
[`approved_by`, `denied_by` and `answered_by`](requests.md):

```python
from limacharlie.workflow.testing import Answered, Fakes

fakes.approvals["ask"] = Answered(True, by=["user:ana", "user:bo"])   # all who approved, as many as the quorum
fakes.approvals["ask"] = Answered(False, by=["user:ana", "user:bo"])  # bo denied after ana approved
fakes.signals["go"] = Answered({"decision": "go"}, by="user:ana")
fakes.signals.at(5000, "go", {"decision": "go"}, by="user:ana")
```

- A name is `user:<user ID>` or `apikey:<key ID>`. An email address is
  refused. A signal takes one name.
- `True` without `Answered` is approved by `user:approver-1`, and with a
  quorum of 2 also by `user:approver-2`, and so on. `False` is denied by
  `user:approver-1`, with `approved_by` empty.
- A signal answered with a plain value has `answered_by: None`, as an answer
  through the workflow's webhook.
- `Fault("timed_out")` still means that nobody answered.
- A denial that the flow doesn't catch with `except Denied` ends the run
  without an output, as it does live, so `run.output` is `None`.

Every write has a ready answer except one with a callback: set
`fakes.effects[operation]` to what the service calls back with. To see the
shape of any result, run `limacharlie workflow schema cases.create@2`, which
needs no account. A fake that the platform could not give fails at once and
names the field, for example "`CaseCreateResult: replayed is required`". So
does a fake that is not JSON, or an activity output that does not fit its
schema.

### Run again later

One `Fakes` keeps its tables between runs. To run again an hour later, move
its clock before the next run: `fakes.clock_ms` is when the next run starts,
and `fakes.now_ms` is where the last run ended. Records whose TTL passed are
gone then. For the [quiet-hour recipe](language.md#one-case-until-an-hour-of-quiet):

```python
def fakes():
    f = Fakes().ok("cases.create@2", case_number=7).ok("cases.note@2")
    f.tables.define("open_cases", {"columns": {"case_number": "number"}, "ttl_seconds": 3600, "ttl_from": "write"})
    return f


def test_a_new_case_after_an_hour_of_quiet():
    f = fakes()
    first = wf.run(inputs=ALERT, trigger=KEYED, fakes=f)
    f.clock_ms = f.now_ms + 30 * 60_000
    again = wf.run(inputs={**ALERT, "detect_id": "d2"}, trigger=KEYED, fakes=f)
    assert again.output["case_number"] == first.output["case_number"]
    f.clock_ms = f.now_ms + 2 * 3_600_000
    later = wf.run(inputs={**ALERT, "detect_id": "d3"}, trigger=KEYED, fakes=f)
    assert later.output["new_case"] is True
```

A new `Fakes()` starts with empty tables. To give it the records of another
run, share them: `later.tables = first.tables`. Test the half-hour case too: a test
that only checks "a new case after two hours" also passes when the table is
never read.

The table fake applies the same TTL, preconditions, `merge`, `incr` and
`max_records` rules as the platform; both are held to one shared set of
conformance vectors. A raising activity fails its step, and `repr(run)`
shows the traceback.

To fail a step, give it a `Fault` as its fake, or a function that raises one.
`fakes.table_faults` takes only the `Fault` itself:

```python
from limacharlie.workflow.testing import Fault


def not_sent(intent):
    raise Fault("failed", "not_sent")


fakes.effects["cases.create@2"] = not_sent
fakes.table_faults["save"] = Fault("failed", "table_invalid")
```

What a `Fault` can say for each step. The first code is the default:

| Step | Status and codes |
| --- | --- |
| Read | `failed` (`unknown`, `not_sent`, `conflict`, `send_window_passed`, `destination_busy`, `gateway_refused`, `request_refused`), `denied` (`authorization_revoked`, `denied`), `timed_out` |
| Effect | `failed` (`not_sent`, `conflict`, `send_window_passed`, `destination_busy`, `gateway_refused`, `request_refused`, `not_applied`), `denied` (`authorization_revoked`, `denied`), `unknown`, `timed_out`. The last two mean that the change may or may not have happened: the run ends `needs_resolution` with `outcome_unknown`. |
| Approval | `denied`, `timed_out` |
| Activity | `failed` (`user_error`, `infrastructure`, `lease_expired`, `oom`, `timeout`, `import_error`, `output_too_large`, `number_too_large`, `read_limit`, `conflict`, `gateway_refused`, `request_refused`, and the `refusals` of the reads it declares) |
| Child workflow | `failed`, `timed_out`, `denied`, `unknown`, with no code |
| `w.reference` | `failed` (`reference_in_use`) |
| Table step | `failed` (`table_invalid`, `reference_invalid`), `denied` (`authorization_revoked`) |

The service refuses a read, an effect or a table step that the policy does
not allow with `authorization_revoked`, which is a failure. So
`Fault("denied")` of a read or an effect has that code, the same as
`Fault("denied", "authorization_revoked")`. In the service, the reason `denied`
means only that a person denied an approval: test it with
`fakes.approvals["step_id"] = False`.

A read or an effect also takes, with `failed`, each reason that its operation
lists under `refusals` in the [catalog](connectors.md). Use it to test what
the flow does when a destination
[refuses](actions.md#when-a-destination-refuses):

```python
def gone(intent):
    raise Fault("failed", "sensor_not_found")


fakes.effects["sensor.isolate@1"] = gone
```

In a settled `map`, the item then has
`{"state": "failed", "reason": "sensor_not_found"}`. A code that the operation
does not list fails the test, and the message lists the codes you can use.

A local test also refuses arguments that the service would refuse, whatever
the fake answers. Too many addresses for `ip.locate@1` end the step with
`too_many_addresses`. A time that `entity.resolve@2` or `entity.activity@1`
cannot answer now ends the step with `invalid_request`. The case that `run.to_case` writes then has that refusal.

In the [JSON suite](#the-json-suite), a refused read or effect has the result
`{"status": "failed", "code": "sensor_not_found"}` and no `value`. Three
refusals carry one. An effect refused with `case_merged` can name the case that
remains, `{"status": "failed", "code": "case_merged", "value": {"merged_into": 9}}`,
and a map item then carries it as `merged_into`. In pytest, use
`Fault("failed", "case_merged", merged_into=9)`. `http_refused` has
[the service's answer](http.md#tests), and `extension_refused` has
[the extension's words](extensions.md#tests), `{"message": "..."}`.

A read whose last try got an error answer is
`{"status": "failed", "code": "unknown", "value": {"status": 500}}`, for
`http.get@1` only. The value holds the status and nothing else.

The plugin also adds the pytest options `--workflow-project`,
`--workflow-suite` and `--workflow-case SUITE/CASE`, and the fixtures
`workflow_project` and `workflow_fakes`. `pytest` that you start yourself,
or that an editor starts, doesn't see the folder of the locked packages. Give
it the plugin and the `packages_dir` that `workflow test` printed last:

```bash
pytest -p limacharlie.workflow.testing.plugin --workflow-packages PACKAGES_DIR
```

Give an editor the same folder as one more place to search for modules, in VS
Code with `python.analysis.extraPaths`. Run `workflow test` again after a
change of the lock, and use the new `packages_dir`.

`write_case` cannot save a run that replaced an activity with a value,
because the build runs the real code. A fake that only raises a `Fault` is
fine.

When your tests change the JSON suite with `write_case`, `workflow test` runs
once more and reports that second run. One `workflow test`, for example after
`workflow lock --upgrade`, brings such a suite up to date. When the suite is
out of date, `workflow validate` and `workflow build` say to run
`workflow test`.

## Child workflows

A local test runs a child workflow when you give it the child's project:
`limacharlie workflow test --child ../enrichment` (repeat it for more
children), `project(".", children=["../enrichment"])` in pytest, or
`--workflow-child ../enrichment` in plain pytest. The child must build the
package that the parent's lock pins, and it runs with the same fakes. To test
what the parent does with each answer, fake the child by alias instead:

```python
fakes.children["enrichment"] = {"owner": "finance"}
```

In a JSON suite case, answer the call with an observation:

```json
{
  "kind": "subflow",
  "at": {"step_id": "enrich", "path": [], "attempt": 1},
  "offset_ms": 2000,
  "op": "enrichment",
  "request": {"host": "ws1"},
  "result": {"status": "ok", "value": {"owner": "finance"}}
}
```

Leave `request` out to accept any inputs. `result` can also be one of these,
and a `Fault` in pytest does the same:

| `status` | What the parent does |
| --- | --- |
| `failed` | The step fails, with the reason `child_outcome`. This stands for any child that failed, timed out, was cancelled or completed in part. |
| `timed_out` | The child ran out of time: the step's `timeout_s`, or the child's own `run_seconds`. The step and the run end `timed_out`, with the reason `child_timeout`. |
| `denied` | A person denied something in the child. The step and the run end `blocked` with the reason `denied`, as in the service, which is [no failure](operations.md#a-run-that-a-person-denied). |
| `unknown` | The child [needs a resolution](operations.md#when-a-child-run-needs-a-resolution). The test ends with the run in `needs_resolution`, with the reason `child_needs_resolution`. |

- When a case has this observation, it is used everywhere, also in the
  regional build. The build checks the inputs and the value against the
  child's schemas. Inputs that do not fit fail the run, as in production.
- When a case has none, the regional build runs the real child. A local run
  runs it too when `--child` gives its project. Without that, it reports the
  case as `not decided locally`, neither passed nor failed. The other cases
  still run, and `workflow test` exits with status 4.

Fake a child to test what the parent does when it fails. Keep at least one
case that runs the real child: only that shows the two fit together.

## The JSON suite

The file named by `suite` in `workflow.toml` uses format
`limacharlie.workflow-tests`, version 3. Version 2 suites are refused with
`suite_version`. A case supplies inputs, configuration, a seed, a virtual
clock, the trigger, initial table state and the observations the flow
consumes, then asserts the result.

`workflow lock` takes a suite with no case yet: the first run of a test
writes one. A build and a publication need at least one case. Start from
the case that `workflow init` writes, or write one with `write_case` once a
pytest test passes.

```json
{
  "id": "coalesced",
  "name": "A second detection joins the batch",
  "inputs": {"detect_id": "d1", "priority": 1},
  "config": {},
  "seed": 7,
  "clock_ms": 1767225600000,
  "trigger": {"kind": "dr", "key": "ws1"},
  "tables": {
    "runtime_config": {"flags": {"value": {"shadow": false}}},
    "entity_scores": {"ws1": {"value": {"score": 9}}}
  },
  "observations": [
    {"kind": "event", "offset_ms": 0, "value": {"detect_id": "d2", "priority": 2}}
  ],
  "expect": {
    "state": "completed",
    "assertions": [
      {"kind": "collected", "at": {"step_id": "batch", "path": [], "attempt": 1}, "equals": 1},
      {"kind": "table", "pointer": "/entity_scores/ws1/score", "equals": 3}
    ]
  }
}
```

- `trigger` is `{kind, source_oid?, key?, rule?, late_ms?}`. `rule` goes
  only with `kind: dr`, and `late_ms` only with `kind: dr` or `schedule`. `tables` seeds
  `{alias: {key: {value, expires_at_ms?}}}`.
- `run` is `{run_id, org}`, the values that `w.run_id` and `w.org` read. Without
  it, the case gets the `run_id` that is the lowercase hex SHA-256 of
  `<suite id>/<case id>`, and the `org` `00000000-0000-0000-0000-000000000000`.
- Observations of `kind: event` (`offset_ms`, `value`, `flush?`) feed the
  key queue. `kind: table_fault` makes a table operation fail. Reads,
  effects, approvals, signals and [child workflows](#child-workflows) are
  observations too, identified by step ID, branch or iteration path, and
  attempt. A `w.ask` is a `read` with `op` `ai.ask@1`, `request`
  `{"data": {...}}` and the answer as the `value` in `result`. An approval
  has `op` and `request` as its effect, and
  `"result": {"status": "ok", "value": true, "by": ["user:<user ID>"]}`, or
  `false` for a denial. `by` names everyone who voted, in the order of their
  votes, as many as the step's quorum, each once, as `user:<user ID>` or
  `apikey:<key ID>`. For a
  denial, the last one in `by` denied it.
- `kind: table_change` stands for a change that something else makes to a
  table record while the run goes on: `offset_ms`, `op` (the table's alias),
  `key`, and `value` `{value, expires_at_ms?}` to write the record. Leave out
  `value` to delete it. A table step that runs at or after `offset_ms` sees
  the change, and so do the case's `table` assertions. A change after the run
  ended, or to a table the workflow does not declare, fails the case.
- Every observation must be used, and they are listed in time order.
- An observation of a read, an effect, an approval, a signal or a child needs
  `op`: the operation, the name of the signal or the alias of the child. A
  signal also needs `key`, with the same name. A `ctx.read` needs the `key` of
  the call. A read, an effect and an approval need the exact `request`.
- A signal has no `request`, and its answer is in `result`, as for a read.
  `result.by` is a list with one name, who sent it; leave it out for an
  answer that came through the webhook. When nobody answers, `result` is
  `{"status": "timed_out", "code": "deadline"}`. This is the form for a
  signal:

    ```json
    {"kind": "signal", "at": {"step_id": "wait_human", "path": [], "attempt": 1},
     "offset_ms": 0, "op": "answer", "key": "answer",
     "result": {"status": "ok", "value": {"reason": "Known host"}, "by": ["user:<user ID>"]}}
    ```

- When an observation of any kind has a wrong or missing field,
  `workflow validate --strict` and `workflow test` refuse the case with
  `invalid_suite`. The message names each wrong field, such as "has no `at`"
  or "it belongs in `result.value`", and the hint shows the correct form.
- Every effect also needs an `intent` assertion with the whole request.
- `run.to_case` writes the observations and the `intent` assertions for you.
- An activity runs its real code. When it raises, its step fails with
  `user_error`, and the case needs no observation for it.
- An approval observation at or after the end of its step is no answer: the
  step ends `timed_out`, and a denial then refuses nothing later in the run.
- A `collect` observation with events refuses the case when the run has no
  key or has released it. Such a run gets an empty list at once.
- An `effect` observation with `result.status: "ok"` and
  `result.by_person: true` stands for an answer that a person
  [entered](operations.md#settle-it-as-applied-or-not-applied). Its value may
  hold only some fields. The suite is refused when it lacks a
  [required](operations.md#settle-it-as-applied-or-not-applied) one. Without
  one of `some_paths`, the case goes on, and a step that reads it fails.
- `expect.state` is the final run state. Assertions include `output`,
  `branch`, `reason`, `step_state`, `attempts`, `intent`, `intent_count`,
  `table` (`pointer: /alias/key[/col]`, `equals`), `collected` (the
  number of events a `collect` step returned), `handled` (the reason of
  the failure that an [`except Failed`](failures.md) handler took over at
  that step, or `null` when none did), `subject` (`equals` the run's subject
  when `[about]` gives one) and `approval_reason` (`at` the approval step,
  `equals` the text that the person reads).

Good suites cover a normal event and one that needs no action, missing and
malformed observations, both sides of each important branch, a denied or
expired approval, a lost reply on a write, each `Failed` handler, and
cancellation while a child or external job is outstanding. `workflow test`
names the `Failed` handlers that no case ran, as a note that fails nothing.

### Tests of a poll

For a [`w.poll`](language.md#ask-until-it-is-ready), `at.attempt` of a read
observation is the check that got that answer. This observation says that the
third check, a minute after the first, found the verdict:

```json
{"kind": "read", "op": "http.get@1", "offset_ms": 60000,
 "at": {"step_id": "wait_for_verdict", "path": [], "attempt": 3},
 "request": {"path": "/v1/jobs/{id}", "params": {"id": "j-7"}},
 "result": {"status": "ok", "value": {"status": 200, "json": {"state": "done", "verdict": "malicious"}}}}
```

- Checks before it that have no observation of their own were not ready.
- An answer that does not meet the condition is a check that was not ready.
  `failed` with `unknown` or `not_sent` is a check that was lost.
- When no observation is left, the poll is never ready and ends `timed_out`
  with `not_ready`. In the example, a `reason` assertion at attempt 60 checks
  that.
- A poll without any observation is refused, as every read is.
- Evidence keeps the last check only, and a replay does not wait. A version
  whose condition the recorded answer does not meet replays as `incomplete`:
  what the service said later is not known.

## The regional build gate

When you [publish](releases.md#publish-the-package), the region compiles
the package and runs the whole suite once, with fixtures only and no tenant
data. Every organization that publishes the same bytes reuses that result.
A policy that selects a package whose suite failed is refused with
`TEST_FAILED`. Infrastructure failures never count as passing.

A build starts at most 64 activities across its whole suite. A test build
runs the suite twice, without and with its config, and counts both. A suite
that needs more fails the build with `budget_exceeded`, and the diagnostic
names the case and the limit: test the extra cases with pytest instead.
`workflow test` counts too. Past the limit it fails with "The suite starts 73
activities, and a build may start 64.", and past half of it a warning says
that a test build may not hold it. A replay starts at most as many.

The answers of the steps of one case, with the requests and receipts of its
actions, hold at most 32 MiB together. A case above that fails the suite with
`budget_exceeded` and names the step. A replay of a run above it ends
`incomplete`, with `{at, kind: step, field, reason: too_large}` in `missing`,
or `different` when the candidate differed before that step.

Read a build with `limacharlie workflow builds get --build-id ID` and its
case results with `builds report`, which also needs `workflow_policy.get`. A
failed build names the phase where it stopped in the diagnostic `step_id`. When
the source does not compile, each mistake has its `code`, a `message`, a `hint`
and its place in the file or the suite; see
[Compile diagnostics](language.md#compile-diagnostics).

`limacharlie workflow package test` runs the suite again for one organization
with a chosen non-secret `config` and child releases. It needs
`workflow.get`, `workflow.set` and `workflow_policy.get`. It is an optional
diagnostic and is never required for activation. The policy of each child, at
any level, must allow the test and later its report. While one refuses the
report, or gives no answer, `builds get` says that a case failed but not which
one, because the case can name a step of a child.

## Render the plan

```bash
limacharlie workflow graph --project . --format mermaid
```

`graph` compiles the project offline and prints the plan as a Mermaid
`flowchart`, with one subgraph per scope and an edge from each step to the
next. Paste it into a pull request so
reviewers see the control flow next to the code. `--format json` prints the
model the console canvas draws.

## Replay recorded observations

Replay runs a package against the observations captured from a real run,
without repeating any external write. It uses the time and the random numbers
that the run recorded.

Only a recorded run can be replayed:

- Its policy had [`capture`](data.md#capture-evidence-deliberately) when the run
  started. Turning `capture` on later does not help an earlier run.
- The policy is enabled, and its `capture` still has all the fields that the run
  recorded. Fields added since do not matter: a run recorded before them can
  still be replayed, against its own release and the new one.
- The policy still grants what the run used. Its connections, tables and child
  releases were not disabled, recreated or changed, and no
  [revocation](governance.md#revocation) covers the run.
- The recording has not expired (`capture.retention_seconds`, the shorter of the
  old and the current value).

Without a recording, `run replay` answers `not_found`. It answers `denied` when
the run has not ended, the recording has expired, or the policy no longer allows
the replay. The reason says which: `POLICY_CHANGED` when the live policy no
longer captures or grants what the run used, `NOT_ACTIVE` when the workflow has
no live release, and `STATE_CHANGED` when another release was selected after
you created the replay: create a new one. The CLI prints a `hint` with what to
check.

```bash
limacharlie workflow replay --package baseline.json --evidence evidence.json --candidate candidate.json
```

`--evidence` takes a file you [exported](data.md#read-export-and-delete-evidence).
Offline replay refuses mismatched artifacts. When the export is incomplete,
it names the steps whose values are missing, and the steps whose recorded
answer the replay never used (`not_used`). A replay does not wait, but its
clock is the recorded run's: a step's timeout starts when the recorded step
began, so a recorded answer is never lost to a timeout, unless the candidate
gives that step less time than the answer took. It does not run activities: it
lists them and points to the regional replay.

To replay in the region, open the run in the console and select **Replay**
under **Evidence and replay**, or call
`limacharlie workflow run replay --run-id ID --idempotency-key KEY`. This replays the original package.

To compare a change, activate it first. Then select **Compare with current
release** before **Replay**, or add `--candidate-sha256` with the
`artifact_sha256` of the live release. Any other digest is refused.

| State | Result |
| --- | --- |
| `matched`, `different`, `incomplete`, `nondeterministic` | A completed comparison with that outcome |
| `failed`, `timed_out` | Execution did not produce a comparison. A `timed_out` replay with the reason `no_sandbox` found no free sandbox in time: replay it again with a new idempotency key. |
| `evaluating` | Python work is still running. Read the same replay with `replays get --replay-id ID`. |

A comparison with another version is `matched` when the candidate does what
the run did, and `different` when a step ends differently or the candidate
leaves out steps the run took. Then `first_divergence` is the step where the two
part, and `divergence` says how each side ended it: `recorded` and
`candidate`, each with its `state` and, when there is one, its `reason`, its
`branch` (`next`, `then`, `else`, `denied`, `timed_out` or `error`) and its `output`. A side that never
reached that step is absent. When a service or an extension refused the step,
the side has `response`, what it said, under the same rules as `output`, and
no `output`.

`output` holds only the members of the step's value that the run's capture
selected and that the current policy still allows. Members with a name such as
`token` or `password` are never shown. `output_omitted` says why something is
left out: `not_selected`, also next to the part that is shown, or `too_large`
when the selection is over 4,096 bytes. To see more of a step's value, declare
its members in `capture_fields` as `<step>.<member>`, select them in the
policy's [`capture.fields`](data.md#capture-evidence-deliberately), and replay
a run that started on that release. Older runs did not record those values. A
capture field names one value: an input or config field that is a list or an
object can't be captured.

When the candidate reaches a step that the recorded run never answered, such as
the other side of a branch, the replay stops there and stays `different`.
`missing` lists that step with the reason `after_divergence`: what the candidate
would do from there is not known. An `incomplete` replay also lists in `missing`
what it lacks, up to 32 entries, mostly with the same reasons as an export's
`omitted`.

When the flow reads `trigger`, the evidence keeps how the run started: its
`kind`, `key`, `source_oid`, `rule` and `late_ms`, and an export holds them
too. A key holds whatever the rule or caller put in it, such as a host or a
user name, so treat it like the rest of the evidence. A replay gives the
candidate those values. Evidence recorded without them, before the evidence
kept them or from a version that did not read `trigger`, replays a version
that reads it as `incomplete`, and `missing` has `{"kind": "run", "field":
"trigger", "reason": "not_recorded"}`.

An approval with a `reason` is recorded with a digest of its text, because a
person decided on that text. When the candidate asks with another reason than
the person saw, the recorded decision does not count for the new text, so the
replay stops there as `incomplete`. `missing` has the step and the field, with
the reason `reason_changed`. A replay does not compare the
[subject](projects.md#what-a-run-is-about) of a run, because the evidence
has neither the subject nor the cause of the start. Check the subject in a
test with an assertion of kind `subject`.

A child workflow step that ran out of its time is recorded as that, in the
parent's evidence. A replay ends the step the same way and at the same time,
and does not run the child. `matched` then speaks of what the parent
decided, not of the child, such as whether an action of the child was
applied. A `map`, spawned function or `join` that ran out of time is
recorded too, and its items run again in the replay. One case stays
`incomplete`: a `join` that times out while the spawned function still waits
for a signal, an approval or a read. That wait has no recorded answer, and `missing`
names it.

A run that waits for a person to settle a write in a child run keeps
recording its evidence until then, so it has no replay yet.

Compare the proposed changes as well as the final outputs. A candidate can
return the same summary while proposing a different destination or more
requests. Replay cannot recover observations that were never captured.

To find a replay again, list the ones you created:

```bash
limacharlie --oid "$OID" workflow replays list --workflow score-entity
limacharlie --oid "$OID" workflow replays list --run-id "$RUN_ID"
```

The newest comes first, with its `state`, and with the `reason` `no_sandbox`
for a replay that timed out because no sandbox was free. `replays get` has
the comparison.
A finished replay stays readable after you release a new version or change the
policy. Its `output` then leaves out what the live policy no longer selects
(`not_selected`).
The list holds only replays that the same user or API key created, until their
`expires_at_ms`, at most 24 hours later. A replay also leaves the list when
you can no longer read the evidence of its run, or when a
[revocation](governance.md#revocation) covers that run. In the console, open
**Settings** and select **Replays**.

## What a passing test proves

A fixture proves behavior for the supplied observation. It does not prove a
vendor's availability or idempotency, and it does not prove that production
credentials work. Validate provider integration separately, and never
replace a timeout with a fabricated success to make a test pass.
