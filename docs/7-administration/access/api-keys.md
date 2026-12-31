# API Keys

LimaCharlie Cloud has a concept of API keys. Those are secret keys that can be created and named, and then in turn be used to retrieve a JWT that can be associated with the LC REST API at <https://api.limacharlie.io>.

This allows construction of headless applications able to securely acquire time-restricted REST authentication tokens it can then use.

The list of available permissions can be programmatically retrieved from the `permissions` field of the unauthenticated ontology endpoint: <https://api.limacharlie.io/v1/ontology>

## Managing

Organization API keys are managed from the Organization view of the web app, the REST API, or the CLI. See [Programmatic Management](#programmatic-management). Managing them requires the `apikey.ctrl` permission.

Each key has a name, unique within the organization. The secret is shown once, when the key is created. Keys never expire, so rotate them on your own schedule, see [Rotating API Keys](#rotating-api-keys).

## Getting a JWT

Issue an HTTP POST to `https://jwt.limacharlie.io` with the Organization ID and API key. The returned JWT is valid for one hour by default. To change that, add an `expiry` form parameter holding the lifetime in seconds. The maximum is 48 hours (`172800`): a request for more still succeeds and returns a JWT valid for 48 hours. A zero, negative or non-numeric `expiry` is refused with a 400 error.

=== "REST API"

    ```bash
    curl -X POST "https://jwt.limacharlie.io" \
      -H "Content-Type: application/x-www-form-urlencoded" \
      -d "oid=YOUR_OID&secret=YOUR_API_KEY"
    ```

    Response: `{ "jwt": "<JWT_VALUE_HERE>" }`

=== "Python"

    ```python
    from limacharlie.client import Client

    # JWT is acquired and refreshed automatically
    client = Client(oid="YOUR_OID", api_key="YOUR_API_KEY")
    ```

=== "Go"

    ```go
    import limacharlie "github.com/refractionPOINT/go-limacharlie/limacharlie"

    // JWT is acquired and refreshed automatically
    client, _ := limacharlie.NewClient(limacharlie.ClientOptions{
        OID:    "YOUR_OID",
        APIKey: "YOUR_API_KEY",
    }, nil)
    ```

=== "CLI"

    ```bash
    # Credentials are stored in ~/.limacharlie.d/config.yaml after login
    limacharlie auth login
    ```

A JWT carries a snapshot of permissions. To pick up changed permissions, request a new JWT. Some operations, like deleting an organization, check current permissions on every request.

### User API Keys

User API keys are to generate JSON web tokens (JWTs) for the REST API. In contrast to Organization API keys, the User API keys are associated with a specific user and provide the exact same access across all organizations.

This makes User API Keys very powerful but also riskier to manage. Therefore we recommend using Organization API keys whenever possible.

The User API keys can be used through all the same interfaces as the Organization API keys. The only difference is how you get the JWT. Instead of giving an `oid` parameter to `https://jwt.limacharlie.io/`, provide it with a `uid` parameter available through the LimaCharlie web interface.

`curl -X POST "https://jwt.limacharlie.io" -H "Content-Type: application/x-www-form-urlencoded" -d "uid=<YOUR_USER_ID>&secret=<YOUR_API_KEY>"`

In some instances, the JWT resulting from a User API key may be to large for normal API use, in which case you will get an `HTTP 413 Payload too large` from the API gateway. In those instances, also provide an `oid` (on top of the `uid`) to the `jwt.limacharlie.io` REST endpoint to get a JWT valid only for that organization.

`curl -X POST "https://jwt.limacharlie.io" -H "Content-Type: application/x-www-form-urlencoded" -d "oid=<YOUR_OID>&uid=<YOUR_USER_ID>&secret=<YOUR_API_KEY>"`

You may also use a User API Key to get the list of organizations available to it. Exchange the key for a JWT as shown above, then query the following REST endpoint with it:

`curl "https://api.limacharlie.io/v1/user/orgs?fields=oid,name&limit=1000" -H "Authorization: Bearer <YOUR_JWT>"`

The response is a JSON object with an `orgs` list, each entry carrying the requested `oid` and `name`. Use `offset` and `limit` to page through large lists.

User API keys are managed from your user settings in the web app. The CLI and the REST routes under [Programmatic Management](#programmatic-management) manage Organization API keys only. To limit a User API key to an IP range, create it through the REST API, see [Allowed IP Range](#allowed-ip-range). Rotate a user key the same way as an Organization key: create a new one, switch your clients over, delete the old one.

A User API key cannot create other User API keys. Key creation needs a signed-in session: a request made with a JWT obtained from an API key (including the tokens AI Sessions give their agents) is refused with `HTTP 403`.

#### Ingestion Keys

The [artifact collection](../../5-integrations/extensions/limacharlie/artifact.md) in LC requires Ingestion Keys. Managing them requires the `ingestkey.ctrl` permission. You can manage them with:

- The REST API section of the LC web interface.
- The CLI: `limacharlie ingestion-key list`, `limacharlie ingestion-key create --name <name>` and `limacharlie ingestion-key delete --name <name> --confirm`.
- The REST API: `GET`, `POST` and `DELETE` on `https://api.limacharlie.io/v1/insight/YOUR_OID/ingestion_keys`.

## SDKs

The [Python SDK](../../6-developer-guide/sdks/python-sdk.md) and [Go SDK](../../6-developer-guide/sdks/go-sdk.md) handle the API Key to JWT exchange automatically and wrap the REST API into convenient objects.

## Privileges

API Keys have several on-off privileges available.

To see a full list, see the "REST API" section of your organization.

Making a REST call will fail with a `401` if your API Key / token is missing some privileges and the missing privilege will be specified in the error.

## Required Privileges

Below is a list of privileges required for some common tasks.

### Go Live

When "going Live" through the web UI, the following is required by the user:

- `live_stream.ctrl`: to open the real-time stream to the browser. `output.set` and `output.del` also work, but they give control over every output.
- `sensor.task`: to send the commands (both manually for the console and to populate the various tabs) to the Sensor.

## Flair

API Keys may have "flair" as part of the key name. A flair is like a tag surrounded by `[]`. Although it is not required, we advise to put the flair at the end of the API key name for readability.

For example:
`orchestration-key[bulk]` is a key with a `bulk` flair.

Flairs are used to modify the behavior of an API key or provide some usage hints to various systems in LimaCharlie.

The following flairs are currently supported:

- `bulk`: indicates to the REST API that this key is meant to do a large amount of calls, a bulk key can make 1,000 API calls per 60 seconds instead of 500. See [API Rate Limits](../../8-reference/api-rate-limits.md).
- `segment`: indicates that only resources created by this key will be visible by this key. This is useful to provide access to a 3rd party in a limited fashion.

## Allowed IP Range

When creating an API key, you can optionally include an `allowed_ip_range`, which should be a [CIDR notation](https://aws.amazon.com/what-is/cidr/) IP range from which the API key can be used. For a single address, use a `/32` (IPv4) or `/128` (IPv6). This works for both Organization and User API keys, and is currently only configurable when creating the key via the API, not in the UI. The range of an existing key cannot be changed: create a new key instead.

The range is written into every JWT obtained from the key. The REST API at `https://api.limacharlie.io` refuses a request with an `HTTP 401` when it comes from an address outside the range. Services with their own hostname, such as Replay, do not check the range.

=== "Organization API key"

    ```bash
    curl -s -X POST "https://api.limacharlie.io/v1/orgs/YOUR_OID/keys" \
      -H "Authorization: Bearer $LC_JWT" \
      -d "key_name=ci-key&perms=dr.list,dr.set&allowed_ip_range=203.0.113.7/32"
    ```

=== "User API key"

    ```bash
    # $LC_JWT must come from a signed-in session, not from an API key.
    curl -s -X POST "https://api.limacharlie.io/v1/user/keys" \
      -H "Authorization: Bearer $LC_JWT" \
      -H "Content-Type: application/json" \
      -d '{"name": "my-key", "allowed_ip_range": "203.0.113.7/32"}'
    ```

A User API key with a value that is not a valid CIDR range is refused with an `HTTP 400`. To check the range on your User API keys, list them with `GET https://api.limacharlie.io/v1/user/keys`: `allowed_ip_range` is empty for a key that works from any address.

In LimaCharlie, an Organization represents a tenant within the Agentic SecOps Workspace, providing a self-contained environment to manage security data, configurations, and assets independently. Each Organization has its own sensors, detection rules, data sources, and outputs, offering complete control over security operations. This structure enables flexible, multi-tenant setups, ideal for managed security providers or enterprises managing multiple departments or clients.

In LimaCharlie, an Organization ID is a unique identifier assigned to each tenant or customer account. It distinguishes different organizations within the platform, enabling LimaCharlie to manage resources, permissions, and data segregation securely. The Organization ID ensures that all telemetry, configurations, and operations are kept isolated and specific to each organization, allowing for multi-tenant support and clear separation between different customer environments.

## Programmatic Management

!!! info "Prerequisites"
    Managing organization API keys needs a JWT with `apikey.ctrl`. A signed-in user with that permission can create the first key in the web app or through the API.

### List API Keys

=== "REST API"

    ```bash
    curl -s -X GET "https://api.limacharlie.io/v1/orgs/YOUR_OID/keys" \
      -H "Authorization: Bearer $LC_JWT"
    ```

=== "Python"

    ```python
    from limacharlie.client import Client
    from limacharlie.sdk.organization import Organization
    from limacharlie.sdk.api_keys import ApiKeys

    client = Client(oid="YOUR_OID", api_key="YOUR_API_KEY")
    org = Organization(client)
    keys = ApiKeys(org).list()
    ```

=== "Go"

    ```go
    import limacharlie "github.com/refractionPOINT/go-limacharlie/limacharlie"

    client, _ := limacharlie.NewClient(limacharlie.ClientOptions{
        OID:    "YOUR_OID",
        APIKey: "YOUR_API_KEY",
    }, nil)
    org, _ := limacharlie.NewOrganization(client)

    keys, err := org.GetAPIKeys()
    ```

=== "CLI"

    ```bash
    limacharlie api-key list
    ```

### Create an API Key

=== "REST API"

    ```bash
    curl -s -X POST "https://api.limacharlie.io/v1/orgs/YOUR_OID/keys" \
      -H "Authorization: Bearer $LC_JWT" \
      -d "key_name=ci-key&perms=dr.list,dr.set"
    ```

=== "Python"

    ```python
    from limacharlie.client import Client
    from limacharlie.sdk.organization import Organization
    from limacharlie.sdk.api_keys import ApiKeys

    client = Client(oid="YOUR_OID", api_key="YOUR_API_KEY")
    org = Organization(client)
    key = ApiKeys(org).create("ci-key", ["dr.list", "dr.set"])
    ```

=== "Go"

    ```go
    import limacharlie "github.com/refractionPOINT/go-limacharlie/limacharlie"

    client, _ := limacharlie.NewClient(limacharlie.ClientOptions{
        OID:    "YOUR_OID",
        APIKey: "YOUR_API_KEY",
    }, nil)
    org, _ := limacharlie.NewOrganization(client)

    key, err := org.CreateAPIKey("ci-key", []string{"dr.list", "dr.set"})
    ```

=== "CLI"

    ```bash
    limacharlie api-key create --name ci-key --permissions "dr.list,dr.set"
    ```

    To mint the key and store its value in the [secret hive](../config-hive/secrets.md) in a single step, add `--store-secret`:

    ```bash
    limacharlie api-key create --name <name> --permissions "..." --store-secret <secret-name> [--store-secret-tag <tag>]
    ```

    This creates the key and writes its value to `hive://secret/<secret-name>`. The value is shown only once at creation, so storing it directly avoids having to capture and re-pipe it. If a secret with that name already exists, it is updated in place via its etag. The identity running this command needs the `secret.set` permission (to write the secret) in addition to the permission to create API keys.

### Delete an API Key

=== "REST API"

    ```bash
    curl -s -X DELETE "https://api.limacharlie.io/v1/orgs/YOUR_OID/keys" \
      -H "Authorization: Bearer $LC_JWT" \
      -d "key_hash=KEY_HASH_TO_DELETE"
    ```

=== "Python"

    ```python
    from limacharlie.client import Client
    from limacharlie.sdk.organization import Organization
    from limacharlie.sdk.api_keys import ApiKeys

    client = Client(oid="YOUR_OID", api_key="YOUR_API_KEY")
    org = Organization(client)
    ApiKeys(org).delete("KEY_HASH_TO_DELETE")
    ```

=== "Go"

    ```go
    import limacharlie "github.com/refractionPOINT/go-limacharlie/limacharlie"

    client, _ := limacharlie.NewClient(limacharlie.ClientOptions{
        OID:    "YOUR_OID",
        APIKey: "YOUR_API_KEY",
    }, nil)
    org, _ := limacharlie.NewOrganization(client)

    err := org.DeleteAPIKey("KEY_HASH_TO_DELETE")
    ```

=== "CLI"

    ```bash
    limacharlie api-key delete --key-hash KEY_HASH_TO_DELETE --confirm
    ```

## Rotating API Keys

There is no edit or rotate call. To rotate an Organization API key:

1. Create a new key with a new name, the permissions it needs, and the same [allowed IP range](#allowed-ip-range) if the old key has one.
2. Switch your clients to the new key. If the key lives in the [secret hive](../config-hive/secrets.md), `limacharlie api-key create --store-secret` writes it there in one step.
3. Check that your clients use the new key, then delete the old one.

Deleting a key does not cut off access instantly:

- No new JWT can be minted from the key after about 10 seconds.
- A JWT already issued stays valid until its own expiry: one hour by default, or up to 48 hours if it was minted with a custom `expiry`.
- A call that sends the raw key in the `X-LC-API-KEY` header uses a JWT that is cached for up to 30 minutes. A deleted key can keep working that way for that long.

Delete a leaked key immediately. The cached credentials above can still be accepted for a while after deletion, and JWTs minted from the key before then stay valid until their own expiry, which the caller chooses. Don't treat the one-hour default as a containment deadline. JWTs minted before the 48-hour maximum was introduced can be valid for much longer.

The organization configuration format used by [Git Sync](../../5-integrations/extensions/limacharlie/git-sync.md) and Infrastructure as Code does not manage API keys. Create keys through the web app, API or CLI. If you store a key in the secret hive, exclude that hive from Git exports so the value is not written to your repository.

---

## See Also

- [SDKs](../../6-developer-guide/sdks/index.md)
- [Python SDK](../../6-developer-guide/sdks/python-sdk.md)
- [Go SDK](../../6-developer-guide/sdks/go-sdk.md)
