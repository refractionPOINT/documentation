---
description: Run Workflows across customer organizations using an organization ID and an API key stored in the controller Secrets Manager.
---

# Multiple organizations

A workflow can use a customer's API key to perform a LimaCharlie action in that customer's organization. On the node, choose the **Organization ID** and an **API key Secret**. A node without an organization override uses the workflow's own organization and identity.

The organization holding the workflow is the **controller**. The organization receiving the action is the **target**. Store the target's API key in a Secret in the controller. The target needs no workflow, fleet, role or delegation record.

This is part of [experimental Workflows availability](index.md).

## Set up one action

1. Create an API key in the target with only the permissions the action needs. For example, searching entities needs `cloudsec.get`.
2. Store that key in an enabled Secret in the controller's Secrets Manager, under a name such as `customer-a-read`.
3. In the workflow, select the LimaCharlie action. Choose another organization, enter the target's OID and select the Secret.
4. Save the draft. On the [**Policy** tab](governance.md#review-a-workflows-policy-in-the-console), review the destination, Secret reference and source version, and explicitly allow the required Secret before saving the policy.
5. Start the approved workflow. A write also needs the usual human approval immediately before that action.

Saving a node changes the draft only. It does not grant Secret access, publish the workflow, test the key or start a run. Choosing a Secret name does not prove that the key belongs to the destination or has the required permissions; those checks happen when the action executes.

Different nodes can use different keys for the same organization. For example, use a read-only key for a search and a separate key for a response action. Both Secrets belong in the controller.

## Source and policy

A top-level `lc`, `extension`, `sensor.get`, `sensor.isolate` or `sensor.verify` step can carry an `organization` object:

```json
{
  "schema": 1,
  "inputs": {"query": "string"},
  "steps": [
    {
      "id": "find",
      "use": "lc",
      "action": "entity.search",
      "organization": {
        "oid": "22222222-2222-4222-8222-222222222222",
        "api_key": "hive://secret/customer-a-read"
      },
      "with": {"q": "$input.query", "limit": 10}
    }
  ]
}
```

The policy pins the exact source and permits the Secret references it uses:

```json
{
  "sha256": "<SHA-256 of the approved source bytes>",
  "allow_manual": true,
  "organization_keys": ["hive://secret/customer-a-read"]
}
```

Replace the digest placeholder before saving. The writer approving a policy must have read access to every permitted Secret. Adding credential access, approving another source version, re-enabling a policy or extending its expiry checks that authority again. Removing access does not require access to the removed Secret.

- Both `oid` and `api_key` are required. `oid` may be a canonical lowercase organization UUID or an existing reference, such as `$input.customer`.
- `api_key` must be a literal `hive://secret/<name>` reference. Never put the key value into source, inputs, mocks or a template.
- A reference-valued OID does not make one key valid for every customer. The key must belong to the resolved organization. A mismatch fails; it never falls back to the controller's identity.
- To act in the controller, leave the override off. An explicit override naming the controller is refused.
- Secret **names** are visible in source, exports and pending approval details. Secret **values** are fetched only for execution and do not appear in run results.
- A targeted action cannot be nested in `foreach`, `parallel` or another reusable workflow. Use the organization loop below for multiple tenants.
- `sensor.isolate` and its `sensor.verify`, and email bulk preview and execute, must use the same destination and Secret reference. Existing [protected action requirements](actions.md#actions-that-need-approval) still apply.

For infrastructure as code, declare the source and policy as the ordinary `workflow` and `workflow_policy` Hive records. Provision Secrets separately. No target-side workflow records are needed, and importing a source never grants access to a Secret.

## Run in several organizations

Use `for_each_org` to run one approved, reusable workflow once for each explicitly listed destination. The reusable workflow is stored in the **controller**, and its policy must allow subflow use and approve the pinned digest. Its LimaCharlie actions inherit the selected target and API key.

For example, the reusable workflow searches for the same indicator in each customer's entities:

```json
{
  "schema": 1,
  "inputs": {"query": "string"},
  "steps": [
    {"id": "find", "use": "lc", "action": "entity.search",
     "with": {"q": "$input.query", "limit": 10}}
  ]
}
```

The coordinating workflow names the destinations and asks for one approval before starting them:

```json
{
  "schema": 1,
  "inputs": {"query": "string"},
  "steps": [
    {"id": "approve", "use": "approval", "timeout_seconds": 3600},
    {
      "id": "scan",
      "use": "for_each_org",
      "workflow": "customer-search",
      "sha256": "<approved digest of customer-search>",
      "targets": [
        {"oid": "22222222-2222-4222-8222-222222222222", "api_key": "hive://secret/customer-a-read"},
        {"oid": "33333333-3333-4333-8333-333333333333", "api_key": "hive://secret/customer-b-read"}
      ],
      "with": {"query": "$input.query"},
      "max_organizations": 2,
      "concurrency": 2,
      "stop_after_failures": 1
    }
  ]
}
```

The coordinating policy's `organization_keys` must permit both Secret references. Existing reusable-workflow restrictions and extension grants still apply. A child cannot start another organization loop or a subflow. A protected write in the reusable workflow still needs its own approval.

| Field | Meaning |
| --- | --- |
| `targets` | Required list of distinct literal OIDs and literal controller Secret references. No controller OID. |
| `oids` | Optional subset of the declared OIDs, either a literal list or an existing reference. Omit to select all declared targets. Unknown OIDs, duplicates and empty selections are refused. |
| `workflow`, `sha256` | The controller's reusable workflow and its approved digest. |
| `max_organizations` | Required maximum selection, from 1 to 2,000. A larger selection is refused, never truncated. |
| `concurrency` | Organizations in progress at once, from 1 to 32; default 4. |
| `stop_after_failures` | Stop starting organizations after this many failures, from 1 to 2,000; default 1. Started work remains controllable. |

There is one `for_each_org` per coordinating workflow. It immediately follows an unconditional approval; only `transform`, `map` and `filter` may precede that approval. The coordinating workflow has no other targeted steps. Set active-run and hourly-start limits on the coordinator, not the reusable workflow.

The existing **128 KiB source limit** also applies. A list of 2,000 organization-and-Secret pairs will not fit in that limit. Split larger inventories across workflows and check the actual serialized size. Inputs have a separate 64 KiB limit, which also limits an input-based subset. Neither list is silently shortened.

## Approvals and results

Before approving, review the exact resolved organization-and-Secret pairs. The approval freezes those pairs and the approved source; later draft edits cannot add destinations to it. Removing authorization or disabling the policy prevents further unauthorized execution.

A direct targeted step returns its result like a local step. A bulk step returns `count`, `completed`, `failed`, `skipped`, and `items` containing each target's `oid` and `state`. The coordinator receives no child payload from the bulk result. Open an individual child run to review its status and execution trace. Cross-organization child runs do not support field inspection; enabling inspection on the controller does not expose their values.

All workflow runs, children, approvals and stored results belong to the **controller**. Opening a child uses the controller's run permissions. The target sees ordinary API-key activity for the action; it does not receive a separate workflow run record.

`GET /runs/{run_id}` includes these fields when applicable:

| Field | Contents |
| --- | --- |
| `organization_scope` | During approval: `{step, targets}`, where each target contains `oid` and the `api_key` Secret reference. |
| `organization_runs` | Per-target `{step, oid, state, run_id, reason}` entries; `run_id` and `reason` are optional. Child run IDs belong to the controller. |
| `organization_parent` | On a child: `{run_id, workflow, step, oid}`, linking to its controller-local parent and naming the target. |

Cancelling a coordinator stops new dispatches and cancels outstanding children. It does not undo actions already completed. An `unknown` write outcome requires [reconciliation](operations.md#reconcile-an-unknown-write), not an automatic retry.

To make a failed subset retryable, declare an array input such as `customers` and set `"oids": "$input.customers"`. A retry is a new run and a new approval, restricted to the reviewed subset. Completed, denied and unknown outcomes must not be retried blindly. A fixed list cannot be safely retried by restarting it unchanged.

## CLI and infrastructure as code

These commands require LimaCharlie CLI **5.24.0 or later**. Select the controller organization in your CLI configuration.

Save the reusable example above as `customer-search.json` and the coordinating example as `customer-search-batch.json`. Replace the example OIDs and Secret names with your own. Provision the enabled Secrets in the controller before authorizing them.

Validate and save the reusable workflow first, then approve it for subflow use:

```sh
limacharlie workflow validate --file customer-search.json
limacharlie workflow save customer-search --file customer-search.json
limacharlie workflow policy set customer-search \
  --source-file customer-search.json --allow-subflow
```

Copy the returned `sha256` from validation into the coordinating source's `scan.sha256`, replacing the placeholder. Review and save that source, then approve its credential access:

```sh
limacharlie workflow organizations lint --file customer-search-batch.json
limacharlie workflow save customer-search-batch --file customer-search-batch.json
limacharlie workflow policy set customer-search-batch \
  --source-file customer-search-batch.json --allow-manual \
  --organization-key hive://secret/customer-a-read \
  --organization-key hive://secret/customer-b-read
```

These commands create new records. To replace an existing source or policy, read its current etag and pass `--etag`; when replacing a policy, repeat every grant you intend to keep. `workflow policy pin` approves a new source digest while retaining existing rights.

With both workflows and policies saved, check the plan without starting a run:

```sh
limacharlie workflow organizations plan customer-search-batch --file customer-search-batch.json \
  --inputs-json '{"query":"suspicious.example"}'
```

Lint is offline. Plan reads the controller's sources, policies and monthly usage; it never reads Secret values or calls a target. Missing grants and insufficient caps block the plan. Target API-key access remains unverified until execution.

Use `workflow organizations status RUN_ID` to inspect per-organization receipts. `workflow organizations retry RUN_ID` prints a proposed subset for review; it starts nothing. Unknown write outcomes require reconciliation.

The existing opt-in `--hive-workflow` and `--hive-workflow-policy` sync flags apply to these controller records. There are no fleet or delegation sync flags, and `--all` does not implicitly authorize workflow Secrets.

## Testing and access checks

[Simulation](operations.md#mock-steps-in-a-simulation) stays offline: supply a mock for each targeted step or organization loop. [Draft live reads](operations.md#test-a-draft-with-live-reads) and [read previews](data.md#preview-one-read) do not execute targeted steps. No test substitutes your signed-in identity for the configured API key.

A plan can check source, destinations, policy grants, the reusable version and monthly limits without running anything. It cannot prove target permissions without using the key. Treat unverified access as unverified, even when every local configuration check succeeds.

If execution is refused, check that the Secret exists and is enabled in the controller, its key belongs to the selected target, the key has the action's permissions, and the approved policy allows the reference. The target can revoke its API key; the controller can remove the policy grant or disable the workflow. Neither needs a separate delegation record.

Data returned by target actions is stored in the controller's workflow. This includes the child results of a bulk operation, even though the coordinator's aggregate output contains only counts and states. Choose the controller with your customer data-access and residency requirements in mind.

## Usage and limits

Usage counts against the controller's [monthly run limits](governance.md#monthly-run-limits) and the coordinating workflow's limit. It does not count against a target's workflow limit.

| Work | Run units |
| --- | --- |
| Direct targeted actions | Part of the normal controller run, counted once. |
| Organization loop | The coordinator is free; one unit per target actually started. |
| Duplicate deliveries or targets skipped before starting | No additional unit. |

A cap stops new target starts; already-started work can finish or be cancelled. These caps cover workflow run units. Actions in other products may incur their own usage charges.

## Replacing the earlier experimental setup

The earlier fleet, role, target-owned delegation and remote-workflow configuration is no longer supported. Reconfigure targeted nodes with an OID and a controller Secret, then explicitly approve the new source and credential access. Old configuration is refused rather than treated as a local action. Existing target-side Secrets are not copied into the controller automatically.
