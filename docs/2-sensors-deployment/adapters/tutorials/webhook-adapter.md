# Tutorial: Creating a Webhook Adapter

LimaCharlie supports webhooks as a telemetry ingestion method. Webhooks are technically cloud [Adapters](../deployment.md), as they cannot be deployed on-prem or through the downloadable Adapter binary.

Webhook adapters are created by enabling a webhook through the `cloud_sensor` Hive feature. Webhook creation will enable a specific URL that can receive webhooks from any platform. Received data will be ingested in LimaCharlie as a Sensor, similar to an Office365 or Syslog Adapter.

## Creating a Webhook Adapter

Webhook adapters can be created either through the webapp, API, or CLI. Before creation, let's look at the basic webhook configuration and values necessary to build the adapter.

```json
{
    "sensor_type": "webhook",
    "webhook": {
        "secret": "some-secret-value-hard-to-predict",
        "signature_secret": "",
        "signature_header": "",
        "signature_scheme": "",
        "client_options": {
            "hostname": "<any_name>",
            "identity": {
                "oid": "<oid>",
                "installation_key": "<installation_key>"
            },
            "platform": "json",
            "sensor_seed_key": "<any-super-secret-seed-key>"
        }
    }
}
```

Field descriptions:

- `secret`: this secret value will be part of the URL to accept your webhooks. It enables you to prevent or revoke unauthorized access to a hook.
- `signature_scheme`, `signature_header`, `signature_secret`: optional verification of a signature the sender computes over each request. Leave all three empty to authenticate with `secret` alone. The supported schemes are `hmac-sha256`, `standard-webhooks` and `custom`. See [Signature verification](#signature-verification).
- `signature`: the settings of the `custom` scheme (algorithm, keys, headers, signed payload). Only valid with `signature_scheme: custom`. See [The `custom` scheme](#the-custom-signature-scheme).
- `challenge`: optional reply to the registration handshake some platforms run before they start sending events (a token you must echo back). See [Registration challenges](#registration-challenges-challenge).
- `dr_rules`: optional, evaluate D&R rules on each request as it arrives, and tell the sender whether it was accepted. See [Accepting and rejecting requests with D&R rules](#accepting-and-rejecting-requests-with-dr-rules-dr_rules).
- `client_options.mapping.events_path`: optional path to a list of events inside each JSON object the sender posts, for senders that batch several events in an envelope. See [Splitting batched events](#splitting-batched-events-events_path).
- `client_options.hostname`: provide your own name for the webhook adapter.
- `client_options.identity.oid`: the OID of the organization you wish to send to.
- `client_options.identity.installation_key`: the installation key to be used for the adapter.
- `client_options.platform`: the data format (typically `json` for webhooks).
- `client_options.sensor_seed_key`: an arbitrary value used to generate a stable Sensor ID.

When the above configuration is provided to LimaCharlie, a webhook adapter will appear and be available for webhook event ingestion. Here's an example of creating the above record through the LimaCharlie CLI:

```bash
echo '{"sensor_type": "webhook", "webhook": {"secret": "some-secret-value-hard-to-predict", "signature_secret": "", "signature_header": "", "signature_scheme": "", "client_options": {"hostname": "<any_name>", "identity": {"oid": "<oid>", "installation_key": "<installation_key>"}, "platform": "json", "sensor_seed_key": "test-webhook"}}}' | limacharlie hive set --hive-name cloud_sensor --key my-webhook --enabled
```

After creating the webhook, you will be provided with a geo-dependent URL, respective to your LimaCharlie Organization location. You can also retrieve your webhook URLs with either of the following commands:

- REST API: [getOrgURLs](https://api.limacharlie.io/static/swagger/#/Org/get_orgs__oid___urls)
- Python SDK:

```python
python3 -c "from limacharlie.client import Client; from limacharlie.sdk.organization import Organization; print(Organization(Client()).get_urls()['hooks'])"
```

## Using the webhook adapter

After capturing the webhook URL in the previous step, only a few more pieces of data are necessary to construct the webhook ingestion.

Let's assume the returned domain looks like `9157798c50af372c.hook.limacharlie.io`, the format of the URL would be:

`https://9157798c50af372c.hook.limacharlie.io/OID/HOOKNAME/SECRET`, where:

- OID is the Organization OID provided in the configuration above.
- HOOKNAME is the name (key) of the `cloud_sensor` record, `my-webhook` in the example above. It is not the `hostname`.
- SECRET is the secret value provided in the configuration. You can provide the secret value in the URL, as an HTTP header named `lc-secret`, or in the standard `Authorization` header (see below).

### Sending the secret in the Authorization header

Some platforms can only be configured with a URL and an `Authorization` header value. For those, leave the secret out of the URL (use `https://<hook-domain>/OID/HOOKNAME`) and put it in the `Authorization` header. The secret is looked for in this order, and the first location that carries a value is the one used:

1. the last component of the URL path,
2. the `lc-secret` header,
3. the `Authorization` header.

The `Authorization` header can take any of these forms:

- `Authorization: SECRET`
- `Authorization: Bearer SECRET` (the scheme is not case sensitive)
- `Authorization: Basic BASE64` where `BASE64` is the encoding of `username:SECRET`. The username is ignored, the password must be the secret.

A raw value that starts with `Bearer` or `Basic` followed by a space is read as that scheme, so a secret that itself starts that way must be sent in the URL or the `lc-secret` header. Any other value is refused with a `401`, like a wrong secret. Webhooks with a signature scheme configured (`signature_scheme`) still require a valid signature on top of the secret.

## Supported Webhook Format

When sending data via POST requests to the URL, the body of your request is expected to be one or many JSON events. Supported formats include:

- Simple JSON object:

  - `{"some":"data"}`
- List of JSON objects:

  - `[{"some":"data"},{"some":"data"}]`
- Newline separated JSON objects like:

```json
{"some":"data"}
{"some":"data"}
{"some":"data"}
```

Or, one of the above, but compressed using gzip.

With the completed webhook URL, you can begin sending events and will see them in the Timeline for your webhook Adapter.

## Response codes

A webhook request is answered with one of these status codes. Senders that retry on errors (most do on `5xx`) will resend the request.

| Status | Meaning |
|--------|---------|
| `200` | The events were accepted and queued for ingestion. The body is `{"success":true}`, or a JSON-RPC 2.0 response when the request itself is a JSON-RPC 2.0 request. With [D&R rules](#accepting-and-rejecting-requests-with-dr-rules-dr_rules) on the webhook, a rejected request also gets a `200`, with `"success":false,"rejected":true` in the body. |
| `400` | The body could not be parsed, or the compressed body is corrupt, or the URL is malformed. |
| `401` | The secret is wrong, or the signature is missing or invalid. |
| `409` | The same signed delivery is already being processed. The response carries a `Retry-After` header; the sender should retry later. |
| `413` | The request is too large: over 8 MiB raw (16 MiB once decompressed). Nothing is ingested. Split it into smaller requests. |
| `500` | An internal error. The sender should retry later. |
| `503` | The adapter's queue is full or its configuration is being reloaded. The response carries a `Retry-After` header; the sender should retry later. |

## Signature verification

By default the `secret` in the URL (or in a header) is the only thing that authenticates a request. A signature adds a second check: the sender computes a signature over each request with a key you share, and the adapter refuses any request whose signature does not verify. It protects against a leaked URL and against tampering in transit.

Set `signature_scheme` to one of:

| Scheme | For |
|--------|-----|
| `hmac-sha256` | GitHub-style `sha256=<hex>` signatures. Header configurable. |
| `standard-webhooks` | Senders that follow the [Standard Webhooks](https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md) specification, such as GitLab signing tokens. |
| `custom` | Anything else: you describe the algorithm, headers, key format and signed bytes. |

An unknown `signature_scheme` value is rejected when you save the record. A record that already holds one can still be saved with that value unchanged. Such a hook verifies no signatures: only the `secret` protects it. Save it again with a supported scheme to turn verification on.

Behaviour shared by all schemes:

- A request with a missing or wrong signature is refused with `401`. The response never says which part failed.
- The signature is computed over the raw request body as the sender produced it. If the sender compresses the request with gzip, the signature covers the decompressed bytes.
- A repeat of a delivery accepted in the last 24 hours is acknowledged with `{"success":true,"duplicate":true}` and not ingested again. What counts as a repeat depends on the scheme: the same signature (`hmac-sha256`), the same `webhook-id` (`standard-webhooks`), or the same signed payload (`custom`). With `hmac-sha256`, or a `custom` payload of just `{body}`, two identical bodies within 24 hours are therefore ingested once. If a sender repeats the same body for separate events that all matter, leave the signature scheme out: a hook without one does not remove duplicates.
- JSON events from a verified request carry `"__lc_signature_verified": true`, so a D&R rule can require it. The field is removed from events of any request that was not verified, so a sender cannot set it.
- A scheme set without a usable key refuses every request.

### The `hmac-sha256` scheme

The format GitHub uses for `X-Hub-Signature-256`:

- `signature_header` is the header carrying the signature (default `X-Hub-Signature-256`). Its value must be `sha256=` followed by the hex HMAC-SHA256 of the raw request body.
- `signature_secret` is the HMAC key: the value, or a reference to a stored secret like `hive://secret/<name>`.

### The `standard-webhooks` scheme

- The headers are fixed by the specification: `webhook-id`, `webhook-timestamp` (unix seconds) and `webhook-signature`. `signature_header` is ignored.
- `signature_secret` is the signing token exactly as the sender shows it: `whsec_` followed by base64 of at least 24 random bytes. Anything else refuses every request.
- The signed content is `<webhook-id>.<webhook-timestamp>.<body>`, with HMAC-SHA256. `webhook-signature` holds one or more space-separated `v1,<base64>` entries; the request is accepted if any of them matches. Entries of other versions are ignored.
- A timestamp more than 5 minutes away from the current time is refused even when the signature is valid.
- Duplicates are detected by `webhook-id`, so a sender's resend of the same message (which carries a new timestamp and signature) is not ingested twice.

### The `custom` signature scheme

`custom` covers senders whose signature format is not one of the two above. Everything is declared in the `signature` block:

- The block is required with `custom` and rejected with any other scheme.
- Saving `custom` without a `signature` block is refused. A stored record in that state fails closed: every delivery gets `401`.
- `signature_secret` and `signature_header` are not used, and setting either is refused.

```yaml
signature_scheme: custom
signature:
  algorithm: hmac-sha256
  keys:
    - hive://secret/my-signing-key
  headers:
    - X-Signature
  prefix: "v0="
  encoding: hex
  payload: "v0:{header:X-Timestamp}:{body}"
  timestamp:
    source: header:X-Timestamp
    tolerance: 5m
```

| Field | Required | Description |
|-------|----------|-------------|
| `algorithm` | yes | One of `hmac-sha1`, `hmac-sha256`, `hmac-sha512`, `rsa-pss-sha256`, `rsa-pss-sha512`, `rsa-pkcs1v15-sha256`, `rsa-pkcs1v15-sha512`, `ecdsa-p256-sha256`, `ed25519`. |
| `keys` | yes | 1 to 5 keys. A request is accepted if any key verifies it, which is how you rotate a key without downtime. Each key is the value itself or a reference like `hive://secret/<name>`. See [Key formats](#key-formats). |
| `headers` | yes | 1 to 3 different header names that may carry the signature. Header names are not case sensitive. A request is accepted if a signature in any of them verifies. |
| `encoding` | yes | How the signature is written in the header: `hex`, `base64` or `base64url`. |
| `prefix` | no | Text removed from the start of each signature value before decoding, for example `sha256=` or `v0=`. |
| `format` | no | How the header value is read: `plain` (default), `list` or `kv`. See [Header formats](#header-formats). |
| `separator` | no | The separator for `list` and `kv`, 1 to 4 characters. Default `,`. Refused with `plain`. |
| `signature_key` | with `kv` | For `kv`, the key whose values are the signatures, for example `v1`. Refused with other formats. |
| `payload` | no | A template for the exact bytes that were signed. Default `{body}`. It must contain `{body}`. See [Signed payload](#signed-payload). |
| `timestamp` | no | Rejects requests outside a time window. See [Timestamp tolerance](#timestamp-tolerance). |

#### Key formats

- HMAC algorithms: the key is the secret's bytes exactly as you wrote them. To supply binary keys, prefix the value with `hex:` or `base64:` and the rest is decoded first. A sender's own prefix (such as Stripe's `whsec_`) is part of the key unless the sender's documentation says to remove it.
- RSA and ECDSA: the public key as PEM, either `PUBLIC KEY` (SPKI) or `RSA PUBLIC KEY`.
- `ed25519`: a PEM public key, or the raw 32 bytes written as `hex:<hex>` or `base64:<base64>`.

For a key stored as a secret, the `hex:` and `base64:` prefixes and PEM parsing apply to the secret's value, so a secret can hold, for example, `base64:<base64>`.

Keys written in the record itself are checked when you save it. A key stored as `hive://secret/...` can only be checked when a request arrives. A key that cannot be read or parsed then is skipped, and if no key is usable every delivery gets `401`. RSA keys must be 2048 to 8192 bits, ECDSA keys must be on the P-256 curve, and a key can be at most 16 KiB.

RSA-PSS verification accepts any salt length, so senders that sign with the maximum salt length work. ECDSA signatures are accepted in DER form or as the raw 64-byte `r||s` form.

#### Header formats

- `plain`: the whole header value (after `prefix`) is one signature.
- `list`: the value holds several signatures split by `separator`, for example during a key rotation or when several algorithms are offered. Each is tried.
- `kv`: the value is a list of `key=value` pairs split by `separator`, for example `t=1700000000,v1=abc,v1=def`. Every value whose key is `signature_key` is a signature. Other pairs are ignored, but can be used in the payload and timestamp with `{kv:<name>}` and `kv:<name>`.

#### Signed payload

`payload` describes the bytes the sender signed, with these placeholders. Any other text is used as written.

| Placeholder | Replaced with |
|-------------|---------------|
| `{body}` | The raw request body. |
| `{header:<name>}` | The value of a request header. |
| `{kv:<name>}` | A field of the `kv` signature header, for example `{kv:t}`. |

Examples: `{body}` (the default), `{header:X-Timestamp}{body}`, `v0:{header:X-Slack-Request-Timestamp}:{body}`, `{kv:t}.{body}`.

`{body}` is required, because a signature that does not cover the body would let anyone holding one signed request change its content. A `{` always starts a placeholder, so the text cannot contain a literal brace. A header or field that the template names must be present in the request, or the signature does not verify.

#### Timestamp tolerance

When `timestamp` is set, a request whose timestamp is outside the allowed window is refused with `401` even if its signature is valid. This stops a captured request from being replayed later.

- `source`: where the timestamp is read: `header:<name>`, `kv:<name>` (a field of the signature header) or `body:<json path>` (a field of the JSON body, such as `webhookTimestamp`).
- `tolerance`: how far from the current time the timestamp may be, as a duration like `5m` or `90s`. Default `5m`, maximum `24h`.
- The format is detected: an integer is unix seconds (or milliseconds when larger than 10^12), otherwise RFC 3339, otherwise an HTTP date.

A `header:` or `kv:` timestamp must also be part of `payload`, and the record is refused otherwise: a timestamp the signature does not cover could be replaced on a replayed request. A `body:` timestamp is always covered. A `kv:` source needs `format: kv`.

If the signed payload contains the timestamp, set `timestamp` too, otherwise the timestamp is signed but never checked.

### Limits of the `custom` scheme

The work spent verifying one request is bounded. A request that needs more than this to find its matching signature gets `401`.

| Limit | Value |
|-------|-------|
| Values read per signature header name (a header sent several times) | 4 |
| Signatures read from one header value | 10 |
| Items read from one `list` or `kv` header value | 64 |
| Different signed payloads in one request (they differ only when `{kv:}` values differ) | 3 |
| HMAC passes over the body: different payloads × keys | 6 |
| RSA, ECDSA and Ed25519 verifications (signatures × keys) | 16 |

With the usual one signed payload per request, all 5 HMAC keys fit. With public keys, many signatures and many keys together can reach the limit of 16, so list only the keys you need.

## Registration challenges (`challenge`)

Many platforms check that you control a webhook URL before they send events. They send a registration request carrying a token and expect it echoed back in a specific way. The `challenge` block tells the adapter how to recognise that request and what to reply. The challenge is only answered; it is never ingested as an event.

```yaml
challenge:
  method: POST
  match:
    - source: body:type
      equals: url_verification
  token: body:challenge
  response:
    format: json
    json:
      challenge: "{token}"
```

| Field | Required | Description |
|-------|----------|-------------|
| `method` | no | `GET`, `POST` or `OPTIONS`. Empty matches any method. |
| `match` | no | Up to 5 conditions that must all hold. Each has a `source` and optionally `equals`. Without `equals`, the value must be present and non-empty. With it, it must match exactly. |
| `token` | yes | Where the value to echo comes from. It must be present and non-empty for the request to count as a challenge. |
| `verify_token` | no | A shared token the sender must include. See below. |
| `signed` | no | When `true`, the hook's signature check must also pass on the challenge request. Default `false`. Needs a `signature_scheme`. |
| `response` | yes | The reply. See below. |

### Sources

A `source` (in `match`, `token` and `verify_token`) points into the request:

- `query:<name>`: a URL query parameter, URL-decoded. The name can contain dots, such as `query:hub.challenge`.
- `header:<name>`: a request header. Not case sensitive.
- `body:<json path>`: a field of the JSON body. Keys are separated by dots and list elements are addressed as `[n]`, for example `type`, `payload.plainToken` or `[0].data.validationCode`. Only text and number values can be read.

### Verifying the sender with `verify_token`

Some platforms send a token you chose when registering (Meta's `hub.verify_token`). Set `verify_token` to the `source` where it arrives and its expected `value`, either the text itself or a reference like `hive://secret/<name>`. The comparison takes constant time. A request with a different value is not answered as a challenge.

### The reply

| Field | Description |
|-------|-------------|
| `status` | An HTTP status from 200 to 299. Default 200. |
| `format` | `text` (default): the body is the token, as `text/plain; charset=utf-8`. `json`: the body is a JSON object built from `json`, as `application/json`. `empty`: no body. |
| `json` | For `format: json`, 1 to 5 fields, each a name and a value template. Required with `json`. |
| `headers` | Up to 5 extra response headers, each a name and a value template. Only the headers listed under [Reply headers](#reply-headers) can be set. |

Templates may use `{token}`, the echoed value. Other text in a template is used as written, for example `*`. A `{` always starts a placeholder, so the text cannot contain a literal brace.

A reply holds only the token and your fixed text, never anything computed from a secret. Platforms that expect an HMAC of the token in the reply are [not supported](webhook-adapter-presets.md#not-supported).

#### Reply headers

Response headers are limited to an allowlist. A record that names any other header is refused when you save it. Header names are not case sensitive.

- `Allow`
- `Cache-Control`
- `WebHook-Allowed-Origin`
- `WebHook-Allowed-Rate`
- Headers starting with `X-`, except `X-Forwarded-*`, `X-Real-IP`, `X-Content-Type-Options`, `X-Accel-*` and `X-Sendfile`

### How requests are matched

- Requests other than `POST` (a registration `GET` or `OPTIONS`) are checked like any request: the URL must name a real hook and carry the right secret. If the secret is wrong, the hook has no `challenge`, the request does not match, or a `signed` check fails, the reply is the same empty `200` as before this feature existed. Nothing is revealed about the hook.
- A `POST` must pass the secret check first, like any event. If it then matches, it is answered as a challenge; otherwise it goes on as a normal event.
- By default a challenge is answered before the signature check, because some platforms (Azure Event Grid, for one) do not sign the handshake. Set `signed: true` for platforms that do sign it (Twitch).
- A challenge is neither ingested nor counted as a duplicate of an earlier request, so a platform can repeat it as often as it wants.
- The token is limited to 1024 bytes of UTF-8 text without control characters (such as line breaks). A token that breaks this is not echoed and the reply is the empty `200`. Responses always carry `X-Content-Type-Options: nosniff`, and JSON replies are properly escaped.
- `body:` sources are read only from the body of a `POST` of at most 64 KiB (decompressed). A larger request, or one with another method, never matches on them.

For ready-made `challenge` and `signature` settings for common platforms, see [Webhook adapter presets](webhook-adapter-presets.md).

## Splitting batched events (`events_path`)

Some platforms push several events in a single request, wrapped in an envelope, for example:

```json
{"jsonrpc": "2.0", "method": "addEvents", "params": {"events": [{"id": 1}, {"id": 2}, {"id": 3}]}, "id": 123}
```

By default this whole envelope is ingested as a single event. Set `client_options.mapping.events_path` to the location of the list inside the envelope, as object keys separated by `/` (here `params/events`), to ingest each element of the list as its own event instead:

```json
{
    "sensor_type": "webhook",
    "webhook": {
        "secret": "some-secret-value-hard-to-predict",
        "client_options": {
            "hostname": "<any_name>",
            "identity": {
                "oid": "<oid>",
                "installation_key": "<installation_key>"
            },
            "platform": "json",
            "sensor_seed_key": "<any-super-secret-seed-key>",
            "mapping": {
                "events_path": "params/events"
            }
        }
    }
}
```

An `events_path` directly under `webhook`, as in older examples, is no longer accepted. Move it to `client_options.mapping`. The option works the same way for [every Adapter](../usage.md#splitting-batched-events).

- Each object in the list becomes an event.
- Each string in the list is handled like a line of newline-separated text, so formats such as CEF go through the adapter's normal text parsing.
- If a list mixes objects and strings, all the objects are ingested as events, then all the strings as text lines. The relative order between the two kinds is not kept.
- A list that holds anything other than objects and strings (numbers, `null`, nested lists) is not split: the envelope is ingested unchanged, so no data is lost.
- If the path is missing from an object, does not lead to a list, or leads to a list that would produce no event (empty, or only empty strings), that object is ingested unchanged. This keeps pings and test messages, and means a request is never acknowledged with nothing ingested.
- Keys are matched exactly, and `events_path` has no wildcards or list indexes. It is applied to each JSON object of the request, so it also works with the list and newline-separated formats above. It is not applied to form-encoded bodies.

Signature verification, if enabled, is computed over the original request body. Rules on the webhook ([`dr_rules`](#accepting-and-rejecting-requests-with-dr-rules-dr_rules)) see the request as the sender posted it, before it is split.

## Accepting and rejecting requests with D&R rules (`dr_rules`)

A webhook can evaluate D&R rules on each request before it answers the sender. Rules mark a request as accepted or rejected. Use this to separate the requests you trust from the others, or to tell the sender that a request was not what you expect.

**A rejected request is still ingested.** Rejecting changes the reply and marks the events. It doesn't drop them.

```yaml
sensor_type: webhook
webhook:
  secret: some-secret-value-hard-to-predict
  dr_rules:
    enabled: true
    fail_closed: false
    default_reject: false
  client_options:
    hostname: my-webhook
    identity:
      oid: <oid>
      installation_key: <installation_key>
    platform: json
    sensor_seed_key: my-webhook
```

| Field | Default | Description |
|-------|---------|-------------|
| `enabled` | `false` | Evaluate rules on the requests this webhook receives |
| `default_reject` | `false` | When `true`, reject every request that no `webhook accept` rule matches, including when you have no rule |
| `fail_closed` | `false` | What to do when a rule can't be evaluated or the rules can't be loaded. `false` accepts the request unless another rule rejects it. `true` rejects it |

### Which rules are evaluated

The webhook uses the enabled rules of your Organization that have `target: webhook` and a `webhook accept` or `webhook reject` action. The same rules apply to all the webhooks with `dr_rules` enabled. See [Webhook Target](../../../3-detection-response/alternate-targets.md#webhook-target) for how to write them, and [Response Actions](../../../8-reference/response-actions.md) for the two actions.

- One matching `webhook reject` rule is enough to reject a request, even if other rules accept it.
- The result applies to the whole request. If it holds several events and a rule rejects one of them, all of them are marked as rejected. [OpenTelemetry requests](otel-webhook.md) are the exception: each record is evaluated and marked on its own.
- With `events_path`, rules see the whole envelope, and each event split from it gets the same marks.

### What the sender receives

A request rejected by a rule is answered with a `200`, so that the sender doesn't send it again:

```json
{"success":false,"rejected":true,"rule":"dr-general/my-rule"}
```

`rule` is the rule that rejected the request. It is absent when the request was rejected by `default_reject`. If the request is a JSON-RPC 2.0 request, this object is the `result` of the JSON-RPC response.

An accepted request gets the usual `{"success":true}`. OpenTelemetry senders always get a success, with a message that says how many records were rejected.

### How events are marked

While `dr_rules` is enabled, every event the webhook ingests carries these fields:

| Field | Description |
|-------|-------------|
| `__lc_accepted` | `true` if the request was accepted, `false` if it was rejected |
| `__lc_rule_match` | The rule that decided, for example `dr-general/my-rule`. Absent when no rule matched |

A line of text becomes a JSON object with the same fields, and the text is in the `_` field.

You can use the fields in other D&R rules and in searches. For example, this rule creates a detection for each event of a rejected request:

```yaml
detect:
  event: json
  op: is
  path: event/__lc_accepted
  value: false
respond:
  - action: report
    name: Rejected webhook request
```

`json` is the event type of webhook events with `platform: json`, unless the adapter sets an `event_type_path`. Rely on these fields only for webhooks with `dr_rules` enabled. Otherwise nothing stops a sender from adding them to its own events.

## Example: Bitdefender GravityZone Event Push Service

[Bitdefender GravityZone](https://www.bitdefender.com/business/support/en/77209-135319-setpusheventsettings.html) can push events to an HTTPS endpoint, and only needs a `2xx` response back. It sends its configured `authorization` value in the `Authorization` header, and batches events as `params/events` in a JSON-RPC message.

First create the webhook adapter, with `client_options.mapping.events_path` set:

```bash
echo '{"sensor_type": "webhook", "webhook": {"secret": "some-secret-value-hard-to-predict", "client_options": {"hostname": "bitdefender-gravityzone", "identity": {"oid": "<oid>", "installation_key": "<installation_key>"}, "platform": "json", "sensor_seed_key": "bitdefender-gravityzone", "mapping": {"events_path": "params/events"}}}}' | limacharlie hive set --hive-name cloud_sensor --key bitdefender --enabled
```

Then, in the GravityZone [`setPushEventSettings`](https://www.bitdefender.com/business/support/en/77209-135319-setpusheventsettings.html) API call, use the hook URL without the secret and pass the secret as the `authorization` value:

```json
{
    "params": {
        "status": 1,
        "serviceType": "jsonRPC",
        "serviceSettings": {
            "url": "https://<hook-domain>/<oid>/bitdefender",
            "requireValidSslCertificate": true,
            "authorization": "Bearer some-secret-value-hard-to-predict"
        },
        "subscribeToEventTypes": {
            "modules": true,
            "new-incident": true
        }
    },
    "jsonrpc": "2.0",
    "method": "setPushEventSettings",
    "id": "1"
}
```

Every event of each push shows up individually in the Timeline of the adapter.
