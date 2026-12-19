# Organization Lifecycle

This page covers creating an organization, choosing its region, and deleting it when a customer leaves.

## Creating an Organization

Any signed-in user can create an organization. No organization permission is needed, because the organization does not exist yet. The user who creates it becomes its Owner.

The request must come from a user identity, either a web login or a [user API key](access/api-keys.md#user-api-keys). Organization API keys are refused, since they belong to an existing organization and carry no user.

=== "Web app"

    Sign in and create the organization from the web app. You pick a globally unique name and a region.

=== "CLI"

    ```bash
    limacharlie org create --name my-new-org --location usa
    ```

    Add `--use` to make the new organization the default for later commands.

=== "Python"

    ```python
    from limacharlie.client import Client
    from limacharlie.sdk.organization import Organization

    client = Client(oid='-', uid='USER_ID', api_key='USER_API_KEY')
    new_org = Organization.create_org(client, 'my-new-org', location='usa')
    ```

=== "REST API"

    ```bash
    curl -s -X POST "https://api.limacharlie.io/v1/orgs/new" \
      -H "Authorization: Bearer $LC_JWT" \
      -d "name=my-new-org&loc=usa"
    ```

The REST call also accepts `description` and `template`, an [Infrastructure as Code](../5-integrations/extensions/limacharlie/infrastructure.md) template applied to the new organization.

### Organization limit

Each user account has a limit on creating organizations, based on how many organizations it is a direct member of. It is a sign-up safeguard, not a plan limit. It belongs to the user, not to an organization, so moving an organization from the free tier to a paid plan does not change it. Support raises it on request, for example for a service user that creates customer organizations from automation.

By default, a user can create a new organization only while they are a direct member of fewer than 2 organizations. Every organization the user is a direct member of counts: the ones they created, where they become Owner, and the ones they were added to individually. Access through an [Organization Group](access/user-access.md) does not count. The limit only applies to creating organizations: other people can still add the user to more organizations.

The limit does not apply to users whose email domain is on [Unified Billing](billing/options.md#unified-billing).

If you create one organization per customer (as an MSSP, or a platform calling `POST /v1/orgs/new`), do one of the following before you onboard customers:

- Put your billing domain on Unified Billing ([contact us](https://limacharlie.io/contact) to set it up). Users on that domain are not limited.
- Ask support to raise the limit for the user that creates the organizations. That user can stay a direct member of every organization it creates.

Give your analysts access through Organization Groups rather than direct membership, so their own limit stays free.

When you hit the limit, the API returns `Maximum number of organization reached, contact support@limacharlie.io to get more`.

### Names

Organization names are unique across all of LimaCharlie, ignoring case. Check name availability before creating an organization, with `GET /v1/orgs/new?name=NAME` or `Organization.check_name`. After deletion starts, the name used to create the organization stays reserved for about 2 hours by default. The create error tells you how long remains. Renaming an organization later changes only its display name, so the original name is the one that stays reserved.

## Regions

The region is the organization's primary data region. It decides which datacenter hosts the organization. It is set at creation and cannot be changed afterwards. For the list by country and common residency questions, see [Data Residency](data-residency.md).

Pass the region as `loc` in the REST API, `location` in the SDKs, or `--location` in the CLI. Matching is case-insensitive.

| Code | Datacenter | Primary GCP region |
| --- | --- | --- |
| `usa` | United States | `us-central1` |
| `canada` | Canada | `northamerica-northeast1` |
| `europe` | Europe | `europe-west4`, Netherlands |
| `uk` | United Kingdom | `europe-west2`, London |
| `india` | India | `asia-south1`, Mumbai |
| `australia` | Australia | `australia-southeast1`, Sydney |
| `auto` | The default region of the API server that handles the request | Varies |

`auto` is the CLI default. Today it resolves to `usa`, `europe` or `australia`, depending on which API server handles the request. Pass an explicit code to control placement. Always do so in automation and Infrastructure as Code, and for `canada`, `uk` or `india`, which `auto` does not pick today.

The web app lists the regions available to the signed-in user, taken from `GET /v1/plans`. If you use a [custom plan](billing/custom-plans.md), see that page for how to select it.

## Deleting an Organization

Deletion can't be undone from the web app or API.

### Who can delete

The caller needs both `billing.ctrl` and `user.ctrl` on the organization, as a user, either directly or through a group. Of the built-in roles, only Owner has both. Administrator does not have `billing.ctrl`.

You can request deletion with a user session or a user API key. Organization API keys cannot delete an organization. If Workflows requires a review, the administrator requesting deletion must sign in to the web app with both permissions. An API key cannot review actions, confirm decisions or look up decision receipts.

### What deletion does

- The subscription is cancelled immediately.
- Deletion removes the organization's configuration: Hive records, D&R rules, outputs, extension subscriptions, installation keys, API keys, and user and group memberships.
- Deleting the organization starts cleanup of its stored telemetry. Backups become eligible for purge after about 2 days. Cleanup can take longer.
- When deletion completes, access to the organization and new workflow work are permanently blocked. In-flight work may finish while shutdown and data cleanup continue in the background. Cleanup also covers uploads that arrive later.
- Every connected sensor is told to disconnect. The agent is **not** uninstalled from the endpoint, so uninstall it first if you want it gone.

### How to delete

=== "Web app"

    In the organizations list, select **Edit Organization** from the organization's menu. Alternatively, open **Billing & Usage** and scroll to **Danger zone**. Select **Delete Organization**, check the organization name and confirm.

    If prompted, [review pending workflow actions](../3-detection-response/workflows/operations.md#review-pending-actions). Each decision is separate from deleting the organization. Wait for **Organization deleted** before treating deletion as complete.

=== "CLI"

    The first call prints a confirmation token. Make the second call within 60 seconds to request deletion. If a workflow review is required, continue in the web app.

    ```bash
    limacharlie org delete --oid OID
    limacharlie org delete --oid OID --confirm-token TOKEN
    ```

=== "Python"

    ```python
    import time
    from limacharlie.client import Client
    from limacharlie.errors import ApiError
    from limacharlie.sdk.organization import Organization

    client = Client(oid='ORG_ID', uid='USER_ID', api_key='USER_API_KEY')
    org = Organization(client)

    # First call returns {"confirmation": "<token>"}
    token = org.delete_org()["confirmation"]

    # Request deletion within 1 minute. A 503 means it is still pending.
    # A required workflow review must be completed in the web app.
    deadline = time.time() + 15 * 60
    while True:
        try:
            org.delete_org(token)
            break
        except ApiError as e:
            if e.status_code != 503 or time.time() > deadline:
                raise
            time.sleep(2)
    ```

=== "REST API"

    ```bash
    # Step 1: get a confirmation token, valid for 1 minute
    curl -s "https://api.limacharlie.io/v1/orgs/YOUR_OID/delete" \
      -H "Authorization: Bearer $LC_JWT"
    # {"confirmation": "<token>"}

    # Step 2: delete
    curl -s -X DELETE \
      "https://api.limacharlie.io/v1/orgs/YOUR_OID/delete?confirmation=<token>" \
      -H "Authorization: Bearer $LC_JWT"
    ```

Send the `DELETE` within one minute of getting the token. The deletion can take several minutes. If it returns `503`, the JSON body carries `"retryable": true` next to `error` and `reason` fields: wait for the `Retry-After` delay (in seconds) and retry the same `DELETE` with the same token. Once the deletion has been accepted, the token can be retried for up to 15 minutes. If the API says the token expired and the organization still exists, get a new confirmation token.

The Python `delete_org()` and the CLI do not retry a `503` for you. Retry the second call yourself, as the Python example above does. In Python the `503` raises `ApiError` with `status_code` 503.

### Offboarding a customer organization

For an MSSP removing a customer, a safe order is:

1. Export what you want to keep. Pull the configuration with [Git Sync](../5-integrations/extensions/limacharlie/git-sync.md) or an Infrastructure as Code export, and make sure outputs or archives have delivered the telemetry you need.
2. Uninstall the endpoint agents. See [Endpoint Agent Uninstallation](../2-sensors-deployment/endpoint-agent/uninstallation.md). Deleting the organization stops the agents from reporting but leaves them installed.
3. Delete the organization as above. This also removes it from every Organization Group, so no separate cleanup is needed there.
4. Wait for the name hold reported by the API before reusing the name.

---

## See Also

- [User Access](access/user-access.md)
- [API Keys](access/api-keys.md)
- [Custom Plans](billing/custom-plans.md)
- [Account Management FAQ](../8-reference/faq/account-management.md)
