# GitHub

!!! tip "Start with the guided GitHub App setup"
    Open **Code Security → Settings → Source control → Add provider → GitHub**
    and choose **Create a GitHub App for me (recommended)** when available.
    An owner of your GitHub organization must approve and install the app.
    The wizard prepares the app and stores its credential for you. Review its
    requested permissions before approving. Use the manual instructions below
    if you already have an app or cannot use the guided option.
    [First-time setup and verification](../getting-started.md) explains what
    to check after connecting.

Collects a GitHub organization: org settings, members (including outside
collaborators) and teams (identities), repositories and their branch protection
(data stores), installed GitHub Apps, deploy keys and Actions secrets (machine
identities), and the Actions OIDC subject configuration that lets workflows
assume cloud roles.

**Auth model:** a **GitHub App installed on the organization**, with a
read-only permission set. The App's private key is used to mint short-lived
installation tokens — no personal access token, no user account in the loop.

## What we check

- **Organization.** More than three owners, base repository permission that allows
  write, members who can create repositories or teams. Organization MFA is reported
  when GitHub returns it.
- **Branch protection.** Default branch without required reviews, status checks,
  conversation resolution, signed commits or linear history. Force pushes and
  deletion allowed, push restrictions missing, rules not enforced for
  administrators. Classic protection and rulesets are both read.
- **Repositories.** Secret scanning, Dependabot or code scanning off. A public
  repository with no SECURITY.md, a sensitive repository with no CODEOWNERS.
  Workflows that use actions without an immutable pin.
- **Apps and credentials.** Installed Apps with admin or write-all organization
  permissions, Actions secrets on public repositories, deploy keys that are too
  old.
- **Actions OIDC.** Cloud trust that accepts a wildcard subject.
- **GitHub's own alerts.** Dependabot, code scanning and secret scanning alerts
  appear as findings when the App has the optional permissions.

