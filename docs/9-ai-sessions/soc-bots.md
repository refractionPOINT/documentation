# SOC Bots

SOC Bots are named AI specialists that work for you in the LimaCharlie web app. Each bot has a name, a responsibility and its own conversation, and keeps them between visits. You can put several bots in a group, where a coordinator takes your request, hands parts of it to the right specialists and gives you one answer.

SOC Bots were previously called LimaCharlie Bots.

## Where to find them

- **The SOC Bots button** in the top bar opens the full workspace at `/sessions/workspace`.
- **The bot in the bottom-right corner** of every page opens the same bots in a small chat window, so you can keep working on the page you are on.

SOC Bots are rolling out to accounts gradually. If your account does not have them yet, the top bar shows the AI Terminal button instead.

Bots act as your own user. They can see and change only what your LimaCharlie permissions allow, in the organizations you have access to. The ready-made bots below ask before anything that changes or disrupts your environment, such as isolating a host or deleting a rule.

Bots run on the AI provider you set up for AI Sessions. See [AI Providers](providers.md) and [Cost Tracking & Savings](cost-tracking.md).

### Change the Claude account

To move your bots to another Claude account, for example from a personal account to a company one:

1. Click your profile button at the top right and open **Settings → AI Terminal**.
2. On the **Claude Code** row, click **Remove credentials** and confirm.
3. Click **Connect** on the same row and sign in with the other account, or enter its API key.

These credentials are yours, not the organization's, so the change does not affect other users. It applies to all your bots that use Claude, from the next message you send them, and to the Claude sessions you start afterwards.

While Claude is connected, connecting OpenAI, Google Gemini or OpenRouter on the same page does not move your bots to that provider. To switch a bot, connect the provider first, then choose it under **Provider** in the bot's **Advanced configuration**. The bot then [continues in a new session](#what-a-bot-remembers).

## Ready-made teams

The quickest way to start is a ready-made team. Pick one on the welcome screen, in **Create group** while you have fewer than two bots, or under **Add a ready-made team** in the corner chat. LimaCharlie creates its bots and their group in one step. Each team comes with suggested first tasks that fill the message box for you to edit and send.

If you said whether you are a service provider when you signed up, the matching team is marked **Recommended for you**.

### Service provider team

For MSSPs, MSPs, MDR and incident response firms. It helps you launch and grow a security service: customer onboarding, pricing and billing, detections across tenants, and customer reports.

| Bot | What it does |
|-----|--------------|
| **Practice Lead** (coordinator) | Plans the launch of your security service on LimaCharlie and coordinates the team. |
| **Business Advisor** | Helps you package, price and position your security service. |
| **Billing Specialist** | Explains and forecasts your LimaCharlie costs, per customer and in total. |
| **Tenant Onboarding Engineer** | Creates customer organizations from a reusable template and deploys sensors and log sources. |
| **Multi-Tenant Detection Engineer** | Builds and tunes detection coverage once and rolls it out to every customer. |
| **SOC Analyst** | Triages alerts across customers, investigates, and writes customer-ready reports. |

The [MSSP walkthrough](../1-getting-started/mssp-walkthrough.md) covers the same path step by step.

### In-house security team

For enterprise, mid-market and public-sector security and IT teams. It helps you roll out LimaCharlie, migrate from your current tools side by side, tune detections, and keep costs and compliance in check.

| Bot | What it does |
|-----|--------------|
| **Security Lead** (coordinator) | Plans your rollout of LimaCharlie and coordinates the team. |
| **Migration Specialist** | Plans a safe move from your current EDR, SIEM or log tools, side by side first. |
| **Deployment Engineer** | Rolls out sensors and connects the log, cloud and email sources you need. |
| **Detection & Response Engineer** | Turns on detection coverage, tunes the noise, and automates response. |
| **Threat Hunter** | Investigates alerts and hunts across endpoint, identity, cloud and email data. |
| **Budget & Compliance Advisor** | Estimates costs, plans retention and data forwarding, and maps controls to frameworks. |

