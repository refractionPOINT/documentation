---
description: Govern Workflows releases and load with review and test gates, pausing and start limits, monitors, shared connections and team libraries of tests and templates.
---

# Governance and team libraries

!!! warning "Experimental"
    Workflows is experimental and not available in every region. See [Workflows](index.md).

These policy fields and shared records help a team run many workflows the same way: declared in configuration, with no per-organization setup step. Every field is optional. A policy without them behaves as before.

## Release gates

```json
{
  "sha256": "<approved digest>",
  "allow_manual": true,
  "owner": "SOC automation team",
  "require_review": true,
  "require_tests": true,
  "paused": false,
  "max_active": 20,
  "max_starts_per_hour": 500
}
```

| Field | Effect |
| --- | --- |
| `owner` | 1 to 128 bytes shown with the workflow. It grants nothing. |
| `require_review` | A start is admitted only when the latest [review](operations.md#review-a-source-before-approval) of the approved digest was approved by someone other than the person who requested it |
| `require_tests` | A start is admitted only when the workflow's [team tests](#team-tests) pass against the approved source |
| `paused` | Refuses new starts. Runs already started continue. |
| `max_active` | 1 to 1,000. The most runs of this workflow that may be unfinished at once |
| `max_starts_per_hour` | 1 to 10,000. The most runs of this workflow created in the past hour |

- The gates apply to every kind of start: manual, D&R rule, signed webhook, schedule and subflow. They are checked when the run is created, and again when a parent run enters a subflow.
- A start refused by `paused`, `require_review` or `require_tests` answers `403`. A start over `max_active` or `max_starts_per_hour` answers `409`. A refused start creates no run.
- Repeating a start with the same idempotency key or webhook delivery ID returns the same run and does not count again.
- A withdrawn review or a request for changes resets the review gate. A new digest has its own reviews.
- Pausing, changing start limits, editing the owner, adjusting monitors or changing the review and test requirements leaves existing runs in progress. A different approved digest or a change to permissions can still block a run at its next step.
- Failure and duration alerts use the monitor settings at the start of the run. The service discards a pending notification if the full policy has changed before delivery.

## Team library

The `workflow_library` Hive holds authoring material that several people share. It is never run. Each record is:

```json
{"kind": "tests", "workflow": "inventory", "content": "<JSON object as text>"}
```

| `kind` | Record name | Holds |
| --- | --- | --- |
| `tests` | The workflow's name, with `workflow` set to the same name | The workflow's test cases, and its editor layout |
| `canvas` | The workflow's name, with `workflow` set | An editor layout, for a workflow without tests |
| `template` | A slug you choose | A starting point that others can copy into a new draft |

- `content` is a JSON object written as text, up to 256 KiB, with no duplicate keys. It cannot hold credentials or `hive://secret/` references.
- Reading and writing these records needs `workflow.get` and `workflow.set`, like sources. Records belong to your organization and are shared only with people who can read its workflow sources.

### Team tests

A tests record keeps the cases a workflow must pass. With `require_tests`, every start first runs them as simulations of the approved source:

```json
{
  "version": 1,
  "cases": [
    {"name": "linux host is registered",
     "inputs": {"sid": "00000000-0000-0000-0000-000000000001", "register": true},
     "mocks": {"lookup": {"info": {"hostname": "web-01", "plat": "linux"}}, "send": {}},
     "expect": {"state": "completed", "steps": {"send": "completed"}}},
    {"name": "unregistered host is skipped",
     "inputs": {"sid": "00000000-0000-0000-0000-000000000001", "register": false},
     "mocks": {"lookup": {"info": {"hostname": "web-01", "plat": "linux"}}},
     "expect": {"state": "completed", "steps": {"send": "skipped"}}}
  ]
}
```

- `cases` holds 1 to 32 cases. Each has a `name` of up to 128 bytes, `inputs`, `mocks` (use `{}` when no step needs one) and `expect`.
- `expect.state` can be `completed`, `failed` or `blocked`. `expect.steps` maps step IDs to expected states. A successful mock counts as `completed`. A missing or invalid mock fails the check even if you expect the run to be blocked.
- [Mocks](operations.md#mock-steps-in-a-simulation) work as in a simulation. Tests never call a service or read a table.
- With `require_tests`, a missing tests record, an empty or invalid one, or any failing case refuses the start. After a source changes, update the cases before approving the new digest.
- The optional `canvas` field keeps the editor layout with the tests.

## Monitors

A monitor raises an alert when a workflow fails or behaves unlike its usual pattern:

```json
{"monitor": {"failures": true, "silence_seconds": 86400, "slow_seconds": 600,
             "volume_per_hour": 200, "channel": "secops"}}
```

| Field | Alert |
| --- | --- |
| `failures` | A run ends as `failed`, `blocked`, `unknown`, `expired` or `denied` |
| `silence_seconds` | 300 to 2,592,000. No run started in that time. |
| `slow_seconds` | 1 to 86,400. A run ended after at least that many seconds |
| `volume_per_hour` | 1 to 10,000. More runs than that started in an hour |
| `channel` | Optional. A Feedback channel that gets a [notification](requests.md#notifications) for each alert |

Silence and volume alerts fire when the threshold is crossed. Another alert requires the condition to clear and recur. Silence monitoring starts when the service first observes the monitor configuration. Use the operations view or query the alerts directly.

```http
POST /monitors
{"workflow": "inventory"}
```

```json
{"alerts": [{"workflow": "inventory", "kind": "failure", "at": "2026-01-15T17:42:10Z",
             "run_id": "<run_id>", "state": "failed"}],
 "partial": false}
```

- It needs `workflow.run.get`. `workflow` is optional. The path is relative to `https://api.limacharlie.io/v1/workflows/{oid}`.
- It returns up to 100 alerts. `partial` is `true` when there are more.
- An alert holds only fixed codes, a time and a run ID when it concerns one run. It holds no inputs, outputs or detail text.

## Shared connections

A shared connection is one credential binding that several policies use, so you rotate or revoke it in one place. Store it in the `workflow_connection` Hive with the same fields as a [policy connection](actions.md#connections), plus an optional `test_secret`:

```json
{"host": "slack.com", "secret": "hive://secret/slack-bot", "kind": "bearer",
 "test_secret": "hive://secret/slack-bot-sandbox"}
```

A policy names it under an alias, which steps use like any connection name:

```json
{"http_hosts": ["slack.com"],
 "shared_connections": {"team": "slack-alerts"}}
```

- The record holds only `hive://secret/` references, never credential values. The same host, header and `token_url` rules apply as for policy connections, and every host must be in the policy's `http_hosts`.
- `test_secret` is a separate credential for [previews](data.md#preview-one-read) with `environment: test`. It is never used by runs and must differ from `secret`.
- Writing the record needs `workflow_policy.set` and read access to each secret it names. Adding an alias to a policy needs read access to the record and its secrets.
- An alias cannot reuse an inline connection's name. Inline and shared connections together are at most 16 per policy.
- The record is read again before each effect. If it is removed, disabled or changed, running workflows that use it stop `blocked` at their next step.
- To rotate the credential, replace the secret's value in the secrets manager. Policies do not change.

## Promote across organizations

Open **Staged fleet rollout** on a saved workflow. The source for promotion is the version approved in the organization you are viewing. Check its digest before you continue. If you have an unapproved draft, save and approve it separately before promoting it.

1. Select the previous digest and list the organization IDs for each stage. Keep each organization in one stage. The console accepts up to 1,000 organizations. Use the exported rollout and source files with the [Go SDK rollout example](https://github.com/refractionPOINT/go-limacharlie#workflows-experimental) for larger fleets.
2. Run the plan. Check permissions and compare each organization's stored source and policy digests. Resolve unexpected changes before promoting. The workflow and policy must already exist in each target.
3. Run a dry run for the first stage. Check the proposed changes, then confirm promotion. The console checks the current versions again before writing. Each organization keeps its own grants.
4. Check the stage's health before proceeding. If you configured a health window, allow a full window after the policy change. The totals cover the workflow, so a shorter wait could include runs of the previous version.

In every target, promotion requires `workflow.get`, `workflow.get.mtd`, `workflow.set`, `workflow.set.mtd`, `workflow_policy.get`, `workflow_policy.get.mtd`, `workflow_policy.set` and `workflow_policy.set.mtd`. Rollback needs the same permissions except `workflow.set` and `workflow.set.mtd`. Policies that bind secrets also need `secret.get` and access to each secret. Health checks need `workflow.run.get`.

The stage is checked before any writes. Each organization has its own write operations. If a policy changes after its source was updated, the old approved version remains in the revisions. Run the plan again to see which organizations still need promotion. If a request loses its reply, check that organization's actual digest before trying again.

To roll back, select the affected organizations and run the rollback dry run. Confirm only after checking the target digest. Rollback changes which stored version the policy approves. It leaves the draft and history intact.
