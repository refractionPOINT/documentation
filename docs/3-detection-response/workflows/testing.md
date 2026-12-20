---
description: Test workflow control flow and proposed effects with pinned fixtures, then qualify the exact release bindings before deployment.
---

# Tests and replay

Workflow tests answer what the automation would decide for specified inputs and
observations. Release tests additionally bind that result to the configuration
and child releases being deployed. Neither kind of test grants permission to
change a live system.

## Test the whole workflow

Keep a versioned suite in the project. A case supplies inputs, configuration,
virtual time, a seed and the external observations it expects the workflow to
consume. Assert the resulting state, branches, outputs and proposed actions.

An observation identifies a structured occurrence: step ID, branch or iteration
path, and attempt. A repeated step is not identified by its label alone. Include
the operation and input identity needed to distinguish different requests.

Useful cases cover:

- A normal event and an event that needs no action.
- Missing, malformed and partial observations.
- Both sides of important branches and different iteration results.
- An approval denied, expired or still pending.
- A remote write with a lost reply and a later receipt.
- Cancellation or a timeout while a child or external job is outstanding.

Use virtual time for timers and retries. A test should not spend a real hour
waiting for a one-hour workflow timer.

## Local feedback and CI

Use the [package CLI](projects.md) with the local `decision@1` starter.
The hosted starter has different suite and case IDs.

```bash
limacharlie --output json workflow test --package demo.json --junit report.xml
limacharlie --output json workflow simulate --package demo.json --case decision/then
```

The first command runs the packaged suite. A selected case is useful for
diagnosis, but does not establish that the whole suite passed. Supplying a
different simulation suite does not change the package or produce release
approval.

Offline simulation uses supplied observations. It must not fill a missing
fixture by making a live request. Missing or incompatible evidence makes the
result incomplete or unsuccessful, rather than silently producing an empty
value and continuing.

Python activity tests require the pinned isolated runtime. If it is unavailable,
the test fails explicitly. A separately run helper unit test is useful for code
you trust, but cannot establish runtime isolation or replace the packaged suite.

## Hosted release tests

The hosted package-test request contains:

| Field | Meaning |
| --- | --- |
| `artifact_sha256` | Exact package to test |
| `idempotency_key` | Stable identity of this test request |
| `config` | Non-secret deployment configuration; omitted means an empty object |
| `children` | Declared child aliases mapped to exact release IDs; omitted means an empty object |

The service runs the authored suite and the supplied binding configuration in
separate isolated contexts. Expected assertions are not rewritten to make a
different configuration pass. Both complete results are required. Configuration
and the transitive child release dependencies are bound into the trusted proof.

Hosted testing requires `workflow.get`, `workflow.set` and
`workflow_policy.get`. Keep configuration within the supported schema and size
limits. Do not place credential values in it. Hosted test reports should be
handled with the same confidentiality as their inputs.

A `202` response acknowledges the test job. Read its result before preparing a
release. An interrupted, incomplete, cancelled or failed suite is not a passing
gate. Local reports cannot impersonate the hosted proof.

Read hosted report pages using the returned build ID. Each page identifies the
artifact and build revision and contains ordered case outcomes from the authored
and binding suites. Follow the cursor to the end; a partial report is not proof
that all cases passed. If the build revision changes, restart the read. Reports
can expire and do not replace the immutable test proof used by a release.

## Replay recorded observations

Replay compares a candidate with recorded observations without repeating the
original external writes. Export only evidence you are allowed to read, and keep
the export in protected storage.

```bash
limacharlie --output json workflow replay --package baseline.json --evidence evidence.json --candidate candidate.json
```

The baseline, occurrence identities, observation request fingerprints and
dependency versions must match. A changed read cannot reuse an unrelated
recorded response. Gaps, expired evidence and unavailable dependencies are
reported explicitly. A partial replay cannot establish that a candidate is safe
to deploy.

Compare intended changes as well as final outputs. A candidate can produce the
same summary while proposing a different destination, more requests or a
different approval requirement.

## Hosted replay jobs

Open the run in **Runs**. In **Evidence**, enter the candidate artifact
digest to compare a change, or leave it blank to replay the original package.
Select **Replay**. Check **Changes** for the first difference and follow it
back to the source. The comparison uses captured observations and makes no
live provider calls.

With the API, submit `POST /v1/workflows/{oid}/replays` with `run_id`,
`idempotency_key` and an optional `candidate_sha256`. Use the same identity
to read `GET /v1/workflows/{oid}/replays/{replay_id}`.

A replay containing managed Python work can return `evaluating` without a
comparison. Read the same replay ID until it reaches a terminal state. Reuse the
original creation key to recover a lost response; do not create a new replay on
every status check.

| State | Result |
| --- | --- |
| `matched`, `different`, `incomplete`, `nondeterministic` | A completed comparison with that outcome |
| `failed`, `timed_out` | Execution did not produce a comparison |

Revisions are opaque decimal strings. Do not assume the final revision is `2`,
convert large revisions to floating-point numbers, or treat the absence of a
comparison as a match. Execution timeout is not evidence that a recorded field
was missing. Current authority, capture expiry and deletion still govern reads
and execution of the replay.

## Live reads are a separate action

A live preview uses current permissions, can consume a provider quota and may
reveal private values. It requires explicit consent and an approved read and
binding. It is separate from offline simulation and replay.

If a preview becomes a regression fixture, review and minimize the stored
fields. Do not commit credentials, unnecessary personal data or entire provider
responses to a shared repository. Test fixtures should declare their origin and
what was deliberately omitted.

## Understand the limits of a passing test

A fixture proves behavior for the supplied observation, not a vendor's future
availability or idempotency. Validate provider integration separately. A workflow
can prevent its own blind retry, but it cannot create a destination-side receipt
guarantee that the provider does not offer.

Keep uncertain writes visible until a destination receipt or an authorized
resolution establishes the outcome. Do not replace a timeout with a fabricated
success response to make a test pass.
