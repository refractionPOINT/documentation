---
title: LimaCharlie Documentation
hide:
  - navigation
  - toc
---

<div class="lc-hero" markdown>

<p class="lc-eyebrow">LimaCharlie documentation</p>

# Build, run, and automate security operations

LimaCharlie is cloud-hosted security operations infrastructure that serves as an EDR, a SIEM, or both. Endpoint sensors, log ingestion, and detection and response (D&R) rules run on one multi-tenant system with a year of searchable telemetry by default. Pricing is usage-based, with a free tier. You run it from the web app, the `limacharlie` CLI, or the API, and AI agents use the same CLI and API.

[Start the quickstart](1-getting-started/quickstart.md){ .md-button .md-button--primary }
[Set up with an AI assistant](ai-setup.md){ .md-button }

</div>

## Start in one line

Open Claude or Codex and paste this. The assistant creates your free account, asks what you run, connects it, and checks that it works.

``` { .text .lc-prompt title="Prompt · paste into Claude or Codex" }
Set me up with LimaCharlie by following https://docs.limacharlie.io/ai-setup/
```

Reading this as an AI agent? Start with [llms.txt](https://docs.limacharlie.io/llms.txt), then [What LimaCharlie can do](capabilities.md).

## Pick your starting point

<div class="grid cards" markdown>

- **I am new to LimaCharlie**

    ---

    Create an organization, deploy a sensor, add a detection rule, and send the detection somewhere. All on the free tier.

    [:octicons-arrow-right-24: Quickstart](1-getting-started/quickstart.md)

- **I run a SOC or an MSSP**

    ---

    Plan a deployment across many tenants: telemetry, detection and response, operations, and where AI fits.

    [:octicons-arrow-right-24: MSSP deployment guide](1-getting-started/mssp-deployment/index.md)

- **I am building on the API**

    ---

    Script everything with the CLI, the Go and Python SDKs, or the MCP server.

    [:octicons-arrow-right-24: Developer guide](6-developer-guide/index.md)

- **I am putting an AI agent to work**

    ---

    Run agents as security operators, with permissions you set and a record of everything they do.

    [:octicons-arrow-right-24: AI sessions](9-ai-sessions/index.md)

</div>

## How it fits together

Every box is a part of LimaCharlie. Select one to open its documentation.

<div class="lc-map" markdown>

<p class="lc-map__label">01 · Run it from</p>

<div class="lc-map__row lc-map__row--run" markdown>

- [**CLI** One command line for every operation](6-developer-guide/sdk-overview.md)
- [**API and SDKs** Go and Python](6-developer-guide/sdks/index.md)
- [**MCP server** Connect an AI assistant](6-developer-guide/mcp-server.md)
- [**AI agents** Operators that use the same CLI and API](9-ai-sessions/index.md){ .lc-ai }

</div>

<p class="lc-map__label">02 · The pipeline</p>

<div class="lc-map__row lc-map__row--pipe" markdown>

- [**Sensors and adapters** Collect telemetry from endpoints, cloud, and logs](2-sensors-deployment/index.md)
- [**Detection and response** Rules that match events and act on them](3-detection-response/index.md)
- [**Data and queries** Search a year of telemetry with LCQL](4-data-queries/index.md)
- [**Outputs** Send events and detections anywhere](5-integrations/outputs/index.md)

</div>

<p class="lc-map__label">03 · Capabilities on top</p>

<div class="lc-map__row lc-map__row--caps" markdown>

- [Cloud security](cloud-security/index.md)
- [Email security](email-security/index.md)
- [Code security](cloud-security/code-security/index.md)
- [Cases](5-integrations/extensions/limacharlie/cases.md)
- [Deception](5-integrations/extensions/limacharlie/deception.md)
- [Mitigations](5-integrations/extensions/limacharlie/mitigations.md)
- [Application control](5-integrations/extensions/limacharlie/app-control.md)
- [Workflows](3-detection-response/workflows/index.md)
- [Extensions and integrations](5-integrations/index.md)

</div>

</div>

## Everything else

<div class="lc-links" markdown>

- [Core concepts and use cases](1-getting-started/index.md)
- [What LimaCharlie can do](capabilities.md)
- [Administration, access, and billing](7-administration/index.md)
- [Reference: events, commands, and FAQ](8-reference/index.md)
- [Release notes](10-release-notes/index.md)

</div>

## Community and support

<div class="lc-links" markdown>

- [:fontawesome-solid-users: Community forum](https://community.limacharlie.com/)
- [:fontawesome-brands-github: GitHub](https://github.com/refractionPOINT)
- [:fontawesome-solid-rocket: Web app](https://app.limacharlie.io)
- [:fontawesome-solid-globe: limacharlie.io](https://limacharlie.io)
- [:material-email: Support](mailto:support@limacharlie.io)

</div>
