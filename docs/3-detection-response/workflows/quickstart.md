---
description: Build a decision workflow, approve it for one organization, then run it with test inputs and replay the result.
---

# Quickstart

Build a workflow that takes a Boolean field called `flag`. When `flag` is true,
the workflow takes the `review` branch. Otherwise it takes `skip`. Both branches
return the original input. Neither contacts a provider or asks anyone to approve
an action.

Use a test organization with Workflows enabled. You'll need a second person to
approve the release in this example. Check the [permissions](index.md#permissions)
for each role before you start.

## Build the decision package

1. Open **Workflows** in the web app. Choose **Library**, then **Project**.
   Select `decision` in **Catalog**.
2. Read `flow.py`, `schema.json` and the two cases in `tests.json`. You can
   [ask the Assistant for an edit](projects.md#edit-a-project-with-the-assistant).
   Keep the starter logic for this walkthrough.
3. To replay the run later, add `capture_fields = ["input.flag"]` under the
   top-level `triggers` line in `workflow.toml`. This declares the field that
   the release policy can capture.
4. Select **Check JSON, TOML and lock files**. Fix any errors, then select
   **Upload private draft and build**. The build compiles the Python source.
5. Save the build ID. When the build succeeds, select **Open** next to the
   artifact digest. This opens the published package. Editing a file means
   you need to check and build it again.

If you work in Git, you can [build locally with the CLI or SDK](projects.md#build-a-decision-project)
and [publish the package](releases.md#publish-verified-content) instead. Make the
same `capture_fields` edit before building. Open the artifact by digest in
**Library** and continue here.

## Save a candidate and run the tests

Under **Candidate**, enter an unused workflow name such as `demo` and select
**Review**. For this project, keep the profile map `{"default":{}}`. The
workflow needs no credentials. Check the proposed artifact, select **Save**,
then open **Release**.

In **Governance**, choose `default`. Run **Tests** with empty objects for
configuration and child releases. Wait for the hosted test build to finish.
Check the report for both values of `flag`. A local test report cannot satisfy
the hosted test requirement.

## Approve and activate the release

For this new workflow, enter the following JSON in **Proposed** policy.
It allows manual starts and requires tests and review. It sets a one-hour
inspection window and a one-hour retention period for the synthetic flag.

```json
{
  "allow_manual": true,
  "require_tests": true,
  "require_review": true,
  "inspect_seconds": 3600,
  "inspect_fields": ["input.flag"],
  "capture": {
    "fields": ["input.flag"],
    "retention_seconds": 3600,
    "required": true
  }
}
```

1. Select **Review**. Check the artifact, profile, policy and test proof. Give
   the reviewer the release digest.
2. The reviewer enters that digest under **Release** in **Library**, checks
   the package, bindings, test results and proposed changes, then selects
   **Approve**. The reviewer must be a signed-in user who neither prepared
   the release nor contributed to it.
3. Return to **Governance** and prepare the same proposal again with **Review**.
   Check that the release and proof still match. Resolve any blockers other
   than `not_active`. Select **Activate** and confirm.
4. Check that **Current** shows the expected release and state `ready`. If
   someone changed the policy, refresh and [review the new version](releases.md#activate-with-a-conditional-policy-write).

## Run, inspect and replay

1. Open `demo` in **Library**. Enter `{"flag":true}` in **Inputs** and select
   **Start run**. Follow the run ID in the receipt or find the run under
   **Runs**.
2. Check **Timeline** and **Jobs** for `respond` and `review`. Look for
   `completed`. Select **Inspect** to check `input.flag` while inspection is
   allowed.
3. Under **Evidence**, leave **Candidate** empty and select **Replay**.
   Wait for the [comparison](testing.md#hosted-replay-jobs). For this
   unchanged package and complete input, expect `matched`.
4. Start a new run with `{"flag":false}` and check that it takes `skip`.
   Replay uses recorded inputs. Changing an input requires a new run or a test.

Next, [schedule the workflow](triggers.md#schedules) or add a
[provider action](actions.md). A release review authorizes a particular
deployment. An [action approval](operations.md#approvals) covers one proposed
change during a run.
