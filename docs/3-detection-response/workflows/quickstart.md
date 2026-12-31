---
description: Build and test a decision workflow locally, publish it, activate it with two Hive records and start a run.
---

# Quickstart

Build a workflow that takes a Boolean field called `flag`. When `flag` is
true, the workflow takes the `review` branch. Otherwise it takes `skip`.
Both branches return the original input. Neither contacts a provider.

Workflows is in development and [not yet open to customers](index.md). The
quickstart needs a test organization, and a user or API key with `org.get`,
`workflow.get`, `workflow.set`, `workflow_policy.get`, `workflow_policy.set`,
`workflow.exec`, `workflow.run.get`, `workflow.evidence.get` and
`ext.request` in it. Set `OID` to its ID.

`sync push` uses the
[Infrastructure extension](../../5-integrations/extensions/limacharlie/infrastructure.md).
Subscribe the organization to it once, with a user or key that has
`billing.ctrl` and `user.ctrl`:

```bash
limacharlie extension subscribe --name ext-infrastructure --oid "$OID"
```

A workflow that reads, opens or changes cases also needs the organization
subscribed to Cases (`ext-cases`).

You need Linux, or macOS 13 or later, with CPython 3.13 installed. On Windows, use WSL 2 or
a Linux container.

## Install the CLI

Workflows needs `limacharlie` 5.41.0 or later.

```bash
pip install --upgrade 'limacharlie>=5.41.0' pytest
```

The first command below, `workflow init`, downloads the compiler, about 6 MB,
and says so. There is nothing else to install. See
[Set up](projects.md#set-up) for the details.

## Build and test locally

```bash
limacharlie workflow init demo --template decision@1
limacharlie workflow lock --project demo
limacharlie workflow test --project demo
```

`init` writes a project with `flow.py`, closed JSON schemas and a JSON suite
that covers both branches. `lock` pins the compiler, runtime and
dependencies in `workflow.lock`. `test` compiles the flow and runs every
suite case and pytest test offline, on a virtual clock. Nothing is uploaded.
`init` also writes `deployment/grants.json`, a start for the policy that
tells a Feedback channel when a run fails or an approval waits. This guide
writes its own
`grants.json` below.

Render the plan to see what the compiler produced:

```bash
limacharlie workflow graph --project demo --format mermaid
```

## Publish the package

```bash
limacharlie --oid "$OID" workflow publish --project demo --idempotency-key "demo-$(date +%s)" --wait 600
```

`--idempotency-key` names this request. Sending the same command with the
same key again, for example after a lost answer, does the work only once. A
new key is a new request.

The CLI uploads the project once. The region compiles it, runs the JSON
suite and grants the package to your organization. The command returns
`package_sha256` when the package is ready. If a different organization in
the region already published the same bytes, the region reuses that build. If the
wait ends first, the build goes on: see
[Publish the package](releases.md#publish-the-package).

## Activate it with two Hive records

Write the profile and the policy grants, then render both records:

```bash
echo '{}' > profile.json
echo '{"allow_manual": true, "inspect_step_values": true, "inspect_seconds": 86400}' > grants.json
limacharlie workflow render demo --project demo --profile default \
  --profile-file profile.json --policy-file grants.json --out deploy.yaml
```

`inspect_step_values` and `inspect_seconds` let you read what each step got
and returned, for a day after the run begins. Without them a run shows its
state and never its values, and a run that began before you turn them on
stays unreadable. See [Step values](data.md#step-values).

The first argument of `render` names both records, whatever `name` the
project has in `workflow.toml`.
`deploy.yaml` holds two enabled records: `workflow/demo` names the package
and the `default` profile, and `workflow_policy/demo` selects them and
allows manual starts. The renderer computes `package_sha256` and
`profile_sha256` offline. Push the file like any other configuration:

```bash
limacharlie --oid "$OID" sync push --config-file deploy.yaml --hive-workflow --hive-workflow-policy
limacharlie --oid "$OID" workflow status get demo
```

Writing the enabled policy is the activation. The status is `ready` when
new runs can start. If the platform refuses the policy write, the error
names the reason, for example `PACKAGE_NOT_SUBMITTED` when the package was
not published to this organization. See
[Write the policy](releases.md#write-the-policy).

## Start a run

```bash
echo '{"flag": true}' > inputs.json
limacharlie --oid "$OID" workflow run start demo --input-file inputs.json \
  --idempotency-key "run-$(date +%s)" --wait 600
```

`--wait 600` waits until the run has ended, at most 600 seconds, and prints
the run. The exit status is 0 when it completed. Set `RUN_ID` to its `run_id`
and look at its steps:

```bash
limacharlie --oid "$OID" workflow run graph --run-id "$RUN_ID"
```

The run graph shows each step with its state. To see what the run returned,
list its jobs, set `JOB_ID` to the `job_id` of the one job, and read its
values:

```bash
limacharlie --oid "$OID" workflow run jobs --run-id "$RUN_ID"
limacharlie --oid "$OID" workflow run io --run-id "$RUN_ID" --job-id "$JOB_ID"
```

`output` is the value of the job's last step, here what the workflow
returned: `{"flag": true}`. Add `--step-id` to read another step.

Start another run with
`{"flag": false}` and check that it takes `skip`: `workflow run graph` shows
the `skip` step. Once Workflows opens, the console shows the same: open the
workflow in **All workflows** and select **Canvas** to see the plan, and open
the run in **Runs** to see the plan with a state on each step.

## Next steps

- Change the flow and add a pytest test. See [Tests and local runs](testing.md).
- Read a detection, open a case or tell someone: these steps need
  [a few settings in the policy](actions.md). `limacharlie workflow policy draft`
  [writes them from your project](releases.md#check-the-policy-and-the-rules-offline)
  and lists what is left for you to fill in.
- Start the workflow from a [D&R rule](triggers.md#from-a-dr-rule), batching
  detections per host with a `key` and a `delay`.
- Add [live flags](data.md#flags-and-live-configuration) that operators can
  flip without a new release.
- Deploy the same records to [many organizations](multi-org.md) from Git.
