---
description: Workflows (experimental) run ordered, declarative automation steps with approvals, started by a person, an API call, a D&R rule, a signed webhook, a schedule or another workflow.
---

# Workflows (experimental)

!!! warning "Experimental"
    Workflows is an experimental feature. It is enabled per region and per organization, and is not available everywhere. Where it is off, the API answers `404`, the CLI reports that the feature is not enabled, and the console does not show the **Workflows** page. Behavior, limits and formats can change without notice and without backward compatibility. Do not depend on it for production response.

A workflow is a short, declarative list of steps: read data, transform it, ask a person for approval, call a LimaCharlie action or an external HTTPS service, and branch on the results. No user code runs. Each run is durable: it survives restarts, waits and approvals without holding a worker, and records an ordered history.

## How it fits together

A workflow is two [Hive](../../7-administration/config-hive/index.md) records with the same name, a slug matching `^[a-z][a-z0-9_-]{0,63}$`:

| Record | Hive | Holds | Written by |
| --- | --- | --- | --- |
| Source | `workflow` | `{"source": "<definition as JSON text>"}`, optionally with `revisions` | An author (`workflow.set`) |
| Policy | `workflow_policy` | The `sha256` of the exact source it approves, and everything the workflow may do | A reviewer (`workflow_policy.set`) |

The split is deliberate:

- Writing a source never changes what the workflow can reach or which key it acts as. A changed source does not run until a policy writer pins its new digest.
- The policy pins the SHA-256 of the source's exact bytes, final newline included. Reformatting the JSON changes the digest.
- Everything the policy leaves out is denied: who can start it, which D&R rules, which HTTP hosts, which extension actions and which credentials.
- Credentials never appear in a source. Steps name a policy **connection** or use the policy **identity**, both stored as `hive://secret/<name>` references.

Read [Write a workflow](language.md) for the definition format, [Actions and connectors](actions.md) for what a step can call, [Triggers](triggers.md) for the ways a run starts, and [Runs and operations](operations.md) for run states, approvals, replay and rollback. Start with the [Quickstart](quickstart.md).

## Permissions

No role preset includes Workflows permissions. Grant them explicitly to users and API keys.

| Permission | Allows |
| --- | --- |
| `workflow.get`, `workflow.set`, `workflow.del` | Read, write and delete sources. `workflow.set` also allows the catalog, validate, simulate, import and replay calls. |
| `workflow.set.mtd` | Enable or disable a source record |
| `workflow_policy.get`, `workflow_policy.set`, `workflow_policy.del` | Read, write and delete policies |
| `workflow_policy.set.mtd` | Enable or disable a policy record |
| `workflow.exec` | Start runs through the API or console. A D&R rule that starts a workflow also needs its writer to hold it. |
| `workflow.run.get` | List and read runs |
| `workflow.approve` | Approve or deny a pending approval (also needs `workflow.run.get`) |
| `workflow.cancel` | Cancel a run |

A policy writer who binds an `identity`, a connection secret or a `webhook_secret` must also be able to read that secret.

## Limits

| Item | Limit |
| --- | --- |
| Steps per definition | 1 to 64 |
| Source size | 128 KiB per source; 512 KiB for the source and all kept revisions together |
| Kept revisions | 10 earlier sources |
| Run inputs | 64 KiB |
| One action's output | 128 KiB |
| Values accumulated by a run | 512 KiB |
| `map` and `filter` | 256 items |
| `foreach` | 64 items, run one after another |
| `parallel` | 2 to 8 branches |
| `wait` and `approval` timeout | 1 to 86,400 seconds |
| Action timeout | 25 seconds by default; `timeout_seconds` 1 to 25 on an action step |
| Policy connections | 16 |
| Run and history retention | Ended runs and their history can be deleted 30 days after they end |

## Current limitations

- **No code steps.** There is no script, formula or free-form template step. Use [expressions](language.md#expressions) for computed values.
- **Fixed connector list.** Only the [connectors](actions.md#connectors) in the catalog are available. Other services are reached with [HTTP steps](actions.md#http-steps).
- **Public HTTPS only.** HTTP steps reach public DNS names on port 443 with a valid certificate. No IP addresses, private networks, custom ports, proxies or redirects.
- **Feedback is notification only.** `feedback.*` actions send to a `case` destination. A Feedback answer cannot resume a run; use an `approval` step for decisions.
- **Subflows do not nest.** A child workflow cannot itself contain a `subflow` step.
- **Scoped Hive records are refused.** Store sources and policies in the organization, not in a scoped record.

## Migrating from another automation tool

The console and CLI can convert an exported story JSON into a draft source when the story uses only features Workflows can represent. The report groups unsupported features so you can review them together. Any blocking issue prevents draft creation. See [Import a story export](operations.md#import-a-story-export) for what converts.

Review the import report for unsupported formulas, actions with multiple parents and calls to other stories. Rebuild those steps explicitly. Bind credentials through [policy connections](actions.md#connections). Configure [signed webhook delivery](triggers.md#signed-webhooks) separately and review any converted schedule before enabling it. Importing creates no records or credentials.
