---
description: Test flows locally with pytest and in-memory fakes, keep a JSON suite as the regional build gate, and replay recorded runs.
---

# Tests and local runs

pytest is the dev loop. The JSON suite is the build gate: the region runs it
once for each package and refuses to activate a package whose suite failed.
`run.to_case` moves a pytest scenario into the suite.

Neither kind of test grants permission to change a live system, and neither
reaches the network.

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

- The flow runs in the installed `workflow-tool` simulator, the same one the
  regional build uses, so local and hosted behavior cannot drift.
- The clock is virtual. Delays, timers, `collect` waits and table TTLs take
  no real time.
- Activities run in your own Python interpreter, so coverage, fixtures and
  `monkeypatch` work. Run tests only on code you trust: the plugin imports
  your activity modules. A Python version other than the runtime's 3.13 is
  allowed locally.
- Reads, effects, approvals, signals, child workflows, keyed events and
  tables come from in-memory fakes. An unfaked read, effect or child fails
  the test with its step ID. A signal with no fake times out, which is how
  you test that branch.

It needs the toolchain from [Install the toolchain](projects.md#install-the-toolchain)
and `pytest`.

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
| `Project.run(workflow=None, *, inputs, trigger=None, config=None, fakes=None, seed=1)` | One offline run. See `trigger` below. |
| `Fakes(clock_ms=...)` | Holds `reads`, `effects`, `approvals`, `activities`, `children`, `signals`, `events`, `tables` and `table_faults` |
| `fakes.reads["alias"] = fn_or_value` | Answer a read. A function receives the arguments. |
| `fakes.effects["cases.create@1"] = value` | Answer an effect by operation |
| `fakes.approvals["step_id"] = value` | Answer an approval by step ID |
| `fakes.activities["alias"] = fn_or_value` | Replace an activity instead of running its code |
| `fakes.children["alias"] = fn_or_value` | Answer a [child workflow](#child-workflows). A function receives the child's inputs. |
| `fakes.events.at(offset_ms, value, flush=False)` | Queue a keyed event at a virtual time |
| `fakes.signals[name] = value`, `fakes.signals.at(offset_ms, name, value)` | Answer `w.signal` |
| `fakes.tables.define(alias, definition)`, `fakes.tables[alias][key] = value` | Define, seed and read tables |
| `Fault(status, code)` | Raise from a fake to fail that step, for example `Fault("failed", "not_sent")` |
| `fakes.table_faults["step_id"] = Fault(...)` | Fail a table step |
| `run.state`, `run.output`, `run.step(id)`, `run.intents`, `run.effects`, `run.logs` | Assertions |
| `run.detail` | Which value was missing or did not fit its schema, when that ended the run |
| `run.to_case(ref)`, `write_case(path, run, ref)` | Turn the run into a JSON suite case |

`trigger` takes `kind`, `key`, `source_oid` and, for `kind: "dr"`, `rule`:
the flow sees these in `trigger`. It also takes `delay_seconds` or
`start_at_ms` (at most 7 days ahead) or `flush`, which say how long the
start is held.

A read or effect fake returns the operation's **full** result, not only the
fields in the `projection`. To see the shape of one, run
`limacharlie workflow schema SensorOutput | jq '."$defs".SensorOutput'`. A fake that returns something that is not JSON, or an
activity output that does not fit its schema, fails the test.

The table fake applies the same TTL, preconditions, `merge`, `incr` and
`max_records` rules as the platform; both are held to one shared set of
conformance vectors. A raising activity fails its step, and `repr(run)`
shows the traceback.

To fail a step, give it a fake that raises a `Fault`. Only
`fakes.table_faults` takes the `Fault` itself:

```python
from limacharlie.workflow.testing import Fault


def not_sent(intent):
    raise Fault("failed", "not_sent")


fakes.effects["cases.create@1"] = not_sent
fakes.table_faults["save"] = Fault("failed", "table_invalid")
```

What a `Fault` can say for each step. The first code is the default:

| Step | Status and codes |
| --- | --- |
| Read, effect | `failed` (`unknown`, `not_sent`, `conflict`), `denied` (`denied`, `authorization_revoked`), `timed_out` |
| Effect only | `unknown`: the change may or may not have happened, and the run ends `needs_resolution` |
| Approval | `denied`, `timed_out` |
| Activity | `failed` (`user_error`, `infrastructure`, `lease_expired`, `oom`, `timeout`, `import_error`, `output_too_large`) |
| Child workflow | `failed`, `timed_out`, `denied`, `unknown`, with no code |
| Table step | `failed` (`table_invalid`, `reference_invalid`), `denied` |

The plugin also adds the pytest options `--workflow-project`,
`--workflow-suite` and `--workflow-case SUITE/CASE`, and the fixtures
`workflow_project` and `workflow_fakes`. To use it from your own pytest
command, add `-p limacharlie.workflow.testing.plugin`.

`write_case` cannot save a run that replaced an activity with a value,
because the build runs the real code. A fake that only raises a `Fault` is
fine.

## Child workflows

A local test never runs a child workflow. In pytest, fake it by alias:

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
| `timed_out` | The step's own `timeout_s` passed before the child ended. The step and the run end `timed_out`. |
| `denied` | The step and the run end `blocked` |
| `unknown` | The run ends `needs_resolution` |

- When a case has this observation, it is used everywhere, also in the
  regional build. The build checks the inputs and the value against the
  child's schemas. Inputs that do not fit fail the run, as in production.
- When a case has none, the regional build runs the real child. A local run
  reports the case as `not decided locally`, neither passed nor failed. The
  other cases still run, and `workflow test` exits with status 4.

Fake a child to test what the parent does when it fails. Keep at least one
case that runs the real child: only that shows the two fit together.

## The JSON suite

The file named by `suite` in `workflow.toml` uses format
`limacharlie.workflow-tests`, version 3. Version 2 suites are refused with
`suite_version`. A case supplies inputs, configuration, a seed, a virtual
clock, the trigger, initial table state and the observations the flow
consumes, then asserts the result.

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

- `trigger` is `{kind, source_oid?, key?, rule?}`. `tables` seeds
  `{alias: {key: {value, expires_at_ms?}}}`.
- Observations of `kind: event` (`offset_ms`, `value`, `flush?`) feed the
  key queue. `kind: table_fault` makes a table operation fail. Reads,
  effects, approvals, signals and [child workflows](#child-workflows) are
  observations too, identified by step ID, branch or iteration path, and
  attempt.
- Every observation must be used, and they are listed in time order.
- `expect.state` is the final run state. Assertions include `output`,
  `branch`, `reason`, `step_state`, `attempts`, `intent`, `intent_count`,
  `table` (`pointer: /alias/key[/col]`, `equals`) and `collected` (the
  number of events a `collect` step returned).

Good suites cover a normal event and one that needs no action, missing and
malformed observations, both sides of each important branch, a denied or
expired approval, a lost reply on a write, and cancellation while a child
or external job is outstanding.

## The regional build gate

When you [publish](releases.md#publish-the-package), the region compiles
the package and runs the whole suite once, with fixtures only and no tenant
data. Every organization that publishes the same bytes reuses that result.
A policy that selects a package whose suite failed is refused with
`TEST_FAILED`. Infrastructure failures never count as passing.

Read a build with `limacharlie workflow builds get --build-id ID` and its
case results with `builds report`, which also needs `workflow_policy.get`. A
failed build names the phase where it stopped in the diagnostic `step_id`.

`limacharlie workflow package test` runs the suite again for one organization
with a chosen non-secret `config` and child releases. It needs
`workflow.get`, `workflow.set` and `workflow_policy.get`. It is an optional
diagnostic and is never required for activation.

## Render the plan

```bash
limacharlie workflow graph --project . --format mermaid
```

`graph` compiles the project offline and prints the plan as a Mermaid
`flowchart`, with one subgraph per scope. Paste it into a pull request so
reviewers see the control flow next to the code. `--format json` prints the
model the console canvas draws.

## Replay recorded observations

Replay runs a package against the observations captured from a real run,
without repeating any external write. Capture the fields you need first;
see [Capture evidence deliberately](data.md#capture-evidence-deliberately).

```bash
limacharlie workflow replay --package baseline.json --evidence evidence.json --candidate candidate.json
```

`--evidence` takes a file you [exported](data.md#read-export-and-delete-evidence).
Offline replay refuses mismatched artifacts. When the export is incomplete,
it names the steps whose values are missing. It does not run activities: it
lists them and points to the regional replay.

To replay in the region, open the run in the console and select **Replay**
under **Evidence**, or call `limacharlie workflow run replay --run-id ID
--idempotency-key KEY`. Enter a candidate artifact digest to compare a
change, or leave it blank to replay the original package.

| State | Result |
| --- | --- |
| `matched`, `different`, `incomplete`, `nondeterministic` | A completed comparison with that outcome |
| `failed`, `timed_out` | Execution did not produce a comparison |
| `evaluating` | Python work is still running. Read the same replay with `replays get --replay-id ID`. |

Compare the proposed changes as well as the final outputs. A candidate can
return the same summary while proposing a different destination or more
requests. Replay cannot recover observations that were never captured.

## What a passing test proves

A fixture proves behavior for the supplied observation. It does not prove a
vendor's availability or idempotency, and it does not prove that production
credentials work. Validate provider integration separately, and never
replace a timeout with a fabricated success to make a test pass.
