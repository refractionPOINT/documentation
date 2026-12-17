---
description: Govern Workflows releases and load with review and test gates, pausing and start limits, monitors, shared connections and team libraries of tests and templates.
---

# Governance and team libraries

!!! warning "Experimental"
    Workflows is available to selected organizations during the experimental rollout. See [Workflows](index.md).

These policy fields and shared records help a team run many workflows the same way: declared in configuration, with no per-organization setup step. Every field is optional. A policy without them behaves as before.

## Review a workflow's policy in the console

Open a saved workflow's **Policy** tab to check which version is approved, how it can start and what it may access. Saving a draft never changes its policy. Approving a policy is also separate from [approving a waiting run](operations.md#approvals).

Start with **Approved version**. The policy may approve the saved definition or an earlier retained version. When an earlier version is approved, it remains the version used by new runs. Use **Version to check the permissions against** to compare the saved or approved version with the current grants. The page says which version it is checking. Expand **Version details** for the digests and source. An approved version can still be prevented from starting by a disabled or expired record, a pause, release gates or usage limits.

The policy summary groups the settings by purpose:

- **How it starts** shows manual starts, authorized D&R rules and other supported triggers. Allowing a trigger does not create its source configuration or a D&R rule.
- **What it can access** shows resource grants and the requirements the console can identify. A requirement is not a grant: **Needs permission** means access is missing, while **Could not check** means it could not be determined. Follow a **Used by** step link to inspect why access is needed.
- **Credentials** distinguishes the API key for this organization, credentials for connections and API key Secrets for other organizations. These are Secret references, not the credential values. A credential grant does not prove that the key has every permission the action needs.

