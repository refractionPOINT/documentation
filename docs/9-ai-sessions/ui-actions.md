# UI Actions

A UI Action adds your own button to the web app. An analyst opens a detection, a case, a sensor or a D&R rule, picks your button in the **Actions** menu, and LimaCharlie starts one of your [AI agents](dr-sessions.md#definition-mode) or [playbooks](../5-integrations/extensions/limacharlie/playbook.md) with the details of that item.

Use one when a person should decide when the work starts. Examples are "Triage with AI" on a detection, or "Collect evidence" on a sensor. If the work should always start by itself, use a [D&R rule](dr-sessions.md) instead.

## Create a UI Action

A UI Action is part of the record it starts. You add it to an `ai_agent` or `playbook` record, not to a separate list.

### In the web app

1. Open the AI agent (**AI** > **AI Agents**) or the playbook (**Automation** > **Playbooks**).
2. Under **UI Actions (optional)**, select **Add Action**.
3. Enter the button label and choose a location.
4. Save the record.

The button can take a few minutes to appear for people who already have the web app open. Reload the page to see it sooner.

### As code

Put the actions in the `ui_actions` list of the record's metadata (`usr_mtd`). This agent gets a button on every detection:

```yaml
data:
  prompt: You are a SOC analyst. Investigate the detection in the data block.
  anthropic_secret: hive://secret/anthropic-key
  lc_api_key_secret: hive://secret/triage-agent-key
  one_shot: true
  max_budget_usd: 2
usr_mtd:
  enabled: true
  ui_actions:
    - label: Triage with AI
      location: within_a_detection
```

Save it as `triage-agent.yaml`, check it, then write it:

```bash
limacharlie hive validate --hive-name ai_agent --key triage-agent --input-file triage-agent.yaml
limacharlie hive set --hive-name ai_agent --key triage-agent --input-file triage-agent.yaml
```

Each action has two fields, both required:

| Field | Description |
| --- | --- |
| `label` | The text of the button, up to 100 characters |
| `location` | Where the button appears. See [Locations](#locations) |

A record can have up to 10 actions. To show the same button in two places, add two actions.

## Locations

Your agent or playbook receives the details of the item the analyst was looking at.

| `location` | Where the button appears | What is sent |
| --- | --- | --- |
| `within_a_detection` | An open detection | `oid`, `detect_id`, `cat`, `routing`, `source_rule` |
| `within_a_case` | The side panel of a case | `oid`, `case_id`, `case_number`, `severity`, `status` |
| `within_a_sensor` | A sensor's **Overview** page | `oid`, `sid`, `hostname`, `platform`, `is_online` |
| `within_a_dr_rule` | A D&R rule's page | `oid`, `hive_name`, `rule_name` |

The full detection or case is not sent, only these fields. Give the agent the permissions to read the rest.

- **An AI agent** gets the details as event data, in the block [marked as untrusted](dr-sessions.md#untrusted-event-data). Write the prompt so that it refers to that data.
- **A playbook** gets them in `data["data"]`. No API key is sent, so its `sdk` argument is `None`. See [Playbook structure](../5-integrations/extensions/limacharlie/playbook.md#playbook-structure).

The button starts the work and does not wait for the result. Follow an agent in **AI** > **AI Sessions**.

## Permissions

The person who selects the button and the agent that does the work use different permissions.

| Who | Needs |
| --- | --- |
| Anyone who should see the button | `org.get`, plus read access to the record: `ai_agent.get` or `ai_agent.get.mtd` for an agent, `playbook.get` or `playbook.get.mtd` for a playbook |
| Anyone who starts an agent | `ai_agent.exec` |
| Anyone who starts a playbook | `ext.request` |
| Anyone who adds a button | Permission to edit the record: `ai_agent.set` or `playbook.set` |

An agent acts with the permissions of the API key in its record (`lc_api_key_secret`), not with those of the person who started it. Before you grant `ai_agent.exec`, check what the agent's key can do. See [`ai_agent.exec`](../8-reference/permissions.md#ai_agentexec-launch-a-configured-agent).

[Resource ACLs](../7-administration/access/resource-acls.md) apply. If a person cannot use the record or one of the secrets it names, the start is refused.

## Start an action from the API

List the actions of an organization with `GET /v1/orgs/{oid}/ui_actions` (needs `org.get`). Each one has a `label`, `location`, `source_hive` and `record_name`.

Start one with `POST /v1/orgs/{oid}/ui_actions/execute`:

```bash
curl -X POST "https://api.limacharlie.io/v1/orgs/YOUR_OID/ui_actions/execute" \
  -H "Authorization: Bearer $LC_JWT" \
  -H "Content-Type: application/json" \
  -d '{
    "source_hive": "ai_agent",
    "record_name": "triage-agent",
    "context_data": "{\"detect_id\": \"YOUR_DETECTION_ID\"}"
  }'
```

`context_data` is a string that holds JSON. The answer for an agent is:

```json
{
  "session_id": "YOUR_SESSION_ID",
  "was_existing": false,
  "was_debounced": false,
  "idempotent_key": "GENERATED_KEY"
}
```

If the record has a `debounce_key` and a session with that key is running, `was_debounced` is `true` and `session_id` is empty. The request is queued and starts when that session ends.

### Request fields

| Field | Applies to | Description |
| --- | --- | --- |
| `source_hive` | Both | `ai_agent` or `playbook`. Required |
| `record_name` | Both | Name of the record. Required |
| `context_data` | Both | Details for the agent or the playbook, as a JSON string |
| `overrides` | Agents | Changes for this run only. See below. Use `overrides.data` or `context_data`, not both |
| `idempotent_key` | Agents | Up to 256 letters, digits, `_`, `.`, `:` or `-`. A retry with the same key returns the same session instead of starting another |
| `trigger_source` | Agents | `ui_action` (default) or `api`. Recorded on the session |

No value may be a `hive://secret/` reference.

### Overrides

With `ai_agent.exec`, a caller can make a run narrower:

- `prompt`: added after the record's prompt
- `name`: the session's display name
- `data`: an object given to the agent as untrusted data
- `max_budget_usd`, `ttl_seconds`, `max_turns`: at or below the record's values
- `one_shot`: `true`

With `ai_agent.set` as well, a caller can go above those limits and change `model`, `effort`, `task_budget_tokens`, `permission_mode`, `allowed_tools`, `denied_tools`, `plugins` and `system_prompt_suffix`.

### Errors

A refused agent start answers with an `error` message and a `code`.

| Status | `code` | What to do |
| --- | --- | --- |
| 400 | `invalid_request` | Fix the request. The message names the field |
| 400 | `agent_disabled` | Enable the `ai_agent` record |
| 400 | `secret_unavailable` | A secret named in the record is missing, disabled, or not available to you |
| 400 | `no_credentials`, `no_lc_api_key` | Add the AI provider credentials or `lc_api_key_secret` to the record |
| 400 | `invalid_agent`, `rejected` | Fix the settings of the record |
| 403 | `unauthorized` | You need `ai_agent.exec` |
| 403 | `override_not_permitted` | The override needs `ai_agent.set` |
| 403 | `agent_acl_restricted`, `agent_segment_restricted` | You do not have access to this record |
| 404 | `agent_not_found` | Check the record name |
| 409 | `conflict` | A session with this `idempotent_key` is being created. Retry |
| 429 | `rate_limited` | Slow down and retry |
| 503 | `capacity`, `unavailable`, `not_configured`, `agent_lookup_failed` | Retry later |

If a 503 also has `"outcome_unknown": true`, the session may have started. Retry with the `idempotent_key` from the answer to get that session instead of a second one.

## UI Actions and Apps

[Apps](../apps/index.md) use the same location names, but they do something else.

| | UI Action | App |
| --- | --- | --- |
| What the analyst sees | A button in the **Actions** menu | A page you built, shown inside the web app |
| What it does | Starts an AI agent or a playbook in the background | Shows information and runs your own interface |
| Where you set it | `usr_mtd.ui_actions` of an `ai_agent` or `playbook` record | `locations` in the `app` record |
| Whose permissions are used | Those of the API key in the agent's record. A playbook gets no key | Those of the person viewing the app, limited to what the app asks for |

## See also

- [D&R-Driven Sessions](dr-sessions.md)
- [Tool Permissions & Profiles](tool-permissions.md)
- [Permissions](../8-reference/permissions.md#ai_agentexec-launch-a-configured-agent)
