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

Check [client compatibility](projects.md) first. Publish the exact locally
built bundle and locked wheels. The client requests short-lived upload slots,
uploads the files without forwarding API credentials and submits a build.

Before publishing, set `OID` to the destination organization ID and
`PUBLISH_KEY` to a unique key for this publication. The package-based Python
client needs the trusted HTTPS upload origin in `WORKFLOWS_UPLOAD_ORIGIN` and
the first path segment in `WORKFLOWS_UPLOAD_BUCKET`. Use values supplied for
your environment. Keep signed upload URLs private. If you do not have these
settings, use the [console build](quickstart.md#build-the-decision-package).

```bash
limacharlie --oid "$OID" --output json workflow package publish --file demo.json --idempotency-key "$PUBLISH_KEY" --wait 60
```

For projects with dependencies, add `--wheels-dir` and the directory containing
the locked wheels. If the build is still pending when the wait ends, use
`workflow builds get` with the build ID. Compare the completed artifact
digest with the local one. The service verifies the uploaded bytes before
accepting the package.

To resume an interrupted upload, reuse the identical package and idempotency
key while the slots remain valid. An existing create-only object is not proof
that its bytes are correct. The service still verifies ownership, generation,
size and digest before accepting it.

## Bind and test the deployment

Save the candidate with an explicitly named profile. Profiles contain non-secret
configuration and references to organization resources. They do not contain
credential values or add permissions automatically.

For the decision example, save `{"default":{}}` in `profiles.json` and set
`HASH` to the published artifact digest. Use this command only if `demo`
doesn't exist yet.

```bash
limacharlie --oid "$OID" --output json workflow save demo --artifact-sha256 "$HASH" --bindings-file profiles.json --etag 0 --expected-version ''
```

For an edit, use the etag and `sys_mtd.write_version` from the same candidate
read. Keep the returned `record_id`, `etag` and `write_version` together.
The policy has a separate etag and write version.

Run hosted package tests with the intended configuration and exact child release
IDs. A test proof for another configuration or child version does not qualify
this release. See [Hosted release tests](testing.md#hosted-release-tests).

Prepare a release using the candidate, profile, full proposed policy and the
current policy etag. Use `"0"` only for confirmed absence in a preparation
request; the SDK translates creation to the storage service's create-only
condition. Preparation does not activate the release.

Inspect the resulting package, bindings, grants, proof, review requirements and
blockers. Review decisions name the exact release, proof and expected revision.
The reviewer must sign in separately and cannot be the preparer or a
contributor. Have the reviewer open the release by digest, since preparing
it again as the reviewer can make them a contributor.

With the package CLI, use `workflow package test`, then
`workflow release prepare`. Supply the workflow name, profile, artifact digest,
policy etag, proposed policy and a distinct command key. Leave `version`,
`approved_artifact_sha256` and `bindings_sha256` out of the proposed policy.
The reviewer uses `workflow review decide` with the exact release and proof
digests, decision, expected revision and a fresh key.

## Activate with a conditional policy write

After review, prepare again with a new key and the current policy etag.
A historical release can contain an old etag. Never use that etag to
overwrite the live policy.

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

For the CLI, save the fresh preparation in `prepared.json`. Set `ETAG` and
`VERSION` from the same policy read used for that preparation. For a confirmed
new policy, set `ETAG` to `0` and `VERSION` to an empty string.

```bash
limacharlie --oid "$OID" --output json workflow policy pin --file prepared.json --etag "$ETAG" --expected-version "$VERSION"
```

Keep the committed write receipt. Use `workflow release reconcile` with the
workflow name, release digest, **saved** policy etag and a new key. Then read
the current release.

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

Keep source, locks and desired profiles in Git. Use
[Infrastructure](multi-org.md#infrastructure-as-code) to sync a candidate or
promote a reviewed package across organizations. Leave the older
[Git Sync switches](../../5-integrations/extensions/limacharlie/git-sync.md#workflows-packages)
off for package-based workflows.

## Retry without duplicating work

Keep an idempotency key with the exact request it identifies. Reuse it to
recover that request, not to submit changed content. A new key represents a new
operation. A timeout after sending a mutation does not prove that it failed.

Read the relevant job, current release or operation receipt before deciding what
to do next. Do not turn an uncertain result into a successful deployment merely
because the desired package hash appears in a later read.
