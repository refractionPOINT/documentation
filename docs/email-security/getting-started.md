# Getting Started with Email Security

--8<-- "includes/email-security-availability.md"

Connect your organization's Microsoft 365 or Google Workspace mail, or personal
Gmail and other IMAP mailboxes, to analyze messages for threats. You do not need to change mail routing or install software
on employees' computers. This walkthrough uses the web app. The provider guides offer **Web console**
tabs for browser setup and **Cloud Shell / CLI** tabs if you prefer commands.
No terminal is required for either provider.

Your first goal is to **connect a small set of mailboxes, verify access, and open
an analyzed message**. You can configure automated responses later.

## Before you start

Have these ready before subscribing:

| What you need | Where to get it |
|---|---|
| A LimaCharlie account and organization | Sign in to the console and select the organization that should hold the email data. An organization is your team's workspace. |
| Permission to enable Email Security and configure it | Ask your LimaCharlie organization administrator if you cannot subscribe, save a secret, add a connection, or run its test. |
| Administrator access to your mail provider | For Microsoft 365, someone must create an app registration and grant Microsoft Graph application permissions. For Google Workspace, you need a Workspace Super Admin and an administrator of a Google Cloud project. For personal Gmail or another IMAP host, you need each mailbox's password (a Gmail app password). |
| A few mailbox addresses for a first test | Choose mailboxes you administer and can send an ordinary test message to. Personal Gmail and other IMAP mailboxes connect through [IMAP Mailboxes](provider-setup/imap.md) instead, using an app password for each mailbox. |

A **credential** is the key the product uses to access your mail provider. A
**secret** is the securely stored copy of that credential in LimaCharlie. A
**connection** combines that secret with your provider and mailbox choices.

