---
description: Build an offline decision project, then publish and activate its exact package through a reviewed release.
---

# Quickstart

Start with a project that makes a decision without contacting an external
service. This verifies the compiler, package format and tests before credentials
or real actions are involved.

Use a matching experimental toolchain and SDK. Follow the explicit
[toolchain installation](projects.md#install-the-toolchain-explicitly) procedure;
an arbitrary executable bundled with a project is not a trusted compiler.

## Build and test locally

```bash
limacharlie workflow init demo --template decision@1
limacharlie workflow lock --project demo
limacharlie workflow validate --project demo --locked
limacharlie workflow build --project demo --locked --out demo.json
limacharlie workflow digest --package demo.json
limacharlie --output json workflow test --package demo.json --junit report.xml
```

The decision starter tests both outcomes of its branch. Read its source, schemas
and suite, change an expected result, and confirm the test reports the mismatch.
Restore the expectation before continuing. Commit the project and lock files;
keep generated bundles and reports outside the included source inventory.

A Python activity starter requires the pinned isolated runtime. An unavailable
runtime produces an explicit failure; the tool does not run activity code on
your host as a fallback. See [Workflow projects](projects.md).

## Publish the exact package

Choose an enabled test organization and a credential with source read/write
permissions. Keep the publication key with the package digest so an interrupted
request can be resumed with the same inputs.

```bash
limacharlie --oid "$OID" --output json workflow package publish --file demo.json --idempotency-key "$PUBLISH_KEY" --wait 60
```

A queued build is not a successful build. If it is still pending when the wait
ends, read that build's status. Confirm the completed artifact matches the local
digest. Publication alone cannot start a run.

## Prepare and activate

Follow [Release a package](releases.md) for the request schemas and conditional
write rules:

1. Save a candidate naming the published artifact and an explicit binding profile.
2. Run the hosted suite for that profile's configuration and child dependencies.
3. Prepare with the current policy etag and the full proposed grants. A decision
   project needs no provider identity or connection. Enable manual starts for
   this example, because the next section starts the run manually.
4. Inspect the exact release and proof. Complete any required release review.
5. Conditionally write the prepared policy, reconcile it, then read the selected
   release again.

```bash
limacharlie --oid "$OID" --output json workflow release current --workflow demo
```

Do not substitute the package digest for the release or binding digest. Do not
copy a historical policy etag into a new activation request. A conflict means
another change needs to be read and reviewed.

## Run and inspect

Start through the SDK's `start_run` operation with `workflow`, schema-valid
`inputs` and a stable `idempotency_key`. Read the returned run and its paginated
jobs and events. A start receipt acknowledges admission, not completion.

Repeating the same request with its original key recovers an uncertain reply.
Changing the key requests another run. Do not use repeated starts to diagnose
an unknown external write.

Run history records control flow and outcomes. Field values and replay evidence
require explicit capture or inspection policy and separate access. Enabling
capture later cannot reconstruct observations that were never retained.

## Next steps

- Add isolated computation and brokered reads: [Orchestration](language.md).
- Propose and approve a real change: [Actions and receipts](actions.md).
- Automate starts: [Triggers](triggers.md).
- Diagnose and recover a run: [Runs and operations](operations.md).
- Distribute one package with different bindings: [Multiple organizations](multi-org.md).
