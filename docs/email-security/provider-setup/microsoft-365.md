# Microsoft 365

--8<-- "includes/email-security-availability.md"

A Microsoft 365 connection reads and remediates Exchange Online mail over
Microsoft Graph, using an **application-only** credential. There is no mail
routing change, no connector, and no transport rule: the product is not in the
delivery path.

**Auth model:** an **Entra ID app registration** (service principal) with a
**client secret** and Microsoft Graph **application** permissions, admin-consented
tenant-wide.

## Prerequisites

- Permission to create an app registration (**Application Developer** or higher).
- Permission to **grant tenant-wide admin consent** (**Privileged Role
  Administrator** or **Global Administrator**).
- Your **tenant ID** (Entra ID → Overview).
- Mailboxes on Exchange Online. A user without an Exchange Online mailbox is not
  discovered, because there is no mail to protect.

## Required permissions

Both are **Application** permissions on Microsoft Graph, and both need admin
consent.

| Grant | Why | Connection-test check |
|---|---|---|
| **Mail.ReadWrite** | Read raw message bytes, and perform every remediation: quarantine, trash, move to spam, restore, apply and remove a banner | `mail_write` |
| **User.Read.All** | Enumerate the tenant's users to discover which mailboxes to protect | `mailbox_read` |

## Optional permissions

| Grant | Unlocks | Without it |
|---|---|---|
| **ExchangeMessageTrace.Read.All** (Microsoft Graph) | Provider quarantine, spam filtering and delivery-failure visibility | Message-trace coverage reports `not_granted`; ingestion continues |
| **SecurityAnalyzedMessage.ReadWrite.All** (Microsoft Graph, optional beta) | Hosted quarantine and move-to-Inbox restore; requires Defender for Office 365 Plan 2 | Microsoft target reports `not_granted` and quarantine records its LC-folder fallback |
| **ActivityFeed.Read** (Office 365 Management APIs) | Hosted-quarantine release requests and release/denial history from Audit.General | Release-activity coverage reports `not_granted`; ingestion continues |
| **GroupMember.Read.All** (or **Group.Read.All**) | Only for a connection scoped by `include_groups`: reading the groups' members, so only they are protected | A group-scoped connection reports an error naming the permission, and protects none of the groups' members. Check `group_scope` fails. Not needed without `include_groups` |
| **Mail.Send** | Reporter auto-replies — the templated acknowledgement sent to a person who reported a message | Reporter replies are **refused by name**, reported as an explicitly unavailable capability rather than silently skipped. Everything else is unaffected. Check `mail_send` reports `skipped`. |

!!! info "Why the consented set is readable at all"
    Microsoft Graph authorizes at call time, so the only read-only view of what
    was actually consented is the `roles` claim on the app's own access token.
    That is what the connection test reads — which means `mail_send` can be
    checked without sending a message to find out.

!!! danger "Application permissions, not delegated"
    Graph permissions must be added under **Application permissions**. Delegated
    permissions require a signed-in user and leave the connection failing after
    consent looks granted.

Message trace additionally requires the tenant service principal for Microsoft's
application `8bd644d1-64a1-4d4b-ae52-2e0cbf64e373`. Granting the app permission
alone does not provision that prerequisite, and it is the most common reason message
trace stays `not_granted` after consent. An administrator creates it once per tenant
with either of these:

```powershell
# Microsoft Graph PowerShell
Connect-MgGraph -Scopes "Application.ReadWrite.All"
New-MgServicePrincipal -AppId 8bd644d1-64a1-4d4b-ae52-2e0cbf64e373
```

```bash
# Azure CLI (also available in Azure Cloud Shell)
az ad sp show --id 8bd644d1-64a1-4d4b-ae52-2e0cbf64e373 >/dev/null 2>&1 \
  || az ad sp create --id 8bd644d1-64a1-4d4b-ae52-2e0cbf64e373
```

