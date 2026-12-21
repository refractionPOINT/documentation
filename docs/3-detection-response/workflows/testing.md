---
description: Test flows locally with pytest and in-memory fakes, keep a JSON suite as the regional build gate, and replay recorded runs.
---

# Tests and local runs

pytest is the dev loop. The JSON suite is the build gate: the region runs it
once for each package and refuses to activate a package whose suite failed.
`run.to_case` moves a pytest scenario into the suite.

Neither kind of test grants permission to change a live system, and neither
reaches the network.

## Run the tests

```bash
limacharlie workflow test --project .
limacharlie workflow test --project . -- -k shadow --cov=activities
limacharlie workflow test --project . --case scoring/single-low
```

`workflow test` runs the project's pytest tests with the
`limacharlie.workflow.testing` plugin, then every case of the JSON suite.
Options after `--` go to pytest. `--case SUITE/CASE` runs one suite case,
`--no-suite` runs only pytest, and `--junit FILE` writes a report.

- The flow runs in the installed `workflow-tool` simulator, the same one the
  regional build uses, so local and hosted behavior cannot drift.
- The clock is virtual. Delays, timers, `collect` waits and table TTLs take
  no real time.
- Activities run in your own Python interpreter, so coverage, fixtures and
  `monkeypatch` work. Run tests only on code you trust: the plugin imports
  your activity modules. A Python version other than the runtime's 3.13 is
  allowed locally.
- Reads, effects, approvals, signals, keyed events and tables come from
  in-memory fakes. An unfaked read or effect fails the test with its step ID.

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
| `Project.run(workflow=None, *, inputs, trigger=None, config=None, fakes=None, seed=1)` | One offline run. `trigger` sets `kind`, `key`, `source_oid` and `delay_seconds`. |
| `Fakes(clock_ms=...)` | Holds `reads`, `effects`, `approvals`, `activities`, `signals`, `events`, `tables` and `table_faults` |
| `fakes.reads["alias"] = fn_or_value` | Answer a read. A function receives the arguments. |
| `fakes.effects["cases.create@1"] = value` | Answer an effect by operation |
| `fakes.approvals["step_id"] = value` | Answer an approval by step ID |
| `fakes.activities["alias"] = fn_or_value` | Replace an activity instead of running its code |
| `fakes.events.at(offset_ms, value, flush=False)` | Queue a keyed event at a virtual time |
| `fakes.signals[name] = value`, `fakes.signals.at(offset_ms, name, value)` | Answer `w.signal` |
| `fakes.tables.define(alias, definition)`, `fakes.tables[alias][key] = value` | Define, seed and read tables |
| `Fault(status, code)` | Raise from a fake to test a failed read or effect, for example `Fault("failed", "not_sent")` |
| `run.state`, `run.output`, `run.step(id)`, `run.intents`, `run.effects`, `run.logs` | Assertions |
| `run.to_case(ref)`, `write_case(path, run, ref)` | Turn the run into a JSON suite case |

The table fake applies the same TTL, preconditions, `merge`, `incr` and
`max_records` rules as the platform; both are held to one shared set of
conformance vectors. A raising activity fails its step, and `repr(run)`
shows the traceback.

The plugin also adds the pytest options `--workflow-project`,
`--workflow-suite` and `--workflow-case SUITE/CASE`, and the fixtures
`workflow_project` and `workflow_fakes`.

## The JSON suite

The file named by `suite` in `workflow.toml` uses format
`limacharlie.workflow-tests`, version 3. Version 2 suites are refused with
`suite_version`. A case supplies inputs, configuration, a seed, a virtual
clock, the trigger, initial table state and the observations the flow
consumes, then asserts the result.

```json
{
  "id": "coalesced",
  "inputs": {"detect_id": "d1", "host": "ws1", "priority": 1},
  "config": {},
  "seed": 7,
  "clock_ms": 1767225600000,
  "trigger": {"kind": "dr", "key": "ws1"},
  "tables": {
    "runtime_config": {"flags": {"value": {"shadow": true}}},
    "entity_scores": {"ws1": {"value": {"batches": 4}}}
  },
  "observations": [
    {"kind": "event", "offset_ms": 0, "value": {"detect_id": "d2", "host": "ws1", "priority": 1}}
  ],
  "expect": {
    "state": "completed",
    "assertions": [
      {"kind": "collected", "at": {"step_id": "batch", "path": [], "attempt": 1}, "equals": 1},
      {"kind": "table", "pointer": "/entity_scores/ws1/batches", "equals": 5}
    ]
  }
}
```

- `trigger` is `{kind, source_oid?, key?}`. `tables` seeds
  `{alias: {key: {value, expires_at_ms?}}}`.
- Observations of `kind: event` (`offset_ms`, `value`, `flush?`) feed the
  key queue. `kind: table_fault` makes a table operation fail. Reads,
  effects, approvals and signals are observations too, identified by step
  ID, branch or iteration path, and attempt.
- `expect.state` is the final run state. Assertions include `output`,
  `branch`, `reason`, `table` (`pointer: /alias/key[/col]`, `equals`) and
  `collected` (the number of events a `collect` step returned).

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
case results with `builds report`. A failed build names the phase where it
stopped in the diagnostic `step_id`.

`package test` runs the suite again for one organization with a chosen
non-secret `config` and child releases. It is an optional diagnostic and is
never required for activation.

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

Offline replay refuses mismatched artifacts and incomplete exports. To
replay in the region, open the run in the console and select **Replay**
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
