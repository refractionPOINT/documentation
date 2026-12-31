# API Reference

All Cloud Security routes live under
`https://api.limacharlie.io/v1/cloudsec/{oid}/…` and appear in the public
OpenAPI spec at [`/openapi`](https://api.limacharlie.io/openapi).
Authentication is the standard `Authorization: Bearer <JWT>` header.

!!! info "Permissions & enable gate"
    Reads — and the read-only preview `POST`s (`query`, `simulate/resources`,
    `simulate/findings`, `policy/suggest`) — require `cloudsec.get`; every
    other ordinary write requires `cloudsec.set`. Code Security remediation and
    AutoFix require `cloudsec.respond`; see [their route permissions](code-security/reference.md#api-routes).
    Every route requires the organization to be subscribed to
    `ext-cloud-security`. For a `403`, check both the subscription and the
    permission named in the error. The `oid` is always taken from the
    authorized path. Provider *records* are not `/cloudsec` routes: their
    CRUD goes through Hive (`cloudsec_provider` hive, gated by
    `cloudsec_provider.get/set/del`).

Shared behaviors:

- **Repeatable filters** (`severity`, `finding_class`, `status`, `account`, and
  the identity / Data Security / CAASM selectors listed per route below) are
  passed as repeated query keys: `?severity=CRITICAL&severity=HIGH`. OR within a
  key, AND across keys. A read filter takes at most 100 values per key and
  quietly drops the rest (except `rule_id`, which is rejected over its cap; see
  [Filtering by rule](#filtering-by-rule)); a *write* body over its own cap is rejected outright
  rather than truncated, so a partial write is never silently reported as a
  whole one. The `sid` and `urn` keys on the `/resolve/*` routes are not filters
  but bulk lookup keys, with their own 500-per-request cap.
- **Boolean selectors are tri-state**: an absent parameter means "not
  filtered", which is *not* the same as passing `false`. Omit it for no
  constraint; pass `false` to pin the negative case.
- **Keyset pagination**: pages carry `next_cursor`; pass it back as
  `?cursor=`. `limit` is clamped to 1000.
- **CSV export**: exactly four routes accept `?format=csv` to stream the
  full filtered set as a CSV attachment — `findings`, `inventory`, and
  `compliance` (`GET`), and `query` (`POST`). The stream is a server-side
  keyset walk, capped at 100,000 rows, with an in-band `#`-comment truncation
  notice when the cap is hit.

## Reads

| Route | Returns |
|---|---|
| `GET /findings` | `{findings, next_cursor}` — the risk-ranked worklist. Filters: `severity[]`, `finding_class[]`, `status[]`, `account[]`, `owner[]`, `sla[]`, `repo[]` (Code Security repositories, `<owner>/<name>`), `rule_id[]` (exact detector rule ids, [below](#filtering-by-rule)), `source` (`hosted` \| `ingest` \| `other` \| `none` \| `both`, the producer of a code finding), `resource_type[]`, `image_urn[]`, `cause`, `fix_state[]` (`fix_available` \| `no_fix` \| `unknown`), `exploit_band[]` (`kev_overdue` \| `kev_due` \| `exploit_likely` \| `exploit_probable` \| `elevated` \| `baseline` \| `none`), `grain[]` (`package` \| `cve` \| `other`; without it, the list leaves out the per-CVE findings that a package finding already covers, so pass `grain=cve` to get every per-CVE finding), `reachable`, `kev`, `q`, `sort`, `order`, `cursor`, `limit`. `sort` is `lc_risk` (default), `severity`, `first_seen`, or `due_at`; `due_at` is the one key that defaults to **ascending** and sorts findings with no due date last. |
| `GET /findings/facets` | `{facets}` — cross-filtered facet counts under the same selectors (including `rule_id`), including an `sla` dimension counting each state. |
| `GET /findings/rule-counts` | `{rules, framework, controls}` — how many findings each rule holds, per status, in one call. See [Counting findings per rule](#counting-findings-per-rule). |
| `GET /findings/classes` | `{classes}` — the canonical `finding_class` enum, for building selectors. |
| `GET /findings/causes` | `{causes, distinct}` — findings grouped by their **cause**, the mutable object (a firewall rule, a role binding) whose single edit resolves all of them. Takes the full findings selectors (including `rule_id`), plus `cause` for the exact count of one cause and `limit` (default 20, max 200) for the top causes; `distinct` is the total number of causes matching the filter. |
| `GET /findings/{finding_id}` | `{finding}` — one finding in full. |
| `GET /attack-paths` | `{paths}` — marquee toxic-combination paths. Filters: `severity[]`, `account[]`, `status[]`, `q`. |
| `GET /chokepoints` | `{chokepoints, total_paths}` — shared attack-path hops ranked by paths broken, including the principal-exposure metrics. |
| `GET /ciem/public-access` | `{access, identity_kpis, principals}` — public/external access to sensitive resources, the identity-posture headline counts, and the risk-ranked per-principal effective-access rollup (top 500). The two extra blocks are best-effort: a read failure omits the key rather than failing the call. |
| `GET /ciem/facets` | `{facets}` — identity facet counts. |
| `GET /ciem/identities` | `{principals, next_cursor}` — the same per-principal effective-access rows `public-access` carries, but server-filtered and keyset-paginated instead of a top-N. Takes the same selectors as `/ciem/facets`, so the rail's counts always describe the population in the list. Ranked by risk score by default, so a walk that spans a projector rebuild can move a row across the cursor — use it for browsing, and `/inventory` with `type=Identity` and the default `urn` sort for an exact export. |
| `GET /ciem/identity?urn=` | `{identity}` for one principal URN, or `{"identity": null}` when the URN is unknown. `identity` is one rollup row, the same shape a `/ciem/identities` row carries, for any identity and not only the ranked top-N. It holds counts (`grant_count`, `privileged_count`, `resource_count`, `sensitive_target_count`, defined [below](#identity-rollup-counts)) and posture facets such as `risk_score` and `can_escalate`. It does **not** list the grants themselves. To list them, see [Listing an identity's grants](#listing-an-identitys-grants). |
| `GET /code/repos`, `/code/status`, `/code/capabilities`, `/code/fixes`, `/code/sbom?repo=`, `/code/images`, `/code/image-repos` | Code Security reads: repositories, run status, GitHub capabilities, the dependency fix queue, SBOM links and container images. See [Code Security API routes](code-security/reference.md#api-routes). |
| `GET /code/protection` | `{product, enabled, current_protected_count}` — whether Code Security is enabled for the organization, and how many repositories it protects now. |
| `GET /azure/scope-hierarchy` | `{edges, traversable}` — which Azure scope contains which (tenant, management group, subscription, resource group, resource), as `parent_urn` and `child_urn` pairs. `traversable` is always `false`: containment explains inherited access and is not a path in graph queries. |
| `GET /inventory` | `{resources, next_cursor}`. Filters: `type`, `provider`, `account`, `region`, `q`, `account_empty` (`true` selects only resources with no cloud account; `account_unscoped` is its deprecated alias; leave out every account selector to walk the whole estate), `sort` (`urn`, the default and the safe order for a full walk or export; `risk` with `type=Identity`; `last_seen` with `type=ThirdPartyAsset`), paging. With `type=Identity`, `provider`/`source`, `account`, and `region` become repeatable and the identity cross-filter applies: `kind`, `criticality`, `risk_band`, `mfa` (`on`/`off`/`unknown`), and the tri-state `admin`, `external`, `public`, `disabled`, `crown_jewel`, `can_escalate`, `dormant_90d`, `with_sensitive`. Pages served from the materialized view also carry `served_from` and `data_as_of` (the snapshot's build time) so a client can render "as of" instead of implying live. Relationship types such as `HasPermission`, `IsMemberOf` and `CanAssume` are also valid `type` values. `source_urn` matches a relationship row's source exactly: with `type=HasPermission`, only the grants that identity holds. It requires `type` to be `HasPermission`, `IsMemberOf` or `HasAppAccess`; anything else returns HTTP 400 with an `error` starting `invalid_selector:`. See [Listing an identity's grants](#listing-an-identitys-grants). |
| `GET /inventory/facets` | Inventory facet counts by type/account/region. |
| `GET /data-security/facets` | `{facets}` — DSPM data-store rollup. `exposure_unknown` counts the stores not known to be public or private; they are in neither `exposure` bucket. |
| `GET /data-security/stores` | `{stores, next_cursor}` — the filtered, paginated data-store list, under the same selectors as `data-security/facets`: `provider`, `account`, `region`, `store_kind`, `tier`, the tri-state `sensitivity`, and `exposure` (`public`, `private` or `unknown`, repeatable; `true` and `false` still work for the first two). Each row's `exposure` is one of the same three values. Served from the materialized graph, so the list stays exact at any estate size. |
| `GET /resource?urn=` | `{resource}` — the canonical record for any URN (null when unknown). |
| `GET /graph/neighbors?urn=` | `{graph: {nodes, edges}}` — 1-hop expansion; `limit` default 200, cap 500; `truncated` flag. |
| `GET /topology` | `{scopes, edges, available, generated_at}` — the server-side estate aggregate behind the Topology diagram (scope nodes + the edges between them), with the unix time the aggregate was built. `available` is `false` only when the aggregate has not been materialized for this organization yet (the client should fall back to its own walk); a genuinely empty estate answers `available: true` with empty `scopes` and `edges`. |
| `GET /policy/vocabulary` | The classification-policy vocabulary, as a flat object: `surfaces` (the per-surface matcher-capability table), `resource_types` (`data_stores`, `compute`, `identities`), `content_classes`, `providers`, `tiers`, `suggested_classes`, and `in_use` — the org's in-use value histograms. |
| `GET /providers/manifest?type=` | `{manifest}` — the per-provider coverage manifest ("what you get"): the resource kinds, edges, and checks a given `provider_type` produces. Omit `type` to get `{manifests}`, the manifest for every supported provider. |
| `GET /queries` | `{queries}` — the named query pack (name, title, description, query). |
| `POST /query` | `{rows}` — run a graph query. Body: exactly one of `named` / `text` / `query` (DSL object), optional `project`. With `project: "graph"` the response also carries `graph: {nodes, edges}`, the subgraph induced over the matched URNs — or `truncated: true` in its place when the result spans more than 500 nodes (the rows are complete either way; only the drawing is capped). A shortest-path query answers `{paths: [{anchor, target, hops, path}]}` instead of `rows`, and its `project: "graph"` draws the whole kill chain, adding `graph_partial` when only some paths are drawn and `graph_unavailable` when none can be. |
| `GET /compliance` | `{report}` — per-control assessment. Params: `framework` (default `cis-gcp`) or `assignment` (overrides `framework`). |
| `GET /compliance/frameworks` | `{frameworks}` — id, name, version, control counts. |
| `GET /compliance/assignments` | `{assignments}` — scoped assignments with per-assignment scores. |
| `GET /compliance/runs` | `{runs}` — saved assessment runs, newest first. Params: `framework` (default `cis-gcp`), `assignment`, `limit` (default 50; a value over 200 is ignored). The framework is not taken from the assignment, so send both. With `run_id`: `{run, controls}`, one run with its control results. To create a run, send `POST /compliance/v2` with `framework` or `assignment`, and an optional `run_id` that makes a retry safe (requires `cloudsec.set`). |
| `GET /compliance/export?run_id=` | `{format, filename, content}` — one saved run as a file. `format` is `json` (default), `csv` or `pdf`, and `content` is base64. |
| `GET /compliance/events` | `{events}` — changes in control results between saved runs. Params: `assignment`, `days` (default 90), `limit` (default 200; a value over 1000 is ignored). |
| `GET /compliance/attestations` | `{attestations}`: every attestation revision. Params: `framework` (default `cis-gcp`), `assignment`. Write a revision with `POST` on the same route (requires `cloudsec.set`). Attestations count in saved runs, not in `GET /compliance`. See [Attest a manual control](compliance.md#attest-a-manual-control) for the body. |
| `GET /overview` | Composed risk overview in one round-trip: `score`, `severity_counts`, `open_count`, `reachable_open`, `reachable_criticals`, `top_paths`, `coverage`, `trend`, `recent_changes`, the per-tenant `usage` metering block, and `top_issue` when there is one. Also carries `estate_shape` (`cloud` \| `identity` \| `hybrid`) and, for an identity or hybrid estate, an `identity_summary` posture headline — both best-effort and omitted on a read failure. Param: `trend_days` (default 30). |
| `GET /changes` | `{changes}` — created/closed feed, newest first. Param: `limit` (default 50, clamped to 1000). |
| `GET /risk-trend` | `{trend}` — score history, oldest first. Param: `trend_days`. |
| `GET /scan-status` | Collection run state. With `provider` set: `{status}` for that provider — ids are lowercase and the lookup is case-sensitive, so an unknown or miscased id reads as never-scanned. With `provider` omitted: `{coverage, connections, code, workload, status}`. `coverage` is the run state per provider type. `connections` is the run state of each connection, with its record name in `record`; a connection can be missing from it, in which case use `coverage`. `code` holds the Code Security runs, `status` is the first cloud provider's state for backward compatibility, and `workload` is a reserved section. There is no default provider. |
| `GET /resolve/sensors?sid=…` | `{resolved, unresolved}` — sensor → cloud asset, bulk via repeated `sid` (server cap 500/request; keep URLs under ~8KB — the CLI/SDK chunks automatically). |
| `GET /resolve/assets?urn=…` | `{resolved, unresolved}` — cloud asset → sensors, bulk via repeated `urn` (same caps and chunking). |
| `GET /caasm/assets` | `{resources, next_cursor}` — the merged third-party asset inventory. Params: `q`, `kind[]`, `source[]` (which observing tool reported the asset), the four repeatable device-posture filters `posture_encryption`, `posture_screen_lock`, `posture_compromised`, `posture_managed`, `sort` (`urn` default, or `last_seen`), paging. Pass an **empty** value to a posture filter to select the assets no source reported that fact for — unreported is not the same as compliant. Also carries `served_from` / `data_as_of` when the page came from the materialized merged view. |
| `GET /caasm/coverage` | `{findings, next_cursor}` — coverage-gap findings. Params: `status[]`, `severity[]`, `q`, `sort`, `order`, paging. |
| `GET /caasm/policy` | Resource-list shape: zero rows (no policy) or one row whose `props` is the policy. |
| `GET /free-tier` | `{is_free_tier, sensor_quota, max_providers, enabled_providers, max_users, users_used, max_resources, resources_used, entity_limited_connections}` — the org's free-tier standing. For a free-tier org it also reports the connection, user-account and resource limits, current usage, and the connections paused over a user or resource limit (with their counts and whether their last inventory is kept frozen). Usage fields are omitted, not zero, when they are not available, and a paid org gets only `is_free_tier` and `sensor_quota`. Use it to surface an upgrade prompt before a limit is hit. Descriptive only: it is not a gate, the collector enforces the [free-tier limits](free-tier.md), and reads keep working while a connection is paused over a limit. |

!!! note "`ciem/*` and `providers/*` families"
    `ciem/*` has four members — `public-access`, `facets`, `identities`, and
    `identity` (singular: one principal). `providers/*` has three members. `test`
    and `m365/certificate` are `POST` routes, below, and `manifest` is a `GET`, above. Creating, editing, and
    deleting provider *records* is not a `/cloudsec` route: it goes through the
    `cloudsec_provider` Hive.

### Identity rollup counts

Each identity row from `/ciem/identity`, `/ciem/identities` and
`/ciem/public-access` carries four counts. They describe what the identity can
do, so they count only grants that confer access.

| Field | Meaning |
|---|---|
| `grant_count` | The identity's **direct** grants that confer access. Excludes `effect: deny` entries, and excludes grants an organization-level policy layer positively blocks (AWS SCPs and RCPs, GCP deny and organization policies, Azure deny assignments; `authorization_decision` of `blocked` or `not_allowed`). A grant whose organization policy could not be read still counts, so a blind spot shows up as access and never as a missing grant. Counted once per target, role or policy, and grant mechanism, **not** once per policy statement: AWS inventory has one `HasPermission` row per policy statement, so several rows can share a target and a role, and they add one to the count. Access inherited through a group, and access gained by assuming a role, is not included. |
| `privileged_count` | The subset of `grant_count` that is admin-level. |
| `resource_count` | The number of distinct targets of those grants. |
| `sensitive_target_count` | The number of distinct sensitive (crown-jewel) targets among them. A value above zero means the identity holds a conferring grant on a sensitive resource. |

`mfa_enabled` is omitted from the row when MFA state is unknown, so test for
the key's presence and not for `null`.

### Listing an identity's grants

`/ciem/identity` returns counts only. To list the grants behind them, read the
identity's `HasPermission` rows from the inventory with `source_urn`:

```text
GET /cloudsec/{oid}/inventory?type=HasPermission&source_urn=<identity urn>&limit=1000
```

This is the same data the console's Identity 360 view uses to draw its grant
list.

- **`source_urn` is an exact match** on the grant's source, the identity that
  holds it (`props.identity_urn`). It is case-sensitive: pass the identity URN
  exactly as the API returned it, URL-encoded (URNs can contain `|` and `/`).
  The response contains only that identity's own grants. Grants that target
  the identity and grants of identities whose URN starts with the same text are
  excluded.
- **`q` is a substring search, not a filter by identity.** It is
  case-insensitive and runs against the row's own URN, which has the form
  `lcrn:…:lc:has_permission:<identity urn>|<target urn>|<qualifier>`. Searching
  with `q=<identity urn>` also returns rows where the identity is the *target*,
  and rows for other identities whose URN contains the same text. Use
  `source_urn` to list one identity's grants. `q` still composes with it, for
  example to narrow the grants to one target.
- **Supported types.** `source_urn` works with `type=HasPermission` (the
  grantee), `type=IsMemberOf` (the member) and `type=HasAppAccess` (the
  assigned identity). Any other `type`, or no `type`, returns HTTP 400 with an
  `error` that starts with `invalid_selector:`. So does an empty or repeated
  `source_urn`. `CanAssume` is not supported: read those rows with
  `type=CanAssume&q=<identity urn>` and keep the rows whose `props.src_urn`
  equals the identity URN.
- **Paging.** Pass `next_cursor` back as `cursor` until it comes back empty.
  `limit` goes up to 1000. A page can hold fewer rows than `limit`, or none,
  while `next_cursor` is still set, so follow the cursor instead of stopping at
  a short page. The default `sort=urn` is stable, so a full walk returns each
  row once. `format=csv` exports the same rows.
- **Check that the filter was applied.** A JSON response that applied
  `source_urn` includes `"applied_source_urn"` equal to the URN you sent. A
  CSV export that applied it starts with a
  `# lc_source_urn_v1=<unpadded base64url of the URN>` row. When the API
  cannot apply the filter, it returns HTTP 503, never the unfiltered rows.
  Still, if a 200 response lacks that field or row (for example, an older API
  version that ignored the parameter), treat its rows as unfiltered and do
  not use them as the identity's grants.
- **Direct grants only.** The rows are the identity's own grants. For inherited
  access, read the identity's `IsMemberOf` rows (and `HasAppAccess` for
  application assignments) the same way, plus its `CanAssume` rows as described
  above, then fetch the `HasPermission` rows of each group or role they name.
  `GET /graph/neighbors?urn=` supplies display labels for the URNs.

Properties worth reading on each row's `props`:

| Property | Meaning |
|---|---|
| `identity_urn` | The grantee, the edge source. |
| `resource_urn` | The target resource, the edge destination. |
| `role` | The granting role (GCP) or policy name (AWS). |
| `effect` | `allow` or `deny`. |
| `granted_via` | How the grant was made: a base mechanism such as `direct`, `group`, `role`, `resource_policy` or `scp`, optionally with qualifiers such as `inherited`, joined with `+` (for example `resource_policy+inherited+group`). Treat it as provenance of the row, not a closed list. Access the identity gains through an `IsMemberOf` or `CanAssume` edge is a separate set of rows, described above. |
| `privileged` | `true` for an admin-level grant. |
| `conditional` | `true` when an IAM condition narrows the grant. |
| `actions` | The effective action set. It can be a representative sample of a very large expanded role, not the full list. |

A row can also carry `authorization_decision` when an organization-level policy
layer was evaluated (AWS SCPs and RCPs, GCP deny and organization policies, Azure
deny assignments). A `blocked` or `not_allowed` row is listed here but is not
counted in `grant_count`.

### Filtering by rule

`GET /findings`, `/findings/facets` and `/findings/causes` accept a repeatable
`rule_id` that restricts the read to findings raised by exactly those detector
rules (the `rule_id` on each [finding](#finding-shape), and the key compliance
controls join on). It combines with every other selector as an AND, and an
unknown rule id simply matches nothing.

Unlike other read filters, `rule_id` is never truncated: more than 100 values,
an empty value, or a value over 64 characters is a `400` with an
`invalid_selector:` error. Split larger lists into batches.

Every successful rule-filtered read echoes the rules it applied back as
`applied_rule_ids`, next to the usual payload:

```bash
curl -s -H "Authorization: Bearer $JWT" \
  "https://api.limacharlie.io/v1/cloudsec/$OID/findings?rule_id=gcp-lb-weak-ssl-policy&rule_id=min-tls-below-1.2&status=open"
```

```json
{
  "findings": ["…"],
  "next_cursor": "…",
  "applied_rule_ids": ["gcp-lb-weak-ssl-policy", "min-tls-below-1.2"]
}
```

If the server cannot apply the filter it answers `503` instead of returning an
unfiltered result, so a rule-scoped answer is never silently the whole estate.

### Counting findings per rule

`GET /findings/rule-counts` returns how many findings each rule holds, per
status, in one call. Use it instead of one `/findings/facets` call per rule.
Name the rules with **exactly one** of:

| Parameter | Meaning |
|---|---|
| `rule_id` | Repeatable, 1 to 500 rule ids (each 1 to 64 characters). |
| `framework` | A compliance framework id from [`/compliance/frameworks`](#reads), for example `pqc-readiness`. Every rule the framework's controls name is counted. |

A malformed or over-limit `rule_id` list, or a `framework` id over 128
characters, is a `400`. Passing both parameters, neither, or an unknown
`framework` is rejected with an error and no counts.

```bash
curl -s -H "Authorization: Bearer $JWT" \
  "https://api.limacharlie.io/v1/cloudsec/$OID/findings/rule-counts?framework=pqc-readiness"
```

```json
{
  "rules": [
    {"rule_id": "gcp-lb-weak-ssl-policy", "status": {"open": 5}},
    {"rule_id": "min-tls-below-1.2", "status": {}}
  ],
  "framework": "pqc-readiness",
  "controls": [
    {"id": "pqc-2.2", "rule_ids": ["gcp-lb-weak-ssl-policy", "min-tls-below-1.2"]}
  ]
}
```

| Field | Meaning |
|---|---|
| `rules` | One entry per requested rule, in request order, deduplicated. `status` maps each finding status to its count. A rule with no findings is still listed, with an empty `status`. |
| `framework` | Echoed back when the request used `framework`. |
| `controls` | Only with `framework`: each control that names rules, with its `rule_ids`, so you can group the counts by control. A control with `"partial": true` also matches findings by rule-id prefix or finding class, which this route does not count, so the control's total from these counts is a lower bound (each rule's own counts are exact). |

Each count equals the number of findings `GET /findings?rule_id=<rule>&status=<status>` would list, and the `status` facet of `GET /findings/facets?rule_id=<rule>`.

## Fleet (multi-org)

One route sits outside the `{oid}` path — the MSSP cross-tenant board:

| Route | Returns |
|---|---|
| `GET /cloudsec/fleet/overview` | `{orgs, rollups, total_orgs, skipped, next_cursor}` — risk posture rolled up across many organizations. `skipped` splits the tenants that could not be included into `not_enabled` (no `ext-cloud-security` subscription) and `lookup_failed` (a transient check failure, so one bad tenant never fails the whole call). Params: `oids[]` (repeat to select tenants), `group` (a saved fleet group), `trend_days`, `cursor`, `limit` (default 25, cap 100). Requires `cloudsec.get` on each tenant in scope — organizations you lack it on are simply left out, not reported as skipped. A single call may resolve to at most 500 organizations (past that, narrow with explicit `oids` or a smaller group), and the route carries its own quota of 120 calls per hour. |

## Writes

The writes below use `POST` with a JSON body. Ordinary configuration, triage and
ingest writes require `cloudsec.set`; Code Security AutoFix instead requires
`cloudsec.respond` and creates a governed remediation run.

| Route | Body | Returns |
|---|---|---|
| `/findings/{finding_id}/status` | `{resolution: {kind, reason, expires_at}}` — `kind` is `mitigated` \| `accepted` \| `false_positive`, or `open` to clear the disposition and reopen. `expires_at` is unix seconds (meaningful with `accepted`). | `{ok}` |
| `/findings/bulk/status` | `{finding_ids: [...], resolution: {...}}` — one resolution applied to many findings. Unlike the single-finding route, `kind` must be `mitigated` \| `accepted` \| `false_positive` — the bulk route does **not** accept `open` (reopen findings one at a time). At most 500 ids per call: an over-cap batch is **rejected**, not truncated, so split larger sets yourself rather than have a prefix dispositioned silently. | `{ok, updated}` |
| `/findings/{finding_id}/owner` | `{owner}` — empty string clears. | `{ok}` |
| `/findings/{finding_id}/ticket` | `{ticket}` — empty string clears. | `{ok}` |
| `/chokepoints/dismiss` | `{urn, reason?}` | `{ok}` |
| `/chokepoints/restore` | `{urn}` | `{ok}` |
| `/caasm/policy` | `{policy: {expect: [{label, capability, kinds}]}}` — validated before storing. | `{ok}` |
| `/caasm/ingest` | `{source, records?: [...], record?: {...}, policy?: {...}}` — `source` required; a single `record` is treated as a one-element batch. Body capped at 1 MiB; ingestion is idempotent. | `{result: {received, normalized, skipped, assets, created, updated, deleted, policy_set}}` |
| `/code/scan`, `/code/autofix`, `/code/ingest`, `/code/pr_check` | Code Security writes: rescan a repository, open an AutoFix pull request, push scan results, check a pull request. See [Code Security API routes](code-security/reference.md#api-routes). | Rescan, AutoFix and pull-request checks are queued and answer `accepted`; the work runs afterwards. Ingest answers with what was recorded and `notes`. |
| `/code/webhook` | `{connection, url, secret}` — point a GitHub connection's App webhook at this organization's `github-code-webhook-<connection>` adapter. `url` must be this organization's own hook URL, and the App must already have an active webhook (`webhook_not_active` otherwise). See [the webhook API](code-security/pull-requests.md#the-webhook-api) for the rules and refusal reasons. | The connection's re-checked webhook status: `{state, reason, missing_events, detail}`. |
| `/providers/test` | `{provider: <cloudsec_provider record>}` — credential inline (ephemeral, never stored) or a `hive://secret/<name>` reference. | `{supported, report: {provider, ok, checks: [{id, name, required, ok, detail}]}}`. A provider type with no preflight implemented answers `{supported: false, report: null}` rather than an error — treat it as "cannot verify", not "credential bad". |
| `/providers/m365/certificate` | `{connection, client_id?, replace?, audit_name?}`. Generates the certificate a Microsoft Entra / Microsoft 365 connection authenticates with (see [certificate mode](provider-setup/entra.md#certificate-mode-recommended)). Also requires `secret.set`: the key pair is written to the organization's secret store as `cloudsec-m365-<connection>`. A repeat call returns the existing certificate unless `replace` is `true`. The optional `audit_name` (same rules as [`entra_audit_name`](provider-setup/entra.md#name-shown-in-your-audit-logs)) sets the new certificate's name; it does not rename an existing one. | `{created, secret_name, credentials, common_name, certificate, certificate_pem, thumbprint, thumbprint_sha256, not_before, not_after}`. `certificate` is the base64 DER `.cer` to upload; the private key is never returned. |

Example — disposition a finding:

```bash
curl -X POST -H "Authorization: Bearer $JWT" -H "Content-Type: application/json" \
  "https://api.limacharlie.io/v1/cloudsec/$OID/findings/fnd_0a1b.../status" \
  -d '{"resolution": {"kind": "accepted", "reason": "SEC-123", "expires_at": 1767225600}}'
```

## Policy authoring: Simulate & vocabulary

These `POST` routes back the console's policy-authoring aids (matcher
preview and value autocomplete). They never mutate state, so they require
only `cloudsec.get`. On the CLI they are `limacharlie cloudsec simulate
resources` / `simulate findings`, `limacharlie cloudsec policy suggest`,
and `limacharlie cloudsec policy vocabulary`.

| Route | Body | Returns |
|---|---|---|
| `POST /simulate/resources` | `{rules, target, resource_types?, sample_limit?}` — `rules` is a list of matcher rules, `target` scopes the walked surface (`data_store`, `compute`, `identity`, or `any` — the default). `sample_limit` defaults to 25, cap 100. | `{evaluated, matched, indeterminate, truncated, sample, indeterminate_sample}` — preview a classification / coverage / exclusion matcher against stored inventory, with a bounded sample per bucket. |
| `POST /simulate/findings` | `{match, sample_limit?}` — a suppression matcher. An empty `match` is allowed: it matches everything up to the default severity ceiling, and showing that blast radius is the point of the preview. | `{evaluated, matched, partial, indeterminate, truncated, sample, partial_sample, indeterminate_sample}` — preview it against currently-open findings. `partial` counts vulnerability rollups the rule would *shrink* (some affected resources accepted, the finding stays open); `indeterminate` counts rollups whose bounded target sample cannot decide. |
| `POST /policy/suggest` | `{dimension, q, target, limit?}` — `dimension` is `name` or `account`; `q` is required and at most 256 bytes (longer is a `400`); `target` takes the same surface enum as `simulate/resources`; `limit` defaults to 20, cap 50. | `{values: [{value, count}], truncated, evaluated}` — live matcher-value autocomplete drawn from the tenant estate. |

Both simulations are bounded walks: they stop at 50,000 rows or 15 seconds and
report `truncated: true` with the counts so far, so a preview on a large estate
never turns into an unbounded scan.

Pair these with `GET /policy/vocabulary` (the closed vocabularies and
per-surface capability table) and `GET /findings/classes` (the
`finding_class` enum) when building a classification or suppression policy.

## Finding shape

The finding object (list, get, and the `cloud_finding.created` event all
carry the same shape) — key fields:

| Field | Meaning |
|---|---|
| `finding_id`, `fingerprint` | Stable identity of the condition (`fnd_` + fingerprint prefix). |
| `rule_id`, `finding_class`, `classification` | What detected it and its class. The canonical enum is `toxic_combination`, `public_exposure`, `ciem_risk`, `privilege_escalation`, `vulnerability`, `misconfig`, `malware`, `secret`, `scan_finding`, `coverage_gap`, `workload_coverage_gap`, `vuln_coverage_gap`, `authz_coverage_gap`, `device_posture`, `host_config`, `code_weakness`, `license_risk`, `eol_runtime`, `iac_drift`, `operational` (`scan_finding` is reserved for a capability not yet enabled). See [Findings & Triage](findings.md#the-worklist) for what each class means. |
| `severity`, `lc_risk`, `risk_breakdown` | `CRITICAL`–`INFO`, the 0–1000 composite, and its explanation. |
| `title`, `resource_urn`, `resource_name`, `resource_type`, `account`, `region` | The affected resource. |
| `related_urns`, `path`, `path_kind` | Related resources; the hop list for path findings and the kind of path it represents. |
| `source_scope`, `target_scope` | For attack-path / toxic findings, the durable workload group at each end (GKE/EKS/AKS node pool, MIG, ASG, VMSS) — `group_urn`, `group_kind`, `group_name` (the human label), `member_count` (the group's full size), `affected_count` (the members actually on paths), and `members`, a sample of those affected members bounded at 20 — so the finding headlines the shared-fix group, not a churny ephemeral node. |
| `cause` | The mutable object that actually gets edited to fix the finding — `kind`, `urn`, `name`. The shared-fix grouping key behind `GET /findings/causes`. |
| `reachable`, `in_kev`, `vulns`, `epss`, `epss_percentile` | Exposure and exploit intelligence; `vulns` entries carry `cve`, `package`, `package_version`, `fix_version`, `cvss_score`. |
| `pivot_targets`, `target_count` | For rollup findings, a bounded sample (20) of the affected targets and the true total, so a rollup states its own blast radius without carrying every row. |
| `evidence`, `remediation` | The offending configuration and the fix. |
| `ciem_access` | For identity findings: role, identity kind, public/external/privileged flags, grant path, and the classified data-plane **access level** / capability (`data_admin` > `data_write` > `data_read` > `metadata` > `none`) the grant confers. A sixth value, `unknown`, is the unverified escape hatch: it ranks below `none` and deliberately fails every "at least" threshold, so handle it explicitly rather than by ordinal comparison. It still counts as potential data access for the "reaches sensitive data" gate, flagged `unverified` instead of silently dropped. |
| `ciem_escalation` | For privilege-escalation findings, the escalation detail: `from_urn`, `admin_urn`, and the ordered identity `path`. |
| `crypto` | Post-quantum readiness labels, on findings of `pqc-` rules, mail crypto rules and the rules the `pqc-readiness` framework grades, and on no others: `crypto_use` (`key_exchange` \| `signature` \| `certificate` \| `encryption`), `pq_status` (`legacy` \| `classical`) and `crypto_algorithm` (for example `TLS1.0`, `RSA-1024`, `RSASHA1`; absent when the rule's evidence names none). A rollup finding adds `crypto_algorithms` (the distinct algorithms, sorted, at most 10) and `crypto_algorithms_truncated`. See [Crypto labels on findings](pqc-readiness.md#crypto-labels-on-findings). |
| `business_criticality`, `environment`, `tags` | Business context carried from the resource, for routing and prioritization. |
| `runtime_sids` | Sensors resolved onto the affected asset. |
| `status`, `resolution`, `resolved_by`, `resolution_expires_at`, `owner`, `ticket` | The triage overlay. |
| `first_seen`, `last_seen` | Lifecycle timestamps. |
| `due_at`, `sla_source`, `sla_state` | The remediation clock. `due_at` (the deadline) and `sla_source` (the policy clause that set it, or `default`) are stored, and are **absent** until the organization writes an [`sla` policy](remediation-sla.md) that covers the finding — there is no default SLA. `sla_state` is always present: it is **derived on every read** from `due_at`, `first_seen`, and `status` (because it changes with the clock and nothing writes when a deadline passes) and reads `none` for any finding no clause covers. Values: `breached` \| `due_soon` \| `on_track` \| `exempt` \| `none`. |

## Events

The platform emits lifecycle events into the organization's event stream. With
no [`emission` policy](configuration.md#emission-the-event-feed) record, finding
events are **on** and resource + operational events are **off** — an org gets
the finding feed without configuring anything, and opts in to the noisier
families. The policy also takes a `severity_floor` that drops
`cloud_finding.created` and `.updated` events below a given severity (`.closed`
is always sent, and the first-sync summary still counts the whole estate). Without one, some organizations with
a very large number of container image findings get single events for critical and
high image findings only; see the [table](configuration.md#emission-the-event-feed).

**Detection-truth lifecycle** (from the projector):

- `cloud_finding.created` — the full finding (including `runtime_sids`)
  under `event/finding`.
- `cloud_finding.updated` — an open finding materially changed (severity
  flip, vuln set). Payload `{finding_id, fingerprint, finding_class,
  changed, old_severity, new_severity, finding}`.
- `cloud_finding.closed` — `{finding_id, fingerprint, finding_class,
  closed_reason?}`. `closed_reason` is present when the finding closed for
  another reason than a fix, for example `below_severity_floor`.
- `cloud_finding.still_open` — re-asserted at most once a day for open
  findings with a linked ticket (the case-sync verb); the payload carries the
  `ticket` alongside the identity fields.
- `cloud_finding.sla_breached` — emitted once, on the first projection pass
  that observes an open finding past its `due_at`. The breach is latched, so
  the event never re-fires for the same breach of the same deadline. Requires
  an [`sla` policy](remediation-sla.md); granularity is the reprojection
  cadence, not the second.

**Disposition** — flat payload
`{finding_id, fingerprint, finding_class, actor, note?}`, plus the finding's
post-disposition `status` and `resolution` on the operator-written ones:

- `cloud_finding.resolved`, `cloud_finding.dismissed`,
  `cloud_finding.reopened`, `cloud_finding.assigned`.

Two things emit these verbs, and `actor` is what tells them apart: an operator
triage write carries the user, while a
[`suppression` policy](configuration.md#suppression-finding-disposition-policy)
applying automatically carries `policy:<rule name>` (and plain `policy` when a
rule stops matching and releases its findings). A broad first application is
capped per pass, so a very large policy rollout summarizes rather than emitting
one event per finding.

The verb alone is deliberately coarse: **both** a `mitigated` and an `accepted`
disposition emit `cloud_finding.resolved`, because minting a new verb would
break consumers filtering on a known set. Branch on `resolution` — not on
`event_type` — to tell a risk somebody signed off on carrying from one that was
actually fixed.

**Summary & inventory:**

- `cloudsec.sync_completed` — emitted once, in place of a per-finding
  `created` flood, for the findings of an organization's first sync (or a
  rebuild); payload `{total, by_class, by_severity}`. Not emitted when there
  are no findings. The first finding of an organization that was already synced
  and clean is a `cloud_finding.created`.
- `cloud_resource.created`, `cloud_resource.updated`,
  `cloud_resource.deleted` — inventory change events (off by default).

**Scheduled queries:** a `cloudsec_query` record with `schedule.scheduled` set
emits `cloud_query.match` once per new anchor entering its result set and
`cloud_query.resolved` once per anchor leaving — the same lifecycle symmetry as
findings — plus `cloud_query.overbudget` once on each transition into the
over-budget state (rather than a match flood).

**Operational:** `cloudsec.sweep_failed` reports a collection pass that
failed. Off by default; opt in with the emission policy's `ops_events`.

Every payload also carries `event_type` and `oid`.

See [Automation & IaC](automation.md#findings-cases-automation) for D&R
rules that consume them.
