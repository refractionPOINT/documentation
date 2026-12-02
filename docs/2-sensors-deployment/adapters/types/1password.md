# 1Password

[1Password](https://1password.com/) provides an Events API to fetch audit logs. Events can be ingested directly via a cloud-to-cloud or CLI Adapter.

LimaCharlie supports two ways of authenticating against 1Password:

- **Events API v3 (recommended):** an OAuth application using the client credentials flow. See [1Password's Events API v3 documentation](https://www.1password.dev/events-api/v3/).
- **Legacy token:** the Events Reporting bearer token for the older Events API. It keeps working, but 1Password retires the legacy API on **June 30, 2027**. See [Migrating from the legacy token](#migrating-from-the-legacy-token).

1Password telemetry can be addressed via the `1password` platform.

## Adapter Deployment

1Password events can be collected directly from the 1Password API, via a cloud-to-cloud Adapter, or via the CLI Adapter. Choose one authentication method per adapter; setting both a `token` and `client_id` / `client_secret` is rejected.

### Events API v3 (OAuth)

Adapters using Events API v3 require the following options:

- `client_id`: the client ID of your 1Password OAuth application.
- `client_secret`: the client secret of your 1Password OAuth application.
- `endpoint`: the region of your 1Password account, one of `business`, `enterprise`, `ca` or `eu` (see the table below).
- `account`: *(optional)* the 1Password account to read events from. Defaults to `-`, the account that owns the OAuth application. Otherwise it must be alphanumeric.

Create the OAuth application in the 1Password admin console:

1. Go to **Integrations** › **Directory** › **OAuth Application**.
2. Create an application using the **Client credentials** grant.
3. Grant it the **View audit events** scope (`audit-events.view`).
4. Copy the client ID and client secret.

See 1Password's [Events API v3 documentation](https://www.1password.dev/events-api/v3/) for details on managing the integration.

| `endpoint` | 1Password account |
| --- | --- |
| `business` | 1Password.com (Business) |
| `enterprise` | 1Password.com (Enterprise) |
| `ca` | 1Password.ca |
| `eu` | 1Password.eu |

The adapter exchanges the client credentials for a short-lived access token and refreshes it on its own. It polls a single audit event stream that contains every event category (sign-ins, item usage, administrative changes and so on).

> **Note:** 1Password applies Events API rate limits per account, across all integrations that read events from it. Other integrations reading the same account share the adapter's budget.

### Legacy token

Legacy adapters require the following options:

- `token`: the Events Reporting API token provisioned through 1Password.
- `endpoint`: the API endpoint to use, depending on your 1Password plan: `business`, `enterprise`, `ca` or `eu`.

You can generate an access token from 1Password at [this link](https://support.1password.com/events-reporting/).

## Cloud-to-Cloud Adapter

LimaCharlie offers a 1Password guided configuration in the web UI. From your 1Password instance, you will need:

- For Events API v3: the OAuth application's client ID and client secret, and optionally the account.
- For the legacy API: a 1Password API access token.
- Endpoint; one of the following:

  - 1Password.com (Business)
  - 1Password.com (Enterprise)
  - 1Password.ca
  - 1Password.eu

After providing an [Installation Key](../../installation-keys.md), provide the required values and LimaCharlie will establish a Cloud Adapter for 1Password events.

### Infrastructure as Code Deployment

LimaCharlie IaC Adapter can also be used to ingest 1Password events.

Events API v3:

```yaml
sensor_type: "1password"
1password:
  client_id: "hive://secret/your-1password-client-id-secret"
  client_secret: "hive://secret/your-1password-client-secret-secret"
  endpoint: "business"  # or "enterprise", "ca", "eu"
  # account: "-"        # optional, defaults to the account that owns the OAuth application
  client_options:
    identity:
      oid: "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
      installation_key: "YOUR_LC_INSTALLATION_KEY_1PASSWORD"
    hostname: "1password-audit-adapter"
    platform: "json"
    sensor_seed_key: "1password-sensor-unique-name"
```

Legacy token:

```yaml
sensor_type: "1password"
1password:
  token: "hive://secret/your-1password-api-token-secret"
  endpoint: "business"  # or "enterprise", "ca", "eu"
  client_options:
    identity:
      oid: "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
      installation_key: "YOUR_LC_INSTALLATION_KEY_1PASSWORD"
    hostname: "1password-audit-adapter"
    platform: "json"
    sensor_seed_key: "1password-sensor-unique-name"
```

## Events

LimaCharlie creates one Sensor per user, keyed by the user's email address. With Events API v3, an actor that has no email (for example a service account or a system actor) is keyed by its name, or by its ID when it has no name.

With **Events API v3**, each event is ingested exactly as 1Password sends it, with these LimaCharlie conventions:

| Item | Value |
| --- | --- |
| Event type | The event's `action`, for example `sign-in.evaluate`, `user.mfa.disable` or `vault-item.fill`. Falls back to `category`. |
| Event time | The event's `create_time`. |
| Sensor | The actor's email (`actor.email`), falling back to the actor's name, then its ID. |
| Event content | 1Password's v3 audit event, unchanged: `id`, `create_time`, `insert_time`, `category`, `action`, `actor`, `targets`, `outcome`, `context` and so on. |

Refer to 1Password's [Events API v3 documentation](https://www.1password.dev/events-api/v3/) for the full schema and the list of actions.

With the **legacy token**, events keep their historical shapes (`auditevents`, `itemusages` and `signinattempts` items) and the event type is the legacy category, such as `credentials_failed`.

## Migrating from the legacy token

Move to Events API v3 before June 30, 2027, when 1Password retires the legacy Events API. The migration is a change of credentials plus a rewrite of any detection that depends on the legacy event shape.

### What changes

- **Credentials:** replace `token` with `client_id` and `client_secret` from a new OAuth application (see [Events API v3](#events-api-v3-oauth)). `endpoint` stays the same.
- **One stream:** v3 returns every category in a single stream. There are no separate audit, item usage and sign-in feeds.
- **Event type:** the event type is now the v3 `action` (for example `sign-in.evaluate`) instead of the legacy category (for example `credentials_failed`).
- **Timestamp:** the event time comes from `create_time`.
- **Sensors:** sensors are still keyed by user email when the actor has one, so existing per-user sensors continue to be used. Actors without an email fall back to their name or ID.
- **Payload:** the payload is 1Password's v3 schema, unchanged. There is **no one-to-one mapping** between legacy and v3 fields.

Because of the last point, D&R rules, outputs and saved searches that reference legacy event types or fields must be rewritten against the v3 schema. To migrate without a gap, add a second adapter using v3 credentials, update your rules so they cover both shapes, then retire the legacy adapter once the v3 data looks right.

> **Note:** a single adapter uses either the token or the OAuth credentials, never both. Switching an adapter in place changes the shape of the events it produces from that point on.

### Rule examples

**Failed sign-in with invalid credentials.** In v3, sign-in attempts are `sign-in.evaluate` events. `outcome.result` holds the result, and the target of type `sign-in` carries the `stage` that was evaluated. Use `scope` so that the stage and the target type are checked on the same target.

Legacy:

```yaml
# Detection
event: credentials_failed
op: is platform
name: 1password

# Response
- action: report
  name: 1password-credentials-failed
```

Events API v3:

```yaml
# Detection
event: sign-in.evaluate
op: and
rules:
  - op: is platform
    name: 1password
  - op: is
    path: event/outcome/result
    value: failure
  - op: scope
    path: event/targets/
    rule:
      op: and
      rules:
        - op: is
          path: event/type
          value: sign-in
        - op: is
          path: event/sign_in/stage
          value: credentials

# Response
- action: report
  name: 1password-credentials-failed
```

**Sign-in blocked because of an outdated client.** The legacy `modern_version_failed` category corresponds to the `client-version` stage in v3.

Legacy:

```yaml
# Detection
event: modern_version_failed
op: is platform
name: 1password
```

Events API v3:

```yaml
# Detection
event: sign-in.evaluate
op: and
rules:
  - op: is platform
    name: 1password
  - op: is
    path: event/outcome/result
    value: failure
  - op: scope
    path: event/targets/
    rule:
      op: is
      path: event/sign_in/stage
      value: client-version
```

**Any sign-in failure, whatever the stage.** v3 no longer needs one rule per legacy category:

```yaml
# Detection
event: sign-in.evaluate
op: and
rules:
  - op: is platform
    name: 1password
  - op: is
    path: event/outcome/result
    value: failure
```

> **Note:** the exact keys under a target depend on the target's type, for example `sign_in` for a `sign-in` target. Inspect a few events in the Timeline to confirm the paths for your account before deploying a rule, and see 1Password's [Events API v3 documentation](https://www.1password.dev/events-api/v3/) for the list of actions, outcomes and stages.
