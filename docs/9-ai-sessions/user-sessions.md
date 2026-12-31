# User AI Sessions

User AI Sessions provide interactive access to an AI agent through the LimaCharlie web interface or API. Unlike D&R-driven sessions that run automatically, user sessions are manually initiated and allow real-time, bidirectional communication with the agent. Sessions run on Claude by default and can also run on OpenAI, Google Gemini, or OpenRouter models using your own credentials; see [AI Providers](providers.md).

## Overview

User sessions give you:

- **Interactive Claude Code**: Full Claude Code capabilities in a cloud-hosted environment
- **Real-time communication**: WebSocket-based streaming of responses and tool usage
- **Session management**: Create, list, and manage multiple sessions
- **File transfer**: Upload and download files to/from session workspaces
- **Profiles**: Save and reuse session configurations

## Getting Started

### Step 1: Registration

Before using AI Sessions, you must register. Registration is available to every LimaCharlie user.

**Via Web UI:**
Navigate to the AI Sessions section in the LimaCharlie web console and click "Register".

**Via API:**

```bash
curl -X POST https://ai.limacharlie.io/v1/register \
  -H "Authorization: Bearer $LC_JWT"
```

### Step 2: Store AI Provider Credentials

AI Sessions uses a Bring Your Own Key (BYOK) model. Sessions run on Claude by default. You can supply your Anthropic credentials as an API key or through Claude Max OAuth, or route Claude through your own cloud account with Amazon Bedrock or Google Cloud Vertex AI. You can also connect OpenAI, Azure OpenAI, Google Gemini, or OpenRouter credentials and run sessions on those providers instead; see [AI Providers](providers.md). Credentials for every provider can be managed in the web application under **User Settings → AI Terminal**.

A user holds one Claude credential at a time. Storing an API key, OAuth token, Bedrock config, Vertex config, or Workload Identity Federation config replaces whichever one was stored before. Credentials for the other vendors are stored separately and do not affect it.

The `credential_type` field returned by `GET /v1/auth/claude/status` is one of `api_key`, `oauth_token`, `bedrock`, `vertex`, or `federation`.

#### Option A: API Key

Store your Anthropic API key directly:

```bash
curl -X POST https://ai.limacharlie.io/v1/auth/claude/apikey \
  -H "Authorization: Bearer $LC_JWT" \
  -H "Content-Type: application/json" \
  -d '{"api_key": "sk-ant-api03-xxxxx"}'
```

> Note: API keys must start with `sk-ant-`.

#### Option B: Claude Max OAuth

If you have a Claude Max subscription, you can authenticate via OAuth:

1. Start the OAuth flow:

```bash
curl -X POST https://ai.limacharlie.io/v1/auth/claude/start \
  -H "Authorization: Bearer $LC_JWT"
```

1. Poll for the authorization URL:

```bash
curl https://ai.limacharlie.io/v1/auth/claude/url?session_id=<oauth_session_id> \
  -H "Authorization: Bearer $LC_JWT"
```

1. Visit the URL in your browser and authorize
2. Submit the authorization code:

```bash
curl -X POST https://ai.limacharlie.io/v1/auth/claude/code \
  -H "Authorization: Bearer $LC_JWT" \
  -H "Content-Type: application/json" \
  -d '{"session_id": "<oauth_session_id>", "code": "<authorization_code>"}'
```

#### Option C: Amazon Bedrock

Route Claude through your AWS account. The Bedrock model IDs differ from the standard Anthropic IDs (e.g. `us.anthropic.claude-sonnet-4-5-20250929-v1:0`); set the appropriate ID on your profile via the `model` field.

