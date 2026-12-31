# AI Sessions

LimaCharlie AI Sessions brings the power of Claude, Anthropic's advanced AI assistant, directly into your security operations. AI Sessions enables you to leverage AI for automated incident investigation, threat hunting, and response actions—all within the context of your LimaCharlie organization.

## Overview

AI Sessions provides two complementary ways to use Claude AI:

### D&R-Driven Sessions

Automatically spawn AI sessions in response to detections, events, or any condition matched by a Detection & Response rule. Use cases include:

- **Automated incident triage**: When a detection fires, have Claude investigate the alert, gather context, and produce a summary report
- **Threat hunting**: Automatically investigate suspicious activity patterns
- **Enrichment**: Use Claude to correlate data from multiple sources
- **Response automation**: Generate recommendations or take automated actions

[Learn more about D&R-Driven Sessions](dr-sessions.md)

### User Sessions

Interactive AI sessions accessed through the web interface or API. Use cases include:

- **Ad-hoc investigation**: Interactively investigate incidents with Claude's help
- **Learning and exploration**: Explore your environment and learn about security concepts
- **Custom analysis**: Perform complex analysis tasks with full Claude Code capabilities

[Learn more about User Sessions](user-sessions.md)

#### SOC Bots

SOC Bots are built on User Sessions: named AI specialists in the web app that keep their own conversations and work together in groups. Ready-made teams for service providers, in-house security teams and platform exploration get new users started quickly.

[Learn more about SOC Bots](soc-bots.md)

## Key Features

| Feature | D&R-Driven Sessions | User Sessions |
|---------|---------------------|---------------|
| **Trigger** | Automatic (D&R rules) | Manual (UI/API) |
| **Authentication** | Org API key + Anthropic secret | User JWT + stored credentials |
| **Interaction** | Fire-and-forget | Real-time WebSocket |
| **Use case** | Automation | Investigation |
| **Idempotency** | Supported | N/A |
| **Debouncing** | Supported | N/A |

## How It Works

AI Sessions runs fully-managed Claude Code instances in isolated cloud environments. Each session:

1. **Receives a prompt** with context (event data, detection details, or user input)
2. **Executes autonomously** using Claude's tool capabilities (Bash, file operations, web fetch, etc.)
3. **Connects to external data** via the LimaCharlie CLI, MCP servers, or other configured tools
4. **Returns results** either as a final summary or streamed in real-time

For the platform layers, the isolation model, and data residency, see [Architecture](architecture.md).

## Getting Started

### For D&R-Driven Sessions

1. Store your Anthropic API key in a [Hive Secret](../7-administration/config-hive/secrets.md)
2. Create a D&R rule with the `start ai agent` action
3. Configure the prompt and optional profile settings

```yaml
detect:
  event: NEW_PROCESS
  op: contains
  path: event/COMMAND_LINE
  value: mimikatz

respond:
  - action: report
    name: suspicious-process-detected
  - action: start ai agent
    prompt: |
      Investigate the suspicious process in the event data.
      Analyze the process tree, network connections, and file activity.
      Provide a summary of findings and recommended actions.
    anthropic_secret: hive://secret/anthropic-key
    lc_api_key_secret: hive://secret/lc-api-key
    data:
      hostname: "{{ .routing.hostname }}"
      command_line: "{{ .event.COMMAND_LINE }}"
```

Event fields go in `data:`, which the platform marks as untrusted for the model. See [Untrusted event data](dr-sessions.md#untrusted-event-data).

### For User Sessions

1. [Register](user-sessions.md#step-1-registration) for AI Sessions
2. Store your Anthropic credentials (API key or OAuth), or connect [another AI provider](providers.md) (OpenAI, Google Gemini, OpenRouter)
3. Create a session and start interacting

## Documentation

- [Grid: Your AI Field Engineer](grid.md) - The guided, outcome-first way to use AI Sessions
- [Architecture](architecture.md) - How the platform is organized, the isolation model
- [D&R-Driven Sessions](dr-sessions.md) - Automated sessions triggered by D&R rules
- [User Sessions](user-sessions.md) - Interactive sessions via web UI or API, including the session lifecycle
- [UI Actions](ui-actions.md) - Buttons in the web app that start one of your agents or playbooks on what you are looking at
- [Session History and Retention](session-history.md) - 90 day retention, `truncated` history and full transcript download
- [Session Ended Event](session-ended-event.md) - The `ai_session_ended` event for Outputs and D&R rules
- [SOC Bots](soc-bots.md) - Named bots, groups and ready-made teams in the web app
- [AI Providers](providers.md) - Running user sessions on OpenAI, Azure OpenAI, Google Gemini, or OpenRouter with your own keys
- [Tool Permissions & Profiles](tool-permissions.md) - How `allowed_tools`, `denied_tools`, and `permission_mode` work
- [Runner Environment](runner-environment.md) - CLI tools, language runtimes, and reference data pre-installed in the session container
- [Rich Cards & Slash Commands](rich-cards.md) - Interactive cards the agent renders inline, and the `/` commands that summon them
- [AI Skills](skills.md) - Reusable procedures stored in your org that agents can fetch
- [AI Memory](memory.md) - Per-agent persistent memory with partial-merge writes
- [API Reference](api-reference.md) - REST API and WebSocket protocol
- [Cost Tracking & Savings](cost-tracking.md) - AI spend, analyst-equivalent value, and net savings measured from your case resolution mix

## Billing

AI Sessions usage is billed based on:

- **Session runtime**: Per-minute charges for active sessions
- **Claude API usage**: Passed through from your Anthropic account (Bring Your Own Key model)

Since you provide your own Anthropic API key, Claude API costs are billed directly by Anthropic to your account.

To track what your AI agents spend and the analyst work they took on — including net savings versus the cost of doing the same investigations by hand — see [Cost Tracking & Savings](cost-tracking.md). To hard-cap what a single session can spend, set `max_budget_usd` (see [D&R-Driven Sessions](dr-sessions.md)). The model also sees a token budget, derived from `max_budget_usd` unless you set `task_budget_tokens`; see [How the Token Budget Works](dr-sessions.md#how-the-token-budget-works).

## Privacy & Security

- **Bring Your Own Key**: You provide your own AI provider credentials, and the provider processes the conversations under your own account. LimaCharlie stores each session's conversation for 90 days after the session ends so that you can read and download it (see [Session History and Retention](session-history.md))
- **Isolated execution**: Each session runs in an isolated container
- **Encrypted storage**: Credentials are encrypted at rest using AES-256-GCM
- **No training**: Neither LimaCharlie nor Anthropic uses your data for model training
