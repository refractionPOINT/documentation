---
description: Publish immutable Workflow packages and activate an explicitly reviewed release with organization-specific bindings.
---

# Release a package

A package is deployable code. A release is that package with reviewed bindings,
permissions and test proof for an organization. Publishing source, running tests,
approving a release and starting a run are separate operations.

This page applies to package-based experimental Workflows. It does not describe
the retired inline-source approval format.

## The records you manage

| Record | Purpose |
| --- | --- |
| Package | Immutable source, compiled plan, schemas, dependencies and tests |
| `workflow` candidate | Package reference and named binding profiles |
| Prepared release | Exact package, resolved bindings, review requirements and test proof |
| `workflow_policy` | Approved package and binding digests, current grants and controls |

The candidate and policy remain separate [Hive records](../../7-administration/config-hive/index.md).
Writing a candidate does not approve it. A source-only infrastructure update
must not overwrite the policy. Optional shared connections and table schemas
remain separate records with their own access checks.

Release and binding IDs are opaque values returned by the service. Do not
reconstruct them from a package hash: the service also binds the workflow's
identity and its child release dependencies.

## Publish verified content

Publish the exact locally built bundle and locked wheels. The SDK requests
short-lived upload slots for the declared content, uploads without API
credentials on the object requests, and submits a build.

```bash
limacharlie --oid "$OID" --output json workflow package publish --file demo.json --idempotency-key "$PUBLISH_KEY" --wait 60
```

Configure the exact trusted upload origin and bucket as described in the
[CLI reference](https://github.com/refractionPOINT/python-limacharlie/blob/master/doc/cli/workflows.md).
Do not log signed upload URLs. A local emulator override belongs only on a
trusted test network, not in a managed deployment.

An accepted response means the job was submitted. Read the build to determine
whether it completed, then compare the published artifact digest with the local
one. The service verifies bytes and provenance; an uploaded manifest or a
client-supplied success flag is not sufficient.

To resume an interrupted upload, reuse the identical package and idempotency
key while the slots remain valid. An existing create-only object is not proof
that its bytes are correct. The service still verifies ownership, generation,
size and digest before accepting it.

## Bind and test the deployment

Save the candidate with an explicitly named profile. Profiles contain non-secret
configuration and references to organization resources. They do not contain
credential values or add permissions automatically.

Run hosted package tests with the intended configuration and exact child release
IDs. A test proof for another configuration or child version does not qualify
this release. See [Hosted release tests](testing.md#hosted-release-tests).

Prepare a release using the candidate, profile, full proposed policy and the
current policy etag. Use `"0"` only for confirmed absence in a preparation
request; the SDK translates creation to the storage service's create-only
condition. Preparation does not activate the release.

Inspect the resulting package, bindings, grants, proof, review requirements and
blockers. Review decisions name the exact release, proof and expected revision.
Changing one of those inputs can require another review.

## Activate with a conditional policy write

After review, prepare again against the current policy etag. An old release
record can contain an old etag; it is not a safe base for overwriting the live
policy.

The SDK checks the reviewed identity and eligibility, conditionally writes the
exact prepared policy, and supports reconciliation against the resulting etag.
Refresh and inspect a conflict instead of forcing the write. A release awaiting
activation can be blocked only by `not_active`; a review, revocation or dependency
blocker must be resolved before activation.

Read the current candidate and policy write versions as well as their etags.
Conditional writes use `expected_version` from `sys_mtd.write_version`.
Creation requires an explicitly empty version and a create-only condition.
An unsupported versioned write must fail; it must not fall back to an unguarded
write. A committed write returns `{record_id, etag, write_version}`. Keep that
receipt with deployment progress. Even an identical independent edit changes
the write version and invalidates ownership of the earlier write.

Release details are read against an explicit expected revision. They describe
the frozen configuration, binding descriptors and test proof without returning
credential values. A changed revision requires a fresh read and review; do not
combine pages from different revisions.

Verify the selected release with the read-only current-release operation:

```bash
limacharlie --oid "$OID" --output json workflow release current --workflow demo
```

This returns the current policy, etag and selected release, including paused or
blocked states. Reading a historical release returns its historical information.
Neither read prepares or activates anything. An absent prepared match or a
selection that changes during discovery is an error to handle, not permission
to guess an ID.

## Promotion, revocation and rollback

Promotion selects the release used by new starts. An existing run retains its
release identity. Current permission denial and explicit revocation still apply
when that run attempts privileged work. Already submitted external work cannot
be recalled by changing a local policy.

Rollback is another reviewed, conditional transition. Prepare the earlier
artifact against current bindings and grants; verify the intended historical
identity and proof before writing. Do not copy an old policy wholesale over
current operational controls or unrelated grants.

For several organizations, freeze the target set and expected predecessor for
each target. Keep durable progress before and after each write. A successful
pilot does not make every remaining organization's state current, and there is
no atomic transaction across organizations. An uncertain write must be
reconciled before advancing a health gate or claiming rollback ownership.

## Git-managed candidates

[Git Sync](../../5-integrations/extensions/limacharlie/git-sync.md#workflows-packages)
can maintain candidate references and shared resources. Keep policy sync off
when Infrastructure owns fleet promotion. A separately selected policy needs
an exact approval receipt supplied with that individual apply, outside Git;
a scheduled candidate update cannot silently approve a new release.

## Retry without duplicating work

Keep an idempotency key with the exact request it identifies. Reuse it to
recover that request, not to submit changed content. A new key represents a new
operation. A timeout after sending a mutation does not prove that it failed.

Read the relevant job, current release or operation receipt before deciding what
to do next. Do not turn an uncertain result into a successful deployment merely
because the desired package hash appears in a later read.