For the UK, use `region: eu-west-2` (London) and a model available there, such as `anthropic.claude-sonnet-5-5` for in-region inference. In the web app, choose **AWS Bedrock** in Claude credential setup, then set **Model** in an **Anthropic (default)** profile and select that profile for the new session. See [UK / London setup](alternative-providers.md#uk-london-setup): the region alone does not guarantee UK-only inference.

You must supply **either** the access-key pair (`access_key_id` + `secret_access_key`, with optional `session_token` for STS / SSO) **or** a `bearer_token`. `region` is always required.

```bash
# Access-key pair
curl -X POST https://ai.limacharlie.io/v1/auth/claude/bedrock \
  -H "Authorization: Bearer $LC_JWT" \
  -H "Content-Type: application/json" \
  -d '{
    "region": "us-east-1",
    "access_key_id": "AKIA...",
    "secret_access_key": "..."
  }'

# Bearer token
curl -X POST https://ai.limacharlie.io/v1/auth/claude/bedrock \
  -H "Authorization: Bearer $LC_JWT" \
  -H "Content-Type: application/json" \
  -d '{
    "region": "us-east-1",
    "bearer_token": "..."
  }'
```

Saving these credentials replaces your previous Claude credential. Temporary credentials must be replaced before they expire. A successful save does not test AWS permissions or model availability; verify them by starting a short session with your chosen profile.

The runner sets `CLAUDE_CODE_USE_BEDROCK=1` and the appropriate `AWS_*` environment variables on the Claude subprocess automatically.

See [Alternative AI Providers: Amazon Bedrock](alternative-providers.md#amazon-bedrock) for the IAM permissions, region selection, and how to choose an exact model ID. For a bot, see [SOC Bots on Bedrock](soc-bots.md#bedrock-routing).

#### Option D: Google Cloud Vertex AI

Route Claude through your GCP project. Authentication is a service-account JSON key with the appropriate Vertex AI permissions; the runner materializes it on disk and points `GOOGLE_APPLICATION_CREDENTIALS` at it for each session. Set the Vertex-style model ID on your profile (e.g. `claude-sonnet-4-5@20250929`).

```bash
curl -X POST https://ai.limacharlie.io/v1/auth/claude/vertex \
  -H "Authorization: Bearer $LC_JWT" \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "my-gcp-project",
    "region": "us-east5",
    "service_account_json": "{\"type\":\"service_account\",\"project_id\":\"...\",\"private_key\":\"...\"}"
  }'
```

`service_account_json` is the **literal contents** of the service-account JSON key file, embedded as a JSON string. The credential is encrypted at rest; it is never returned by `GET /v1/auth/claude/status`.

See [Alternative AI Providers: Google Cloud Vertex AI](alternative-providers.md#google-cloud-vertex-ai) for GCP-side setup, region selection, and model ID format.

#### Option E: Workload Identity Federation

Use short-lived identity tokens that LimaCharlie signs for each session instead of a long-lived Anthropic API key. You register LimaCharlie as a trusted OIDC issuer in your Claude Console, then store the non-secret Anthropic organization, federation rule, and service account IDs with `POST /v1/credentials/federation`. See [Anthropic Workload Identity Federation](workload-identity-federation.md) for the full setup.

### Step 3: Create a Session

Create a new session to start working with Claude:

```bash
curl -X POST https://ai.limacharlie.io/v1/sessions \
  -H "Authorization: Bearer $LC_JWT" \
  -H "Content-Type: application/json" \
  -d '{
    "allowed_tools": ["Bash", "Read", "Write", "Grep", "Glob"],
    "denied_tools": ["WebFetch"]
  }'
```

### Step 4: Connect via WebSocket

For real-time interaction, connect to the session via WebSocket:

```javascript
const ws = new WebSocket(
  `wss://ai.limacharlie.io/v1/ws/sessions/${sessionId}`,
  ['access_token', jwt]
);

ws.onmessage = (event) => {
  const msg = JSON.parse(event.data);
  console.log(msg.type, msg.payload);
};

// Send a prompt
ws.send(JSON.stringify({
  type: 'prompt',
  payload: { text: 'List all files in the current directory' }
}));
```

!!! tip "Chat from the terminal"
    The LimaCharlie CLI's `limacharlie ai chat` command starts a new user session and drops you straight into the interactive chat — no manual `POST /v1/sessions` + WebSocket bring-up. Pre-requisite is running `limacharlie ai auth claude login` (or `set-key`) once to register your Anthropic credential. See [Command Line Interface](cli.md#limacharlie-ai-chat) for the full flag set, and `ai session attach --id <SESSION_ID> --interactive` for re-attaching to a session you started earlier.

## Session Profiles

Profiles let you save and reuse session configurations. You can have up to 10 profiles, with one designated as the default.

### Creating a Profile

```bash
curl -X POST https://ai.limacharlie.io/v1/profiles \
  -H "Authorization: Bearer $LC_JWT" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Investigation",
    "description": "Profile for security investigations",
    "allowed_tools": ["Bash", "Read", "Grep", "Glob", "WebFetch"],
    "denied_tools": ["Write", "Edit"],
    "permission_mode": "acceptEdits",
    "max_turns": 100,
    "max_budget_usd": 10.0
  }'
```

### Profile Options

| Option | Type | Description |
|--------|------|-------------|
| `name` | string | Profile name (max 100 characters) |
| `description` | string | Profile description (max 500 characters) |
| `allowed_tools` | list | Tools Claude can use. See [Tool Permissions & Profiles](tool-permissions.md) for the full pattern grammar. |
| `denied_tools` | list | Tools Claude cannot use. Always wins over `allowed_tools`. See [Tool Permissions & Profiles](tool-permissions.md). |
| `permission_mode` | string | `acceptEdits`, `plan`, or `bypassPermissions`. See [Tool Permissions & Profiles](tool-permissions.md#permission_mode). |
| `provider` | string | AI provider for the session: `anthropic` (default), `openai`, `google`, or `openrouter`. See [AI Providers](providers.md). |
| `model` | string | Model to use, in the chosen provider's naming. Defaults to the provider's default model. |
| `effort` | string | Reasoning effort: `low`, `medium`, `high`, `xhigh` (Extra high) or `max`. Higher levels think longer and use more tokens on your AI provider's bill. Omit it to let the model choose. See [Reasoning effort](providers.md#reasoning-effort). |
| `max_turns` | integer | Maximum conversation turns |
| `max_budget_usd` | float | Maximum spend limit in USD. Also sets the token budget the model sees unless `task_budget_tokens` is set. See [How the Token Budget Works](dr-sessions.md#how-the-token-budget-works). |
| `task_budget_tokens` | integer | Token budget told to the model. `0` means no budget is shown; otherwise at least `20000`. Overrides the budget derived from `max_budget_usd`. Claude only. See [How the Token Budget Works](dr-sessions.md#how-the-token-budget-works). |
| `one_shot` | boolean | When `true`, session terminates after completing its initial work. Default: `false` for user sessions. |
| `environment` | map | Environment variables passed to the session |
| `mcp_servers` | map | External/third-party MCP server configurations. LimaCharlie access is handled by the auto-installed `limacharlie` CLI and does not need an entry here. |
| `registry_mcp_servers` | list | MCP servers picked from the MCP registry, up to 50. Each entry has a `server_name` and optionally `version`, `headers`, `env` and `variables`. |
| `plugins` | list | LimaCharlie skill packs to load: `lc-essentials`, `lc-advanced-skills`, `lc-fundamentals`. When omitted, the first two are loaded. |
| `system_prompt_suffix` | string | Free-form text appended to the agent's system prompt for sessions launched from this profile. Use it for a persona, project context, or house rules. Maximum 65536 bytes (64 KiB). The suffix is copied onto the session when it is created, so editing the profile later does not change sessions already running. To add text for a single session, pass `system_prompt_suffix` on the create-session request instead (see [Per-session system prompt suffix](#per-session-system-prompt-suffix)). |

### Per-session system prompt suffix

`POST /v1/sessions` also accepts `system_prompt_suffix`, which adds text to the system prompt for that one session only. It does not replace the suffix on the profile. When both are set, the profile suffix comes first, then a blank line, then the per-session suffix. Each is capped at 65536 bytes on its own, and a longer value returns `400 system_prompt_suffix_too_long`.

```bash
curl -X POST https://ai.limacharlie.io/v1/sessions \
  -H "Authorization: Bearer $LC_JWT" \
  -H "Content-Type: application/json" \
  -d '{
    "profile_id": "<profile_id>",
    "system_prompt_suffix": "For this session, only investigate hosts tagged prod-web."
  }'
