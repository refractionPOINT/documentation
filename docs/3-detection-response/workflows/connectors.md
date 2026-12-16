---
description: The Workflows connector catalog - every connector action, its fields, API hosts, connection kinds, field types, results and limits.
---

# Connectors

!!! warning "Experimental"
    Workflows is available to selected organizations during the experimental rollout. See [Workflows](index.md).

A `connector` step runs one fixed request to a vendor API. The source names the action and a [connection](actions.md#connections) and fills in typed fields. It never sets the URL, the method, headers or credentials.

In the workflow catalog, search for an action or field, choose an action and review its host and credential requirements. **Open as a draft** turns required fields into workflow inputs. The example values stay in the catalog. Bind the `service` connection to a secret in the policy before you run it.

For a custom HTTP step, choose **Import an OpenAPI operation**. Open a JSON file up to 2 MiB in OpenAPI 3.0 or 3.1 format with one public HTTPS server. The browser reads the file locally and previews the generated request. Check its host and path before opening the draft. The importer supports up to 500 operations, simple string path and query parameters, and inline JSON object bodies. It omits optional fields and skips operations that need unsupported parameters or schema references. It does not import credentials or register an OAuth application.

The list available to your organization is in the catalog (`GET /catalog`, or `limacharlie workflow catalog`). Treat it as authoritative: it can differ from this page between regions. Each entry can also report:

| Key | Meaning |
| --- | --- |
| `provider` | The product. |
| `fields`, `required` | Every field, and the ones a step must supply. |
| `write` | `true` when the action changes vendor state. Writes are never retried after an ambiguous outcome. |
| `host` | The first approved API host. `*.` marks a tenant subdomain. |
| `kinds` | The connection kinds the action accepts. |
| `example` | Fictitious field values. |
| `setup` | How to create the credential, the permissions it needs and how to store it. |

## Field types

Values are checked when the workflow compiles (literals) and again before the secret is read (resolved references and expressions). A field that fails never reaches the vendor.

| Type | Accepts |
| --- | --- |
| `string` | One line, 1 to 256 bytes unless the action says otherwise. |
| `text` | Free text with line breaks and tabs, up to 4096 bytes unless the action says otherwise. |
| `id` | A vendor identifier placed in the URL path: no whitespace, `/`, `\`, `%`, or `.` and `..` alone. |
| `email` | An address with a plain local part (letters, digits, `.`, `_`, `%`, `+`, `'`, `-`). |
| `ip`, `ip_or_cidr` | An IPv4 or IPv6 address without a zone; or a masked prefix. |
| `domain` | A lowercase public DNS name (not `localhost`, `.internal`, `.local` and similar). |
| `hostname` | DNS labels of letters, digits and hyphens. |
| `url` | An absolute `http` or `https` URL without spaces. |
| `hash` | MD5, SHA-1 or SHA-256 hex. |
| `hex_id`, `sys_id` | 32 lowercase hex characters (Cloudflare IDs, ServiceNow sys_id). |
| `record_number` | A ServiceNow number such as `INC0010001`. |
| `github_login`, `github_repo`, `project_path` | A GitHub user or organization login; a repository name; a GitLab numeric ID or `group/sub/project` path. |
| `integer`, `boolean`, `enum` | A whole JSON number in the listed range; `true` or `false`; one of the listed values. |
| `strings` | 1 to 20 labels or tags, each 1 to 255 bytes without whitespace or commas. |
| `blocks` | 1 to 50 Slack Block Kit objects. |

Values that go into a vendor query language are restricted so they cannot add clauses: ServiceNow encoded queries take only `email`, `record_number` and `sys_id` values, and the Defender OData filter only a `hostname`.

## Results

- A read by ID or name fails when the vendor reports that it does not exist.
- A lookup by indicator (VirusTotal, AlienVault OTX, Have I Been Pwned, ServiceNow by number or email, Slack by email) returns `{"found": false}` when there is no match, and `"found": true` with the data otherwise.
- Lists return the first page as `{"items": [...], "count": n}`. The count covers that page only. For `sentinelone.list_agents` and `sentinelone.list_threats`, a returned `next_cursor` means there are more results. Neither action accepts a cursor to retrieve another page.
- Results keep the fields listed by the action, or the vendor object without links and metadata. Keys that carry credentials (any key ending in `password`, `secret`, `token`, `apikey`, `privatekey`, `credential(s)`, `cookie`, `authorization`, `passphrase` or `sessionid`, ignoring case, `_` and `-`) are removed at every depth. For example GitHub secret scanning alerts never include the detected secret.
- A write returns the vendor's receipt, such as an ID or number. A success status without the receipt is `unknown`, never retried.

## Limits

- A response over 128 KiB fails. VirusTotal and OTX objects for very popular indicators can exceed it.
- `oauth2` uses only the refresh-token grant and does not store rotated refresh tokens. Client-credentials-only APIs (CrowdStrike Falcon, Jamf Pro, Auth0 Management) and signed requests (Duo, Mimecast, AWS) are not supported.
- Only the vendors' public cloud hosts are approved. Self-managed GitLab, GitHub Enterprise Server or data-residency hosts, and on-premises products, need the generic [HTTP steps](actions.md#http-steps).
- Cloudflare IP Access rules accept IPv4 `/16` and `/24` and IPv6 `/32`, `/48` and `/64` ranges. Other ranges fail before the request.
- Zendesk creates a missing requester with the email as their name.
- No action submits files or URLs for analysis, starts a scan, or returns a credential.

## Actions

In the tables, `?` marks an optional field. An action marked **probe** is the fixed read used by the [connection check](actions.md#check-a-connection) for its provider. Microsoft Entra ID, Teams and Intune share one Microsoft Graph probe. VirusTotal, AbuseIPDB, AlienVault OTX and Freshservice have no probe, so a check answers `unsupported`.

### Slack

Hosts: `slack.com`. Kinds: `bearer`, `oauth2`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `slack.send_message` | write | `channel` (string), `text` (text), `thread_ts`? (string), `blocks`? (blocks) | Post a message to a Slack channel with chat.postMessage. |
| `slack.auth_test` | read, probe | none | Check the Slack token and return the workspace and identity it belongs to (auth.test). |
| `slack.lookup_user_by_email` | read | `email` (email) | Find a Slack user by email address (users.lookupByEmail). Returns found: false when no user has that address. |
| `slack.get_user` | read | `user` (id) | Read a Slack user by ID (users.info), including admin, bot and deactivated flags. |

### Microsoft Entra ID

Hosts: `graph.microsoft.com`. Kinds: `bearer`, `oauth2`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `graph.get_user` | read | `user` (id) | Read a Microsoft Entra user by ID or user principal name from Microsoft Graph. |
| `graph.get_organization` | read, probe | none | Read the tenant's ID, name and verified domains. Used to check a Microsoft Graph connection. |
| `graph.list_user_groups` | read | `user` (id) | List the groups and directory roles a user is a direct member of (up to 100). |
| `graph.get_risky_user` | read | `user_id` (id) | Read Microsoft Entra ID Protection risk state and level for a user object ID. |
| `graph.revoke_sign_in_sessions` | write | `user` (id) | Revoke a user's refresh tokens and session cookies so every app must sign in again. |

### Microsoft Teams

Hosts: `graph.microsoft.com`. Kinds: `bearer`, `oauth2`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `teams.send_message` | write | `team_id` (id), `channel_id` (id), `text` (text), `content_type`? (text\|html) | Post a message to a Microsoft Teams channel through Microsoft Graph. |

### Microsoft Intune

Hosts: `graph.microsoft.com`. Kinds: `bearer`, `oauth2`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `intune.get_managed_device` | read | `device_id` (id) | Read an Intune managed device by ID: owner, OS, compliance and last sync. |
| `intune.list_user_managed_devices` | read | `user` (id) | List the Intune managed devices of a user with OS, compliance state and last sync. |

### Microsoft Defender for Endpoint

Hosts: `api.security.microsoft.com`, `api.securitycenter.microsoft.com`, `api-us.securitycenter.microsoft.com`, `api-eu.securitycenter.microsoft.com`, `api-uk.securitycenter.microsoft.com`. Kinds: `bearer`, `oauth2`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `defender.list_machines` | read, probe | `computer_dns_name`? (hostname), `limit`? (integer 1-100) | List Defender for Endpoint machines, optionally by exact computer DNS name. |
| `defender.get_machine` | read | `machine_id` (id) | Read a Defender for Endpoint machine: health, risk, exposure, OS and last IPs. |
| `defender.list_machine_alerts` | read | `machine_id` (id) | List the alerts of a Defender for Endpoint machine. |
| `defender.isolate_machine` | write | `machine_id` (id), `comment` (text), `isolation_type`? (Full\|Selective) | Isolate a machine from the network. Selective isolation keeps Outlook, Teams and Skype working. |
| `defender.release_machine` | write | `machine_id` (id), `comment` (text) | Release a machine from isolation. |

### Okta

Hosts: `<tenant>.okta.com`, `<tenant>.okta-emea.com`, `<tenant>.oktapreview.com`. Kinds: `api_key`, `bearer`, `oauth2`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `okta.get_user` | read | `user` (id) | Read an Okta user by ID or login. |
| `okta.get_current_user` | read, probe | none | Read the Okta user the credential acts as. Used to check an Okta connection. |
| `okta.list_user_groups` | read | `user` (id) | List the groups of an Okta user. |
| `okta.list_user_factors` | read | `user` (id) | List the enrolled MFA factors of an Okta user. |
| `okta.suspend_user` | write | `user` (id) | Suspend an active Okta user. The user cannot sign in until unsuspended. |
| `okta.unsuspend_user` | write | `user` (id) | Return a suspended Okta user to active. |
| `okta.clear_user_sessions` | write | `user` (id), `revoke_oauth_tokens`? (boolean) | End all Okta sessions of a user, and optionally revoke the OAuth tokens issued to them. |

### Jira Cloud

Hosts: `<tenant>.atlassian.net`. Kinds: `basic`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `jira.create_issue` | write | `project` (string), `summary` (string), `issue_type` (string), `description`? (text), `labels`? (strings), `priority`? (string) | Create a Jira Cloud issue. |
| `jira.get_myself` | read, probe | none | Read the Jira account the credential acts as. Used to check a Jira connection. |
| `jira.get_issue` | read | `issue` (id) | Read a Jira issue's summary, status, priority, assignee and labels by key or ID. |
| `jira.add_comment` | write | `issue` (id), `body` (text) | Add a comment to a Jira issue. |

### ServiceNow

Hosts: `<tenant>.service-now.com`. Kinds: `basic`, `bearer`, `oauth2`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `servicenow.create_incident` | write | `short_description` (string), `description`? (text), `urgency`? (string), `impact`? (string), `caller_id`? (string), `assignment_group`? (string), `category`? (string) | Create a ServiceNow incident with the Table API. |
| `servicenow.list_incidents` | read, probe | `assignment_group`? (sys_id), `limit`? (integer 1-100) | List the newest active incidents, optionally for one assignment group sys_id. |
| `servicenow.get_incident` | read | `number` (record_number) | Read an incident by number. Returns found: false when no incident has that number. |
| `servicenow.add_work_note` | write | `sys_id` (sys_id), `work_notes` (text) | Add a work note to an incident by sys_id. |
| `servicenow.get_user_by_email` | read | `email` (email) | Read a ServiceNow user's name, title, department, manager and active and locked-out state by email. Returns found: false when there is none. |

### PagerDuty

Hosts: `api.pagerduty.com`, `api.eu.pagerduty.com`. Kinds: `api_key`, `bearer`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `pagerduty.list_abilities` | read, probe | none | List the account's abilities. Used to check a PagerDuty connection. |
| `pagerduty.create_incident` | write | `from_email` (email), `service_id` (id), `title` (string), `urgency`? (high\|low), `details`? (text) | Open a PagerDuty incident on a service. from_email must be a PagerDuty user. |
| `pagerduty.get_incident` | read | `incident_id` (id) | Read a PagerDuty incident: status, urgency, service and assignments. |
| `pagerduty.list_oncalls` | read | `schedule_id`? (id), `escalation_policy_id`? (id) | List who is on call now, optionally for one schedule or escalation policy. |

### GitHub

Hosts: `api.github.com`. Kinds: `bearer`, `oauth2`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `github.get_rate_limit` | read, probe | none | Read the token's rate limit. Used to check a GitHub connection without using quota. |
| `github.get_user` | read | `username` (github_login) | Read a GitHub user's public profile by login. |
| `github.list_org_members` | read | `org` (github_login), `filter`? (all\|2fa_disabled), `role`? (all\|admin\|member) | List organization members (up to 100), for example the ones without two-factor authentication. |
| `github.list_secret_scanning_alerts` | read | `org` (github_login), `state`? (open\|resolved), `limit`? (integer 1-50) | List an organization's secret scanning alerts. The detected secret values are removed from the result. |
| `github.list_dependabot_alerts` | read | `org` (github_login), `state`? (auto_dismissed\|dismissed\|fixed\|open), `severity`? (low\|medium\|high\|critical), `limit`? (integer 1-25) | List an organization's Dependabot alerts, optionally by severity. |
| `github.create_issue` | write | `owner` (github_login), `repo` (github_repo), `title` (string), `body`? (text), `labels`? (strings) | Open an issue in a GitHub repository. |

### GitLab

Hosts: `gitlab.com`. Kinds: `bearer`, `oauth2`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `gitlab.get_current_user` | read, probe | none | Read the GitLab user the token acts as. Used to check a GitLab connection. |
| `gitlab.list_group_members` | read | `group` (project_path) | List a group's members including inherited ones (up to 100), with access level and expiry. |
| `gitlab.create_issue` | write | `project` (project_path), `title` (string), `description`? (text), `labels`? (strings) | Open an issue in a GitLab project, by ID or full path. |

### Google Workspace

Hosts: `admin.googleapis.com`. Kinds: `oauth2`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `google.get_customer` | read, probe | none | Read the Workspace customer ID and primary domain. Used to check a Google Workspace connection. |
| `google.get_user` | read | `user` (id) | Read a Workspace user by primary email, alias or ID: suspension, admin, 2-Step Verification and last login. |
| `google.list_user_tokens` | read | `user` (id) | List the third-party apps a user granted OAuth access to, with their scopes. |
| `google.list_login_events` | read | `user` (id), `limit`? (integer 1-100) | List a user's recent login audit events with IP address and outcome. |
| `google.sign_out_user` | write | `user` (id) | Sign a user out of all web and device sessions and reset their sign-in cookies. |

### SentinelOne

Hosts: `<tenant>.sentinelone.net`. Kinds: `api_key`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `sentinelone.list_agents` | read, probe | `computer_name`? (hostname), `limit`? (integer 1-100) | List agents, optionally whose computer name contains a value, with network status and threat state. |
| `sentinelone.list_threats` | read | `agent_id`? (id), `limit`? (integer 1-100) | List threats, optionally for one agent ID. |
| `sentinelone.disconnect_agent` | write | `agent_id` (id) | Network-quarantine one agent. It keeps talking to the management console. |
| `sentinelone.connect_agent` | write | `agent_id` (id) | Reconnect one network-quarantined agent. |

### VirusTotal

Hosts: `www.virustotal.com`. Kinds: `api_key`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `virustotal.get_file` | read | `hash` (hash) | Look up a file by MD5, SHA-1 or SHA-256: detections, reputation and names. Returns found: false for unknown files. |
| `virustotal.get_domain` | read | `domain` (domain) | Look up a domain: detections, reputation, categories and registrar. |
| `virustotal.get_ip` | read | `ip` (ip) | Look up an IP address: detections, reputation, ASN and country. |
| `virustotal.get_url` | read | `url` (url) | Look up a URL that was analysed before: detections, categories and final URL. Returns found: false when it was never analysed. It never submits the URL for analysis. |

### AbuseIPDB

Hosts: `api.abuseipdb.com`. Kinds: `api_key`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `abuseipdb.check_ip` | read | `ip` (ip), `max_age_days`? (integer 1-365) | Read an IP address's abuse confidence score, report count, ISP, usage type and Tor flag. |

### AlienVault OTX

Hosts: `otx.alienvault.com`. Kinds: `api_key`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `otx.get_indicator` | read | `type` (IPv4\|IPv6\|domain\|hostname\|file), `indicator` (string) | Read OTX general information for an IP, domain, hostname or file hash: pulse count, pulses and reputation. |

### Have I Been Pwned

Hosts: `haveibeenpwned.com`. Kinds: `api_key`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `hibp.get_subscription_status` | read, probe | none | Read the API key's subscription and rate. Used to check a Have I Been Pwned connection. |
| `hibp.get_account_breaches` | read | `account` (email), `include_unverified`? (boolean) | List the names of breaches an email address appears in. Returns found: false when there are none. |

### Cloudflare

Hosts: `api.cloudflare.com`. Kinds: `bearer`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `cloudflare.verify_token` | read, probe | none | Check that a user API token is active. Used to check a Cloudflare connection. |
| `cloudflare.list_zones` | read | `name`? (domain) | List the zones the token can read (up to 50), optionally by exact name. |
| `cloudflare.block_ip` | write | `zone_id` (hex_id), `ip` (ip_or_cidr), `notes`? (string) | Block an IPv4, IPv6 address or CIDR range on a zone with an IP Access rule. |
| `cloudflare.delete_ip_rule` | write | `zone_id` (hex_id), `rule_id` (hex_id) | Delete a zone IP Access rule by ID, for example to lift a block. |

### Zendesk

Hosts: `<tenant>.zendesk.com`. Kinds: `basic`, `bearer`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `zendesk.get_current_user` | read, probe | none | Read the Zendesk user the credential acts as. Used to check a Zendesk connection. |
| `zendesk.create_ticket` | write | `subject` (string), `comment` (text), `priority`? (low\|normal\|high\|urgent), `type`? (problem\|incident\|question\|task), `tags`? (strings), `requester_email`? (email) | Open a Zendesk ticket. |
| `zendesk.get_ticket` | read | `ticket_id` (integer) | Read a Zendesk ticket's subject, status, priority, assignee and tags. |
| `zendesk.add_comment` | write | `ticket_id` (integer), `body` (text), `public`? (boolean) | Add a comment to a Zendesk ticket. Comments are internal notes unless public is true. |

### Freshservice

Hosts: `<tenant>.freshservice.com`. Kinds: `basic`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `freshservice.create_ticket` | write | `email` (email), `subject` (string), `description` (text), `priority`? (integer 1-4), `status`? (integer 2-5) | Open a Freshservice ticket for a requester email. Priority 1-4 is low to urgent; status 2-5 is open, pending, resolved, closed. |
| `freshservice.get_ticket` | read | `ticket_id` (integer) | Read a Freshservice ticket's subject, status, priority and requester. |

### Datadog

Hosts: `api.datadoghq.com`, `api.us3.datadoghq.com`, `api.us5.datadoghq.com`, `api.datadoghq.eu`, `api.ap1.datadoghq.com`, `api.ddog-gov.com`. Kinds: `api_key`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `datadog.validate_api_key` | read, probe | none | Check that the API key is valid. Used to check a Datadog connection. |
| `datadog.create_event` | write | `title` (string), `text` (text), `alert_type`? (error\|warning\|info\|success), `priority`? (normal\|low), `tags`? (strings) | Post an event to the Datadog event stream. |

### Webex

Hosts: `webexapis.com`. Kinds: `bearer`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `webex.get_me` | read, probe | none | Read the Webex identity of the token. Used to check a Webex connection. |
| `webex.send_message` | write | `room_id` (id), `markdown` (text) | Post a Markdown message to a Webex space. |

### Linear

Hosts: `api.linear.app`. Kinds: `api_key`, `bearer`.

| Action | Effect | Fields | Description |
| --- | --- | --- | --- |
| `linear.get_viewer` | read, probe | none | Read the Linear user and organization of the credential. Used to check a Linear connection. |
| `linear.create_issue` | write | `team_id` (id), `title` (string), `description`? (text), `priority`? (integer 0-4) | Create a Linear issue in a team. Priority is 0 (none) to 4 (low), 1 is urgent. |
