# Cloudflare

The Cloudflare LimaCharlie Extension exposes the incident-response and investigation surface of a Cloudflare account/zone (the Cloudflare v4 API) to D&R rules and AI agents. It enables automated edge and Zero Trust containment directly from detections — block a malicious source at the WAF or with a rate limiting rule, revoke a Zero Trust Access user's sessions, disconnect a compromised WARP device, disable or rotate a leaked Access service token, lock an identity out of an Access application, push IOCs onto a Gateway block list or an account List, purge cache, fix a hijacked DNS record, or pull a phishing email out of mailboxes — without bouncing through a separate SOAR.

It also brings Cloudflare's own telemetry and intelligence into the investigation: firewall events, the Analytics SQL API, Log Explorer, the audit, Access and SCIM logs, Intel lookups, Cloudforce One threat events, Security Center insights and CASB findings. Cloudflare Notifications and Logpush can be pointed at LimaCharlie webhook adapters so that Cloudflare alerts and logs become events D&R rules act on.

The extension provides two layers:

- **Typed actions** for the common containment, triage, investigation and observability workflows, with friendly parameter names and built-in safety rails.
- A generic **`api_call`** passthrough for any Cloudflare v4 endpoint not covered by a typed action, including non-enveloped surfaces like the GraphQL Analytics API.

Authentication is a scoped **API Token** (Bearer) or the legacy **Global API Key** — both static, no user interaction.

## Setup

### 1. Create an API Token

In the Cloudflare dashboard (**My Profile → API Tokens**, or **Account Home → Manage Account → API Tokens**), create a token and grant only the permission groups for the actions you will use, scoped to the specific account and/or zone rather than "all accounts / all zones". The least-privilege set per capability:

| Capability | Permission group (Read/Edit) | Scope |
| --- | --- | --- |
| IP Access Rules (account) | Account Firewall Access Rules — Edit | Account |
| IP Access Rules (zone) | Firewall Services — Edit | Zone |
| WAF custom rules / rulesets | Account WAF / Zone WAF + Rulesets — Edit | Account / Zone |
| Rate limiting rules | Zone WAF — Edit (add, including its entrypoint lookup) / Read (get) | Zone |
| Zero Trust Access (users, sessions) | Access: Apps and Policies + Access: Organizations, Identity Providers, and Groups — Edit | Account |
| Access apps and policies | Access: Apps — Read; Access: Policies — Read / Write (Access: Apps and Policies or Zero Trust also cover both) | Account |
| Access app token revocation | Access: Apps — Revoke (or Write; Zero Trust — Write also works) | Account |
| Access authentication log | Access: Audit Logs — Read (or Zero Trust — Read) | Account |
| SCIM update log | Access: SCIM Logs — Read | Account |
| User risk | Zero Trust: PII — Read (reads); Zero Trust — Write (reset) / Read (behaviors) | Account |
| Access service tokens | Access: Service Tokens — Read (list) / Write (disable, enable, refresh, rotate) | Account |
| Gateway lists and rules, DLP profiles | Zero Trust — Read (reads) / Edit (writes) | Account |
| WARP devices and registrations | Zero Trust — Edit ("Zero Trust Write" in the API); API-token auth only | Account |
| Account Lists | Account Filter Lists — Read (reads, and the List read `add_account_list_items` makes first) / Edit (create, add, remove) | Account |
| DNS read / edit | DNS — Read / Edit | Zone |
| Cache purge | Cache Purge — Purge | Zone |
| Audit log | Account Settings — Read | Account |
| Firewall events (GraphQL) | Account Analytics — Read | Account |
| Analytics SQL API | Account Analytics — Read; zone scope also accepts Zone Analytics — Read | Account / Zone |
| Log Explorer / Logpush jobs | Logs — Read (`query_logs`) / Logs — Edit ("Logs Write" in the API) for Logpush jobs | Account / Zone |
| Account members | Account Membership — Edit | Account |
| Intel lookups | Intel — Read | Account |
| Custom indicator feeds | Intel — Read (list, get, poll, download) / Intel — Write (create); the account must be an indicator feed provider | Account |
| Cloudforce One Threat Events and Threat Signals | Cloudforce One — Read / Write (event creation); API-token auth only; needs the Cloudforce One entitlement | Account |
| Email Security | Cloud Email Security — Read (search, message reads, bulk job reads) / Write (move, release, cancel) | Account |
| Notifications | Notifications — Read / Write (Account Settings — Read / Write also work) | Account |
| Security Center insights | Account Security Center Insights — Read / Edit (dismiss) | Account |
| CASB findings | CASB — Read / Write (ignore, unignore); Zero Trust — Read / Write also work; API-token auth only | Account |

Only add what you will use — a valid token missing a permission group returns `403` (often error code `9109`) on that endpoint; that is a scope problem, not a bad token. Resolve current permission-group names/IDs at setup via `GET /accounts/{account_id}/tokens/permission_groups`.

A legacy **Global API Key** works too (your account email plus the key), but it has full account access and **cannot be scoped** — prefer a token. Cloudflare documents API-token auth only for the WARP device, Cloudforce One and CASB endpoints; with a Global API Key configured, those actions refuse to run before calling Cloudflare. Conversely, Cloudflare documents `update_indicator_feed` and `upload_indicator_feed_snapshot` for the Global API Key only, so they may fail with an authentication error under a token.

### 2. Subscribe to the extension

Subscribe to `ext-cloudflare` from the LimaCharlie **Marketplace** (Extensions → Add-Ons).

### 3. Store the secret

In [Secrets Manager](../../../7-administration/config-hive/secrets.md), create a new secret (for example `cloudflare-api-token`) and paste the API token (or Global API Key) as its value.

### 4. Configure the extension

In **Extensions → ext-cloudflare → Configuration**, fill in:

| Field | Required | Value |
| --- | --- | --- |
| `api_token` | one auth mode | Reference to the API token secret, e.g. `hive://secret/cloudflare-api-token`. |
| `email` | legacy only | Account email for legacy Global API Key auth (paired with `api_key`). |
| `api_key` | legacy only | Reference to the Global API Key secret (paired with `email`). |
| `account_id` | no | Default account id for account-scoped actions. Any action can override it. |
| `zone_id` | no | Default zone id for zone-scoped actions. Any action can override it. |

Provide **either** `api_token` **or** `email` + `api_key`, not both.

## Scoping: account vs zone

Cloudflare resources are either **account-scoped** or **zone-scoped**. Set default `account_id` / `zone_id` in the config; any action can override them per-request.

- **Account-scoped:** Zero Trust (Access, Gateway, WARP devices and registrations, DLP, user risk), account members, the audit log, Account Lists, Intel and Cloudforce One, Email Security, Notifications, Security Center and CASB.
- **Zone-scoped:** DNS records, cache purge, rate limiting rules.
- **Either:** IP Access Rules and WAF custom rules accept `account_id` **or** `zone_id` — account scope applies across *all* the account's zones, zone scope to one zone. Pass exactly one; passing both is rejected as ambiguous, and with neither set the config defaults are used, **preferring the zone** (the narrower blast radius).
- **Selected with `scope`:** the Analytics SQL, Log Explorer and Logpush actions take `scope` (`account`, the default, or `zone`). An explicit id for the scope you did *not* select is refused, so a `zone_id` without `scope: zone` never silently runs account-wide.

## Actions

Every action that targets an entity requires an explicit selector (an `ip` / `asn` / `country`, a `rule_id`, an `email`, a `list_id` + `values`, a `registration_id`, a `service_token_id`, a `dns_record_id`, a `member_id`, …) — the extension refuses to run without one, preventing an accidental account-wide response. `purge_cache` additionally refuses unless exactly one purge mode is chosen.