```

### Setting a Default Profile

```bash
curl -X POST https://ai.limacharlie.io/v1/profiles/{profileId}/default \
  -H "Authorization: Bearer $LC_JWT"
```

### Capturing Settings from a Session

You can create a new profile from an existing session's settings:

```bash
curl -X POST https://ai.limacharlie.io/v1/sessions/{sessionId}/capture-profile \
  -H "Authorization: Bearer $LC_JWT" \
  -H "Content-Type: application/json" \
  -d '{"name": "My Session Config"}'
```

### Profile Memory Bank

Each profile can carry a small set of markdown files that are mounted into the session's workspace at `/workspace/.memory/` whenever a session is launched from that profile. Edits Claude makes there during the session are synced back automatically. This is the user-side analog of the org-scoped [AI Memory hive](memory.md).

See [Profile Memory Bank](profile-memory.md) for the full reference, including REST endpoints, naming rules, and limits.

## Session Lifecycle

### What you see: Running / Waiting / Ended

Across the UI — the sidebar, session lists, the live grid, the chat header — a
session shows one of three states, with an optional **needs-attention** flag:

| State | Meaning |
|-------|---------|
| **Running** | The agent is actively working — thinking, running tools, or recovering. |
| **Waiting** | The session is alive but idle — waiting for your next prompt, asleep but resumable, or blocked on an unanswered tool approval or question. |
| **Ended** | The session is finished. The `end_reason` says why — see [End Reasons](#end-reasons) below. |

**Needs attention** — when a Running or Waiting session is blocked on a tool approval
or a question you haven't answered, the badge gains a trailing alert marker. If you
send a prompt while a session is blocked, the chat shows a "message queued" notice
with a button that scrolls the pending request into view.

### Hibernation

Idle sessions are automatically **hibernated**: the workspace is archived and the
session becomes **dormant**, incurring storage cost but **zero compute** until you
send a new message, at which point it resumes transparently. To you it simply stays
"Waiting" the whole time and picks up where it left off — the conversation and
working files are restored on resume.

Sessions started through the API or by a D&R rule are different. The credentials
they were started with, including a LimaCharlie API key, come with the request and
are not kept, so such a session cannot resume. When it goes idle, its workspace is
still archived, then it ends with `end_reason` `idle_not_resumable` instead of
becoming dormant. Its `end_error` says why, for example "Ended when idle: this
session's LimaCharlie API key is not kept, so it cannot be resumed; start a new
session." This is a normal end, not a failure. Its history stays readable and it can
still be forked. A D&R request waiting behind it on the same debounce key starts
right away. Start a new session to continue the work.

### Forking

A dormant or ended session can be **forked** into a new session within its retention
window. The fork inherits the source's **conversation context** but starts with the
**forking user's profile** (its tools and capabilities). A fork preflight reports
whether the source is forkable and which of its MCP servers are missing from your
profiles, so you can acknowledge them before forking.

### Resource limits

Several [Profile Options](#profile-options) act as automatic termination triggers:
`max_turns` ends the session after a number of turns, `max_budget_usd` when
cumulative AI cost exceeds the cap, and `one_shot` after the initial task. For
sessions started through the API or by a D&R rule, `ttl_seconds` also sets the
session lifetime (capped at 24 hours). A platform maximum session duration, set by
your organization's tier, also applies. When one of these is reached the session
moves to `ended` with the matching `end_reason` below. A session stopped by
`max_turns` or `max_budget_usd` keeps the `end_reason` it would otherwise have (`completed` for Claude sessions) and also carries `limit_reached` (`max_turns`
or `max_budget_usd`), so you can tell it from a session that finished its work.

### End Reasons

When a session enters the `ended` state, the `end_reason` field indicates why:

| Reason | Description |
|--------|-------------|
| `completed` | Session completed its task normally |
| `failed` | Session encountered an execution error |
| `job_deleted` | The session runner was stopped unexpectedly |
| `user_requested` | User terminated the session |
| `org_api_requested` | Session was terminated via the org API |
| `max_duration_exceeded` | Session exceeded its maximum duration |
| `startup_timeout` | Session failed to start within the allowed time |
| `heartbeat_missing` | The session runner stopped responding |
| `hibernation_stuck`, `hibernation_archival_failed` | The session could not be paused when it went idle |
| `resume_timeout`, `resume_job_status_unknown` | The session could not be resumed |
| `fork_resume_failed` | The runner of a forked session failed to start |
| `dormant_ttl_expired` | The session stayed dormant for 60 days and was ended |
| `idle_not_resumable` | A session started through the API or by a D&R rule went idle. It cannot resume, because its credentials are not kept, so it ended. `end_error` says why. See [Hibernation](#hibernation) |

### Terminating a Session

```bash
curl -X DELETE https://ai.limacharlie.io/v1/sessions/{sessionId} \
  -H "Authorization: Bearer $LC_JWT"
