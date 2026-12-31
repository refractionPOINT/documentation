# 1Password

[1Password](https://1password.com/) provides an Events API to fetch audit logs. Events can be ingested directly via a cloud-to-cloud or CLI Adapter.

LimaCharlie supports two ways of authenticating against 1Password:

- **Events API v3 (recommended):** an OAuth application using the client credentials flow. See [1Password's Events API v3 documentation](https://www.1password.dev/events-api/v3/).
- **Legacy token:** the Events Reporting bearer token for the older Events API. It keeps working, but 1Password retires the legacy API on **June 30, 2027**. See [Migrating from the legacy token](#migrating-from-the-legacy-token).

1Password telemetry can be addressed via the `1password` platform.

## Adapter Deployment

1Password events can be collected directly from the 1Password API, via a cloud-to-cloud Adapter, or via the CLI Adapter. The credentials you set select the API version, and an adapter uses exactly one:

- `client_id` and/or `client_secret` set: Events API v3. Both are then required.
- Only `token` set: legacy token.
- `token` together with `client_id` or `client_secret` is rejected, as is a configuration with neither.

### Events API v3 (OAuth)

Adapters using Events API v3 require the following options:

- `client_id`: the client ID of your 1Password OAuth application.
- `client_secret`: the client secret of your 1Password OAuth application.
- `endpoint`: the region of your 1Password account, one of `business`, `enterprise`, `ca` or `eu` (see the table below).
- `account`: *(optional)* the 1Password account to read events from. Defaults to `-`, the account that owns the OAuth application. Otherwise it must be the account ID, letters and digits only. Setting `account` without `client_id` / `client_secret` is rejected.

Create the OAuth application in your 1Password account:

1. Sign in to 1Password.com, select **Integrations** in the sidebar, then **Directory** › **Events reporting**.
2. Select **Continue with OAuth**.
3. Keep the **View audit events** scope (`audit-events.view`) selected.
4. Save the client ID and client secret: 1Password shows the secret only once.

If you create the application from **Directory** › **OAuth Application** instead, choose the **Client credentials** grant type and the **View audit events** scope.

See 1Password's [Events API v3 documentation](https://www.1password.dev/events-api/v3/manage-integrations) for details on managing the integration.

| `endpoint` | 1Password account | Events API v3 host |
| --- | --- | --- |
| `business` | 1Password.com (Business) | `api.1password.com` |
| `enterprise` | 1Password.com (Enterprise) | `api.ent.1password.com` |
| `ca` | 1Password.ca | `api.1password.ca` |
| `eu` | 1Password.eu | `api.1password.eu` |

`endpoint` may also be an `https://` base URL. A legacy `https://events.*` host is mapped to its v3 host, and any other URL is used as given. For cloud-to-cloud adapters hosted by LimaCharlie, a v3 `endpoint` must be one of the four regions or an `https://` host under `1password.com`, `1password.ca` or `1password.eu`; the configuration is rejected otherwise.

The adapter exchanges the client credentials for a short-lived access token and refreshes it on its own. It polls a single audit event stream that contains every event category (sign-ins, item usage, administrative changes and so on) every 30 seconds. The CLI Adapter honors the `HTTPS_PROXY` and `NO_PROXY` environment variables.

Like the legacy mode, each time the adapter starts it begins at the current time: events that 1Password recorded while the adapter was not running are not collected.

> **Note:** 1Password applies Events API rate limits per account (600 requests per minute and 30,000 per hour), across all integrations that read events from it. Other integrations reading the same account share the adapter's budget.

### Legacy token

Legacy adapters require the following options:

- `token`: the Events Reporting API token provisioned through 1Password.
- `endpoint`: the API endpoint to use, depending on your 1Password plan: `business`, `enterprise`, `ca` or `eu`.

You can generate an access token from 1Password at [this link](https://support.1password.com/events-reporting/).

### Secrets

In a cloud-to-cloud configuration, `client_id`, `client_secret`, `token` and `endpoint` can each be a `hive://secret/<name>` reference to a [Hive secret](../../../7-administration/config-hive/secrets.md) instead of a literal value.

## Cloud-to-Cloud Adapter

LimaCharlie offers a 1Password guided configuration in the web UI. From your 1Password instance, you will need:

- For Events API v3: the OAuth application's client ID and client secret, and optionally the account.
- For the legacy API: a 1Password API access token.
- Endpoint; one of the following:

  - 1Password.com (Business)
  - 1Password.com (Enterprise)
  - 1Password.ca
  - 1Password.eu

The form has an **API version** selector. **Events API v3 (OAuth, recommended)** is the default for a new adapter; **Legacy token** is still available. The form only shows, and saves, the keys of the selected version: switching an existing adapter from one to the other and saving drops the other version's keys (for example, the token when you switch to v3).

After providing an [Installation Key](../../installation-keys.md), provide the required values and LimaCharlie will establish a Cloud Adapter for 1Password events.

### Infrastructure as Code Deployment

LimaCharlie IaC Adapter can also be used to ingest 1Password events. Set `client_options.platform` to `1password` so that LimaCharlie parses the events as described in [Events](#events); with another platform, such as `json`, the events are ingested as generic JSON.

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
    platform: "1password"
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
    platform: "1password"
    sensor_seed_key: "1password-sensor-unique-name"
```

## Events

LimaCharlie creates one Sensor per user, keyed by the user's email address. With Events API v3, an actor that has no email (for example a service account or a system actor) is keyed by its name, or by its ID when it has no name. An event with no actor identity at all is attached to the adapter's own Sensor.

With **Events API v3**, each event is ingested exactly as 1Password sends it, with these LimaCharlie conventions:

| Item | Value |
| --- | --- |
| Event type | The event's `action`, for example `sign-in.evaluate`, `user.mfa.disable` or `vault-item.fill`. Falls back to the event's `category`, then to `unknown`. |
| Event time | The event's `create_time`. |
| Sensor | The actor's email (`actor.email`), falling back to the actor's name, then its ID. Events without any of these land on the adapter's own Sensor. |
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
- **Sensors:** sensors are still keyed by user email when the actor has one, so as long as the adapter keeps the same `sensor_seed_key`, existing per-user sensors continue to be used. Actors without an email fall back to their name or ID.
- **Payload:** the payload is 1Password's v3 schema, unchanged. There is **no one-to-one mapping** between legacy and v3 fields.

Because of the last point, D&R rules, outputs and saved searches that reference legacy event types or fields must be rewritten against the v3 schema. To migrate without a gap, add a second adapter using v3 credentials, update your rules so they cover both shapes, then retire the legacy adapter once the v3 data looks right.

> **Note:** a single adapter uses either the token or the OAuth credentials, never both. Switching an adapter in place changes the shape of the events it produces from that point on.

### Rule examples

Rules for the `1password` platform select events with `event` and `op: is platform`, as in the [D&R operators reference](../../../8-reference/detection-logic-operators.md).

**Failed sign-in with invalid credentials.** In v3, sign-in attempts are `sign-in.evaluate` events. `outcome.result` holds the result, and the target of type `sign-in` carries the `stage` that was evaluated. The `targets` field is a list, so the example uses the [`scope`](../../../8-reference/detection-logic-operators.md#scope) operator to check the target's type and stage on the same list element.

Legacy:

```yaml
detect:
  event: credentials_failed
  op: is platform
  name: 1password
respond:
  - action: report
    name: 1password-credentials-failed
```

Events API v3:

```yaml
detect:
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
respond:
  - action: report
    name: 1password-credentials-failed
```

**Sign-in blocked because of an outdated client.** The legacy `modern_version_failed` category corresponds to the `client-version` stage in v3. Only `sign-in` targets carry a `sign_in` key, so a single condition on the stage can use the `?` list wildcard instead of `scope`.

Legacy:

```yaml
detect:
  event: modern_version_failed
  op: is platform
  name: 1password
respond:
  - action: report
    name: 1password-client-version-blocked
```

Events API v3:

```yaml
detect:
  event: sign-in.evaluate
  op: and
  rules:
    - op: is platform
      name: 1password
    - op: is
      path: event/outcome/result
      value: failure
    - op: is
      path: event/targets/?/sign_in/stage
      value: client-version
respond:
  - action: report
    name: 1password-client-version-blocked
```

**Any sign-in failure, whatever the stage.** v3 no longer needs one rule per legacy category:

```yaml
detect:
  event: sign-in.evaluate
  op: and
  rules:
    - op: is platform
      name: 1password
    - op: is
      path: event/outcome/result
      value: failure
respond:
  - action: report
    name: 1password-sign-in-failed
```

> **Note:** the exact keys under a target depend on the target's type, for example `sign_in` for a `sign-in` target. Inspect a few events in the Timeline to confirm the paths for your account before deploying a rule, and see 1Password's [Events API v3 documentation](https://www.1password.dev/events-api/v3/) for the list of actions, outcomes and stages.
