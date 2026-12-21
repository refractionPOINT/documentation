---
description: Control retained observations, inspection and evidence, and keep shared state and live flags in workflow tables.
---

# Run data and shared tables

Keep operational status, inspection and replay evidence distinct. A run's history
records what happened, but retaining provider values requires an explicit policy.
Only collect the fields needed for diagnosis, review or reproducible tests.

## Inspect run fields

`POST /runs/{run_id}/inspect` requires `workflow.run.get`,
`workflow_policy.get` and `workflow.evidence.get`. The response identifies the
run, workflow, artifact, permitted fields and expiry. Inspect values only within
that scope and lifetime.

Inspection is decided from the run's approved settings together with current
authority. Changing a policy later does not reconstruct past values or reopen an
expired window. Do not infer availability from the current draft or policy.

### When run fields are unavailable

| Reason | Meaning |
| --- | --- |
| `inspection_disabled` | The run did not enable inspection |
| `inspection_expired` | Its inspection window ended |
| `authorization_revoked` | Current authority no longer permits the inspection |
| Missing or unknown reason | The service did not provide a recognized cause |

Do not label an unexplained refusal as a missing user permission. Reading a run's
history and reading its values are different rights. An older service can return
a refusal without the optional reason code.

## Capture evidence deliberately

Declare `capture_fields` at the top level of `workflow.toml` before building.
Select a subset in the policy's `capture.fields` and set `retention_seconds`
and `required` inside `capture`. Set `inspect_fields` and `inspect_seconds`
separately to allow inspection. For a package that declares
`capture_fields = ["input.flag"]`, this policy keeps the flag for an hour
and lets authorized users inspect it for an hour:

```yaml
capture:
  fields: [input.flag]
  retention_seconds: 3600
  required: true
inspect_fields: [input.flag]
inspect_seconds: 3600
```

Selectors are checked against the package and catalog. Activity logs
require the explicit `activity.log` selector; they are not automatically retained.

Omitting capture does not mean capture everything. Required evidence can prevent
work from advancing if the evidence cannot be retained or its authority is lost.
Collecting fewer fields can protect privacy, but can also make a later replay
incomplete. Test that tradeoff before activating the release.

Capture cannot create provider receipt guarantees. Minimal operational receipts
and user-readable replay observations serve different purposes.

## Read, export and delete evidence

Search or read captures with `workflow.evidence.get`. Export additionally needs
`workflow.evidence.export`; deletion needs `workflow.evidence.del`. Exports use
an authenticated status request and bounded chunk reads, not a permanent public
link.

Verify offsets, total size and the complete content digest when downloading.
Authority and expiry are checked again while reading. Protect downloaded files:
deleting a hosted capture cannot recall copies already exported.

Deletion prevents subsequent evidence reads and replay use. A retained deletion
marker can return `denied` until physical retention removes it; do not require an
immediate `404` to establish that access was removed.

For replay state meanings and evidence matching, see [Tests and replay](testing.md).

## Preview one read

A preview requires explicit consent and an active release, read alias and
binding. It uses current permissions, can consume provider quota and can reveal
private values. It is separate from offline testing.

A draft-read session pins the operator, the `workflow` draft and the active release. A sample
is limited to the same reviewed operation, resource and projection. Close a
session when finished. It cannot turn an arbitrary URL or new read into an
approved operation.

## Step values

