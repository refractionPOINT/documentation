---
description: Call Workflows from the REST API, the Python and Go SDKs or an AI assistant over MCP, with the errors, paging and size limits to handle.
---

# API, SDKs and MCP

The CLI, both SDKs and the MCP server call the same REST API with your own
credentials, so the [permissions](index.md#permissions) are the same
everywhere.

## REST API

Paths start with `https://api.limacharlie.io/v1/workflows/{oid}`. The
drafts, policies, connections and tables are Hive records: read and write
them with the [Hive](../../7-administration/config-hive/index.md) API.

| Task | Request | Permissions |
| --- | --- | --- |
| Start a run | `POST /runs` | `workflow.exec` |
| Find runs | `POST /runs/search` | `workflow.run.get` |
| Read a run, its jobs, events or graph | `GET /runs/{run_id}`, `POST /runs/{run_id}/jobs`, `/events` or `/graph` | `workflow.run.get` |
| Read a step's values | `POST /runs/{run_id}/jobs/{job_id}/io` | `workflow.run.get`, `workflow.evidence.get` |
| Cancel a run | `POST /runs/{run_id}/cancel` | `workflow.run.get`, `workflow.cancel` |
| Send a signal | `POST /runs/{run_id}/signal` | `workflow.run.get`, `workflow.exec` |
| Answer a waiting run by an outside reference | `POST /answers`, or `POST /answers/webhook` signed with the webhook secret | `workflow.run.get`, `workflow.exec`; none for the signed form |
| Read or decide an approval | `POST /runs/{run_id}/approvals/{approval_id}`, `POST /runs/{run_id}/decision` | `workflow.run.get`, `workflow.approve` |
| Read activation status | `GET /activations/{workflow}`, `POST /activations/search` | `workflow_policy.get` |
| Read release history | `POST /releases/history` | `workflow_policy.get` |
| Read health and key queues | `GET /health/{workflow}`, `POST /health/search`, `POST /queues/search` | `workflow.run.get` |
| Read table records | `POST /records/search` | `workflow_policy.get`, `workflow.evidence.get` |
| Change table records | `POST /records/change` | `workflow_policy.get`, `workflow_policy.set`, `workflow.evidence.get` |
| Preview a revocation or list those in force | `POST /revocations/preview`, `POST /revocations/search` | `workflow.revoke` |
| List the replays you created | `POST /replays/search` | `workflow.get`, `workflow.evidence.get` |
| Read usage | `POST /usage` | `workflow_policy.get` |

To see the exact fields of a request or response, such as `StartRunRequest`
or `RunGraph`:

```bash
limacharlie workflow schema StartRunRequest | jq '."$defs".StartRunRequest'
```

Without `jq`, the command prints every type of the contract.

### Pages

Send the `cursor` of one page to get the next. A page can be short or empty
and still have a cursor: only a missing cursor ends the list. `limit` is 1
to 100. `POST /runs/{run_id}/jobs` also takes a `state`, one exact
[job state](operations.md#job-states). Any other value is refused with HTTP 400,
and a cursor works only for the same run and the same state. A run graph's cursor stays valid for at least 10 minutes. After that
the request is refused with `invalid`: start again from the first page.

### Response sizes

| Response | At most |
| --- | --- |
| Approval detail, inspected run fields, read sample | 1 MiB |
| Build report | 512 KiB per page |
| Release details | 4 MiB per page |
| Review target | 4 MiB |
| One value from `run io` | 64 KiB, cut and marked when longer |
| Lists | 2 MiB per page |

The API can add up to 4 KiB around a response, so allow for that when you
set a limit in your own client.

### Request limits

Each limit is per caller, per organization and per hour:

| Requests | Per hour |
| --- | --- |
| Start a run | 36,000 |
| Reads | 7,200 |
| Read an export or a stored file | 7,200 |
| Send a signal or a callback | 3,600 |
| Cancel, decide, review, reconcile, revoke, change table records or a run budget | 600 |
| Recover a run | 600 |
| Fleet status | 600 |
| Publish or test a package | 1,200. One publish uses 2. |
| Preview reads and connection checks | 120 |
| Replay | 120 |
| Export evidence | 120 |

### Errors

A refused request says why, what it is about and what is allowed:

```json
{
  "error_code": "budget_exceeded",
  "reason_code": "QUEUE_FULL",
  "field": "queue.max_total",
  "message": "queue.max_total is reached: 100000 events may wait for the workflow",
  "retryable": true
}
```

Every refusal from Workflows has `reason_code` and `message`, with no header
needed. A route that a signature protects, such as a webhook, refuses a wrong
request in the same form. A call without a login or permission is the
exception: it is refused before it reaches Workflows (see the last point
below).

- Use `error_code`, `reason_code` and `field` in code, and show `message` to
  people. Accept reasons you do not know: new ones can be added.
- Many fields of a reply, such as a `state` or a `kind`, have a fixed list of
  values, and new values can be added. Accept a value you do not know: show
  it as text, and decide nothing by it, neither that something worked nor
  that it is over.
- `field` is a path such as `queue.ttl_seconds` or `dr_rules[3]`. It is
  absent when the refusal is not about one field. `retry_after_ms` is there
  when the service knows how long to wait.
- `message` never repeats a value you sent.
- `outcome_unknown` and `incomplete` are not refusals and have no reason.
- A newer service can add fields to a reply. The API leaves out a field it
  does not know. The CLI and SDK releases that ship with Workflows show a field
  that they do not know as it was sent, without checking it. Never decide
  anything by such a field, and don't copy it into a request: requests,
  records and project files with an unknown field are refused. The CLI never
  uses one for its exit status, the end of a `--wait` or paging. Older
  versions of the CLI and SDKs refuse such a reply with `invalid_response`:
  upgrade them.
- A release whose policy or bindings have a field your version does not know,
  and a package manifest with one, are still refused with `invalid_response`,
  because a person approves exactly what a release grants.
- A call without a login, or without the permission for the route, is
  refused before it reaches Workflows: HTTP 401 and an `error` that names
  the permission, such as `unauthorized: missing permission workflow.exec`,
  with no `error_code` or `reason_code`.

| `error_code` | HTTP | What to do |
| --- | --- | --- |
| `invalid` | 400 | Fix the request |
| `denied` | 403 | The policy or your permissions do not allow it, or the workflow is paused or not active |
| `not_found` | 404 | The object does not exist, or its [retention](operations.md#find-and-inspect-runs) ended: 30 days after a run ends |
| `conflict` | 409 | The state or the revision changed, or the key was used with another request. Read it again. |
| `incomplete` | 409 | The data is not complete yet, or never will be |
| `outcome_unknown` | 409, 502 or 504 | The change may have happened. Read the state, then retry with the **same** idempotency key. |
| `unprocessable` | 422 | The request is well formed but cannot be applied |
| `budget_exceeded` | 429 | A run, event, queue or monthly limit was reached |
| `unavailable` | 502, 503 or 504 | Wait for `retry_after_ms` when it is there, then send the same request with the same idempotency key. Not with the reason `NOT_SUPPORTED`; see below. |

| `reason_code` | Meaning |
| --- | --- |
| `REQUEST_INVALID` | The request has a wrong or missing field |
| `INPUT_INVALID` | The inputs do not match the package's input schema, or a D&R rule's start lacks a value for its `key` (`field` is then `key`) |
| `KEY_REUSED` | The idempotency key was used with a different request |
| `REVISION_CHANGED`, `STATE_CHANGED` | The object changed, or its state does not allow this. What only stops something never gets `REVISION_CHANGED`: a cancel, a denial, a revocation and the drop of a held action take effect whatever revision you name. An approval, a clear and a send need the current one. |
| `NOT_FOUND` | No such object in this organization, or its retention ended. For the activation status of a workflow, `record` names the missing workflow or policy record, if you may read records of that kind. |
| `NOT_ALLOWED` | The caller or the policy does not allow this |
| `ACL_CONTENT_RESTRICTED` | The run is [restricted](operations.md#restricted-runs) by an `acl:` scope that the caller does not hold. `message` names the scopes. |
| `NOT_ACTIVE` | The workflow has no live release |
| `POLICY_PAUSED`, `POLICY_CHANGED` | The policy pauses the workflow, or no longer allows this for the run. With `field` `children.<alias>`, that [child workflow](language.md#subflow) is paused. For a decision, only an approval is refused for this, or for a lower limit (`LIMIT_REACHED`): a [denial is still accepted](operations.md#when-the-policy-changed-while-the-run-waited). |
| `CONNECTION_CHANGED` | The connection that the action uses, or its Secret, was changed, replaced, turned off or deleted after the run started, so the step can't go on. Deny it if it waits for an approval, and start the workflow again if it is still needed. See [When the connection changed while the run waited](operations.md#when-the-connection-changed-while-the-run-waited). |
| `TRIGGER_NOT_ALLOWED` | The policy or the package does not allow this kind of start, such as `allow_manual` |
| `RULE_NOT_ALLOWED`, `SOURCE_NOT_ALLOWED` | The rule is not in `dr_rules`, or its organization is not in `source_orgs` |
| `DECIDER_NOT_ALLOWED` | You may not decide this approval of a run, review this release, or send this held action: you aren't one of the `approvers` that the policy names, you voted already, or the platform can't tie the call to a user or an organization API key. For a run, `cannot_decide` says which, as in [Whether you may decide](operations.md#whether-you-may-decide). See [Who can decide](operations.md#who-can-decide) and [Who may approve an update](releases.md#who-may-approve-an-update). |
| `LIMIT_REACHED`, `QUEUE_FULL` | A limit or a queue is full. `field` names the limit and `message` has its value. |
| `CAPACITY_BUSY` | The service was too busy and did nothing. Send the same request again with the same idempotency key after `retry_after_ms`. |
| `REGION_PAUSED` | New work is paused in the region |
| `ENGINE_UNAVAILABLE` | Workflows did not answer: send the same request again. A start by a caller without `workflow_policy.get` also gets it in place of the real reason, and `message` names that permission: sending again does not help, so ask for the permission. A signed webhook start gets it without the name: a sender sends it again as for any [failed delivery](triggers.md#when-a-webhook-gets-no-success), and stops after a few tries. |
| `GRANT_EXCEEDED` | The live policy no longer grants something the release needs, such as an extension action in `extensions`. Write the policy with the grant. While an update [waits for its review](releases.md#while-an-update-waits-for-its-review), it can mean that the update takes away something that the version before needs: approve the update, or roll back. |
| `UNSUPPORTED_VERSION` | The environment that the live release was built for can no longer be run safely, and the region stopped running it on the date it [announced](operations.md#numbers). Rebuild the workflow and release it again. |
| `ENGINE_OLDER_THAN_PACKAGE` | The region runs an older engine than the one that built the package, such as after a rollback. Retry later: nothing needs a rebuild, and runs in progress wait. |
| `NEWER_ENGINE` | A newer engine than the region runs now wrote the run's state, such as before a rollback. A signal, an answer, a cancel or a settle of that run is refused, and nothing was done. Retry once the region runs that engine again. |
| `REVIEW_REQUIRED` | The release waits for a [review](releases.md#optional-review), and no version before it can run. Or the start uses something that only the waiting update allows, which `field` names. |
| `RELEASE_DENIED`, `RELEASE_REVOKED` | A reviewer denied the release, or it was revoked. Writing the same policy again does not help. |
| `WORKFLOW_STOPPED` | An [emergency stop](governance.md#emergency-stop) holds the workflow. Starts, signals and answers are refused, and nothing is kept for later. It ends when someone lifts the stop. |
| `NOT_SUPPORTED` | Comes with `unavailable` and 503. Nothing was done: the region cannot do this yet, such as a stop, `find` or the changes of a run. Sending the request again right away does not help; try again after the region was updated. `retryable: false` does not single it out, because a region that did not answer has it too: only `reason_code` tells them apart. |
| `STALE_REFERENCES` | A record that the release uses was deleted or disabled, or it changed in a way that [still needs a policy write](releases.md#when-to-write-the-policy-again), such as a recreated table. `remedy` says what helps, as in [the status](releases.md#check-activation-status): restore or enable the record, correct it, write the policy again, or publish the version again. If a table lost a column that the workflow uses, [add the column again](data.md#change-the-columns-of-a-table). A changed connection, Secret or `ai_agent` record needs no write: the next start makes a new release; with `require_review`, approve it. |
| `ORG_NOT_IN_REGION` | The region does not have the organization, or its deletion began |
| `POLICY_DISABLED` | The policy is turned off or has expired, so there is no current release. The activation status still shows the last one, and the release history still answers. A run's recording and its evidence can't be read either until the policy is on again; only someone who could read them otherwise gets this reason. |

A refused policy write has the [reasons for policies](releases.md#write-the-policy).
A refused read of run fields has [its own reasons](data.md#when-run-fields-are-unavailable).

#### Who sees the reason

Starting a run needs no permission to read the workflow. A caller who can
start it but not read it gets a general reason and sentence, which names the
missing permission: `workflow_policy.get`, or `workflow.get` when the inputs
are wrong.

```json
{
  "error_code": "denied",
  "reason_code": "NOT_ALLOWED",
  "message": "the workflow cannot be started or continued by this caller now; a caller with workflow_policy.get sees why",
  "retryable": false
}
```

The value of a limit needs `workflow_policy.get` on every request. The sender
of a signed webhook holds no permission, so it gets the general sentence too.
Problems with the request itself, such as a reused idempotency key, are
always explained.

#### Refused configuration writes

A write to a Workflows hive needs no header. The sentence is in `error`, the
key that Hive clients already read, and ends with the reason when there is
one:

```json
{
  "error_code": "invalid",
  "field": "queue.ttl_seconds",
  "retryable": false,
  "http_status": 400,
  "error": "queue.ttl_seconds must be a whole number from 300 to 604800"
}
```

A few rules are checked when the record is stored. Those answers have only
`error`, starting with `lc_error_code:INVALID`, and the text names the field.

## Python SDK

```python
import uuid

from limacharlie.client import Client
from limacharlie.sdk.organization import Organization
from limacharlie.sdk.workflows import Workflows, WorkflowsError

wf = Workflows(Organization(Client(oid="YOUR_OID", api_key="YOUR_API_KEY")))

receipt = wf.start_run(
    workflow="score-entity",
    inputs={"detect_id": "d1", "priority": 1},
    key="ws1",
    delay_seconds=900,
    idempotency_key=str(uuid.uuid4()),
)
print(receipt["outcome"])

for page in wf.pages("list_runs", workflow="score-entity", state="failed"):
    for run in page["items"]:
        print(run["run_id"], run["state"])

try:
    wf.rollback_policy("score-entity", back=1)
except WorkflowsError as err:
    print(err.error_code, err.reason_code, err.field, err.message)
```

`reason_code`, `field` and `message` are `None` when the service gave none.
After a failed rollback, `err.release_sha256` is the release it had chosen.

| Method | Use |
| --- | --- |
| `pages(operation, ...)` | Follow the cursor of any paged read, up to `max_pages` |
| `release_history(workflow)`, `rollback_policy(workflow, to=... or back=...)` | [Roll back](releases.md#roll-back) |
| `change_records(ops=[...], idempotency_key=...)` | Change [table records](data.md#change-records) |
| `list_reviews()` | One page of releases that wait for a review |
| `preview_revocation(selector=..., value=...)`, `list_revocations()` | [What a revocation would stop](governance.md#revocation), and one page of those in force |
| `list_record_uses(selector=..., value=...)` | [Which releases use a connection or a table](governance.md#stop-a-connection) |
| `get_item_labels(run_id=..., job_ids=[...])` | [The keys of map items](operations.md#find-one-job), for up to 100 jobs |
| `list_replays()` | One page of the [replays you created](testing.md#replay-recorded-observations) |
| `fleet_pages(workflow=..., package_sha256=...)` | [Fleet status](multi-org.md#check-the-fleet) |
| `usage_by_source(period, workflow=None)` | A month's usage with every source organization |

Local builds, digests and tests are in `limacharlie.workflow`; see
[Use the SDK](projects.md#use-the-sdk) and [Tests](testing.md#write-a-pytest-test).

## Go SDK

```go
package main

import (
    "context"
    "fmt"

    lc "github.com/refractionPOINT/go-limacharlie/limacharlie"
    wf "github.com/refractionPOINT/go-limacharlie/limacharlie/workflow"
)

func printFailedRuns(ctx context.Context, org *lc.Organization) error {
    in := wf.ListRunsRequest{Workflow: "score-entity", State: "failed", Limit: 100}
    return org.WorkflowListRunsPages(ctx, in, 20, func(page *wf.RunPage) error {
        for _, run := range page.Items {
            fmt.Println(run.RunID, run.State)
        }
        return nil
    })
}
```

Every paged read has a `...Pages` method like this one. `WorkflowRollback`,
`WorkflowUsageBySource` and `WorkflowFleetActivationsPages` match the Python
helpers. A refusal is a `*lc.WorkflowError` with `Code`, `Reason`, `Field`
and `Message`. When `lc.IsWorkflowOutcomeUnknown(err)` is true, read the
state before you send the same request again.

## AI assistants (MCP)

Where Workflows is turned on, the [MCP server](../../6-developer-guide/mcp-server.md)
offers four profiles. Elsewhere the tools and profiles do not exist.

| Profile | For | Can also change |
| --- | --- | --- |
| `workflows_readonly` | Status, releases, runs, run graphs, health and queues | Nothing |
| `workflows` | The same reads | Start, cancel and signal runs |
| `workflows_approval` | Runs and pending approvals | Approve or deny |
| `workflows_policy` | Status, releases and reviews | Roll back to a retained release |

- A profile limits the tools offered, not the permissions. To keep an
  assistant from approving, do not give its key `workflow.approve`.
- The tools do not return step values, table records or flag values. The one
  exception is `workflow_get_approval`, which shows the fields a person must
  see to decide.
- A refused call shows the reason, the field and the message, so the
  assistant can say what to change.
- The tools do not write, publish or review workflows. To have an AI agent
  write one, install the [Workflows skill](projects.md#build-a-workflow-with-the-assistant).
- A start, signal, decision or cancel is sent once. When the outcome is
  unknown, the tool says so and says how to check.
