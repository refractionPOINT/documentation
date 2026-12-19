---
description: Separate source authorship, release approval, live authority, evidence access and bounded resource use.
---

# Governance and team libraries

Governance keeps authoring separate from granting authority. A candidate asks for
resources. A prepared release resolves them. The active policy selects the exact
artifact and bindings and controls what work is currently permitted.

## Review a workflow's policy

Review the release rather than a source label alone. Check the artifact and
binding identities, destination resources, Secret references, requested operations,
test proof, child dependencies, capture settings and limits. A source-only save
must not approve any of them.

Use the [release procedure](releases.md) for exact conditional activation. Console
controls must correspond to the package-based service; older inline-source
approval controls cannot approve a package release.

## Release gates

A policy can require tests and review. Hosted proof binds the exact package,
configuration and transitive child release closure. A review decision names the
release, proof and expected revision. Authoring access alone does not grant
review authority.

Check current readiness immediately before activation. `not_active` can describe
a correctly prepared release awaiting its policy write. Revocation, missing
proof, unavailable dependencies and required review are different blockers and
must not be ignored as though they meant the same thing.

## Promotion and live authority

Promotion selects future starts. Existing runs keep their frozen release and
permission ceiling. Current denial still wins at privileged use; adding a grant
does not enlarge an existing run's original authority.

Use explicit emergency revocation to fence an organization, workflow, artifact
or binding selection. The revoke and clear operations require `workflow.revoke`
and conditional generation checks. Clearing a fence does not manufacture a
missing proof or approval.

A policy update cannot recall an external request that was already authorized
and handed off. Inspect in-flight effects and reconcile their receipts.

## Resource and admission limits

Use run limits for elapsed time, logical operations, parallel jobs, activity
attempts, CPU, memory-time, provider calls, storage and egress. An AI-token field
does not enable an AI operation. Monetary limits (`cost_micros`) are currently
rejected; a zero cost value in usage does not establish a price or mean that
execution is free. The catalog and runtime class set additional hard bounds.

Omitted limits inherit platform caps; they do not mean unlimited. Keep fanout
bounded and choose the smallest runtime class that meets the task. Durable waits
for people or callbacks should not hold an activity process open.

Admission controls such as maximum active runs and starts per hour are separate
from per-run resource reservations and monthly start limits.

When many starts arrive together, the service can queue a request before it
checks permissions. A manual start can return HTTP 503 with
`error_code: unavailable`, `retryable: true` and `retry_after_ms` if the service
cannot admit it in time. Wait at least that many milliseconds before submitting
the same request with the **same idempotency key**. A timeout or an
`outcome_unknown` or `outcome_withheld` response can mean the start already
committed. Check the outcome before taking further action. A new key can
create a second run.

## Monthly run limits

Read `GET /budgets?period=YYYY-MM` for an organization limit, or add `workflow`
for a specific workflow. The period is a UTC calendar month. Both applicable
limits must permit a new start.

An unconfigured scope has revision `"0"` and limit `"0"`, with its current usage.
A configured zero limit at a nonzero revision blocks new starts. These two states
are deliberately different.

### Read usage

Use the usage operation to inspect actual counts and the budget read to obtain
the current limit and revision. Decimal-string counters must not be rounded
through floating-point conversion. Counts are usage measurements, not invoices.

### Change a limit

Submit the period, optional workflow, new limit, expected revision and stable
idempotency key. Read and resolve conflicts. Do not derive an expected revision
from usage or overwrite another operator's changed limit.

## Monitors

Policy monitor settings can identify an owner and notification channel and
select failure, slow-run, silence or volume alerts. Read monitor results alongside
run history. An alert does not automatically retry a write or bypass policy.

## Shared connections

Use `workflow_connection` to manage supported connection descriptors separately
from source. Credential values stay in Secrets. A grant must be readable by its
reviewer and valid for the requested operation and destination. Changing or
recreating a referenced resource can invalidate a binding and require preparation
again.

## Team library

The optional `workflow_library` Hive holds bounded, non-secret authoring material,
such as project templates and reusable authoring metadata. A library item is not permission to run
anything. Validate all generated or imported code and include it in the immutable
package before release.

### Team tests

A library test reference identifies version 2, the artifact digest and the suite
digest. The actual suite is packaged with source. A mutable library entry cannot
replace a trusted hosted proof or silently change the suite used by a release.

## Manage workflows as code

Keep desired candidates, profiles and policy requests in version control. Use
[Infrastructure as Code](../../5-integrations/extensions/limacharlie/infrastructure.md) and
[Git Sync](../../5-integrations/extensions/limacharlie/git-sync.md) for organization
configuration, while preserving the release preparation, review and conditional
activation steps.

Stage packages and referenced resources before activating policies. A generic
Hive import must not skip test proof or copy one organization's resolved binding
digest to another. See [Multiple organizations](multi-org.md) for durable rollout
and rollback behavior.
