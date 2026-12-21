---
description: Lay out, lock and build a Workflows project, and install the toolchain that compiles and tests it locally.
---

# Workflow projects

A workflow project is a directory you keep in Git. It holds the
orchestration (`flow.py`), ordinary Python activities, closed JSON schemas,
tests and two lock files. The exact bytes of the project, including every
locked wheel, form the package. Publishing a package makes it available to
deploy. It does not activate anything.

## Project layout

```text
score-entity/
  workflow.toml          # entry, schemas, suite, triggers, tables, activities
  flow.py                # the @workflow orchestration (compiled, never imported)
  activities/score.py    # activity code: def activity(ctx, inputs) -> value
  schemas/event.json     # closed JSON schemas for inputs, outputs and config
  schemas/result.json
  schemas/config.json
  schemas/score_in.json
  tests/workflow.json    # JSON suite, version 3: the regional build gate
  tests/test_flow.py     # pytest tests: the local dev loop
  pyproject.toml         # static dependencies
  pylock.toml            # exact wheels and their hashes
  workflow.lock          # compiler, runtime, catalog and adapter pins
```

Commit all of it, including both lock files. Keep credentials, captured run
data, generated bundles and wheel caches out of the paths that `include`
selects. Secret values belong in [Secrets](../../7-administration/config-hive/secrets.md);
the deployment records refer to them by name.

## `workflow.toml`

```toml
format = 1
name = "score-entity"
entry = "flow:score"
include = ["flow.py", "activities/*.py", "schemas/*.json"]
inputs = "schemas/event.json"
outputs = "schemas/result.json"
config = "schemas/config.json"
suite = "tests/workflow.json"
runtime = "cpython-3.13-linux-amd64"
target = "linux-amd64"
triggers = ["dr", "manual"]

[tables]
runtime_config = "read"
entity_scores = "write"

[activities.score_entity]
entry = "activities.score:activity"
inputs = "schemas/score_in.json"
outputs = "schemas/result.json"
reads = []
timeout_seconds = 30
class = "small"
```

| Field | Purpose |
| --- | --- |
| `entry` | The module and `@workflow` function that the compiler lowers |
| `include` | Project-relative POSIX patterns of the source files in the package. Hidden files, links, path escapes and case collisions are refused. |
| `inputs`, `outputs`, `config` | Closed JSON schemas for the run input, the run output and the profile configuration |
| `suite` | The JSON suite that the regional build runs |
| `triggers` | How runs may start: `manual`, `dr`, `webhook`, `schedule`, `subflow`. The policy must also allow each one. |
| `capture_fields` | Fields that evidence capture may keep; see [Capture evidence](data.md#capture-evidence-deliberately) |
| `[tables]` | Table aliases the flow uses, with `read` or `write` |
| `[activities.<alias>]` | One Python activity: entry point, schemas, declared reads, timeout and resource class |
| `[schedule]` | A schedule; see [Schedules](triggers.md#schedules) |

`limacharlie workflow stubs --project . --out workflow_types.pyi` generates
typed `Inputs`, `Config`, `Outputs` and `ProjectFlow` hints from the schemas
and aliases. Run it again after changing either.

## Orchestration and activities

The compiler parses `flow.py` without importing it and lowers it to a plan
of named steps. The platform runs the plan durably: timers, key queues,
retries, approvals and table writes survive restarts, and each step has a
stable ID in history, tests and the canvas. See [Write a workflow](language.md)
for the supported Python subset and every step type.

An activity is ordinary Python, `def activity(ctx, inputs)`, that returns
JSON. Put loops, arithmetic, parsing and scoring there. Activities run in a
one-use isolated sandbox with the pinned runtime and wheels. They receive no
credentials and no network access. A declared `ctx.read(alias, args, key=...)`
goes through the Workflows broker. Changes to external systems are explicit
plan steps with their own permissions and recovery rules, never activity
side effects. An activity's output is data, not authorization.

## Install the toolchain

Get the native `workflow-tool` binary and its platform manifest from the
toolchain distributor, and the SHA-256 of that manifest from a source you
trust independently. Use a trusted local CPython 3.13 outside the project.
The CLI never searches `PATH` or downloads a replacement.

```bash
limacharlie workflow tool install --binary "$BINARY" --manifest "$MANIFEST" \
  --sha256 "$TRUSTED_SHA256" --python /usr/bin/python3.13
limacharlie workflow tool verify
limacharlie workflow template list
```

The CLI checks the manifest, the binary and the interpreter, and rechecks
them before every use. Run `tool install` again after upgrading Python.
The digest covers only the interpreter executable, so protect its shared
libraries and standard library as well.

## Start and build a project

```bash
limacharlie workflow init demo --template activity@1
limacharlie workflow lock --project demo
limacharlie workflow validate --project demo --locked
limacharlie workflow build --project demo --locked --out demo.json
limacharlie workflow test --project demo
```

- `decision@1` is a branch-only starter. `activity@1` adds a Python activity
  with a separate helper you can unit test.
- `lock` records exact dependency inputs and the installed compiler, runtime,
  catalog and adapter pins. Validation and builds always enforce the lock.
- `build` writes a local bundle with the plan and source map. You do not need
  it to publish: `publish` uploads the project and the region builds it.
- Compile errors show the file, line and column, the source line, a caret
  under the span and a hint, for example
  `flow.py:12:9: error[await_required]: ...`. See
  [Compile diagnostics](language.md#compile-diagnostics).

## Dependencies

Use static `pyproject.toml` dependencies and a single-target `pylock.toml`
with one compatible wheel per package, each with its size and SHA-256. Pass
`--wheels-dir DIR` to `lock`, `publish`, `render` and `package-sha256` for
projects with wheels. There are no source builds and no dependency
installation at activity runtime. `limacharlie workflow vendor` copies the
verified wheel closure to a new directory.

## The package digest

`package_sha256` is a SHA-256 over the sorted path, role, size and digest of
every input file, including both locks, the suite and every locked wheel.
The CLI and SDKs compute it offline:

```bash
limacharlie workflow package-sha256 --project demo
```

The same bytes give the same digest on any machine, so a CI job can render
deployment records before publishing. Keep source bytes unchanged across
systems, including line endings. Configuration and credential references
are not part of the package: they go in the `workflow` record's profiles,
so one package can serve many organizations with different settings.

## Use the SDK

In Python, `limacharlie.workflow` exports `WorkflowProject` for local
builds and `package_sha256` and `profile_sha256` for offline digests.
`limacharlie.sdk.workflows` exports `Workflows(org)` for the hosted API
and `render` for the deployment records.

```python
from limacharlie.workflow import WorkflowProject

project = WorkflowProject("demo")
result = project.build()
if result["ok"]:
    report = project.test(result["package"])
    assert report["ok"], report["diagnostics"]
```

## Edit a project with the Assistant

In the console, open a project file, select **Assistant** and choose an AI
Sessions profile. The request includes the open file and your instructions,
so keep credentials, customer data and live event samples out of both.
**Apply** changes the open draft only. Check the files, then rebuild and
test. For a Git-managed workflow, commit the result to your repository.

You can also give your own AI agent the Workflows skill, which describes
the project format, every flow step, the test loop and deployment:

```bash
limacharlie workflow skill install --dir .claude/skills
```

The skill is versioned with the CLI. Install it again after upgrading.