Typed list actions return `{data: [...], pagination: {...}}`, where `pagination` carries Cloudflare's `result_info` verbatim — offset fields (`page`, `per_page`, `total_pages`, …) or a `cursor`. Page by incrementing `page` until `page == total_pages`, or by passing the `cursor` back. `per_page` is clamped to 100, except for the Email Security actions, which accept up to 1000 and refuse a larger value.

Most list actions take `extra_query` for filters the API offers that have no typed field. It sends one value per key (a list is comma-joined into that one value) and is applied last, replacing anything a typed field set for the same key.

Parameters that carry credentials (`destination_conf`, `ownership_challenge`, webhook `url` and `secret`) are secret-typed: each accepts a `hive://secret/<name>` reference whose secret holds the entire value. A reference inside a URL is not resolved.

### Generic

#### `api_call`

Generic passthrough to any Cloudflare v4 endpoint.

| Field | Type | Notes |
| --- | --- | --- |
| `method` | enum | `GET` (default), `POST`, `PUT`, `PATCH`, `DELETE`. |
| `path` | string | **Required.** Path relative to `https://api.cloudflare.com/client/v4` (e.g. `zones/{zone_id}/dns_records`, or `graphql` for the GraphQL Analytics API). Absolute URLs are refused. |
| `query` | object | Query-string parameters. A query in `path` is merged with it (explicit parameters win). |
| `headers` | object | Extra request headers. Only `Accept`, `Accept-Language`, `Content-Type`, `If-Match`, `If-None-Match`, `If-Modified-Since` and `X-Request-Id` can be set; auth and every other header is managed by the extension. |
| `body` | object | JSON body for `POST`/`PUT`/`PATCH`. |

Returns the whole response body verbatim — the `{success, errors, result, result_info}` envelope, or the raw shape for non-enveloped endpoints like GraphQL. Requests are pinned to the Cloudflare API origin; paths with `.`/`..` segments or fragments are refused.

`api_call` refuses every **Logpush** route (any path with a `logpush` routing segment, including Instant Logs under `logpush/edge`), because stored export destinations can carry credentials. Use the typed `list_logpush_jobs`, `create_logpush_job` and `delete_logpush_job` actions instead; Instant Logs is not available through the extension.

### Investigation (reads)

| Action | Parameters | What it does |
| --- | --- | --- |
| `verify_token` | `account_id` | Verify the configured API token (health check); returns the token status. Account-owned tokens (`cfat_…`) are rejected by the user endpoint, so when an account id is known the action falls back to the account token-verify endpoint. |
| `list_accounts` | `name`, `page`, `per_page`, `extra_query` | List accounts the credential can see — find an `account_id`. |
| `list_zones` | `name`, `account_id`, `status`, `page`, `per_page`, `extra_query` | List/search zones — find a `zone_id`. |
| `list_ip_access_rules` | `account_id`/`zone_id`, `target`, `value`, `mode`, `page`, `per_page`, `extra_query` | List IP Access Rules; use a returned rule id with `remove_ip_access_rule`. |
| `list_dns_records` | `zone_id`, `type`, `name`, `content`, `page`, `per_page`, `extra_query` | List a zone's DNS records; use a returned id with `edit_dns_record` / `delete_dns_record`. |
| `list_access_users` | `account_id`, `email`, `name`, `search`, `page`, `per_page`, `extra_query` | List Zero Trust Access users. |
| `get_access_user_activity` | `user_id`, `account_id`, `kind` | An Access user's `active_sessions`, `last_seen_identity`, or `failed_logins`. |
| `list_gateway_lists` | `account_id`, `page`, `per_page` | List Zero Trust Gateway lists — find a `list_id`. |
| `list_members` | `account_id`, `status`, `page`, `per_page` | List account members — use a returned membership id (`result[].id`, **not** `user.id`) with `remove_member`. |
| `get_audit_logs` | `account_id`, `since`, `before`, `action_type`, `actor_email`, `limit`, `cursor`, `direction`, the filters below, `exclude`, `extra_query` | Query the account audit log (v2, cursor-paginated). The v2 API requires a `since`+`before` window; if omitted it defaults to the last 7 days. Pass the same explicit window across pages for stable pagination. |
| `search_firewall_events` | `zone_id`, `since`, `until`, `client_ip`, `action`, `limit`, the filters below, `before`, `order`, `include_limits` | Search a zone's WAF/firewall events via the GraphQL Analytics API (`firewallEventsAdaptive`). Without `since`, only the last 24 hours are searched. `limit` defaults to 100 (maximum 1000). Counts are sampled; the window is plan-dependent (~31 days). |
| `get_waf_custom_ruleset` | `account_id`/`zone_id` | Fetch the `http_request_firewall_custom` phase ruleset — its id is the `ruleset_id` for `add_waf_custom_rule`. |
| `list_devices` | `account_id`, `search`, `last_seen_user_email`, `active_registrations`, `seen_after`, `seen_before`, `per_page`, `cursor`, `extra_query` | List physical WARP devices (cursor-paginated). |
| `list_device_registrations` | `account_id`, `status`, `user_id`, `device_id`, `seen_after`, `seen_before`, `search`, `per_page`, `cursor`, `extra_query` | List WARP device registrations (cursor-paginated); find ids for `delete_device_registration`. `status` defaults to `active`; revoked registrations are listed only with `status=revoked` or `status=all`. |
| `list_access_service_tokens` | `account_id`, `name`, `search`, `page`, `per_page`, `extra_query` | List Access service tokens with their `enabled`, `expires_at` and leak-report state (`leak_reported_at`, `leak_reporter`, `leak_report_url`). The secret is never returned. |

#### Audit log filters

