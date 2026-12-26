# Compliance

Cloud Security evaluates compliance frameworks continuously against the live
estate. Controls combine observed configuration, findings and, where required,
scoped manual evidence. A finding can prove a violation even when collection is
partial. A clean result receives credit only after the required collection and
assessment finish against the current connection settings. A report is an
assessment of that evidence, not certification of the entire framework.

## The report

```bash
# Whole-estate assessment against a framework (default: cis-gcp).
limacharlie cloudsec compliance report --framework cis-gcp

# Which frameworks are available?
limacharlie cloudsec compliance frameworks
```

Twenty frameworks ship today: `cis-aws`, `cis-azure`, `cis-oci-v3-1`,
`cis-gcp` (the default), `cis-gcp-v5`, `cis-m365`, `cis-m365-v7`, `cis-eks-v1-8`,
`cis-gke-v1-9`, `cis-aks-v1-8`, `soc2`, `pci-dss`, `hipaa`, `iso-27001`,
`nist-csf`, `nist-ai-rmf`, `owasp-llm`, `owasp-top10`,
`cis-supply-chain`, and `pqc-readiness` (the NSA's post-quantum readiness
actions and CNSA 2.0; see [Post-Quantum Readiness](pqc-readiness.md#the-pqc-readiness-compliance-framework)). `nist-ai-rmf`
and `owasp-llm` are AI frameworks: they assess the OpenAI and Anthropic estate
connected through the [AI providers](providers.md#ai-security-aispm).
`owasp-top10` (OWASP Top 10:2021, mapped by CWE) and `cis-supply-chain` (the CIS
Software Supply Chain Security Guide's *Source Code* and *Dependencies*
sections) use [Code Security](code-security/results.md#compliance), GitHub
configuration and manual evidence, and apply to connected GitHub organizations.
The Supply Chain dependency scanner checks combine observed settings across active
GitHub repositories with code-scan observations under your selected policy. They
do not certify complete software composition analysis across every repository.
OWASP A06/A08 and CIS Supply Chain 3.1.1 can FAIL from observed code findings;
their clean assessment currently remains unverified because the required code
evaluation completion evidence is unavailable.
The set grows over time, so `limacharlie cloudsec compliance frameworks`
(`GET /compliance/frameworks`) — which carries each framework's `id`, `name`,
`version`, and control counts — is the source of truth for valid
`--framework` values.

### CIS benchmark versions

Two CIS benchmarks ship in two versions, side by side. Each version is its own
framework id, so an assignment or report on the older id keeps working
unchanged, and you move to the newer one when you are ready:

| Framework | Benchmark | Controls |
|---|---|---|
| `cis-gcp` | CIS Google Cloud Platform Foundation Benchmark (v2.0 subset) | 21 |
| `cis-gcp-v5` | CIS Google Cloud Platform Foundation Benchmark v5.0.0 | 93: 76 automated, 8 partly automated, 9 manual |
| `cis-m365` | CIS Microsoft 365 Foundations Benchmark (v4.0 subset) | 26 |
| `cis-m365-v7` | CIS Microsoft 365 Foundations Benchmark v7.0.0 | 160: 143 automated, 17 manual |

The newer catalogs include every benchmark control; collection support and
manual requirements still determine which controls can be assessed. Each control
carries its CIS recommendation number (`external_id`, for example `5.1.2.3`) with a title and a
description of what LimaCharlie checks, written by LimaCharlie. The benchmark
text itself is published by CIS at
[cisecurity.org](https://www.cisecurity.org/cis-benchmarks).

- **`cis-gcp-v5`** reads project and organization configuration (IAM, logging and
  alerting, networking, compute, Cloud SQL, storage, BigQuery). Several of these
  reads need optional roles or APIs on the service account; without them, the
  controls they feed report NOT_ASSESSED and name the missing read. See
  [Google Cloud provider setup](provider-setup/gcp.md). A partly automated control
  can FAIL from what LimaCharlie reads, but a PASS also needs your
  [attestation](#attest-a-manual-control), so without one it reports NOT_ASSESSED.
- **`cis-m365-v7`** covers Entra ID, Exchange Online, Defender for Office 365,
  Purview, SharePoint and OneDrive, Teams, Intune, Microsoft Forms and
  Power BI / Fabric. It applies to a tenant connected as an
  [`entra` provider](provider-setup/entra.md). Its Microsoft Graph reads work with
  either credential type. Exchange Online, Defender for Office 365, Purview and
  the SharePoint advanced settings need the connection's
  [certificate mode](provider-setup/entra.md#authentication-modes). The Entra half of
  an `azure` connection reads the Microsoft Graph settings only; Exchange Online,
  Purview, Teams and Power BI / Fabric are read through an `entra` connection.
- **`cis-m365`** (v4.0) covers a benchmark selection. Its Entra checks apply to
  an `entra` provider or the Entra half of an `azure` connection. An `entra`
  connection also supplies the named v7 reads reused by legacy checks: password
  expiration, common attachment filtering, unified audit logging, privileged-role
  access review definitions, SharePoint external sharing and Teams anonymous
  meetings. The non-Graph reads need certificate mode as described above. This
  reuse does not assess every control in those admin centers or change an
  assignment to the v7 benchmark.

### CIS Oracle Cloud Infrastructure benchmark

| Framework | Benchmark | Connection | Controls |
|---|---|---|---|
| `cis-oci-v3-1` | CIS Oracle Cloud Infrastructure Foundations Benchmark v3.1.0 | `oci` | 54: 44 automated, 6 partly automated, 4 manual |

It lists every recommendation of the benchmark, across identity, networking,
compute, logging and monitoring, storage and asset management. Audit log
retention and API Gateway route authentication cannot be read with a read-only
policy, so they do not PASS without your [attestation](#attest-a-manual-control). CIS 1.16 (credentials
unused for 45 days) needs the connection's optional audit statement to PASS;
without it, it is NOT_ASSESSED unless a check FAILs it.
OCI findings carry the compartment of their resource as their account, so a
scoped assignment's `account_glob` names compartments (the tenancy OCID is the
root compartment only). See
[Oracle Cloud](provider-setup/oci.md#findings-are-scoped-per-compartment).

### CIS Kubernetes benchmarks

Three frameworks cover managed Kubernetes clusters. Each applies to the cloud
connection that owns the cluster.

| Framework | Benchmark | Connection | Controls |
|---|---|---|---|
| `cis-eks-v1-8` | CIS Amazon EKS Benchmark v1.8.0 | `aws` | 50: 4 partly automated, 46 manual |
| `cis-gke-v1-9` | CIS Google Kubernetes Engine Benchmark v1.9.0 | `gcp` | 57: 19 automated, 4 partly automated, 34 manual |
| `cis-aks-v1-8` | CIS Azure Kubernetes Service Benchmark v1.8 | `azure` | 51: 9 partly automated, 42 manual |

They list every control of the benchmark. LimaCharlie grades the ones it can read
from cluster configuration, such as audit logging, private endpoint, network
policy and Secrets encryption. Controls that need a shell on a worker node, such as
kubelet file ownership, are manual. They report NOT_ASSESSED until you
[attest](#attest-a-manual-control).

!!! note "Licence-gated Microsoft 365 controls"
    37 `cis-m365-v7` controls grade a feature that exists only with a specific
    Microsoft licence: Entra ID P1 or P2, Entra ID Governance, Intune, Defender for
    Office 365 Plan 1 or 2, Safe Documents, Customer Lockbox, or Purview
    Communications DLP. LimaCharlie reads the tenant's licences. When a tenant does
    not hold the licence a control needs, that control reports **NOT_ASSESSED** and
    its reason names the licence, for example `no licence was observed for the
    feature this control grades: Microsoft Entra ID P1`. It never reports PASS
    for a feature the tenant cannot turn on. It does not report FAIL either,
    because the fix is a purchase, not a setting.

The report is per-control, and each control lands in one of four states:

- **PASS** — every required input was read, the relevant detectors completed,
  no open finding proves a violation, and any required manual evidence is valid
  for the assessed scope.
- **FAIL** — one or more open findings prove it; their `finding_id`s are
  attached as evidence.
- **NOT_ASSESSED** — evidence is missing or unverified. This includes unread,
  denied, capped or stale collection; changed connection settings awaiting a
  successful collection; incomplete assessment; and manual requirements without
  valid scoped evidence. A partly automated control can FAIL from observed
  counterevidence, but needs its manual requirements satisfied to PASS. A control
  also lands here when the detection that would have decided it never ran —
  including when a [`rules` policy](custom-rules.md#compliance-interaction) has **disabled every
  rule the control relies on** and it has no other basis to be graded from. A
  zero-violation result from a detector that did not run is not evidence of
  compliance, so it is never reported as a PASS.
- **NOT_APPLICABLE** — complete observation proves that the control has no
  eligible resources in this scope, or authoritative connection inventory proves
  its provider is absent. A newly connected, unread or failed provider is
  **NOT_ASSESSED**, even if no resources have been inventoried yet.

A framework scoped to a single cloud assesses only that cloud's findings —
`cis-aws` looks at AWS findings, `cis-gcp` at GCP. A framework with no
eligible resources comes back **NOT_APPLICABLE** only when absence is established,
so an unread estate never reads as compliant.

### How the score is computed

The report's summary carries `passed`, `failed`, `not_assessed`,
`not_applicable`, `total`, `score`, and `applicable`. The score is the share of
**assessable** controls that pass:

```text
score = passed / (passed + failed) × 100
```

Only PASS and FAIL are assessable. NOT_ASSESSED and NOT_APPLICABLE controls are
excluded from the denominator entirely, so a manual control you have not
attested does not drag the number down, and a framework you are only partly in
scope for is not penalized for the parts that do not apply.

!!! warning "No assessable controls means `applicable: false`, not 100%"
    When nothing in the framework is assessable against your estate, the report
    comes back with `applicable: false` and a `score` of **0** — never a
    vacuous 100. Read `applicable` before reading `score`: a 0 with
    `applicable: false` means "we could not assess this", not "you failed
    everything".

!!! note "FAIL evidence is capped per control"
    A failing control attaches at most **25** proving `finding_id`s in the JSON
    report, while `evidence_count` reports the true total — so a control with
    900 violations shows 25 examples and `evidence_count: 900`. The CSV export
    raises the cap to 2,000 ids per control for auditors who need the fuller
    list; use the [findings API](findings.md) itself when you need all of them.

### Auditor export

For auditors, the same report exports as CSV — one row per control including
the evidence finding ids — via the API's `?format=csv`
(see [Automation & IaC](automation.md#csv-export)).

## Scoped assignments

A whole-estate score is often the wrong altitude: production must meet the
bar, the sandbox does not. A `compliance`-typed `cloudsec_policy` record
creates a **named, scoped assignment** — a framework evaluated over a subset
of the estate:

```bash
cat > prod-cis.json <<EOF
{
  "policy_type": "compliance",
  "compliance": {
    "framework_id": "cis-gcp",
    "description": "Production accounts only",
    "scope": [
      {"account_glob": ["proj-prod-*"]}
    ]
  }
}
EOF

limacharlie hive set --hive-name cloudsec_policy --key prod-cis \
  --oid $OID --input-file prod-cis.json --enabled
```

Scope matchers support `account_contains`, `account_glob`, `name_contains`,
and `name_glob` (globs use the shared dialect, including leading-`!`
negation — see [Glob syntax](configuration.md#glob-syntax)); an empty scope
means the whole estate. A finding with no account passes every account scope:
for example, an OCI finding about an external principal's access has no
compartment, so every compartment-scoped assignment includes it.

List assignments (each with its own scoped score) and evaluate one:

```bash
limacharlie cloudsec compliance assignments
limacharlie cloudsec compliance report --assignment prod-cis
```

When `--assignment` is set, its framework is used and `--framework` is
ignored.

## Saved runs

`compliance report` shows the estate as it is now and keeps nothing. A **run**
is the same assessment, saved. Use runs when you need to show an auditor what
was true on a date, or when a control needs an
[attestation](#attest-a-manual-control): only runs read attestations.

```bash
# Assess the whole estate now and save the result.
limacharlie cloudsec compliance run --framework cis-eks-v1-8

# Or assess a scoped assignment. Its own framework is used.
limacharlie cloudsec compliance run --assignment prod-cis --run-id 2027-Q1
```

A run cannot be changed after it is saved. Each call without `--run-id` does a
full assessment and saves a new run. With `--run-id`, calling again with the same
id returns the saved run, which makes a retry safe. The call is refused if that id
already belongs to a different framework or scope.

List the runs, then read one with the result of every control:

```bash
limacharlie cloudsec compliance runs --framework cis-eks-v1-8
limacharlie cloudsec compliance runs --assignment prod-cis --framework cis-gcp
limacharlie cloudsec compliance runs --run-id <RUN_ID>
```

!!! warning "Pass `--framework` together with `--assignment`"
    `compliance run` takes the framework from the assignment. `runs`,
    `attestations` and `attest` default to `cis-gcp` instead. If you pass only
    `--assignment` and it uses another framework, `runs` and `attestations`
    return an empty list, not an error.

In a run's summary, read `applicable` first, then `score` together with
`coverage`. `coverage` is the percentage of relevant controls that were graded.
`low_coverage: true` means that it is under half, so the score covers little of
the framework.

### What changed between runs

`compliance events` lists the control results that changed from one run to the
next, newest first:

```bash
limacharlie cloudsec compliance events --assignment prod-cis --days 30
```

An event is written when a control's status or its evidence changes, so a control
that stays PASS adds nothing. The first run of a framework writes one event per
control. An empty list means that nothing changed between saved runs, or that no
run was saved in the period. Events are listed for one assignment, or for
whole-estate runs when you leave out `--assignment`. There is no framework filter.
`--days` defaults to 90 and `--limit` to 200. A value over 3650 days or 1000
events is ignored and the default applies.

### Export a run

```bash
limacharlie cloudsec compliance export --run-id <RUN_ID> --format csv -o run.csv
```

| Format | Content |
|---|---|
| `json` (default) | The whole run: its metadata, summary, and every control with its evidence. |
| `csv` | One row per control: verdict, basis, coverage, reason, counts and the evidence finding ids. |
| `pdf` | A one-page summary with one line per control. A large framework does not fit on the page, so give an auditor the CSV or JSON as well. `--brand` sets the heading. |

The export reads the saved run, not the live estate, so exporting the same run
later gives the same content.

## Attest a manual control

Some controls need a human answer, for example whether someone reviews the audit
logs. An **attestation** records that answer: the outcome, the reason, who gave it
and how long it is valid. It applies to manual controls and to the manual part of
a partly automated control. It never hides a problem: when an open finding proves
a violation, the control stays FAIL whatever you attest.

Attestations count in [saved runs](#saved-runs) only. `compliance report`,
`GET /compliance` and the assignment scores do not read them, so a control you
attested still shows NOT_ASSESSED there.

1. **Find the control key.** Save a run and list the controls without a verdict.
   Use the `key` field. In some frameworks it differs from `id`.

    ```bash
    limacharlie cloudsec compliance run --framework cis-eks-v1-8 \
      --filter "report.controls[?status=='NOT_ASSESSED'].[key, title]"
    ```

2. **Write the attestation** to a file, here `attestation.json`:

    ```json
    {
      "id": "eks-audit-logs-reviewed",
      "revision": 1,
      "control_key": "cis-eks-v1-8-2.1.2",
      "outcome": "pass",
      "rationale": "Audit logs go to our log archive. The platform team reviews them every week.",
      "evidence_refs": ["https://wiki.example.com/eks-audit-log-review"],
      "effective_at": "2026-12-01T00:00:00Z",
      "approved_at": "2026-12-01T00:00:00Z",
      "expires_at": "2027-12-01T00:00:00Z"
    }
    ```

3. **Send it**, with the same framework, and the same assignment if you use one:

    ```bash
    limacharlie cloudsec compliance attest --framework cis-eks-v1-8 \
      --input-file attestation.json
    ```

4. **Save a new run.** The control now passes, and its `basis` is
   `manual_attestation`.

    ```bash
    limacharlie cloudsec compliance run --framework cis-eks-v1-8
    ```

| Field | Required | Meaning |
|---|---|---|
| `id` | Yes | Your name for this attestation. Use a different one for each control and assignment. |
| `revision` | Yes | Starts at 1. Only the highest revision of an `id` counts. |
| `control_key` | Yes | The control's `key` in the framework. An unknown key is refused. |
| `outcome` | Yes | `pass`, `fail` or `not_applicable`. |
| `effective_at`, `expires_at` | Yes | The attestation counts from the first time until the second. After it expires, the control goes back to NOT_ASSESSED. |
| `approved_at` | To count | Without it, the attestation is saved but **never counts**. |
| `rationale` | No | Why the outcome is true. Nothing checks this field, but an auditor will read it. |
| `evidence_refs` | No | Links to the proof. Each must start with `https://`, `output://` or `ticket://` and contain no credentials. |
| `requirement_id` | No | Limits the attestation to one requirement of the control. Leave it out to cover all its manual requirements. |
| `compensating_control_ref`, `supersedes_id` | No | References for your own records. They do not change the result. |

LimaCharlie fills in who attested, who approved and when it was created, from the
identity that sent the request. Values you send for these fields are replaced.

**To correct or renew an attestation**, send the same `id` with a higher
`revision`. A saved revision never changes, so the old ones stay as history:

```bash
limacharlie cloudsec compliance attestations --framework cis-eks-v1-8
```

**To revoke it**, run `compliance attest` with the same framework and assignment.
Send the same `id`, a `revision` exactly one higher than the last, and
`revoked_at`. The other fields are copied from the previous revision:

```json
{
  "id": "eks-audit-logs-reviewed",
  "revision": 2,
  "revoked_at": "2027-03-01T00:00:00Z"
}
```

!!! warning "Changing an assignment drops its attestations"
    An attestation is tied to the exact assignment it was written for. Editing
    the assignment's scope or description, or a new version of the framework,
    means that existing attestations no longer count. Write them again after the
    change.

!!! info "Permissions"
    Reading compliance, runs, events and attestations, and exporting a run,
    requires `cloudsec.get`. Saving a run or writing an attestation requires
    `cloudsec.set`. Assignments are Hive policy records, so creating them follows
    the `cloudsec_policy` hive permissions.
