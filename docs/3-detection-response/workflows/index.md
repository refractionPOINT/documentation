---
description: Build, test and deploy immutable automation packages with durable orchestration, isolated Python activities and reviewed permissions.
---

# Workflows (experimental)

Use Workflows to automate a response that spans several steps or needs to
wait. For example, a workflow can look up a message, ask an analyst to
approve quarantine and check where the message ended up. You can close the
console while the run waits. Workflows stores its progress.

Start with the [decision quickstart](quickstart.md). It exercises both branches
of a workflow without changing anything outside Workflows.

!!! warning "Experimental"
    Your organization needs Workflows access. Use the package format with a
    matching console or [compatible client](projects.md). Earlier inline JSON definitions and policies
    that approve a source hash are incompatible.

## How it fits together

| Concept | What it identifies |
| --- | --- |
| Project | Source, schemas, dependencies and tests you maintain |
| Package | Immutable compiled plan and exact source, dependency and runtime pins |
| Candidate | A `workflow` Hive record naming a package and binding profiles |
| Prepared release | The package, resolved organization bindings, grants, proof and review requirements |
| Active policy | The `workflow_policy` Hive record selecting the approved artifact and binding digests |
| Run | One execution of the selected release with its own inputs and history |

Publishing a package makes it available for review. Saving a candidate leaves
the active policy in place. Activating a release selects it for new starts.
Existing runs keep their original release, subject to current permission checks
and revocations.

## Start here

1. Follow the [Quickstart](quickstart.md) to build and test a decision project.
2. Learn the [project format](projects.md) and [orchestration model](language.md).
3. [Publish and release](releases.md) the exact package with reviewed bindings.
4. [Operate runs](operations.md), inspect permitted [run data](data.md), and
   [test or replay](testing.md) proposed changes.
5. Use [governance](governance.md) and [fleet delivery](multi-org.md) to manage
   the same package across organizations.

## Permissions

Grant the permissions needed for each responsibility explicitly. A permission to
edit source is not a permission to approve its deployment, execute it or read
captured data. The service catalog and API schema define the exact combination
required by each operation.

| Responsibility | Permissions |
| --- | --- |
| Read or write projects and packages | `workflow.get`, `workflow.set` |
| Read or write deployment policy | `workflow_policy.get`, `workflow_policy.set` |
| Prepare a release | `workflow.get`, `workflow_policy.get`, `workflow_policy.set` |
| Hosted package tests | `workflow.get`, `workflow.set`, `workflow_policy.get` |
| Review a prepared release | `workflow.approve`, `workflow.get`, `workflow_policy.get` |
| Start a run | `workflow.exec` |
| Read runs, jobs and history | `workflow.run.get` |
| Decide a run approval | `workflow.approve`, `workflow.run.get` |
| Reconcile a write or recover a job | `workflow.run.get`, `workflow.approve`, `workflow.exec` |
| Cancel a run | `workflow.cancel`, `workflow.run.get` |
| Inspect selected fields | `workflow.evidence.get`, `workflow.run.get`, `workflow_policy.get` |
| Read or delete captured evidence | `workflow.evidence.get` or `workflow.evidence.del`, respectively |
| Export evidence | `workflow.evidence.export`, `workflow.evidence.get` |
| Create a replay | `workflow.evidence.replay`, `workflow.evidence.get`, `workflow.get` |
| Distribute packages | `workflow.package.distribute`, plus source read or destination write access |
| Emergency revocation | `workflow.revoke` |
| [Review actions during organization deletion](operations.md#delete-an-organization-with-workflows) | Signed in as the administrator deleting the organization, with current `billing.ctrl` and `user.ctrl` |

The console uses `workflow.get.mtd` to list workflows. Saving a candidate also
needs `workflow.set.mtd`. Activation in the console requires
`workflow_policy.set.mtd` along with policy read and write access.
Release review and [releasing a hold](operations.md#release-a-hold-for-future-changes)
require a signed-in user.
Deleting candidate or policy records requires the respective `.del` permission.
The optional `workflow_library` Hive uses workflow permissions; shared
connections and table definitions use workflow-policy permissions. Policy
writers also need access to the resources and Secrets they grant.

## Limits

Open **Library** and select **Catalog**, or read `GET /v1/workflows/{oid}/catalog`
with `workflow.get`. Check the operation versions, capture selectors and
resource classes before building. The catalog describes what the package
format supports. Your organization also needs the corresponding service,
credentials and grants.

| What you plan to do | What to check |
| --- | --- |
| Process a large input or a list | Check `input_bytes`, `map_items`, `parallel_jobs` and `logical_operations` in `limits`. Split larger workloads before starting runs. |
| Run Python code | Choose a class that fits its CPU, memory and timeout. Activities can request declared reads. They cannot use arbitrary network connections, install packages at runtime or send writes directly. |
| Wait for an external system | Use a workflow wait. An activity has a deadline even while it waits. |
| Repeat a write after a timeout | Check the destination. An uncertain write stays `unknown` without a verified result. [Releasing a quota or ticket hold](operations.md#release-a-hold-for-future-changes) allows a future, separately approved change. It never resends the first one. |
| Restart an adapter | Disable and enable are independent actions. Add any delay, check or approval yourself. Cancellation leaves a disabled adapter off. |
| Reconstruct a past decision | Capture the necessary fields before the run. Replay cannot recover missing observations. A fresh host lookup returns current identity. |

Organization and workflow [start limits](governance.md#monthly-run-limits)
can block a new run even when its package fits the catalog limits.

## Migrating existing automation

Start a new project. Identify inputs, external reads, decisions and writes.
Give each step a stable ID.
Replace vendor formulas with tested orchestration or Python activities. Bind
credentials separately and verify each provider's retry and receipt behavior.

The earlier story-to-inline-source importer does not produce package-based
projects. There is no automatic v2 import command. Rebuild and test unsupported
steps explicitly rather than assuming a converted graph preserves their meaning.
