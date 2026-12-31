# ServiceNow

!!! tip "Connecting from the web app?"
    Follow the prerequisites and credential creation instructions below, then
    return to **Cloud Security → Settings → Providers → Add provider**. Enter
    the provider IDs under **Configuration** and save the credential using
    **New secret** under **Permissions**. Run **Test Provider**, fix required
    failures, and save. The LimaCharlie CLI examples below are an alternative.
    [First-time setup and verification](../getting-started.md) explains the full journey.

Checks how your ServiceNow instance is configured: its security settings,
administrators, integration users, access controls on sensitive tables,
scripted REST APIs and OAuth clients. Incidents, configuration items and other
business records are never read.

!!! warning "New connector"
    This connector was built from ServiceNow's public documentation. It has
    **not yet been validated against a live ServiceNow tenant**. Anything it
    cannot read completely is shown as not assessed. If something looks wrong,
    please contact support.

**Auth model:** an OAuth client that uses the client credentials grant and acts
as a dedicated integration user. A user name and password also work.

## What we check

Most checks compare a setting with ServiceNow's own
[instance security hardening guide](https://www.servicenow.com/docs/r/platform-security/instance-security-hardening-settings/sc-high-security-plugin.html).
When a setting is not on your instance, ServiceNow uses a documented fallback
value, and that value is what we check.

**Access without signing in:**

- REST, SOAP or data export requests do not have to authenticate.
- Scripts that browsers can call are public by default.
- Reports can be published to a link that needs no sign-in.
- Knowledge bases without access rules are open to all users.
- An access control opens a sensitive table, for example users or incidents, to the public role.
- Custom API endpoints answer without authentication.
- A guest account holds a high-privilege role.

**Protection against attacks on the instance:**

- The High Security Settings plugin is off.
- Text from users is shown without escaping, or can be run as a script on the server.
- Browsers can send scripts to run on the server, or read records without an access check.
- Permissions are not checked again when a form is submitted.
- XML files can make the instance fetch external content.
- Certificates and host names are not checked on outbound connections.

**Sign-in and administrators:**

- Multi-factor authentication is off, or on but required for no role.
- No IP address rule limits who can reach the instance.
- There is no password policy or no account lockout, or the API accepts a
  password that must be reset.
- Idle sessions last longer than an hour.
- Privileged roles are active from sign-in, without being requested.
- Users who are not administrators can impersonate others, or impersonation is not logged.
- A role with another name contains the `admin` role.
- An administrator has not signed in for 90 days or more.

**Integrations:**

- An integration user has the `admin` or `security_admin` role.
- An internal integration user can also sign in to the user interface.
- An OAuth client gets access tokens that are valid for more than a day.

Not checked:

- The full user directory. Only administrators and integration users are listed.
- Which users registered a second factor, and whom an authentication policy covers.
- Public UI pages and inbound API keys.
- Conditions and scripts in access controls. An access control that has one is
  not reported.
- Whether single sign-on is missing. When Multi-Provider SSO is off, the instance
  can still use the older single-provider SAML plugin, so nothing is reported.

## Prerequisites

- A ServiceNow administrator who can create users and OAuth clients and install
  plugins.
- Your **instance host**, for example `example.service-now.com`. A custom URL
  (`support.example.com`) is not accepted. Use the instance's own name. US
  government instances end in `.servicenowservices.com`, which is also accepted.

## Required access

The connector sends read requests to the ServiceNow Table API, and only for
these tables. Each request names the columns it needs. Passwords, client
secrets and tokens are never requested.

| Table | Why | Preflight check |
|---|---|---|
| `sys_properties` | About 35 security settings, by name | `properties`, `properties_complete` |
| `sys_user_has_role`, `sys_user_role` | Who holds the `admin` and `security_admin` roles, and the roles of guest accounts | `role_assignments` |
| `sys_user` | Name, email, status, last sign-in and integration flags of administrators and integration users. All these columns must be readable | `users` |

## Optional access

Without one of these, the settings it covers are shown as not assessed.
Everything else still works.

| Table | Unlocks | Preflight check |
|---|---|---|
| `sys_plugins` | The High Security Settings plugin | `plugins` |
| `sysevent_script_action` | Account lockout | `login_lockout` |
| `multi_factor_criteria` | Multi-factor authentication for administrator roles | `mfa_criteria` |
| `ip_access` | IP address rules | `ip_access` |
| `sys_user_role_contains` | Roles that contain `admin` | `role_inheritance` |
| `sys_ws_operation` | API endpoints without authentication | `scripted_rest` |
| `sys_security_acl_role`, `sys_security_acl` | Sensitive tables open to the public role | `access_controls` |
| `oauth_entity` | Lifetime of access tokens | `oauth_clients` |

!!! danger "ServiceNow hides data without an error"
    When an account may not see a record or a column, ServiceNow still answers
    with success and leaves the data out. The connector compares the number of
    records with the total ServiceNow reports and checks that columns are
    filled in. If something is missing, the check fails and the setting is
    shown as not assessed. Run **Test Provider** after every change to the
    account's roles.

## Choose the roles

No ServiceNow role is made for reading security settings, and most of these
tables can only be read by an administrator. There are two ways to give access.

| | Roles | Trade-off |
|---|---|---|
| **A. Read-only administrator** | `admin` together with `snc_read_only` | Quick to set up. `snc_read_only` blocks every create, update and delete, even for an administrator. The account can still **read** all data, so limit it to the Table API as described below. |
| **B. Custom role** | A new role with a read access control on each table above and its columns. Also include it in the read roles of the `sys_properties` records that have some. Otherwise settings that are absent cannot be told from hidden ones, and are not assessed | The least access. It needs someone who knows ServiceNow access controls, and a new release can need changes. |

With option A, LimaCharlie does not report its own account as an administrator,
because `snc_read_only` stops it from changing anything.

!!! note "Access control tables"
    ServiceNow protects some tables with the `security_admin` role, which
    administrators activate by hand for one session. An integration cannot do
    that. If the `access_controls` check fails with option A, add read access
    controls for `sys_security_acl` and `sys_security_acl_role`, or leave the
    check as not assessed. Do not give the account `security_admin`.

## Create the integration user

1. If you use option A, check that the plugin **Read-Only User Role**
   (`com.snc.read_only.role`) is installed. Look under **System Applications →
   All Available Applications → All**.
2. Open **User Administration → Users** and create a user, for example
   `limacharlie.posture`. Select **Web service access only**, so that nobody can
   sign in to the user interface with it.
3. Add the roles you chose above.

!!! warning "Add `snc_read_only` first"
    With option A, add `snc_read_only` before `admin`, and check that both are on
    the user. The properties
    `glide.security.snc_read_only_role.tables.exempt_create`, `exempt_write` and
    `exempt_delete` list tables that the read-only restriction does not cover.
    They should not exist, or be empty.

## Create the OAuth client

Menu names can differ slightly between releases.

1. In **System Properties** (`sys_properties.list`), check that
   `glide.oauth.inbound.client.credential.grant_type.enabled` exists and is
   `true`. Create it with type `true | false` if it is missing.
2. Limit what the client can call. Install the **REST API Auth Scope** plugin
   (`com.glide.rest.auth.scope`) if needed. Then open **API Auth Scopes → REST
   API Auth Scope → New** and select the **Table API** and a new auth scope, for
   example `limacharlie_read`. Clear **Apply auth scope to all http methods in
   this API** and select the method **GET**.
3. Open **Machine Identity Console → Inbound integrations → New integration →
   OAuth - Client credential grant**.
4. Enter a name. Add the auth scope from step 2 and select **Allow access only
   to APIs in selected scope**.
5. Set the **OAuth application user** to the user you created. If the field is
   not on the form, add it with **Configure → Form Design**.
6. Keep the default access token lifespan of 1800 seconds.
7. Save, then copy the **Client ID** and **Client Secret**.

!!! danger "Do not skip the auth scope"
    Without it, the client can call every API that its user can. ServiceNow also
    asks for an auth scope with this kind of client.

## Create the credentials secret

```json
{"client_id": "<oauth-client-id>", "client_secret": "<oauth-client-secret>"}
```

If you cannot use OAuth, use the integration user's name and password instead.
The auth scope does not apply to a password, so OAuth is the safer choice:

```json
{"username": "<user-name>", "password": "<password>"}
```

Use one of the two forms, not both in one secret.

For CLI setup, save the credential JSON above as `servicenow-secret.json` and install `jq`.

```bash
jq -Rs '{secret: .}' servicenow-secret.json \
  | limacharlie secret set --key servicenow-posture --enabled \
  && rm -f servicenow-secret.json
```

`jq -Rs` builds the secret record's `{"secret": "..."}` envelope without
putting the credential in process arguments. The temporary file is removed only
after a successful write.

## Create the provider record

`provider.yaml`:

```yaml
provider_type: servicenow
servicenow_instance: "example.service-now.com"
credentials: hive://secret/servicenow-posture
internal_domains: [example.com]
refresh: 6h
```

In the web app: **Add provider → ServiceNow**, then set **Instance host**,
**Credentials**, and **Refresh interval**. Each instance, such as production and
development, needs its own provider record.

## Verify

```bash
limacharlie cloudsec provider test --input-file provider.yaml
```

| Check | Required | Meaning if it fails |
|---|:--:|---|
| `auth` | Yes | The credential was rejected, or the host is not a ServiceNow instance. |
| `properties` | Yes | The security settings cannot be read. Nothing can be assessed. |
| `properties_complete` | No | Some settings are hidden, empty or hold an unknown value. The message names them. They are not assessed. |
| `role_assignments` | Yes | Administrators cannot be listed. |
| `users` | Yes | Administrators and integration users cannot be listed. |
| `plugins` | No | The High Security Settings plugin is not assessed. |
| `login_lockout` | No | Account lockout is not assessed. |
| `mfa_criteria` | No | Multi-factor authentication for administrators is not assessed. |
| `ip_access` | No | IP address rules are not assessed. |
| `role_inheritance` | No | Roles that contain `admin` are not found. |
| `scripted_rest` | No | API endpoints without authentication are not found. |
| `access_controls` | No | Sensitive tables open to the public role are not found. |
| `oauth_clients` | No | The lifetime of access tokens is not assessed. |

## Troubleshooting

| `provider test` result | Cause | Fix |
|---|---|---|
| `the instance host must be a bare host name under service-now.com or servicenowservices.com` | The value is a custom URL, or has `https://`, a path or a port | Use the instance's own host name only |
| `auth` fails on the OAuth token request | The client id or secret is wrong, the grant type is not enabled, or the client has no application user | Check steps 1, 5 and 7 of [Create the OAuth client](#create-the-oauth-client) |
| `HTTP 403` on every table | The auth scope does not include the Table API with GET, or an API access policy blocks the client | Check step 2 of [Create the OAuth client](#create-the-oauth-client) |
| `access controls hide the rest from this account` | The account sees only part of the table | Give it read access to the whole table |
| `... is blank: access controls hide the column` | The account can see the record but not the column | Add a read access control for that column |
| `ServiceNow reports no rows, although every instance has some` | The account cannot see the table | Give it read access to the table |
| `the answer is not JSON` | A development instance is asleep, or a login page answered | Wake the instance and run the test again |
| Sweeps are slow, or `HTTP 429` in a test | A rate limit rule on the instance limits requests per hour | The connector slows down by itself. Raise the limit for the integration user, or raise `refresh` |
