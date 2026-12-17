---
description: See selected Workflows run values with opt-in inspection, preview one approved read, and keep typed records in shared tables that workflows and people can list and change.
---

# Run data and shared tables

!!! warning "Experimental"
    Workflows is available to selected organizations during the experimental rollout. See [Workflows](index.md).

Run history, traces, replays and the operations summary never contain inputs or outputs. When people need to see some values, a policy writer chooses them explicitly. You can inspect named fields of a run, preview one approved read, or work with shared tables of typed records. To check a draft against real data with your own access instead, see [Test a draft with live reads](operations.md#test-a-draft-with-live-reads).

API paths on this page are relative to `https://api.limacharlie.io/v1/workflows/{oid}` and take a JWT in `Authorization: Bearer`. None of these calls is retried for you, and their answers are never cached.

## Inspect run fields

Run `limacharlie workflow run inspect RUN_ID` during the inspection window. Handle the returned values as live data.

In the editor, open **Governance** to choose the fields and inspection window. Use **Preview** to try one eligible read from the approved version.

Changing inspection settings blocks active runs of that workflow at their next step. It also ends inspection of earlier completed runs whose window is still open. Review the **Active runs will be blocked** warning before saving; the new settings do not enable or extend inspection for earlier runs.

To see actual values, open the run in **Runs** and choose **Show fields** before the window closes. The console keeps the returned values in memory. Select **Hide values** to clear them before you leave the run or the window closes. You may see only some fields. A snapshot can't tell you which retry or loop iteration produced a value. To compare permitted values, enter another run ID under **Compare with another run** and select **Compare**. Both inspection windows must still be open.

**Save as test case** copies selected data into this browser. Never save personal data or secrets. The copy stays in local storage for this site after the inspection window closes. To remove it, open **Test**, find the case in its suite and choose **Delete case**. Clearing site data also removes other local suites. Fill in any missing inputs before testing.

Inspection is off by default. To turn it on for a workflow, its policy names the exact fields people may see and for how long:

```json
{
  "inspect_seconds": 86400,
  "inspect_fields": ["input.sid", "lookup.info.hostname", "lookup.info.plat", "user.status", "tickets.items.0.id"]
}
```

- `inspect_seconds` is 60 to 604,800 (7 days), counted from each run's creation. Set both fields or neither.
- `inspect_fields` holds 1 to 64 dotted paths. Each starts with `input` or a step ID, followed by field names (slugs) or zero-based array positions, with up to 16 parts of up to 64 bytes each.
- Only a value that is a string, number, boolean or `null` is shown. A path that ends at an object or array, or that does not exist in the run, is left out.
- Paths whose names suggest credentials or raw transport data, such as `token`, `secret`, `password`, `authorization`, `cookie`, `session`, `body`, `headers` or `raw`, are never shown. Neither are strings that look like credentials or URLs, or strings over 2 KiB.

Read the fields of one run:

```http
POST /runs/{run_id}/inspect
{}
```

```json
{
  "run_id": "<run_id>",
  "workflow": "inventory",
  "sha256": "<approved digest>",
  "expires_at": "2026-01-16T17:42:10Z",
  "fields": {"input.sid": "<sensor id>", "lookup.info.hostname": "web-01", "lookup.info.plat": "linux"}
}
```

- It needs `workflow.run.get`, `workflow.get`, `workflow_policy.get` and `workflow_policy.set`.
- `fields` maps each path to its value. Any field can be missing, so never assume all are present.
- Inspection requires the same approved digest, inspection settings and permissions as at the start of the run. Changes to the owner, monitor, review or test requirements, pause setting and start limits do not end inspection.
- After `expires_at`, the run's fields cannot be read, even if the run is still kept.
- This is the only call that returns values from a run. History, traces, the operations summary and replays still hold none.

### When run fields are unavailable

Field inspection applies to the run as a whole. Selecting another node does not change whether the run's values may be inspected. A completed run can have no inspectable fields; that does not mean its steps failed.

The **Inspect fields** section above the canvas shows any refusal once. If you can edit the policy, **Inspection settings for later runs** opens **Governance**. **Check again** retries the read without changing the policy.

- **Inspection was not enabled:** the policy saved with this run did not allow inspection. In **Governance**, a policy writer can choose exact fields and an inspection window for future runs. Changing the policy does not enable inspection for an older run. Cross-organization child runs do not support field inspection.
- **The inspection window expired:** the window starts when the run is created, not when you open it. Retaining run history does not extend this window.
- **Authorization changed:** inspection was enabled, but the current policy or authority no longer permits this run's fields to be shown. A policy writer should review the change; the console does not restore permissions automatically.
- **The reason is unavailable:** an older service may return a generic refusal. This does not establish that the viewer is missing a permission. Check inspection setup and your access with a policy writer.

Inspection requires the permissions listed above. Even when inspection succeeds, a selected node can have no visible fields: only explicitly allowed scalar paths that exist and pass the data protections are returned.

## Preview one read

For the example below, `limacharlie workflow preview inventory --source-file inventory.json --step lookup --inputs-file inputs.json --environment live` contacts the live service. Use the exact approved file and supply the declared inputs in `inputs.json`.

A preview runs one read step of the approved source once, with inputs you supply, and returns its inspection fields. Use it to check that a lookup returns what you expect before you rely on it. No run is created and nothing is stored. A preview uses the policy's identity or connection credential. A [draft live read](operations.md#test-a-draft-with-live-reads) instead uses your own access on an unapproved draft.

```http
POST /preview
{"workflow": "inventory", "sha256": "<approved digest>", "step": "lookup",
 "inputs": {"sid": "<sensor id>"}, "environment": "live"}
```

```json
{"workflow": "inventory", "step": "lookup", "sha256": "<approved digest>",
 "fields": {"lookup.info.hostname": "web-01"}}
```

| Field | Rules |
| --- | --- |
| `workflow`, `sha256` | The workflow and the digest its policy approves now. Another digest is refused. |
| `step` | A top-level `sensor.get`, read-only `lc` or read-only `connector` step |
| `inputs` | All of the workflow's declared inputs, up to 64 KiB |
| `environment` | `live` uses the connection's credential. `test` uses the separate `test_secret` of a [shared connection](governance.md#shared-connections). |

- It needs `workflow.get`, `workflow.set`, `workflow_policy.get`, `workflow_policy.set`, `workflow.exec` and `secret.get`. It counts against the same rate limit as run starts.
- The policy must allow manual starts, have [inspection](#inspect-run-fields) turned on and name at least one field of that step. Only those fields come back.
- The step and every step before it must be an unconditional read or `transform` without `on_error`. The step's arguments can use only inputs and literals, not other steps' outputs.
- HTTP steps, writes, tables, `parallel`, `foreach`, `subflow` and AI steps cannot be previewed. A paused workflow, or one whose [release gates](governance.md#release-gates) are not met, cannot be previewed either.
- `test` works only on a `connector` step whose connection is a shared connection with a `test_secret`. The test credential must differ from the live one and is sent to the same host.
- A preview really calls the service or vendor. Use `test` when the vendor offers a test tenant.

## Shared tables

A shared table holds typed records that several workflows and people can use, for example a list of hosts already handled or analyst-approved exceptions. Each table is a `workflow_table` record that declares its columns and how long records live:

```json
{"columns": {"host": "string", "first_seen": "timestamp", "count": "number",
             "case": "case", "handled": "boolean"},
 "ttl_seconds": 604800}
```

Create the example schema with `limacharlie workflow table set handled-hosts --column host=string --column first_seen=timestamp --column count=number --column case=case --column handled=boolean --ttl-seconds 604800`.

| Column type | Value |
| --- | --- |
| `string` | Printable text up to 2 KiB. URLs and strings that look like credentials are refused. |
| `number`, `boolean` | A JSON number or boolean |
| `timestamp` | An RFC 3339 time as a string, such as `2026-01-15T17:42:10Z` |
| `detection`, `case` | A detection or case ID as a string |
| `run` | A workflow run ID: 64 lowercase hex characters |

- A table has 1 to 32 columns. Column names are slugs, and names that suggest credentials are refused.
- `ttl_seconds` is 60 to 2,592,000 (30 days). Each record expires at most this long after it is written.
- Every record holds every column, with no other field.
- Writing a `workflow_table` record needs `workflow_policy.set`. Rows are stored in your organization's region.

A policy grants a workflow access to a table:

```json
{"tables": {"handled-hosts": "write", "exceptions": "read"}}
```

`write` includes `read`. A policy has up to 16 grants.

### Use a shared table in a step

Name the table as `shared.<name>` in a [`table` step](language.md#tables). Shared tables take `get`, `put` and `delete`:

```json
{"id": "seen", "use": "table", "action": "get",
 "with": {"table": "shared.handled-hosts", "key": "$input.hostname"}},
{"id": "remember", "use": "table", "action": "put",
 "with": {"table": "shared.handled-hosts", "key": "$input.hostname", "ttl_seconds": 86400,
          "value": {"host": "$input.hostname", "first_seen": "$input.time", "count": 1,
                    "case": "$open.case_id", "handled": true}}}
```

- `get` returns `{"found": false}` or `{"found": true, "value": {...}}`. `put` returns `{"stored": true}`, and `delete` returns `{"deleted": true}` or `false`.
- A `put` value must match the table's columns. Its `ttl_seconds` must not exceed the table's. A value that does not match fails the run with reason `invalid_table_value`, and nothing is written.
- A start is refused when the policy does not grant the table, or grants only `read` to a source that writes it.
- A workflow's own tables (names without `shared.`) are unchanged and stay private to that workflow.

### List records

!!! warning "Check duplicate handling before changing columns"
    A workflow that uses a table to remember handled hosts can treat an incompatible row as a new host and repeat a write, such as opening a ticket. Pause dependent workflows, let active runs finish and prepare the replacement values before changing columns. Replace the rows and verify the duplicate check before resuming.

Open **Workflows** → **Tools** → **Tables** and choose a table. If you add, remove or retype a column, some existing rows may no longer match. The console labels those rows **Previous schema**. Their key, expiration and `etag` remain available, with an empty `value` object. A workflow reading such a row gets `found: false`. Replace it with a complete row using the current columns, delete it with the current `etag`, or let it expire.

```http
POST /records/search
{"table": "handled-hosts"}
```

```json
{
  "rows": [
    {"key": "web-01", "value": {"host": "web-01", "first_seen": "2026-01-15T17:42:10Z", "count": 1,
                                "case": "<case id>", "handled": true},
     "expires_at": "2026-01-16T17:42:10Z", "etag": "<etag>"}
  ],
  "cursor": "<cursor>"
}
```

- It needs `workflow.run.get`, `workflow_policy.get` and `workflow_policy.set`.
- A page holds up to 50 records, in an order that is stable but not meaningful. When `cursor` is present, send it back for the next page. Expired records are never returned.
- There is no filter or sort on the server. To filter, sort, count or export, read every page first. A filter over one page covers only that page.

### Change a record

Use `limacharlie workflow records search handled-hosts --all` to find records and their versions. Create a row with `limacharlie workflow records put handled-hosts --key example --value-file row.json`. To replace it, add `--etag` with the version you read. To delete that version, use `limacharlie workflow records delete handled-hosts --key example --etag ETAG --confirm`.

```http
POST /records/change
{"table": "handled-hosts", "key": "web-01", "action": "put",
 "value": {"host": "web-01", "first_seen": "2026-01-15T17:42:10Z", "count": 2,
           "case": "<case id>", "handled": true},
 "etag": "<etag from the search>"}
```

```json
{"changed": true}
```

- It needs `workflow.run.get`, `workflow_policy.get`, `workflow_policy.set` and `workflow.exec`, and has its own rate limit.
- `key` is printable text of 1 to 512 bytes. Keys that look like credentials or URLs are refused.
- `put` without `etag` creates a record and fails if one exists. With `etag`, it replaces exactly that version. A record written by people lives for the table's full `ttl_seconds`.
- `delete` needs the record's `etag` and takes no `value`.
- A wrong or stale `etag` is a conflict (`409`). Search again and retry with the new `etag`.