### Platform specialists

For anyone exploring LimaCharlie: one expert per product area.

| Bot | What it does |
|-----|--------------|
| **Chief of Staff** (coordinator) | Turns your request into a plan, delegates it to the specialists, and delivers the outcome. |
| **Sensor Fleet Operator** | Operates the sensor fleet, telemetry sources, and safe endpoint actions. |
| **D&R Rulesmith** | Builds, tests, and tunes detection, response, and automation content. |
| **LCQL Hunter** | Hunts across telemetry and turns evidence into investigations. |
| **CloudSec Cartographer** | Maps cloud assets, identities, exposures, vulnerabilities, and attack paths. |
| **MailSec Investigator** | Investigates email threats and operates Email Security. |

Ready-made bots load the LimaCharlie skills they rely on (see [AI Skills](skills.md)). Their pricing advice uses the public prices on [limacharlie.io/pricing](https://limacharlie.io/pricing). For discounts or contract terms, they send you to LimaCharlie sales.

A team is yours once it is created. You can rename its bots, change their instructions, add or remove members, or pick a different coordinator.

## Your own bots and groups

To make a bot of your own, choose **Or create a single bot** on the welcome screen, or **New bot** later. Give it a name and a one-sentence responsibility. **Advanced configuration** sets its model, [reasoning effort](providers.md#reasoning-effort), instructions, allowed tools, usage limits and [conversation history](#idle-compaction), or copies them from a saved [profile](tool-permissions.md).

To make a group, choose **Create group**, pick two or more bots and choose a coordinator. In a group:

- A message without a mention goes to the coordinator, which may delegate the work.
- Mention a bot by its handle, such as `@threat-hunter`, to send a message straight to it.
- Bots added to a group can read its existing history.

### Bedrock routing

To run the main model in London, first [connect AWS Bedrock](alternative-providers.md#uk-london-setup) with AWS Region `eu-west-2`. The region comes from your saved credentials. A bot export contains the model selection and can be imported by someone using a different AWS region.

1. Create or edit a bot. Open **Advanced configuration** and choose **Anthropic** under **Provider**.
2. In **Model**, enter `claude-opus-5-5`. Under **Bedrock routing**, select **In-region (eu-west-2)**. Check that **Model** now reads `anthropic.claude-opus-5-5`. You can also paste this full ID directly.
3. Save the bot and send a test message. Check the requested model ID in AWS if access is denied.

| Routing for the main model | Example saved model | Where inference can run |
|---|---|---|
| Automatic (Claude) | `claude-opus-5-5` | Claude chooses the route and can select the EU profile even from London. |
| In-region | `anthropic.claude-opus-5-5` | London for this model and region. |
| Geographic (EU) | `eu.anthropic.claude-opus-5-5` | Several European regions, including regions outside the UK. |
| Global | `global.anthropic.claude-opus-5-5` | Across supported regions worldwide. |

The selector suggests routes for recognized models when you use Bedrock credentials. Check [AWS availability for Opus 5.5](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-5-5.html) and your account permissions. SOC Bots accept supported model and inference-profile IDs. Application inference profile ARNs are unsupported. If your console does not yet show routing or rejects the full ID, keep your existing in-region setup until the update reaches your account. Removing `anthropic.` changes the route.

**This setting applies only to the main model.** A background task or subagent can use another model. Review separate model and region overrides and keep your [AWS IAM restrictions](alternative-providers.md#iam-permissions) in place if you require UK-only inference.

## What a bot remembers

A bot keeps its conversation, its working files and its saved notes between messages, however long you leave it. Behind the scenes, LimaCharlie restarts the session a bot runs in from time to time: after it has run for a while, or when you change the bot's configuration or a group's members. The bot carries on with the same conversation and files after a restart.

- **It can look back.** When something was said too long ago for the bot to have it at hand, for example after its history was [summarized](#idle-compaction), it can search the earlier messages of the current chat.
- **New chat starts clean.** The bot keeps its configuration and saved notes, but not the previous conversation. You can still read past chats.
- **A turn limit stops the reply, not the conversation.** If you set a maximum number of turns in the bot's usage limits and the bot reaches it, its reply ends there. Your next message continues the same conversation, and the bot starts counting turns from zero again.
- **You are told when it could not carry on.** If the earlier session cannot be restored, for example after a crash or when you move the bot to another AI provider, a line in the conversation says it continued in a new session. The bot then works from the messages in the conversation, its saved notes and the shared files.

## Commands and long jobs

Bots run commands and scripts themselves, in their own session, with your permissions. Depending on the bot's settings, you are asked to approve them first. A bot hands a script to you only when it can't run it, for example on a system it has no access to, and it tells you what is missing.

A bot can leave a long job running in the background and report when it finishes. Its session stays up for the job for up to 8 hours, and that time counts as [session runtime](index.md#billing). If a job runs longer than that, it is stopped and the bot says so.

## Idle compaction

A bot keeps its whole conversation between messages. Claude reads that history from a prompt cache that lasts one hour after the bot's last model call. Reading from the cache costs about a tenth of the normal input price. When the cache has expired, the next message writes the whole history to it again, at twice the input price. For a bot with a long history that sits idle for more than an hour, that rewrite is often the largest part of what its next reply costs on your AI provider's bill.

The idle compaction setting chooses what happens to such a bot:

| Value | What it does |
|-------|--------------|
| `before_cache_expiry` (default) | When a bot has been idle for most of an hour and its last request carried more than 100,000 tokens of context, the conversation is summarized a few minutes before the cache expires. The summary is written while reading the history is still cheap, so the next message starts from the short summary instead of rewriting the full history. |
| `off` | The bot keeps its full history. Claude still summarizes it on its own when it nears the model's context limit. |

What to expect with the default:

- **Lower cost.** The summary costs a cached read of the history plus the summary itself. The next message then costs far less than a full rewrite. Bots with shorter histories are left alone, because for them letting the cache expire costs less.
- **Older details become a summary.** The bot keeps its instructions, its [memory](memory.md), the shared files, and a summary of the earlier conversation. For exact wording, it can search the earlier messages of the chat. The full output of commands it ran long ago may no longer be available to it. Choose `off` for a bot whose work depends on recalling long conversations word for word.
- **It never gets in your way.** It only runs while the bot is idle, with nothing queued or waiting for your answer. If you send a message while it runs, your message wins: the summary is abandoned and your message is answered from the full history.
- **It shows in the conversation.** A line says the bot's earlier conversation was summarized. Its cost appears in the bot's usage like any reply.

It applies to bots that use Claude on the Anthropic API, whichever way you connect to it: a Claude subscription, an API key or [Workload Identity Federation](workload-identity-federation.md). Bots on Amazon Bedrock, Google Vertex AI or other providers keep their full history.

In the console, set **Conversation history** in the bot's **Advanced configuration**: **Summarize when idle** is `before_cache_expiry`, **Keep full history** is `off`. Through the AI Sessions API, set `"idle_compaction": "before_cache_expiry"` or `"off"` in the `config` of the SOC bot (`POST /v1/agents`, `PATCH /v1/agents/{id}`). It is a SOC bot setting only: `ai_agent` records used by D&R rules do not take it. Leaving it out, or sending an empty value, means the default; any other value is refused. The API always returns the value in effect. Changing only this setting does not restart the bot.

## Routines

A routine runs a task for a bot on a schedule and posts the result in its conversation, for example a weekday morning brief of new detections. Manage them under **Routines** in the workspace.

## Limits

| Limit | Value |
|-------|-------|
| Bots per user | 20 |
| Bots per group | 6 |
| Enabled routines per user | 20 |
| Shortest routine interval | 5 minutes |

A ready-made team needs a free bot slot for each of its six bots. If you do not have enough, the team picker says how many slots it needs.