With `inspect_step_values: true` in the policy, `run io` and the run canvas
show each step's input and output, each up to 64 KiB, while the run is
inside its `inspect_seconds` window. The caller needs `workflow.run.get`
and `workflow.evidence.get`. `inspect_step_values` is a grant, so turning
it on is a new release. Without it, the values stay out of the API and the
response says why. See [The canvas](operations.md#the-canvas).

## Shared tables

A table is a small key-value store that flows read and write, and that
operators can change. Each table is a `workflow_table` Hive record, so its
definition deploys with the rest of your IaC. Its records are not Hive
records: they change at run time.

```yaml
hives:
  workflow_table:
    score-entity-scores:
      data:
        columns: {score: number, last_seen: timestamp}
        ttl_seconds: 604800
        ttl_from: write
      usr_mtd:
        enabled: true
```

| Field | Bound | Meaning |
| --- | --- | --- |
| `columns` | 1 to 32 columns of type `string`, `number`, `boolean`, `timestamp`, `detection`, `case` or `run` | Types are enforced and unknown columns refused. Any column can be absent from a record. |
| `ttl_seconds` | `0`, or 60 to 31,536,000. Default 604,800 (7 days). | How long a record lives without being written. `0` means it never expires. |
| `ttl_from` | `write` (default) or `create` | `write` restarts the TTL on every write. `create` keeps the first expiry. |
| `max_records` | 1 to 10,000 | Required when `ttl_seconds` is `0`, refused otherwise |

Every table expires its records unless it is a bounded configuration table.
On a full bounded table, a write that would add a key returns a
`table_full` conflict; nothing is evicted silently. Records are at most
8 KiB. A TTL or `max_records` change applies on the next write. Changing
`columns` starts a fresh, empty table, and the old records expire. Then
[write the policy again](releases.md#when-to-write-the-policy-again) of each
workflow that uses the table.

A flow uses a table through an alias: see [Tables](language.md#tables).
Reading needs the policy grant `tables: {record-name: read}`, writing needs
`write`. A flow's writes commit with the step, exactly once.

### Read records

```bash
limacharlie --oid "$OID" workflow records get --table score-entity-scores --key ws1
limacharlie --oid "$OID" workflow records list --table score-entity-scores
```

Both need `workflow_policy.get`. `POST /records/search` takes the table, an
optional key, a cursor and a limit. Follow the cursor; a page is not a
frozen snapshot. A record of a never-expiring table has no `expires_at_ms`.

### Change records

```bash
limacharlie --oid "$OID" workflow records put --table score-entity-scores --key ws1 --set score=3
limacharlie --oid "$OID" workflow records merge --table score-entity-scores --key ws1 --set last_seen=1767225600000
limacharlie --oid "$OID" workflow records incr --table counters --key scored --column n --by 1
limacharlie --oid "$OID" workflow records delete --table score-entity-scores --key ws1 --if-etag "$ETAG"
```

Changes need `workflow_policy.get` and `workflow_policy.set`. `--set
COLUMN=VALUE` parses the value as JSON when it can (`true`, `5`) and as a
string otherwise; `--value-file` takes the whole value. `--if-etag` and
`--if-absent` make the write conditional. A failed condition writes nothing
and exits with status 4 and the `conflicts`. Each change prints its
idempotency key: reuse it with `--idempotency-key` if the outcome was
uncertain.

`POST /records/change` applies an atomic batch of 1 to 32 operations over
at most 4 tables, each `(table, key)` once:

```json
{
  "idempotency_key": "flip-2026-12-20-01",
  "ops": [
    {"table": "score-entity-flags", "key": "flags", "op": "merge", "value": {"shadow": false}},
    {"table": "counters", "key": "flips", "op": "incr", "column": "n", "by": 1}
  ]
}
```

| Field | Use |
| --- | --- |
| `op` | `put` (replace), `merge` (shallow upsert), `incr` (add `by` to the number `column`, creating the record when absent) or `delete` |
| `value` | The record for `put`, the fields for `merge` |
| `if_etag`, `if_absent` | Preconditions, never both |
| `ttl_seconds` | 60 up to the table's TTL, to shorten this record's life. Refused on a never-expiring table. |

The result is `{ok, results, conflicts}`. Each result has the operation's
new `etag`, value and action (`put`, `merge`, `incr`, `delete` or `noop`).
If any precondition fails, nothing is written and `ok` is `false`, with
each conflict's reason: `etag_mismatch`, `exists`, `absent` or
`table_full`. A schema or type error refuses the whole request. In Python,
`Workflows(org).change_records(ops=[...], idempotency_key=...)` sends the
same batch.

## Flags and live configuration

Configuration that must be reviewed and frozen with the release goes in the
profile's `config`. Configuration that operators flip at run time goes in a
table. A flip is one records write: it is audited, needs
`workflow_policy.set`, and is not a release, so it needs no review.

Use a bounded, never-expiring table so a flag cannot silently expire:

```yaml
hives:
  workflow_table:
    score-entity-flags:
      data:
        columns: {shadow: boolean, threshold: number}
        ttl_seconds: 0
        max_records: 64
      usr_mtd:
        enabled: true
```

Bind it in the profile (`tables: {runtime_config: score-entity-flags}`),
declare `runtime_config = "read"` in `workflow.toml`, grant
`tables: {score-entity-flags: read}` in the policy, and read it with
[`w.flags`](language.md#flags). Flip a flag:

```bash
limacharlie --oid "$OID" workflow records merge --table score-entity-flags --key flags --set shadow=true
```

The next `w.flags` call sees the new value. Runs record the value they
read, so a replay uses the same one. In the console, the workflow's
**Flags** tab shows the same record.

For several organizations, keep per-organization flag values out of Git:
they are run-time state. Put the table definition in Git, and flip values
with the CLI or API.