```

### Retention

An ended session stays available for 90 days after it ends. You can read its history and download its full transcript during that time. After that the session and its stored conversation, full transcript included, are deleted. See [Session History and Retention](session-history.md).

### Deleting Session Records

After a session is terminated, you can delete its record before the 90 days are over. This also deletes its stored conversation, including the full transcript:

```bash
curl -X DELETE https://ai.limacharlie.io/v1/sessions/{sessionId}/record \
  -H "Authorization: Bearer $LC_JWT"
```

## File Transfer

### Uploading Files

1. Request an upload URL:

```bash
curl -X POST https://ai.limacharlie.io/v1/io/sessions/{sessionId}/upload \
  -H "Authorization: Bearer $LC_JWT" \
  -H "Content-Type: application/json" \
  -d '{
    "filename": "data.csv",
    "content_type": "text/csv",
    "size": 1024
  }'
```

1. Upload the file to the signed URL:

```bash
curl -X PUT "{upload_url}" \
  -H "Content-Type: text/csv" \
  --data-binary @data.csv
```

1. Notify that upload is complete:

```bash
curl -X POST https://ai.limacharlie.io/v1/io/sessions/{sessionId}/upload/complete \
  -H "Authorization: Bearer $LC_JWT" \
  -H "Content-Type: application/json" \
  -d '{"upload_id": "{upload_id}"}'
