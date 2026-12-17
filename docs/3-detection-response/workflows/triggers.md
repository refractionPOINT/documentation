---
description: Start the currently approved Workflow release manually, from detections, signed webhooks, schedules or pinned child calls.
---

# Triggers

A trigger supplies inputs to an approved release. It does not approve a candidate
or bypass current policy, revocation, admission limits or input validation. Declare
the trigger in the package and grant its use in the policy.

## Manual and API starts

`POST /v1/workflows/{oid}/runs` takes `workflow`, an `inputs` object and
`idempotency_key`. It requires `workflow.exec`, and the policy must allow manual
starts. The response identifies the admitted run and selected release.

Keep the key with the exact request. Repeat it to recover an uncertain reply;
a new key can create another run. An accepted response is not a completed result.
Read the run and its events to follow progress.

## From a D&R rule

The D&R `start workflow` response action names a workflow and maps event values
to its inputs. The package must declare the D&R trigger and the policy must allow
the named rule. Saving a rule does not approve a package or grant the runtime an
identity.

Use the [response-action reference](../../8-reference/response-actions.md) for
supported input mapping. Templates produce strings; a supported typed path
preserves the selected JSON type. Missing or ambiguous inputs must not be replaced
with a fabricated value. Test a synthetic event and verify both the input schema
and the selected release before enabling a rule.

## Signed webhooks

A sender can start an approved webhook-enabled workflow using a shared-secret
signature. Configure the policy's `webhook_secret` through a Secret reference;
keep its value out of the project, command-line arguments and logs.

Send the exact input JSON bytes to `/v1/workflows/{oid}/webhooks/{workflow}` with
`Content-Type: application/json` and the three headers `X-Workflow-Timestamp`,
`X-Workflow-Id` and `X-Workflow-Signature`. Use the matching SDK's signing helper
for the exact signing format and timestamp validation. The retired `/hooks/`
path is not the package-based route.

The delivery ID is the mutation identity. Reformatting JSON after signing changes
the signed bytes. An uncertain delivery should retain its ID and content; changed
content under an existing identity is a conflict, not another run.

A webhook starts a run. It is not an approval, a signal or an authenticated
provider callback. Those have different authority and occurrence requirements.

## Schedules

Declare the schedule in the packaged project with its cron expression, IANA time
zone, missed-slot policy and schema-valid inputs. The policy must allow scheduled
starts. Changing a schedule changes the package and requires release preparation.

Choose whether an interrupted schedule should skip stale work or catch up once.
A catch-up is not a request to replay every missed minute. Read
`GET /schedules/{workflow}` for the selected release, schedule state and next due
time. Do not infer activation merely because a candidate contains a schedule.

Each accepted slot has a stable delivery identity. Admission limits and current
authority still apply. Use explicit time zones and test daylight-saving boundaries
when the schedule is tied to local business time.

## Subflows

A subflow calls a declared child alias with typed inputs. The parent release pins
the independently approved child release closure, and the child's policy must
allow subflow starts. Replacing a child package is a release change, not a mutable
lookup by display name.

Parent and child share bounded orchestration resources and lifecycle constraints.
See [Subflow orchestration](language.md#subflow) and [release tests](testing.md).
