# SentinelOne

!!! tip "Connecting from the web app?"
    Follow the prerequisites and credential creation instructions below, then
    return to **Cloud Security → Settings → Providers → Add provider**. Enter
    the provider IDs under **Configuration** and save the credential using
    **New secret** under **Permissions**. Run **Test Provider**, fix required
    failures, and save. The LimaCharlie CLI examples below are an alternative.
    [First-time setup and verification](../getting-started.md) explains the full journey.

Checks how your SentinelOne console is configured: agent policies, exclusions,
console users, service users, single sign-on, and agent auto-upgrade. It
assesses the protection settings, not the computers. Endpoints, threats and
alerts are never read.

!!! warning "New connector"
    This connector was built from SentinelOne's published API specification. It
    has **not yet been validated against a live SentinelOne tenant**. Settings
    the console does not report, or reports with a value we do not know, are
    shown as not assessed. If something looks wrong, please contact support.

**Auth model:** an API token of a dedicated SentinelOne **service user** with a
read-only role.

## What we check

**Agent policies**, at the scope that defines them (global, account, site or group):

- Threats rated malicious, or suspicious, are only detected and not stopped.
- Anti-tampering is off.
- Snapshots are off, so files cannot be rolled back after ransomware.
- A file, behavioral or intrusion detection engine is off.
- An approved local process may turn the agent's protection off.
- Vulnerable driver blocking is off.
- Deep Visibility is licensed but off.
- New agents are not scanned.
- Remote Shell is allowed.

**Exclusions**:

- A whole drive or file system is excluded.
- A broad folder is excluded, for example a temporary folder or a system folder.
- A file type that can run code is excluded, for example `exe` or `ps1`.
- An exclusion turns off all monitoring of a process.
- SentinelOne itself rates the exclusion "Not recommended" or "Not allowed".

**Console access**:

- Two-factor authentication is not required for console users.
- A console user who signs in with a password has no two-factor authentication.
- An administrator has not signed in for 90 days or more.
- A service user has the Admin role, or an old API token.
- Single sign-on is off for the console.
- Single sign-on creates new users as administrators, or sends unsigned requests.
- Console users can be created for any email domain.

**Account**:

- The account has expired.
- An expired site still has licensed agents.
- No active agent auto-upgrade policy exists.
- The API token of this connection expires within 14 days.

Not checked:

- The setting that lets agents be upgraded or downgraded locally without
  authorization. The API does not report it, so check it in the console.
- Two-factor authentication of users who sign in through SSO. It is enforced by
  your identity provider. Connect that provider to check it.
- Custom roles. Only the built-in **Admin** role counts as an administrator.
- Hash, certificate and browser exclusions, and exclusions that exist only in
  the newer unified exclusion list.
- Firewall control, device control, network quarantine and location settings.

## Prerequisites

- A SentinelOne console user who can create roles and service users.
- Your **console host**, for example `usea1-example.sentinelone.net`. It is the
  host name in the address bar when you are signed in. Only hosts under
  `sentinelone.net` are accepted.

## Choose the scope of the token

The scope of the service user decides what can be checked.

| Scope | What is checked |
|---|---|
| **Global** | The console-wide settings and every account. For service providers who run the whole console. |
| **Account** | One or more accounts with their sites and groups. The right choice for most customers. |
| **Site** | Only the sites you select. Account-wide settings, such as the account policy that a site does not inherit, are not visible and stay not assessed. |

!!! note "Connect an account only once"
    Do not connect the same account through two tokens of different scope, for
    example one Global and one Account token. An inherited policy is reported at
    a different place for each, so the two connections would keep replacing each
    other's results.

## Required permissions

Create a role with only these **View** permissions. The names are the ones
SentinelOne uses in its API documentation. The console can show them grouped by
page.

| Permission | Why | Preflight check |
|---|---|---|
| `Users.view` | Reads who the token belongs to, its scope and its expiry. Also the console users. | `auth`, `users` |
| `Accounts.view` | The list of accounts. Not needed for a Site token. | `accounts` |
| `Policy.view` | The agent policies | `policies`, `global_policy`, `site_policies`, `group_policies` |

A Site token also requires `Sites.view`.

## Optional permissions

Without one of these, the settings it covers are shown as not assessed.
Everything else still works.