```

The file will be available in the session at the `target_path` returned in step 1.

### Downloading Files

1. Request a download URL:

```bash
curl -X POST https://ai.limacharlie.io/v1/io/sessions/{sessionId}/download \
  -H "Authorization: Bearer $LC_JWT" \
  -H "Content-Type: application/json" \
  -d '{"path": "/workspace/output.txt"}'
```

The signed URL arrives as a [`download_url`](api-reference.md#download_url) message on the session's WebSocket, so connect to it before you send this request.

1. Download the file from the signed URL:

```bash
curl -o output.txt "{download_url}"
```

### File Size Limits

- Maximum file size: 100 MB
- Maximum message size (WebSocket): 1 MB

## Use Cases

### Interactive Threat Investigation

Use Claude to investigate a security incident step by step:

```text
You: I need to investigate suspicious activity on sensor abc123.
     The user reported strange popup windows.

Claude: I'll investigate this sensor. Let me start by gathering some
        context about the sensor and recent events.

        [Uses LimaCharlie tools to query sensor info and events]

        I found several suspicious indicators:
        1. A new process "update.exe" started from a temp directory
        2. Multiple outbound connections to an unknown IP
        3. Registry modifications for persistence

        Would you like me to investigate any of these in more detail?
```

### Ad-hoc Analysis

Perform quick analysis tasks:

```text
You: Analyze this list of IP addresses and tell me which ones
     appear in threat intelligence feeds.

Claude: I'll analyze each IP address against available threat
        intelligence sources.

        [Checks each IP against VirusTotal, AbuseIPDB, etc.]

        Results:
        - 192.168.1.1: Clean (internal)
        - 45.33.32.156: Malicious - Known C2 server
        - 8.8.8.8: Clean (Google DNS)
```

### Learning and Exploration

Explore your LimaCharlie environment:

```text
You: Show me how to create a D&R rule that detects PowerShell
     downloading files from the internet.

Claude: Here's how to create a D&R rule for detecting PowerShell
        web downloads:

        [Provides detailed explanation with examples]
```

## Best Practices

### Session Management

- **Terminate when done**: Idle sessions are automatically hibernated to save resources, but explicitly terminating sessions you no longer need is still recommended
- **Use profiles**: Save common configurations for quick session creation
- **Set resource limits**: Use `max_turns` and `max_budget_usd` to control costs
- **Expect resume latency**: After a period of inactivity, your session may be hibernated. The first message after hibernation may take longer as the session resumes

### Security

- **Limit tool access**: Only enable tools needed for your task
- **Review tool usage**: Monitor what actions Claude is taking
- **Be careful with Write/Edit**: These tools can modify files

### Performance

- **Keep prompts focused**: Specific, clear prompts get better results
- **Upload files for large data**: Use file transfer instead of pasting into prompts
- **Use heartbeats**: Keep WebSocket connections alive with regular heartbeats

## Rate Limits

| Operation | Limit |
|-----------|-------|
| API requests | 10/second per user, with bursts of up to 20 |
| Maximum concurrent sessions | 10 per user |

These are the same limits as in the [API reference](api-reference.md#rate-limits).

## Troubleshooting

### Cannot Register

- Check that your JWT token is valid
- Contact support if the issue persists

### Cannot Create Session

- Ensure you have credentials stored for the provider the session uses (Claude by default)
- Check you haven't exceeded the maximum session limit (10)
- Verify your profile configuration is valid

### WebSocket Connection Issues

- In a browser, pass the JWT in the `Sec-WebSocket-Protocol` header (`access_token, <JWT>`). The `?token=` query parameter is not supported
- Send heartbeats every 30 seconds to keep connection alive
- Check the session status: a dormant session has to resume first, which can take a moment, and an ended session only returns its history

### Session Crashes

- Check `max_turns` isn't being exceeded
- Review the error message in session details
- Ensure MCP server configurations are correct
