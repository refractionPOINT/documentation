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
| Read or decide an approval | `POST /runs/{run_id}/approvals/{approval_id}`, `POST /runs/{run_id}/decision` | `workflow.run.get`, `workflow.approve` |
| Read activation status | `GET /activations/{workflow}`, `POST /activations/search` | `workflow_policy.get` |
| Read release history | `POST /releases/history` | `workflow_policy.get` |
| Read health and key queues | `GET /health/{workflow}`, `POST /health/search`, `POST /queues/search` | `workflow.run.get` |
| Read table records | `POST /records/search` | `workflow_policy.get` |
| Change table records | `POST /records/change` | `workflow_policy.get`, `workflow_policy.set` |
| Read usage | `POST /usage` | `workflow_policy.get` |

`limacharlie workflow schema TYPE` prints the exact fields of any request or
response, for example `StartRunRequest` or `RunGraph`.

### Pages

Send the `cursor` of one page to get the next. A page can be short or empty
and still have a cursor: only a missing cursor ends the list. `limit` is 1
to 100. A run graph's cursor stays valid for at least 10 minutes. After that
the request is refused with `invalid`: start again from the first page.

### Response sizes

| Response | At most |
| --- | --- |
| Approval detail, inspected run fields, read sample | 1 MiB |
| Build report, release details | 512 KiB per page |
| One value from `run io` | 64 KiB, cut and marked when longer |
| Lists | 2 MiB per page |

The API can add up to 4 KiB around a response, so allow for that when you
set a limit in your own client.

### Errors

An error has an `error_code` and `retryable`, and sometimes
`retry_after_ms`. A refused policy write also has the
[reason and the field](releases.md#write-the-policy).

| `error_code` | HTTP | What to do |
| --- | --- | --- |
| `invalid` | 400 | Fix the request |
| `denied` | 403 | Check the permissions |
| `not_found` | 404 | The object does not exist, or its retention ended |
| `conflict` | 409 | The state changed, or the workflow is paused or not active. Read it again. |
| `incomplete` | 409 | The data is not complete yet, or never will be |
| `outcome_unknown` | 409, 502 or 504 | The change may have happened. Read the state, then retry with the **same** idempotency key. |
| `unprocessable` | 422 | The request is well formed but cannot be applied |
| `budget_exceeded` | 429 | A run, event, queue or monthly limit was reached |
| `unavailable` | 503 | Wait for `retry_after_ms`, then send the same request with the same idempotency key |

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
    print(err.error_code, err.reason_code, err.release_sha256)
```

| Method | Use |
| --- | --- |
| `pages(operation, ...)` | Follow the cursor of any paged read, up to `max_pages` |
| `release_history(workflow)`, `rollback_policy(workflow, to=... or back=...)` | [Roll back](releases.md#roll-back) |
| `change_records(ops=[...], idempotency_key=...)` | Change [table records](data.md#change-records) |
| `list_reviews()` | One page of releases that wait for a review |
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
helpers. When `lc.IsWorkflowOutcomeUnknown(err)` is true, read the state
before you send the same request again.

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
- The tools do not write, publish or review workflows. To have an AI agent
  write one, install the [Workflows skill](projects.md#build-a-workflow-with-the-assistant).
- A start, signal, decision or cancel is sent once. When the outcome is
  unknown, the tool says so and says how to check.
