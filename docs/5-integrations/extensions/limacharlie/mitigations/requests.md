# Mitigations: Requests and CLI

Every action of the Mitigations extension is an extension request to `ext-mitigation`. The web app, the `limacharlie mitigation` CLI and the API all send the same requests. They run with the caller's own credential, so a D&R response action cannot send them. This page lists each request, its parameters, the permissions it needs and the CLI command that sends it.

Every request needs `ext.request`; no request needs `ext.conf.get`. The permissions below are the caller's. See [Permissions](../mitigations.md#permissions). In an organization created before Mitigations was added to the roles, an admin grants the `mitigation.*` permissions first: see [Before you start: permissions](../mitigations.md#before-you-start-permissions).

Run `limacharlie mitigation <command> --help` for every flag. Every command takes `--oid`.

## Reading

| Request | CLI | Needs | Parameters |
| --- | --- | --- | --- |
| `status` | `status` | `mitigation.get` | `id` (hosts of one mitigation), `proposal_id` (one proposal, with its waves), `audit_id` (one audit's results), `state` or `states` (host states; `applied` is confirmed, `applied_not_confirmed` is apart; in `states`, `applied_partly` is apart too: applied and confirmed, but not counted as mitigated because [a partner is missing](records.md#mitigations-that-need-each-other) or the application can be reached around the web server), `monitor` (with `state: monitoring`: `in_window`, `clean`, `would_block`, `incomplete`, `promoting`, or `promotion_refused`), `hostname_prefix` (host names starting with it, in name order), `order: updated` (newest change first), `bucket` (`held` or `failed`, with `id`: the hosts the [Pipeline board](../mitigations.md#the-pipeline-board) counts there), `auto_excluded` (with `id`: the hosts automatic proposals will not propose again, with why, who and when), `limit` (default 100, at most 500), `cursor`. The answer's `ai.agent_health` reads the agent record and its secrets' metadata with `ai_agent.get` and `secret.get.mtd`; without them each check says `unknown`. |
| `proposals` | `proposals` | `mitigation.get` | `id`, `state` (`planned`, `awaiting_approval`, `approved`, `monitoring`, `halted`, `rejected`, `expired`, `superseded`, `done`), `auto_batch_id` (not with `id` or `state`), `limit` (1 to 200, default 50), `cursor` (valid only with the same `id` and `state`). Newest first; every proposal is reachable. |
| `exposure` | `exposure` | `mitigation.get` | `cve` or `id` (one is required), `limit` (default 100, at most 500), `cursor`. Each exposed host shows, per mitigation covering the CVE, whether the engine would act and why not. |
| `exposure_summary` | `exposure-summary` | `mitigation.get` | `filter` (`all`, `covered`, `uncovered`), `cve_prefix`, `cves` (at most 200), `platform` (`linux`, `windows`, `macos`), `ai_state` (`covered`, `needs_review`, `declined`, `patch_only`, `retrying`, `stuck`, `in_progress`, `queued`, `not_analyzed`), `limit` (1 to 200, default 50), `cursor` (valid only with the same filters). See [The CVE exposure overview](../mitigations.md#the-cve-exposure-overview). |
| `pipeline` | `pipeline` | `mitigation.get` | `stage` (`proposed`, `monitoring`, `canary`, `rolling_out`, `enforced`, `held`: one column, paged), `filter` (`kev`, `needs_you`), `id` (one mitigation's card; not with the others), `limit` (1 to 100, default 25), `cursor`. |
| `catalog` | `catalog` | `mitigation.get` | none. The records LimaCharlie ships, with their hashes. |
| `catalog_status` | `catalog-status` | `mitigation.get` | none. Each catalog record against the organization's: `new`, `update_available`, `current` or `edited`. |
| `authoring_kit` | `authoring-kit` | `mitigation.get` | `platform`. The [record format](records.md) as the validator sees it, with up to 3 catalog examples per action type. |
| `validate` | `validate` | `mitigation.get` | `record` (required), `id`. Checks a record without writing it. See [Records](records.md). |

## Acting on hosts

| Request | CLI | Needs | Parameters |
| --- | --- | --- | --- |
| `audit` | `audit` | `mitigation.set`, `mitigation.get`, `sensor.get` | `id` (an active mitigation) and `sids` (at most 50), both required; `enforcement: monitor` predicts a monitor apply. Asks each host what applying would change. Nothing changes on the host. |
| `propose` | `propose` | `mitigation.set`, `mitigation.get`, `sensor.get` | `id` (required, an active mitigation), `sids` (empty: every eligible exposed host), `canaries` (empty: hosts with `rollout.canary_tag`, else a 5% sample), `enforcement` (`monitor` or `enforce`; empty: the record's), `monitor_for` (`10m` to `30d`, monitor only), `note`, `dry_run` (create nothing; answer what the proposal would hold), `replaces` (a proposal of the same mitigation waiting for approval; it ends superseded), `exclude_sids` (with `replaces`, at most 200), `auto_excluded` (propose the hosts automatic proposals left out; at most 360 per call; not with `sids` or `replaces`; refused `over_capacity` above 20,000 exposed hosts), `in_scope` (only in an organization [without Vulnerability Reporting](../mitigations.md#without-vulnerability-reporting): every host of the record's platform that your `scope` selects; also needs `sensor.list`; at most 360 per call; not with `sids`, `replaces` or `auto_excluded`). |
| `approve` | `approve` | `mitigation.approve`, `mitigation.get`. Where sensors carry `acl:` tags, `sensor.get` lets the engine check each host's tags before tasking it; without it the task goes out and Reliable Tasking checks the scopes. | `proposal_id`, `hash` and `digest` (all required: the decision applies to exactly what was proposed), `note` (kept as the decision note), `enforcement: monitor` (approve an enforce proposal as a monitor rollout; `enforce` on a monitor proposal is refused: promote it). |
| `reject` | `reject` | `mitigation.approve` | `proposal_id`, `hash`, `digest` (all required), `note`. |
| `promote` | `promote` | `mitigation.approve`, `mitigation.get` | `proposal_id` and `hash` (required), `include` (`clean`, the default, or `all`: through the canary gate) or `sids` (at most 500, at once, without the gate), `note`, `expect_holds` (at most 10; see [AI review](ai-review.md#when-a-person-overrides-it)). |
| `remove` | `remove` | `mitigation.set` | `id` (required), `sids` or `all` (one is required), `accept_unconfirmed` (also end the wait of hosts whose removal waits for a reboot: they show removed, unconfirmed). |
| `test_monitor` | `test-monitor` | `mitigation.get`, `sensor.task` | `id` and `sids` (1 to 20), both required. Each monitoring host runs a harmless probe and reports it as a test. Only Linux `module_block` and TCP `net_port_deny` without `allow_from` have a probe; other types answer unavailable with why. See [Run a test](monitor.md#run-a-test). |
| `tick` | `tick` | `mitigation.set`, `mitigation.get`, `sensor.get` | none. Runs the organization's periodic passes (rollout waves, expiry, re-reads, removals) now instead of at the next scheduled run, every 30 minutes. At most once a minute per organization: a second call inside the minute answers `rate_limited` with the time left. While the scheduled run is in progress it answers `busy`. |

In an organization without Vulnerability Reporting, `propose` needs `sids` or `in_scope`: otherwise it is refused with `vuln_not_subscribed`. `exposure`, `exposure_summary`, `pipeline` and `audit` still answer, with a `problem` block (`code` and `message`) that says exposure data is missing, and `status` has a `vulnerability_reporting` block with `subscribed`, `warning` and what is `unavailable`.

A record with a web `query` condition is refused by `propose`, `approve` and `promote` with `query_condition_paused`. See [Query conditions are paused](web-path.md#query-conditions-are-paused).

The CLI's `approve`, `promote` and `remove` need `--confirm`. `propose` needs exactly one of `--sid`, `--all-exposed`, `--auto-excluded` or `--in-scope` (from CLI version 5.23.0), and `--confirm` with any of the last three unless `--dry-run` is set.

## AI agent

These requests belong to the features on [AI drafting](ai-drafting.md), [AI review](ai-review.md) and [AI check before approval](ai-precheck.md).

| Request | CLI | Needs | Parameters |
| --- | --- | --- | --- |
| `request_draft` | `request-draft` | `mitigation.set` | `cve` (required: a known-exploited CVE no record lists). Refused `no_agent` or `drafting_off` unless `ai.agent` is set and `ai.drafting.enabled` is true, and `covered` or `already_requested` when a record lists the CVE or a round is out. Counts against `ai.daily_drafts`; when the day's allowance is used, it waits (`rate_limited`). See [AI drafting](ai-drafting.md). |
| `request_precheck` | `request-precheck` | `mitigation.set` | `proposal_id` (required: a proposal waiting for approval). Refused `no_agent` or `precheck_off` unless `ai.agent` is set and `ai.precheck.enabled` is true. Counts against `ai.precheck.daily_prechecks`; when the day's allowance is used, the check waits for the next day. See [AI check before approval](ai-precheck.md#when-a-check-runs) for the other refusals. |
| `draft_outcome` | none | `mitigation.draft` or `mitigation.set` | `cve`, `round` and `outcome` (`drafted`, `no_mitigation`, `failed`) required; `record_id` (required with `drafted`), `summary` (at most 2,000 characters). Sent by the drafting agent, once per round. |
| `activate_own_draft` | none | `ext.request` only | `id` (required). Only from an AI session of the agent named in `ai.agent`, with `ai.capability: draft_and_activate`, for the draft that agent reported. |
| `review_outcome` | none | `mitigation.get` | `review_id`, `proposal_id` and `recommendation` (`hold`, `advance`, `narrow`) required; `culprits` (at most 50), `stuck_hosts` (at most 50), `summary` (at most 2,000 characters). Only from an AI session of the agent named in `ai.agent`. |
| `precheck_outcome` | none | `mitigation.get` | `precheck_id`, `proposal_id` and `recommendation` (`enforce`, `monitor_first`, `exclude_hosts`, `do_not_approve`) required; `hosts` (at most 200), `hosts_summary`, `evidence` (at most 10), `summary`. Only from an AI session of the agent named in `ai.agent` that the check was sent to. |

## CLI examples

```bash
# Which known-exploited CVEs your hosts have, and what covers them
limacharlie mitigation exposure-summary --filter uncovered --oid "$OID"

# See which catalog records are new or updated, and check your own record before writing it
limacharlie mitigation catalog-status --oid "$OID"
limacharlie mitigation validate --input-file record.yaml --id copy-fail-algif-aead --oid "$OID"

# Ask two hosts what it would change, then propose it to every exposed host
limacharlie mitigation audit --id copy-fail-algif-aead --sid "$SID1" --sid "$SID2" --oid "$OID"
limacharlie mitigation propose --id copy-fail-algif-aead --all-exposed --dry-run --oid "$OID"
limacharlie mitigation propose --id copy-fail-algif-aead --all-exposed --note "CVE-2026-31431 exposure" --confirm --oid "$OID"

# Approve it, follow it, and take it off two hosts
limacharlie mitigation proposals --id copy-fail-algif-aead --state awaiting_approval --oid "$OID"
limacharlie mitigation approve --proposal-id "$PID" --hash "$HASH" --digest "$DIGEST" --confirm --oid "$OID"
limacharlie mitigation status --proposal-id "$PID" --oid "$OID"
limacharlie mitigation remove --id copy-fail-algif-aead --sid "$SID1" --sid "$SID2" --confirm --oid "$OID"
```

Records themselves live in the `mitigation` hive. From version 5.20.0, the CLI has commands for them:

```bash
# Install a catalog record as a draft (or update it), then activate it
limacharlie mitigation catalog-install --id copy-fail-algif-aead --oid "$OID"
limacharlie mitigation record activate --key copy-fail-algif-aead --oid "$OID"

# List records, and write your own
limacharlie mitigation record list --oid "$OID"
limacharlie mitigation record set --key my-record --input-file record.yaml --enabled --oid "$OID"
```

`catalog-install` takes `--id` more than once and reports one result per id. It replaces a record you edited only with `--replace-edited`. `record activate` and `record deactivate` change only the record's `status`, and `activate` leaves a disabled record alone. With an older CLI, use `limacharlie hive` with `--hive-name mitigation`.
