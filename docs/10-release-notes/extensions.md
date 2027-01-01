# Extensions Release Notes

Release notes for limaCharlie extensions, such as Email Security. For the latest releases of every component, see the [release notes overview](index.md).

!!! tip "Subscribe"
    Get each release as it ships with the [Extensions RSS feed](https://docs.limacharlie.io/10-release-notes/extensions.xml).

## 2027-01-02

### Extensions: Endpoint Control replaces App Control and Network Control

[Endpoint Control](../5-integrations/extensions/limacharlie/endpoint-control.md) is the new name and the new record model of the Application Control extension (`ext-app-control`). One policy covers programs and the network, and one rule says everything about an app. The price, the permissions and the sensor events stay the same, and sensors need no update.

#### Improvements

- Two record types, `endpoint_control_policy` and `endpoint_control_rule`, replace `app_control_policy`, `app_control_rule`, `network_control_policy` and `network_control_rule`. Rules have no order: a block always wins.
- Your enabled records were converted for you. The old ones are still there, but they have no effect and can't be changed any more. If you keep records in Git, in a file or in a script, see [Moving from App Control and Network Control](../5-integrations/extensions/limacharlie/endpoint-control/moving.md).
- Deleting or disabling a policy now turns it off on the machines that no other policy covers. Before, they kept it. See [When a policy stops](../5-integrations/extensions/limacharlie/endpoint-control/stopping.md).
- **Check** says what happens to a program or a connection on a machine, and which rule decides. See [Checking a machine](../5-integrations/extensions/limacharlie/endpoint-control/check.md).

## 2026-12-16

### Extensions: Deception is generally available

[Deception](../5-integrations/extensions/limacharlie/deception.md) is generally available. It plants decoy files on endpoints and gives you tokens (links, QR codes, hostnames and documents) to place anywhere. Any use of one is a high-signal alert.

#### Improvements

- **Compatibility:** for containerized sensors on unsupported kernels, the plan and host rollout now report `sensor_container_kernel_unsupported`. If your automation matches `sensor_too_old`, handle the new code separately. Affected hosts keep their previous code until the next visit. Upgrade the host kernel or install the sensor directly on the host.

See [Decoys](../5-integrations/extensions/limacharlie/deception/decoys.md) for every reason a host can report.

### Extensions: Network Control is generally available

[Network Control](../5-integrations/extensions/limacharlie/endpoint-control/network.md) is out of preview. It is a host firewall that the sensor enforces on Windows, macOS and Linux, and it is part of the Application Control extension. It needs endpoint agent 5.6.0 or later, and kernel driver 5.6.0 or later on Windows.

### Extensions: Mitigations 1.35.0 works without Vulnerability Reporting

Release 1.35.0 of the Mitigations extension (`ext-mitigation`) makes the Vulnerability Reporting extension optional, and pauses web rules that check the query string.

#### Improvements

- An organization that is not subscribed to Vulnerability Reporting can now propose mitigations for hosts it names, or for every host in scope with the new `in_scope` field of `propose`. Exposure data, automatic proposals, AI drafting and removal once a host is patched still need Vulnerability Reporting. Nothing changes for organizations that have it.
- New stable values: the code `vuln_not_subscribed`, the proposal `trigger` value `request_noscan`, and the patch wait `not_seen_exposed`.
- `web_path_deny` records with a `query` condition are paused. `propose`, `approve` and `promote` refuse them with `query_condition_paused`, and the four catalog records that used one are withdrawn. Hosts that already have such a mitigation keep it until it expires or is removed.

See [Without Vulnerability Reporting](../5-integrations/extensions/limacharlie/mitigations.md#without-vulnerability-reporting) and [Query conditions are paused](../5-integrations/extensions/limacharlie/mitigations/web-path.md#query-conditions-are-paused).

---

## 2026-12-12

### Extensions: Cloudflare extension 1.0.16 creates a zone's first WAF custom ruleset and waits for new Logpush adapters

Release 1.0.16 of the Cloudflare extension (`ext-cloudflare`) fixes three behaviours found while exercising 1.0.15 against a live account.

#### Improvements

- `add_waf_custom_rule` now creates the zone's `http_request_firewall_custom` entrypoint ruleset when the zone has none, so the first custom rule on a zone no longer fails; `dry_run` still saves nothing. At account scope the action points to the custom ruleset's `ruleset_id` instead of failing.
- `create_logpush_job` first replays Cloudflare's destination validation against a LimaCharlie webhook adapter destination for up to 15 seconds, since a newly created adapter takes a few seconds to become reachable while Cloudflare validates synchronously. A create Cloudflare still rejects with `1002 error validating destination` is now retried instead of reported once.
- A Cloudflare `403` authentication error for a zone or account the credential cannot see is verified against the credential itself; when the credential works, the error is reported once as a non-retriable error naming the real cause (a wrong id, or a token not scoped to that resource) instead of being retried as a credential failure. Cloudflare error code `9106` is now treated as a credential error, so a rotated secret is re-read.
- Action parameters, responses and the action list (124 actions) are unchanged.

See [Cloudflare](../5-integrations/extensions/third-party/cloudflare.md).

---

## 2026-12-11

### Extensions: Cloudflare extension 1.0.15 reports deterministic Cloudflare errors once

Release 1.0.15 of the Cloudflare extension (`ext-cloudflare`) changes how failed actions are retried.

#### Improvements

- When Cloudflare rejects an action with a deterministic client error (a `4xx` other than `408` and `429`, such as a zone that does not exist, a product that is not enabled on the account or a ruleset that has not been created), the extension now marks the failure as non-retriable. The error is reported once instead of being retried three times.
- Authentication errors, rate limits, timeouts, Cloudflare server errors and transport failures are still retried, so a request made right after a secret rotation keeps succeeding on its retry.
- Action parameters, responses and the action list (124 actions) are unchanged.

See [Cloudflare](../5-integrations/extensions/third-party/cloudflare.md).

---

## 2026-12-10

### Extensions: Cloudflare extension 1.0.14 adds Access policy, Gateway, rate limiting, threat intelligence, Email Security and posture actions

Releases 1.0.13 and 1.0.14 of the Cloudflare extension (`ext-cloudflare`) add 84 typed actions, bringing it to 124 over the Cloudflare v4 API. Every new action keeps the extension's safety rails: an explicit selector is required, destructive modes must be chosen deliberately, and parameters that carry credentials accept `hive://secret/<name>` references and are masked in results.

#### New Features

- **Access policy containment, Access logs and user risk.** Lock a compromised identity out of an Access application with a deny policy (`list_access_apps`, `list_access_policies`, `create_access_deny_policy`, `delete_access_policy`) and end every session on an app (`revoke_access_app_tokens`); read the Access authentication log (`list_access_requests`) and the SCIM update log (`list_scim_updates`); read and reset Zero Trust user risk (`get_user_risk`, `reset_user_risk`, `get_risk_summary`, `list_risk_behaviors`).
- **Gateway rules and DLP profiles.** `add_gateway_block_rule` blocks domains fleet-wide with a new, optionally expiring DNS rule after checking every name locally; `list_gateway_rules`, `get_gateway_rule`, `create_gateway_rule`, `update_gateway_rule`, `delete_gateway_rule` and `reset_gateway_rule_expiration` manage DNS, HTTP and network rules; `list_dlp_profiles` and `get_dlp_profile` show what a DLP condition detects.
- **Account Lists and rate limiting.** `create_account_list`, `add_account_list_items`, `remove_account_list_items`, `list_account_lists`, `list_account_list_items` and `get_list_bulk_operation` back a single WAF rule with many IPs, ASNs or hostnames. `add_rate_limit_rule` and `get_rate_limit_ruleset` throttle or block clients that exceed a request rate, creating the zone's rate limiting entrypoint when it has none. `add_waf_custom_rule` and `add_rate_limit_rule` take `dry_run` to validate a rule without saving it.
- **Firewall event search.** `search_firewall_events` gains typed filters (rule, source, Ray ID, host, path, method, user agent, country, ASN, include and exclude lists), `order`, an exclusive `before` bound, a documented paging recipe and `include_limits` to return the zone's dataset limits.
- **Threat intelligence.** Intel lookups for IPs, domains, ASNs, URLs, WHOIS and domain category history (`lookup_ip`, `lookup_domain`, `lookup_domains`, `lookup_asn`, `lookup_url`, `lookup_whois`, `get_domain_history`); custom indicator feeds that publish a LimaCharlie IOC list into Cloudflare as a STIX 2.1 snapshot usable in Gateway policies; and Cloudforce One Threat Events (search, read, create singly or in bulk, list datasets, categories and indicator types) and Threat Signals (articles, extracted indicators, keyword and semantic search).
- **Email Security.** `search_email_messages` finds scanned mail; `get_email_message`, `get_email_message_detections`, `get_email_message_action_log` and `get_email_message_trace` explain it; `move_email_message` and `move_email_messages` pull delivered messages out of every recipient's mailbox (up to 1000 at a time), `release_email_messages` delivers quarantined mail, and the bulk job actions watch or cancel jobs.
- **Alerting and security posture.** Cloudflare Notifications can be routed to a LimaCharlie webhook adapter (`create_webhook_destination`, `create_alert_policy`, `update_alert_policy`, `get_alert_history`, …) so every alert becomes an event; Security Center insights (`list_security_insights`, `summarize_security_insights`, `get_security_insight_context`, `dismiss_security_insight`) and CASB findings (`list_casb_findings`, `get_casb_finding`, `list_casb_finding_instances`, `ignore_casb_finding`, `unignore_casb_finding`) can be triaged and dismissed or ignored.

#### Improvements

- `verify_token` verifies account-owned tokens (`cfat_…`) through the account endpoint when an account id is known, instead of reporting them invalid.
- Error messages carry every Cloudflare error and error-chain entry, not only the first, so the reason behind a failure (for example the WHOIS endpoint's user-owned-token requirement) is visible to operators and playbooks.
- The documentation page now also covers the WARP device, Access service token, Analytics SQL, Log Explorer, Logpush and audit log filter actions that earlier releases added, and its least-privilege permission table covers every action group.

See [Cloudflare](../5-integrations/extensions/third-party/cloudflare.md).

---

## 2026-09-07

### Extensions: Email Security bulk remediation, verdict revisions and the managed-detection switch

#### New Features

- **Bulk remediation over a selection you name.** Any search result — a filtered page of the queue, a hunt, a list of ids in a file — can now be remediated at the provider in one operation, with the campaign sweep's preview-then-confirm discipline: `POST /actions/bulk/preview` reports each message's current state and the distinct-mailbox blast radius and mints a confirmation derived from that exact selection, `POST /actions/bulk/execute` returns a `bulk_id` immediately and paces the provider writes in the background, and `GET /actions/bulk/{bulk_id}` reports per-message outcomes and running counts. Capped at 500 per call, refused rather than truncated above it. `limacharlie mailsec message bulk-action` wraps the pair, reads its selection from `--msg-uuids`, `--input-file` or standard input, and carries the outcome in its exit code.
- **Verdict revisions are documented end to end.** `POST /messages/{msg_uuid}/verdict` re-judges one message in the `analyst` or `ai` seat with a required rationale, and `GET /messages/{msg_uuid}/revisions` serves the whole append-only chain with the prior state each revision displaced. Re-recording a verdict a message already carries is a success reporting `applied: false`, not an error. Revising requires `mailsec.act` rather than `mailsec.set`, because it can promote a message's evidence to the 400-day lane and emits an `EMAIL_VERDICT`.
- **A resolved user report can be reopened.** `POST /reports/{report_id}/reopen` (`limacharlie mailsec report reopen`) puts a report back in the queue and keeps its resolution columns, so the row still reads "previously resolved by …" rather than erasing what is being disputed. It is the escape hatch the abuse-mailbox auto-resolver depends on.
- **The managed detection pack has a documented switch.** The `managed_rules` policy record, the console's Settings toggle, and the `set_managed_rules` / `get_managed_rules` extension actions all write the same thing. Absent means enabled; a record that states no value is refused; a change reaches the pipeline in seconds, with a five-minute backstop.
- **Link detonation is documented**: what triggers it (a `suspicious` verdict with links, up to five URLs per message), the organization-wide claim that makes a campaign cost one fetch, every refusal reason, and what a `mode: detonation` verdict revision means — including that it never overrules a person or an agent.
- **Time to verdict is a real number.** `coverage`'s `overview.processing_latency_p95` reports p50/p95/p99 with the basis it measures, the denominator it measured over, and — when there is no number — which of the two honest reasons applies. Backfilled and re-driven mail is excluded so a recovery cannot report a latency measured in days.
- New [Troubleshooting](../email-security/troubleshooting.md) page: the entitlement gate (mail that arrives while unsubscribed is never read and is never backfilled), watch renewals, silent-mailbox stalls, `EMAIL_INGEST_ERROR`, connection handover during a platform update, and the 30-day deletion clock.
- Custom rules now document `scope` versus the `?` path wildcard — only `scope` correlates two conditions on the *same* link or attachment — and state plainly that a rule using `lookup`, or a `post_verdict` rule, cannot be backtested.

See [Bulk Remediation](../email-security/remediation.md), [Detections & Verdicts](../email-security/detections.md#revising-a-verdict), [Policy Reference](../email-security/policy.md#managed_rules) and [Troubleshooting](../email-security/troubleshooting.md).

---

## 2026-09-04

### Extensions: Email Security tenant purge

#### New Features

- **Tenant purge for Email Security**: everything Email Security holds for an organization can now be deleted on request — the message index and the up-to-400-day evidence lane, campaigns, sender profiles, the product's action audit trail, user (abuse-mailbox) reports, stored raw messages and their parsed copies, link-detonation results, and the organization's provider connection and policy configuration. The purge also stops the mail connections at Microsoft 365 and Google Workspace, so the provider stops sending notifications instead of repopulating the index. It is irreversible, requires Owner-level authority (`mailsec.act`, `billing.ctrl` and `user.ctrl` together), and is recorded in the organization's audit log with the caller's identity and an optional reason.
- The purge is two steps, and previews by default: `limacharlie mailsec tenant purge` prints the warning and mints a single-use confirmation token that expires in five minutes, and destroys nothing until that token is passed back with `--confirm`. A purge that reports `complete: false` did not finish and can simply be re-run with a fresh token. The Python SDK exposes the same pair as `Mailsec.prepare_tenant_purge()` and `Mailsec.purge_tenant()`.
- Email Security data is now also deleted **automatically**: 30 days after an organization unsubscribes from the extension — resubscribing at any point inside that window cancels the scheduled deletion — and immediately when the organization itself is deleted.

See [Data retention and deletion](../email-security/policy.md#data-retention-and-deletion), the [CLI notes](../email-security/cli.md#the-tenant-purge-is-irreversible) and [`DELETE /tenant`](../email-security/api-reference.md#delete-tenant).

---

## 2025-05-20

### Extensions

Endpoint Protection extension: a component of the EPP solution that codifies key configurations for Microsoft Defender.

---

## 2025-03-28

### Extensions and Adapters

- **Git-Sync**: Take the best from LimaCharlie Infrastructure as Code by connecting with Git and syncing the desired sections of your configurations in an easy-to-use UI. See [documentation](../5-integrations/extensions/limacharlie/git-sync.md).
- **ext-renigma v1.0.0**: Initial release of integration with REnigma, an advanced malware analysis platform leveraging its unique Record and Replay technology.
- **Mimecast adapter**: Connect to the Mimecast API to stream audit events as they happen.

---

## 2025-03-14

### Add-Ons and Adapters

- **PandaDoc adapter**: Connect and fetch PandaDoc API logs.
- **CrowdStrike Falcon Cloud adapter**: Connect to CrowdStrike Falcon Cloud to stream events as they happen in the CrowdStrike Falcon Console.
- **Cloud-CLI v1.4.8 Extension**: Improved observability in CLI extensions such as ext-cloud-cli. Additionally, improved error handling and reporting around long-running CLI commands which may have gotten stuck or timed out.

---

## 2025-01-09

### ext-usage-alerts v1.0.0

Newly released extension which allows you to create, maintain, and automatically refresh usage alert conditions for an organization.
