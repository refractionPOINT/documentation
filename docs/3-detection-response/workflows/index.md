---
description: Build, test and deploy immutable automation packages with durable orchestration, isolated Python activities and reviewed permissions.
---

# Workflows (experimental)

Workflows turns an automation project into a managed deployment. Keep source,
locked dependencies and tests in Git; build an immutable package; review its
organization-specific configuration and permissions; then activate a release.
Runs survive service restarts and durable waits without keeping a Python
process alive.

!!! warning "Experimental"
    Workflows requires experimental access. This guide describes the package-based
    format, which replaces the earlier inline-source format without backward
    compatibility. Use matching service, SDK and toolchain versions. Availability
    and certified operations depend on the region. Do not use the retired
    `schema: 1` examples or source-digest policy commands with this format.

## How it fits together

| Concept | What it identifies |
| --- | --- |
| Project | Source, schemas, dependencies and tests you maintain |
| Package | Immutable compiled plan and exact source, dependency and runtime pins |
| Candidate | A `workflow` Hive record naming a package and binding profiles |
| Prepared release | The package, resolved organization bindings, grants, proof and review requirements |
| Active policy | The `workflow_policy` Hive record selecting the approved artifact and binding digests |
| Run | One execution of the selected release with its own inputs and history |

Publishing a package does not approve it. Saving a candidate does not change the
active policy. A reviewer checks the prepared release before a conditional
policy write activates it. New starts use that selection; existing runs retain
their release identity while current denials and revocations still restrict
privileged work.

Use orchestration for branching, fanout, durable waits, approvals and actions.
Use isolated Python activities for computation. Activities can request declared,
projected reads through a broker, but do not receive credentials or unrestricted
network access. External writes remain explicit operations with their own
approval, receipt and recovery rules.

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
| Hosted package tests | `workflow.get`, `workflow.set`, `workflow_policy.get` |
| Review a prepared release | `workflow.approve`, `workflow.get`, `workflow_policy.get` |
| Start a run | `workflow.exec` |
| Read runs, jobs and history | `workflow.run.get` |
| Decide a run approval | `workflow.approve`, `workflow.run.get` |
| Cancel a run | `workflow.cancel`, `workflow.run.get` |
| Inspect selected fields | `workflow.evidence.get`, `workflow.run.get`, `workflow_policy.get` |
| Read or delete captured evidence | `workflow.evidence.get` or `workflow.evidence.del`, respectively |
| Export evidence | `workflow.evidence.export`, `workflow.evidence.get` |
| Create a replay | `workflow.evidence.replay`, `workflow.evidence.get`, `workflow.get` |
| Distribute packages | `workflow.package.distribute`, plus source read or destination write access |
| Emergency revocation | `workflow.revoke` |
| [Review actions during organization deletion](operations.md#delete-an-organization-with-workflows) | Signed in as the administrator deleting the organization, with current `billing.ctrl` and `user.ctrl` |

Hive metadata permissions govern listing and metadata changes separately.
Deleting candidate or policy records requires the respective `.del` permission.
The optional `workflow_library` Hive uses workflow permissions; shared
connections and table definitions use workflow-policy permissions. Policy
writers also need access to the resources and Secrets they grant.

## Availability and limits

Read `GET /catalog`, relative to `/v1/workflows/{oid}`, before selecting an
operation or runtime class. The catalog describes operations, node kinds,
resource classes, capture selectors and limits. A schema or credential field
alone does not establish that a provider adapter is available.

Bounded inputs, activity resources, provider calls and concurrency keep a single
run from consuming unlimited capacity. Durable waits release execution capacity.
Use package assertions and policy limits together; see [resource and admission
limits](governance.md#resource-and-admission-limits). Counts are not a price quote.

## Migrating existing automation

Treat migration as a new project: identify inputs, decisions, external reads,
privileged writes and human decisions, then give each a stable step identity.
Replace vendor formulas with tested orchestration or Python activities. Bind
credentials separately and verify each provider's retry and receipt behavior.

The earlier story-to-inline-source importer does not produce package-based
projects. There is no automatic v2 import command. Rebuild and test unsupported
steps explicitly rather than assuming a converted graph preserves their meaning.
