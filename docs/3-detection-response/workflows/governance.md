---
description: Every workflow policy field, grants versus live controls, optional review, revocation, admission and monthly limits, monitors and shared resources.
---

# Governance

The `workflow_policy` record decides what a workflow may do. It has two kinds
of fields:

- **Grants** are part of the release. Changing one freezes a new release, which
  needs a new review when `require_review` is on.
- **Live controls** apply at once to new admissions and never create a
  release or a review.

Writing access to a policy is the authority to grant what it grants, so give
`workflow_policy.set` only to the people, keys and repositories that should
hold it.

## Policy fields

### Selection

| Field | Meaning |
| --- | --- |
| `version` | `3` |
| `package_sha256` | The package to run. It must match the `workflow` draft, or a [retained release](releases.md#roll-back). |
| `profile` | The draft's profile to use |
| `profile_sha256` | The digest of that profile; see [Compute the digests offline](releases.md#compute-the-digests-offline) |
| `require_review` | `true` holds each new release until a second identity with `workflow.approve` approves it. Default `false`. |

### Grants

| Field | Grants |
| --- | --- |
| `allow_manual`, `allow_schedule`, `allow_subflow` | Starts from the API, the package's schedule, or a parent workflow |
| `dr_rules` | D&R rules that may start the workflow, as `namespace.rule`, such as `general.my-rule`. A bare name means the `general` namespace. |
| `webhook_secret` | `hive://secret/<name>`: the Secret that signs [webhook](triggers.md#signed-webhooks) starts |
| `tables` | `{record: read \| write}`, by the name of the `workflow_table` record, for each table the profile binds |
| `operations` | Operation versions the workflow may call, such as `cases.create@1` |
| `shared_connections` | `{alias: record}`: the `workflow_connection` records the operations may use; see [Connections](actions.md#connections) |
| `connections` | Inline connections. Every operation refuses them today: use `shared_connections`. |
| `http_hosts` | Exact hostnames a connection may reach |
| `targets` | Other organizations the workflow may act in, each with its own identity |
| `identity` | `hive://secret/<name>`: the identity used for native operations in this organization |
| `extensions` | Extension actions the workflow may use, such as `ext-cases/create_case` |
| `private_actions` | Reserved for [private actions](requests.md#private-actions). No effect yet. |
| `ai_agents`, `ai_max_steps`, `ai_max_budget_usd` | Reserved for [AI answers](requests.md#ai-answers). No effect yet. |
| `activity_classes` | Resource classes activities may use: `small`, `standard`, `large`. List the class of every activity in the package. There is no default. |
| `capture` | What evidence is kept, and for how long; see [Run data](data.md#capture-evidence-deliberately) |
| `inspect_seconds` | How long after a run begins its data can be inspected, 60 to 604,800. Needs `inspect_fields` or `inspect_step_values`. |
| `inspect_fields` | The fields that can be inspected. Needs `inspect_seconds`. |
| `inspect_step_values` | Lets `run io` and the canvas show each step's input and output. Needs `inspect_seconds`; see [Step values](data.md#step-values) |
| `limits` | Per-run resource limits; see below |

The policy must grant everything the package uses. If something is missing,
the write is refused with `GRANT_EXCEEDED`, and the message names it. The
writer also needs access to the Secrets, connections and tables the policy
references.

These bounds apply when you write the record:

| Item | Bound |
| --- | --- |
| Whole policy record | 1 MiB |
| `dr_rules` | 256 |
| `tables`, `ai_agents` | 16 each |
| `connections` and `shared_connections` | 16 together |
| `http_hosts`, `extensions` | 64 each |
| `inspect_fields` | 64. Each has at least two parts separated by a dot, and none can name a credential or a raw body. |
| `capture.fields` | 1 to 256 |
| `capture.retention_seconds` | 60 to 2,592,000 |
| `ai_agents`, `ai_max_steps`, `ai_max_budget_usd` | Set all three or none. 1 to 16 steps, and more than 0 up to 100 USD. |

### Live controls

| Field | Bound | Default |
| --- | --- | --- |
| `paused` | `true` refuses new starts and keyed events | `false` |
| `max_active` | 1 to 50,000 | the regional ceiling, 50,000 |
| `max_starts_per_hour` | 1 to 1,000,000 | none |
| `max_events_per_hour` | 1 to 5,000,000 | none |
| `max_events_per_source_hour` | 1 to 1,000,000 | none |
| `source_orgs` | up to 10,000 organization IDs | none |
| `queue.max_per_key` | 1 to 10,000 | 1,000 |
| `queue.max_total` | 1 to 1,000,000 | 100,000 |
| `queue.ttl_seconds` | 300 to 604,800 | 86,400 |
| `keep_releases` | 1 to 100 | 10 |
| `max_start_delay_seconds` | 0 to 21,600: how late a D&R start may still [begin](triggers.md#when-a-start-cant-begin-at-once). 0 refuses every late start. | 7,200 |
| `owner` | who is responsible, shown with monitor alerts: 1 to 128 bytes, with no control characters or outer spaces | none |
| `monitor` | see [Monitors and health thresholds](#monitors-and-health-thresholds) | off |

"None" means the policy sets no bound of its own. The regional ceilings and
the monthly run limits still apply.

Resuming a paused workflow, raising a limit or adding a source organization
lets more run with the policy's credentials. That write needs the same read
access to the referenced Secrets, connections and tables as a new grant.
Pausing or lowering a limit needs only `workflow_policy.set`.

## Review

Review is optional. With `require_review`, a frozen release is
`awaiting_review` until a user or API key with `workflow.approve`, other
than the author of the policy, approves it. A user and their API keys count
as one person, an organization API key is its own person, and a release
whose author is unknown cannot be approved. A denial or revocation sticks to
the release, and writing the same policy again cannot clear it. See
[Optional review](releases.md#optional-review).

Review the release, not a source label: the package and profile, the
resolved Secret and connection references, the operations and hosts, the
child releases, the capture settings and the limits.

## Revocation

Revoke to stop a workflow in an emergency. The releases that the revocation
covers show `revoked`, new runs are refused, and runs that already started end
as `blocked` with `authorization_revoked` at their next step. A Python step
that was just starting may still start within 2 seconds of the revocation.
Reads it asks for after the revocation are refused, and it is normally
stopped within 5 seconds, or about 14 when the platform cannot reach it. A request that was
already sent cannot be recalled: check it and
[reconcile it](operations.md#reconcile-an-unknown-write).

A revocation names one scope. Previewing, revoking, listing and clearing need
only `workflow.revoke`, as a user or with an API key.

| `--selector` | `--value` | Covers |
| --- | --- | --- |
| `workflow` | The workflow's name | Every release of the workflow |
| `artifact` | An `artifact_sha256` | Every release that uses this build |
| `bindings` | A `bindings_sha256` | Every release with these exact bindings |
| `org` | The organization ID | Every workflow of the organization |

A release is covered too when a child workflow it pins, at any depth, is.
`workflow release get` shows both digests.

### Preview a revocation

A preview shows what a revocation would stop. It changes nothing.

```bash
limacharlie --oid "$OID" workflow policy preview-revocation \
  --selector workflow --value score-entity
```

| Field | Meaning |
| --- | --- |
| `affected_workflows`, `affected_releases`, `active_runs` | Totals for the whole scope, not for the page. `active_runs` does not count runs in `needs_resolution`. |
| `items` | The releases covered, also ones that are no longer live. `via_child` names the child workflow that a release is covered through. |
| `incomplete` | The organization has more than a preview reads, so the totals are lower bounds |
| `denied` | Whether the scope is revoked now |
| `generation` | What the next `revoke` or `clear` of this scope needs. `0` if it was never revoked. |

### Revoke and clear

Send the `generation` of the preview. If someone changed the scope in the
meantime, the request is refused: preview again.

```bash
limacharlie --oid "$OID" workflow policy revoke \
  --selector workflow --value score-entity --reason "TICKET-123" \
  --expected-generation "$GENERATION" --idempotency-key "$KEY"
```

`policy revocations` lists the revocations in force, the latest change first,
with who made each one and why. Clear one with its `revocation_id` and
`generation`:

```bash
limacharlie --oid "$OID" workflow policy revocations
limacharlie --oid "$OID" workflow policy clear --revocation-id "$REVOCATION_ID" \
  --reason "TICKET-123 resolved" --expected-generation "$GENERATION" --idempotency-key "$KEY"
```

Clearing does not bring a release back by itself:
[write the policy again](releases.md#when-to-write-the-policy-again) or, when
the policy requires review, approve the release again. Runs that started before
the revocation stay stopped: start new ones.

In the console, open **Tools** and select **Revoke**, or select **Revoke** on
a workflow or a release. The page lists the active revocations, shows what a
new one affects, and asks for a reason before you confirm.

### Stop a connection

No revocation names a connection. To stop everything that uses a shared
connection, such as `okta`, disable its `workflow_connection` record. To see
what that stops, preview it with the GUID of the record. You need
`workflow_policy.get` or `workflow_policy.get.mtd` to read the GUID,
`workflow.revoke` for the preview, and `workflow_policy.set` or
`workflow_policy.set.mtd` to disable the record:

```bash
CONNECTION_GUID=$(limacharlie --oid "$OID" --output json \
  api 'hive/workflow_connection/{oid}/okta/mtd' | jq -r .sys_mtd.guid)
limacharlie --oid "$OID" workflow policy preview-revocation \
  --selector connection --value "$CONNECTION_GUID"
limacharlie --oid "$OID" hive disable --hive-name workflow_connection --key okta
```

This preview has no `generation`. It does not list a release made before the
connection's `host`, `kind`, `header` or `secret` last changed, because that
release cannot use the connection any more.

A table works the same way. Preview it with `--selector table` and the GUID of
its `workflow_table` record to see the retained releases bound to it,
directly or through a child they pin. No revocation names a table either.

Once the record is disabled, new runs of these workflows are refused with
`STALE_REFERENCES`. Running runs and their child runs are refused when they next
use the connection. A `w.read` or `w.effect` step then ends as `blocked`. An
activity whose `ctx.read` is refused ends as `failed` with `user_error`.

Enable the record to allow its use again, with no new review. In the console,
open **Tools**, select **Connections** and open the connection: the page shows
what **Disable connection** affects.

## Run limits

The policy's `limits` bound each run: `run_seconds` (1 to 2,592,000),
`max_logical_operations` (1 to 4,096), `max_parallel_jobs` (1 to 16),
`max_activity_attempts` (1 to 4), `provider_calls`, `ai_tokens`, and the
decimal strings `cpu_ms`, `memory_mib_ms`, `storage_bytes` and
`egress_bytes`. Every member is at least 1; omit one to inherit the
platform cap. The catalog and the activity's resource class set further hard
bounds. Waits for people or callbacks belong in the flow, not in an
activity that holds a sandbox open.

**A run ends after 24 hours by default.** Set `run_seconds`, up to 30 days,
when a flow waits longer than that for a person, a signal or a timer.
The time counts from when the run begins. For a [delayed
start](triggers.md#keyed-starts), that is when the delay ends or a `flush`
ends it early, so the delay is not part of `run_seconds`. The inspect window,
capture retention and `slow_seconds` count from the same moment.

A policy that sets `cost_micros` in `limits` is refused: cost limits are not
available yet.

## Admission

`max_active`, `max_starts_per_hour` and the event limits are separate from
per-run limits and from monthly budgets. A start over a limit is refused
with `budget_exceeded` (HTTP 429), and a `workflow_limit_reached`
[health event](operations.md#health-events) names the limit;
a keyed event at `max_active` waits as a pending key instead.

A [child run](language.md#subflow) is admitted like any other run. It counts
toward the child workflow's own `max_active` and `max_starts_per_hour`, and
toward the monthly run limits.

When many starts arrive together, a manual start can return HTTP 503 with
`error_code: unavailable`, `retryable: true` and `retry_after_ms`. Wait at
least that long and send the same request with the **same idempotency
key**. A timeout or an `outcome_unknown` response can mean the start
committed, so check before acting. A new key can create a second run.

## Monthly run limits

Read `GET /budgets?period=YYYY-MM` for the organization's limit, or add
`workflow` for one workflow (`limacharlie workflow budget get --period
YYYY-MM [--workflow NAME]`). The period is a UTC calendar month. Both
limits must allow a new start.

An unconfigured scope has revision `"0"` and limit `"0"`, with its current
usage. A configured zero limit at a nonzero revision blocks new starts.
Change a limit with `budget set`, the observed expected revision and a new
idempotency key. Counters are decimal strings: never round them through
floating point. Counts are usage, not invoices.

### Usage by source organization

```bash
limacharlie --oid "$OID" workflow usage --period 2026-12
limacharlie --oid "$OID" workflow usage --period 2026-12 --workflow score-entity --by source
```

`usage` needs `workflow_policy.get`. It returns the month's runs and
resource use. Its `cost_micros` is always `0` and has no unit: it is not a
cost. `--by source` adds the runs and events of every organization
that sent work, and reads all the pages. To read one page at a time, add
`--limit` (1 to 100) and then `--cursor`.

## Monitors and health thresholds

The `monitor` object sets alerts for one workflow. Each alert also emits a
`workflow_monitor_alert` health event.

| Field | Alert when |
| --- | --- |
| `failures` | A run fails. A failure that a [handler](failures.md) caught sends nothing. |
| `approvals` | A run starts to wait for an approval. Sent to `channel` only, and live: changing it needs no new release. See [Tell people an approval waits](requests.md#tell-people-an-approval-waits). |
| `silence_seconds` (300 to 2,592,000) | No run started for this long |
| `slow_seconds` (1 to 86,400) | A run takes longer than this |
| `volume_per_hour` (1 to 1,000,000) | This many runs started in the current hour |
| `backlog_runs` (1 to 1,000,000) | Active runs, waiting runs and pending keys add up to this |
| `queue_depth` (1 to 1,000,000) | This many keyed events are queued |
| `lag_seconds` (10 to 86,400) | The oldest due step or pending key is this old |
| `channel` | Also send alerts to this [Feedback](../../5-integrations/extensions/limacharlie/feedback.md) channel. The policy also needs `identity`, and `ext-feedback/send_notification` in `extensions`. |

The platform checks `backlog_runs`, `queue_depth` and `lag_seconds` every 5
minutes while none is reached, and every minute while one is. `window_s` in
the event is the time since the previous check. A policy write changes the
thresholds within seconds. Reaching one emits `workflow_backlog`, `workflow_queue_full` (with
`reason: queue_depth`) or `workflow_lag` once. Going back under emits
`workflow_backlog_cleared`, `workflow_limit_cleared` (with
`limit: queue_full` and `reason: queue_depth`) or `workflow_lag_cleared`
once. Set them to hear about a backlog before a limit refuses work. Failures and limit hits are reported without any monitor
setting. See [Health events](operations.md#health-events).

## Shared connections

`workflow_connection` records hold connection descriptors separately from
source. Credential values stay in Secrets. You can give the Secret a new value
at any time: the next read or write uses it.
[Whoever can change that Secret](actions.md#who-the-workflow-acts-as) decides
which account the workflows act as. After you change the connection's
`host`, `kind`, `header` or `secret`, or recreate the connection or its Secret,
[write the policy again](releases.md#when-to-write-the-policy-again).

## Team library

The optional `workflow_library` Hive holds non-secret authoring material,
such as project templates and suite references. A library item grants
nothing. Validate generated or imported code and include it in the package.

## Manage it as code

Keep projects, locks and tests in Git, and render the `workflow`,
`workflow_policy` and `workflow_table` records in CI. Any Hive writer
deploys them. See [Multiple organizations](multi-org.md).
