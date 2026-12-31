# Connecting Providers

A provider connection is one `cloudsec_provider` Hive record: a `provider_type`,
the scope to enumerate, and a read-only credential. All collection is agentless.
The credential itself always lives in the [secret](../7-administration/config-hive/secrets.md)
Hive and is referenced by `hive://secret/<name>` from the `credentials` field —
it is never stored inline on the provider record.

Connect a provider in the console at **Cloud Security → Settings → Providers**
(the **Add provider** button), or as code with `limacharlie hive set --hive-name
cloudsec_provider` (see [Getting Started](getting-started.md#2-connect-a-provider)).
Either way, run the [credential test](getting-started.md#test-the-credential-before-saving)
first — it probes every permission a sweep needs and reports exactly which are
missing.

!!! note "Free tier: one scope per connection"
    On the free tier, a connection covers a single AWS account, Google Cloud
    project, Azure subscription or Oracle Cloud compartment, so a Google Cloud
    connection uses `projects/{id}`, not a folder or organization, an AWS
    connection does not use `aws_member_role_name`, and an Oracle Cloud connection
    sets `oci_compartment_id` to one compartment. Fan-out across an AWS
    Organization, a Google Cloud organization or folder, several Azure
    subscriptions or a whole Oracle Cloud tenancy needs a paid plan.
    A connection that names one Azure subscription, or an AWS role in a single
    account, syncs just that scope even if the credential can see more; a
    connection scoped to a Google Cloud organization or folder is refused.
    The free tier also limits user accounts, resources and connections across the
    organization. See [free tier and limits](free-tier.md).

## The twenty connectors

| `provider_type` | Surface | Scope field(s) | Credential (JSON stored in the secret) |
|---|---|---|---|
| [`gcp`](provider-setup/gcp.md) | Cloud infra | `gcp_scope` (`projects/{id}`, `folders/{id}`, or `organizations/{id}`) | Service-account key JSON |
| [`aws`](provider-setup/aws.md) | Cloud infra | `aws_role_arn` (+ `aws_external_id`, `aws_regions`, `aws_member_role_name`, `aws_role_session_name`) | `{"access_key_id": "...", "secret_access_key": "..."}` (the key that assumes the role) |
| [`azure`](provider-setup/azure.md) | Cloud infra | `azure_tenant_id` + `azure_subscription_id` (+ `azure_client_id`) | `{"client_secret": "...", "client_id": "..."}` |
| [`oci`](provider-setup/oci.md) | Cloud infra | `oci_tenancy_id` + `oci_region` + (API key) `oci_user_id` + `oci_fingerprint` or (keyless) `oci_auth_mode` + `oci_domain_url` + `oci_client_id` (+ `oci_regions`, `oci_compartment_id`) | `{"private_key": "-----BEGIN...", "passphrase": "..."}` (API signing key), or keyless: `oci_auth_mode: keyless` + `oci_domain_url` + `oci_client_id` with `{"client_secret": "..."}` |
| [`okta`](provider-setup/okta.md) | Identity | `okta_org_url` | `{"api_token": "..."}` (SSWS) or an API Services app |
| [`entra`](provider-setup/entra.md) | Identity | `entra_tenant_id` (+ `entra_client_id`, `entra_audit_name`) | `{"client_secret": "..."}` (service principal) |
| [`google_workspace`](provider-setup/google-workspace.md) | Identity | `workspace_customer_id` | SA key with domain-wide delegation + `admin_email` |
| [`1password`](provider-setup/onepassword.md) | Identity | `onepassword_scim_url` | `{"scim_url": "...", "scim_token": "..."}` |
| [`auth0`](provider-setup/auth0.md) | Identity | `auth0_domain` | `{"client_id": "...", "client_secret": "..."}` (M2M) |
| [`cloudflare`](provider-setup/cloudflare.md) | SaaS | `cloudflare_account_id` | `{"api_token": "...", "user_api_token": "..."}` |
| [`servicenow`](provider-setup/servicenow.md) | SaaS | `servicenow_instance` | `{"client_id": "...", "client_secret": "..."}` (OAuth), or `{"username": "...", "password": "..."}` |
| [`sap_btp`](provider-setup/sap-btp.md) | SaaS | `sap_btp_global_account` | `{"cis": {...}, "global_account": {...}, "subaccounts": [{...}]}` (what SAP issues, unchanged) |
| [`crowdstrike`](provider-setup/crowdstrike.md) | EDR settings | `crowdstrike_cloud` + `crowdstrike_cid` | `{"client_id": "...", "client_secret": "..."}` (API client) |
| [`sentinelone`](provider-setup/sentinelone.md) | EDR settings | `sentinelone_console` | `{"api_token": "..."}` (service user) |
| [`github`](provider-setup/github.md) | SaaS | `github_org` + `github_app_id` + `github_installation_id` | `{"private_key": "-----BEGIN..."}` (GitHub App) |
| [`gitlab`](provider-setup/gitlab.md) | Source control | `gitlab_namespace` (+ `gitlab_base_url` for self-managed) | `{"token": "glpat-..."}` (access token) |
| [`bitbucket`](provider-setup/bitbucket.md) | Source control | `bitbucket_workspace` | `{"token": "ATATT3..."}` (Atlassian API token) |
| [`openai`](provider-setup/openai.md) | AI | *(optional `openai_org_id`)* | `{"admin_api_key": "sk-admin-..."}` |
| [`anthropic`](provider-setup/anthropic.md) | AI | *(optional `anthropic_org_uuid`)* | `{"admin_api_key": "sk-ant-admin01-..."}` (+ optional compliance key) |
| [`limacharlie`](provider-setup/limacharlie.md) | LimaCharlie | one of `limacharlie_oid` or `limacharlie_uid` | `{"api_key": "..."}` |

Every record also accepts the shared fields common to all providers —
`internal_domains`, `sync_now`, `refresh`, and `feed_subscription` — documented
in [Configuration](configuration.md#cloudsec_provider).

## Cloud infrastructure

### Google Cloud (`gcp`)

**Setup guide:** [step-by-step onboarding](provider-setup/gcp.md).

Set `gcp_scope` to a single project (`projects/{id}`), a folder
(`folders/{id}`), or a whole organization (`organizations/{id}`); the collector
enumerates every project in scope. The credential is a service-account key JSON
with read-only roles across the resource surface (compute, storage, IAM,
networking, KMS, BigQuery, Cloud SQL, Secret Manager, Pub/Sub, …). The test
report names any missing role.

### AWS (`aws`)

**Setup guide:** [step-by-step onboarding](provider-setup/aws.md).

The collector assumes a read-only IAM role you designate in `aws_role_arn`,
using an `aws_external_id` for the confused-deputy guard. For a single account
that is all that's needed. For an **AWS Organization**, the collector chains from
the management role into each member account, assuming the role *named* by
`aws_member_role_name` in every member (defaults to the role name parsed from
`aws_role_arn` — the common StackSet pattern, e.g.
`OrganizationAccountAccessRole`). By default every enabled region is
scanned; `aws_regions` is optional and limits scanning on purpose. For the
core inventory collectors, regions and services that your organization's SCPs
deny are skipped automatically and listed as blocked. Other collectors still
try every region; set `aws_regions` to the allowed regions to avoid their
refusals (see
[Organization policies that block reads](provider-setup/aws.md#organization-policies-that-block-reads)).
The secret is required. It holds the access key that assumes the role (see
[Create the credentials secret](provider-setup/aws.md#create-the-credentials-secret)). CloudTrail shows `lc-<your
organization ID>` as the role session name on each assume; set the optional
`aws_role_session_name` to use your own (see
[Name shown in your CloudTrail logs](provider-setup/aws.md#name-shown-in-your-cloudtrail-logs)).

### Azure (`azure`)

**Setup guide:** [step-by-step onboarding](provider-setup/azure.md).

Set `azure_tenant_id` and `azure_subscription_id`, and the app-registration
(service-principal) client id in `azure_client_id`. The credential secret carries
the client secret: `{"client_secret": "..."}`. For an Entra directory with **no**
Azure infrastructure to enumerate, use the standalone `entra` provider instead.
For a tenant in GCC High or DoD, also set `microsoft_cloud`; see
[Microsoft US Government clouds](provider-setup/microsoft-government-clouds.md).

### Oracle Cloud (`oci`)

**Setup guide:** [step-by-step onboarding](provider-setup/oci.md).

Set `oci_tenancy_id`, the scanner user's `oci_user_id`, the API key's
`oci_fingerprint` and the tenancy's **home** region in `oci_region`. The
credential secret carries the private half of the API signing key:
`{"private_key": "-----BEGIN...", "passphrase": "..."}`, with `passphrase` only
for an encrypted key. By default the whole tenancy is collected in every
subscribed region. `oci_regions` limits the regions and `oci_compartment_id`
limits collection to one compartment. A free-tier connection must name one
compartment. The policy is read-only and never grants secret values, object
contents, database wallets or kubeconfigs. A keyless connection
(`oci_auth_mode: keyless`) needs no API key: it sets `oci_domain_url` and
`oci_client_id`, and its secret is `{"client_secret": "..."}`. See
[Keyless connection](provider-setup/oci.md#keyless-connection).

## Identity providers

Identity providers ingest a directory — users, groups, and app assignments —
into the identity graph rather than cloud infrastructure. Most of them unify
with cloud IAM principals **by email**, which is what makes cross-surface CIEM
("this Workspace user has admin on that GCP bucket") possible. The exception is
[Auth0](#auth0-auth0), which keys identities per connection instead — see its
section below.

### Okta (`okta`)

**Setup guide:** [step-by-step onboarding](provider-setup/okta.md).

Set `okta_org_url` to the org base URL (e.g. `https://acme.okta.com`). The
credential is either a user-owned SSWS token (`{"api_token": "..."}`) or an API
Services app using client credentials (`{"client_id": "...", "private_key":
"..."}` or `client_secret`), which is the recommended, non-user-bound option.

### Microsoft Entra ID (`entra`)

**Setup guide:** [step-by-step onboarding](provider-setup/entra.md).

A standalone directory-only connection for organizations that have M365/Entra
but no Azure subscription to enumerate. Set `entra_tenant_id` and the
app-registration client id in `entra_client_id`; the client secret goes in the
credential secret. It collects users, groups, service principals, and
conditional-access posture. If you also run an `azure` connection for the same
tenant, the Azure connection defers its directory collection to the standalone
`entra` record so the directory is never collected twice. A GCC, GCC High or DoD
tenant sets `microsoft_cloud`; see
[Microsoft US Government clouds](provider-setup/microsoft-government-clouds.md).
The optional `entra_audit_name` sets the name the connection shows in your
Microsoft 365 audit logs and on its certificate; see
[Name shown in your audit logs](provider-setup/entra.md#name-shown-in-your-audit-logs).

### Google Workspace (`google_workspace`)

**Setup guide:** [step-by-step onboarding](provider-setup/google-workspace.md).

Set `workspace_customer_id` to `my_customer` (the delegated super-admin's own
account, the common case) or an explicit customer id. The credential is a GCP
service-account key with **domain-wide delegation**, plus the super-admin subject
to impersonate; store it as `{"service_account_json": "...", "admin_email":
"admin@acme.com"}`. It ingests users, groups, membership, and managed devices,
unifying by email with the GCP IAM principals it references.

### 1Password (`1password`)

**Setup guide:** [step-by-step onboarding](provider-setup/onepassword.md).

Set `onepassword_scim_url` to the account's SCIM bridge URL; the credential is
the SCIM bearer token: `{"scim_url": "...", "scim_token": "..."}`. It collects
users and groups into the identity graph.

### Auth0 (`auth0`)

**Setup guide:** [step-by-step onboarding](provider-setup/auth0.md).

Set `auth0_domain` to the tenant's canonical domain (e.g. `acme.us.auth0.com` or
the legacy `acme.auth0.com` — not a custom domain). The credential is a
Machine-to-Machine application authorized for the Management API with read-only
scopes: `{"client_id": "...", "client_secret": "..."}`. It collects users, roles,
applications, and connections.

!!! note "Auth0 identities are not unified by email"
    Unlike the other identity providers, Auth0 users are kept **scoped to the
    Auth0 tenant** and keyed on their stable Auth0 user id, which means one
    record per connection — the same person signing in through both a database
    connection and a social connection appears as two Auth0 identities. This is
    deliberate: Auth0 emails are per-connection and not necessarily verified or
    unique, so unifying on them would merge identities that are not the same
    principal.

## SaaS

### Cloudflare (`cloudflare`)

**Setup guide:** [step-by-step onboarding](provider-setup/cloudflare.md).

Set `cloudflare_account_id` to the 32-hex account id from the dashboard. The
credential is a read-only account-scoped API token: `{"api_token": "..."}`. An
optional `user_api_token` covers user-scoped endpoints (account members, API
token enumeration); without it those surfaces degrade to unobserved. It collects
zones, DNS posture, R2 buckets, members, API tokens, Access applications, and
Security Center insights.

### ServiceNow (`servicenow`)

**Setup guide:** [step-by-step onboarding](provider-setup/servicenow.md).

Set `servicenow_instance` to the instance's own host name, for example
`example.service-now.com`. The credential is an OAuth client that can only read
the Table API: `{"client_id": "...", "client_secret": "..."}`. It collects the
security settings of the instance, its administrators and its integration users.

### SAP BTP (`sap_btp`)

**Setup guide:** [step-by-step onboarding](provider-setup/sap-btp.md).

Set `sap_btp_global_account` to the GUID of the global account. The credential
holds the service key that lists the subaccounts, and one read-only API
credential for each part you want assessed. A subaccount without a credential is
listed as not assessed. It collects sign-in and token settings, identity
providers, administrators and applications. S/4HANA and ECC are not covered.

### GitHub (`github`)

**Setup guide:** [step-by-step onboarding](provider-setup/github.md).

Auth is a **GitHub App installed on the organization** — an App, not a personal
access token — so access is org-scoped, read-only, and uses short-lived
installation tokens. Set `github_org` (the org login), `github_app_id`, and
`github_installation_id`; the App private key goes in the credential secret:
`{"private_key": "-----BEGIN RSA PRIVATE KEY-----..."}`. It collects org
settings/members/teams (identities), repositories (data stores), installed Apps /
webhooks / deploy keys / Actions secrets (non-human identities), and the Actions
OIDC subject configuration.

With the **Contents → Read-only** permission added, the same connection also
drives [Code Security](code-security/index.md) — dependencies, secrets,
infrastructure-as-code, static analysis, container images and licenses, scanned in an
ephemeral sandbox and filed as ordinary findings. It is opt-in per repository through a
`code_scanning` policy; nothing is scanned until you write one. Granting the App
**Checks**, **Pull requests** or **Contents** write access additionally enables
[pull-request checks](code-security/pull-requests.md) and
[AutoFix pull requests](code-security/autofix.md); nothing is written until you grant it.
The fastest way to set all of this up is
[**Create a GitHub App for me**](code-security/getting-started.md#github-let-limacharlie-create-the-app).

### GitLab (`gitlab`)

**Setup guide:** [step-by-step onboarding](provider-setup/gitlab.md).

One **namespace** — a group with its subgroups, or a user namespace — on GitLab.com or a
self-managed instance. Set `gitlab_namespace` to the full path and, for self-managed GitLab,
`gitlab_base_url` to the https instance root. The credential is a group, project or personal
access token with exactly `read_api` and `read_repository`: `{"token": "glpat-..."}`. A token
missing either scope is refused; a broader one — a write scope, or `api`, `admin_mode` or
`sudo` — still connects, and the connection test flags it as advisory. Its projects become
repositories that a
`code_scanning` policy can select for [Code Security](code-security/index.md). Code scanning
works for GitLab.com only: a self-managed instance is inventoried but its projects cannot be
scanned.

### Bitbucket Cloud (`bitbucket`)

**Setup guide:** [step-by-step onboarding](provider-setup/bitbucket.md).

One **workspace** on Bitbucket Cloud. Set `bitbucket_workspace` to the slug. The credential is
an Atlassian API token with `read:repository:bitbucket`, `read:workspace:bitbucket` and
`read:user:bitbucket`: `{"token": "ATATT3..."}`. A token missing one of those is refused; a
broader one — including an `admin:` or `delete:` scope — still connects, and the connection
test flags it as advisory. The token's account must be a member of the workspace. Its
repositories become
repositories that a `code_scanning` policy can select for [Code Security](code-security/index.md).
Bitbucket Data Center is not supported.

## EDR settings

These connectors check how the EDR console is configured. They do not read the
protected computers, detections or alerts. To find computers that have no agent,
use [CAASM](caasm.md).

### CrowdStrike Falcon (`crowdstrike`)

**Setup guide:** [step-by-step onboarding](provider-setup/crowdstrike.md).

Set `crowdstrike_cloud` and `crowdstrike_cid`, the customer ID. The credential is
an API client with only **Read** scopes: `{"client_id": "...", "client_secret": "..."}`.
It collects prevention, sensor update, response, firewall and USB policies,
exclusions, and console users with their roles.

### SentinelOne (`sentinelone`)

**Setup guide:** [step-by-step onboarding](provider-setup/sentinelone.md).

Set `sentinelone_console` to the console host name, for example
`usea1-example.sentinelone.net`. The credential is the API token of a service
user with a view-only role: `{"api_token": "..."}`. It collects agent policies,
exclusions, console users, service users and console settings.

## AI security (AISPM)

AI providers bring your model-platform organizations into the estate as
first-class subjects, with the same findings and the `nist-ai-rmf` and
`owasp-llm` compliance frameworks.

### OpenAI (`openai`)

**Setup guide:** [step-by-step onboarding](provider-setup/openai.md).

The credential is an **Admin API key** created *with* the `api.management.read`
scope at creation time (a freshly created key — scope-upgraded keys have had
missing-scope issues): `{"admin_api_key": "sk-admin-..."}`. `openai_org_id`
(`org-...`) is optional — the key already implies the org, but when set it is
verified against the discovered org so a mismatch fails the connection early. It
collects the organization, members, projects, and API keys.

### Anthropic (`anthropic`)

**Setup guide:** [step-by-step onboarding](provider-setup/anthropic.md).

Anthropic has two credential planes and either may stand alone:

- **Console** — an Admin key in `credentials`: `{"admin_api_key":
  "sk-ant-admin01-..."}`. Anthropic Console Admin keys carry no scopes (every
  Admin key is full read/write); the collector uses it strictly read-only.
- **Compliance / Analytics** — an optional second secret referenced by
  `compliance_credentials`: `{"compliance_api_key": "sk-ant-api01-..."}` with the
  read-only compliance/analytics scopes. This unlocks enforced-settings posture
  and the activity feed.

Set `anthropic_org_uuid` when connecting **only** the compliance plane (the
Compliance API is addressed by org uuid); with a Console key present it is
discovered automatically. The credential secret may also optionally carry an
`org_oauth_token` to reach the Workload Identity Federation admin plane. Findings
degrade gracefully to whatever plane is connected.

## LimaCharlie (`limacharlie`)

**Setup guide:** [step-by-step onboarding](provider-setup/limacharlie.md).

Inventory your **own** LimaCharlie tenancy as an estate — useful both directly
and as the CAASM source that unifies your sensors with the rest of your assets.
Set exactly one of:

- `limacharlie_oid` — an **org** API key, scoping collection to that one
  organization.
- `limacharlie_uid` — a **user** API key, which enumerates every organization
  the user reaches (the MSSP fleet case — one connection covers the fleet).

The API key goes in the credential secret: `{"api_key": "..."}`.

## Refresh and event-driven freshness

Every connection re-enumerates on the `refresh` cadence (a duration such as
`"6h"`; empty uses the service default) and on demand whenever `sync_now`
changes. For sub-sweep freshness on GCP, `feed_subscription` names a Pub/Sub
subscription carrying a cloud change feed, so targeted re-sweeps reflect changes
in seconds; the periodic sweep remains the safety net. See
[Configuration](configuration.md#cloudsec_provider) for these shared fields.

### When a deleted resource disappears

This applies to every connector: cloud resources, identity-provider users and
groups, SaaS, source-control and AI assets, and LimaCharlie resources alike.
It does not apply to results that are pushed rather than listed: Code Security
scan results, Host Posture checks and vulnerabilities reported by the
LimaCharlie sensor are replaced as soon as a new result arrives, as before.
Provider listings are sometimes briefly incomplete: an API page can omit a
resource for a moment, or answer an empty list once. So that one such read does
not remove a resource, close its findings and bring them back on the next
sweep, a resource is removed only after it is missing from **two consecutive
sweeps**:

- The first sweep that no longer sees a resource keeps it and records the miss.
  It emits no `cloud_resource.deleted`, and the resource's findings stay as
  they are.
- The next sweep that also misses it removes it from inventory and the graph,
  emits `cloud_resource.deleted`, and closes its findings.
- A sweep that sees the resource again in between cancels the recorded miss.
  So does any read that sees it after the miss, even a partial one: the next
  complete miss then records a fresh miss.
- Only a complete read records a miss. A sweep that could not read a service,
  region or account (a permission gap, a throttled or failed call, an
  organization policy that blocks the read) leaves that part's resources as they
  were: it records no miss for them.
- Resources matched by a [`collection` exclusion](configuration.md#exclusions-the-escape-hatch)
  are the exception: a partial or failed pass still counts toward their removal.
- A sighting counts once the sweep has saved what it read for that part. If the
  sweep fails later, before it finishes, the next sweep that misses the
  resource still keeps it and records a fresh miss instead of removing it.

In practice, a resource you delete in the cloud usually leaves Cloud Security
inventory **one sweep later** than its deletion is first observed, and its
findings close one sweep later. A targeted refresh (for example after a GCP change-feed event)
counts as a sweep for the account it reads: it records the first miss, and the
resource is removed by the next complete read of that account (the next
targeted refresh of it, or the next periodic sweep).

The two-sweep rule covers sweeps that run one at a time. Two connections that
cover the same account, or two sweeps of the same account that run at the same
time, may remove a resource on its first miss, as if the rule did not apply.
They never remove a resource that a sweep did not miss.

On a free-tier organization, AWS resources are removed on their first miss.
The free tier counts the resources Cloud Security stores, and a resource kept
for one more sweep would still count. Replacing a resource at the free-tier
limit would then be refused on every sweep.