`get_audit_logs` also takes these v2 filters, each a list of values sent as repeated query params: `action_result` (`success`, `failure`), `actor_context` (`api`, `api_key`, `api_token`, `dash`, `oauth`, `origin_ca_key`), `actor_type` (`account`, `cloudflare_admin`, `delegated_service`, `system`, `user`), `actor_id`, `actor_ip_address`, `actor_token_id`, `resource_type`, `resource_id`, `resource_product`, `resource_scope` (`accounts`, `user`, `zones`, `memberships`), `zone_id` (the audit log's own filter — the action stays account-scoped and this does **not** default from the config), `raw_cf_ray_id` and `product_category` (predefined categories; each expands to `resource_product` values that are unioned with `resource_product`, not AND-ed).

`exclude` drops matching logs: an object of field name → value or list of values, sent as `<field>.not=<value>`. The headline use drops the `view` actions Cloudflare records alongside create/update/delete:

```json
{"actor_type": ["user"], "exclude": {"action_type": ["view"], "raw_status_code": [404, 500]}}
```

#### Firewall event filters and paging

`search_firewall_events` also takes `rule_id`, `source`, `ray_name` (16 hex characters; a `CF-Ray` header value with its colo suffix is accepted), `client_request_host`, `client_request_path`, `client_request_path_like`, `http_method`, `user_agent_like`, `client_country`, `client_asn`, `actions` (any of; not with `action`), `client_ips` (any of; not with `client_ip`), `exclude_actions` and `exclude_sources`. All filters must match. In the `_like` patterns `%` matches any run of characters. Action and source values are sent as given — copy them from the `action` / `source` fields of returned events.

The GraphQL Analytics API has no cursor. `limit` is capped at 1000 and `datetime` has one-second precision, so page with the inclusive bounds: keep `since` fixed and, after each full page, set `until` to that page's oldest `datetime` and discard that page's events at that second (they come back on the next page). Stop when a page holds fewer than `limit` events. `order: asc` mirrors the recipe with `since`. `before` is an exclusive end time (`datetime_lt`) that replaces `until`. `include_limits: true` adds the zone's `maxPageSize`, `maxDuration`, `notOlderThan`, `enabled` and `availableFields` for the dataset under `data.viewer.zones[0].settings`.

### Edge / WAF containment

| Action | Parameters | What it does |
| --- | --- | --- |
| `block_ip` | `ip`, `account_id`/`zone_id`, `mode`, `notes` | Block a single IP (v4/v6) via an IP Access Rule. |
| `block_ip_range` | `range`, `account_id`/`zone_id`, `mode`, `notes` | Block a CIDR range (IPv4 /16 or /24; IPv6 /32, /48, /64). |
| `block_asn` | `asn`, `account_id`/`zone_id`, `mode`, `notes` | Block an ASN (bare AS number, no `AS` prefix). |
| `block_country` | `country`, `account_id`/`zone_id`, `mode`, `notes` | Block a country (ISO-3166-1 alpha-2). |
| `remove_ip_access_rule` | `rule_id`, `account_id`/`zone_id` | Delete an IP Access Rule (undo a block) at the scope it was created. |
| `add_waf_custom_rule` | `expression`, `account_id`/`zone_id`, `action`, `description`, `ruleset_id`, `dry_run` | Add a WAF custom rule (wirefilter `expression`, e.g. `(ip.src eq 198.51.100.4)`); resolves the custom-phase ruleset for you if `ruleset_id` is omitted. |

`mode` on the block actions defaults to `block`; override with `challenge`, `managed_challenge`, `js_challenge`, or `whitelist` (an allow-list entry). An account-scoped rule applies across *all* the account's zones.

`add_waf_custom_rule` and `add_rate_limit_rule` take `dry_run: true` to have Cloudflare validate the rule without saving it (the response is `{success: true}`). A zone with no custom ruleset yet gets one created by `add_waf_custom_rule` with the rule inside it (Cloudflare answers the entrypoint lookup with `404`/`10003`); a `dry_run` validates that too without saving anything. At account scope the entrypoint only deploys custom rulesets, so pass the custom ruleset's `ruleset_id` there.

### Rate limiting

| Action | Parameters | What it does |
| --- | --- | --- |
| `add_rate_limit_rule` | `expression`, `requests_per_period`, `period`, `zone_id`, `action`, `characteristics`, `mitigation_timeout`, `counting_expression`, `requests_to_origin`, `description`, `ruleset_id`, `dry_run` | Add a zone rate limiting rule that throttles or blocks clients exceeding `requests_per_period` matching requests within `period` seconds (e.g. credential stuffing on a login path). Creates the zone's `http_ratelimit` entrypoint if it has none. |
| `get_rate_limit_ruleset` | `zone_id` | Read the zone's `http_ratelimit` entrypoint and its rules — find a rule id. |

- `action` is `block` (default), `managed_challenge`, `js_challenge`, `challenge` or `log`.
- `characteristics` are the counter keys. `cf.colo.id` is always included; with no other key the counter keys on `ip.src`. `ip.src` works on every plan, Business and Enterprise add `cf.unique_visitor_id`, and any other key (a header, `ip.src.asnum`, …) needs Enterprise with Advanced Rate Limiting. `ip.src` and `cf.unique_visitor_id` cannot be combined.
- `period` must be one of 10, 15, 20, 30, 40, 45, 60, 90, 120, 180, 240, 300, 480, 600, 900, 1200, 1800, 2400, 3600, 65535 or 86400 seconds; `mitigation_timeout` is 0–86400 (0 throttles instead of blocking for a fixed time). Plan caps apply to both, to `counting_expression` / `requests_to_origin` (Business and Enterprise) and to the number of rules per zone (1 on Free, 2 on Pro, 5 on Business, 100 on Enterprise); the action validates the value sets locally and leaves plan limits to Cloudflare.
- To remove a rule, `api_call` a `DELETE zones/{zone_id}/rulesets/{ruleset_id}/rules/{rule_id}`.

### Account Lists (scalable blocks)

An IP Access Rule blocks one value per rule. An account List holds many values, and a single rule that references it as `$<name>` (e.g. `(ip.src in $ir_blocked_ips)`) covers all of them. A List blocks nothing on its own.

| Action | Parameters | What it does |
| --- | --- | --- |
| `list_account_lists` | `account_id`, `extra_query` | List the account's custom Lists — find a `list_id`; `num_referencing_filters` of 0 means no rule uses it yet. |
| `create_account_list` | `name`, `kind`, `account_id`, `description` | Create an empty `ip` / `asn` / `hostname` / `redirect` List. `name` (letters, digits, underscores, ≤ 50 characters) is the `$<name>` in expressions; name and kind cannot change later. |
| `list_account_list_items` | `list_id`, `account_id`, `search`, `per_page`, `cursor`, `extra_query` | List or search a List's items (cursor-paginated; `search` matches an IP prefix, a hostname substring or an exact ASN) — find item ids to remove. |
| `add_account_list_items` | `list_id`, exactly one of `ips` / `asns` / `hostnames`, `account_id`, `comment` | Add items to a List. Values are checked locally; the action first reads the List and refuses, without writing, when its kind does not match. Asynchronous. |
| `remove_account_list_items` | `list_id`, `item_ids`, `account_id` | Remove items by item id. Asynchronous. |
| `get_list_bulk_operation` | `operation_id`, `account_id` | Poll an asynchronous List write until `status` is `completed` or `failed`. |

Flow: `create_account_list` once, reference it once (e.g. `add_waf_custom_rule` with `expression=(ip.src in $ir_blocked_ips)`), then `add_account_list_items` from detections. CIDRs must be IPv4 `/8`–`/32` or IPv6 `/12`–`/128` and are sent masked to their network address; hostnames must be fully qualified, are sent lowercased, and may start with a single `*.` label. `redirect` items are not built — use `api_call`.

**List writes are asynchronous.** Add and remove answer `{operation_id}` before the change is live, and a new write is rejected while another is pending, so poll `get_list_bulk_operation` to `completed` before the next write. Plan limits: Free accounts get 1 List, Pro and Business 10, Enterprise 1,000; `asn` and `hostname` Lists are Enterprise-only.

### Zero Trust containment

| Action | Parameters | What it does |
| --- | --- | --- |
| `revoke_access_user` | `email`, `account_id`, `revoke_devices` (default `true`), `warp_session_reauth` | Revoke a Cloudflare Access user's sessions (by email); `revoke_devices` also drops device/WARP sessions. |
| `gateway_add_to_blocklist` | `list_id`, `values`, `account_id` | Append IOCs (domains, IPs, URLs, … per the list type) to a Zero Trust Gateway list. |
| `gateway_remove_from_blocklist` | `list_id`, `values`, `account_id` | Remove IOCs from a Gateway list (undo). |
| `delete_device_registration` | exactly one of `registration_id` / `registration_ids`, `account_id` | Delete one or more WARP device registrations (disconnects the device; not durable on its own). |
| `disable_access_service_token` | `service_token_id`, `account_id` | Disable an Access service token — stops both its current and previous client secret immediately. |
| `enable_access_service_token` | `service_token_id`, `account_id` | Re-enable a disabled token (refused for a leaked token until it is rotated). |
| `rotate_access_service_token` | `service_token_id`, `account_id`, `previous_client_secret_expires_at` | Issue a new client secret. **The response holds the only copy of it.** |
| `refresh_access_service_token` | `service_token_id`, `account_id` | Extend a token's `expires_at`. Issues no new secret, so it is not a containment action. |

`revoke_access_user` propagates in ~1 minute and does **not** disable the upstream IdP identity — pair it with an IdP-side disable or a deny Access policy (`create_access_deny_policy`) for a durable block. Wire a Gateway list into a Gateway block rule for it to enforce.

#### Device containment

A registration is one user's (or service token's) enrollment on one device, and a device can hold several. Find the device with `list_devices`, its registrations with `list_device_registrations` (`device_id`, `user_id`), then `delete_device_registration`. Deleting releases the registration's virtual IP and has no undo, but it is **not a durable block**: if the WARP client is still installed and the user or service token can re-authenticate, Cloudflare creates a new registration. For lasting containment also remove the user from your device enrollment policies or disable them in your IdP. The bulk delete returns no per-id result, so confirm with `list_device_registrations`. Cloudflare has deprecated the revoke/unrevoke endpoints; the extension does not call them.