Microsoft notes that provisioning can take several hours to take effect. Coverage
recovers on its own at the next poll after that; nothing needs to change on the
connection. Microsoft's
[message trace onboarding guide](https://learn.microsoft.com/en-us/exchange/monitoring/trace-an-email-message/graph-api-message-trace)
also shows a Graph Explorer alternative.

!!! note "Microsoft 365 GCC tenants"
    Microsoft does not currently offer the message trace Graph API to Microsoft 365
    GCC (US government) tenants and refuses the call even with the permission and
    service principal in place. Message-trace coverage then reports `unsupported`
    rather than `not_granted`, and there is nothing to grant. Mail ingestion and
    remediation are unaffected. Until the permission is granted the feed still
    shows `not_granted`; it moves to `unsupported` after the first poll with the
    grant in place.

For release activity, select **Office 365 Management APIs → Application
permissions → ActivityFeed.Read** separately from Microsoft Graph, grant admin
consent, and enable unified audit logging. The connection uses a separate
Management API token and starts its own Audit.General subscription. Feed records
can be delayed after a subscription starts. See Microsoft's
[Management API setup](https://learn.microsoft.com/en-us/office/office-365-management-api/get-started-with-office-365-management-apis)
and [activity API reference](https://learn.microsoft.com/en-us/office/office-365-management-api/office-365-management-activity-api-reference).
See [Provider Quarantine](../provider-quarantine.md) for the coverage states.

## Create the app registration

An app registration gives Email Security its own identity in Microsoft 365, so
it can connect without using your personal password.

<span id="alternative-azure-cli"></span>

=== "Web console"

    1. Sign in to the [Microsoft Entra admin center](https://entra.microsoft.com/).
       Check that you are in the directory that owns the mailboxes.
    2. Open **Entra ID → App registrations → New registration**. Enter a name such
       as `LimaCharlie Email Security` and select accounts in this directory only
       (single tenant). Register the app.
    3. On the app's **Overview** page, copy **Application (client) ID** and
       **Directory (tenant) ID**. Keep both for the credential below.
    4. Open **Certificates & secrets → Client secrets → New client secret**.
       Choose an expiry in line with your organization's policy. Copy the **Value**
       immediately; the **Secret ID** is not the credential. Record its expiry so
       your administrator can replace it before access stops.
    5. Open **API permissions → Add a permission → Microsoft Graph → Application
       permissions**. Add the required Graph permissions and any optional Graph
       permissions you intend to use.
    6. For release activity, choose **Add a permission → APIs my organization
       uses → Office 365 Management APIs → Application permissions** and add
       **ActivityFeed.Read** separately.
    7. Select **Grant admin consent** for your directory. If you cannot, ask a
       Privileged Role Administrator or Global Administrator to grant it. Confirm
       that the permissions show consent granted before continuing.

    Microsoft's [app registration guide](https://learn.microsoft.com/en-us/entra/identity-platform/quickstart-register-app)
    and [admin consent guide](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/grant-admin-consent)
    explain the portal steps and administrator roles.

=== "Cloud Shell / CLI"

    Use this only if you already use the Azure CLI. Sign in with `az login`, confirm
    the intended tenant, and have an administrator available to grant consent.

    ```bash
    TENANT_ID=$(az account show --query tenantId -o tsv)

    APP_ID=$(az ad app create --display-name lc-email-security --query appId -o tsv)
    az ad sp create --id "$APP_ID"

    az ad app credential reset --id "$APP_ID" --years 2 --append \
      --display-name lc-email-security --query password -o tsv   # capture this once

    GRAPH=00000003-0000-0000-c000-000000000000

    # Resolve each app-role id from Graph itself rather than pasting a GUID.
    # Mail.Send is optional; add GroupMember.Read.All only if you scope by include_groups.
    for PERM in Mail.ReadWrite User.Read.All Mail.Send; do
      ROLE_ID=$(az ad sp show --id "$GRAPH" \
        --query "appRoles[?value=='$PERM'].id | [0]" -o tsv)
      az ad app permission add --id "$APP_ID" --api "$GRAPH" \
        --api-permissions "$ROLE_ID=Role"
    done

    az ad app permission admin-consent --id "$APP_ID"
    ```

=== "Optional visibility grants (Cloud Shell)"

    Run this separately only if you want provider visibility. Keep the `APP_ID`
    from the registration above, provision the message-trace prerequisite, and
    enable unified audit logging for release activity. Admin consent is required.

    ```bash
    GRAPH=00000003-0000-0000-c000-000000000000

    # Message-trace prerequisite: Microsoft's own service principal (see above).
    TRACE_SP=8bd644d1-64a1-4d4b-ae52-2e0cbf64e373
    az ad sp show --id "$TRACE_SP" >/dev/null 2>&1 || az ad sp create --id "$TRACE_SP"

    TRACE_ROLE=$(az ad sp show --id "$GRAPH" \
      --query "appRoles[?value=='ExchangeMessageTrace.Read.All'].id | [0]" -o tsv)
    az ad app permission add --id "$APP_ID" --api "$GRAPH" \
      --api-permissions "$TRACE_ROLE=Role"

    # Release activity is a DIFFERENT resource, not Microsoft Graph.
    MANAGEMENT=c5393580-f805-4401-95e8-94b7a6ef2fc2
    az ad sp show --id "$MANAGEMENT" >/dev/null 2>&1 || az ad sp create --id "$MANAGEMENT"
    ACTIVITY_ROLE=$(az ad sp show --id "$MANAGEMENT" \
      --query "appRoles[?value=='ActivityFeed.Read'].id | [0]" -o tsv)
    az ad app permission add --id "$APP_ID" --api "$MANAGEMENT" \
      --api-permissions "$ACTIVITY_ROLE=Role"

    az ad app permission admin-consent --id "$APP_ID"
    ```

!!! danger "`credential reset` clears existing secrets"
    Without `--append`, `az ad app credential reset` **removes every existing
    password and certificate** on the app before adding the new one.

!!! tip "Restricting which mailboxes the app can reach"
    Exchange Online can limit an application's mailbox access at the tenant side
    (application access policies / RBAC for Applications). That is complementary
    to the connection record's own `scope`: the record decides which mailboxes
    the product *asks for*, and the tenant policy decides which ones Exchange
    *permits*. Mailboxes the tenant refuses are tolerated rather than fatal, so
    set the record's `scope` to match the tenant policy — then the coverage
    numbers reflect a decision you made rather than a refusal you have to
    reverse-engineer.

## Store the credential

In the setup wizard's **Connection details**, find **Credential → Add New**.
Name the secret `m365-mail`. In **Secret**, paste the JSON below, replacing all
three placeholders with the values you copied. Select **Create** to save it
immediately and select it for the connection. Keep it enabled and do not add an
outer `secret` property. You can also select an existing secret from the picker.

```json
{"tenant_id": "<tenant-id>", "client_id": "<application-client-id>", "client_secret": "<the-secret-value>"}
```

Alternatively, save the same JSON as `m365-credential.json` and use the configured
LimaCharlie CLI:

```bash
jq -Rs '{secret: .}' m365-credential.json \
  | limacharlie secret set --key m365-mail --enabled --oid $OID \
  && rm -f m365-credential.json
```

## Create the connection

In the console: **Email Security → Settings → add a connection → Microsoft 365**.
Select `m365-mail` under **Credential** and choose a small set of mailboxes for
your first test. Review and save. The diagnostic opens after saving if you have
permission; select **Run connection test**. You can also open it from Settings.
The connection stores a reference to the selected secret, not a second copy of
the credential.

Continue with [verify access and your first message](../getting-started.md#4-test-access).

As code:

```yaml
# m365.yaml
provider: m365
credentials: hive://secret/m365-mail
scope:
  include_addresses:
    - pilot@corp.example
ingest:
  mode: auto
  backfill_days: 14
features:
  outbound_observation: true
```

Replace `pilot@corp.example` with your pilot mailbox addresses. If you later
configure `features.reports_mailbox`, use an existing mailbox and include it
in this scope too; otherwise user reports cannot arrive. Omitting `scope`
or leaving its include lists empty covers **every discovered mailbox**, subject
to exclusions and any domain filter. `include_addresses` and `exclude_addresses`
entries must contain `@`; `domains` entries must be bare domains containing a dot,
with no `@` or slash. Exclusions win over inclusions. To protect a group's
members instead of listing addresses, use `include_groups` with each group's
object ID or mail address (this needs `GroupMember.Read.All`). See
[Protecting a subset of mailboxes with groups](../providers.md#protecting-a-subset-of-mailboxes-with-groups).

`ingest.backfill_days` accepts **0–90**, default **14**. `0` disables the initial
connection-setup history pass; it does not delete already indexed mail and is
not a privacy cutoff for recovery. If a Gmail history ID or Graph delta token
expires, recovery can re-walk the default **14-day** window even when this value
is `0`. See [backfill cleanup](../providers.md#cleaning-up-an-unwanted-backfill)
before changing retention to remove indexed history.

Read the [enforcement model](../policy.md#mode) before enabling actions:
connections start with alert-only automation, and manual actions in an alert-only
organization need an explicit `--force` override.

```bash
limacharlie hive set --hive-name mailsec_provider --key m365-prod \
  --input-file m365.yaml --enabled --oid $OID
```

The full field reference is in [Connecting Providers](../providers.md#the-connection-record).

## Verify

```bash
limacharlie mailsec connection test m365-prod --oid $OID --output yaml
```

| Check | Required | Meaning if it fails |
|---|:--:|---|
| `credential` | ✅ | The tenant/client/secret triple was rejected, or the client secret expired |
| `mailbox_read` | ✅ | `User.Read.All` not consented — no mailbox can be discovered. Also fails when the directory genuinely returns no mailboxes |
| `mail_write` | ✅ | `Mail.ReadWrite` not consented — nothing can be read or remediated |
| `provider_quarantine` | — | Message trace permission missing; optional capability unavailable |
| `release_requests` | — | Management Activity permission missing or not evaluated; optional capability unavailable |
| `mail_send` | — | `Mail.Send` not consented; reporter replies unavailable. Reported as `skipped`, and `ok` stays true |
| `microsoft_quarantine` | — | `SecurityAnalyzedMessage.ReadWrite.All` not consented; [Microsoft hosted quarantine](#optional-hosted-quarantine-permission) is unavailable. Reported as `skipped`, and `ok` stays true |
| `group_scope` | ✅ (only with `include_groups`) | `GroupMember.Read.All` (or `Group.Read.All`) not consented, a group does not exist, or an entry is not a group object ID or mail address. Each failing group is named. Present only when the connection sets `include_groups` |

!!! warning "A passing `provider_quarantine` check does not prove message trace works"
    The connection test reads the permissions consented to the app. It cannot see
    whether Microsoft's message-trace service principal exists or whether the tenant
    is GCC. Those show up only after the first message-trace poll, as `not_granted`
    or `unsupported` coverage on the connection.

## How ingestion works

- **Discovery** enumerates users with mailboxes and reconciles the mailbox
  inventory, re-syncing periodically.
- **Change notifications**: one Microsoft Graph subscription per mailbox on
  `/users/{id}/messages`, delivered to a dedicated public receiver that validates
  and enqueues **routing identifiers only** — no subject, sender or body ever
  passes through it. Lifecycle notifications arrive on a separate endpoint and
  drive reauthorization, recreation and gap backfill.
- **Fetch**: on notification, the raw MIME is fetched, parsed, enriched, judged,
  persisted and emitted. Only folders that mean "delivered" are analyzed as
  inbound; Sent is processed as `direction: outbound`, observation-only.
- Subscriptions are renewed well before expiry, and the renewal sweep reconciles
  the provider's subscription set against ours.

## Remediation semantics

| Action | What happens in Exchange Online |
|---|---|
| `quarantine_message` | Moved to a **hidden** `LC Quarantine` folder we create in the mailbox — invisible to the user, fully restorable |
| `trash_message` | Moved to **Recoverable Items**. Invisible to the user and recoverable by an admin; this is deliberately *not* Deleted Items |
| `move_to_spam` | Moved to the Junk Email folder |
| `restore_message` | Moved back to the folder it came from, which we recorded at quarantine time. If that is unknown it goes to the Inbox — a message the customer asked to have back belongs somewhere they will find it |
| `banner_message` / `unbanner_message` | The body is edited **in place** with a fixed, sanitized banner block carrying an idempotency marker, so it is never applied twice and can be removed cleanly. The message keeps its provider id |

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `credential` fails with `invalid_client` | Stored the secret **ID** instead of its **Value**, or the secret expired | Re-mint the secret and update the secret record |
| `mail_write` fails after consent | Permissions added as *Delegated*, or admin consent not actually granted | Re-add under *Application permissions* and grant tenant-wide admin consent |
| `mailbox_read` reports no mailboxes | Wrong tenant, or the users have no Exchange Online mailbox | Confirm the tenant, confirm licensing |
| Some mailboxes never become `protected` | An Exchange application access policy denies the app for those mailboxes | Widen the policy, or exclude those mailboxes in the record's `scope` so coverage reflects a decision rather than a refusal |
| Attachment analysis looks incomplete | Defender **Safe Attachments in Dynamic Delivery mode** detaches the attachment from the delivered message | Use Block mode if you want attachments analyzed post-delivery |
| Everything fails at `credential` after months of working | Client secrets expire | Re-mint before expiry and update the secret record; nothing else changes |
| Message trace stays `not_granted` although `ExchangeMessageTrace.Read.All` is consented and `provider_quarantine` passes | Microsoft's message-trace service principal (`8bd644d1-64a1-4d4b-ae52-2e0cbf64e373`) was never created in the tenant | Create it as shown in [Optional permissions](#optional-permissions), then allow a few hours for Microsoft to provision it. While provisioning, coverage can briefly show `error` |
| Message trace shows `unsupported` | The tenant is Microsoft 365 GCC, where Microsoft does not offer the message trace API | Nothing to fix. Mail ingestion and remediation are unaffected |

### Optional hosted quarantine permission

The Microsoft target is off by default and separate from visibility. Grant the Graph
**application** permission `SecurityAnalyzedMessage.ReadWrite.All` and admin consent
only when opting into the [Microsoft quarantine beta](../provider-quarantine.md#optional-microsoft-quarantine-target-beta).
It requires Defender for Office 365 Plan 2; consent and successful analyzed-email
reads cannot prove licensing. A licensing or permission refusal records the LC-folder
fallback rather than silently claiming Microsoft quarantine succeeded.

For Azure CLI users, run this separately with the app registration's `APP_ID` and
Graph resource ID from the setup above, then grant admin consent:

```bash
HOSTED_ROLE=$(az ad sp show --id "$GRAPH" \
  --query "appRoles[?value=='SecurityAnalyzedMessage.ReadWrite.All'].id | [0]" -o tsv)
az ad app permission add --id "$APP_ID" --api "$GRAPH" \
  --api-permissions "$HOSTED_ROLE=Role"
az ad app permission admin-consent --id "$APP_ID"
```