| Permission | Unlocks | Preflight check |
|---|---|---|
| `Sites.view` | Policies set on sites, and expired sites. Policies set on groups also need it. | `sites` |
| `Groups.view` | Policies set on single groups | `groups` |
| `Exclusions.view` | Exclusions | `exclusions` |
| `Service Users.view` | Service users, their role and the age of their tokens | `service_users` |
| `Configuration.view` | Required two-factor authentication and allowed email domains | `configuration` |
| `Integrations.view` | Single sign-on settings | `sso` |
| `Auto-Upgrade Policy.view` | Agent auto-upgrade policies | `auto_upgrade` |

!!! info "No write access and no secrets"
    The connector only sends read requests. Do not grant any permission to
    create, edit or delete, and do not grant access to passphrases or uninstall
    passwords. SentinelOne includes site registration tokens in its site and
    group lists. They are dropped as the answer is read and are never stored.

## Create the service user

Menu names can differ slightly between console versions.

1. Sign in to the SentinelOne console and select the scope you chose above.
2. Open **Settings → Users → Roles** and create a role, for example
   `LimaCharlie read-only`. Select the View permissions from the two tables.
3. Open **Settings → Users → Service Users** and create a new service user, for
   example `limacharlie-posture`.
4. Choose an expiration date for the token. A token cannot be extended later,
   so plan to replace it. LimaCharlie reports it 14 days before it expires.
5. Select the scope (Global, Account or Site) and assign the role you created.
6. Copy the API token. The console shows it only once.

!!! danger "Use a service user, not your own API token"
    A token created from your own user profile has all of your permissions and
    stops working when your user is changed or removed.

## Create the credentials secret

```json
{"api_token": "<service-user-api-token>"}
```

For CLI setup, save the credential JSON above as `sentinelone-secret.json` and install `jq`.

```bash
jq -Rs '{secret: .}' sentinelone-secret.json \
  | limacharlie secret set --key sentinelone-posture --enabled \
  && rm -f sentinelone-secret.json
```

`jq -Rs` builds the secret record's `{"secret": "..."}` envelope without
putting the credential in process arguments. The temporary file is removed only
after a successful write.

## Create the provider record

`provider.yaml`:

```yaml
provider_type: sentinelone
sentinelone_console: "usea1-example.sentinelone.net"
credentials: hive://secret/sentinelone-posture
internal_domains: [example.com]
refresh: 6h
```

In the web app: **Add provider → SentinelOne**, then set **Console host**,
**Credentials**, and **Refresh interval**.

## Verify

```bash
limacharlie cloudsec provider test --input-file provider.yaml
```

| Check | Required | Meaning if it fails |
|---|:--:|---|
| `auth` | Yes | The token was rejected, or its role cannot read its own user. Nothing can be read. |
| `accounts` | Yes | No account is visible. Not run for a Site token. |
| `global_policy` | Yes | The global policy cannot be read. Only run for a Global token. |
| `policies` | Yes | The agent policy of the account, or of the site for a Site token, cannot be read. |
| `sites` | No (Yes for a Site token) | Policies set on sites and groups, and expired sites, are not assessed. |
| `site_policies` | No | Policies set on sites are not assessed. |
| `groups` | No | Policies set on single groups are not assessed. |
| `group_policies` | No | The groups are visible but their policies are not. They are not assessed. |
| `exclusions` | No | Exclusions are not assessed. |
| `users` | No | Console users and their two-factor authentication are not assessed. |
| `service_users` | No | Service users and the age of their tokens are not assessed. |
| `configuration` | No | Required two-factor authentication and allowed email domains are not assessed. |
| `sso` | No | Single sign-on is not assessed. |
| `auto_upgrade` | No | Agent auto-upgrade is not assessed. |

## Troubleshooting

| `provider test` result | Cause | Fix |
|---|---|---|
| `the console host must be a host name that ends in .sentinelone.net` | The value is not the console host | Copy the host name from the address bar of the console, without a path or a port |
| `auth` fails: `the console rejected the API token` | The token is wrong, revoked or expired | Create a new token for the service user and update the secret |
| A check fails: `add the "..." permission` | The role lacks that View permission, or the token's scope is too small for the setting | Add the permission to the role. If it is already there, the setting needs an Account or Global token |
| `users` or `service_users` says the list is empty | There are none at this scope, or the role cannot see them | Compare with the console, then check the permission |
| Policies are reported as not all read | The policy of a listed site or group cannot be read, or a single account has more than about 5,000 sites and groups with their own policy | What was read is assessed, and nothing already stored is removed. Check `Policy.view`. Contact support if you need the rest |
| Results stop updating | The token expired | Create a new token and update the secret |