#### Service token containment

Access service tokens are machine credentials (`CF-Access-Client-ID` / `CF-Access-Client-Secret`). Find the token with `list_access_service_tokens`, `disable_access_service_token` to stop it, then `rotate_access_service_token` to replace the secret and `enable_access_service_token` if it should work again (rotation does not re-enable). Store the new `client_secret` from the rotate response — no read returns it again. `previous_client_secret_expires_at` (RFC 3339) keeps the old secret valid for a grace window; omit it to expire the old secret immediately. Cloudflare disables a token reported as leaked and refuses to re-enable it (`409`) until rotated; the extension checks `leak_reported_at` first and refuses with a hint to rotate.

### Zero Trust Access policies, logs and user risk

| Action | Parameters | What it does |
| --- | --- | --- |
| `list_access_apps` | `account_id`, `name`, `domain`, `aud`, `search`, `exact`, `page`, `per_page`, `extra_query` | List Access applications — find an `app_id`. |
| `list_access_policies` | `app_id`, `account_id`, `page`, `per_page`, `extra_query` | List an app's policies with their `decision`, `precedence` and include/exclude/require rules. |
| `create_access_deny_policy` | `app_id`, `name`, `precedence`, at least one of `emails` / `email_domains` / `ips` / `group_ids` / `everyone`, `account_id` | Add a Block (deny) policy to one app. Selectors are OR-ed; `everyone` cannot be combined with the others because it takes the whole app offline. |
| `delete_access_policy` | `app_id`, `policy_id`, `account_id` | Delete an app-scoped policy (undo a deny policy). |
| `revoke_access_app_tokens` | `app_id`, `account_id` | Revoke every token issued for one app (ends all its sessions). |
| `list_access_requests` | `account_id`, `since`, `until`, `email`, `email_exact`, `limit`, `direction`, `page`, `per_page`, `extra_query` | Read the Access authentication log: `user_email`, `ip_address`, `app_domain`, `allowed`, `connection`, `ray_id`, `created_at`. `email` matches as a substring (`@example.com` selects a domain) unless `email_exact=true`. |
| `list_scim_updates` | `idp_id`, `account_id`, `since`, `until`, `status`, `resource_type`, `request_method`, `resource_user_email`, `resource_group_name`, `cf_resource_id`, `idp_resource_id`, `limit`, `direction`, `page`, `per_page`, `extra_query` | Read the SCIM update log for an identity provider — confirm a deprovisioning reached Cloudflare. |
| `get_user_risk` | `user_id`, `account_id`, `timestamp_between`, `order_by`, `direction`, `page`, `per_page`, `extra_query` | One user's Zero Trust `risk_level` and risk events. `timestamp_between` is `<start>:<end>` in Unix epoch seconds. |
| `reset_user_risk` | `user_id`, `account_id` | Reset one user's risk score after remediation. |
| `get_risk_summary` | `account_id`, `order_by`, `direction`, `page`, `per_page`, `extra_query` | List users with risk events, with their max risk level and event count — find a `user_id`. |
| `list_risk_behaviors` | `account_id` | List the risk behaviors that feed the score. |

To lock a compromised identity out of an application without waiting for an IdP change: `list_access_apps` → `list_access_policies` → `create_access_deny_policy`. `precedence` is required and lower is evaluated first; the first matching Block or Allow decides, and a deny that sorts after a matching Allow never fires (the action still reports success), so pick a value lower than every Allow and `non_identity` policy the app has. The deny policy blocks new sign-ins only — `revoke_access_user` ends that user's sessions on every app, `revoke_access_app_tokens` ends every session on that app. Reusable account-level policies are not wrapped; use `api_call`.

### Zero Trust Gateway rules and DLP profiles

Gateway rules are the DNS, HTTP and network policies Cloudflare applies to traffic from WARP clients and Gateway DNS locations.

| Action | Parameters | What it does |
| --- | --- | --- |
| `add_gateway_block_rule` | `domains` and/or `hosts`, `account_id`, `name`, `description`, `expires_in_seconds` or `expires_at`, `expiration_duration_minutes`, `precedence`, `block_page_enabled`, `block_reason` | One-off fleet-wide block of domains (with all subdomains) and/or exact hosts with a new, enabled DNS block rule, optionally expiring. |
| `list_gateway_rules` | `account_id`, `filter`, `search`, `order_by`, `direction`, `extra_query` | List Gateway DNS/HTTP/network rules — find a `rule_id`, check precedence. `filter` takes `field:value` pairs (`name`, `id`, `action`, `enabled`, `filters`, `expression`, …) that are AND-ed. |
| `get_gateway_rule` | `rule_id`, `account_id` | Read one rule with its expressions, precedence and expiration. |
| `create_gateway_rule` | `name`, `action`, `account_id`, `filters`, `traffic`, `identity`, `device_posture`, `enabled`, `precedence`, `description`, `rule_settings`, `schedule`, `expiration` | Create a rule from Cloudflare's rule fields (checked locally first). `enabled` defaults to **false** upstream, so pass `enabled: true`. A block rule with no `traffic`, `identity` or `device_posture` expression is refused. |
| `update_gateway_rule` | `rule_id`, `account_id`, any of the create fields | Change only the fields you set (PATCH for `name`, `description`, `precedence`, `enabled`; read-then-PUT for anything else). |
| `delete_gateway_rule` | `rule_id`, `account_id` | Delete a rule (the undo for a block). |
| `reset_gateway_rule_expiration` | `rule_id`, `account_id` | Switch an expired DNS rule back on for its stored duration. |
| `list_dlp_profiles` | `account_id`, `all`, `extra_query` | List DLP profiles (custom, predefined, integration) — what a Gateway HTTP rule's DLP condition detects. |
| `get_dlp_profile` | `profile_id`, `account_id` | Read one DLP profile and its detection entries. |

Every DNS rule counts against Cloudflare's limit of 500 DNS policies per account, and expired rules still count, so pick the pattern by how often blocks happen:

- **Recurring detections: one rule over a Gateway list** (recommended). Create a Gateway list of domains, create one rule with `create_gateway_rule` (`filters: [dns]`, `action: block`, `enabled: true`, `traffic: any(dns.domains[*] in $<list_id>)`), then append each indicator with `gateway_add_to_blocklist`. List items do not expire, and `gateway_add_to_blocklist` does not run the name checks below, so the detection must pass only real domains.
- **One-off emergency blocks: `add_gateway_block_rule`.** `domains` blocks each name and all of its subdomains (`dns.domains`); `hosts` blocks only the exact name (`dns.fqdn`). Each name is checked before any request: non-ASCII input is refused (pass internationalized names in punycode), names are lowercased and deduplicated, and public suffixes (`co.uk`, `github.io`, `workers.dev`, …), wildcards, IPs, URLs, ports and defanged forms are refused. `expires_in_seconds` (300 to 315360000) or `expires_at` sets an expiry, after which Cloudflare turns the rule off but keeps it listed; add `expiration_duration_minutes` so `reset_gateway_rule_expiration` can re-arm it. Without `precedence` the new rule sorts after every existing rule, so an earlier Allow for the same name still wins — run `list_gateway_rules` with `filter: ["filters:dns", "action:allow"]` and pass a lower unused precedence. Periodically list `search: "IR block"` and delete rules whose `expiration.expired` is `true`.

**DNS blocks are DNS only.** They stop name resolution through Gateway, not a connection made directly to an IP or with a cached answer. Where the Gateway HTTP proxy is on, pair the DNS rule with an HTTP block rule (`filters: [http]`, e.g. `traffic: any(http.request.domains[*] in $<list_id>)`).

