---
description: Workflows (experimental) run ordered, declarative automation steps with approvals, started by a person, an API call, a D&R rule, a signed webhook, a schedule or another workflow.
---

# Workflows (experimental)

!!! warning "Experimental"
    Workflows is available to selected organizations during the experimental rollout. If your organization has no access, the API returns `404`, the CLI reports that Workflows is disabled, and the console may hide the page or show an availability message. Saving a rule with `start workflow` fails where the action is disabled. Behavior, limits and formats can change without notice and without backward compatibility. Do not depend on it for production response.

A workflow is a short, declarative list of steps: read data, transform it, wait for an approval or a signal, keep small records between runs, call a LimaCharlie action or an external HTTPS service, and branch on the results. No user code runs. Each run is durable: it survives restarts, waits and approvals without holding a worker, and records an ordered history.

## How it fits together

A workflow is two [Hive](../../7-administration/config-hive/index.md) records with the same name, a slug matching `^[a-z][a-z0-9_-]{0,63}$`:

| Record | Hive | Holds | Written by |
| --- | --- | --- | --- |
| Source | `workflow` | `{"source": "<definition as JSON text>"}`, optionally with `revisions` | An author (`workflow.set`) |
| Policy | `workflow_policy` | The `sha256` of the exact source it approves, and everything the workflow may do | A reviewer (`workflow_policy.set`) |

Optional Hives hold records that several workflows can share. Each record is named by a slug.

