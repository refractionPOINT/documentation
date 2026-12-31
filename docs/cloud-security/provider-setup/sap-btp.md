# SAP BTP

!!! tip "Connecting from the web app?"
    Follow the prerequisites and credential creation instructions below, then
    return to **Cloud Security → Settings → Providers → Add provider**. Enter
    the provider IDs under **Configuration** and save the credential using
    **New secret** under **Permissions**. Run **Test Provider**, fix required
    failures, and save. The LimaCharlie CLI examples below are an alternative.
    [First-time setup and verification](../getting-started.md) explains the full journey.

Checks how a SAP Business Technology Platform (BTP) global account and its
subaccounts are configured: trusted identity providers, administrators, token and
logon settings, API credentials, and the OAuth settings of your applications. It
does not read the data of your applications. SAP S/4HANA and SAP ECC are different
products and are not covered.

!!! warning "New connector"
    This connector was built from SAP's public documentation. It has **not yet
    been validated against a live SAP BTP account**. Settings that SAP does not
    return, or returns with a value we do not know, are shown as not assessed. If
    something looks wrong, please contact support.

**Auth model:** one read-only service key for the list of subaccounts, plus one
read-only API credential for the global account and for each subaccount you want
checked. SAP keeps security settings separately in each subaccount, so no single
key can read them all.

## What we check