### DNS / cache response

| Action | Parameters | What it does |
| --- | --- | --- |
| `edit_dns_record` | `dns_record_id`, `zone_id`, `content`, `name`, `type`, `ttl`, `proxied`, `comment` | Partially update a DNS record (only set fields change) — e.g. re-point a hijacked record to a sinkhole. |
| `delete_dns_record` | `dns_record_id`, `zone_id` | Delete a DNS record — e.g. remove an attacker-created record. |
| `purge_cache` | `zone_id`, `purge_everything`, `files`, `hosts`, `tags`, `prefixes` | Purge cache. Choose **exactly one** mode: `purge_everything=true`, or one of `files` / `hosts` / `tags` / `prefixes` (`hosts`/`tags`/`prefixes` are Enterprise-only). |

### Account containment

| Action | Parameters | What it does |
| --- | --- | --- |
| `remove_member` | `member_id`, `account_id` | Remove a member from the account. Use the membership id (`result[].id` from `list_members`, **not** `user.id`). To downgrade instead of remove, `api_call` a `PUT` with a read-only role. |

### Observability: Analytics SQL API

The [Analytics SQL API](https://developers.cloudflare.com/analytics/sql-api/) answers one SQL `SELECT` per request over Cloudflare's analytics and log datasets (`events.httpRequests`, Workers Analytics Engine as `events.analyticsEngine.<name>`, Log Explorer `logs.*`, …).

| Action | Parameters | What it does |
| --- | --- | --- |
| `sql_query` | `query`, `scope`, `account_id`/`zone_id`, `since`, `until`, `params` | Run one SQL `SELECT` over Cloudflare analytics/log datasets. |
| `list_sql_datasets` | `account_id`, `dataset_name`, `include_columns`, `include_attributes`, `include_wae`, `include_lex` | List the queryable datasets and, optionally, one dataset's columns. The catalogue differs per account and changes over time, so discover it instead of hard-coding names. |

- Tenancy comes from `scope` (`account`, the default, or `zone`) and the matching id; the SQL must **not** contain `accountTag`, `zoneTag` or any other tenancy predicate (Cloudflare answers `422` when tenancy is in both places).
- Every query needs a lower time bound: pass `since` (and optionally `until`, both inclusive RFC 3339 UTC) and leave `timestamp` out of the SQL, or omit both and bound time in the SQL. `params` binds named `$name` placeholders.
- Without a `FORMAT` clause the result is Cloudflare's `{data, rows, statistics}`; `FORMAT JSONEachRow`, `TabSeparated` or `TSV` returns `{content_type, text}` with the body as received.
- One statement (≤ 10 KiB), one dataset and one account per query; `ORDER BY` needs `LIMIT` except on Workers Analytics Engine. Over a limit the API returns `429`, `503` or `507`; both actions retry up to twice, honoring `Retry-After`. A persistent `507` means the query itself is too large.

```json
{"query": "SELECT edgeResponseStatus AS status, COUNT(*) AS requests FROM events.httpRequests WHERE edgeResponseStatus >= $min GROUP BY edgeResponseStatus ORDER BY requests DESC LIMIT 5",
 "since": "2026-09-15T00:00:00Z", "until": "2026-09-15T01:00:00Z", "params": {"min": 400}}
```

### Observability: Log Explorer and Logpush

All four actions take `scope` (`account`, the default, or `zone`) plus `account_id` / `zone_id`.

| Action | Parameters | What it does |
| --- | --- | --- |
| `query_logs` | `query`, `scope`, `account_id`/`zone_id` | Search logs stored in [Log Explorer](https://developers.cloudflare.com/observability/logs/log-explorer/) with SQL — e.g. look up a Ray ID. Put the time window and a `LIMIT` in the SQL. Returns `{data: [...rows]}`. |
| `list_logpush_jobs` | `scope`, `account_id`/`zone_id`, `extra_query` | List Logpush export jobs — find a job id, spot an unexpected export. |
| `create_logpush_job` | `destination_conf`, `scope`, `account_id`/`zone_id`, `dataset`, `name`, `enabled`, `filter`, `filter_attack_traffic`, `output_options`, `max_upload_bytes`, `max_upload_interval_seconds`, `max_upload_records`, `ownership_challenge` | Create a Logpush job, e.g. to stream a dataset into a LimaCharlie webhook adapter. |
| `delete_logpush_job` | `job_id`, `scope`, `account_id`/`zone_id` | Delete a Logpush job (stop an export). |

Zone datasets (`http_requests`, `firewall_events`, `dns_logs`, …) need `scope: zone`; account datasets (`access_requests`, `gateway_dns` / `gateway_http` / `gateway_network`, `audit_logs_v2`, …) use `scope: account`. Log Explorer must be enabled and the dataset configured; manage datasets with `api_call` on `{accounts|zones}/{id}/logs/explorer/datasets`.

To stream Cloudflare logs into LimaCharlie, create a [webhook adapter](../../../2-sensors-deployment/adapters/tutorials/webhook-adapter.md) and set `destination_conf` to its URL with the adapter secret as the URL-encoded `header_lc-secret` parameter:

```json
{
  "scope": "zone",
  "dataset": "http_requests",
  "destination_conf": "https://<hook-domain>/<oid>/<hook_name>?header_lc-secret=<secret>",
  "name": "example.com"
}
```

- Cloudflare validates an HTTP destination at creation by POSTing a gzipped test file; the endpoint must accept it or the create fails with `error validating destination`. HTTP destinations need no `ownership_challenge`.
- When `destination_conf` is an HTTPS URL on your LimaCharlie hooks domain, the extension first replays that validation request itself, for up to 15 seconds, until the adapter answers: a newly created webhook adapter takes a few seconds to become reachable, while Cloudflare validates synchronously. A create Cloudflare still rejects with `1002 error validating destination` is reported as retriable (the destination may just not be ready yet), with what the probe saw appended to the error.
- `destination_conf` is **stored by Cloudflare**. `list_logpush_jobs` and the `create_logpush_job` result return it masked, failing closed: every query value except a short allowlist of known non-secret keys (`region`, `format`, `ddsource`, `service`, `host`, `ddtags`, `sourcetype`, `channel`, `insecure-skip-verify`, `sse`, `endpoint`, `account-id`, `access-key-id`, `sts-assume-role-arn`, `tags`) is masked as `[redacted]`, as is a userinfo password. The scheme, host and path stay visible, so a token carried in the path (Sumo Logic) cannot be masked. Treat the output as sensitive.
- `list_logpush_jobs` returns `id` as a JSON number; pass it to `delete_logpush_job` as a decimal string.
- `enabled` defaults to `true` here (Cloudflare's own default is `false`). Pair the dataset with the scope: `dns_logs`, `nel_reports`, `page_shield_events`, `spectrum_events` and `zaraz_events` are zone-only; `access_requests`, `audit_logs_v2`, the `gateway_*` and other Zero Trust datasets are account-only; `http_requests`, `firewall_events`, `websocket_analytics` and `account_abuse_protection_events` exist at both scopes.
- Updating, enabling or disabling a job and Instant Logs are not available through the extension (`api_call` refuses Logpush routes). To change a job, delete and re-create it.

### Threat intelligence: Intel lookups

The [Intel APIs](https://developers.cloudflare.com/security-center/intel-apis/) enrich a detection with what Cloudflare knows about an IP, domain, ASN or URL. Every lookup returns Cloudflare's `result` as-is. Intel calls count against a monthly per-plan quota (100 on Free, Pro and Business, 2,500 on Enterprise, more with Cloudforce One), so prefer `lookup_domains` over many `lookup_domain` calls and enrich on detections, not on every event.

| Action | Parameters | What it does |
| --- | --- | --- |
| `lookup_ip` | `ip`, `account_id` | Cloudflare intel on one IPv4/IPv6 address: geolocation, ASN, threat categories. A CIDR is refused. |
| `lookup_domain` | `domain`, `account_id`, `skip_dns`, `skip_ranking` | Security details for one domain: categories, application, rank, risk types. |
| `lookup_domains` | `domains`, `account_id`, `include_ranking`, `skip_dns` | The same for several domains in one call. |
| `get_domain_history` | `domain`, `account_id` | A domain's current and past category assignments (a recent recategorization). |
| `lookup_asn` | `asn`, `account_id`, `include_subnets` | ASN overview, or `{overview, subnets}` with `include_subnets: true` (a second call; if it fails the overview still comes back with `subnets_error`). |
| `lookup_whois` | `domain`, `account_id` | A domain's WHOIS record (a very recent creation date). Cloudflare serves this endpoint only to **user-owned** API tokens or the Global API Key; an account-owned token gets `401 TokenValidationError; token type token != user`. |
| `lookup_url` | `url`, `account_id` | Categories and risk types for a full URL. |

A Ray-ID enrichment flow, e.g. in a playbook: `query_logs` (`SELECT ClientIP, ClientRequestHost FROM http_requests WHERE RayID = '…' LIMIT 1`, `scope: zone`) → `lookup_ip` → `lookup_asn` with `include_subnets: true` to choose between `block_ip`, `block_ip_range` and `block_asn`.

### Threat intelligence: custom indicator feeds

[Custom Indicator Feeds](https://developers.cloudflare.com/security-center/indicator-feeds/) carry a LimaCharlie IOC list into Cloudflare, where a shared feed is available as the **Indicator Feeds** selector in Gateway DNS policies. Publishing feeds requires the account to be configured as an indicator feed provider by the Cloudflare account team. Feed and upload ids are integers.

| Action | Parameters | What it does |
| --- | --- | --- |
| `list_indicator_feeds` | `account_id`, `extra_query` | List the custom indicator feeds the account owns or can access. |
| `get_indicator_feed` | `feed_id`, `account_id` | Read a feed's metadata and its latest upload status and counts. |
| `create_indicator_feed` | `name`, `account_id`, `description` | Create an empty feed. |
| `update_indicator_feed` | `feed_id`, `account_id`, `name`, `description`, `is_public`, `is_attributable`, `is_downloadable` | Change a feed's name, description or flags. |
| `upload_indicator_feed_snapshot` | `feed_id`, exactly one of `indicators` / `content`, `valid_until`, `account_id` | **Replace** a feed's indicators with a list of IPs, domains and http(s) URLs (built into a STIX 2.1 bundle) or with a complete STIX 2 document (`content`). |
| `get_indicator_feed_upload` | `feed_id`, `upload_id`, `account_id` | Poll a snapshot upload until `Unified` or `Error`. |
| `download_indicator_feed` | `feed_id`, `account_id` | Download a feed's contents (STIX bundles; a non-JSON answer comes back as `{content_type, text}`). |

- **A snapshot replaces the feed.** Every upload is the feed's full content; indicators missing from it are dropped. Keep the complete list (e.g. in a lookup or Hive record) and upload all of it each time.
- `indicators` takes IPv4/IPv6 addresses, domains and http(s) URLs. Anything else (a CIDR, a wildcard domain, a bare hostname, a non-http URL) is refused before the upload, naming the offending entry; Cloudflare aborts the whole upload on a single invalid indicator.
- The upload is synchronous on Cloudflare's side and the answer is not terminal: it carries `upload_id`, `status` (`Unifying` while the loader finishes) and `poll_url`. Poll `get_indicator_feed_upload` until `Unified` or `Error`, then read the counts with `get_indicator_feed`. A very large bundle can exceed the extension's 60-second request timeout while the feed may still be replaced; check `latest_upload_status` before uploading again.
- The feed `permissions/*` routes (granting subscriber accounts) are not wrapped; use `api_call` or the dashboard.

### Threat intelligence: Cloudforce One

These actions call Cloudforce One, Cloudflare's threat intelligence service. They need the **Cloudforce One entitlement** on the account and an **API token** (a Global API Key config is refused before calling Cloudflare).

**Threat Events** are intelligence records tying an indicator to a category, attacker, target and TLP, grouped in datasets.

| Action | Parameters | What it does |
| --- | --- | --- |
| `search_threat_events` | `account_id`, `search`, `search_branches`, `dataset_ids`, `order_by`, `order`, `format`, `page`, `page_size`, `cursor`, `force_refresh`, `cache`, `extra_query` | Search threat events by indicator, category, attacker, TLP, … (JSON, STIX2 or TAXII). |
| `get_threat_event` | `dataset_id`, `event_id`, `account_id` | Read one event by dataset and event UUID (both from a search result). |
| `create_threat_event` | `date`, `category`, `event`, `tlp`, `dataset_id`, `account_id`, `indicator`, `indicator_type`, `indicators`, `attacker`, `attacker_country`, `target_country`, `target_industry`, `tags`, `insight`, `raw_data`, `raw_source`, `raw_tlp`, `source_article_id`, `source_article_title` | Record a LimaCharlie finding as a threat event in a dataset. Always set `dataset_id`: Cloudflare has deprecated writing to the default dataset. |
| `create_threat_events_bulk` | `dataset_id`, `events`, `account_id`, `include_created_events` | Record several events in one dataset in one call. Cloudflare answers `202` with counts; check `errorCount` and `errors`, since a partial failure is still a success. |
| `list_threat_event_datasets` | `account_id`, `include_deleted`, `extra_query` | List the account's datasets — find a `dataset_id`. |
| `list_threat_event_categories` | `account_id`, `dataset_ids`, `extra_query` | List the event categories used in datasets. |
| `list_threat_event_indicator_types` | `account_id`, `dataset_ids`, `extra_query` | List the indicator types used in datasets. |

Check an indicator from a detection:

```json
{"search": [{"field": "indicator", "op": "equals", "value": "198.51.100.7"}],
 "dataset_ids": ["all"], "order_by": "date", "order": "desc", "page_size": 50}
```

`search` is at most 10 `{field, op, value}` conditions ANDed together; `search_branches` adds up to 8 OR-ed branches. `dataset_ids` takes dataset UUIDs or one scope value alone (`all`, `*`, `operational`, `analytics`). Page with `page` / `page_size` or with `cursor` from `pagination.cursor` (the filters ride in the cursor). `create_threat_event` takes snake_case fields and ignores unknown keys (check spellings); `create_threat_events_bulk` fails the request on an unknown key.

**Threat Signals** reads Cloudflare's curated and custom threat reporting.

| Action | Parameters | What it does |
| --- | --- | --- |
| `list_threat_signal_indicators` | `account_id`, `feed_id`, `article_id`, `search`, `sort`, `include_total`, `per_page`, `cursor`, `extra_query` | List IOCs extracted from Threat Signals articles, each with the Threat Events `dataset_id` to pivot into. |
| `list_threat_signal_articles` | `account_id`, `search`, `feed_ids`, `article_ids`, `tag_ids`, `tag_category_ids`, `tag_applied_by`, `feed_category`, `feed_category_ids`, `source_type`, `read`, `published_after`, `published_before`, `fetched_after`, `fetched_before`, `pir_id`, `min_relevance`, `severity`, `sort`, `include_total`, `per_page`, `cursor`, `extra_query` | List articles with feed, tag, date and relevance filters. |
| `get_threat_signal_article` | `article_id`, `account_id`, `include_content` | Read one article; `include_content: true` also returns the stored body as `{content_type, text}`. |
| `search_threat_signals` | `query`, `account_id`, `max_results`, `feed_ids`, `extra_query` | Keyword and semantic search over articles. |

Both lists are cursor-paginated (`pagination.cursor` for indicators, `next_cursor` for articles); Cloudflare rejects a cursor combined with filters, page size, sort or `include_total`, and so do the actions.

### Email Security

These actions call Cloudflare Email Security's investigate API. They need Email Security on the account; move needs an active Microsoft 365 or Google Workspace integration with moves authorized.

| Action | Parameters | What it does |
| --- | --- | --- |
| `search_email_messages` | `account_id`, `query`, `sender`, `recipient`, `domain`, `subject`, `message_id`, `alert_id`, `smtp_helo_ip`, `final_disposition`, `delivery_status`, `message_action`, `detections_only`, `start`, `end`, `metric`, `per_page`, `cursor`, `extra_query` | Search scanned mail (cursor-paged). `detections_only` defaults to **true** upstream — set it to `false` to find delivered copies Email Security did not flag. `start` defaults to 30 days ago. |
| `get_email_message` | `investigate_id`, `account_id`, `submission` | Read one message's details. |
| `get_email_message_detections` | `investigate_id`, `account_id` | Why Email Security flagged a message: findings, SPF/DKIM/DMARC, links, attachments. |
| `get_email_message_action_log` | `investigate_id`, `account_id`, `page`, `per_page`, `extra_query` | Post-delivery actions taken on a message (confirm a move or release). |
| `get_email_message_trace` | `investigate_id`, `account_id` | A message's delivery and move trace. |
| `move_email_message` | `investigate_id`, `destination`, `account_id` | **Move** one delivered message in every recipient's mailbox. |
| `move_email_messages` | `ids`, `destination`, `account_id` | **Move** up to 1000 delivered messages, listed by id, in one call. |
| `release_email_messages` | `ids`, `account_id` | **Deliver** quarantined messages, listed by id, to their recipients. No undo. |
| `list_email_bulk_jobs` | `account_id`, `action_type`, `status`, `page`, `per_page`, `extra_query` | List bulk move/release jobs started from the dashboard or API. |
| `get_email_bulk_job` | `job_id`, `account_id` | Poll one bulk job's status and counters. |
| `cancel_email_bulk_job` | `job_id`, `account_id` | Stop a bulk job's pending messages (already-processed messages stay where they are). |

Triage: find every copy of a phish by sender, confirm why it was flagged, then pull it from mailboxes.

```json
{"action": "search_email_messages", "sender": "attacker@evil.example.com", "detections_only": false, "start": "2026-12-01T00:00:00Z", "per_page": 100}
{"action": "get_email_message_detections", "investigate_id": "<data[0].id>"}
{"action": "move_email_messages", "ids": ["<data[0].id>", "<data[1].id>"], "destination": "RecoverableItemsDeletions"}
{"action": "get_email_message_action_log", "investigate_id": "<data[0].id>"}
```

- Each result's `id` is the `investigate_id` for the per-message reads and `move_email_message`, and the value for `ids` in `move_email_messages` and `release_email_messages`.
- `destination` is `Inbox` (the undo), `JunkEmail`, `DeletedItems` (trash), `RecoverableItemsDeletions` (soft delete the user can still recover; Microsoft 365 only) or `RecoverableItemsPurges` (hard delete, recoverable only by an admin). Quarantine is not a move destination. Move returns one entry per recipient; check each `success`.
- If Cloudflare is still running a search (HTTP `202`) the action returns an error naming the path from Cloudflare's `Location` header; poll it with `api_call` until it returns `200`.
- The actions use only the replacements for the investigate fields Cloudflare deprecated in late 2026 (cursor paging, `scanned_at`, the detections and action-log reads, `ids`). `reclassify`, `expected_disposition`, message `preview` and `raw` are not exposed.

### Alerting and security posture: Notifications

[Cloudflare Notifications](https://developers.cloudflare.com/notifications/) push alerts such as DDoS attacks (`dos_attack_l7`), bot traffic, new malicious scripts, expiring or leaked Access service tokens and new Security Insights to webhooks, email or PagerDuty. Pointed at a LimaCharlie webhook adapter, every alert becomes an event that D&R rules can act on.

| Action | Parameters | What it does |
| --- | --- | --- |
| `list_available_alerts` | `account_id`, `extra_query` | List the alert types the account can use, with each type's filters. |
| `list_alert_policies` | `account_id`, `extra_query` | List Notification policies (what alerts, and where each goes). |
| `get_alert_policy` | `policy_id`, `account_id` | Read one policy. |
| `create_alert_policy` | `name`, `alert_type`, `account_id`, `webhook_ids`, `mechanisms`, `filters`, `enabled`, `description`, `alert_interval` | Send one alert type to webhook (`webhook_ids`), email or PagerDuty destinations. `alert_type` is checked against Cloudflare's spec; `enabled` defaults to `true`. |
| `update_alert_policy` | `policy_id`, `account_id`, any of the create fields | Change a policy (read, merge, PUT): enable/disable, re-route, re-filter. `mechanisms` and `filters` replace the current object wholesale; `webhook_ids` replaces only `mechanisms.webhooks`. |
| `delete_alert_policy` | `policy_id`, `account_id` | Delete a policy. |
| `list_webhook_destinations` | `account_id`, `extra_query` | List webhook destinations and their delivery status (`last_success` / `last_failure`); `url` is masked. |
| `get_webhook_destination` | `webhook_id`, `account_id` | Read one webhook destination (`url` masked). |
| `create_webhook_destination` | `name`, `url`, `account_id`, `secret` | Add a webhook destination, e.g. a LimaCharlie webhook adapter (`url` / `secret` are secret-typed). |
| `delete_webhook_destination` | `webhook_id`, `account_id` | Delete a webhook destination. |
| `get_alert_history` | `account_id`, `since`, `before`, `page`, `per_page`, `extra_query` | List the notifications Cloudflare sent (30 days of history, 90 on Enterprise). |

End to end: create a [webhook adapter](../../../2-sensors-deployment/adapters/tutorials/webhook-adapter.md) and take its URL (`https://<hooks-domain>/<oid>/<hook_name>/<secret>` — a Notifications destination is only a name, a URL and an optional secret, so the adapter secret goes in the path), store that whole URL as a LimaCharlie secret, then:

```json
{"action": "create_webhook_destination", "name": "LimaCharlie", "url": "hive://secret/cf-notifications-hook"}
{"action": "create_alert_policy", "name": "L7 DDoS to LimaCharlie", "alert_type": "dos_attack_l7", "webhook_ids": ["<destination id>"], "filters": {"zones": ["<zone id>"]}}
```

Each notification is a JSON POST with `name`, `text`, `data`, `ts`, `account_id`, `policy_id`, `policy_name`, `alert_type`, `alert_correlation_id` and `alert_event` ([payload schema](https://developers.cloudflare.com/notifications/reference/webhook-payload-schema/)); match on `alert_type` in D&R rules. Check delivery with `list_webhook_destinations` and `get_alert_history`.

- Neither `url` nor `secret` is echoed: list, get and create results show `url` as scheme and host only, and errors have the URL, its parts and the secret masked. `api_call` is not filtered — a raw `GET alerting/v3/destinations/webhooks` returns the stored URL.
- Cloudflare sends the optional `secret` in a `cf-webhook-auth` header; the LimaCharlie adapter does not check it. Generic webhooks are dispatched only to a publicly resolvable address on port 80 or 443.
- Not wrapped (use `api_call`): updating a webhook destination, PagerDuty connections, eligible destinations, email unsubscribe, policy test and silences.

### Alerting and security posture: Security Center insights

[Security Insights](https://developers.cloudflare.com/security/security-insights/) scans the account and its zones (every 7 days on Free, every 3 days on Pro and Business, daily on Enterprise) and raises insights such as dangling DNS records, Always Use HTTPS off, exposed infrastructure and weak authentication.

| Action | Parameters | What it does |
| --- | --- | --- |
| `list_security_insights` | `account_id`, `dismissed`, `issue_class`, `issue_type`, `product`, `severity`, `subject`, `source`, `exclude_issue_class`, `exclude_issue_type`, `exclude_product`, `exclude_severity`, `exclude_subject`, `page`, `per_page`, `extra_query` | List insights (misconfigurations, exposures) with filters; each carries `resolve_text` and `resolve_link`. |
| `summarize_security_insights` | `account_id`, `dimension`, the same filters, `extra_query` | Count insights by `class`, `severity` or `type`. |
| `get_security_insight_context` | `issue_id`, `account_id` | Read an insight's full context payload (for insights with `has_extended_context`). |
| `dismiss_security_insight` | `issue_id`, `account_id`, `dismiss` | Archive an insight, or restore it with `dismiss: false`. Archiving changes no configuration. |

Triage: `summarize_security_insights` with `{"dimension": "severity", "dismissed": false}`, then `list_security_insights` with `{"severity": ["critical"], "dismissed": false}`, fix or dismiss. Severity filters are lowercase (`low`, `moderate`, `critical`) although insights report `Low` / `Moderate` / `Critical`. To be told about new insights, route `security_insights_alert` to LimaCharlie with `create_alert_policy`.

### Alerting and security posture: CASB findings

[CASB](https://developers.cloudflare.com/cloudflare-one/applications/casb/) scans the SaaS and cloud integrations connected to Zero Trust and reports posture findings; each finding is one finding type in one integration, and its instances are the affected assets.

| Action | Parameters | What it does |
| --- | --- | --- |
| `list_casb_findings` | `account_id`, `ignored`, `severity`, `vendor`, `integration_id`, `product`, `type`, `observation`, `finding_type_ids`, `search`, `min_affliction_date`, `max_affliction_date`, `order`, `direction`, `page`, `per_page`, `cursor`, `extra_query` | List CASB posture findings across connected SaaS / cloud integrations. |
| `get_casb_finding` | `finding_id`, `account_id` | Read one finding. |
| `list_casb_finding_instances` | `finding_id`, `account_id`, `archived`, `remediation_statuses`, `finding_instance_ids`, `asset_ids`, `search`, `min_affliction_date`, `max_affliction_date`, `order`, `direction`, `page`, `per_page`, `cursor`, `extra_query` | List a finding's instances (the affected files, users or resources). |
| `ignore_casb_finding` | `finding_ids`, `account_id` | Move findings from Active to Ignored (1–500 per call). Nothing in the tenant changes; CASB keeps scanning. |
| `unignore_casb_finding` | `finding_ids`, `account_id` | Return ignored findings to Active. |

Triage: `list_casb_findings` with `{"ignored": false, "severity": "Critical"}`, `list_casb_finding_instances` for the affected assets, then remediate in the tenant or accept the risk with `ignore_casb_finding`. To stream findings continuously, export the `casb_findings` dataset with `create_logpush_job`. Cloudflare documents that viewing a finding instance's details needs an Enterprise plan.

## Detection & Response

Example response action that blocks the source IP named in a detection at the Cloudflare edge:

```yaml
- action: extension request
  extension action: block_ip
  extension name: ext-cloudflare
  extension request:
    ip: '{{ .event.SOURCE_IP }}'
    zone_id: '{{ "<your-zone-id>" }}'
    notes: '{{ "Blocked by LimaCharlie D&R rule" }}'
```

Add the domain a DNS detection fired on to a Gateway list that a block rule references, with suppression so a detection that fires repeatedly does not append the same domain again:

```yaml
- action: extension request
  extension name: ext-cloudflare
  extension action: gateway_add_to_blocklist
  extension request:
    list_id: '{{ "<list_id>" }}'
    values:
      - '{{ .event.DOMAIN_NAME }}'
  suppression:
    max_count: 1
    period: 24h
    is_global: true
    keys:
      - 'cf-gateway-list'
      - '{{ .event.DOMAIN_NAME }}'
```

> **Wrap literal strings in `{{ "..." }}`.**
> Values under `extension request` are evaluated as templates. A bare string without `{{ }}` is interpreted as a [gjson](https://github.com/tidwall/gjson) path against the event and, if it doesn't resolve, the key is silently dropped from the payload.

`extension request` actions are fire-and-forget — the rule engine does not surface the response back into the rule's evaluation context. Workflows that chain (look up the zone, block the IP, then confirm; enrich a Ray ID, then choose a block; search a phish, then move it) belong in a [Playbook](../limacharlie/playbook.md) or an AI agent, which can hold ids between calls.

## Notes

- **`success: false` is an error.** Cloudflare frequently answers `200` with `success: false` on a logical error; the extension treats that as a failure and surfaces the Cloudflare error code/message, so a typed action never reports a no-op as success.
- **IP Access Rule scope matters.** An account-scoped rule applies across *all* the account's zones; a zone-scoped rule to one zone. `remove_ip_access_rule` must delete at the same scope the rule was created.
- **`revoke_access_user` is not a durable block.** It kills current sessions but does not disable the IdP identity; pair with an IdP disable or a deny policy. Likewise `delete_device_registration` disconnects a device but a client that can still authenticate re-enrolls.
- **Purge is explicit.** `purge_cache` requires exactly one mode; `purge_everything` must be set to `true` deliberately. `tags`/`hosts`/`prefixes` are Enterprise-only.
- **User API tokens can't be revoked cross-member.** Cloudflare's token-revocation endpoint is user-scoped; to contain another member, `remove_member` (or downgrade them via `api_call`). Access **service** tokens are different: `disable_access_service_token` and `rotate_access_service_token` act on any token in the account.
- **Firewall-event counts are estimates.** `search_firewall_events` uses the adaptive (sampled) dataset; the retention/query window is plan-dependent (~31 days).
- **Audit log needs a time window.** The v2 audit log requires both `since` and `before`; the extension defaults them to the last 7 days when omitted.
- **`verify_token` is API-token only.** It is not meaningful under legacy Global API Key auth. Account-owned tokens are verified through the account endpoint when an account id is known.
- **Some endpoints are API-token only.** WARP device, Cloudforce One and CASB actions refuse to run under a Global API Key config; `lookup_whois` needs a user-owned token or the Global API Key.
- **Some output is sensitive.** Logpush `destination_conf` and Notification webhook URLs can carry credentials. The typed actions mask them; `api_call` does not.
- **Deterministic Cloudflare `4xx` errors are not retried.** Any Cloudflare `4xx` other than `408`/`429` (a zone that does not exist, a product that is not enabled on the account, a ruleset that has not been created) is reported to LimaCharlie as non-retriable: the request is answered once and not re-sent. Auth errors, rate limits, `5xx`, transport failures and a Logpush destination that failed Cloudflare's validation (`1002`) stay retriable.
- **A zone or account id the credential cannot see is reported as such.** Cloudflare answers an unknown id, or one outside the token's resource scope, with `403` and its authentication error code `10000`, the same envelope as a bad credential. The extension then verifies the credential once (`/user/tokens/verify`, the account verify endpoint for an account-owned token, or `/user` for a Global API Key); if it verifies, the error is reported once, non-retriable, with the real cause appended (a wrong id, or a token not scoped to that resource).
- **Secret rotation recovers automatically.** A `401` (or a `403`/`400` carrying Cloudflare's credential error codes `10000`, `6003` or `9106`) evicts the cached client and re-reads the secret from Secrets Manager on the next call; a `403` permission gap is *not* treated as an auth failure. Error messages are formatted `cloudflare api error <status> on <method> <path>: <code> <message>` (`cloudflare auth error …` for auth failures), with query strings redacted.
- Unsubscribing from the extension preserves its saved configuration; re-subscribing restores it without reconfiguration.