| Hive | Holds | Written by |
| --- | --- | --- |
| `workflow_connection` | A [shared connection](governance.md#shared-connections): a host, `hive://secret/` references and the credential kind | A reviewer (`workflow_policy.set`) |
| `workflow_table` | The columns and record lifetime of a [shared table](data.md#shared-tables) | A reviewer (`workflow_policy.set`) |
| `workflow_library` | [Team tests](governance.md#team-tests), [templates](governance.md#team-library) and editor layouts | An author (`workflow.set`) |
| `workflow_fleet`, `workflow_delegation` | [Fleets and grants](multi-org.md#set-up-access-as-code) for multi-organization workflows | A reviewer (`workflow_policy.set`) |

The split is deliberate:

- Writing a source never changes what the workflow can reach or which key it acts as. A changed source does not run until a policy writer pins its new digest.
- The policy pins the SHA-256 of the source's exact bytes, final newline included. Reformatting the JSON changes the digest.
- Everything the policy leaves out is denied: who can start it, which D&R rules, which HTTP hosts, which extension actions and which credentials.
- Credentials never appear in a source. Steps name a policy **connection** or use the policy **identity**, both stored as `hive://secret/<name>` references. A targeted step names a role whose identity stays in the target organization.

Read [Write a workflow](language.md) for the definition format, [Actions and connectors](actions.md) for what a step can call, the [connector catalog](connectors.md) for vendor actions, [Triggers](triggers.md) for the ways a run starts, and [Runs and operations](operations.md) for run states, approvals, signals, recovery, reviews and rollback. [People, AI and private actions](requests.md) covers questions to people, AI answers and reads from your own network. [Run data and shared tables](data.md) covers inspection, previews and shared records. [Governance and team libraries](governance.md) covers release gates, start limits, monitors, shared connections and team tests. [Multiple organizations](multi-org.md) covers acting in other organizations in the same region through grants each of them owns. Start with the [Quickstart](quickstart.md) or [manage workflows as code](governance.md#manage-workflows-as-code).

## Capabilities

This guide describes the beta console and [LimaCharlie CLI 5.19.0](https://pypi.org/project/limacharlie/). Console navigation and editor controls may differ in older releases. Use `limacharlie workflow --help` to explore commands or see the [CLI reference](https://github.com/refractionPOINT/python-limacharlie/blob/master/doc/cli/workflows.md) for examples and file formats.

Regions can run different versions of this experimental service. `GET /catalog` returns a `capabilities` list; check it before using one of these features, and treat a feature it does not list as unavailable.

| Capability | Feature |
| --- | --- |
| `signals` | [`signal` steps](language.md#signal) |
| `tables` | [`table` steps](language.md#tables) |
| `approval_quorum` | [Multiple approvals](language.md#approval-quorum) |
| `settled` | [`parallel` with a settled join](language.md#parallel) |
| `recovery` | [Recover a failed run](operations.md#recover-a-failed-run) |
| `operations` | [Operations summary](operations.md#operations-summary) |
| `impact` | [Try sample inputs](operations.md#try-sample-inputs-before-a-change) |
| `draft_reads` | [Test a draft with live reads](operations.md#test-a-draft-with-live-reads) |
| `reviews` | [Source reviews](operations.md#review-a-source-before-approval) |
| `connection_check` | [Check a connection](actions.md#check-a-connection) |
| `contextual_launch` | [Start from a selected item](triggers.md#start-from-a-selected-item) |
| `inspection` | [Inspect run fields](data.md#inspect-run-fields) |
| `preview_read` | [Preview one read](data.md#preview-one-read) |
| `records` | [Shared tables](data.md#shared-tables) |
| `governance` | [Release gates and start limits](governance.md#release-gates) |
| `run_budgets` | [Monthly run limits](governance.md#monthly-run-limits) |
| `monitoring` | [Monitors](governance.md#monitors) |
| `shared_connections` | [Shared connections](governance.md#shared-connections) |
| `team_library` | [Team tests and templates](governance.md#team-library) |
| `private_actions` | [Private actions](requests.md#private-actions) |
| `requests` | [Questions to people](requests.md#questions-to-people) |
| `ai_answers` | [AI answers](requests.md#ai-answers) |
| `history` | [Test a change against past detections](operations.md#test-a-change-against-past-detections) |
| `multi_org` | [Multiple organizations](multi-org.md) |

The pages describe these as API calls, with paths relative to `https://api.limacharlie.io/v1/workflows/{oid}`.

## Permissions

No role preset includes Workflows permissions. Grant them explicitly to users and API keys.

| Permission | Allows |
| --- | --- |
| `workflow.get`, `workflow.set`, `workflow.del` | Read, write and delete sources. `workflow.get` reads reviews, and with `workflow.set` comments on them. `workflow.set` also allows the catalog, validate, simulate, impact and import calls. Replaying a run requires both `workflow.set` and `workflow.run.get`. |
| `workflow.get.mtd` | List workflows and team library entries |
| `workflow.set.mtd` | Enable or disable a source record |
| `workflow_policy.get`, `workflow_policy.set`, `workflow_policy.del` | Read, write and delete policies |
| `workflow_policy.get.mtd` | List policies, shared connections and table schemas |
| `workflow_policy.set.mtd` | Enable or disable a policy record |
| `workflow.exec` | Start runs through the API or console. A D&R rule that starts a workflow also needs its writer to hold it. With `workflow.run.get`, send signals. |
| `workflow.run.get` | List and read runs, and read the operations summary |
| `workflow.approve` | Approve or deny a pending approval (also needs `workflow.run.get`). With `workflow.run.get` and `workflow.exec`, recover a failed run. |
| `workflow.cancel` | Cancel a run |

A policy writer who binds an `identity`, a connection secret or a `webhook_secret` must also be able to read that secret. Deciding a review needs `workflow.get` and `workflow_policy.set`. Checking a connection needs `workflow_policy.get`, `workflow_policy.set` and `secret.get`.

The shared Hives reuse these permissions: `workflow_connection`, `workflow_table`, `workflow_fleet` and `workflow_delegation` take the `workflow_policy.*` permissions, and `workflow_library` takes the `workflow.*` permissions. The newer calls combine them:

| Call | Needs |
| --- | --- |
| [Inspect a run](data.md#inspect-run-fields) | `workflow.run.get`, `workflow.get`, `workflow_policy.get`, `workflow_policy.set` |
| [Preview a read](data.md#preview-one-read) | `workflow.get`, `workflow.set`, `workflow_policy.get`, `workflow_policy.set`, `workflow.exec`, `secret.get` |
| [List shared table records](data.md#list-records) | `workflow.run.get`, `workflow_policy.get`, `workflow_policy.set` |
| [Change a shared table record](data.md#change-a-record) | The same, plus `workflow.exec` |
| [Reconcile an unknown write](operations.md#reconcile-an-unknown-write) | `workflow.run.get`, `workflow.exec`, `workflow.approve` |
| [Read monthly usage](governance.md#read-usage) | `workflow.run.get` |
| [Change a monthly limit](governance.md#change-a-limit) | `workflow.run.get`, `workflow_policy.get`, `workflow_policy.set` |
| [List monitor alerts](governance.md#monitors) | `workflow.run.get` |

A policy writer who adds a grant to a shared connection, a shared table or an AI agent must be able to read that record, and for a shared connection each secret it names. Removing a grant needs no such access.

## Limits

| Item | Limit |
| --- | --- |
| Steps per definition | 1 to 64 |
| Source size | 128 KiB per source; 512 KiB for the source and all kept revisions together |
| Kept revisions | 10 earlier sources |
| Run inputs | 64 KiB |
| One action's output | 128 KiB, or 256 KiB for a fleet summary |
| Values accumulated by a run | 512 KiB |
| `map` and `filter` | 256 items |
| `foreach` | 64 items, run one after another |
| `parallel` | 2 to 8 branches |
| `wait`, `signal` and `approval` timeout | 1 to 86,400 seconds |
| Signal data | 64 KiB |
| Required approvals | 1 to 5 |
| Table key and value | 512 bytes and 64 KiB |
| Table record lifetime | 1 to 2,592,000 seconds (30 days) |
| Impact request | 32 samples, 1 MiB |
| Operations summary | 5,000 most recent runs |
| Review events | 100 per source digest, 2,000 per organization per day, kept 90 days |
| Action timeout | 25 seconds by default; `timeout_seconds` 1 to 25 on an action step |
| Policy connections | 16, inline and shared together |
| Launch contexts | 1 to 6 per source |
| Inspection | 60 to 604,800 seconds (7 days) from run creation; 1 to 64 fields |
| Shared tables | 1 to 32 columns; record lifetime 60 to 2,592,000 seconds; 16 table grants per policy |
| Shared table records | Key 512 bytes, value 64 KiB, 50 records per page |
| Start limits | `max_active` 1 to 1,000; `max_starts_per_hour` 1 to 10,000 |
| Team library record | 256 KiB of content; 32 test cases |
| AI answers | 16 agents per policy; `ai_max_budget_usd` up to 100; `ai_max_steps` 1 to 16; `ai.ask` timeout 60 to 86,400 seconds |
| Private actions | 16 per policy |
| Monitor alerts | 100 per answer |
| Run and history retention | Ended runs and their history can be deleted 30 days after they end |

## Current limitations

- **No code steps.** There is no script, formula or free-form template step. Use [expressions](language.md#expressions) for computed values.
- **Fixed connector list.** Only the [connectors](actions.md#connectors) in the catalog are available. Other services are reached with [HTTP steps](actions.md#http-steps).
- **Public HTTPS only.** HTTP steps reach public DNS names on port 443 with a valid certificate. No IP addresses, private networks, custom ports, proxies or redirects. To read from a service inside your network, run a [private action](requests.md#private-actions) runner there. Nothing in LimaCharlie can connect into your network.
- **Feedback is notification only.** `feedback.*` actions send to a `case` destination, and [request notifications](requests.md#notifications) only link to the console. A chat reply cannot resume a run or decide an approval. People answer in the console or through the API.
- **Signals need a LimaCharlie credential.** An outside system cannot signal a run with a webhook signature.
- **Tables are not a database.** Records are small and expire within 30 days. A workflow's own tables can only be reached by key. [Shared tables](data.md#shared-tables) can be listed page by page, but have no query language.
- **Subflows do not nest.** A child workflow cannot itself contain a `subflow` step.
- **Scoped Hive records are refused.** Store sources and policies in the organization, not in a scoped record.

## Migrating from another automation tool

The console and CLI can convert an exported story JSON into a draft source when the story uses only features Workflows can represent. The report groups unsupported features so you can review them together. Any blocking issue prevents draft creation. See [Import a story export](operations.md#import-a-story-export) for what converts.

Review the import report for unsupported formulas, actions with multiple parents and calls to other stories. Rebuild those steps explicitly. Bind credentials through [policy connections](actions.md#connections). Configure [signed webhook delivery](triggers.md#signed-webhooks) separately and review any converted schedule before enabling it. Importing creates no records or credentials.
