# Cloud Security: API, Infrastructure-as-Code, and Case Automation

This page is the operator reference for automating LimaCharlie Cloud Security: the
public REST API surface, the Hive records that ARE the Infrastructure-as-Code
surface (providers, policies, saved queries), and the D&R recipes that close the
loop between cloud findings and Cases.

## The REST API

All Cloud Security routes live under `https://api.limacharlie.io/v1/cloudsec/{oid}/…`
and appear in the public OpenAPI spec at
[`/openapi`](https://api.limacharlie.io/openapi). Reads require the `cloudsec.get`
permission, finding-triage writes require `cloudsec.set`, and every route requires
the organization to be subscribed to the `ext-cloud-security` extension (a `403`
tells you to subscribe).

The read surface includes: `findings` (risk-ranked worklist with keyset pagination
and server-side filters, including the repeatable `rule_id`), `findings/facets`, `findings/rule-counts` (findings per status for each rule, by `rule_id` or a compliance `framework`), `findings/classes` (the canonical
finding-class enum), `findings/causes` (findings grouped by the object whose single
edit fixes them), `attack-paths` (with the same filter selectors), `chokepoints`
(incl. the principal-exposure metrics), `ciem/public-access`, `ciem/facets`,
`ciem/identities` (the filtered, paginated Access list), `ciem/identity` (the
rollup row of one principal, `?urn=`: counts and posture facets, not its grants), `inventory` (+`inventory/facets`),
`data-security/facets` (+`data-security/stores`), `topology` (server-side estate
aggregates), `compliance` (+`compliance/frameworks`,
`compliance/assignments`), `policy/vocabulary` (the
classification-policy vocabulary), `providers/manifest` (what a provider collects),
`caasm/assets`, `caasm/coverage`, `caasm/policy`, `overview` (incl. the per-tenant
`usage` metering block), `risk-trend`, `changes`, `scan-status`, `free-tier` (the
org's free-tier standing and limits — descriptive, not a gate), `query` (the graph
DSL), and `graph/neighbors`. There is also a multi-org (no `{oid}`)
`fleet/overview` route that rolls risk up across every tenant you manage. Three
read-only preview POSTs help you author policy before you commit it —
`simulate/resources` (test a classification/coverage/exclusion matcher against
stored inventory), `simulate/findings` (test a suppression matcher against open
findings), and `policy/suggest` (live matcher-value autocomplete from the tenant
estate). See the [API Reference](../cloud-security/api-reference.md) for the full
route list and response shapes.

### CSV export

Add `?format=csv` to `findings`, `inventory`, `compliance`, or `query` to stream the
result as a CSV attachment instead of JSON. The server walks the full filtered set
itself (your filter query parameters apply; paging parameters are ignored unless you
set `max_rows`), capped at 100,000 rows with a trailing `#`-comment row as the
truncation notice. To export a larger `findings` or `inventory` set, add `max_rows`
(1 to 100,000): the export stops after about that many rows and ends with a row that
starts with `# next_cursor=<token>`. Repeat the request with the same filters,
`max_rows` and `cursor=<token>` until no such row comes back.

```bash
curl -H "Authorization: Bearer $JWT" \
  "https://api.limacharlie.io/v1/cloudsec/$OID/findings?severity=CRITICAL&severity=HIGH&format=csv" \
  -o findings.csv
```

The compliance CSV carries one row per control including the proving finding ids —
the auditor-facing evidence export.

## Hive is the IaC surface

Cloud Security is configured entirely through Hive records. Anything you can click
in the console you can `limacharlie hive set` — which makes tenant onboarding and
multi-tenant policy management a script, not a UI workflow.

| Hive | Record | Purpose |
|---|---|---|
| `cloudsec_provider` | one per connection | what to collect — one of twenty connectors spanning cloud infra, identity/IdP, SaaS, EDR settings, AI, and LimaCharlie self-inventory (see [Providers](../cloud-security/providers.md) for the full list) |
| `cloudsec_policy` | many, typed by `policy_type` | `classification` (crown jewels), `coverage` (EDR expectation — accepted but not yet evaluated; see the [Configuration reference](../cloud-security/configuration.md)), `emission` (event feed), `exclusions` (resource escape hatch), `suppression` (finding disposition rules), `compliance` (scoped framework assignment), [`rules`](../cloud-security/custom-rules.md) (your own posture detections, plus overrides of the built-in ones), [`sla`](../cloud-security/remediation-sla.md) (remediation due dates), [`code_scanning`](../cloud-security/code-security/policy.md) (what Code Security scans), [`registry_credential`](../cloud-security/code-security/container-registries.md) (pull credentials for private images), [`provenance_trust`](../cloud-security/code-security/containment-setup.md#build-provenance) (image builders you trust), [`response`](../cloud-security/code-security/containment-setup.md#response-playbooks) (response playbooks), `agent_vulnerabilities` (vulnerability findings from the packages your endpoint sensors report), `vex` (vulnerability exceptions as OpenVEX documents) |
| `cloudsec_query` | one per saved query | org-shared saved graph queries (the Query Console library) |
| `cloudsec_code_rule` | one per rule file | the Semgrep/Opengrep static-analysis rules [Code Security](../cloud-security/code-security/code-rules.md) runs. LimaCharlie's defaults are seeded here at subscription and are yours to edit, disable or delete |

!!! note "`limacharlie sync` and Git Sync"
    The `limacharlie sync` command pulls and pushes these hives with
    `--hive-cloudsec-policy`, `--hive-cloudsec-provider`, `--hive-cloudsec-query`
    and `--hive-cloudsec-code-rule`. Put the records under `hives:` in the
    config file, each with `data:` and `usr_mtd:` (set `usr_mtd: {enabled: true}`
    or the record is created disabled), then run
    `limacharlie sync push --config-file cloudsec.yaml --hive-cloudsec-policy`
    with the flags for the hives the file holds. Add `--dry-run` first. Without
    `--force`, a push adds and updates records and never deletes. These flags
    need a CLI release that has them (check `limacharlie sync push --help`).
    The [Git Sync](../5-integrations/extensions/limacharlie/git-sync.md#email-security-cloud-security-and-host-posture)
    extension carries all four hives: turn on their `sync_hives` switches and
    list the files in each tenant's `index.yaml`, and every scheduled pull
    applies them. Leave its `secret` switch off. Provider records hold only
    `hive://secret/` references, so their credentials never go to Git. An
    explicit `limacharlie hive set` call per record, as in the loops below,
    works too.

### Onboarding a tenant (recipe)

```bash
# 1. Subscribe the org to the extension (billing/enable gate).
limacharlie extension subscribe --name ext-cloud-security --oid $OID

# 2. Connect a provider.
cat > provider.json <<EOF
{
  "provider_type": "gcp",
  "gcp_scope": "organizations/123456789",
  "credentials": "hive://secret/gcp-collector-sa",
  "internal_domains": ["acme.com"],
  "sync_now": "onboard-1"
}
EOF
limacharlie hive set --hive-name cloudsec_provider --key ${ORG_CODE}-gcp \
  --oid $OID --input-file provider.json --enabled

# 3. Declare the crown jewels (nothing is sensitive without a policy).
cat > classification.json <<EOF
{
  "policy_type": "classification",
  "classification": {
    "data_stores": [
      {"name_contains": ["customer", "pii"], "classes": ["pii"]}
    ]
  }
}
EOF
limacharlie hive set --hive-name cloudsec_policy --key classification \
  --oid $OID --input-file classification.json --enabled
```

### Connecting an Oracle Cloud tenancy (recipe)

An OCI connection is a provider record plus a secret that holds the PEM private
key of the scanner user's API signing key. Create the secret from the key file,
then the record. The record's secret reference is the only link to the key.

```bash
# 1. The secret: {"private_key": "<PEM>"} (add "passphrase" for an encrypted key).
( set -o pipefail
  jq -n --rawfile k lc-oci.pem '{private_key: $k}' \
    | jq -Rs '{secret: .}' \
    | limacharlie secret set --key oci-scanner --oid $OID --enabled ) \
  && rm -f lc-oci.pem

# 2. The provider record.
cat > oci-provider.json <<EOF
{
  "provider_type": "oci",
  "oci_tenancy_id": "ocid1.tenancy.oc1..<unique-id>",
  "oci_user_id": "ocid1.user.oc1..<unique-id>",
  "oci_fingerprint": "12:34:56:78:9a:bc:de:f0:12:34:56:78:9a:bc:de:f0",
  "oci_region": "us-ashburn-1",
  "credentials": "hive://secret/oci-scanner"
}
EOF
limacharlie hive set --hive-name cloudsec_provider --key ${ORG_CODE}-oci \
  --oid $OID --input-file oci-provider.json --enabled
```

`oci_region` is the tenancy's **home** region. Add `oci_regions` to limit the
regions scanned and `oci_compartment_id` to collect one compartment and the
compartments inside it. The free tier requires `oci_compartment_id` and collects
that one compartment only. The `oci_*` fields are rejected on any other
`provider_type`. The IAM policy and the key format are in
[Oracle Cloud provider setup](../cloud-security/provider-setup/oci.md).

A keyless connection has no API key: set `oci_auth_mode: keyless`,
`oci_domain_url` and `oci_client_id` instead of `oci_user_id` and
`oci_fingerprint`, and store `{"client_secret": "<secret>"}` as the secret. The
identity domain's trust lists the organization ID of each LimaCharlie
organization it admits. See
[Keyless connection](../cloud-security/provider-setup/oci.md#keyless-connection).

### Multi-tenant policy push (recipe)

The same records applied to N organizations is the MSSP fleet-policy story:

```bash
for OID in $(cat tenant-oids.txt); do
  limacharlie hive set --hive-name cloudsec_policy --key classification \
    --oid "$OID" --input-file classification.json --enabled
done
```

### Suppression rules (finding disposition policy)

A `suppression`-typed `cloudsec_policy` record dispositions matching findings
automatically — the "accept this known risk in the sandbox for 90 days" mechanic.
An operator's own disposition always wins, deleting a rule releases exactly its own
findings on the next cycle, and criticals are never auto-suppressed unless a rule's
`max_severity` says `critical` explicitly.

`match` takes four selectors — OR within a selector, AND across them:
`finding_class` (the class enum), `rule` (exact rule ids), `account` (shell globs,
including leading-`!` negation — `"!prod-*"` scopes to every account that is *not*
production), and `urn_prefix` (resource-URN prefixes), with `max_severity` as the
inclusive ceiling.
The record is validated on write and rejected unless every rule has a unique
non-empty `name` (it becomes the disposition actor, `policy:<name>`), at least one
of those four match keys with no empty entries, a well-formed account glob, a
`max_severity` from the severity enum, an `effect.kind` of `accepted` or
`false_positive` — `mitigated` is not a policy's call to make — and a non-empty
`effect.reason`, since an unexplained auto-disposition is unauditable. Rules are
ordered and first match wins.

```json
{
  "policy_type": "suppression",
  "suppression": {
    "rules": [{
      "name": "sandbox-key-age",
      "match": {
        "rule": ["stale-user-managed-sa-key"],
        "account": ["proj-sandbox-*"],
        "max_severity": "high"
      },
      "effect": {
        "kind": "accepted",
        "reason": "sandbox accepted risk (SEC-123)",
        "ttl_days": 90
      }
    }]
  }
}
```

### Saved queries

```json
{
  "version": 1,
  "name": "Exposed VMs reaching sensitive data",
  "query": {"text": "MATCH (t:ComputeInstance {is_sensitive:true})<-[:can_reach]-(s:ComputeInstance) RETURN s, t"},
  "project": "rows",
  "tags": ["weekly"]
}
```

Save it as a `cloudsec_query` record and it appears in every teammate's Query
Console and as a pinnable lens on the Attack Surface page's lens rail.

The `schedule` block is **active**: a record with `schedule.scheduled: true` is
evaluated after each projection cycle — or on an optional cadence, one of
`interval` (a duration of at least `5m`) or `cron` (standard 5-field) — and emits
`cloud_query.match` / `cloud_query.resolved` as anchors enter and leave its
match-set. A scheduled query must be an enabled record, since a disabled one has to
stay inert. Anchors already suppressed by the org's suppression policy do not emit
unless the schedule sets `emit_suppressed`. The `detection` block is still
reserved: it is shape-checked on write, so IaC written today survives the
promote-to-detection phase, but nothing consumes it yet.

## Findings ↔ Cases automation

Cloud findings emit lifecycle events into the organization's own event stream via
the internally-provisioned `cloudsec` webhook adapter: `cloud_finding.created`
(carries the full finding under `finding`), `cloud_finding.closed`
(`{finding_id, fingerprint, finding_class, closed_reason?}`), and `cloud_finding.still_open`
(re-asserted at most once per day for open findings with a linked ticket, carrying
that `ticket` in the payload). D&R rules match these like any event; the Cases
extension actions close the loop.
For richer automation the same stream also carries `cloud_finding.updated` (an
open finding materially changed: a severity move in either direction, the
subject becoming internet-reachable, or one of its CVEs entering CISA KEV)
and the disposition verbs `cloud_finding.resolved` / `.dismissed` /
`.reopened` / `.assigned`, plus `cloud_finding.sla_breached` when a finding
passes the due date an [`sla` policy](../cloud-security/remediation-sla.md)
assigned it. The four disposition verbs cover both human triage and a
`suppression` policy acting on its own: read `actor` to tell them apart (a user id
versus `policy:<rule name>`), and branch on the payload's `resolution` rather than
the verb, since an accepted risk and a fixed one both arrive as `.resolved`.

The console installs these three rules with one click (Settings → Cloud Security →
Cases, an opt-in), or write them yourself:

**Auto-case on high/critical findings** (async, grouped, storm-safe — one case per
rule category per window, and first-sync floods are summarized upstream):

```yaml
detect:
  event: cloud_finding.created
  op: in
  path: event/finding/severity
  values: [CRITICAL, HIGH]
respond:
  - action: extension request
    extension name: ext-cases
    extension action: ingest_detection
    extension request:
      detect_id: "{{ .event.finding.fingerprint }}"
      cat: "cloudsec:{{ .event.finding.rule_id }}"
      source: '{{ "cloudsec" }}'
      detect: event.finding
```

A value without `{{ }}` is a path into the event and keeps its type, so
`detect: event.finding` hands Cases the finding as an object. A value with
`{{ }}` is rendered to text, which is why `{{ .event.finding }}` would arrive as
a string and be refused, and why fixed strings such as `source` are written
`{{ "cloudsec" }}`: a bare `cloudsec` would be read as a path and dropped.

**Resolve the case when the sweep confirms the fix:**

```yaml
detect:
  event: cloud_finding.closed
  op: exists
  path: event/fingerprint
respond:
  - action: extension request
    extension name: ext-cases
    extension action: update_case
    extension request:
      detect_id: "{{ .event.fingerprint }}"
      status: '{{ "resolved" }}'
      note: '{{ "Finding closed: condition no longer detected by sweep" }}'
```

This also resolves the case of an image finding that only fell below the severity
you get events for. To leave that case open, see
[the variant](../cloud-security/automation.md#findings-cases-automation).

**Reopen a case that was closed while the cloud wasn't actually fixed:**

```yaml
detect:
  event: cloud_finding.still_open
  op: exists
  path: event/fingerprint
respond:
  - action: extension request
    extension name: ext-cases
    extension action: update_case
    extension request:
      detect_id: "{{ .event.fingerprint }}"
      reopen_if_closed: true
      note: '{{ "Linked cloud finding is still open, verified by latest sweep" }}'
```

`update_case` resolves the case through the detection index (`detect_id` = the
finding fingerprint), so the rules never need a case number; a finding with no
linked case is a no-op. Cases never close findings — findings are detection truth
and close when the sweep confirms the fix (or via operator/policy disposition).

**Non-Cases shops:** route the same `cloud_finding.*` events to Jira/ServiceNow via
an Output on the `cloudsec` adapter's stream and key your tickets on `fingerprint`
the same way.
