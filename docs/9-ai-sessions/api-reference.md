# API Reference

This document provides a complete reference for the AI Sessions REST API and WebSocket protocol.

## Base URL

`https://ai.limacharlie.io`

## Authentication

All API requests require a valid LimaCharlie JWT token in the Authorization header:

```text
Authorization: Bearer <LC-JWT>
```

A browser cannot set that header on a WebSocket connection. Pass the token in the `Sec-WebSocket-Protocol` header instead:

```text
Sec-WebSocket-Protocol: access_token, <LC-JWT>
```

## Rate Limits

| Operation | Limit |
|-----------|-------|
| API requests | 10/second per user, with bursts of up to 20 |
| Maximum concurrent sessions | 10 per user |

A request over the first limit returns `429 rate_limit_exceeded`.

The per-user limits do not apply to [Create Organization Session](#create-organization-session). That call has its own, much higher, limit per organization. Over it, the call also returns `429 rate_limit_exceeded`.

---

## REST API Endpoints

### Registration

#### Register User

```text
POST /v1/register
```

Register the authenticated user for the AI Sessions platform.

##### Response: 200 OK

```json
{
  "registered": true,
  "registered_at": "2025-01-15T10:30:00Z"
}
```

Registering again is safe. It returns `200` with the original `registered_at`.

**Error Responses:**

- `401`: Invalid or missing JWT token

#### Deregister User

```text
DELETE /v1/register
```

Deregister the user and delete all associated data. This terminates all active sessions and deletes stored credentials.

##### Response: 200 OK

```json
{
  "deregistered": true
}
```

---

### Sessions

#### List Sessions

```text
GET /v1/sessions
```

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `status` | string | Filter by status: `starting`, `running`, `ended` |
| `limit` | integer | Max results (default 100, max 200) |
| `cursor` | string | Pagination cursor |

##### Response: 200 OK

```json
{
  "sessions": [
    {
      "id": "abc123",
      "status": "running",
      "region": "us-central1",
      "created_at": "2025-01-15T10:30:00Z",
      "started_at": "2025-01-15T10:30:05Z",
      "lc_auth_type": "jwt",
      "allowed_tools": ["Bash", "Read"],
      "denied_tools": ["Write"]
    }
  ],
  "next_cursor": "xyz789"
}
```

#### Create Session

```text
POST /v1/sessions
```

**Request Body:**

```json
{
  "lc_credentials": {
    "type": "org_api_key",
    "org_api_key": "xxxxxxxx"
  },
  "provider": "openai",
  "effort": "high",
  "allowed_tools": ["Bash", "Read", "Write"],
  "denied_tools": ["WebFetch"],
  "system_prompt_suffix": "For this session, only investigate hosts tagged prod-web."
}
```

`system_prompt_suffix` is optional text appended to the system prompt for this session only. When the profile also has a suffix, the profile suffix comes first, then a blank line, then this value. Maximum 65536 bytes; a longer value returns `400 system_prompt_suffix_too_long`.

`provider` is optional: one of `anthropic`, `openai`, `google`, `openrouter`. It overrides the profile's provider for this session; when both are omitted the session runs on Claude. See [AI Providers](providers.md).

`effort` is optional: the reasoning effort, one of `low`, `medium`, `high`, `xhigh`, `max`. It overrides the level of the session's profile. The session uses a profile when the request names one with `profile_id`, or, when the request sets no other session options, your default profile. When neither the request nor the profile sets a level, the model uses its own default. Any other value returns `400`. Higher levels use more tokens on your AI provider's bill. See [Reasoning effort](providers.md#reasoning-effort).

##### Response: 201 Created

```json
{
  "session": {
    "id": "abc123",
    "status": "starting",
    "region": "us-central1",
    "created_at": "2025-01-15T10:30:00Z"
  }
}
```

**Error Responses:**

- `400`: Invalid request body
- `403`: Not registered, or no stored credentials for the session's provider
- `409`: Maximum concurrent sessions (10) reached

#### Get Session

```text
GET /v1/sessions/{sessionId}
```

##### Response: 200 OK

```json
{
  "session": {
    "id": "abc123",
    "status": "running",
    "region": "us-central1",
    "created_at": "2025-01-15T10:30:00Z",
    "started_at": "2025-01-15T10:30:05Z",
    "model": "claude-sonnet-4-6",
    "effort": "high",
    "resolved_model": "claude-sonnet-4-6",
    "applied_effort": "high",
    "input_tokens": 18420,
    "cache_read_input_tokens": 152300,
    "cache_creation_input_tokens": 13480,
    "cache_creation_5m_input_tokens": 0,
    "cache_creation_1h_input_tokens": 13480,
    "output_tokens": 9120,
    "total_cost_usd": 0.29,
    "allowed_tools": ["Bash", "Read"],
    "denied_tools": ["Write"]
  }
}
```

An ended session also has `terminated_at`, `end_reason` and, when they apply, `exit_code` and `end_error` (why it ended abnormally). These fields are absent until they are set.

`effort` is the reasoning effort the session was created with. It is absent when the session uses the model's default.

`resolved_model` and `applied_effort` are the model and reasoning effort that actually ran. Both are absent until they are known, and `applied_effort` is absent when no level was sent: for a model with no effort setting, or when no level was set and the model has no known default. See [List Organization Sessions](#list-organization-sessions).

`input_tokens` counts input not served from the prompt cache. `cache_read_input_tokens` and `cache_creation_input_tokens` count input read from and written to the provider's prompt cache, so the total input is the sum of the three. `cache_creation_5m_input_tokens` and `cache_creation_1h_input_tokens` split the cache writes between the 5-minute and the 1-hour cache, and are absent when the split is not known. See [Token counts](session-ended-event.md#token-counts) and [Cache writes by cache lifetime](session-ended-event.md#cache-writes-by-cache-lifetime). Token and cost totals are saved when the session hibernates or ends.

`limit_reached` is present on an ended session that its `max_turns` or `max_budget_usd` limit stopped, with the value `max_turns` or `max_budget_usd`. `end_reason` does not change for such a session. See [Sessions stopped by a limit](session-ended-event.md#sessions-stopped-by-a-limit).

#### Rename Session

```text
PATCH /v1/sessions/{sessionId}
```

Update a session's user-facing name. The name is metadata over the session
record, so renaming works in every state, `ended` included.

##### Request Body

```json
{
  "name": "Ransomware triage - host WIN-DC01"
}
```

Leading and trailing whitespace is trimmed. The trimmed name must be non-empty
and at most 200 characters.

##### Response: 200 OK

Returns the updated session in the same shape as [Get Session](#get-session).

```json
{
  "session": {
    "id": "abc123",
    "name": "Ransomware triage - host WIN-DC01",
    "status": "running",
    "region": "us-central1",
    "created_at": "2025-01-15T10:30:00Z"
  }
}
```

**Error Responses:**

- `400`: Missing or malformed body, empty name (`name_required`), or a name over 200 characters (`name_too_long`)
- `403`: The session belongs to another user
- `404`: No such session

#### Terminate Session

```text
DELETE /v1/sessions/{sessionId}
```

##### Response: 200 OK

```json
{
  "terminated": true
}
```

#### Delete Session Record

```text
DELETE /v1/sessions/{sessionId}/record
```

Delete a terminated session from history. Only sessions in the `ended` state can be deleted. This also deletes its stored conversation, including the full transcript. Without this call, ended sessions are deleted 90 days after they end (see [Session History and Retention](session-history.md)).

##### Response: 200 OK

```json
{
  "removed": true
}
```

#### Fork Preflight Check

```text
GET /v1/sessions/{sessionId}/fork-preflight
```

Inspect a source session before forking. Reports whether the source can be forked, a suggested name, and any MCP servers the source uses that are missing from the forker's profile (these must be acknowledged when forking).

Forking your own session needs no special permission. Forking a session owned by the organization (an API/D&R session) requires the `ai_agent.set` permission on the org.

##### Query Parameters

| Parameter | Description |
|-----------|-------------|
| `profile_id` | The forker's profile ID. Defaults to the caller's default profile if omitted. |

##### Response: 200 OK

```json
{
  "source_session_id": "abc123",
  "source_session_type": "user",
  "source_status": "ended",
  "source_name": "Investigation 2025-01-15",
  "source_lifetime_days": 3,
  "default_fork_name": "Fork of Investigation 2025-01-15",
  "source_mcp_servers": ["virustotal"],
  "missing_mcps": ["virustotal"],
  "is_forkable": true,
  "is_forkable_reason": "",
  "history_available": true
}
```

`source_session_type` is `user` or `api`. When `missing_mcps` is non-empty, pass those names in `acknowledge_missing_tools` on the fork request.

#### Fork Session

```text
POST /v1/sessions/{sessionId}/fork
```

Create a new session forked from the given source. The fork inherits the source's conversation context but starts with the forker's profile. Its reasoning effort comes from the same place as its model: the fork profile for Claude sessions, the source session for other providers. The source must be in a forkable state (dormant or ended, within its retention window).

All fields are optional:

```json
{
  "name": "Continued investigation",
  "profile_id": "profile-xyz",
  "initial_prompt": "Pick up where the previous session left off and check the new IOCs.",
  "acknowledge_missing_tools": ["virustotal"]
}
```

| Field | Type | Description |
|-------|------|-------------|
| `name` | string | Name for the forked session (defaults to a derived name). |
| `profile_id` | string | Profile to use for the fork (defaults to the caller's default profile). |
| `initial_prompt` | string | Initial prompt for the forked session. |
| `acknowledge_missing_tools` | array | MCP servers present in the source but missing from the fork profile, acknowledged by the caller. |

##### Response: 201 Created

Returns the new session object, the same shape as [Create Session](#create-session). The new session's `forked_from_session_id` field references the source.

##### Errors

| Status | Meaning |
|--------|---------|
| `403` | Forking an org-owned session without the `ai_agent.set` permission. |
| `409` | Source is not in a forkable state, a create/fork/resume is already in progress, or the maximum number of concurrent sessions is reached (`max_sessions_reached`). |
| `410` | Source workspace archive is no longer available. |
| `412` | Source uses MCP servers missing from the fork profile; acknowledge them via `acknowledge_missing_tools`. |

---

### Organization Sessions

These endpoints cover sessions owned by your organization: sessions started by D&R rules, the API, the CLI or another LimaCharlie feature. They use the same base URL as the rest of the API. Send the organization ID in the `X-LC-OID` header, and the credential in the `Authorization` header:

```text
Authorization: Bearer <LC-JWT or API key>
X-LC-OID: <organization ID>
```

The credential can be a JWT for that organization or a LimaCharlie API key. For a user API key, also send the user ID in `X-LC-UID`. Reads need the `ai_agent.get` permission. Terminating needs `ai_agent.set` and a JWT. Terminating with an API key returns `401`.

Ended sessions stay available for 90 days after they end. See [Session History and Retention](session-history.md).

#### Create Organization Session

```text
POST /v1/api/sessions
```

Starts a session owned by the organization, without a D&R rule. Use it to start an agent from your own automation, such as a SOAR or a scheduled job. To start an `ai_agent` record you already saved, [start it as a UI Action](ui-actions.md#start-an-action-from-the-api) instead: LimaCharlie then reads the secrets for you.

Authenticate with a JWT or an API key that is valid for the organization, and send `X-LC-OID`. For a user API key, also send `X-LC-UID`.

```bash
curl -X POST "https://ai.limacharlie.io/v1/api/sessions" \
  -H "Authorization: Bearer $LC_API_KEY" \
  -H "X-LC-OID: YOUR_OID" \
  -H "Content-Type: application/json" \
  -d @- <<EOF
{
  "prompt": "List the sensors that went offline in the last 24 hours and summarize them.",
  "name": "offline-sensors-report",
  "anthropic_key": "$ANTHROPIC_API_KEY",
  "lc_api_key": "$AGENT_LC_API_KEY",
  "idempotent_key": "offline-report-2026-12-01",
  "profile": {
    "allowed_tools": ["Bash(limacharlie:*)"],
    "max_turns": 30,
    "max_budget_usd": 1.0
  }
}
EOF
```

This call does not resolve `hive://secret/` references in credentials. Send the real values, and keep them in your own secret store. A reference returns `400`.

##### Request fields

| Field | Description |
|-------|-------------|
| `prompt` | The instructions for the agent. Required. |
| `provider` | `anthropic` (default), `openai`, `google` or `openrouter`. |
| AI credentials | Exactly one set, for the chosen provider. Required. See the next table. |
| `lc_api_key` | The LimaCharlie API key the agent works with. The agent has only the permissions of this key. |
| `lc_uid` | The user ID. Required when `lc_api_key` is a user API key. |
| `name` | Display name of the session. |
| `agent_name` | Name of the agent, used to group [usage](#organization-usage). |
| `trigger_source`, `trigger_rule`, `trigger_detect_id` | Free-form notes on what started the session. `trigger_detect_id` holds up to 256 characters. |
| `idempotent_key` | For 24 hours, a second request with the same key returns the first session instead of starting another. |
| `debounce_key` | Only one session per key runs at a time. A request sent meanwhile is queued and starts when the active session ends. |
| `system_prompt_suffix` | Text added to the system prompt, after the profile's own suffix. Up to 65536 bytes. |
| `profile` | Settings of the session. See [Profile fields](#profile-fields). |

##### AI credentials

| Provider | Send one of |
|----------|-------------|
| `anthropic` | `anthropic_key`, `bedrock`, `vertex` or `federation` |
| `openai` | `openai_api_key` (with optional `openai_org_id` and `openai_project_id`) or `azure_openai` |
| `google` | `google_api_key` or `vertex` |
| `openrouter` | `openrouter_api_key` |

Four of these are objects:

- `bedrock`: `region`, and either `bearer_token`, or `access_key_id` and `secret_access_key` with an optional `session_token`
- `vertex`: `project_id`, `region`, `service_account_json`
- `azure_openai`: `endpoint`, `deployment_name`, `api_version`, `api_key`
- `federation`: `organization_id`, `federation_rule_id`, `service_account_id`, `workspace_id`. See [Workload Identity Federation](workload-identity-federation.md).

##### Profile fields

All are optional: `allowed_tools`, `denied_tools`, `permission_mode`, `mcp_servers`, `registry_mcp_servers` (up to 50), `model`, `effort`, `max_turns`, `max_budget_usd`, `task_budget_tokens`, `ttl_seconds`, `one_shot`, `plugins`, `environment` and `system_prompt_suffix`. They work as in [D&R-driven sessions](dr-sessions.md).

Two defaults to know: `one_shot` is `true`, so the session ends when the agent finishes, and a session lasts at most 1 hour unless you set `ttl_seconds` (up to 24 hours).

##### Response: 201 Created

```json
{
  "session_id": "abc123",
  "status": "starting",
  "created_at": "2026-12-01T10:30:00Z",
  "idempotent_key": "offline-report-2026-12-01"
}
```

The call returns before the agent has done its work. Follow the session with [Get Organization Session](#get-organization-session), read its [history](#get-organization-session-history), or match its [`ai_session_ended` event](session-ended-event.md) in a D&R rule.

A `200` means that no new session was started:

- `"was_existing": true`: `session_id` is the session already started with this `idempotent_key`.
- `"was_debounced": true`: another session with this `debounce_key` is running. `session_id` is empty until the queued request starts.

##### Errors

| Status | Error code | Meaning |
|--------|-----------|---------|
| `400` | `invalid_request` | A field is missing or wrong, or a credential is a `hive://secret/` reference |
| `401` | `unauthorized` | The credential or `X-LC-OID` is missing, or they do not match |
| `403` | `provider_not_enabled` | This AI provider is not available |
| `409` | `conflict` | A session with this `idempotent_key` is being created. Retry |
| `422` | `provider_key_rejected`, `provider_credit_exhausted` | The AI provider refused the key, or its credit has run out |
| `429` | `rate_limit_exceeded` | Too many requests. Slow down and retry |
| `503` | `session_capacity_unavailable` | No capacity right now. Retry later |

The request body can be up to 1 MB.

#### List Organization Sessions

```text
GET /v1/org/sessions
```

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `status` | string | Filter by status: `starting`, `running`, `hibernating`, `dormant`, `resuming`, `ended` |
| `limit` | integer | Max results (default 100, max 200) |
| `cursor` | string | Pagination cursor from the previous response |

##### Response: 200 OK

```json
{
  "sessions": [
    {
      "id": "abc123",
      "status": "ended",
      "name": "investigate-ws-042",
      "agent_name": "detection-investigator",
      "created_at": "2026-12-01T10:30:00Z",
      "trigger_source": "dr-rule",
      "trigger_rule": "encoded-powershell-command",
      "model": "claude-sonnet-4-6",
      "resolved_model": "claude-sonnet-4-6",
      "applied_effort": "high",
      "input_tokens": 18420,
      "cache_read_input_tokens": 152300,
      "cache_creation_input_tokens": 13480,
      "cache_creation_5m_input_tokens": 0,
      "cache_creation_1h_input_tokens": 13480,
      "output_tokens": 9120,
      "total_cost_usd": 0.29,
      "end_reason": "completed",
      "limit_reached": "max_turns",
      "is_forkable": true
    }
  ],
  "next_cursor": "xyz789"
}
```

`input_tokens` counts input not served from the prompt cache. `cache_read_input_tokens` and `cache_creation_input_tokens` count input read from and written to the provider's prompt cache, so the total input is the sum of the three. `cache_creation_5m_input_tokens` and `cache_creation_1h_input_tokens` split the cache writes by cache lifetime, and are left out when the split is not known. `limit_reached` names the limit that stopped the session, and is left out when no limit did. Token and cost fields are left out while they are `0`. See [Token counts](session-ended-event.md#token-counts) for which providers report cache tokens. [Get Session](#get-session) returns the same fields for your own sessions, always present, except `cache_creation_5m_input_tokens`, `cache_creation_1h_input_tokens`, `limit_reached`, `resolved_model` and `applied_effort`, which follow the rules above and below. Get Organization Session returns the same fields as the list.

`model` is the model the session was configured with, which can be an alias such as `sonnet`. `resolved_model` is the model that actually ran the session, as the AI provider reported it. `applied_effort` is the reasoning effort the session sent, whether you chose it or the model's default applied. Both are left out until they are known and when none applies: `applied_effort` is left out for a model that takes no effort setting. They match `model` and `effort` in the [`ai_session_ended` event](session-ended-event.md#model-and-effort).

`next_cursor` is empty when there are no more results. The list is paginated and ordered from newest to oldest, so it stays fast for organizations with many sessions. The `initial_prompt` field is cut in the list. Use [Get Organization Session](#get-organization-session) for the full session.

#### Get Organization Session

```text
GET /v1/org/sessions/{sessionId}
```

Returns `{"session": {...}}`, where `session` has the same shape as an entry of the list. Returns `404` when the session does not exist or is past retention.

#### Terminate Organization Session

```text
DELETE /v1/org/sessions/{sessionId}
```

Terminates a running session. Returns `{"terminated": true}`. Returns `409` when the session has already ended.

#### Get Organization Session History

```text
GET /v1/org/sessions/{sessionId}/history
```

Returns the most recent part of the conversation, up to about 2 MiB compressed. It works for running and ended sessions.

##### Response: 200 OK

```json
{
  "messages": [ { "type": "user", "timestamp": "2026-12-01T10:30:00Z", "payload": { "text": "..." } } ],
  "truncated": false,
  "full_history_available": true
}
```

| Field | Description |
|-------|-------------|
| `messages` | The messages, oldest first. |
| `truncated` | `true` when older messages exist that are not in this response. |
| `full_history_available` | `true` when [Download Full History](#download-full-history) works for this session. |

The same `truncated` and `full_history_available` fields are returned by `GET /v1/sessions/{sessionId}/history` for your own sessions.

#### Download Full History

```text
GET /v1/org/sessions/{sessionId}/history/full
GET /v1/sessions/{sessionId}/history/full
```

Returns a link to the complete transcript of an **ended** session. The first form needs `ai_agent.get`. The second form is for sessions you own.

##### Response: 200 OK

```json
{
  "url": "https://storage.googleapis.com/...",
  "expires_at": "2026-12-01T18:15:00Z",
  "size_bytes": 482113,
  "content_type": "application/gzip",
  "filename": "ai-session-abc123.json.gz"
}
```

The link is valid for 15 minutes. The file is gzip-compressed JSON of the form `{"session_id": "...", "messages": [...]}`.

**Error Responses:**

- `404`: No such session, the session is past the 90 day retention, or it has no history
- `409 session_running`: The session has not ended yet (it is running or waiting)

#### Organization Usage

```text
GET /v1/org/usage/identities
GET /v1/org/usage/identities/{identity}
GET /v1/org/usage/agents
GET /v1/org/usage/agents/{agent}
```

Returns usage by the identity that started the sessions, such as an API key (`identities`), or by agent name (`agents`). Use it to see which key or agent spends the most. Needs `ai_agent.get`.

The first route of each pair returns the names that have data, as `{"identities": [...]}` or `{"agents": [...]}`. The second returns the usage of one name, in hourly points for the last 7 days:

```json
{
  "agent": "detection-investigator",
  "usage": [
    {
      "hour": "2026120110",
      "input_tokens": 18420,
      "output_tokens": 9120,
      "cost_usd": 0.29
    }
  ]
}
```

For an identity, the first field is `identity` instead of `agent`. `hour` is `YYYYMMDDHH` in UTC. Points are ordered from oldest to newest, and `usage` is empty when there is nothing to show. URL-encode the name in the path. A name that contains `:` returns `400`. A session counts under `agents` only when it has an `agent_name`.

In the terminal, [`limacharlie ai usage`](cli.md#limacharlie-ai-usage) shows the usage by identity.

---

### Profiles

#### List Profiles

```text
GET /v1/profiles
```

##### Response: 200 OK

```json
{
  "profiles": [
    {
      "id": "profile123",
      "name": "Investigation",
      "description": "Profile for security investigations",
      "is_default": true,
      "allowed_tools": ["Bash", "Read"],
      "denied_tools": ["Write"],
      "permission_mode": "acceptEdits",
      "provider": "anthropic",
      "model": "claude-sonnet-4-6",
      "effort": "high",
      "max_turns": 100,
      "max_budget_usd": 10.0,
      "created_at": "2025-01-15T10:30:00Z",
      "updated_at": "2025-01-15T10:30:00Z"
    }
  ]
}
```

#### Create Profile

```text
POST /v1/profiles
```

**Request Body:**

```json
{
  "name": "Investigation",
  "description": "Profile for security investigations",
  "allowed_tools": ["Bash", "Read", "Grep"],
  "denied_tools": ["Write", "Edit"],
  "permission_mode": "acceptEdits",
  "provider": "anthropic",
  "model": "claude-sonnet-4-6",
  "effort": "high",
  "max_turns": 100,
  "max_budget_usd": 10.0,
  "task_budget_tokens": 200000,
  "system_prompt_suffix": "You are assisting the SOC team. Always cite sensor IDs in findings.",
  "mcp_servers": {
    "virustotal": {
      "type": "http",
      "url": "https://vt-mcp.example.com",
      "headers": {
        "x-apikey": "hive://secret/vt-api-key"
      }
    }
  },
  "is_default": false
}
```

`max_budget_usd` is the hard spending cap. `task_budget_tokens` is the token budget the model sees (`0` shows none; otherwise at least `20000`). If it is omitted, the budget is derived from `max_budget_usd`. See [How the Token Budget Works](dr-sessions.md#how-the-token-budget-works).

The `system_prompt_suffix` is free-form text appended to the agent's system prompt for sessions launched from this profile (max 65536 bytes). It is copied onto the session when the session is created, so editing the profile later does not change sessions already running. To add text for a single session, pass `system_prompt_suffix` on `POST /v1/sessions`; it is appended after the profile suffix, separated by a blank line, and has the same 65536-byte cap.

**Profile-specific Error Responses:**

- `400 system_prompt_suffix_too_long`: the supplied suffix exceeds 65536 bytes (also returned by `PUT /v1/profiles/{profileId}` and `POST /v1/sessions`)

##### Response: 201 Created

```json
{
  "profile": {
    "id": "profile123",
    "name": "Investigation",
    ...
  }
}
```

`provider` is optional: one of `anthropic`, `openai`, `google`, `openrouter` (default `anthropic`). `model` must be valid for the chosen provider; when omitted, the provider's default model is used. See [AI Providers](providers.md).

`effort` is optional: the reasoning effort for sessions launched from this profile, one of `low`, `medium`, `high`, `xhigh`, `max`. Omit it to let the model choose. Any other value returns `400`. `PUT /v1/profiles/{profileId}` takes the same field. See [Reasoning effort](providers.md#reasoning-effort).

**Error Responses:**

- `400`: Invalid request body
- `409`: Maximum profiles (10) reached

#### Get Profile

```text
GET /v1/profiles/{profileId}
```

#### Update Profile

```text
PUT /v1/profiles/{profileId}
```

The request replaces the whole profile. Send every field you want to keep. A field you leave out is cleared, except `provider`, which keeps its value.

#### Delete Profile

```text
DELETE /v1/profiles/{profileId}
```

> Note: You can delete the default profile. You then have no default profile until you set another one.

#### Set Default Profile

```text
POST /v1/profiles/{profileId}/default
```

#### Capture Session as Profile

```text
POST /v1/sessions/{sessionId}/capture-profile
```

**Request Body:**

```json
{
  "name": "My Session Config",
  "description": "Captured from session abc123"
}
```

---

### Profile Memory Bank

Each profile can carry a small set of markdown files that get mounted into the runner's `/workspace/.memory/` whenever a session is launched from the profile. See [Profile Memory Bank](profile-memory.md) for an overview and limits.

#### List memory entries

```text
GET /v1/profiles/{profileId}/memories
```

Returns metadata only. Bodies are excluded, so the response stays small for profiles with many entries.

```json
{
  "memories": [
    {
      "path": "preferences.md",
      "size": 412,
      "content_hash": "9b2f…",
      "created_at": "2026-05-01T10:14:32Z",
      "updated_at": "2026-05-04T08:02:11Z"
    }
  ]
}
```

#### Read a memory entry

```text
GET /v1/profiles/{profileId}/memories/content?path=<memory-path>
```

The `path` is URL-encoded; it must satisfy the [naming rules](profile-memory.md#layout-and-limits).

#### Create or update a memory entry

```text
PUT /v1/profiles/{profileId}/memories/content?path=<memory-path>
```

**Request Body:**

```json
{
  "content": "## Acme Corp\n- single-tenant deployment\n- compliance: SOC2"
}
```

Returns `201` on insert, `200` on update or no-op (when the supplied content matches the existing body byte-for-byte).

```json
{
  "path": "projects/acme.md",
  "size": 63,
  "content_hash": "9b2f…",
  "created": true,
  "changed": true,
  "created_at": "2026-05-01T10:14:32Z",
  "updated_at": "2026-05-01T10:14:32Z"
}
```

`created` is `true` on first insert. `changed` is `false` when the content matched the stored entry and nothing was written.

| Failure | Response |
|---|---|
| Invalid path | `400 invalid_memory_path` |
| Body exceeds 64 KiB | `413 memory_content_too_large` |
| Profile already holds 100 entries | `409 max_memories_reached` |
| Profile aggregate would exceed 5 MiB | `409 memory_quota_exceeded` |

#### Delete a memory entry

```text
DELETE /v1/profiles/{profileId}/memories/content?path=<memory-path>
```

Deleting a profile also deletes every entry in its bank.

---

### Claude Authentication

#### Start OAuth Flow

```text
POST /v1/auth/claude/start
```

##### Response: 200 OK

```json
{
  "oauth_session_id": "oauth123",
  "expires_in": 300,
  "message": "Poll /auth/claude/url for the OAuth URL"
}
```

#### Get OAuth URL

```text
GET /v1/auth/claude/url?session_id={oauth_session_id}
```

##### Response: 200 OK (URL Ready)

```json
{
  "status": "url_ready",
  "url": "https://console.anthropic.com/oauth/authorize?...",
  "message": "Visit the URL to authorize"
}
```

##### Response: 200 OK (Pending)

```json
{
  "status": "pending",
  "message": "Waiting for OAuth URL to be generated"
}
```

#### Submit OAuth Code

```text
POST /v1/auth/claude/code
```

**Request Body:**

```json
{
  "session_id": "oauth123",
  "code": "authorization_code_from_anthropic"
}
```

##### Response: 200 OK

```json
{
  "success": true,
  "status": "completed",
  "message": "Claude credentials stored successfully"
}
```

#### Store API Key

```text
POST /v1/auth/claude/apikey
```

**Request Body:**

```json
{
  "api_key": "sk-ant-api03-xxxxx"
}
```

##### Response: 200 OK

```json
{
  "success": true,
  "message": "API key stored successfully"
}
```

#### Store Bedrock Credentials

```text
POST /v1/auth/claude/bedrock
```

Routes Claude through AWS Bedrock for this user. Send the fields directly in the JSON body, without a surrounding `bedrock` object or `_secret` suffixes. Supply either `(access_key_id + secret_access_key)` (with optional `session_token` for STS / SSO temporary credentials) or `bearer_token`. `region` is always required.

**Request Body:**

```json
{
  "region": "us-east-1",
  "access_key_id": "AKIA...",
  "secret_access_key": "...",
  "session_token": "..."
}
```

`session_token` is optional. To authenticate with a Bedrock API key instead, replace the three credential fields with `"bearer_token": "..."`.

For London, set `region` to `eu-west-2`. Set the Bedrock model separately in the session profile's `model` field, for example `anthropic.claude-sonnet-5-5` for London in-region inference. A geographic or global inference profile can route outside the UK even with this region. See [UK / London setup](alternative-providers.md#uk-london-setup).

A `200` response confirms that the credentials were stored, not that AWS accepted them or that the model is available. Start a new session with the intended profile to verify access. Temporary credentials must be replaced before expiry.

##### Response: 200 OK

```json
{
  "success": true,
  "message": "Bedrock config stored successfully"
}
```

**Error Responses:**

- `400 invalid_bedrock_config`: missing `region`, missing both credential pair and bearer token, mismatched access-key pair, or `session_token` without the access-key pair
- `403 not_registered`: user has not called `POST /v1/register` yet

For [SOC Bots](soc-bots.md#bedrock-routing), set the main model separately in the bot configuration. With Bedrock credentials for London, use provider `anthropic` and model `anthropic.claude-opus-5-5` for direct Opus 5.5 inference. Existing bots keep their configured model when you update credentials.

> Storing Bedrock credentials replaces any previously stored API key, OAuth token, or Vertex config. A user holds one Claude credential at a time. See [Alternative AI Providers](alternative-providers.md#amazon-bedrock) for IAM, region, and model ID details.

#### Store Vertex Credentials

```text
POST /v1/auth/claude/vertex
```

Routes Claude through Google Cloud Vertex AI for this user. `service_account_json` is the literal contents of the service-account JSON key, meaning the entire downloaded file as a JSON string.

**Request Body:**

```json
{
  "project_id": "my-gcp-project",
  "region": "us-east5",
  "service_account_json": "{\"type\":\"service_account\",\"project_id\":\"...\",\"private_key\":\"...\"}"
}
```

##### Response: 200 OK

```json
{
  "success": true,
  "message": "Vertex config stored successfully"
}
```

**Error Responses:**

- `400 invalid_vertex_config`: missing `project_id`, `region`, or `service_account_json`
- `403 not_registered`: user has not called `POST /v1/register` yet

> Storing Vertex credentials replaces any previously stored API key, OAuth token, or Bedrock config. The service-account JSON is encrypted at rest and is never returned by the status endpoint. See [Alternative AI Providers](alternative-providers.md#google-cloud-vertex-ai) for GCP-side setup, region selection, and model ID format.

#### Get Credential Status

```text
GET /v1/auth/claude/status
```

##### Response: 200 OK

```json
{
  "has_credentials": true,
  "credential_type": "api_key",
  "created_at": "2025-01-15T10:30:00Z"
}
```

`credential_type` is one of `api_key`, `oauth_token`, `bedrock`, `vertex`, or `federation`, whichever was stored most recently. Secrets themselves (API keys, OAuth tokens, AWS keys, service-account JSON) are never returned.

#### Delete Credentials

```text
DELETE /v1/auth/claude
```

#### Workload Identity Federation

```text
GET  /v1/federation/issuer[?oid=<oid>]   # Issuer URL, audience and subject to register in the Claude Console
POST /v1/credentials/federation          # Store Anthropic federation IDs as your Claude credential
```

`GET /v1/federation/issuer` without `oid` returns the values for your own user sessions; with `oid` it returns them for that organization's agents and requires the `ai_agent.get` permission on it. `POST /v1/credentials/federation` takes `organization_id`, `federation_rule_id`, `service_account_id` and an optional `workspace_id`, and replaces your current Claude credential. Remove it with `DELETE /v1/auth/claude`. See [Anthropic Workload Identity Federation](workload-identity-federation.md).

---

### Provider Credentials

Credentials for the non-Claude providers are managed under `/v1/credentials`. Request body shapes and examples are on the [AI Providers](providers.md) page; the full schemas are in the OpenAPI specification served by the service at `GET /openapi`.

#### Get Credential Status (All Providers)

```text
GET /v1/credentials
```

##### Response: 200 OK

```json
{
  "providers": {
    "anthropic":  {"has_credentials": true, "type": "oauth_token", "created_at": "2026-08-01T12:00:00Z"},
    "openai":     {"has_credentials": true, "type": "api_key", "created_at": "2026-08-10T09:30:00Z"},
    "google":     {"has_credentials": false},
    "openrouter": {"has_credentials": false}
  }
}
```

#### Store and Delete Provider Credentials

```text
POST   /v1/credentials/openai         # OpenAI API key
POST   /v1/credentials/openai/azure   # Azure OpenAI configuration
DELETE /v1/credentials/openai

POST   /v1/credentials/google         # Google AI Studio API key
POST   /v1/credentials/google/vertex  # Vertex AI service account (Gemini)
DELETE /v1/credentials/google

POST   /v1/credentials/openrouter     # OpenRouter API key
DELETE /v1/credentials/openrouter
```

Storing a credential replaces any previous credential for that provider. `DELETE` removes it immediately. You can store only one Vertex AI service account at a time: storing one for Gemini removes a Vertex credential stored for Claude, and the reverse.

---

### File Transfer

#### Request Upload URL

```text
POST /v1/io/sessions/{sessionId}/upload
```

**Request Body:**

```json
{
  "filename": "data.csv",
  "content_type": "text/csv",
  "size": 1024
}
```

##### Response: 200 OK

```json
{
  "upload_url": "https://storage.googleapis.com/...",
  "upload_id": "upload123",
  "target_path": "/workspace/uploads/data.csv",
  "expires_at": "2025-01-15T11:30:00Z"
}
```

**Error Responses:**

- `413`: File size exceeds limit (100 MB)

#### Notify Upload Complete

```text
POST /v1/io/sessions/{sessionId}/upload/complete
```

**Request Body:**

```json
{
  "upload_id": "upload123"
}
```

##### Response: 200 OK

```json
{
  "success": true,
  "path": "/workspace/uploads/data.csv"
}
```

#### Request Download URL

```text
POST /v1/io/sessions/{sessionId}/download
```

**Request Body:**

```json
{
  "path": "/workspace/output.txt"
}
```

##### Response: 202 Accepted

```json
{
  "accepted": true,
  "message": "Download request accepted. URL will be sent via WebSocket."
}
```

The signed URL arrives as a [`download_url`](#download_url) message on the session's WebSocket, so connect to it before you send this request.

---

## WebSocket Protocol

### Connection

**Endpoint:**

```text
wss://ai.limacharlie.io/v1/ws/sessions/{sessionId}
```

**Authentication:**

- Header: `Authorization: Bearer <JWT>`
- Header, for browsers: `Sec-WebSocket-Protocol: access_token, <JWT>`

**Sessions owned by an organization** have two ways to connect:

| Endpoint | Use it to | JWT |
|----------|-----------|-----|
| `/v1/ws/org/sessions/{sessionId}` | Watch only. Commands, answers and file transfers get an `error` message with the code `forbidden`. | Any JWT with `ai_agent.get` in the organization |
| `/v1/ws/sessions/{sessionId}` | Watch, send prompts, and answer approval requests and questions | A JWT made from an API key of the organization |

### Connection Errors

When a connection is refused, the error is an HTTP response sent before the WebSocket opens:

| Status | Description |
|--------|-------------|
| `401` | Invalid or missing authentication |
| `403` | Session belongs to a different user |
| `404` | Session not found |
| `409` | Session cannot be resumed (`session_not_resumable`) |
| `421` | Session is served by another region (`session_wrong_region`). Connect again. |
| `500` | Internal error |
| `503`, `504` | Session could not be recovered right now. Try again. |

Connecting to a session that has ended works. The server sends the session's `history` and a `session_end` message, then closes the connection.

### Message Format

All messages are JSON objects:

```json
{
  "type": "message_type",
  "timestamp": "2025-01-15T10:30:00Z",
  "session_id": "abc123",
  "payload": { ... }
}
```

---

### Client to Server Messages

#### prompt

Send a user prompt to Claude.

```json
{
  "type": "prompt",
  "payload": {
    "text": "List all files in the current directory"
  }
}
```

#### interrupt

Interrupt the current Claude operation.

```json
{
  "type": "interrupt"
}
```

An interrupt also cancels an approval request or a question that is waiting for an answer.

#### tool_approval_response

Answer a [`tool_approval_request`](#tool_approval_request).

```json
{
  "type": "tool_approval_response",
  "payload": {
    "request_id": "req_789",
    "approved": true,
    "approval_scope": "session",
    "approval_pattern": "Bash(git:*)"
  }
}
```

| Field | Description |
|-------|-------------|
| `request_id` | The `request_id` of the request. Required. |
| `approved` | `true` to run the tool, `false` to deny it. Required. |
| `approval_scope` | `once` (default) approves this call only. `session` also approves later calls that match `approval_pattern`, until the session ends. |
| `approval_pattern` | The tool calls to approve for the rest of the session, in the [tool permission format](tool-permissions.md). Used with the `session` scope. |
| `updated_input` | A replacement for `tool_input`. The tool runs with this input instead. |
| `message` | When you deny, the reason. The agent receives it. |

#### ask_user_question_response

Answer an [`ask_user_question`](#ask_user_question) message.

```json
{
  "type": "ask_user_question_response",
  "payload": {
    "request_id": "req_790",
    "answers": {
      "Scope": "Last 24 hours"
    }
  }
}
```

Each key of `answers` is the `header` of a question. The value is the `label` of an option, or your own text. For a question with `multiSelect`, join the labels with commas in one string.

#### heartbeat

Keep the connection alive (send every 30 seconds).

```json
{
  "type": "heartbeat"
}
```

#### upload_request

Request a signed URL for file upload.

```json
{
  "type": "upload_request",
  "payload": {
    "request_id": "req_123",
    "filename": "data.csv",
    "content_type": "text/csv",
    "size": 1024
  }
}
```

#### upload_complete

Do not send this message to finish an upload: the session cannot fetch the file from it. After you upload the file to the signed URL, call [`POST /v1/io/sessions/{sessionId}/upload/complete`](#notify-upload-complete) with the `upload_id` from the [`upload_url`](#upload_url) message. The file reaches the session only after that call.

#### download_request

Request a signed URL for file download.

```json
{
  "type": "download_request",
  "payload": {
    "request_id": "req_456",
    "path": "/workspace/output.txt"
  }
}
```

---

### Server to Client Messages

Ignore message types you do not know. The server can send others, and new ones can be added.

#### history

The messages of the session so far. The server sends it first when you connect, and again after a session resumes. Replace what you display with it.

```json
{
  "type": "history",
  "timestamp": "2025-01-15T10:30:00Z",
  "payload": {
    "messages": [
      {
        "type": "prompt",
        "timestamp": "2025-01-15T10:29:00Z",
        "payload": { "text": "List all files in the current directory" }
      }
    ],
    "total_count": 1,
    "truncated": false,
    "full_history_available": false
  }
}
```

Each entry of `messages` is a complete message in the [message format](#message-format). What a person sent appears as `prompt`, `tool_approval_response` and `ask_user_question_response`. When `truncated` is `true`, older messages exist that are not in the list. When `full_history_available` is `true`, the session has ended and you can [download the whole transcript](session-history.md).

#### session_phase

What the agent is doing now. The server also sends the latest one when you connect. It is not part of `history`.

```json
{
  "type": "session_phase",
  "timestamp": "2025-01-15T10:30:01Z",
  "payload": {
    "phase": "tool_running",
    "since": "2025-01-15T10:30:01Z",
    "detail": {
      "tool_name": "Bash",
      "pending_tool_count": 1
    }
  }
}
```

| Phase | Meaning |
|-------|---------|
| `idle` | Waiting for a prompt |
| `thinking` | The model is working |
| `tool_running` | A tool is running |
| `awaiting_approval` | Waiting for a `tool_approval_response` |
| `awaiting_question` | Waiting for an `ask_user_question_response` |
| `resuming` | The session is coming back from hibernation |
| `error_recovering` | The session is recovering from an error |

#### tool_approval_request

The agent wants to use a tool that the session's [permissions](tool-permissions.md) do not already allow. Answer with [`tool_approval_response`](#tool_approval_response).

```json
{
  "type": "tool_approval_request",
  "timestamp": "2025-01-15T10:30:01Z",
  "payload": {
    "request_id": "req_789",
    "tool_name": "Bash",
    "tool_input": {
      "command": "git status"
    }
  }
}
```

#### ask_user_question

The agent asks one or more questions. Answer with [`ask_user_question_response`](#ask_user_question_response).

```json
{
  "type": "ask_user_question",
  "timestamp": "2025-01-15T10:30:01Z",
  "payload": {
    "request_id": "req_790",
    "questions": [
      {
        "header": "Scope",
        "question": "Which time range should I search?",
        "options": [
          { "label": "Last 24 hours", "description": "Faster" },
          { "label": "Last 7 days", "description": "More complete" }
        ],
        "multiSelect": false
      }
    ]
  }
}
```

**How long a request waits.** An interactive session waits for the answer with no time limit. A `one_shot` session waits up to 5 minutes. After that, the call is denied, the server sends an `error` message, and the agent continues without it.

A `one_shot` session of an organization does not wait when nobody who can answer is connected. It refuses the call at once and sends a `system` message with the subtype `tool_auto_denied`. For unattended sessions, list the tools the agent needs in `allowed_tools`.

A prompt you send while a request is waiting is queued behind it.

#### assistant

Claude's response content.

```json
{
  "type": "assistant",
  "timestamp": "2025-01-15T10:30:00Z",
  "payload": {
    "content": [
      {
        "type": "text",
        "text": "Here are the files in the current directory:\n\n- file1.txt\n- file2.py"
      }
    ],
    "model": "claude-sonnet-4-20250514"
  }
}
```

#### tool_use

Claude is invoking a tool.

```json
{
  "type": "tool_use",
  "timestamp": "2025-01-15T10:30:01Z",
  "payload": {
    "id": "tool_abc123",
    "name": "Bash",
    "input": {
      "command": "ls -la"
    }
  }
}
```

#### tool_result

Result of a tool execution.

```json
{
  "type": "tool_result",
  "timestamp": "2025-01-15T10:30:02Z",
  "payload": {
    "tool_use_id": "tool_abc123",
    "content": "total 16\ndrwxr-xr-x 2 user user 4096 Jan 15 10:00 .\n...",
    "is_error": false
  }
}
```

With Claude, tool results normally arrive inside a [`user`](#user) message instead. Handle both.

#### user

Content added to the conversation on the user side. With Claude, this is where tool results arrive, as `tool_result` blocks.

```json
{
  "type": "user",
  "timestamp": "2025-01-15T10:30:02Z",
  "payload": {
    "content": [
      {
        "type": "tool_result",
        "tool_use_id": "tool_abc123",
        "content": "total 16\ndrwxr-xr-x 2 user user 4096 Jan 15 10:00 .\n..."
      }
    ]
  }
}
```

#### system

System messages from Claude.

```json
{
  "type": "system",
  "timestamp": "2025-01-15T10:30:00Z",
  "payload": {
    "message": "Working directory: /workspace"
  }
}
```

When the session has a reasoning effort, the runner reports what it applied with one `system` message whose `subtype` is `effort_set`, `effort_default`, `effort_adjusted` or `effort_skipped`. `effort_default` reports the model's default level when no effort was requested. A session that requests no effort on a model with no effort setting sends none of them. See [What the session reports](providers.md#what-the-session-reports).

```json
{
  "type": "system",
  "timestamp": "2025-01-15T10:30:01Z",
  "payload": {
    "subtype": "effort_adjusted",
    "data": {
      "requested": "xhigh",
      "effort": "high",
      "model": "claude-sonnet-4-6",
      "reason": "model does not support this level"
    },
    "message": "Extra high reasoning effort isn't available on this model; using High."
  }
}
```

#### result

The agent finished a turn. The payload has the outcome and what the turn used.

```json
{
  "type": "result",
  "timestamp": "2025-01-15T10:35:00Z",
  "payload": {
    "subtype": "success",
    "is_error": false,
    "duration_ms": 8200,
    "num_turns": 3,
    "total_cost_usd": 0.042,
    "turn_cost_usd": 0.013,
    "input_tokens": 5200,
    "output_tokens": 640,
    "cache_read_tokens": 4100,
    "cache_write_tokens": 900,
    "result": "The directory contains two files: file1.txt and file2.py."
  }
}
```

`total_cost_usd` is the running total of the conversation. The token counts are for this turn only. `turn_cost_usd` is the cost of this turn. Only Claude sessions have it, and it can be `null`.

#### session_status

Session status update.

```json
{
  "type": "session_status",
  "timestamp": "2025-01-15T10:30:00Z",
  "payload": {
    "status": "running"
  }
}
```

#### session_resuming

You sent a message to a session that is hibernating. The message is kept, and the agent receives it when the session is back.

```json
{
  "type": "session_resuming",
  "timestamp": "2025-01-15T10:30:00Z",
  "payload": {
    "message": "Session is resuming, your message will be delivered"
  }
}
```

The server can close the connection right after this message. Connect again, and do not send the prompt a second time. If the session cannot resume, the server sends an [`error`](#error) message with the reason and closes the connection.

#### suspend_progress

The session is going into hibernation. `stage` is `starting`, `stopping`, `archiving`, `uploading` or `finalizing`. `message` is text to show to a person.

```json
{
  "type": "suspend_progress",
  "timestamp": "2025-01-15T10:45:00Z",
  "payload": {
    "stage": "uploading",
    "message": "Uploading workspace archive..."
  }
}
```

#### session_end

Session has ended.

```json
{
  "type": "session_end",
  "timestamp": "2025-01-15T10:35:00Z",
  "payload": {
    "reason": "The session runner stopped responding."
  }
}
```

`reason` is a sentence to show to a person, and its text can change. For a value to test in code, read `end_reason` from [Get Session](#get-session).

**Values of `end_reason`:**

- `completed`: Session completed normally
- `failed`: Session encountered an execution error
- `job_deleted`: The session runner was stopped unexpectedly
- `user_requested`: User terminated the session
- `org_api_requested`: Session was terminated via the org API
- `max_duration_exceeded`: Session exceeded its maximum duration
- `startup_timeout`: Session failed to start within the allowed time
- `heartbeat_missing`: The session runner stopped responding
- `idle_not_resumable`: A session started through the API or by a D&R rule went idle and ended, because its credentials are not kept and it cannot resume

#### session_error

An error occurred in the session.

```json
{
  "type": "session_error",
  "timestamp": "2025-01-15T10:35:00Z",
  "payload": {
    "error": "Claude process died unexpectedly",
    "details": "Exit code: 1"
  }
}
```

#### error

General error message.

```json
{
  "type": "error",
  "timestamp": "2025-01-15T10:35:00Z",
  "payload": {
    "message": "Invalid message format",
    "code": "invalid_message"
  }
}
```

`code` can be absent. The most common codes are:

- `invalid_message`: Malformed message received
- `forbidden`: This connection is read-only and cannot send commands or transfer files
- `publish_failed`: The message could not be sent to the session
- `runner_unavailable`: The session runner is not connected
- `upload_failed`: The upload URL could not be created, for example because the file is too large
- `file_not_found`: The download request was refused, for example because the path is not under `/workspace` or `/tmp`
- `history_error`: The session's history could not be read
- `session_not_resumable`: The session cannot be resumed
- `resume_failed`, `resume_timeout`: The session did not resume. Connect again to retry.
- `max_sessions_reached`: The session cannot resume because you are at your concurrent session limit

#### upload_url

Response to upload_request.

```json
{
  "type": "upload_url",
  "timestamp": "2025-01-15T10:30:00Z",
  "payload": {
    "request_id": "req_123",
    "upload_id": "upload_789",
    "url": "https://storage.googleapis.com/...",
    "target_path": "/workspace/uploads/data.csv",
    "expires_at": "2025-01-15T11:30:00Z"
  }
}
```

#### download_url

Response to download_request.

```json
{
  "type": "download_url",
  "timestamp": "2025-01-15T10:30:00Z",
  "payload": {
    "request_id": "req_456",
    "url": "https://storage.googleapis.com/...",
    "expires_at": "2025-01-15T11:30:00Z"
  }
}
```

---

## Connection Management

### Heartbeat

- **Client**: Send `heartbeat` message every 30 seconds
- **Server**: Sends WebSocket ping frames every 30 seconds
- **Timeout**: Connection closed after 60 seconds of inactivity

### Reconnection

If the connection is lost:

1. Reconnect using the same session ID
2. The server sends [`history`](#history), with the messages of the session so far, and the latest [`session_phase`](#session_phase)
3. The server can repeat a recent message, so expect an occasional duplicate
4. If the session has ended, the server sends a `session_end` message

### Message Size

Maximum message size is 1 MB. Use file transfer for larger payloads.

---

## Example: Complete Session Flow

```javascript
const jwt = 'your-limacharlie-jwt';
const baseUrl = 'https://ai.limacharlie.io';

// 1. Create session
const createResp = await fetch(`${baseUrl}/v1/sessions`, {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${jwt}`,
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({
    allowed_tools: ['Bash', 'Read', 'Write']
  })
});
const { session } = await createResp.json();

// 2. Wait for session to be running
let status = 'starting';
while (status === 'starting') {
  await new Promise(r => setTimeout(r, 1000));
  const resp = await fetch(`${baseUrl}/v1/sessions/${session.id}`, {
    headers: { 'Authorization': `Bearer ${jwt}` }
  });
  const data = await resp.json();
  status = data.session.status;
}

// 3. Connect via WebSocket
const ws = new WebSocket(
  `wss://ai.limacharlie.io/v1/ws/sessions/${session.id}`,
  ['access_token', jwt]
);

// 4. Set up heartbeat
const heartbeat = setInterval(() => {
  ws.send(JSON.stringify({ type: 'heartbeat' }));
}, 30000);

// 5. Handle messages
ws.onmessage = (event) => {
  const msg = JSON.parse(event.data);
  switch (msg.type) {
    case 'assistant':
      console.log('Claude:', msg.payload.content);
      break;
    case 'tool_use':
      console.log('Using tool:', msg.payload.name);
      break;
    case 'tool_approval_request':
      // Deny by default. Show the request to a person to approve it.
      ws.send(JSON.stringify({
        type: 'tool_approval_response',
        payload: {
          request_id: msg.payload.request_id,
          approved: false,
          message: 'Not allowed in this session.'
        }
      }));
      break;
    case 'tool_result':
      console.log('Tool result:', msg.payload.content);
      break;
    case 'user':
      // With Claude, tool results arrive here as tool_result blocks.
      console.log('Tool result:', msg.payload.content);
      break;
    case 'session_end':
      console.log('Session ended:', msg.payload.reason);
      clearInterval(heartbeat);
      break;
    case 'error':
      console.error('Error:', msg.payload.message);
      break;
  }
};

// 6. Send a prompt
ws.send(JSON.stringify({
  type: 'prompt',
  payload: { text: 'Hello! List the files in the current directory.' }
}));

// 7. Later: interrupt if needed
// ws.send(JSON.stringify({ type: 'interrupt' }));

// 8. Cleanup
ws.onclose = () => {
  clearInterval(heartbeat);
};
```
