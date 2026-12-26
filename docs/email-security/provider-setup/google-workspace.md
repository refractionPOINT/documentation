# Google Workspace

--8<-- "includes/email-security-availability.md"

A Google Workspace connection reads and remediates Gmail through the Gmail API,
using a **service account with domain-wide delegation**. There is no mail
routing change and no content compliance rule: the product is not in the
delivery path.

Workspace needs setup that Microsoft 365 does not, and the reason is worth
stating once: **Gmail will only publish change notifications to a Pub/Sub topic
in the service account's own Google Cloud project.** That topic and its
subscription are therefore yours, in your project, and the same service account
that reads mail is the one that reads the subscription — so a Workspace
connection still needs exactly one credential.

**Auth model:** a Google Cloud **service account** whose numeric OAuth2 client ID
is authorized in your Workspace admin console for a specific list of scopes,
impersonating a Workspace admin.

## Prerequisites

- A Google Cloud project you control (it can be a new, empty one).
- **Super Admin** access to the Workspace admin console, to authorize
  domain-wide delegation.
- A Workspace administrator address for the service account to impersonate.

## Scopes

| Scope | Required | What it buys | Without it |
|---|:--:|---|---|
| `https://www.googleapis.com/auth/admin.directory.user.readonly` | ✅ | Read the list of users in your domain, so we know which mailboxes to protect | No mailbox can be discovered, so nothing is protected at all |
| `https://www.googleapis.com/auth/gmail.modify` | ✅ | Read messages, change their labels, and move them to trash. It does **not** permit permanent deletion | No mail can be analyzed, quarantined or restored |
| `https://www.googleapis.com/auth/admin.directory.group.member.readonly` | — | Only for a connection scoped by `include_groups`: read the groups' members, so only they are protected | A group-scoped connection reports an error naming the scope, and protects none of the groups' members. Not needed without `include_groups` |
| `https://mail.google.com/` | — | Insert and delete messages, which is the only way to place a warning banner on delivered mail — Gmail has no API to edit a message in place. Also enables reporter auto-replies | Everything works except banners and reporter replies. Quarantine, trash, restore and move-to-spam are unaffected. Grant it only if you want those; it is broader access than the rest |

!!! info "Mail *configuration* is a different product"
    Scopes such as `gmail.settings.basic` are not part of this connection.
    Diffable mail configuration — forwarding rules, delegation, transport rules,
    DKIM/SPF/DMARC posture — belongs to
    [Cloud Security](../../cloud-security/provider-setup/google-workspace.md),
    which collects it as posture findings. Email Security owns the *messages*.

## Which console does what?

Keep these tabs open:

| Console | What you do there |
|---|---|
| [Google Cloud](https://console.cloud.google.com/) | Create the service account (the application's identity), download its key, and configure notifications. |
| [Google Admin](https://admin.google.com/) | Authorize that identity to access Workspace users' mail. This is called **domain-wide delegation**. |
| LimaCharlie | Store the key securely and configure the connection. |

A **Pub/Sub topic** receives Gmail's new-mail notifications. A **pull subscription**
lets LimaCharlie retrieve those notifications. Both belong to your Google Cloud
project; they do not replace or reroute email.

## Fastest path: one setup script

One script does the whole Google Cloud side, walks you through the single
browser step Google requires, and can finish the LimaCharlie side too. It:

1. Enables the Gmail, Admin SDK, Pub/Sub and IAM APIs.
2. Creates the service account and its JSON key.
3. Creates the notification topic, lets Gmail publish to it, creates the pull
   subscription, and lets the service account read it.
4. Prints a **pre-filled Google Admin link** for domain-wide delegation. A
   Workspace Super Admin opens it and clicks **Authorize**; the script then
   checks that the authorization works.
5. Optionally stores the credential as a LimaCharlie secret, creates the
   connection, and runs the connection test including notification delivery.

It is safe to re-run: existing resources are reused, and a key file left by
an earlier run is reused. When the script has to create a new key, it offers
to delete the service account's older keys once the connection test passes
with the new one, so stale keys with mail access do not pile up. When something is
blocked, the script stops and says who needs to change what.

When the connection already existed, or the test needed retries while Google applied
permissions, the script restarts it after the test passes (a brief disable and enable,
settings unchanged), so mailboxes that failed earlier are retried now instead of at the
next full check up to 6 hours later. If the restart fails, the script says so; disable
and enable the connection in the web app instead.

**Organization policies.** Two common Google Cloud organization policies block
setup: Domain Restricted Sharing (`iam.allowedPolicyMemberDomains` or
`iam.managed.allowedPolicyMembers`), which rejects Gmail's Google-owned
publisher account, and the ban on service account keys
(`iam.disableServiceAccountKeyCreation` or
`iam.managed.disableServiceAccountKeyCreation`). When one blocks a step, the
script offers to apply a temporary exception **on this project only**. It does
the blocked step, then restores the policy as it was, including when you stop
it with Ctrl+C. If a restore cannot complete (for example the Cloud Shell
session is lost), the script prints the command to put the policy back when
it can; otherwise check the policy under **IAM & Admin → Organization
Policies**. The publisher grant and the key keep working after the policy is
restored. Accepting this needs the **Organization Policy Administrator** role
(`roles/orgpolicy.policyAdmin`) on the organization. Without a terminal, pass
`--allow-policy-exception` to accept. To read and change the policy, the script
enables the Organization Policy API (`orgpolicy.googleapis.com`) on the project
if it is not already on. Policy changes can take up to 15 minutes to apply, and
the script waits for them.

Organization policies are configured under **IAM & Admin → Organization
Policies**. The legacy and managed Domain Restricted Sharing policies are
separate entries. Changing one has no effect on the other, so check the
constraint the error names.

### Get gcloud

The script needs the Google Cloud CLI (`gcloud`), signed in as someone who can
create service accounts, keys and Pub/Sub resources in the project. The
project **Owner** role covers everything; otherwise you need Service Usage
Admin, Service Account Admin, Service Account Key Admin and Pub/Sub Admin.

=== "Google Cloud Shell (no install)"

    1. Open [Cloud Shell](https://shell.cloud.google.com/) in your browser and
       sign in with your Google Cloud account. `gcloud`, `python3`, `openssl`
       and `curl` are already installed and signed in.
    2. If you have more than one project, select the one to use:
       `gcloud config set project <YOUR_PROJECT_ID>`. List them with
       `gcloud projects list`. A new, empty project is fine:
       `gcloud projects create <NEW_PROJECT_ID>`.

=== "Your own computer"

    1. Install the Google Cloud CLI by following
       [Google's install guide](https://cloud.google.com/sdk/docs/install)
       for your operating system. `python3`, `openssl` and `curl` must also be
       installed (they are on macOS and most Linux distributions).
    2. Sign in: `gcloud auth login`. This opens a browser to authorize the CLI.
    3. Select the project: `gcloud config set project <YOUR_PROJECT_ID>`.

### Run it

```bash
curl -fsSLO https://docs.limacharlie.io/assets/files/limacharlie-gworkspace-setup.sh
bash limacharlie-gworkspace-setup.sh
```

The script asks for the project, the Workspace administrator address the
service account acts as, and whether to include the optional
`https://mail.google.com/` scope. The administrator address is a **person's
Workspace account with admin rights**, such as the one you sign in to Google
Admin with. It is not a service account address. You can read it before running it; every
step is commented. Run `bash limacharlie-gworkspace-setup.sh --help` for flags
that answer the questions up front.

**To finish in LimaCharlie from the same run**, have two values ready when the
script asks:

- Your organization ID (UUID), shown in the web app under **Organization
  Settings → Access Management → REST API**.
- An organization API key, created on that same page, with `secret.get`,
  `secret.set`, `mailsec_provider.get`, `mailsec_provider.set` and
  `mailsec.act`. `secret.get` lets the script check an existing secret before
  replacing it, so a key for another service account is never overwritten
  without asking. The key is read without being echoed and is not saved.
  You can also pass it as the `LC_API_KEY` environment variable.

The script then asks which mailboxes to protect (press Enter for every
mailbox; billing is per protected mailbox), saves the credential as the
`gws-mail` secret and the connection as `gworkspace`, and runs the
connection test with notification delivery. When the test passes it deletes
the local key file.

If you skip the LimaCharlie part, the script prints what to paste into
**Email Security → Settings → Add connection → Google Workspace**: the
credential file it wrote (already including `admin_email`), the topic and
the subscription. In Cloud Shell, `cloudshell download
limacharlie-gworkspace-credential.json` downloads the file. Delete it once the
connection test passes.

!!! note "The delegation link"
    The link opens **Google Admin → Security → Access and data control → API
    controls → Manage Domain Wide Delegation** with the client ID and scopes
    filled in. It replaces any scopes already authorized for that client ID,
    which is what you want for a service account dedicated to LimaCharlie.
    Google can take a few minutes, and occasionally up to 24 hours, to apply
    the change; the script keeps checking for a couple of minutes and you can
    re-run it later.

The rest of this page describes the same steps done by hand.

## Setup steps

Choose **Web console** to use browser forms or **Cloud Shell / CLI** to run
commands. Complete each step once; the tabs are alternative ways to create the
same resources. Step 3 requires the Workspace Admin console whichever path you
choose.

For command tabs, open **Cloud Shell** in Google Cloud (the terminal icon).
It includes `gcloud`. Replace `<YOUR_PROJECT_ID>` with the project ID shown in
the Google Cloud project selector. After downloading the key, replace
`<SERVICE_ACCOUNT_EMAIL>` with its `client_email` value. The LimaCharlie
wizard can also fill these values into its setup commands for you.

### 1. Create a service account and download its JSON key

=== "Web console"

    1. In Google Cloud, select the project you want to use for Email Security.
    2. Open **IAM & Admin → Service Accounts → Create service account**, choose a
       name such as `limacharlie-mail`, and create it. You do not need a broad project
       role for mail access; the scoped Pub/Sub grant is added in step 7.
    3. Open the service account, then **Keys → Add key → Create new key → JSON**.
       Download the key. If your organization's policy blocks key creation, ask
       your Google Cloud administrator to resolve that before continuing.
    4. In the service account details, find its **OAuth 2 client ID** for domain-wide
       delegation. This is a number, not the service account's email address.

=== "Cloud Shell / CLI"

    In Cloud Shell, select your project and run:

    ```bash
    gcloud iam service-accounts create limacharlie-mail \
      --display-name="LimaCharlie Email Security" --project=<YOUR_PROJECT_ID>

    gcloud iam service-accounts keys create mailsec-key.json \
      --iam-account=limacharlie-mail@<YOUR_PROJECT_ID>.iam.gserviceaccount.com \
      --project=<YOUR_PROJECT_ID>
    ```

    Use Cloud Shell's **Download file** action to download `mailsec-key.json`.
    If key creation is blocked by organization policy, ask your Google Cloud
    administrator to resolve it. The key includes the numeric `client_id` needed
    in step 3.

The downloaded JSON contains `project_id`, `client_email`, and `client_id`.
You will use the first two in the LimaCharlie wizard and the numeric client ID
in Google Admin. Keep the key intact, including the private key's escaped line
breaks. Google's [credential creation guide](https://developers.google.com/workspace/guides/create-credentials)
provides the current console steps.

### 2. Enable the APIs

=== "Web console"

    1. In Google Cloud, select the project that owns the service account.
    2. Open **APIs & Services → Library**. Search for and open **Gmail API**, then
       select **Enable**. If it is already enabled, leave it enabled.
    3. Repeat for **Admin SDK API** and **Cloud Pub/Sub API**.
    4. Under **APIs & Services → Enabled APIs & services**, confirm all three are
       listed for this project.

    API IDs: `gmail.googleapis.com`, `admin.googleapis.com`, and
    `pubsub.googleapis.com`. See Google's [API enablement guide](https://docs.cloud.google.com/service-usage/docs/enable-disable).

=== "Cloud Shell / CLI"

    ```bash
    gcloud services enable gmail.googleapis.com admin.googleapis.com \
      pubsub.googleapis.com --project=<YOUR_PROJECT_ID>
    ```

### 3. Authorize the service account in the Workspace admin console

!!! important "Required even if you used Cloud Shell"
    Enabling Google Cloud APIs, running the setup script, and saving the JSON key
    do **not** grant access to Workspace mailboxes. Complete this manual step in
    **Google Admin**, using a Workspace **Super Admin** account.

1. Open [Google Admin](https://admin.google.com/) → **Security → Access and data
   control → API controls → Manage Domain Wide Delegation**.
2. Select **Add new**. For **Client ID**, copy the numeric `client_id` from the
   **same JSON key saved for this connection**. Do not use `client_email`, your
   administrator's address, or the Google Cloud project ID. If the client ID
   already has an entry, select **Edit** on that entry instead.
3. Paste **both required scopes together** into **OAuth scopes (comma-delimited)**:

    ```text
    https://www.googleapis.com/auth/admin.directory.user.readonly,https://www.googleapis.com/auth/gmail.modify
    ```

4. Select **Authorize**. Open **View details** on the entry and verify that both
   scopes are listed under the intended client ID. When editing, retain any
   existing scopes you still need; adding one must not remove the other.

**Optional — warning banners and reporter replies:** if you want these features,
use this combined list instead. It includes both required scopes plus broader
mail access:

```text
https://www.googleapis.com/auth/admin.directory.user.readonly,https://www.googleapis.com/auth/gmail.modify,https://mail.google.com/
```

**Optional — group scope:** if you will scope the connection with
`include_groups`, append
`,https://www.googleapis.com/auth/admin.directory.group.member.readonly` to the
line you paste (the setup script adds it with `--groups`). The administrator in
`admin_email` must be able to see those groups. Authorizing a delegation link
again replaces the client ID's scopes, so include this scope every time.

The `https://mail.google.com/` scope is **not required** for mailbox discovery,
analysis, quarantine, or restore. Leaving it out can produce an optional
`mail_full` failure in the connection test; that alone does not block collection.

**Checkpoint:** the entry shows your key's numeric client ID and every scope you
intended to authorize. If your organization requires another Super Admin to
approve the change, complete that approval. Then run the connection test again.
Authorization changes can take up to 24 hours to propagate, although they usually
apply sooner. See Google's [domain-wide delegation instructions](https://knowledge.workspace.google.com/admin/apps/control-api-access-with-domain-wide-delegation).

If the test still reports missing scopes, compare the saved credential's
`client_id` with the authorized entry and check the provider error details.
Also confirm `admin_email` names a real Workspace administrator. These messages
are remediation suggestions: a token error can have causes other than a
missing scope, so do not grant broader access just to clear every optional check.

*Verified by the `directory`, `mail_modify`, and optional `mail_full` checks.*

### 4. Create the notification topic

It **must** be in the same project as the service account — Gmail refuses a
topic in any other project.

=== "Web console"

    1. In that Google Cloud project, open **Pub/Sub → Topics → Create topic**.
    2. Set **Topic ID** to `mailsec-gmail-push`.
    3. Clear **Add a default subscription**; you will create the named subscription
       with the required settings in step 6. Leave the other optional features off.
    4. Select **Create** and confirm the topic appears in the list.

    See Google's [topic creation guide](https://docs.cloud.google.com/pubsub/docs/create-topic).

=== "Cloud Shell / CLI"

    ```bash
    gcloud pubsub topics create mailsec-gmail-push --project=<YOUR_PROJECT_ID>
    ```

### 5. Let Gmail publish to the topic

=== "Web console"

    1. In **Pub/Sub → Topics**, select `mailsec-gmail-push`. Open **Show info panel**
       if needed, then **Permissions → Add principal**.
    2. Enter `gmail-api-push@system.gserviceaccount.com` as the principal.
    3. Select **Pub/Sub Publisher** (`roles/pubsub.publisher`) and save. Apply this
       grant to the topic, not the entire project.
    4. Confirm this principal and role appear in the topic's permissions.

=== "Cloud Shell / CLI"

    ```bash
    gcloud pubsub topics add-iam-policy-binding mailsec-gmail-push \
      --project=<YOUR_PROJECT_ID> \
      --member="serviceAccount:gmail-api-push@system.gserviceaccount.com" \
      --role="roles/pubsub.publisher"
    ```

`gmail-api-push@system.gserviceaccount.com` is a Google-owned account outside
your organization; do not substitute your service account.

!!! warning "Domain Restricted Sharing can block this grant"
    `constraints/iam.allowedPolicyMemberDomains` can reject the binding with
    `FAILED_PRECONDITION`. Do not assume a service-agent exemption covers this
    publisher in `system.gserviceaccount.com`. Ask your organization policy
    administrator to make a temporary exception at this project, apply the
    publisher binding, then restore the restriction. Existing bindings survive
    restoration, but later IAM edits may require another exception. The
    [setup script](#fastest-path-one-setup-script) can apply and restore this
    exception for you.

    For `iam.managed.allowedPolicyMembers` or a custom constraint, have the
    administrator allow this principal under the applicable policy. See
    [Google's DRS guidance](https://docs.cloud.google.com/organization-policy/restrict-domains)
    and [Gmail notification setup](https://developers.google.com/workspace/gmail/api/guides/push).
    Workspace is push-only, so skipping the grant cannot be worked around by
    choosing a polling mode.

Verify the binding in the same project before continuing:

```bash
gcloud pubsub topics get-iam-policy mailsec-gmail-push --project=<YOUR_PROJECT_ID>
```

The output must list `serviceAccount:gmail-api-push@system.gserviceaccount.com`
under `roles/pubsub.publisher`. A successful policy read alone is not proof
that the binding exists.

*Verified by the `pubsub_watch` check.*

### 6. Create the subscription we read from

Create a **pull** subscription on the topic from step 4.

=== "Web console"

    1. Open **Pub/Sub → Subscriptions → Create subscription** in the same project.
    2. Set **Subscription ID** to `mailsec-gmail-push-sub` and choose the topic
       `mailsec-gmail-push` from this project.
    3. Select **Pull** as the delivery type. Set **Acknowledgement deadline** to
       **60 seconds** and leave the other settings at their defaults.
    4. Select **Create**. Confirm the subscription's topic and delivery type on
       its details page. If this subscription already exists, edit and verify it
       rather than creating a second subscription with a different name.

    See Google's [pull subscription guide](https://docs.cloud.google.com/pubsub/docs/create-subscription).

=== "Cloud Shell / CLI"

    ```bash
    gcloud pubsub subscriptions create mailsec-gmail-push-sub \
      --topic=mailsec-gmail-push --project=<YOUR_PROJECT_ID> --ack-deadline=60
    ```

### 7. Let us read the subscription

Grant access to the **same** service account you created in step 1.

=== "Web console"

    1. Open **Pub/Sub → Subscriptions** and select `mailsec-gmail-push-sub`.
    2. Open its information panel and **Permissions → Add principal**.
    3. Paste `client_email` from your JSON key, for example
       `limacharlie-mail@your-project.iam.gserviceaccount.com`.
    4. Select **Pub/Sub Subscriber** (`roles/pubsub.subscriber`) and save. Apply
       this grant to the subscription, not the entire project.
    5. Confirm the service account and role appear in the subscription's permissions.

    See Google's [Pub/Sub access-control instructions](https://docs.cloud.google.com/pubsub/docs/access-control#controlling_access_through_the_google_cloud_console).

=== "Cloud Shell / CLI"

    ```bash
    gcloud pubsub subscriptions add-iam-policy-binding mailsec-gmail-push-sub \
      --project=<YOUR_PROJECT_ID> \
      --member="serviceAccount:<SERVICE_ACCOUNT_EMAIL>" \
      --role="roles/pubsub.subscriber"
    ```

*Verified by the `pubsub_pull` check.*

## Store the credential

In the setup wizard's **Connection details**, choose **Credential → Add New**
and name the secret `gws-mail`. Paste the **complete downloaded JSON key** into
**Secret**, adding an `admin_email` property containing your Workspace
administrator's address as shown below. Select **Create**. The wizard saves and
selects the secret, then fills in the project ID and service account email from
the key. Keep the secret enabled. Do not replace the real private key with the
abbreviated example or wrap the JSON in an extra `secret` property.

The secret is the service-account JSON key **plus** the Workspace administrator
address to impersonate:

```json
{
  "admin_email": "admin@corp.example",
  "type": "service_account",
  "project_id": "<YOUR_PROJECT_ID>",
  "private_key_id": "<key-id>",
  "private_key": "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n",
  "client_email": "<SERVICE_ACCOUNT_EMAIL>",
  "client_id": "<numeric-oauth2-client-id>",
  "token_uri": "https://oauth2.googleapis.com/token"
}
```

Keep `project_id` in the stored key: Gmail quota is accounted to that credential
project, and the connection requires it. `admin_subject` is accepted as a
compatibility alias for `admin_email`; use `admin_email` for new credentials.

!!! warning "Cloud Security uses a different credential shape"
    This Email Security connection requires the flat key shown above, with
    `admin_email` at the top level. The delegated
    [Cloud Security Workspace credential](../../cloud-security/provider-setup/google-workspace.md#create-the-credentials-secret)
    instead nests the key under `service_account_json`. Do not reuse that wrapper
    here. The CLI's outer `secret` record envelope is separate from either
    product's credential JSON.

Alternatively, save the edited JSON as `gws-credential.json` and use the
configured LimaCharlie CLI:

```bash
jq -Rs '{secret: .}' gws-credential.json \
  | limacharlie secret set --key gws-mail --enabled --oid $OID \
  && rm -f gws-credential.json
```

Remove any remaining temporary copies of `mailsec-key.json` after the connection
test succeeds, including the Cloud Shell download copy.

## Create the connection

Open **Email Security → Settings → Add connection → Google Workspace**. Select
`gws-mail` under **Credential**. If you selected an existing secret, copy
`project_id` and `client_email` from its original key into the project ID and
service account email fields. If you just created the secret here, these fields
are filled automatically. Choose the mailboxes for your pilot.
The wizard uses `mailsec-gmail-push` and `mailsec-gmail-push-sub`, matching the
resources created above. Complete the checklist, review, and save.

Run the connection diagnostic after saving. Enable **Verify notification
delivery** to test Gmail notifications as well as access. Then follow
[verify your first message](../getting-started.md#5-confirm-mail-is-arriving).
Google's [notification setup guide](https://developers.google.com/workspace/gmail/api/guides/push)
explains the topic, subscription, and Gmail publisher grant.

### Alternative: LimaCharlie CLI

```yaml
# gws.yaml
provider: gworkspace
credentials: hive://secret/gws-mail
scope:
  include_addresses:
    - pilot@corp.example
ingest:
  mode: push
  backfill_days: 14
features:
  outbound_observation: true
  pubsub_topic: projects/<YOUR_PROJECT_ID>/topics/mailsec-gmail-push
  pubsub_subscription: projects/<YOUR_PROJECT_ID>/subscriptions/mailsec-gmail-push-sub
```

Replace `pilot@corp.example` with your pilot mailbox addresses. If you later
configure `features.reports_mailbox`, use an existing mailbox and include it
in this scope too; otherwise user reports cannot arrive. Omitting `scope`
or leaving its include lists empty covers **every discovered mailbox**, subject
to exclusions and any domain filter. `include_addresses` and `exclude_addresses`
entries must contain `@`; `domains` entries must be bare domains containing a dot,
with no `@` or slash. Exclusions win over inclusions. To protect a group's
members instead of listing addresses, use `include_groups` with each group's
email address or ID. See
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
limacharlie hive set --hive-name mailsec_provider --key gws-prod \
  --input-file gws.yaml --enabled --oid $OID
```

Google Workspace supports `ingest.mode: push` only, and requires **both**
`pubsub_topic` and `pubsub_subscription`. An omitted, `auto` or `poll` mode—or a
push record that names nowhere to receive—is refused at save with the fields to
repair.

## Verify

```bash
limacharlie mailsec connection test gws-prod --oid $OID --output yaml
limacharlie mailsec connection test gws-prod --include-watch --oid $OID --output yaml
```

| Check | Required | Meaning if it fails |
|---|:--:|---|
| `credential` | ✅ | The service-account key is malformed, or `admin_email` is missing |
| `directory` | ✅ | `admin.directory.user.readonly` is not delegated |
| `mail_modify` | ✅ | `gmail.modify` is not delegated — no analysis or remediation |
| `mail_full` | — | `https://mail.google.com/` not delegated; banners and reporter replies are unavailable. Reported as `failed`, but the check is optional, so `ok` stays true |
| `mailbox_read` | ✅ | Delegation is in place but the directory returned nothing, or the impersonated admin cannot list users |
| `group_members` / `group_scope` | ✅ (only with `include_groups`) | The group-member scope is not delegated, a group does not exist or the administrator cannot see it, or a group's member is the whole organization. Each failing group is named. Present only when the connection sets `include_groups` |
| `pubsub_pull` | ✅ | The service account lacks `roles/pubsub.subscriber` on the subscription, or the subscription name is wrong |
| `pubsub_watch` | ✅ (with `--include-watch`) | Gmail cannot publish to the topic — usually the missing publisher binding, or a topic outside the service account's project. Without the flag it is reported as `skipped` and is not required, because it is the one probe with a side effect |

`--include-watch` establishes a real Gmail watch and requires a real Pub/Sub pull
before lifecycle can pass. It is idempotent and the watch expires on its own.

## How ingestion works

- **Discovery** lists users per domain through the Admin SDK.
- **Push mode**: a `users.watch` per mailbox publishes to your topic; the
  collector pulls your subscription with the same service-account credential and
  reads the change history from the last known point. Watches are renewed on a
  daily schedule — Gmail expires them within seven days.
- Push is the only supported Workspace delivery mode. If Pub/Sub delivery is
  interrupted, coverage shows the connection degradation. Once delivery returns,
  the collector resumes from the stored Gmail history watermark rather than
  claiming a separate polling fallback.
- Sent mail is ingested as `direction: outbound`, observation-only.

!!! warning "Gmail cannot enumerate active watches"
    There is no Gmail API that lists the watches currently established for a
    domain, so reconciliation compares against **our** stored state rather than
    the provider's own view. That is a genuinely lower assurance than the
    Microsoft 365 side, and it is surfaced on every Workspace connection row
    rather than hidden. `--include-watch` is how you positively prove delivery.

## Remediation semantics

| Action | What happens in Gmail |
|---|---|
| `quarantine_message` | `INBOX` removed, an `LC Quarantine` label added. Restorable, and out of the user's inbox. The label is created **visible** in the label list and in message lists, so the user can still see and open the quarantined message (unlike Microsoft 365, where the folder is hidden) |
| `trash_message` | `TRASH` added. The product's own quarantine label is removed afterwards, so the message's placement reads as trashed rather than still quarantined |
| `move_to_spam` | `SPAM` added, resolved through Gmail's own identifiers |
| `restore_message` | The labels are inverted |
| `banner_message` / `unbanner_message` | Gmail cannot edit a stored message, so the message is **replaced**: the banner-carrying copy is inserted before the original is deleted (so an interruption leaves a repairable duplicate rather than data loss), preserving thread, internal date and labels. **The provider message id changes**, and the new one is persisted. Requires `https://mail.google.com/`; without it the action is refused by name  Reapplying an existing banner leaves the message ID unchanged; removing an absent banner is also a no-op. Applying a banner refuses raw messages above **25 MiB**, malformed MIME, top-level base64/quoted-printable bodies, and unsupported content types. Multipart messages need an eligible unencoded text part; encoded parts are skipped, and no eligible part means refusal. A refusal is reported as a failed action. |

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `credential` fails | Key JSON malformed, or `admin_email` missing from the secret | Re-store the secret with `admin_email` included |
| `directory` or `mail_modify` fails with a request to add a scope | Required delegation missing, an incorrect client ID, a scope typo, or a change not yet applied | [Complete step 3](#3-authorize-the-service-account-in-the-workspace-admin-console) with both required scopes on the same client ID; verify the saved key and administrator if it still fails |
| `mail_full` fails and banners are refused | `https://mail.google.com/` is not in the delegated scope list | Add it to the same delegation entry, or accept that banners and reporter replies are unavailable |
| `pubsub_watch` fails | Missing publisher binding for `gmail-api-push@system.gserviceaccount.com`, or the topic is in a different project | Add the binding; move the topic into the service account's project |
| `pubsub_pull` fails or times out | Missing `roles/pubsub.subscriber`, wrong subscription name, or the subscription is push rather than pull | Grant the role; recreate as a pull subscription |
| Banner "worked" but a later action fails | Something cached the pre-banner provider message id | Re-read `provider_message_id`; a Workspace banner mints a new one |
