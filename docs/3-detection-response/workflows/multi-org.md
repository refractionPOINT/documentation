---
description: Run Workflows across several organizations in the same region - targeted steps, remote workflows and fleet runs, authorized by grants each target organization owns.
---

# Multiple organizations

!!! warning "Experimental"
    Multi-organization workflows are available only where the [catalog](index.md#capabilities) lists the `multi_org` capability, and only between organizations in the same region. Workflows is available to selected organizations during the experimental rollout. See [Workflows](index.md).

A workflow in one organization, the **controller**, can act in other organizations, the **targets**. A service provider can search a customer's users, open a case in a customer's organization, or run the same hunt across hundreds of tenants from one workflow, with one approval.

No credential is shared. Each target keeps its own API key in its own [secret](../../7-administration/config-hive/secrets.md) and decides, in a record it owns, which controller workflows may use that key and for which actions. The controller never reads the key. A workflow without the `organization` field behaves exactly as before.

## How it fits together

Access needs a record on each side. Neither side alone grants anything.

| Where | Record | Holds | Written with |
| --- | --- | --- | --- |
| Controller | `workflow_fleet/<fleet>` | A named list of target organization IDs | `workflow_policy.set` |
| Controller | `workflow_policy/<workflow>`, field `fleets` | Which fleets and roles this workflow may use | `workflow_policy.set` |
| Target | `workflow_delegation/<role>` | Which controller and workflows may act here, which actions, as which local key, and which local workflows they may start | `workflow_policy.set` plus read access to referenced local policies, secrets, connections, tables, AI agents and fleets |

A **role** is the name of a grant in the target, such as `investigate` or `respond`. A connection to a target is the pair (target organization ID, role). The same role name in two targets refers to two separate grants, each written by its own organization.

There are three ways to act in a target:

| Step | Does | Data returned to the controller |
| --- | --- | --- |
| A [targeted step](#targeted-steps) | Runs one `lc`, `sensor.*` or `extension` action in one target, as the target's key | The action's output |
| [`remote_workflow`](#remote-workflows) | Starts one of the target's own approved workflows and waits for it to end | Organization ID, run ID, final state and reason |
| [`for_each_org`](#fleet-runs) | Runs one approved workflow once per organization in a fleet | Only per-organization states and counts |

Use a targeted step when the controller needs the result, such as an investigation that combines answers from one customer. Use `remote_workflow` or `for_each_org` when the work and its data should stay in each target.

## Set up access as code

Every record is an ordinary [Hive](../../7-administration/config-hive/index.md) record, so it can be enabled, disabled, given an expiry and replaced with an etag like any other. Records are strict JSON: unknown fields, `null`, duplicate keys and wrong types are refused. Names are slugs matching `^[a-z][a-z0-9_-]{0,63}$`. Organization IDs are lowercase UUIDs.

These Hives are never included by sync's `--all` or `--all-available`. With LimaCharlie CLI 5.22.0 or later, select `--hive-workflow-fleet` in the controller and `--hive-workflow-delegation` in the target. Apply the fleet before the controller policy and the delegation after the local policies and resources it uses. The examples below use the individual record commands.

### 1. In each target: store a key and grant a role

Keep separate keys for investigation and response. Store them in the target's secrets as `soc-investigate` and `soc-respond`. Give each key only the permissions its actions need.

Save the read-only grant as `investigate.json`.

```json
{
  "source_oid": "11111111-1111-4111-8111-111111111111",
  "workflows": ["customer-triage"],
  "identity": "hive://secret/soc-investigate",
  "actions": ["lc.entity.search", "sensor.get"]
}
```

Save the response grant as `respond.json`. The fleet example searches for a user before opening a case, so this role needs both actions.

```json
{
  "source_oid": "11111111-1111-4111-8111-111111111111",
  "workflows": ["customer-triage", "user-sweep"],
  "identity": "hive://secret/soc-respond",
  "actions": ["lc.entity.search", "lc.case.create"],
  "remote_workflows": {"contain-host": "<digest of contain-host approved in this organization>"}
}
```

| Field | Required | Meaning |
| --- | --- | --- |
| `source_oid` | Yes | The controller organization. It cannot be the target itself. |
| `workflows` | Yes | 1 to 64 controller workflow names that may use this role |
| `actions` | No | 1 to 128 exact action names the controller may run here, as this organization's key |
| `identity` | With `actions` | A `hive://secret/<name>` reference to a secret in this organization holding the key the actions run as |
| `remote_workflows` | No | 1 to 64 workflows of this organization that the controller may start, each mapped to the exact digest it may start |

A grant needs `actions`, `remote_workflows` or both. Action names:

| Name | Allows |
| --- | --- |
| `lc.<action>` | A [LimaCharlie action](actions.md#limacharlie-actions), for example `lc.entity.search`. Extension-backed actions use the same form, for example `lc.case.create`. |
| `sensor.get`, `sensor.verify`, `sensor.isolate` | The [sensor steps](actions.md#sensors-and-isolation) |
| `extension:<extension>/<action>` | An [extension action](actions.md#extension-actions), for example `extension:ext-cases/create_case` |

Lists have no wildcards. For a [fleet run](#fleet-runs) in delegated mode, list the coordinating workflow (`user-sweep`) in `workflows`. The reusable workflow (`user-hunt`) runs under that grant. Listing it separately would authorize it to act as a controller too.

The grant adds no permission. Every action still runs with exactly the permissions of the target's key, and extension actions still need the target's subscription. Creating, widening, re-enabling or extending a grant that names an `identity` requires read access to that secret. You can still narrow or disable the grant without secret access.

For a remote grant, publish the target workflow and its policy first. The person granting access must be able to read each enabled local policy in `remote_workflows` and its secrets, including those in shared connections. The writer also needs read access to the enabled connections, tables, AI agents and fleets the policy references. A remote-only grant needs no separate `identity`. At dispatch the engine also checks the approved digest and `allow_subflow`.

Replace the digest placeholder with the approved SHA-256, or omit `remote_workflows` for an actions-only role. Use the same file for customers that have the same local secret name and approved revision. Run this command with a list of customer organization IDs, one per line.

```sh
(
  while IFS= read -r oid || [ -n "$oid" ]; do
    [ -n "$oid" ] || continue
    for role in investigate respond; do
      limacharlie --oid "$oid" workflow delegation set "$role" --file "$role.json" </dev/null || exit 1
    done
  done < customers.txt
)
```

This creates new records only. For an existing role, read it first with `limacharlie workflow delegation get ROLE` in the target and pass the returned `--etag` to replace it. If you need to stop access immediately, run `limacharlie workflow delegation disable respond` in that target. This leaves the grant in place for review.

### 2. In the controller: name a fleet

```json
{"oids": ["22222222-2222-4222-8222-222222222222", "33333333-3333-4333-8333-333333333333"]}
```

```sh
limacharlie workflow fleet set customers --oid 22222222-2222-4222-8222-222222222222 --oid 33333333-3333-4333-8333-333333333333
```

- `oids` holds 1 to 2,000 unique organization IDs, never the controller's own.
- A fleet is an explicit list. To start from an [Organization Group](../../7-administration/access/user-access.md#access-via-organization-groups), preview the membership with `limacharlie workflow fleet import-group customers --group GROUP_ID --dry-run`. To apply the snapshot, omit `--dry-run` and supply the existing fleet’s `--etag` when replacing it. The record is a snapshot: adding an organization to the group later changes nothing, and group membership never grants access by itself.
- Adding organizations is checked again like any change that widens access. A running fleet run never picks up new members, and an organization removed from the fleet is refused at its next dispatch.

### 3. In the controller: allow a workflow to use the fleet

Add `fleets` to the workflow's policy, mapping each fleet to the roles the workflow may use:

```json
{
  "sha256": "<approved digest of customer-triage>",
  "allow_manual": true,
  "fleets": {"customers": ["investigate", "respond"]}
}
```

- At most 32 fleets, each with 1 to 32 unique roles.
- Adding a fleet or a role needs read access to the enabled fleet record. Removing one does not.
- `fleets` belongs only in the policy. A source that holds it at its top level is refused.
- Nothing enables access automatically. A workflow can act in a target only when the policy names the fleet and role, the fleet lists the target, and the target's grant names this controller and workflow.

## Targeted steps

A top-level `lc`, `sensor.get`, `sensor.verify`, `sensor.isolate` or `extension` step can carry `organization`. The step then runs in that target as the target's key, and its output returns to the controller like any other step's output.

This workflow finds a user in a customer's organization and, after a person approves, opens a case there:

```json
{
  "schema": 1,
  "inputs": {"customer": "string", "user": "string"},
  "steps": [
    {"id": "find", "use": "lc", "action": "entity.search",
     "organization": {"fleet": "customers", "role": "investigate", "oid": "$input.customer"},
     "with": {"q": "$input.user", "kind": "user"}},
    {"id": "approve", "use": "approval", "timeout_seconds": 3600},
    {"id": "open_case", "use": "lc", "action": "case.create",
     "organization": {"fleet": "customers", "role": "respond", "oid": "$input.customer"},
     "with": {"summary": "Review suspicious activity for a user"}}
  ]
}
```

- `fleet`, `role` and `oid` are all required. Only `oid` may be a reference, to an input or an earlier output. The fleet, role, action and any digest or secret are always literal, so a reviewer sees them in the approved source.
- The target must be in the fleet, the policy must allow the fleet and role, and the target's grant must name this workflow and the action. These are checked again before every dispatch.
- Every targeted write needs an unconditional `approval` step immediately before it. The pending approval shows the target organization ID, the role and the fleet. Existing [protected action](actions.md#actions-that-need-approval) rules still apply.
- `sensor.isolate` and its `sensor.verify`, and a bulk email preview and its execute, must name the same target.
- Targeted steps are allowed only at the top level, not inside `foreach`, `parallel` or a subflow.

## Remote workflows

A `remote_workflow` step starts one of the target's own workflows and waits for it to end. The target's workflow runs entirely in the target, with the target's own policy, key, connections and approvals:

```json
{"id": "contain", "use": "remote_workflow",
 "organization": {"fleet": "customers", "role": "respond", "oid": "$input.customer"},
 "workflow": "contain-host", "sha256": "<digest approved in the target>",
 "with": {"sid": "$input.sid"}}
```

- An unconditional `approval` step must come immediately before it.
- In the target, `contain-host` must have a policy with `allow_subflow: true` approving exactly that digest, and the `respond` grant must map `contain-host` to the same digest in `remote_workflows`.
- The output contains `oid`, `run_id`, `state` and `reason`. Check the returned state before continuing because a target run can fail. Nothing the target's run read or produced comes back.
- The target's run cannot itself start another remote workflow. There are no delegation chains.

## Fleet runs

A `for_each_org` step runs one approved workflow once in each selected organization of a fleet. This coordinating workflow, `user-sweep`, asks for one approval and then runs `user-hunt` in each customer:

```json
{
  "schema": 1,
  "inputs": {"user": "string"},
  "steps": [
    {"id": "approve", "use": "approval", "timeout_seconds": 3600},
    {"id": "scan", "use": "for_each_org",
     "organization": {"fleet": "customers", "role": "respond"},
     "workflow": "user-hunt", "sha256": "<digest of user-hunt>",
     "with": {"user": "$input.user"},
     "max_organizations": 500, "concurrency": 8, "stop_after_failures": 10}
  ]
}
```

| Field | Meaning |
| --- | --- |
| `organization` | The fleet and role. No `oid`: the step runs over the fleet. |
| `oids` | Optional. A subset of the fleet: 1 to 2,000 literal IDs, or a reference such as `"$input.targets"`. An ID outside the fleet refuses the run. Nothing is dropped silently. |
| `max_organizations` | Required, 1 to 2,000. A selection larger than this refuses the run instead of being truncated. |
| `concurrency` | 1 to 32, default 4. Organizations in progress at once. |
| `stop_after_failures` | 1 to 2,000, default 1. After this many failures no new organization starts. Organizations already started finish and keep their results. |
| `mode` | `delegated` (default) or `remote` |

### Delegated mode

The default. `user-hunt` is a workflow in the **controller**, written and tested in the ordinary editor. Its policy sets `allow_subflow: true` and approves the pinned digest. In each target, every action in it runs as that target, under the target's grant for the role:

```json
{
  "schema": 1,
  "inputs": {"user": "string"},
  "steps": [
    {"id": "found", "use": "lc", "action": "entity.search",
     "with": {"q": "$input.user", "kind": "user"}},
    {"id": "check", "use": "branch", "when": {"expr": "size(steps.found.entities) > 0"},
     "then": "open_case", "else": "$end"},
    {"id": "open_case", "use": "lc", "action": "case.create",
     "with": {"summary": "User from a shared incident found in this organization"}}
  ]
}
```

Each target's grant must list `lc.entity.search` and `lc.case.create`. You can use a single copy of `user-hunt` without any `organization` fields. The fleet approval covers ordinary writes such as opening the case here. A [protected action](actions.md#actions-that-need-approval) still needs its own approval step in `user-hunt`.

Use transforms, branches, jumps, `map`, `filter`, waits, approvals and LimaCharlie, sensor or extension actions. Delegated workflows cannot send prompt notifications or start subflows. Set `max_active` and `max_starts_per_hour` on the coordinator. A reusable delegated workflow with either limit set is refused.

### Remote mode

With `"mode": "remote"`, `workflow` and `sha256` name a workflow in each **target**, started as with [`remote_workflow`](#remote-workflows). Each target must approve that exact digest and grant it in `remote_workflows`. A target with a different version is `blocked` and counts toward `stop_after_failures`. In both modes the child workflow cannot start further subflows or delegate to another organization. Use it when each customer must review and approve the code that runs in their organization.

### Rules for a fleet run

- One `for_each_org` per workflow, immediately after an unconditional `approval`. Before that approval, only `transform`, `map` and `filter` steps may run. After the fleet step, ordinary local steps can summarize and notify. A workflow with `for_each_org` has no other targeted steps.
- The selected organizations are fixed when the approval is requested, and the approval shows them with the role and fleet.
- The step returns `count`, `completed`, `failed`, `skipped` and an `items` list of objects with `oid` and `state`. `count` is every selected organization. `failed` includes `unknown`, `blocked` and `cancelled`. No output of the per-organization runs comes back.
- If no target starts, the controller run ends `blocked`. Otherwise check the counts and individual states before taking further action.
- Cancelling the parent stops new dispatches and cancels runs still in progress. Nothing already done is undone.
- Before retrying, check which actions already took effect, including in failed or cancelled runs. Reconcile any `unknown` write first. Start a new run with `oids` restricted to the organizations that are safe to retry. See [Reconcile an unknown write](operations.md#reconcile-an-unknown-write).

## Follow a run

`GET /runs/{run_id}` adds these fields when they apply. None of them holds inputs, outputs or credentials.

| Field | On | Holds |
| --- | --- | --- |
| `organization_scope` | A controller run waiting for a targeted action, remote workflow or fleet approval | `{step, fleet, role, oids}` |
| `organization_runs` | A controller run | One `{step, oid, state, run_id, reason}` per target. `state` includes `pending`, `skipped`, `blocked`, `failed` and `unknown` as well as the usual [run states](operations.md#run-states). |
| `delegated_from` | The run in the target | `{oid, run_id, workflow, step, role}`: which controller run started it |

Every delegated or remote run is recorded in the target as a run of its own, so the target's team sees what was done in their organization, by which controller workflow and role. Opening a target run needs `workflow.run.get` in that target. Cancel works as usual through `POST /runs/{run_id}/cancel`.

## Before you approve a fleet run

In the editor, open **Organizations** and select **Check each organization**. From the controller, you can also check the stored coordinator with the CLI.

```sh
limacharlie workflow fleet plan user-sweep --input user=alice --inspect-targets
```

The plan uses your own access and starts nothing. Check the following before approving.

- The exact organization IDs, role, digest, concurrency and failure stop.
- The most units the run can use, compared with the controller's [monthly limits](governance.md#monthly-run-limits).
- For each organization, whether its grant and workflow are ready, where you can read them. Where you cannot, the result is unknown, not allowed. Authority is checked again when each organization starts.

After a run, `limacharlie workflow fleet status RUN_ID` shows the results by organization. Use `limacharlie workflow fleet retry RUN_ID` to print a proposed subset without starting a run. Review it for changes already made.

For a retry from the console, declare an array input named `targets` and set `"oids": "$input.targets"` on the fleet step before approving the workflow. The run page can then start a new run for the failed and unstarted subset while the same revision is approved. Successful, denied and unknown outcomes stay out. Enter the other inputs again and review the new approval.

## Test

[Simulations](operations.md#mock-steps-in-a-simulation) never reach a target. Mock every targeted, `remote_workflow` and `for_each_org` step by its step ID. [Live reads in a draft](operations.md#test-a-draft-with-live-reads) and [read previews](data.md#preview-one-read) are not available for targeted steps.

## Security

- **The target decides.** A controller cannot act in a target that has no enabled grant for its organization and workflow. The target can disable, delete or let the grant expire at any time, and the next dispatch is refused.
- **Changes cut off pending work.** Changing a grant's `identity`, `actions` or `workflows` revokes authority already handed out under it: runs waiting on it stop `blocked` at their next targeted step.
- **No impersonation.** The controller acts only as the key the target chose, only for the listed actions. Inputs can select organizations within the approved fleet. They cannot change the fleet, role or key.
- **Least privilege.** Split reads and writes into separate roles, such as `investigate` and `respond`, each with its own key. Give each key only the permissions its actions need.
- **Data movement.** Targeted steps return the target's data to the controller's run. Use `remote_workflow` or a fleet run when customer data must stay in the customer's organization. All organizations in a run are in the same region.
- **Audit.** Each target records the runs and steps done on its behalf, with `delegated_from`. Audit records hold no keys, inputs or results.

## Cost

Run units count against the controller's [monthly run limits](governance.md#monthly-run-limits) and the workflow's own limit, not against the targets.

| Work | Units |
| --- | --- |
| Targeted steps and `remote_workflow` | Part of the controller run, which counts once as usual |
| `for_each_org` | The coordinating run is free. One unit per organization actually started, charged to the controller and the coordinating workflow. |
| Duplicate deliveries, skipped organizations and organizations not started after `stop_after_failures` | None |

Set a workflow limit on the coordinating workflow so a large fleet cannot use the whole organization allowance. If a limit is reached, no further target starts. Runs already started continue. These limits cover workflow run units only. Product actions can incur separate usage charges.

## Limits

| Item | Limit |
| --- | --- |
| Organizations in a fleet, or selected by `oids` | 1 to 2,000 |
| `max_organizations` | 1 to 2,000 |
| `concurrency` | 1 to 32, default 4 |
| `stop_after_failures` | 1 to 2,000, default 1 |
| Fleets per policy | 32, each with 1 to 32 roles |
| Controller workflows per grant | 1 to 64 |
| Actions per grant | 1 to 128 |
| Remote workflows per grant | 1 to 64 |
| `for_each_org` steps per workflow | 1 |
| Regions | Controller and targets in the same region |