See [Organization and branch compliance coverage](#organization-and-branch-compliance-coverage)
for what a selected-repository install can and cannot prove.

## Prerequisites

- **Organization owner** access (creating and installing an org-owned App).
- The org **slug** (its login, e.g. `example-org`).

## Required permissions

Create the App with **read-only** access on the following. All are
*Repository* or *Organization* permissions set to **Read**:

| Permission | Scope | Why | Preflight check |
|---|---|---|---|
| **Members** | Organization | Org members and teams, plus complete organization owner counts | `members`, `teams` |
| **Metadata** | Repository | Repository inventory and effective inherited branch rules | `repos` |

## Optional permissions

| Permission | Scope | Unlocks | Preflight check |
|---|---|---|---|
| **Administration** | Organization | Installed-App inventory → over-privileged-app findings; the org's **MFA-required** posture; the per-member MFA-enrollment cross-check; the default repository permission; whether GitHub secret scanning and code scanning are enabled | `installed_apps` |
| **Secrets** | Organization | Organization Actions-secret inventory (**names only**, never values) | `org_secrets` |
| **Administration** | Repository | Classic branch protection, required commit signatures, and deploy-key inventory (deploy keys are also the one activity signal — see [Known limitations](#known-limitations)) | *(collected during the sweep)* |
| **Secrets** | Repository | Whether a repository has Actions secrets at all — an existence flag, not a name list (org-level secrets are the ones inventoried by name) | *(collected during the sweep)* |
| **Contents** | Repository | [Code Security](../code-security/index.md) — dependencies, secrets, infrastructure-as-code, container images, code weaknesses and licenses. Without it the connector inventories repositories but cannot read them | `code_contents` |
| **Attestations** | Repository | Verify GitHub Actions artifact attestations for container-image lineage. Without it, other scans continue, but GitHub-signed image lineage is unavailable | *(exercised during image lineage collection)* |
| **Actions** | Repository | Whether each repository's GitHub Actions OIDC subject claim is the broad default | `actions` |
| **Dependabot alerts** | Repository | GitHub's own **Dependabot** alerts, ingested as findings and deduplicated against LimaCharlie's own dependency scanning; and whether each repository has Dependabot alerts **enabled** | `dependabot_alerts` |
| **Code scanning alerts** | Repository | GitHub's own **code-scanning** alerts, ingested as findings and deduplicated against LimaCharlie's own analysis | `security_events` |
| **Secret scanning alerts** | Repository | GitHub's own **secret-scanning** alerts, ingested as findings and deduplicated against LimaCharlie's own analysis | `secret_scanning_alerts` |
| **Checks**, **Pull requests** (Read and write) | Repository | [Pull-request checks and comments](../code-security/pull-requests.md). Write access, granted only if you want these | *(reported on the **Code Security** page)* |
| **Contents** (Read and write) | Repository | [AutoFix pull requests](../code-security/autofix.md), together with **Pull requests: Read and write**. AutoFix is not available yet, so leave this off | *(reported on the **Code Security** page)* |

### Enable image attestations on an existing App

The guided setup requests **Repository permissions → Attestations: Read-only**
for new Apps. For an App created earlier, an organization owner must open
**Organization → Settings → Developer settings → GitHub Apps**, select the
App, and set **Permissions & events → Repository permissions → Attestations**
to **Read-only**. Save the change, then approve the new permission request on
the App installation. Image lineage verification resumes on the next scan;
the App's other reads do not require a new credential.

Only a cryptographically verified GitHub Actions attestation for the exact
image digest and a repository in this connection is trusted. A source label
or an unsigned build claim remains an assertion.

### GitHub's own alerts, and what happens to them

With the three alert permissions granted, GitHub's own security products become a second
*source* rather than a second worklist:

- A **Dependabot** alert for an advisory LimaCharlie already found in the same repository
  and package is folded into that one finding, which then lists both sources and links to
  the GitHub alert. It does not appear twice, and its state follows LimaCharlie's scan.
- The same applies to **secret-scanning** and **code-scanning** alerts that describe the
  same credential, or the same rule in the same file, as a finding of our own.
- An alert about a repository LimaCharlie is **not** scanning stays a finding of its own —
  that is the coverage this ingest adds.

**Secret values are never read.** Secret-scanning alerts are requested with GitHub's
`hide_secret` option, and there is no field anywhere in the pipeline to store a credential
value. What is stored is the credential's type, GitHub's own validity verdict (whether the
token is still live), and where it was found.

**If the permissions are not granted, nothing breaks.** The alert surfaces are simply not
collected, the connection stays healthy, and the reason is recorded on the provider's scan
status rather than reported as a failure. Whether each repository has **secret scanning**
and **code scanning** enabled additionally depends on the organization **Administration**
read: where GitHub does not expose it, that state is reported as *not observed* rather than
as disabled, and the corresponding checks stay silent instead of flagging every repository
for a setting nobody could see.

### When organization Administration is not granted

The connection does not show a **Failed** badge for this reason. When nothing else failed,
a line under its status reads **1 area not read: grant …** and names the permission. When
several areas were not read, the line shows how many, and hovering over it shows what to
grant for each.

Without this permission LimaCharlie does not read:

- the installed GitHub Apps
- whether the organization requires 2FA
- which members have 2FA turned off
- the default repository permission for members
- whether GitHub secret scanning and code scanning are enabled on each repository, where GitHub
  shows it only with this permission

Compliance controls that need this data can't pass until you grant the permission. They show
**Not assessed**, or **Failed** if LimaCharlie has found a problem. The same goes for the
controls on who can create repositories and teams. LimaCharlie reads those two settings
without this permission, so the controls show **Failed** when members can create repositories
or teams. They can't pass until the default repository permission is read too. The
organization's other controls are assessed as usual.

Data LimaCharlie already collected is kept: installed Apps, former members, outside
collaborators, teams, deploy keys and Actions secrets stay in the inventory, also when they
no longer exist on GitHub. Once the permission is granted, those that are gone are removed
within a few days, as long as every sweep completes without a failed read. If you have
several GitHub connections, this starts once all of them have the permission.

To grant it, set **Organization permissions → Administration** to **Read-only** in the
App's settings. An organization owner must then approve the new permission on the App's
installation.

If the permission is granted and GitHub still refuses the list of installed Apps, the
connection shows **Failed**.

!!! note "The setup wizard lists repository Administration as required"
    The in-product **Add provider** wizard lists the organization
    Administration grant as optional and the repository one as required.
    Collection still succeeds without either: the required permissions above
    are what gate the connection. Much of the useful posture depends on them
    (org MFA, per-member MFA, installed Apps, branch protection, deploy keys),
    so grant both unless you have a reason not to.

## Create the GitHub App

!!! tip "Or let LimaCharlie create it"
    In the web app, **Add provider → GitHub → Create a GitHub App for me
    (recommended)** creates this App in your GitHub organization from a manifest,
    with the permissions already set, and saves the connection once an owner has
    installed it. It also sets up the App's webhook for
    [Code Security](../code-security/getting-started.md#github-let-limacharlie-create-the-app) push
    rescans and pull-request checks. The steps below are for creating the App by
    hand.

1. **Organization → Settings → Developer settings → GitHub Apps → New GitHub
   App.**
2. Name it (e.g. `LimaCharlie Cloud Security`), set a homepage URL, and
   **uncheck Webhook → Active** (the collector polls; it needs no callback).
   If you plan to use Code Security's push rescans or pull-request checks, the
   webhook is needed after all: once connected, use **Set up webhook** on the
   **Code Security** page, which shows the URL and secret to add here, then tick
   **Active** and subscribe to **Push** and **Pull request** (see
   [Set up webhook](../code-security/pull-requests.md#set-up-webhook)).
3. Under **Permissions**, set each permission above to **Read-only**.
4. Under **Where can this GitHub App be installed?**, choose **Only on this
   account**.
5. **Create GitHub App**, then note the **App ID** at the top of the page.
6. Scroll to **Private keys → Generate a private key**. A `.pem` file
   downloads — this is shown once.
7. Click **Install App**, install it on your organization, and choose **All
   repositories** (or a subset, accepting reduced coverage).

### Get the installation ID

After installing, the browser URL of the installation settings page ends in the
installation ID:
`https://github.com/organizations/<org>/settings/installations/<INSTALLATION_ID>`.

With the `gh` CLI, as an org owner:

```bash
gh api /orgs/<org>/installations --jq '.installations[] | {id, app_slug}'
```

## Create the credentials secret

The secret carries **only** the private key; the App ID and installation ID
live on the provider record.

```json
{"private_key": "-----BEGIN RSA PRIVATE KEY-----\n...\n-----END RSA PRIVATE KEY-----\n"}
```

The key is a multi-line PEM, so JSON-escape it rather than pasting it by hand:

```bash
python3 -c 'import json;print(json.dumps({"private_key":open("app.private-key.pem").read()}))' \
  > gh-key.json

jq -Rs '{secret: .}' gh-key.json \
  | limacharlie secret set --key github-app-key --enabled \
  && rm -f gh-key.json
```

`jq -Rs` reads the credential file as a string and builds the secret record's
`{"secret": "..."}` envelope for stdin. Remove any other temporary copies after
verifying the saved credential.

After verifying the provider connection, remove any temporary copy of
`app.private-key.pem` as well.

## Create the provider record

`provider.yaml`:

```yaml
provider_type: github
github_org: "example-org"
github_app_id: "1234567"
github_installation_id: "89012345"
credentials: hive://secret/github-app-key
internal_domains: [example.com]
refresh: 6h
```

Both IDs are the **numeric** values, as strings. `github_org` is the bare org
slug — no URL, no owner prefix.

In the web app: **Add provider → GitHub → I already have a GitHub App**, then set **Organization**, **App
ID**, **Installation ID**, **Credentials**, and **Refresh interval**.

## Verify

```bash
limacharlie cloudsec provider test --input-file provider.yaml
```

| Check | Required | Meaning if it fails |
|---|:--:|---|
| `auth` | ✅ | The App could not mint an installation token, or the installation cannot see the org. Nothing else is probed. |
| `members` | ✅ | Organization members unreadable — no identity inventory. |
| `repos` | ✅ | Repository inventory unavailable. |
| `teams` | — | Team and team-membership edges unavailable. |
| `installed_apps` | — | Installed-App inventory (over-privileged-app findings) unavailable. |
| `org_secrets` | — | Organization Actions-secret inventory unavailable. |
| `code_contents` | — | Repository contents unreadable, so Code Security cannot scan the repositories. |
| `dependabot_alerts` | — | GitHub's own Dependabot alerts are not ingested. |
| `security_events` | — | GitHub's own code-scanning alerts are not ingested. |
| `secret_scanning_alerts` | — | GitHub's own secret-scanning alerts are not ingested. |
| `actions` | — | The Actions OIDC subject claim of each repository is not assessed. |
| `sso_identities` | — | SAML/SCIM external identities unavailable; identity unification falls back to verified-domain and public-profile emails. Passes with a note when the org has no SAML SSO. |

## Troubleshooting

| `provider test` result | Cause | Fix |
|---|---|---|
| `auth` fails: `Bad credentials` / JWT rejected | Wrong App ID, or the private key does not belong to that App | Confirm the App ID on the App settings page and regenerate the key if unsure |
| `auth` fails: `Not Found` on the org | The installation ID belongs to a different account, or the App is not installed on this org | Re-read the installation ID from the installation settings URL |
| `repos` passes but repositories are missing | The installation was scoped to selected repositories | Re-install with **All repositories**, or accept partial coverage |
| First sweep takes many minutes | Large orgs need per-repository calls for branch protection, deploy keys and the Actions-secret check | Expected; subsequent sweeps are incremental |
| A permission was added after installing | GitHub requires the installation to accept new permissions | Approve the permission request on the org's installation page |

## Organization and branch compliance coverage

Organization governance includes owner counts, default repository permission,
and member repository/team creation settings when GitHub returns those fields.
More than three owners is a LimaCharlie review baseline; CIS still requires a
manual judgement about the minimum owners your organization needs; an owner
count alone does not fail that CIS control.

Default-branch configuration combines classic branch protection and active
repository/organization rulesets. **Administration → Read-only** supplies classic
protection and commit-signature requirements; **Metadata → Read-only** supplies
effective rules. These checks require no write grant. Install on **All repositories**
to establish complete organization coverage. A selected-repository installation
can report observed violations but cannot establish clean whole-organization
compliance or prove a whole-organization empty population.

Detailed rule reads cover at most 500 active repositories per pass, selected in
stable name order. Archived repositories are excluded. A missing default branch,
capped or incomplete policy read, or unsupported rule leaves the affected policy
unknown. Existing classic branch-protection checks continue beyond this detailed
read budget.

GitHub's [read-only ruleset responses omit bypass actors](https://docs.github.com/en/rest/repos/rules#get-a-repository-ruleset).
Configured review, status-check, signature, linear-history, force-push and deletion
requirements can be observed. Administrator enforcement, review dismissal and
push restrictions remain unknown when rulesets might change those claims unless
classic protection independently establishes them. Configured requirements do
not prove that every actor is unable to bypass them or that reviews were effective.

## Known limitations

- **Activity data** is limited to deploy-key last-used timestamps. GitHub App
  installation tokens expose no per-permission last-use, so used-vs-granted
  analysis is unavailable.
- **Fine-grained personal access tokens** cannot be enumerated org-wide by an
  App, so they are not inventoried.
- **Webhooks are not inventoried.** Organization and repository webhooks are
  out of scope for this connector, so webhook data-egress endpoints do not
  appear in the graph.
- **Enterprise-level SAML SSO is not readable.** App installation tokens cannot
  read enterprise-level SAML identities (a documented GitHub limit), so members
  of an enterprise-SSO or managed-user org resolve through verified-domain and
  public-profile emails only. Organization-level SSO is read normally.
- An **Actions OIDC trust** with no corresponding cloud-side role is reported
  as a dangling trust rather than a fabricated "can assume" edge.

## Scanning repository contents

Granting **Contents → Read-only** turns on [Code Security](../code-security/index.md)
for the repositories a `code_scanning` policy selects. The permission is an
increase on an existing installation, so GitHub requires an organization owner to
**approve the permission request** on the installation page before it takes
effect; until then, selected repositories report
`github_app_missing_contents_permission` on the code scan status rather than
failing silently.

Code is read inside an ephemeral sandbox and never persisted — only the
normalized finding report leaves it, and discovered secrets are stored as a
salted hash. **This App stays read-only.** Nothing in the collection or scanning
path writes to your repositories.

### Pull-request checks and fix pull requests

These write to your repositories, so they need write permissions **you choose to grant the
same App**: **Checks** and **Pull requests** (Read and write) for checks and comments, and
**Contents** (Read and write) with **Pull requests** for dependency fix pull requests, which
are [not available yet](../code-security/autofix.md). Until
you grant them the App stays read-only, and granting a permission only makes a feature
available — the `code_scanning` policy switches are what turn it on.

Each write mints a token for only the permissions that one action needs, so publishing a
check never carries the ability to change source. The **Code Security** page reports, per
connection, what the App can currently do and which permission to add.

A **separate write App** is still supported for teams that prefer to keep write access on a
second App: name it with `github_actions_app_id`, `github_actions_installation_id` and
`actions_credentials`, and it is used for every write instead. The record is refused if it
points at the same App, or the same secret, as the read connection.

The permissions, the policy switches and the webhook wiring are in
[Pull-request checks and push rescans](../code-security/pull-requests.md).
