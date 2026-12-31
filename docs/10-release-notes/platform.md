# Platform, CLI & SDKs Release Notes

Release notes for platform announcements, the command line interface and the SDKs. For the latest releases of every component, see the [release notes overview](index.md).

!!! tip "Subscribe"
    Get each release as it ships with the [Platform announcements RSS feed](https://docs.limacharlie.io/10-release-notes/platform.xml) or [CLI RSS feed](https://docs.limacharlie.io/10-release-notes/cli.xml).

## 2027-01-05

### Platform: Output settings that now take effect, and more from quiet sensors

Some output settings could be saved but did nothing. They now work, so an output that has one of them behaves differently.

#### Breaking Changes

- **Azure Storage Blob**: an output with a `dir` now writes its files into that folder. Before, it wrote them to the root of the container.
- **Slack**: an output with a `custom_transform` now shows the result of the transform in the message's attachment. Before, it showed the whole record.
- **Format options set to `1`**: `is_flat`, `is_prefix_data`, `is_payload_as_string` and `is_no_routing` now accept `1` as well as `true`, and so does `is_force_path_style` for Amazon S3. Before, `1` was ignored.
- **Delete on failure set to `1`**: [`is_delete_on_failure`](../5-integrations/outputs/delivery.md#after-a-failure) now accepts `1` as well as `true`. LimaCharlie then tries to delete the output for good when a delivery fails. Before, `1` was ignored and the output was only disabled for a while.

To keep the output as it was, remove the setting.

#### New Features

- **`NEW_DOCUMENT` on macOS**: Macs now send this event for new documents, scripts and programs, as Windows and Linux do. Expect a few more events from each Mac.
- **`lc:response` sensors**: `run`, `put`, `artifact_get`, `log_get`, `reboot`, `shutdown` and `logoff` now work on them, and your artifact collection rules apply to them.
- **`has cve` in D&R rules**: a rule can match when a known vulnerability affects a product at a given version.

See [Common Options](../5-integrations/outputs/stream-structures.md#common-options), [lc:response](../2-sensors-deployment/sensor-tags.md#lcresponse) and [has cve](../8-reference/detection-logic-operators.md#has-cve).

---

## 2026-12-28

### Platform: Complete results for LIMIT and for fields inside lists

An LCQL `LIMIT` now always applies to the finished result of an aggregation or an `ORDER BY`, never to the events it is computed from. Searches also read fields inside lists the same way in every part of a query.

#### Bug Fixes

- **Aggregations with a `LIMIT`**: a `COUNT`, `SUM`, `GROUP BY` or similar could stop reading early and return values that were too low, or miss groups. It happened when the filter used certain conditions, such as a list position (`event/NETWORK_ACTIVITY/[0]/...`), a wildcard inside a path, or `is tagged`. These searches now read the whole time range, so the values are the same with and without the `LIMIT`.
- **`ORDER BY` with a `LIMIT`, without an aggregation**: the search could sort only the first events it found. It now returns the first rows of the whole time range.
- **List positions and wildcards in `GROUP BY` and aggregated fields**: a path such as `event/NETWORK_ACTIVITY/[0]/DESTINATION/PORT` could be read as empty, which put every event in one group. It now returns the event's value.
- **Fields inside a list, without a position**: in a search that aggregates or selects fields, a path such as `event/NETWORK_ACTIVITY/DESTINATION/PORT` could find nothing. It now finds the field in every item of the list, in the filter, the selected fields, `GROUP BY` and aggregations.
- **Negative `LIMIT`**: a search with a negative `LIMIT` is now rejected with a clear error.

#### What to expect

- Affected searches can return different, correct results from now on. If you saved or reported numbers from one, run it again.
- Aggregations and sorted searches that used to stop early read the whole time range, so they can take longer and cost more than before. See [Make LIMIT Queries Scan Less](../4-data-queries/query-limits-and-performance.md#make-limit-queries-scan-less) for how to reduce both.
- With a path that has no position, an event with several items in the list is grouped by its whole list of values. Use a position, such as `[0]`, to group by one item. See [Paths inside lists](../4-data-queries/lcql-examples.md#paths-inside-lists).
- A search with a `LIMIT` but no sort, aggregation or stateful filter still stops as soon as it has enough events.
- When the `LIMIT` of an aggregation leaves out groups, the Search API response has a new `limit` object that says how many groups there are in total and whether an `ORDER BY` chose the returned ones. See [When a LIMIT Leaves Out Groups](../4-data-queries/lcql-examples.md#when-a-limit-leaves-out-groups).

See [LIMIT Syntax](../4-data-queries/lcql-examples.md#limit-syntax).

---

## 2026-12-06

### Platform: Add people without an account

You no longer need to ask someone to register before you can give them access. Enter an email address and a role in the web console (Users & Roles, Invite Teammate, the AI Terminal share card), or run the CLI, and LimaCharlie does the rest.

#### New Features

- **Accounts are created for you**: if the person has no LimaCharlie account, one is created and they get an email with a link to set a password. They have access to the organization in the same step. If they already had access, nothing changes and their role is left as it was; change it in Users & Roles.
- **SSO domains**: if the person's company domain enforces SSO sign-in, no password account is created. They get an invitation email and sign in once with their company SSO, then you add them again.
- **Role chosen when adding**: pick Owner, Administrator, Operator, Viewer or Basic when you add someone. Without a choice (API and CLI), the role is Basic.
- **API**: `POST /invite/user` creates the account for a user, and `POST /orgs/{oid}/users` takes `role` and `invite_missing`.

See [User Access](../7-administration/access/user-access.md#access-on-a-per-organization-basis).

### CLI 5.17.0

Install with `pip install --upgrade limacharlie`.

- **`user invite` creates the account first**: `limacharlie user invite --email <a>[,<b>...] [--file <path>] [--role <role>]` adds one or many people and prints, for each email, the outcome (`added`, `already_member` or `invite_sent`), whether an account was created, whether SSO is required, the role and a note. `limacharlie group member-add` creates the account the same way. Creating accounts needs user credentials (`limacharlie auth login` or a user API key). With an organization API key, a person without an account is emailed a request to sign up, and you run the command again afterwards.

### SDKs 5.17.0

The Python SDK ships in the `limacharlie` package: `pip install --upgrade limacharlie`.

- **Python SDK**: `Organization.add_user` takes `role` and `invite_missing`, and the new `Users.invite` and `Users.invite_to_group` create the account if needed, then add the person to the organization or group.

---

## 2026-08-20

### Platform: Multi-Provider AI Sessions

#### New Features

- **AI provider choice for user sessions**: user AI Sessions can now run on OpenAI (API key or Azure OpenAI), Google Gemini (AI Studio key or Vertex AI service account), and OpenRouter, in addition to Claude. Connect your own provider credentials under **User Settings → AI Terminal** (or via the API) and pick the provider on a session profile. Tool use and approvals, MCP servers, USD budget caps, hibernation, forking, and cost tracking work the same on every provider; a few capabilities stay Claude-only (plan mode, `bypassPermissions`, Task subagents, extended thinking). See [AI Providers](../9-ai-sessions/providers.md).

---

## 2026-05-09

### Vulnerability Management Uplift

Major uplift to the Vulnerability Reporting extension and its surfaces.

- **Canonical asset-tag namespace**: introduces the `lc:asset:*` tag convention (criticality, exposure, environment, owner, compliance) for cross-cutting asset metadata. The Vulnerability Reporting extension is the first consumer; the namespace is intended to be reused across LimaCharlie surfaces. See [Asset Tag Namespace](../2-sensors-deployment/asset-tags.md).
- **Vulnerability Reporting extension**: new public-facing documentation covering setup, scan modes (`scheduled` / `manual` / `all`), criticality-tag overrides, KEV + EPSS enrichment, LC Risk scoring, and the full action surface. See [Vulnerability Reporting](../5-integrations/extensions/limacharlie/vulnerability-reporting.md).
- **Finding resolutions**: documented the resolution model — every finding is implicitly **open** until an operator records `mitigated`, `accepted`, or `false_positive`. Accepted-exception expiries lapse back into the open count, and `vuln_finding.*` events (`created`, `closed`, `kev_match`, `state_changed`) can be routed via Outputs to Jira, Slack, Cases, etc.

---

## 2025-08-28

### Other Notable Updates

- **Org Templates**: Re-introduction of org templates during org creation. Currently offering EDR Quick Start and Basic Browser Monitoring to get the new org configured on creation. You can always add configurations as code using the IaC Generator.
- **Parsing Unstructured Logs**: With `parsing_grok` you can use OpenSearch Grok processor syntax, and tap into powerful ready-to-use Grok patterns and the vast knowledge of grokking data with Elastic.

---

## 2025-06-27

### New Community Rule Sets

Two new rule sets from community partners added to the LimaCharlie Add-Ons collection:

- **SoteriaSec Commercial Ruleset**: Google Workspace Rules
- **BLOKWORX Detection & Response**: Rules covering detection of a collection of remote access services usage

---

## 2025-05-20

### LimaCharlie Endpoint Protection

Releasing LimaCharlie Endpoint Protection, which integrates with third-party EDR solutions to provide a better view of security operations and extend agent capabilities. This functionality comprises the EPP Extension, Web App, and a previously released Endpoint Agent v4.33.6.

---

## 2025-02-28

### LimaCharlie Labs

Introducing LimaCharlie Labs, where we share brave experiments and early prototypes of features and extensions that may or may not become production, based on your input and feedback. Check the LABS badge on the Web App.

**Playbook Extension** is now available in Labs.

---

## 2025-02-21

### CLI 4.9.12

Add users, simplified. Wrapping the new API, a new command `limacharlie users invite` makes it easy to add a user, or a batch of users, to the org without requiring them to create a LimaCharlie account.

---

## 2024-10-28

### New MITRE Report API

Added a new REST API and CLI for producing a MITRE report for a given organization based on the D&R rules in place (using their tags like `attack..t1000.xxx`).

- **CLI**: `limacharlie mitre-report`

The resulting JSON report can be used with the [ATT&CK Navigator](https://mitre-attack.github.io/attack-navigator/). This capability makes it easier to track security coverage against the MITRE ATT&CK framework.

---

## 2024-10-17

### New Sort and Bulk Actions for Tables

Added the ability to sort columns in the LimaCharlie web app. In addition, tables now support bulk actions (Enable/Disable and Delete). This applies to the following sections: Adapters, YARA Rules, Secrets, Lookups, False Positive Rules, and Detection and Response Rules.
