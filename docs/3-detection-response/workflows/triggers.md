---
description: How a Workflows run starts - manual and API starts, the D&R start workflow action, signed webhooks, schedules and subflows.
---

# Triggers

!!! warning "Experimental"
    Workflows is available to selected organizations during the experimental rollout. See [Workflows](index.md).

Every start names a workflow and supplies inputs that match its declared `inputs`. The run uses the source whose digest the policy approves at that moment, and keeps that definition until it ends.

| Trigger | Source needs | Policy needs | Caller needs |
| --- | --- | --- | --- |
| Manual (console, CLI, API) | nothing | `allow_manual: true` | `workflow.exec` |
| D&R rule | nothing | the rule in `dr_rules` | the rule's writer holds `workflow.exec` |
| Signed webhook | `"triggers": {"webhook": true}` | `webhook_secret` | the signing secret |
| Schedule | `triggers.schedule` | `allow_schedule: true` | no caller |
| Subflow | nothing | `allow_subflow: true` | a parent step pinning its digest |

## Manual and API starts

API paths are relative to `https://api.limacharlie.io/v1/workflows/{oid}`. Use a JWT in `Authorization: Bearer` for API calls. [Signed webhooks](#signed-webhooks) use their own authentication.

These examples assume the approved workflow takes a string `sid` and its policy allows manual starts. The [quickstart](quickstart.md#start-from-a-dr-rule) grants only a rule permission to start `inventory`. If you also need manual starts, have the policy reviewer enable `allow_manual` while preserving the rule and action grants.

```sh
limacharlie workflow run start inventory --idempotency-key enrollment-42 \
    --inputs-json '{"sid": "<sensor id>"}'
```

```http
POST /runs
{"workflow": "inventory", "inputs": {"sid": "<sensor id>"}, "idempotency_key": "enrollment-42"}
```

The answer is a receipt with the `run_id`, `state` and approved `sha256`. The idempotency key (1 to 128 bytes) is yours: if the answer is lost, send the same start again with the same key and inputs to get the same run. Reusing a key with other inputs or another workflow is a conflict (`409`). Keys are scoped to the organization and the caller for as long as the run is kept.

In the console, open the workflow and select **Start run**. Check the approved version, enter its inputs and review the prefilled idempotency key. You can enter your own key or select **Generate a key** for a fresh one. If someone changes the approval while the form is open, reopen it to load the new version.

For example, suppose the approved version takes a `host` and a newer draft takes a `ticket`. **Start run** asks for `host`. Use **Test** to simulate the draft with `ticket` before approving it.

If you cannot read the policy, the console cannot identify the approved version. When stored versions have different input fields, enter a JSON object matching the approved version. Ask a policy reviewer to confirm the fields if you are unsure.

## Start from a selected item

To check the mapping locally, use `limacharlie workflow launch suggest --file wf.json --kind detection`. Use `limacharlie workflow launch inputs --file wf.json --kind detection --item-file detection.json` to build inputs from a saved item. Neither command starts a run.

A source can declare how to fill its inputs from an item someone selected, such as a detection or a sensor. Add a root `launch` list. Each entry names a `kind` and maps declared input names to fields of the selected item:

```json
{
  "schema": 1,
  "inputs": {"detection_id": "string", "sid": "string", "reason": "string"},
  "launch": [
    {"kind": "detection", "bindings": {"detection_id": "detect_id", "sid": "sid"}},
    {"kind": "sensor", "bindings": {"sid": "sid"}}
  ],
  "steps": [
    {"id": "lookup", "use": "sensor.get", "with": {"sid": "$input.sid"}}
  ]
}
```

| `kind` | Fields a binding can name |
| --- | --- |
| `detection` | `detect_id`, `cat`, `sid` (strings), `detection` (object) |
| `sensor` | `sid`, `hostname` (strings), `sensor` (object) |
| `sensors` | `sids` (array) |
| `case` | `case_number` (number), `case_id` (string), `case` (object) |
| `event` | `event` (object), `sid`, `event_type` (strings) |
| `artifact` | `artifact_id`, `sid`, `path` (strings), `artifact` (object) |

- `launch` holds 1 to 6 entries, each with a different `kind` and at least one binding.
- The bound input must be declared with exactly the field's type. A `number` input cannot take a string field, and a `string` input cannot take an object.
- Inputs without a binding, such as `reason` above, are entered by the person who starts the run.
- Selecting an item never starts a run by itself. The person reviews the inputs and starts the run, which needs `allow_manual: true` and `workflow.exec` as any manual start does. The start call is the same `POST /runs`.
- The inputs come from the source the policy approves, including an approved earlier revision. A draft's `launch` list has no effect on starts until a policy approves it. A test of a draft can take its inputs from a selected item the same way, and a test calls nothing.
- When a source has no `launch` list, the console can suggest bindings for inputs with exact well-known names: `detection_id` or `detect_id`, `sid`, `sids`, `case_number`, `case_id` and `artifact_id`. A suggestion is never applied without the person confirming it.

## From a D&R rule

The `start workflow` response action starts one run. It needs no `report` and works on every rule target.

```yaml
respond:
  - action: start workflow
    workflow: inventory
    inputs:
      sid: "{{ .routing.sid }}"
      hostname: "{{ .routing.hostname }}"
      pid: {$path: event/PROCESS_ID}
```

- `workflow` is a literal workflow name.
- A string holding `{{` is a [template](../../4-data-queries/template-strings.md) and always renders a string. Other strings are literals.
- `{$path: <path>}` copies the value at that path with its own JSON type (number, boolean, object, list or null). Paths use `/` separators and `[N]` list indexes, as in detection operators. Use a single match with up to 32 segments and 512 bytes. A missing value or ambiguous match prevents delivery. Before enabling the rule, use a test event and confirm the run receives the expected value type. If typed paths are unavailable in your region, use string templates and declare string inputs.
- A wildcard in a `$path` or a template that uses `secret` or `pivot` prevents the rule from being saved.
- A match on an event restricted by a resource ACL, a missing input field or rendered inputs over 64 KiB prevent the run from starting.
- The policy's `dr_rules` must list the rule as `<hive>.<rule name>`, for example `general.register-device` for rule `register-device` in the `dr-general` hive.
- Each match starts a separate run.

## Signed webhooks

A signed webhook lets an outside system start a run without a LimaCharlie credential. The sender proves it knows a shared secret by signing each request.

1. Add `"triggers": {"webhook": true}` to the source, then have the policy approve the new digest.
2. Create a secret of at least 32 random bytes in the [secrets manager](../../7-administration/config-hive/secrets.md), for example with `openssl rand -hex 32`.
3. Set `"webhook_secret": "hive://secret/<name>"` on the policy. The policy writer needs read access to the secret.
4. Give the secret's exact content to the sender.

The sender posts the run inputs to:

```text
POST https://api.limacharlie.io/v1/workflows/{oid}/hooks/{workflow}
Content-Type: application/json
X-Workflow-Timestamp: <unix seconds>
X-Workflow-Id: <delivery id>
X-Workflow-Signature: <signature>
```

| Part | Rules |
| --- | --- |
| Body | A JSON object of the run inputs, at most 64 KiB, uncompressed, with no duplicate keys. No query string. |
| `X-Workflow-Timestamp` | Current Unix time in seconds, within 300 seconds of the service's clock |
| `X-Workflow-Id` | A unique ID for this delivery matching `^[A-Za-z0-9_-]{1,128}$`, such as a UUID |
| `X-Workflow-Signature` | 64 lowercase hex characters: HMAC-SHA256, keyed with the secret, of `timestamp + "." + oid + "." + workflow + "." + id + "." + body` |

To send a live delivery from the CLI, store the secret in a file readable only by the sender. The file must contain exactly the secret bytes. Replace `send` with `sign` to print just the path and signed headers without delivering anything. Treat the signed headers as sensitive.

```sh
limacharlie workflow webhook send inventory --body-file body.json --secret-file hook.key --id delivery-42
```

If you implement a sender yourself, sign the exact bytes sent over the wire. Reformatting JSON or adding a newline changes the signature. Keep the secret out of command-line arguments and logs.

- A valid request answers a run receipt. A delivery is sent once; the service never retries it.
- `X-Workflow-Id` is the delivery's idempotency key. Resending the same ID with the same body returns the same run, so a sender can safely repeat an uncertain delivery with a new timestamp and signature. The same ID with a different body is refused with `409`.
- A wrong signature, a timestamp out of range, a webhook that is not enabled in the approved source or a missing `webhook_secret` answers `403`. A malformed header or body answers `400`, a body over 64 KiB `413` and a content type other than `application/json` `415`.
- Requests are rate-limited per sender address and organization.
- To rotate the secret, update the secret's value and the sender together; requests signed with the old value fail from then on.

## Schedules

To run a daily inventory check at 09:00 in Vancouver, add this object at the root of a workflow that accepts a string input named `team`.

```json
{
  "triggers": {
    "schedule": {
      "cron": "0 9 * * *",
      "timezone": "America/Vancouver",
      "missed": "skip",
      "inputs": {"team": "inventory"}
    }
  }
}
```

Approve that exact version with `allow_schedule: true`. The first run is due at the next matching time after the service discovers the approved schedule. The five numeric cron fields specify minute, hour, day of month, month and day of week (Sunday is 0). Use an IANA time zone and supply all required inputs.

Choose `skip` if a late result would be stale. The service starts only a slot in the current minute. Choose `once` if the work still matters after an interruption. The service combines overdue slots into one catch-up run and resumes the schedule. Each slot uses a stable delivery key, so restarting a worker cannot duplicate an accepted slot.

## Subflows

A [`subflow` step](language.md#subflow) starts another workflow inside the current run. The child's policy must set `allow_subflow: true` and approve the digest the step pins.
