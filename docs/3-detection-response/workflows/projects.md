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
  wheels/                # downloaded packages, if any: not in Git
```

Commit all of it except [`wheels`](#dependencies), including both lock files. The package holds only the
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
| `small` | 1 GiB | 0.5, up to 1 while there is room |
| `standard` | 2 GiB | 1 |
| `large` | 4 GiB | 2 |

A `small` step always has at least half a core. It may use up to one core while
there is room, so the same code can take twice as long in one run as in
another. Set `timeout_seconds` for half a core. `cpu_ms` counts half a core for
each millisecond that the step runs, whatever it used. `standard` and `large`
always have their cores.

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

`effects` lists every operation a `w.effect` or `w.intent` names, and `approvals` the step
ID of every `w.approval`. Both go above the first `[table]`. In `[reads]`,
`projection` holds the only fields the code sees, sorted and without
duplicates. A field can be a whole list or object, such as `/items`.
LimaCharlie's own data arrives whole. In the answer of an outside service,
fields whose names look like credentials are withheld: see
[Fields that hold credentials](http.md#fields-that-hold-credentials). `max_calls` (1 to 8) is how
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

Workflows needs `limacharlie` 5.43.0 or later.

```bash
pip install --upgrade 'limacharlie>=5.43.0' pytest
```

The first command that needs the toolchain (the compiler and the simulator),
usually `workflow init`, downloads it, about 6 MB, and says so in one line. It comes from
`https://storage.googleapis.com`, so a firewall must let the machine reach that
host. The package
holds the SHA-256 of the toolchain, and the CLI checks it before anything
runs. Later commands need no network, except `deps`, and `workflow test` when
a locked wheel is not in the folder `wheels` or your computer needs a wheel
of another platform (a Mac, or another Python than 3.13). An upgrade of `limacharlie` downloads a
new toolchain when it needs one. Your projects
[build as before](#update-a-project).

**Windows.** The project commands, `publish` and `render` included, do not run
on Windows itself. Use WSL 2, or a Linux container such as `python:3.13`. You
can also write, build and test the project in the console.

**CI.** `package-sha256`, `profile-sha256`, `render` and `publish` use neither
the toolchain nor CPython 3.13, so a job that only deploys needs just
`pip install limacharlie`. If the project has Python packages, run
[`deps fetch`](#dependencies) before them. It needs pip or `uv`, and any Python
that runs the CLI. A job that runs `workflow test` needs the toolchain,
CPython 3.13 and `pytest` in the Python of the CLI
(`pip install limacharlie pytest`). It installs none of the workflow's
packages: after `deps fetch`, the test takes them from `wheels`. In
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

### Update a project

`workflow.lock` names the runtime, the compiler and the operations that a
project is built with. An update of `limacharlie` changes none of them: the
project builds to the same package. A newer Python environment doesn't change
a workflow that is built either: it keeps running as it was built. To move it to the newest ones, run:

```bash
limacharlie workflow lock --project demo --upgrade
```

You need that for something newer, such as a new operation, or when `publish`
says that the service no longer builds with yours. If your `limacharlie`
doesn't know the lock of a project, update `limacharlie`.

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
  from a template** offers eleven starters: `decision`, `activity`, `detection-triage`,
  `fanout-assess`, `shift-digest`, `snooze-recheck`, `containment-plan`,
  `isolate-with-approval`, `check-indicator`, `servicenow-tickets` and
  `halopsa-tickets`. Each says what it does, and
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
- `servicenow-tickets` and `halopsa-tickets` keep a [case](../../5-integrations/extensions/limacharlie/cases.md)
  and its ticket together, in both directions, through the
  [ServiceNow](../../5-integrations/extensions/third-party/servicenow.md) or
  [HaloPSA](../../5-integrations/extensions/third-party/halopsa.md) extension.
  See [Keep cases and tickets together](#keep-cases-and-tickets-together).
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

### Keep cases and tickets together

`servicenow-tickets` and `halopsa-tickets` are one workflow each that keeps a
case and its ticket in step, in both directions:

- An open case that is at least as severe as `min_severity` gets a ticket.
- The case's status, severity, summary and conclusion go to the ticket. Only
  the ticket's status comes back to the case. Comments, people, attachments
  and detections stay where they are.
- One run at a time works on a case.

Two behaviours to know:

- When both sides changed, a side that is done wins over one that is open, so
  both end up done. Otherwise the case wins.
- A ticket that is done closes a case that nobody took, also when the ticket
  is only resolved. Cases has no way from `new` to `resolved`.

Nobody has tried either starter on a real ServiceNow or HaloPSA server yet.
They follow the products' documentation. Start with a test ticket.

What you set up:

- The Cases extension and the product's extension, with its credentials.
  `ext-servicenow` has a usual mapping of states and severities: set
  `mirror_state_map` and `mirror_severity_map` only if yours differ.
  `ext-halopsa` has none: set its `default_company`, `mirror_status_map` and
  `mirror_priority_map`.
- A Secret with an API key for the workflow, and a second Secret that the
  product sends to prove who calls.
- A table, a webhook adapter that the product calls, and two D&R rules: one
  for case events and one for that adapter.
- The profile, with `min_severity`, and for ServiceNow `table`, the table of
  its tickets (`incident` when you leave it out). The starter sends its
  `table` with every request, so the extension's `mirror_table` doesn't apply
  to it: set `table` when your tickets are not in `incident`. The extension has one
  `mirror_state_map` for all tables, so for a table whose states have other
  numbers than those of `incident`, such as security incidents, set that map
  to the states of your table.
- The policy, which lets the workflow call the product's extension.
- In the product, the call to the adapter.

The `README.md` of each project has every step and record. Whoever starts
from the template gets it. Don't also call `mirror_case` of the same
extension from a D&R rule for these cases: both would write the same ticket.

## Dependencies

Add Python packages for your activities with `deps add`:

```bash
limacharlie workflow deps add pydantic 'pandas>=2' --project demo
limacharlie workflow deps add -r requirements.txt --project demo
limacharlie workflow deps remove pandas --project demo
```

It chooses exact versions of the packages and of everything they need, writes
them to `pyproject.toml`, `pylock.toml` and `workflow.lock`, and puts the
wheels in the project's `wheels` folder. Activities run on CPython 3.13 on
Linux x86-64, and `deps add` chooses for that, also when you work on a Mac.
When it fails, those three files stay as they were.

!!! warning "A step has no network"
    A package can install and import, and still not work: code in a step
    can't connect to anything. `requests`, `boto3`, `msal` and the SDKs of
    vendors install, but each call they make to a service fails. Call an
    outside API with [`http.get@1`, `http.query@1` or `http.send@1`](http.md) and a
    [connection](http.md#the-credential) that the policy grants, or
    [call an extension](extensions.md). The
    credential stays in the connection or a Secret, out of your code. A step can't write
    files either.
    [Python packages in a step](packages.md) lists which packages work, which
    can't reach a service, and which can't be used.

- **Versions.** You can give a range, and the files get the exact version that
  was chosen. `pyproject.toml` takes only exact versions, and `lock` refuses a
  range there. To change the version of a package, name it again. The others
  keep their version and their exact wheel. If they don't fit with the new
  package, `deps add` refuses: name them too, or use `deps add --upgrade`,
  which takes the newest version of every package. It does not change the
  compiler or the runtime.
- **Hashes.** If your requirements file has them, as from
  `pip-compile --generate-hashes`, the wheel of each package in it must have one
  of its hashes. `deps add` names the packages it chose that are not in the
  file. Compile the file for Linux.
- **Extras.** `'requests[socks]'` adds the package and those of its extra, each
  as a dependency of its own.
- **Where packages come from.** `deps` uses pip, with the index that pip is set
  to on your machine. Without pip in that Python, it uses `uv`. `--index-url`,
  `--extra-index-url`, `--find-links` and `--no-index` work as in pip. Nothing
  goes through LimaCharlie, and no code of a package runs.
- **Only wheels.** The region builds no source code, so each package needs a
  wheel for the sandbox. `deps add` names a package that has none. All wheels
  together can have 128 MiB, 384 MiB unpacked, and there can be at most 128
  packages.
- **Names.** A package can't have a module that your project or another package
  has too, or hide one: `six.py` in your project and the package `six`, for
  example. `deps add` names both. Rename your file or folder.
  `workflow validate` checks this too.

**Git and CI.** Commit `pyproject.toml`, `pylock.toml` and `workflow.lock`, and
leave `wheels` out. After a clone, and in a CI job, get the same wheels again:

```bash
limacharlie workflow deps fetch --project demo
```

`deps fetch` changes no lock. It takes only a wheel with the SHA-256 in
`pylock.toml`, whatever the index sends.

**Tests.** `workflow test` runs activities in your own Python with the
versions of the lock, and installs them by itself into a folder that only the
tests see. There is nothing to install; see
[Run the tests](testing.md#run-the-tests).

**Another folder.** `lock`, `validate`, `test`, `render`, `publish` and
`package-sha256` find the wheels in `wheels` by themselves. For another folder,
pass `--wheels-dir DIR` to each of them and to `deps`.
`limacharlie workflow vendor --project demo --out DIR` copies the locked wheels
to a new folder.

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
2. Commit the wheel in the shared `wheels` folder, because no index has it. A
   wheel that you build again can have another SHA-256, and `deps fetch` then
   refuses it. In `.gitignore`, name only the folders of the projects:
   `workflows/*/wheels/`.
3. In the project's folder, lock it. This also copies the wheel to the
   project's own `wheels` folder:

    ```bash
    limacharlie workflow deps add mspkit --find-links ../../wheels --no-index
    ```

    `--no-index` asks no index, only the folders. If your wheel needs packages
    from an index, add those first.

4. After a clone, and in CI, name the folder of your wheel. `deps fetch` looks
   there for the locked SHA-256 before it asks an index:

    ```bash
    limacharlie workflow deps fetch --find-links ../../wheels
    ```

5. Run `limacharlie workflow test`. `deps add` and `deps fetch` put your wheel
   into the folder `wheels`, and the test installs it from there with the
   other locked packages.

!!! warning "A public package can have the same name"
    When you name your package in `deps add` without `--no-index`, a public
    package with the same name can take its place, as with pip. The same goes
    for `deps add --upgrade`, which chooses every package again. With
    `--find-links`, the command then prints a line that starts with `Careful:`.
    Run step 3 again to get your wheel back. A `deps add` that doesn't name your
    package and has no `--upgrade` keeps your wheel.

For a new version, change the version of the package, build the wheel, and run
step 3 again. After a clone, run step 4 first. A new version changes the digest
of every project that locks the wheel.
Publish them all again, children before parents.

### Write `pylock.toml` yourself

`deps add` writes this file for you. If another tool of yours writes it, it
needs one entry for each package, sorted by name, with exactly one wheel:

```toml
lock-version = "1.0"

[[packages]]
name = "mspkit"
version = "1.0.0"
wheels = [{name = "mspkit-1.0.0-py3-none-any.whl", size = 1151, hashes = {sha256 = "<sha256 of the file>"}}]
```

A package that needs others names them in its entry, such as
`dependencies = [{name = "other"}]`. Each of them has an entry too, and every
entry must be needed. `pyproject.toml` names the direct
ones with exact versions, such as `dependencies = ["mspkit==1.0.0"]`, without
`[build-system]`, extras, markers or URLs. Then run
`limacharlie workflow lock`. The service does not read the file that `pip lock`
writes.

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

Your unsaved edits, and the assistant's changes that wait for **Keep**, stay
in the browser tab when you leave the editor. When you come back, the editor
says "You have unsaved changes from …" and offers **Restore** or **Discard**.
It never puts the draft over a newer version by itself. Changes the assistant
had not finished, and the conversation with it, are gone. The tab drops the
draft after you select **Save** and when you sign out. To activate what you
saved, see
[Activate a saved version in the console](releases.md#activate-a-saved-version-in-the-console).

You can also give your own AI agent the Workflows skill, which describes
the project format, every flow step, the test loop and deployment:

```bash
limacharlie workflow skill install --dir .claude/skills
```

The skill is versioned with the CLI. Install it again after upgrading.
