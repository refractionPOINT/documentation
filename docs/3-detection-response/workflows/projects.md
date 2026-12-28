---
description: Lay out, lock and build a Workflows project, and set up a machine to compile and test it locally.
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

Commit all of it, including both lock files. The package holds only the
files that `include` selects, the suite, the project files and the locks.
Your pytest tests, `conftest.py` and documentation are not part of it, and
can stay in the project. Keep credentials, captured run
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
| `[activities.<alias>]` | One Python activity: entry point, schemas, declared reads, timeout (at most 120 seconds) and resource class |
| `[connections]`, `[reads]`, `effects`, `approvals` | What the project reads and changes outside; see [below](#connections-reads-and-effects) |
| `[children]` | Child workflows by alias; see [Subflow](language.md#subflow) |
| `[about]` | What a run is about; see [below](#what-a-run-is-about) |
| `[asks.<alias>]` | A question to an AI agent; see [Ask an AI agent](requests.md#ask-an-ai-agent) |
| `[schedule]` | A schedule; see [Schedules](triggers.md#schedules) |

Declare exactly what the project uses, and keep every list sorted. A missing
or an unused entry is refused with `invalid_package`.

The JSON schemas are a closed subset of JSON Schema: `type`, `properties`,
`required`, `additionalProperties`, `items`, `enum`, `maxItems` and
`maxLength`. Every object needs `properties` and
`"additionalProperties": false`, and every array needs `items`.

The inputs of an activity are the one exception. An answer from outside, or the
entries of a map, can have any shape, so a member below the top level may be
open:

```json
{"type": "object", "additionalProperties": false, "required": ["results"],
 "properties": {
   "results": {"type": "array", "items": {"type": "object", "additionalProperties": true}},
   "said": {"type": "object", "additionalProperties": true, "required": ["status"],
            "properties": {"status": {"type": "integer"}}}}}
```

`results` takes the entries of a settled map as they are, and `said` takes the
`response` of an `http_refused`, as `failure.get("response", {})`. What an
open object declares is still checked, it may leave out `properties`, and the
size limit of an activity's inputs still applies. The activity reads what it
needs and returns that. The top level stays closed, and so does every other
schema: an activity's outputs, and a workflow's inputs, outputs and config.

| Resource class | Memory | CPU |
| --- | --- | --- |
| `small` | 1 GiB | 0.5 |
| `standard` | 2 GiB | 1 |
| `large` | 4 GiB | 2 |

### What a run is about

```toml
[about]
subject = "Isolate {input.hostname} for {trigger.rule}"
sensor = "input.sid"
detection = "input.detect_id"
case = "input.case_number"
```

People see the subject in the list of runs, on approvals and in the run's
health events, and [find the run](operations.md#find-a-run-by-what-it-is-about)
by it.

- A place in the subject is `{input.FIELD}`, `{trigger.key}` or
  `{trigger.rule}`. The field is a text or a whole number at the top level of
  the input schema. `sensor`, `detection` and `case` name one such value,
  without braces.
- The subject has at most 160 bytes, and each value at most 100. Longer ones
  are cut, and characters that cannot be seen are taken out of a value.
- When a value of the subject is missing, the run takes the subject of the run
  that started it, else the host of the event that started it, else its key.
  `subject_from` says which. Without `[about]` it does the same.
- A run that a D&R rule started takes its sensor and detection from the event
  when `[about]` names none. A value that is not a sensor ID, a detection ID
  or a case number is left out. A missing or bad value never fails a run.
- Everybody who can see runs sees the subject. A field with the name of a
  secret is refused.

### The rest of the example

With the `workflow.toml` above and these files, you can lock, build and test
the project. The two paths that are not here are `flow.py`, the
[flow on the language page](language.md), and `tests/test_flow.py`, the
[pytest file on the testing page](testing.md#write-a-pytest-test).

`activities/score.py` adds up the priorities of the batch:

```python
def activity(ctx, inputs):
    events = [inputs["first"], *inputs["more"]]
    return {
        "score": sum(event["priority"] for event in events),
        "shadow": inputs["flags"].get("shadow", False),
    }
```

`schemas/event.json`, the input of a run and one event of the batch:

```json
{
  "type": "object",
  "properties": {"detect_id": {"type": "string"}, "priority": {"type": "number"}},
  "required": ["detect_id", "priority"],
  "additionalProperties": false
}
```

`schemas/result.json`, what the activity and the workflow return:

```json
{
  "type": "object",
  "properties": {"score": {"type": "number"}, "shadow": {"type": "boolean"}},
  "required": ["score", "shadow"],
  "additionalProperties": false
}
```

`schemas/config.json`. This workflow has no configuration:

```json
{"type": "object", "properties": {}, "additionalProperties": false}
```

`schemas/score_in.json`, the input of the activity. A flag that nobody set is
absent, so `shadow` is not required:

```json
{
  "type": "object",
  "properties": {
    "first": {
      "type": "object",
      "properties": {"detect_id": {"type": "string"}, "priority": {"type": "number"}},
      "required": ["detect_id", "priority"],
      "additionalProperties": false
    },
    "more": {
      "type": "array",
      "maxItems": 256,
      "items": {
        "type": "object",
        "properties": {"detect_id": {"type": "string"}, "priority": {"type": "number"}},
        "required": ["detect_id", "priority"],
        "additionalProperties": false
      }
    },
    "flags": {
      "type": "object",
      "properties": {"shadow": {"type": "boolean"}},
      "additionalProperties": false
    }
  },
  "required": ["first", "more", "flags"],
  "additionalProperties": false
}
```

`tests/workflow.json`, the suite with one case. Add the
[case on the testing page](testing.md#the-json-suite) to `cases` for a second
one:

```json
{
  "format": "limacharlie.workflow-tests",
  "version": 3,
  "suites": [
    {
      "id": "scoring",
      "name": "Scoring",
      "cases": [
        {
          "id": "single-low",
          "name": "One detection is scored and saved",
          "inputs": {"detect_id": "d1", "priority": 1},
          "config": {},
          "seed": 7,
          "clock_ms": 1767225600000,
          "trigger": {"kind": "dr", "key": "ws1"},
          "observations": [],
          "expect": {
            "state": "completed",
            "assertions": [{"kind": "table", "pointer": "/entity_scores/ws1/score", "equals": 1}]
          }
        }
      ]
    }
  ]
}
```

`pyproject.toml` and `pylock.toml` are the ones that `workflow init` writes.
Create the project with it, then replace the files:

```bash
limacharlie workflow init score-entity --template decision@1
# Now replace workflow.toml and add the files above.
limacharlie workflow lock --project score-entity
limacharlie workflow stubs --project score-entity --out score-entity/workflow_types.pyi
limacharlie workflow test --project score-entity
```

### Connections, reads and effects

A flow that reads a cloud adapter and turns it off declares both
operations, the connection they use and the fields the code may see:

```toml
effects = ["adapter.disable@3"]

[connections.lc]
adapter = "lc@1"
operations = ["adapter.disable@3", "adapter.get@1"]

[reads.adapter]
operation = "adapter.get@1"
binding = "lc"
projection = ["/enabled", "/version"]
max_calls = 1
```

`effects` lists every operation a `w.intent` names, and `approvals` the step
ID of every `w.approval`. Both go above the first `[table]`. In `[reads]`,
`projection` holds the only fields the code sees, sorted and without
duplicates. A field can be a whole list or object, such as `/items`. At any
depth, Workflows leaves out of it a member whose name holds a secret word,
such as `token` or `password`. `max_calls` (1 to 8) is how
many different keys one step can use with `ctx.read`. Some effects also
need a read operation on the same connection, such as `okta.user@1` for
`okta.suspend@1`: the error names it. See the
[operation catalog](connectors.md) for the adapters and operations.

`limacharlie workflow stubs --project . --out workflow_types.pyi` generates
typed `Inputs`, `Config`, `Outputs` and `ProjectFlow` hints from the schemas
and aliases. Run it again after changing either.

## Orchestration and activities

The compiler reads `flow.py` without running it and turns it into a plan
of named steps. Timers, key queues, retries, approvals and table writes
survive restarts, and each step has a stable ID in history, tests and the canvas. See [Write a workflow](language.md)
for the supported Python subset and every step type.

An activity is ordinary Python, `def activity(ctx, inputs)`, that returns
JSON. Put loops, arithmetic, parsing and scoring there. Activities run in a
one-use isolated sandbox with the pinned runtime and wheels. They receive no
credentials and no network access. A declared `ctx.read(alias, args, key=...)`
goes through the Workflows broker. Changes to external systems are explicit
plan steps with their own permissions and recovery rules, never activity
side effects. An activity's output is data, not authorization.

## Set up

You need Linux, or macOS 13 or later, on x86-64 or ARM64, with CPython 3.13
installed. The
compiler runs in it. The CLI itself runs on Python 3.10 or later.

Workflows needs `limacharlie` 5.26.0 or later. A project locked with an
earlier version needs `workflow lock` again.

```bash
pip install --upgrade 'limacharlie>=5.26.0' pytest
```

The first command that needs the toolchain (the compiler and the simulator),
usually `workflow init`, downloads it, about 6 MB, and says so in one line. It comes from
`https://storage.googleapis.com`, so a firewall must let the machine reach that
host. The package
holds the SHA-256 of the toolchain, and the CLI checks it before anything
runs. Later commands need no network. An upgrade of `limacharlie` downloads a
new toolchain when it needs one. If a project was then locked with another
version, the error gives the command to lock it again.

**Windows.** The project commands, `publish` and `render` included, do not run
on Windows itself. Use WSL 2, or a Linux container such as `python:3.13`. You
can also write, build and test the project in the console.

**CI.** `package-sha256`, `profile-sha256`, `render` and `publish` use neither
the toolchain nor CPython 3.13, so a job that only deploys needs just
`pip install limacharlie`. A job that runs `workflow test` needs both. In
GitHub Actions, the CLI refuses the Python of `actions/setup-python`, because
other users can write to its folder. Run the job in the `python:3.13`
container, or install the Python with `uv python install 3.13`.

To install the toolchain ahead of time, for example in a container image, or
to choose the Python:

```bash
limacharlie workflow tool install --python /usr/bin/python3.13
limacharlie workflow tool verify
```

Use a Python that only you or an administrator can change.

### Without downloads

Set `LC_NO_TOOLCHAIN_DOWNLOAD=1` to turn every download off. Install the
toolchain from its files instead, with the SHA-256 of the manifest from a
source you trust:

```bash
limacharlie workflow tool install --binary "$BINARY" --manifest "$MANIFEST" \
  --sha256 "$TRUSTED_SHA256" --python /usr/bin/python3.13
```

After an installation from files, run this command again when you upgrade
that Python.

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
- In the console, open **All workflows** and select **New workflow**. **Start
  from a template** offers nine starters: `decision`, `activity`, `detection-triage`,
  `fanout-assess`, `shift-digest`, `snooze-recheck`, `containment-plan`,
  `isolate-with-approval` and `check-indicator`. Each says what it does, and
  what it needs besides its files, such as `allow_schedule` in the policy for
  `shift-digest`.
- `isolate-with-approval` opens a case for a detection, asks a person, and
  isolates the host only after a yes. It writes the outcome into the case and
  tells a channel. A no, or no answer within four hours, leaves the host
  alone. It needs an identity, a Feedback channel and the grants it lists.
- `check-indicator` asks an outside service about a domain, a hash or an IP
  address, through a connection whose credential the workflow never sees. No
  answer, a refused credential or an unexpected answer gives `unknown`, never
  `clean`. Point its connection at your own service.
- Each starter has its own tests, so you can change it and run
  `limacharlie workflow test`.
- `lock` records exact dependency inputs and the installed compiler, runtime,
  catalog and adapter pins. Validation and builds always enforce the lock.
- `build` writes a local bundle with the plan and source map. You do not need
  it to publish: `publish` uploads the project and the region builds it.
- Compile errors show the file, line and column, the source line, a caret
  under the span and a hint, for example
  `flow.py:12:9: error[await_required]: ...`. See
  [Compile diagnostics](language.md#compile-diagnostics).

## Dependencies

!!! warning "A step has no network"
    A package can install and import, and still not work: code in a step
    can't connect to anything. `requests`, `boto3`, `msal` and the SDKs of
    vendors install, but each call they make to a service fails. Call an
    outside API with [`http.get@1` or `http.send@1`](http.md) and a
    [connection](http.md#the-credential) that the policy grants. The
    credential stays in the connection, out of your code.
    [Python packages in a step](packages.md) lists which packages work, which
    can't reach a service, and which can't be used.

Use static `pyproject.toml` dependencies and a single-target `pylock.toml`
with one compatible wheel per package, each with its size and SHA-256. Pass
`--wheels-dir DIR` to `lock`, `publish`, `render` and `package-sha256` for
projects with wheels. There are no source builds and no dependency
installation at activity runtime. `limacharlie workflow vendor` copies the
verified wheel closure to a new directory.

### Shared code in a private wheel

A project holds only its own files: a symlink or a path outside it is
refused. To share helpers between workflows, build them as a wheel and lock
it in each project. A layout for one Git repository:

```text
shared/mspkit/        the helper package, with its own pyproject.toml
wheels/               the built wheels
workflows/noisy-host/ a workflow project that uses mspkit
```

1. Build a pure-Python wheel: `pip wheel --no-deps -w wheels shared/mspkit`.
   It must be `py3-none-any`, or built for CPython 3.13 on Linux.
2. In the project's `pyproject.toml`, name it with an exact version:
   `dependencies = ["mspkit==1.0.0"]`. No `[build-system]`, extras,
   markers or URLs.
3. Start `pylock.toml` with `lock-version = "1.0"` and run
   `limacharlie workflow lock --wheels-dir ../../wheels`. It refuses the
   missing package and prints the entry to add, with the wheel's file name,
   size and SHA-256. Paste it and lock again. The file that `pip lock` writes
   names a local wheel with `archive`, which the service does not read. The
   result:

    ```toml
    lock-version = "1.0"

    [[packages]]
    name = "mspkit"
    version = "1.0.0"
    wheels = [{name = "mspkit-1.0.0-py3-none-any.whl", size = 1151, hashes = {sha256 = "<sha256 of the file>"}}]
    ```

    List each package once, sorted by name, with exactly one wheel. A package
    that another one needs goes in its `dependencies` as
    `[{name = "other"}]`, and must be listed too. Every listed package must be
    needed.

4. Pass the same `--wheels-dir` to `publish`, `render` and `package-sha256`.
5. Activities run in your own Python during tests, so install the wheel
   there too: `pip install ../../wheels/mspkit-1.0.0-py3-none-any.whl`. Then
   run `limacharlie workflow test --wheels-dir ../../wheels`: the JSON suite
   and `project(".")` in your tests both get the wheels. In your own pytest
   command, add `-p limacharlie.workflow.testing.plugin --workflow-wheels-dir ../../wheels`.

A new version of the wheel changes the digest of every project that locks
it. Lock and publish them all again, children before parents.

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

## Build a workflow with the Assistant

In the console, open **All workflows**, select **New workflow** and then
**Start with the assistant**: the assistant starts from the `decision`
starter. For a workflow that has a release, open it and select **Edit**, then
**Assistant**.
Say what the workflow should do. The assistant writes the
code, and the canvas next to it draws the steps as they are written. The canvas
is read-only: change the workflow by editing the code or by asking the
assistant.

1. Pick an **AI profile** if you have several. It is one of your
   [AI Sessions](../../9-ai-sessions/index.md) profiles and sets the model,
   the account and the budget. The live canvas needs a profile that uses an
   Anthropic model. With another provider, the assistant reads your draft and
   suggests code that you copy in yourself.
2. Send your request. The assistant works on a copy of the draft, up to
   2 MiB of text. While it works, the editor shows its files and you cannot
   edit them. New steps are marked **New** and the step being written is
   marked **Writing**. When the code does not compile, the last steps that
   did stay on the canvas, faded, and the error links to its line.
3. Read which steps were added, changed or removed, and select **Review
   changes** to compare the files. Then select **Keep** or **Discard**. If you
   edited the draft in the meantime, a warning says that **Keep** replaces
   your edits.
4. Select **Build and test**. It checks the files, uploads the draft
   privately and runs its tests. When the build passes, select **Save** to
   store it as a new version of the workflow. For a Git-managed workflow,
   select **Download** instead and commit the files to your repository.

The assistant has no access to your organization. It cannot save, publish or
activate anything. It can run the project's own tests and graph in its
sandbox. A message or a draft that appears to hold a credential is not sent,
but do not rely on that: keep credentials, customer data and live event
samples out of both.

**Preview** draws your own unsaved edits without sending a request to the
model. It also needs an AI profile with an Anthropic model. A preview is not
a build. If it uses another compiler version than your region, the console
says so, and only the build counts.

You can also give your own AI agent the Workflows skill, which describes
the project format, every flow step, the test loop and deployment:

```bash
limacharlie workflow skill install --dir .claude/skills
```

The skill is versioned with the CLI. Install it again after upgrading.
