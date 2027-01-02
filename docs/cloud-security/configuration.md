# Configuration Reference

Cloud Security is configured entirely through four Hive types. Anything the
console can configure, `limacharlie hive set` can configure — which makes
tenant onboarding and fleet-wide policy a script, not a UI workflow (see
[Automation & IaC](automation.md) for recipes).

| Hive | Records | Purpose |
|---|---|---|
| `cloudsec_provider` | one per cloud / IdP / SaaS / AI connection | what to collect and with which credential |
| `cloudsec_policy` | many, discriminated by `policy_type` | classification, coverage, emission, exclusions, suppression, compliance assignments, custom posture rules, remediation SLAs, code scanning, container registry credentials, image provenance trust, response playbooks, endpoint agent vulnerabilities, vulnerability exceptions (VEX) |
| `cloudsec_query` | one per saved query | shared saved graph queries |
| `cloudsec_code_rule` | one per static-analysis rule file | the rules code scanning runs, LimaCharlie's defaults included |

!!! info "Permissions"
    `cloudsec_provider` records are gated by the dedicated
    `cloudsec_provider.get/set/del` permissions; `cloudsec_policy`,
    `cloudsec_query` and `cloudsec_code_rule` follow `cloudsec.get`/`cloudsec.set`.
    Writing a `cloudsec_policy` record of type `response` also needs
    `cloudsec.respond`, because it decides what a
    [remediation run](code-security/containment-setup.md#response-playbooks) may do.

## cloudsec_provider

One record per provider connection. `provider_type` discriminates; each type
reads its own scope fields. The full per-provider walkthrough — including the
credential shape for each — is in [Connecting Providers](providers.md); this is
the field reference.

Common fields (all provider types):

| Field | Meaning |
|---|---|
| `provider_type` | `gcp` \| `aws` \| `azure` \| `oci` \| `okta` \| `entra` \| `google_workspace` \| `1password` \| `auth0` \| `cloudflare` \| `servicenow` \| `sap_btp` \| `crowdstrike` \| `sentinelone` \| `github` \| `gitlab` \| `bitbucket` \| `openai` \| `anthropic` \| `limacharlie` |
| `credentials` | A `hive://secret/<name>` reference. The credential itself lives in the secret Hive — it is **not** stored inline. |
| `compliance_credentials` | Optional second `hive://secret/<name>` reference for providers with a second credential plane (today: Anthropic's compliance/analytics key). |
| `internal_domains` | Your own email domains (bare domains, no `@`) beyond the discoverable primary — human identities outside this set are classified external. |
| `sync_now` | Opaque nonce; change its value to trigger an on-demand sweep. |
| `refresh` | Periodic re-enumeration cadence as a duration string (e.g. `"6h"`); empty uses the service default of **6h**. |
| `feed_subscription` | Optional fully-qualified Pub/Sub subscription carrying a cloud change feed, for event-driven freshness between full sweeps. |

Per-provider scope fields:

| `provider_type` | Fields |
|---|---|
| `gcp` | `gcp_scope`: `projects/{id}`, `folders/{id}`, or `organizations/{id}` (optional `gcp_project`) |
| `aws` | `aws_role_arn` (the read-only role to assume), `aws_external_id`, optional `aws_regions` (limits scanning on purpose; with SCP region locks, the core inventory collectors work without it), optional `aws_member_role_name` — the role *name* assumed in each member account of an AWS Organization (defaults to the name in `aws_role_arn`), optional `aws_role_session_name` — the role session name used on every `AssumeRole` call, shown in your CloudTrail logs (2-64 characters: letters, digits and `_+=,.@-`; defaults to `lc-<organization ID>`). See [Name shown in your CloudTrail logs](provider-setup/aws.md#name-shown-in-your-cloudtrail-logs) |
| `azure` | `azure_tenant_id`, `azure_client_id`, `azure_subscription_id` (service-principal auth); optional `microsoft_cloud` — `commercial` (the default, same as empty), `gcc`, `gcc_high` or `dod`, see [Microsoft US Government clouds](provider-setup/microsoft-government-clouds.md) |
| `oci` | `oci_tenancy_id` (`ocid1.tenancy.…`) and `oci_region` (the tenancy's **home** region identifier, like `us-ashburn-1`) are required, plus `oci_user_id` (`ocid1.user.…`) and `oci_fingerprint` (the API key's 16 colon-separated hex bytes) for an API key connection; optional `oci_regions` (region identifiers to scan, each subscribed; empty = every subscribed region) and `oci_compartment_id` (collect only this compartment's subtree; empty or the tenancy OCID = whole tenancy). The free tier requires a compartment OCID, not the tenancy. The credential is the API signing key's PEM private key, `{"private_key": "...", "passphrase": "..."}`. A keyless connection sets `oci_auth_mode: keyless`, `oci_domain_url` and `oci_client_id` instead of `oci_user_id` and `oci_fingerprint`, and its credential is `{"client_secret": "..."}`. See [Oracle Cloud](provider-setup/oci.md). Every `oci_*` field is rejected on another `provider_type` |
| `okta` | `okta_org_url` — the org base URL; the credential is an SSWS API token or an API Services app (client credentials) |
| `entra` | `entra_tenant_id`, `entra_client_id` — a standalone Entra directory connection (no Azure subscription); service-principal auth; optional `entra_auth_mode` — `secret` (the default, same as empty) or `certificate`, see [Authentication modes](provider-setup/entra.md#authentication-modes); optional `microsoft_cloud`, same values as `azure`; optional `entra_audit_name` — the name LimaCharlie shows in your Microsoft 365 audit logs and on its certificate (2-64 characters: letters, digits, spaces and `_+=,.@-`, no leading or trailing space; defaults to LimaCharlie's own names). Works in both certificate and client-secret mode. See [Name shown in your audit logs](provider-setup/entra.md#name-shown-in-your-audit-logs) |
| `google_workspace` | `workspace_customer_id` — `my_customer` or an explicit customer id; the credential is a service-account key with domain-wide delegation plus the admin subject to impersonate |
| `1password` | `onepassword_scim_url` — the SCIM bridge URL; the credential is the SCIM bearer token |
| `auth0` | `auth0_domain` — the canonical tenant domain (`*.auth0.com`); the credential is an M2M app authorized for the Management API |
| `cloudflare` | `cloudflare_account_id` — the 32-hex account id |
| `servicenow` | `servicenow_instance` — the instance's own host name (`*.service-now.com`, or `*.servicenowservices.com` for the US government cloud), not a custom URL. The credential is an OAuth client or an integration user |
| `sap_btp` | `sap_btp_global_account` — the GUID of the global account. The credential holds the Cloud Management service key and the read-only API credentials |
| `crowdstrike` | `crowdstrike_cloud` — `us-1`, `us-2`, `eu-1`, `us-gov-1` or `us-gov-2` — and `crowdstrike_cid`, the customer ID (32 hexadecimal characters, with or without the checksum). The credential is an API client with read scopes |
| `sentinelone` | `sentinelone_console` — the console host name (`*.sentinelone.net`). The credential is the API token of a service user |
| `github` | `github_org`, `github_app_id`, `github_installation_id` — a GitHub App installed on the org; the App private key is the credential. Optional `github_actions_app_id`, `github_actions_installation_id` and `actions_credentials`, set together, name a separate GitHub App for Code Security's writes (pull-request checks and AutoFix); without them the connection's own App is used |
| `gitlab` | `gitlab_namespace` — the group's full path (or a user namespace); optional `gitlab_base_url` — the https root of a self-managed instance. The credential is an access token with `read_api` + `read_repository` |
| `bitbucket` | `bitbucket_workspace` — the Bitbucket Cloud workspace slug. The credential is an Atlassian API token with `read:repository:bitbucket`, `read:workspace:bitbucket` and `read:user:bitbucket` |
| `openai` | optional `openai_org_id` (`org-...`); the credential is an Admin API key with `api.management.read` |
| `anthropic` | optional `anthropic_org_uuid` (required when only the compliance plane is connected); Console Admin key in `credentials`, optional compliance key in `compliance_credentials` |
| `limacharlie` | exactly one of `limacharlie_oid` (org key) or `limacharlie_uid` (user key — the MSSP fleet case) |

Use `limacharlie cloudsec provider test` to preflight a record before saving it
— see [Getting Started](getting-started.md#test-the-credential-before-saving).

## cloudsec_policy

Each record declares exactly one `policy_type` and fills the matching
sub-object. Every policy type honours the record's `usr_mtd.enabled` flag:
a disabled record does not apply. This includes Cloud Security and Code
Security policies, regardless of any switches inside their policy bodies.

A new `cloudsec_policy` record created without any `usr_mtd` is enabled.
Metadata you send is stored as sent, so `usr_mtd.enabled: false`, or a metadata
block that has no `enabled` key, creates a disabled record. Passing `--comment`
or `--tag-add` to `hive set` on creation sends metadata, so add `--enabled` as
well. Updating only a record's data keeps its existing metadata.

To stage a new policy, pass `--disabled` to `hive set`. To disable or re-enable
an existing policy:

```bash
limacharlie hive disable --hive-name cloudsec_policy --key my-policy
limacharlie hive enable --hive-name cloudsec_policy --key my-policy
```

Pass `--enabled` on creation to make the choice explicit.

### Rule matchers — read this first

Several policy types scope over resources with **rules**, and every rule shares
the same matcher grammar:

| Matcher | Matches |
|---|---|
| `account_contains` / `account_glob` | the resource's account (substring / glob) |
| `name_contains` / `name_glob` | the resource's name (substring / glob) |
| `resource_type` | the normalized resource type (e.g. `bucket`, `compute_instance`, `service_account`) |
| `provider` | the producing provider (`gcp`, `aws`, `okta`, …) |
| `region` | the region (globs) |
| `label` | a set of `key: value` label pairs — **all** must be present |
| `label_key_present` | a set of label keys — **all** must be present |
| `tag` | a set of tags (compute only) — **all** must be present |
| `public` | tri-state exposure (`true` / `false`) |
| `content_class` | detected sensitive-content classes on a data store (`pii`, `pci`, `phi`, `financial`) — accepted and validated, but see the caveat below |

!!! warning "Matchers within a rule are ANDed"
    A rule matches a resource only when **every populated dimension matches**.
    Within a single-valued dimension the listed patterns are OR alternatives
    (`account_glob: ["a-*", "b-*"]` matches either); set-valued dimensions
    (`label`, `tag`) require **all** entries. A **rule with no matcher matches
    nothing**, and a populated dimension that cannot be evaluated for a given
    resource **fails** the rule rather than being ignored. Separate rules in a
    list compose with OR.

    (This is a change from earlier behavior, where dimensions within a rule were
    ORed. The `store_kind` matcher has been folded into `resource_type`.)

!!! warning "`content_class` rules do not match anything yet"
    The `content_class` dimension is accepted and validated wherever it appears,
    but the content-detection pipeline that populates detected content classes on
    resources is **not live in the current release**. Until it ships, a rule
    matching on `content_class` saves cleanly and matches zero resources. Express
    sensitivity you need enforced today with the other dimensions (`name_glob`,
    `label`, `tag`, `account_glob`, …).

#### Glob syntax

Every glob dimension (`account_glob`, `name_glob`, `region`, and suppression
`account` matchers) shares one dialect:

| Pattern | Matches |
|---|---|
| `*` | any run of characters (not `/`) |
| `?` | one character (not `/`) |
| `[abc]`, `[a-z]` | a character class; `[^…]` or `[!…]` negates the class |
| `{a,b}` | alternation — `proj-{prod,staging}-*` |
| `**` | any run **including** `/` (only differs from `*` on values containing `/`) |
| `\c` | the literal character `c` |

A pattern whose **first character is `!` is a negation**: within one list the
positive patterns OR together as before, and any matching negation **vetoes**
the whole list. A list containing only negations matches everything it doesn't
exclude — `account_glob: ["!sandbox-*"]` means "every account **without** the
`sandbox-` prefix". `\!` matches a literal leading `!`. Case-insensitive
dimensions stay case-insensitive under negation.

```yaml
account_glob: ["*-prod", "!sandbox-*"]  # every -prod account except sandbox ones
region: ["!eu-*"]                        # everywhere outside the EU
```

Not every dimension is honored on every surface, and a dimension a surface does
not accept is **rejected when you save** rather than silently ignored:

| Dimension | Where it is honored |
|---|---|
| `tag` | compute resources only. Within `classification` that means the `compute` section; the dimension is also accepted on `coverage` and `exclusions`. |
| `public` | data stores **and** compute. Not accepted on exclusions. |
| `content_class` | data stores only — and not yet populated, see the caveat above. |
| `label` / `label_key_present` | resources carrying cloud labels. Not honored on `classification.identities`. |
| `services` / `resource_types` | collection exclusions only. |
| `region` / `resource_type` | `classification`, `coverage`, and the `exclusions` collection and scanning lists. On collection exclusions, `region` is judged on each row. |
| account / name / provider matchers | every surface, including the `exclusions` emission list — which honors *only* these. |

The console's policy editors enforce this per surface and offer live value
**autocomplete** from your actual estate, plus a **Simulate** preview that shows
which resources a rule matches before you save (see
[Previewing policies](#previewing-policies)).

Assign-side fields (not matchers): `name` carries provenance and is accepted
anywhere, but the two that assign meaning are surface-bound and rejected at save
elsewhere — `classes` (the classes a rule assigns) is accepted on
`classification` **data-store** rules only, and `tier`
(`critical`/`high`/`medium`/`low`) on `classification` rules only.

### `classification` — crown jewels

Declares which resources are sensitive (nothing is sensitive by default). Rules
match resources and assign classes and/or a criticality tier, in three sections
— `data_stores`, `compute`, `identities`:

```json
{
  "policy_type": "classification",
  "classification": {
    "data_stores": [
      {"name_contains": ["customer", "pii"], "classes": ["pii"]},
      {"content_class": ["pci"], "classes": ["pci"]}
    ],
    "compute": [
      {"label": {"tier": "crown-jewel"}, "tier": "critical"}
    ]
  }
}
```

Content-based sensitivity is expressed with `content_class` rules: detected
content classes (`pii`, `pci`, `phi`, `financial`) become facts on a data store,
and a `content_class` rule is what turns such a detection into a sensitivity
claim. Your explicit policy always remains authoritative.

!!! warning "Content detection is not live yet"
    `content_class` rules are accepted and validated today, but the pipeline
    that populates detected content classes on resources has **not shipped in
    the current release** — so the second rule in the example above currently
    matches nothing. Classify by name, label, or tag for sensitivity you need
    enforced now, and treat `content_class` rules as forward-looking.

!!! note "auto_classify has been removed"
    Earlier versions accepted an `auto_classify: true` boolean. It is gone, and
    a record that still carries it is now **rejected at save** with an unknown-
    field error rather than being ignored. Remove `auto_classify` from any
    existing record before updating it. Explicit `content_class` rules are the
    replacement: the same intent, but visible in the policy and testable with
    Simulate.

### `coverage` — workload coverage expectations

Declares which **cloud workloads** are expected to run a LimaCharlie sensor,
with `required` and `exempt` resource-rule lists — the "EDR on production VMs"
expectation. An empty `required` means every compute resource is expected to be
covered; `exempt` wins.

!!! warning "Accepted and validated, but not currently evaluated"
    A `coverage`-typed record saves and validates, but **nothing evaluates it in
    the current release** — it produces no findings. Use the **CAASM coverage
    policy** instead, which is the live expected-coverage surface:

    ```bash
    limacharlie cloudsec caasm policy set --input-file coverage.json
    ```

    It has a different shape (`{expect: [{label, capability, kinds}]}`) and is
    evaluated over the merged asset inventory, where a `cloud_instance` kind
    covers cloud workloads as well as third-party assets — so the "EDR expected
    on production VMs" expectation belongs there today. See
    [CAASM](caasm.md#declare-expected-coverage). This `coverage` policy type is
    documented for records that already exist and for the shape it will take
    when evaluation lands; it is not synced with the CAASM policy.

### `emission` — the event feed

Controls which Cloud Security events reach the organization's event stream:

| Field | Meaning | Default |
|---|---|---|
| `resource_events` | `cloud_resource.*` inventory change events | off |
| `finding_events` | `cloud_finding.*` lifecycle events | on |
| `ops_events` | operational events — `cloudsec.sweep_failed` and the [Code Security events](code-security/reference.md#events) | off |
| `severity_floor` | drop `cloud_finding.created` and `.updated` events below this severity (`CRITICAL` … `INFO`); `.closed` is always sent, and the first-sync summary still counts the whole estate | none; for container image findings, see the table below |
| `suppress_first_sync` | emit one summary instead of a per-finding flood on the first / rebuild sweep | on |

Which finding events you get for each `severity_floor`:

| `severity_floor` | Container image findings | All other findings |
|---|---|---|
| not set | every severity, or critical and high only where the default limit below applies | every severity |
| `INFO` | every severity | every severity |
| `LOW`, `MEDIUM`, `HIGH` or `CRITICAL` | that severity and above | that severity and above |

- **Where the default limit applies:** in some organizations with more than about
  131,000 open container image findings. LimaCharlie turns it on for an
  organization together with its complete image findings list. It never turns on
  by itself when your number of findings grows.
- **A value you set always wins over the default limit.** Set `INFO` to get every
  event, including those of medium and low image findings.
- **With several `emission` records, the highest floor applies.** `INFO` is the
  lowest, so it has no effect next to a record that sets `HIGH`.
- **`cloud_finding.closed` is always sent under a floor you set**, whatever the
  severity, so a finding you were told about never stays open in your tools.
- **Under the default limit,** an image finding that rises to high arrives as `cloud_finding.created`. One that
  falls to medium or low arrives as `cloud_finding.closed` with
  `closed_reason: below_severity_floor`, although it is still open. If a rule
  resolves cases on that event, see
  [the variant that skips it](automation.md#findings-cases-automation).
- **The floor affects events only.** Every finding stays in the console and in the API.

See [Findings are events too](findings.md#findings-are-events-too) for the full
event taxonomy.

### `exclusions` — the escape hatch

The per-org escape hatch for whales and noise: the account with hundreds of
thousands of buckets, the account whose events should never reach your stream.
It has **independent rule lists**, one per surface, and a rule on one surface
has no effect on the others. At least one list must be non-empty:

| List | Effect |
|---|---|
| `collection` | Matching scopes are skipped by the collection sweep. Only this list may add the `services` and `resource_types` narrowers on top of the shared resource matchers — an account-only rule excludes the whole account, while adding `services`/`resource_types` narrows the exclusion to those collector services or resource types inside the matched scope. |
| `scanning` | Accepted for the agentless workload snapshot scanner. That scanner is not available, so this list has no effect today. |
| `emission` | Matching events are dropped before delivery to the event stream. Only account/name/provider matchers are honored here — an emission rule constrained on labels or tags can never be satisfied by a lean event and so never drops one. |

!!! warning "A collection exclusion deletes the inventory it excludes"
    Collection exclusion is not just "stop collecting from here". From the next
    sweep the excluded scope is reported as *covered with zero rows*, so the
    authoritative diff **deletes the scope's existing inventory rows**, under
    the same [two-sweep rule](providers.md#when-a-deleted-resource-disappears)
    as any missing resource: the first sweep under the exclusion keeps them, the
    second removes them (the resulting delete storm is kept out of the event
    feed). This is deliberate —
    an excluded scope disappears instead of lingering as stale rows — but it
    means excluding a scope you still want recorded loses that inventory until
    you remove the exclusion and let a sweep repopulate it.

How a `collection` rule is judged:

- **One account per row.** A row is matched on its own account when it has one,
  otherwise on the account the collector ran for. A tenant-wide collector (an
  Azure tenant, for example) is excluded wholesale by a rule whose account or
  provider matches it. A rule with a negated account pattern is applied row by
  row instead.
- **`provider`, `region` and `resource_types` are checked on each row.** A
  provider rule never matches another cloud's account.
- **A row that does not state a fact the rule needs is kept.** For example, a
  `region` rule keeps rows with no region, and the sweep records a note that
  those rows were kept.
- **Relationships go with what they connect.** Removing a resource also removes
  its relationships, so a bucket-name rule removes that bucket's access grants.
  Containers are the exception: a project-name rule does not remove grants made
  at the project level.
- **A fully excluded type is removed even when the pass was partial or failed**
  (on the second sweep under the exclusion, as above).
- **Only deletes the exclusion caused are kept out of the event feed.** A
  resource that is really deleted in the cloud still emits
  `cloud_resource.deleted`.

Excluded resources also drop out of [Code Security](code-security/index.md)'s
view of your cloud. Its evidence then reads `resource_not_collected` or
`workload_not_resolved`, never "not exposed".

Exclusions are captured when a sweep starts, so an edit lands on the *next*
sweep. Change the provider's `sync_now` nonce to apply it immediately instead of
waiting for the refresh cadence.

### `suppression` — finding disposition policy

Auto-dispositions matching findings — see
[Automation & IaC](automation.md#suppression-rules-finding-disposition-policy)
for semantics and a worked example. Ordered `rules`; each rule's `match` accepts
`finding_class`, `rule`, `account`, `urn_prefix`, `max_severity`; the `effect`
is `kind` (`accepted`/`false_positive`), `reason` (required), `ttl_days`.

### `compliance` — scoped assignments

A named framework assignment over a scoped subset of the estate — see
[Compliance](compliance.md#scoped-assignments). Fields: `framework_id`
(required, lowercase slug), `description`, `scope` (the account/name matchers).

### `code_scanning` — Code Security

Which repositories are scanned, which engines run, how often, and the
pull-request check settings. See [Scan policy](code-security/policy.md) for
every field.

### `rules` — your own posture rules

Your own CSPM detections, plus retunes of the built-in ones — see
[Custom Posture Rules](custom-rules.md) for the full contract. Two independent
lists, at least one non-empty:

| List | Entries |
|---|---|
| `rules` | Your own rules. Required per rule: `id` (must start with `custom-`), `resource_type`, `finding_class` (`misconfig` or `public_exposure`), `severity`, `title`, `detect` (a D&R detection block). Optional: `name`, `subject_path`, `criticality_mult`, `meta`. |
| `overrides` | `{rule_id, disabled?, severity?}` — retunes a built-in or custom rule for this organization only. An override that sets neither field is rejected. |

Every `detect` block is compiled on the real detection engine when you save, so a
rule that could never run is rejected while you can still read the error. Rules
use a [closed operator
allowlist](custom-rules.md#the-operator-allowlist), and per-organization bounds
apply (200 rules, 25 per resource type, 1000 overrides, 512 KiB composed).

### `agent_vulnerabilities` — vulnerabilities on endpoints

Matches the packages your sensors report against known CVEs and records
`vulnerability` findings: `HIGH` and above, plus any CVE in the CISA Known
Exploited Vulnerabilities catalog. Off until you create the record, whose body has
no settings: `{"policy_type": "agent_vulnerabilities", "agent_vulnerabilities": {}}`.
It needs two things:

- **At least one enabled provider connection.** Without one, nothing is matched.
- **A recent package inventory.** The policy does not ask sensors for one. It uses
  the `os_packages` reports of the last 48 hours, which the
  [Vulnerability Reporting](../5-integrations/extensions/limacharlie/vulnerability-reporting.md)
  extension collects daily by default.

Matching happens at two times:

- **When a sensor's package list is new or has changed.** Cloud Security checks that
  sensor, usually within 15 minutes of receiving the list. When many lists
  change at once, some take longer. The findings show after the security graph's
  next update: a few minutes for most organizations, longer for very large ones.
- **About once a day, for every sensor.** This finds CVEs published since the last
  check. It runs after a connection's collection, at most once every 24 hours per
  organization.

```bash
cat > endpoint-vulns.json <<EOF
{"policy_type": "agent_vulnerabilities", "agent_vulnerabilities": {}}
EOF

limacharlie hive set --hive-name cloudsec_policy --key endpoint-vulns \
  --oid $OID --input-file endpoint-vulns.json --enabled
```

The record's `enabled` flag is the only switch. Any key inside the body is
rejected when you save.

### `vex`: vulnerabilities that do not affect you

A scanner reports a CVE because a vulnerable package is present. Sometimes the CVE
cannot be exploited in your product, for example because the vulnerable code never
runs. A `vex` record says so in [OpenVEX](https://openvex.dev/), a standard format,
with an author and a reason. The matching findings move to the resolution
`not_affected`. They stay in Cloud Security with the statement as evidence, and
reopen when you remove the statement.

Use `vex` for "this CVE does not apply". To accept a real risk for a while, use
[a disposition](findings.md#dispositions) or a `suppression` policy.

```bash
cat > vex.yaml <<'EOF'
policy_type: vex
vex:
  documents:
    - name: lodash-template
      format: openvex
      document: |
        {
          "@context": "https://openvex.dev/ns/v0.2.0",
          "@id": "https://example.com/vex/2026-001",
          "author": "security@example.com",
          "timestamp": "2026-12-01T00:00:00Z",
          "version": 1,
          "statements": [
            {
              "vulnerability": {"name": "CVE-2021-23337"},
              "products": [
                {"@id": "pkg:npm/lodash"}
              ],
              "status": "not_affected",
              "justification": "vulnerable_code_not_in_execute_path",
              "impact_statement": "None of our code calls the template function."
            }
          ]
        }
EOF

limacharlie hive set --hive-name cloudsec_policy --key vex-lodash \
  --oid $OID --input-file vex.yaml --enabled
```

| Field | Meaning |
|---|---|
| `documents` | The VEX documents, from 1 to 64 per record. Statements from all your enabled `vex` records are combined, up to 25,000 per organization. |
| `documents[].name` | Optional label, unique in the record. |
| `documents[].format` | `openvex`, or leave it out. CSAF is rejected when you save. |
| `documents[].document` | The OpenVEX document as JSON text, up to 512 KiB. The whole record can hold 1 MiB. |

How statements apply:

- **Each statement needs a vulnerability, a product, a status and an author.** The
  author can be set on the document. A statement that lacks one of them is ignored.
- **Only `not_affected` changes a finding's resolution.** `affected`, `fixed` and
  `under_investigation` show on the finding as a note.
- **A statement applies to every finding with that CVE and product**, in the whole
  organization, not to one finding. To limit it to one resource, use the resource's
  URN as the product and list the package under that product's `subcomponents`.
- **The product must match exactly.** Use the package name as it appears on the
  finding, a package URL (purl), or a resource URN. The version in a purl is
  ignored. A purl does not match a finding that only has a package name. Operating
  system packages in container images have no purl, so use the package name there.
- **A finding that covers several resources or packages** is resolved only when
  statements cover all of them. Otherwise it stays open for the rest.
- **The newest statement wins** when several cover the same CVE and product.
- **Your own triage wins.** A finding that a person or a `suppression` policy already
  resolved keeps that resolution.

The save checks that the document is valid JSON within the size limit. It does not
check that it is OpenVEX. A JSON document that is not OpenVEX saves without an error
and has no effect.

Changes take about 5 to 10 minutes to reach the findings. In the console, use the
**VEX** tab of **Policies**, or choose **Mark not affected (VEX)…** on a finding to
have the statement written for you.

### `sla` — remediation due dates

The organization's remediation clock: how long a finding may stay open before it
is late. See [Remediation SLAs](remediation-sla.md).

| Field | Meaning |
|---|---|
| `default_due_days` | Per-severity fallback (`CRITICAL` … `INFO`), applied when no rule matched. |
| `rules` | Ordered `{name, match, due_days}` clauses, **first match wins**. `match` accepts `severity`, `finding_class`, `rule`, `account`, `owner`; an empty `match` is a deliberate catch-all. `due_days: 0` is an **exemption** (no due date, scan stops), not "due immediately". |

There is **no default SLA**: with no `sla` record every finding reads `none` and
nothing is ever breached.

## cloudsec_query

A saved graph query, shared org-wide:

```json
{
  "version": 1,
  "name": "Exposed VMs reaching sensitive data",
  "description": "Weekly review lens",
  "query": {"text": "..."},
  "project": "rows",
  "tags": ["weekly"]
}
```

`query` takes **exactly one** of `named` (a query-pack reference), `text`, or
`ast` (the raw DSL) — setting none or more than one is rejected. The other
fields draw on closed sets: `version` accepts `0` (unset) or `1`, both meaning
the shape documented here; `project` is `rows` (table) or `graph` (canvas),
defaulting to `rows`; the optional `ui` hint takes `view` (`table` or `graph`)
and `columns`. The query appears in the
[Query console and as a pinnable lens on the Attack Surface page](graph.md#graph-queries).

### Scheduled queries — any saved query as a detection source

The `schedule` block turns a saved query into a live detection source, with no
new rule syntax:

```json
{
  "version": 1,
  "name": "Exposed VMs reaching sensitive data",
  "query": {"text": "..."},
  "schedule": {"scheduled": true, "interval": "1h"}
}
```

| Field | Meaning |
|---|---|
| `scheduled` | Activates evaluation. The record must also be **enabled** — a disabled record is never a live detection source. |
| `interval` | Cadence as a Go duration (`"1h"`, `"24h"`); minimum **5m**. |
| `cron` | A 5-field cron expression, with optional `timezone` (IANA name). |
| `emit_suppressed` | Emit matches for anchors your `suppression` policy suppressed. Default `false` (suppressed anchors stay silent). Only meaningful with `scheduled: true`. |

Set **at most one** of `interval` or `cron`. With neither, the query is evaluated
after each projection cycle — the default and usually the right choice, since it
fires as soon as the estate actually changes.

Evaluation follows the same lifecycle symmetry as findings: `cloud_query.match`
is emitted once per **new** anchor entering the match set, `cloud_query.resolved`
once per anchor leaving it — so a re-evaluation that changed nothing emits
nothing. These events flow through the same `emission` policy gate as every
other Cloud Security event.

!!! note "Two budgets protect the loop"
    An org runs at most **25** scheduled queries per pass (excess is skipped in
    deterministic query-name order, not silently dropped). A single query whose
    match set exceeds **1,000** anchors is *over budget*: it emits one
    `cloud_query.overbudget` instead of a match flood, and per-anchor tracking
    pauses until it comes back under the cap. Scope a scheduled query so its
    result set is a worklist, not a table dump.

The `detection` block is still **reserved**: it is validated for shape so
infrastructure-as-code written today keeps working, but nothing consumes it yet.

## cloudsec_code_rule

One Semgrep/Opengrep rule file per record, stored as JSON — `{"rules": [ ... ]}`,
exactly what the YAML `rules:` document parses to — holding up to 100 rules in at
most 256 KB. Code scanning's static analysis runs **exactly the enabled records**.

LimaCharlie's default rules are installed here, one rule per record, when the
organization subscribes to `ext-cloud-security`. They are ordinary records: edit,
disable or delete any of them, and use **Restore defaults** (or the extension's
`restore_default_code_rules` action) to bring them back. A YAML rule file can be
saved as-is:

```bash
limacharlie hive set --hive-name cloudsec_code_rule --key acme.python.my-rule \
    --input-file my-rule.yaml --enabled
```

The rule format, what a save validates, the per-organization limits (5,000
enabled rules, 20 MB) and how a rule that fails to load is reported are in
[Code rules](code-security/code-rules.md).

## Previewing policies

Two read-only, `cloudsec.get`-gated aids make policy authoring safe — both are
in the console policy editors, on the API, and on the CLI
(`limacharlie cloudsec simulate` / `limacharlie cloudsec policy`):

- **Simulate** evaluates an in-progress matcher against your real data before you
  save. A resource matcher (classification / coverage / exclusions) is previewed
  against stored inventory; a suppression matcher is previewed against open
  findings. The result is a match count plus a bounded sample.
- **Vocabulary & autocomplete** feed the editors the closed vocabularies
  (resource types, providers, tiers, content classes) and live value suggestions
  drawn from your estate's actual accounts and names.

See the [API Reference](api-reference.md#policy-authoring-simulate-vocabulary)
for the underlying routes.