!!! info "Free tier: up to 10 mailboxes, forever"
    Free-tier organizations protect up to **10 mailboxes**, with no trial period
    and no expiry. The cap covers the whole organization, across every mail
    connection. Mailboxes beyond 10 are not protected. See
    [plans and the mailbox cap](policy.md#plans-the-free-tier-and-the-mailbox-cap).

    The free tier means a configured sensor quota of **2 or less**. To protect
    more than 10 mailboxes, raise the sensor quota above **2**: the organization
    moves to a paid plan and **every** protected mailbox is billed at [[price:email_security]] per month.
    See [pricing and billing](../7-administration/billing/security-products.md).

## 1. Enable Email Security

In your LimaCharlie organization, open **Extensions**, find **Email Security**,
and subscribe. **Subscribing is the purchase**: paid usage is **[[price:email_security]] per protected
mailbox per month**, billed daily at **[[price:email_security]]/30 per mailbox-day** on that day's
protected-mailbox count. Then open **Email Security → Settings**.

If an action is unavailable, ask your organization administrator for access.
Connection management uses `mailsec_provider.get` and `mailsec_provider.set`;
saving credentials uses Secrets Manager permissions, and testing a connection
requires `mailsec.act`. Reading results requires `mailsec.get`.

New subscriptions have no response automations, so nothing acts on mail
automatically. An automation you add is **alert-only** unless you set it to
`enforce`: it records what it would do without moving or modifying messages. The
provider credential still grants the access required for response actions. While no automation is in
`enforce`, actions you run yourself are withheld too, until you
[force](remediation.md#forcing-an-action-in-alert-only-mode) them.

<span id="2-grant-the-permissions"></span>
<span id="3-prepare-the-provider-credential"></span>

## 2. Prepare your mail provider and save its credential

Follow the guide for the service that hosts your mail:

- [Microsoft 365 setup](provider-setup/microsoft-365.md): create an application,
  grant access, and copy its tenant ID, client ID, and secret value.
- [Google Workspace setup](provider-setup/google-workspace.md): create a service
  account, authorize it in Workspace, and set up notification delivery in Google
  Cloud. The guide explains which console to use at each step. **The Workspace
  Admin delegation step is required even if you run every Cloud Shell command.**
  The fastest route is the guide's [setup script](provider-setup/google-workspace.md#fastest-path-one-setup-script),
  which does the Google Cloud steps, gives your Super Admin a one-click
  delegation link, and can save the credential and connection here for you.

Each guide shows the credential JSON you will save in the wizard. You can also
use an existing secret from **Organization Settings → Secrets Manager**.

**Checkpoint:** you have the provider credential and have completed its access
grants. You will save or select the secret while connecting, then test access.

<span id="4-connect-the-mail-tenant"></span>

## 3. Add the connection

Back in **Email Security → Settings**, select **Add connection** (or **Start
setup wizard** on an empty page), then select your provider.

The wizard includes the provider's access checklist. For Google Workspace,
connection details come first so the checklist can use your project ID.

| Field | What to enter |
|---|---|
| Connection name | A label you choose, such as `company-mail`. This is not a Microsoft or Google ID. |
| Credential | Select an existing secret, or choose **Add New**, give it a name, paste the provider credential JSON into **Secret**, and select **Create**. The wizard selects the new secret automatically. |
| Service account project ID (Google only) | The `project_id` in your downloaded key. It identifies the project containing the notification topic and subscription. |
| Service account email (Google only) | The `client_email` in that key. This fills in the setup commands; it is different from the Workspace administrator address. |
| Mailboxes to include | For a pilot, enter the mailbox email addresses separated by commas. Leaving this blank includes all discovered mailboxes, subject to other scope restrictions and your plan limit. |
| Reports mailbox (optional) | An existing mailbox where employees forward suspicious messages. Leaving it blank is fine; the User reports queue will stay empty. |
| Existing mail to analyze (days) | Keep 14 to analyze recent history, or enter 0 to start with new mail only. Historical analysis does not move old messages. |
| Observe outbound mail | Whether to analyze sent messages for signs of compromised accounts. Sent mail is observation-only. |
| Additional internal domains (optional) | Leave blank unless you send from a domain that has no mailbox or alias in this tenant. Your mailbox and alias domains are detected automatically. See [Internal Domains](internal-domains.md). |

Creating a secret saves it immediately, even if you later cancel the connection
wizard. Keep the secret enabled and paste only the credential JSON, without an
outer `secret` property. Creating a Google secret also fills the project ID and
service account email from its key; confirm those values before continuing.
If **Add New** is unavailable, ask your organization administrator to check your
Secrets Manager permissions or resolve the displayed loading error.

On the free tier, keep your selected mailboxes within the 10-mailbox cap. If you use a
reports mailbox, include it in your pilot selection too. A selection in
LimaCharlie does not narrow the permissions granted to the application at your
mail provider. See [provider scope](providers.md) for domain, group, and exclusion
rules.

Review the summary and select **Save connection**. Saving starts setup and
collection; it does **not** prove the credential works.

<span id="5-verify-the-connection"></span>

## 4. Test access

The connection diagnostic opens after saving if you have permission. Select
**Run connection test**. You can reopen it using **Test connection** in Settings.

- **Required check failed:** read **How to fix it**, correct the provider grant
  or saved credential, then run the test again.
- **Optional check skipped or unavailable:** the connection may still work.
  Read which feature will be unavailable before deciding to add that permission.
- **Required checks passed:** access checks succeeded. Next, verify that mail is
  actually being collected.

For Google Workspace, enable **Verify notification delivery** to test the path
Gmail uses to announce new mail. This creates a real, temporary Gmail watch;
passing only credential checks does not verify notification delivery.

<span id="6-watch-coverage-fill-in"></span>
<span id="7-read-the-first-judged-message"></span>

## 5. Confirm mail is arriving

Open **Email Security → Overview** and check mailbox coverage counts and connection
health. Compare the protected count with the number you intended to include.
These are summary counts, not a per-mailbox checklist; verify individual pilot
mailboxes by sending test messages to them.

| State | What it means / what to do |
|---|---|
| Protected | The mailbox is being watched. Send it an ordinary new test message. |
| Discovered | The mailbox was found but is not yet protected. Check setup progress and the free-tier mailbox cap. |
| Excluded | The mailbox is outside the configured scope. Check your selection if this is unexpected. |
| Error | The mailbox could not be protected. Check the connection diagnostic and provider permissions. |

Then open **Email Security → Messages** and locate your test message. Open the
row to see its verdict (the analysis result), the signals behind it, and the
action history. A normal message need not produce a threat alert to prove that
collection works. See [Messages & Triage](messages.md) for interpreting results.

Recent historical mail also appears as it is analyzed. This **backfill** runs in
the background and can take hours, or days for a large environment. It does not
perform response actions or emit the live-mail automation events. You do not
need to wait for all history to finish before checking a new message.

## If you get stuck

| Problem | Next step |
|---|---|
| Cannot create the credential or grant access | Send your mail administrator the provider setup guide above. LimaCharlie access does not grant Microsoft or Google administrator access. |
| Connection saved but tests fail | Recheck the secret's contents and required grants. Saving checks configuration, not working access. |
| Tests pass but Messages is empty | Check Overview coverage counts, mailbox selection, the free-tier mailbox cap, and notification delivery. Send a new message to a protected mailbox. |
| User reports is empty | Confirm an existing reports mailbox is configured, included in scope, and receiving forwarded messages. |

More fixes: [Troubleshooting](troubleshooting.md).

<span id="8-decide-whether-the-product-may-act"></span>

## After your first successful test

Review a few messages before enabling automated responses. Read
[Policies → Response automations](policy.md#automations): enforcement currently has an
organization-wide consent effect, so enabling one rule can authorize other
automated paths to act too. Expand mailbox coverage when you are ready.

For scripted setup, use [Setup with the CLI](setup-cli.md). The
[provider reference](providers.md) covers advanced configuration.