Select **Review and approve saved version** to approve a new version, or **Edit permissions** when the saved version is already approved. The editor shows relevant settings and existing grants first. Expand **Add permission** for additional settings; nothing is granted automatically. Unused grants remain until you explicitly remove them. Ordinary workflow-local table steps need no table grant; [shared tables](data.md#shared-tables) do. Tables, AI agents, private integrations, limits and release rules are edited separately through **Open Governance**.

Select **Review changes** to inspect the version change, **Permissions added**, **Connections changed** and **Permissions removed**. Connection changes show the affected fields before and after the change, including the host, Secret reference and OAuth token URL or API-key header. Then check **I reviewed this version and the permissions above.** and select **Approve and save**, or **Save permissions** if the version is unchanged. If another person changes the policy first, reload it and review again. Cancelling leaves the stored policy unchanged.

Changing the approved version or its permissions also affects runs already in progress: they become blocked at their next step, including runs waiting for approval and runs invoked by another workflow. Adding permission can block an existing run just as removing permission can. The Policy review shows **Active runs will be blocked** before you save such a change. Permission changes made through Governance have the same effect. If existing runs must finish, let them finish before saving the change. Pausing new starts and changing the [release gates and start limits](#release-gates) listed below do not stop existing runs.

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

To share a test definition, use `limacharlie workflow library set inventory --kind tests --workflow inventory --content-file tests.json`. Supply just the JSON content in the file. Include the current `--etag` to replace an existing record. Check for an existing layout before replacing it.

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

## Monthly run limits

Set an organization limit for the total number of live runs you want to allow each month. Give a noisy workflow a smaller limit to keep it from consuming the whole allowance. For example, with 10,000 runs for the organization and 500 for a triage workflow, triage stops at 500 or when the organization reaches 10,000, whichever comes first. The 500 runs are part of the 10,000. They are never reserved.

Counting begins when metering is enabled for the organization. Earlier starts are excluded. An ordinary live run counts once when accepted, whether it starts manually, from a console item, from a D&R rule, on a schedule or through a signed webhook. Steps, child workflows, waits, decisions, retries, duplicate deliveries, recovery and reconciliation add no units. A new start with a different idempotency key counts again. A cancellation, a wait that expires or an action that fails after acceptance still counts. A confirmed platform failure returns one unit to the original month.

[Organization loops](multi-org.md#usage-and-limits) count once per target started. The controller run itself is free and can reach approval even at a zero limit. The controller's limits apply when each target starts. If the limit runs out partway through, the run history shows which organizations started and which did not.

Testing a draft, previewing a read, simulating and replaying use no live run units. AI providers, historical searches and third-party services may have their own costs. Monthly run limits do not control those costs. Hourly quotas and concurrent run limits apply separately.

Limits recur each calendar month at midnight UTC on the first day. The default is unlimited. A limit of zero stops new starts. A limit below current usage takes effect immediately. Existing runs continue, and skipped schedule slots do not queue up. Deleting and recreating a workflow under the same name keeps its limit and usage.

### Check limits in the console

In the beta console, open **Workflows → Run usage and limits** to see how many runs started manually, by rule, by schedule or by webhook. The page warns at 80% of a limit. The month-end estimate assumes your usage continues at the same pace. It does not reserve any runs.

Choose **Change limit** for the organization or a workflow. Review how the new limit affects starts before saving. If someone else changes it first, review the current limit and confirm your change again.

A refused start creates no entry in **Runs** and does not trigger a run failure alert. For unattended workflows, check both limits regularly with the usage API. If you expect a rule to start runs regularly, a `silence_seconds` monitor can also tell you when runs stop. Silence alone does not tell you why.

### Read usage

Use `limacharlie workflow usage --all` for all workflows or `limacharlie workflow usage --workflow triage` for one workflow and its organization. Check both rows because either limit can stop new starts.

With `workflow.run.get`, send `POST /usage` with `{}` for this month. Use `month` in `YYYY-MM` format for the current month or one of the previous 12. Add `workflow` to look up one name, including a workflow with no starts yet.

The response gives `organization`, up to 100 `workflows`, the reported `month` and `resets_at`. Each row has `started`, `credited`, net `units`, counts by source (`manual`, `dr`, `schedule`, `webhook`) and the current `limit` and `version`. Even a report for an earlier month shows the limit in effect today. For another page, send the response's `month` and pass `next` as `after`. Omit `workflow` when paging.

### Change a limit

To set a first monthly limit of 500 runs, check that the workflow row has version `0` and run `limacharlie workflow budget set --workflow triage --limit 500 --expected-version 0`. For a later change, use the version you just read. Omit `--workflow` and use the organization row's version to change the organization limit. Use `--limit unlimited` to remove a limit.

You also need `workflow_policy.get` and `workflow_policy.set`. Read usage first. To set a first limit on `triage`, send the following request.

```text
POST /budgets/set
{"workflow":"triage","limit":"500","expected_version":"0"}
```

Omit `workflow` to change the organization limit. Send the limit as a string from `"0"` to `"1000000000"` or use `"-1"` for unlimited. Use the row's current `version` as `expected_version`. A stale version returns a conflict. If a reply is lost or the version has changed, read the limit again before deciding whether to change it.

A refused start returns HTTP 409 with `run_budget_exceeded`. No run was created. Check both limits before trying again. If you manage multiple organizations, each organization enforces its own limit.

### Allocate runs across organizations

An MSSP can plan changes from one allocation file. In this example, replace the two placeholders with different organization IDs. An optional `environment` selects a CLI credential profile for that organization. Otherwise the current credentials need access to each listed organization.

```json
{"total": 50000, "orgs": [
  {"oid": "ORG_A", "limit": 20000, "workflows": {"triage": 5000}},
  {"oid": "ORG_B", "limit": 30000}
]}
```

Save this as `caps.json`. Review the plan before applying it, especially reductions below this month's usage. Only `apply` changes limits.

```sh
limacharlie workflow budget plan --allocations caps.json --out plan.json
limacharlie workflow budget apply --allocations caps.json --plan plan.json
limacharlie workflow budget verify --allocations caps.json
limacharlie workflow budget report --allocations caps.json --workflows
```

The optional `total` requires finite organization limits whose sum fits within it. Each organization enforces its own limit independently. There is no shared pool. Omitted caps stay unchanged. If one write fails, earlier changes can remain in effect. Verify and plan again before retrying. Check `partial` on reports because unreadable organizations are excluded from the total. Exit code 4 indicates an incomplete read, a verification mismatch or an unapplied change. Use `--concurrency` to process 1 to 16 organizations at once.

## Monitors

Use `limacharlie workflow monitors --workflow inventory` for recent alerts. Omit `--workflow` to see alerts across the organization.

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

Create this connection with `limacharlie workflow connection set slack-alerts --host slack.com --secret hive://secret/slack-bot --kind bearer --test-secret hive://secret/slack-bot-sandbox`.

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

## Manage workflows as code

Select each Hive explicitly. Neither `--all` nor `--all-available` includes these records. Cross-organization destinations are part of the source, and their permitted Secret references are part of the policy. Provision the controller Secrets separately; see [Multiple organizations](multi-org.md). Keep the exact source text and retained revisions, since the approved digest may refer to an older revision.

```sh
limacharlie sync pull --config-file workflows.yaml --hive-workflow --hive-workflow-policy --hive-workflow-connection --hive-workflow-table --hive-workflow-library
```

Review the file and select the target organization. Check that its referenced secrets exist. Preview the changes in dependency order. Remove `--dry-run` from each command only after review, applying that group before previewing the next. The final command can change which version runs and what it can access.

```sh
limacharlie sync push --config-file workflows.yaml --hive-workflow-connection --hive-workflow-table --dry-run
limacharlie sync push --config-file workflows.yaml --hive-workflow --hive-workflow-library --dry-run
limacharlie sync push --config-file workflows.yaml --hive-workflow-policy --dry-run
```

Sync covers table schemas only. Manage individual rows through [shared table records](data.md#list-records). Monthly caps have their own [allocation file](#allocate-runs-across-organizations).

## Promote across organizations

Use `limacharlie workflow preflight inventory` to check the current organization. To check each stage without changing anything, use `limacharlie workflow stages check inventory --rollout-file rollout.json --expected-file inventory.json`. The CLI takes a JSON object with a `stages` array. Give each stage a `name`, an `orgs` array of organization IDs and the expected approved digest in `pin`. The console's rollout export uses YAML.

Open **Staged fleet rollout** on a saved workflow. The source for promotion is the version approved in the organization you are viewing. Check its digest before you continue. If you have an unapproved draft, save and approve it separately before promoting it.

1. Select the previous digest and list the organization IDs for each stage. Keep each organization in one stage. The console accepts up to 1,000 organizations. Use the exported rollout and source files with the [Go SDK rollout example](https://github.com/refractionPOINT/go-limacharlie#workflows-experimental) for larger fleets.
2. Run the plan. Check permissions and compare each organization's stored source and policy digests. Resolve unexpected changes before promoting. The workflow and policy must already exist in each target.
3. Run a dry run for the first stage. Check the proposed changes, then confirm promotion. The console checks the current versions again before writing. Each organization keeps its own grants.
4. Check the stage's health before proceeding. If you configured a health window, allow a full window after the policy change. The totals cover the workflow, so a shorter wait could include runs of the previous version.

In every target, promotion requires `workflow.get`, `workflow.get.mtd`, `workflow.set`, `workflow.set.mtd`, `workflow_policy.get`, `workflow_policy.get.mtd`, `workflow_policy.set` and `workflow_policy.set.mtd`. Rollback needs the same permissions except `workflow.set` and `workflow.set.mtd`. Policies that bind secrets also need `secret.get` and access to each secret. Health checks need `workflow.run.get`.

The stage is checked before any writes. Each organization has its own write operations. If a policy changes after its source was updated, the old approved version remains in the revisions. Run the plan again to see which organizations still need promotion. If a request loses its reply, check that organization's actual digest before trying again.

To roll back, select the affected organizations and run the rollback dry run. Confirm only after checking the target digest. Rollback changes which stored version the policy approves. It leaves the draft and history intact.