Where SAP publishes the same advice in its
[SAP BTP Security Recommendations](https://help.sap.com/docs/btp/sap-btp-security-recommendations-c8a9bb59fe624f0981efa0eff2497d7d/sap-btp-security-recommendations),
the finding links to it.

**Sign-in and identity providers**:

- A production subaccount uses only SAP's default identity provider, so its
  users sign in with SAP ID accounts your organization does not control.
- The default identity provider creates users automatically, so anyone with an
  SAP ID account can sign in. The same setting on your own identity provider is
  reported with a lower severity.
- The logon page still offers the default identity provider next to your own.
- Users with the same email address are treated as one user across identity
  providers.
- SAP BTP accepts SAML responses it did not ask for.
- The certificate of an identity provider, or SAP BTP's own SAML signing
  certificate, has expired or expires within 30 days.
- The logon page may be embedded by domains you do not control.

**Administrators and users**:

- More than two administrators of the global account, or of a subaccount, sign
  in through the default identity provider. Two are allowed as emergency access.
- A custom role collection lets its holders manage users and roles.
- Users last signed in more than 180 days ago. A user without a recorded sign-in is
  not counted.

**Tokens, secrets and applications**:

- Access tokens stay valid for more than 12 hours, or refresh tokens for more than
  7 days.
- The key that signs access tokens is more than a year old.
- Service instances share one client secret between all of their bindings.
- An API credential can change users and roles.
- An `xsuaa` instance uses the deprecated `apiaccess` plan, which gives
  administrator access to users and roles.
- An application accepts redirect addresses that are too broad, or asks for access
  tokens that last more than 12 hours.

**Subaccounts**:

- A subaccount is not assessed, because the connection has no working credential
  for it.
- Beta features are enabled in a production subaccount.
- A subaccount does not say whether it is used for production.

Not checked:

- Users and role collections of directories.
- Cloud Foundry org and space roles, Kyma clusters, and Neo subaccounts.
- Your SAP Cloud Identity Services tenant, including its password rules and
  multi-factor authentication. SAP BTP does not report whether a user has a second
  factor.
- Members of identity provider groups that are mapped to a role collection. Only
  the number of mappings is visible.
- Entitlements, destinations, service bindings and the audit log.
- More than 100,000 applications or 25,000 administrators in one connection. An
  administrator is counted once for each subaccount. What is beyond that is shown
  as not assessed.

## Prerequisites

- A global account administrator. They provide the service plan and create the
  credential of the global account.
- An administrator of each subaccount you want checked.
- The [SAP BTP command line interface](https://help.sap.com/docs/btp/btp-cli-command-reference/btp-cli-command-reference)
  (`btp`), signed in to the global account, and `jq`. SAP offers API credentials
  only through this tool.
- The **global account ID**, a GUID. This command prints it:

```bash
btp get accounts/global-account
```

## Required access

| Credential | Why | Preflight check |
|---|---|---|
| Service key of the **Cloud Management Service** (`cis`) with the plan `central-viewer` | Reads the global account and the list of subaccounts. The plan can only read. | `auth`, `global_account`, `subaccounts` |

## Optional access

Without one of these, the part it covers is shown as not assessed. Everything
else still works.

| Credential | Unlocks | Preflight check |
|---|---|---|
| Read-only API credential of the **global account** | Global account administrators, and the security settings, identity providers and users of the global account | `global_account_credential` and the checks that start with `global_` |
| Read-only API credential of a **subaccount**, one for each | Every check of that subaccount except beta features and production use | `subaccount_credentials`, `subaccount_coverage` |

One connection holds up to 500 subaccount credentials. A subaccount without one
is listed as not assessed, never as clean. If you remove a subaccount's credential
later, its last results stay until you add a new one or the subaccount is deleted.

!!! info "No write access"
    The connector only sends read requests. It refuses an API credential that was
    created without the read-only option, because such a credential can create
    users and make them administrators. Some of SAP's answers contain private
    keys or client secrets next to the settings. They are dropped as the answer
    is read and are never stored.

!!! danger "Do not use your own login or the `apiaccess` plan"
    The connector never needs the user name and password of a person. A service
    key of `xsuaa` with the plan `apiaccess` also does not work here. It has full
    access, and SAP has deprecated it.

## Create the credentials

The commands write each credential to a file in the current directory. Use an
empty directory, because the last step collects the files by name. SAP shows the
secret of an API credential only when you create it.

### 1. Service key for the subaccount list

Choose one subaccount to hold the service instance. It can be any subaccount of
the global account.

```bash
umask 077
HOST_SUBACCOUNT="<subaccount-id>"

btp assign accounts/entitlement --to-subaccount "$HOST_SUBACCOUNT" \
  --for-service cis --plan central-viewer --amount 1

btp create services/instance --subaccount "$HOST_SUBACCOUNT" \
  --offering-name cis --plan-name central-viewer --name limacharlie-viewer \
  --parameters '{"grantType":"clientCredentials"}'

btp create services/binding --subaccount "$HOST_SUBACCOUNT" \
  --instance-name limacharlie-viewer --name limacharlie-viewer-key

btp --format json get services/binding --subaccount "$HOST_SUBACCOUNT" \
  --name limacharlie-viewer-key | jq '.credentials' > cis.json
```

The instance can take a minute to become ready. If creating the binding fails,
wait and run that command again.

You can also do this in the SAP BTP cockpit. Open the subaccount, go to
**Services → Instances and Subscriptions**, create an instance of
**Cloud Management Service** with the plan **central-viewer**, select **Other** as
the runtime environment, and add a binding. Save its JSON as `cis.json`.

### 2. API credential of the global account

`<subdomain>` is the subdomain of the global account, which
`btp get accounts/global-account` also prints.

```bash
btp --format json create security/api-credential --name limacharlie \
  --read-only true --global-account "<subdomain>" > global.json
```

### 3. API credential of each subaccount

Run this for every subaccount you want checked:

```bash
SUBACCOUNT="<subaccount-id>"
btp --format json create security/api-credential --name limacharlie \
  --read-only true --subaccount "$SUBACCOUNT" > "subaccount-$SUBACCOUNT.json"
```

`btp list accounts/subaccount` prints the IDs. For a new subaccount, create its
credential in the same way and add it to the secret.

## Create the credentials secret

The secret holds the JSON from SAP, unchanged, in three fields:

```json
{
  "cis": {
    "endpoints": {"accounts_service_url": "https://accounts-service.cfapps.eu10.hana.ondemand.com"},
    "uaa": {
      "clientid": "<client-id>",
      "clientsecret": "<client-secret>",
      "url": "https://example.authentication.eu10.hana.ondemand.com"
    }
  },
  "global_account": {
    "tenantid": "<global-account-id>",
    "clientid": "<client-id>",
    "clientsecret": "<client-secret>",
    "tokenurl": "https://example.authentication.eu10.hana.ondemand.com/oauth/token",
    "apiurl": "https://api.authentication.eu10.hana.ondemand.com",
    "read-only": true
  },
  "subaccounts": [
    {
      "tenantid": "<subaccount-id>",
      "clientid": "<client-id>",
      "clientsecret": "<client-secret>",
      "tokenurl": "https://example-prod.authentication.eu10.hana.ondemand.com/oauth/token",
      "apiurl": "https://api.authentication.eu10.hana.ondemand.com",
      "read-only": true
    }
  ]
}
```

| Field | Required | Value |
|---|:--:|---|
| `cis` | Yes | The service key from step 1 |
| `global_account` | No | The API credential from step 2 |
| `subaccounts` | No | A list of the API credentials from step 3 |

SAP's JSON has more fields than this example. You can leave them in. The addresses
must be SAP's own, ending in `.hana.ondemand.com`, or in `.platform.sapcloud.cn`
for the regions in China. Any other address is refused before a request is sent.

This command builds the file from steps 1 to 3:

```bash
jq -n --slurpfile cis cis.json --slurpfile ga global.json \
  --slurpfile subs <(cat subaccount-*.json) \
  '{cis: $cis[0], global_account: $ga[0], subaccounts: $subs}' > sap-btp-secret.json
```

If you skipped step 2, leave out `--slurpfile ga global.json` and
`global_account: $ga[0],`. If you skipped step 3, leave out the `subs` line and
`subaccounts: $subs`.

For CLI setup, store it:

```bash
jq -Rs '{secret: .}' sap-btp-secret.json \
  | limacharlie secret set --key sap-btp --enabled \
  && rm -f sap-btp-secret.json cis.json global.json subaccount-*.json
```

`jq -Rs` builds the secret record's `{"secret": "..."}` envelope without
putting the credential in process arguments. The files are removed only after a
successful write. In the web app, paste the content of `sap-btp-secret.json` into
**New secret**, then delete the files.

## Create the provider record

`provider.yaml`:

```yaml
provider_type: sap_btp
sap_btp_global_account: "0f1e2d3c-4b5a-4978-8796-a5b4c3d2e1f0"
credentials: hive://secret/sap-btp
internal_domains: [example.com]
refresh: 6h
```

In the web app: **Add provider → SAP BTP**, then set **Global account ID**,
**Credentials**, and **Refresh interval**.

## Verify

```bash
limacharlie cloudsec provider test --input-file provider.yaml
```

The test signs in with every credential. It reads the settings of the global
account and of the first 10 subaccounts.

| Check | Required | Meaning if it fails |
|---|:--:|---|
| `auth` | Yes | SAP rejected the `cis` key. Nothing can be read. |
| `global_account` | Yes | The global account cannot be read, or the key belongs to a different one. |
| `subaccounts` | Yes | The subaccounts cannot be listed. |
| `subaccount_coverage` | No | Some subaccounts have no API credential and are shown as not assessed. The message says how many. |
| `subaccount_match` | No | Only shown when a credential belongs to a subaccount outside this global account. It is ignored. |
| `global_account_credential` | No | The API credential of the global account is missing or was rejected. |
| `subaccount_credentials` | No | At least one subaccount credential was rejected. |
| `read_only`, `global_read_only` | No | A credential can also change users, roles or identity providers. Replace it. |
| `security_settings`, `global_security_settings` | No | Token lifetimes, signing keys, trusted domains and client secrets are not assessed. |
| `identity_providers`, `global_identity_providers` | No | Identity providers and automatic user creation are not assessed. |
| `role_collections`, `global_role_collections` | No | Administrators are not assessed. |
| `applications` | No | Redirect addresses, token lifetimes and deprecated plans of applications are not assessed. |
| `users`, `global_users` | No | Inactive users are not assessed. |

## Troubleshooting

| `provider test` result | Cause | Fix |
|---|---|---|
| `the scope must be the global account ID` | The value is a name or a subdomain | Use the GUID from `btp get accounts/global-account` |
| `it belongs to global account ..., not the connected account` | The `cis` key was created in another global account | Create the key in a subaccount of the account you are connecting |
| `is a full-access credential ("read-only": false)` | The API credential was created without `--read-only true` | Create a read-only one, and delete the other with `btp delete security/api-credential` |
| `is a certificate credential, which is not supported` | The credential was created with the `--certificate` option | Create it again without that option |
| `global_account.tenantid is ..., not the connected global account` | A subaccount credential was pasted under `global_account` | Move it to the `subaccounts` list |
| `is not an SAP address of the form ...` | An address in the JSON was edited, or is not one of SAP's | Paste the JSON exactly as SAP returned it |
| `SAP rejected the credential` | The credential was deleted, or the secret is incomplete | Create a new credential and update the secret |
| One surface fails with `HTTP 403` | The credential may not read that part | Check that it was created for that same account level. If it was, contact support and include the message |
| A resource you deleted in SAP BTP is still listed | Part of the last read was refused, so nothing was removed | Fix the failing check. The next complete read removes it |
