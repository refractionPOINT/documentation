# Webhook Adapter Presets

Ready-to-copy settings for sending the webhooks of common platforms to a [webhook adapter](webhook-adapter.md). Each preset uses the `challenge` and `signature` settings described there, and is based on the platform's own documentation, linked in each section.

Each preset shows the part of the `cloud_sensor` record that differs from the basic configuration. Keep `secret` and `client_options` as in the [basic configuration](webhook-adapter.md#creating-a-webhook-adapter). The examples are YAML; the same keys work as JSON.

Notes that apply to every preset:

- Keys, signing secrets and tokens are shown as `hive://secret/<name>` references to a secret you create first, for example with `read -rs V && jq -n --arg s "$V" '{secret: $s}' | limacharlie secret set --key <name> --enabled`, which keeps the value off the command line. You can also write the value in the record directly.
- Platforms that verify the URL when you register it call the hook URL, so the URL they are given must carry the secret (`https://<hook-domain>/<oid>/<hook-name>/<secret>`) unless the platform lets you set an `Authorization` header.
- Where a detail is marked **unconfirmed**, the platform's public documentation does not state it. Test with a real delivery before relying on it.

## Registration and signature presets

### Overe

Docs: [Overe webhooks](https://intercom.help/overe/en/articles/9963439-using-webhooks)

Overe registers a URL with `POST <url>?subscription_challenge=<string>` and expects `{"subscriptionChallenge": "<string>"}`. Deliveries are signed with RSA-PSS (SHA-256) over `<body>.<Date header>`, with the public key shown in the Overe portal.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: custom
  signature:
    algorithm: rsa-pss-sha256
    keys:
      - |
        -----BEGIN PUBLIC KEY-----
        <public key from the Overe portal>
        -----END PUBLIC KEY-----
    headers:
      - X-Overe-Signature
    encoding: base64
    format: list
    separator: ","
    payload: "{body}.{header:Date}"
    timestamp:
      source: header:Date
      tolerance: 5m
  challenge:
    method: POST
    token: query:subscription_challenge
    response:
      format: json
      json:
        subscriptionChallenge: "{token}"
```

Unconfirmed: Overe describes the signature header as a list of signatures but does not state the separator or whether each value has a prefix. If a real delivery shows a version prefix before each signature, set `prefix` to it. The documentation also calls `Date` a unix timestamp in the text and parses it as a date in its example; the adapter accepts both forms.

### Microsoft Graph change notifications

Docs: [Graph webhook delivery](https://learn.microsoft.com/en-us/graph/change-notifications-delivery-webhooks)

When you create a subscription, Graph sends `POST <url>?validationToken=<token>` and expects the decoded token back as plain text within 10 seconds.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  challenge:
    method: POST
    token: query:validationToken
    response:
      format: text
```

Graph does not sign notifications. It repeats the `clientState` value you chose when creating the subscription in each notification (`value[].clientState`). The adapter does not check it. Check it in a D&R rule on the ingested events. Graph rich notifications with resource data use signed tokens, see [Not supported](#not-supported).

### Okta event hooks

Docs: [Okta event hooks](https://developer.okta.com/docs/concepts/event-hooks/)

When you click Verify, Okta sends a `GET` with an `x-okta-verification-challenge` header and expects `{"verification": "<value>"}`. Okta authenticates its events with a secret in the `Authorization` header, which the adapter accepts as the hook secret.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  challenge:
    method: GET
    token: header:x-okta-verification-challenge
    response:
      format: json
      json:
        verification: "{token}"
```

Use the URL `https://<hook-domain>/<oid>/<hook-name>` and set the hook secret as the authentication secret in Okta, as described in [Sending the secret in the Authorization header](webhook-adapter.md#sending-the-secret-in-the-authorization-header). Unconfirmed: Okta's documentation does not say whether the one-time verification request carries that header. If verification fails, put the secret in the URL path instead.

### Slack Events API

Docs: [url_verification](https://docs.slack.dev/reference/events/url_verification), [verifying requests](https://docs.slack.dev/authentication/verifying-requests-from-slack/)

Slack sends `{"type": "url_verification", "challenge": "..."}` and accepts the challenge returned as plain text. Events are signed with `v0=` followed by the hex HMAC-SHA256 of `v0:<timestamp>:<body>`, keyed with your app's signing secret, and Slack requires the timestamp to be within five minutes.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: custom
  signature:
    algorithm: hmac-sha256
    keys:
      - hive://secret/slack-signing-secret
    headers:
      - X-Slack-Signature
    prefix: "v0="
    encoding: hex
    payload: "v0:{header:X-Slack-Request-Timestamp}:{body}"
    timestamp:
      source: header:X-Slack-Request-Timestamp
      tolerance: 5m
  challenge:
    method: POST
    match:
      - source: body:type
        equals: url_verification
    token: body:challenge
    response:
      format: text
```

### Dropbox

Docs: [Dropbox webhooks](https://docs.dropboxapi.com/dropbox-api/docs/webhooks)

Dropbox verifies a URL with `GET <url>?challenge=<value>` and expects the value back as plain text with `X-Content-Type-Options: nosniff`, which the adapter always sets. Notifications carry `X-Dropbox-Signature`, the HMAC-SHA256 of the body keyed with your app secret.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: custom
  signature:
    algorithm: hmac-sha256
    keys:
      - hive://secret/dropbox-app-secret
    headers:
      - X-Dropbox-Signature
    encoding: hex
  challenge:
    method: GET
    token: query:challenge
    response:
      format: text
```

Unconfirmed: the documentation does not name the encoding of the signature. Its Python sample compares a hex digest.

### Meta (Facebook, Instagram, WhatsApp)

Docs: [Meta webhooks getting started](https://developers.facebook.com/docs/graph-api/webhooks/getting-started)

Meta verifies with `GET <url>?hub.mode=subscribe&hub.challenge=<value>&hub.verify_token=<token>`: you compare `hub.verify_token` with the token you entered in the app dashboard and reply with `hub.challenge`. Events are signed in `X-Hub-Signature-256` as `sha256=` followed by the HMAC of the payload keyed with the app secret. That is the built-in `hmac-sha256` scheme.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: hmac-sha256
  signature_secret: hive://secret/meta-app-secret
  challenge:
    method: GET
    match:
      - source: query:hub.mode
        equals: subscribe
    token: query:hub.challenge
    verify_token:
      source: query:hub.verify_token
      value: hive://secret/meta-verify-token
    response:
      format: text
```

Unconfirmed: the page does not state the status code or content type of the reply, nor that the signature is hex encoded. The adapter replies `200` with plain text, and `hmac-sha256` expects hex, the format GitHub uses for the same header.

### Twitch EventSub

Docs: [Handling webhook events](https://dev.twitch.tv/docs/eventsub/handling-webhook-events/)

Twitch signs every message, including the verification, so `signed` is on. The signature is `sha256=` followed by the hex HMAC-SHA256 of the message id, the timestamp and the body joined without separators, keyed with the secret you set when creating the subscription. The reply to a `webhook_callback_verification` message is the raw challenge.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: custom
  signature:
    algorithm: hmac-sha256
    keys:
      - hive://secret/twitch-eventsub-secret
    headers:
      - Twitch-Eventsub-Message-Signature
    prefix: "sha256="
    encoding: hex
    payload: "{header:Twitch-Eventsub-Message-Id}{header:Twitch-Eventsub-Message-Timestamp}{body}"
    timestamp:
      source: header:Twitch-Eventsub-Message-Timestamp
      tolerance: 10m
  challenge:
    method: POST
    match:
      - source: header:Twitch-Eventsub-Message-Type
        equals: webhook_callback_verification
    token: body:challenge
    signed: true
    response:
      format: text
```

The 10 minute tolerance is a conservative choice: the page does not state a replay window.

### Zoom

Docs: [Zoom webhooks](https://developers.zoom.us/docs/api/webhooks/)

Zoom validates with an `endpoint.url_validation` event and expects `{"plainToken": ..., "encryptedToken": ...}`, where the second value is the hex HMAC-SHA256 of the plain token keyed with your secret token. It revalidates every 72 hours. Events are signed in `x-zm-signature` as `v0=` followed by the hex HMAC-SHA256 of `v0:<timestamp>:<body>`.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: custom
  signature:
    algorithm: hmac-sha256
    keys:
      - hive://secret/zoom-secret-token
    headers:
      - x-zm-signature
    prefix: "v0="
    encoding: hex
    payload: "v0:{header:x-zm-request-timestamp}:{body}"
    timestamp:
      source: header:x-zm-request-timestamp
      tolerance: 5m
  challenge:
    method: POST
    match:
      - source: body:event
        equals: endpoint.url_validation
    token: body:payload.plainToken
    response:
      format: json
      json:
        plainToken: "{token}"
        encryptedToken: "{token_hmac_sha256_hex}"
      hmac_secret: hive://secret/zoom-secret-token
```

Unconfirmed: Zoom's page does not give a timestamp tolerance. 5 minutes is the same as Slack's.

### Azure Event Grid

Docs: [Event Grid schema validation](https://learn.microsoft.com/en-us/azure/event-grid/end-point-validation-event-grid-events-schema), [CloudEvents schema validation](https://learn.microsoft.com/en-us/azure/event-grid/end-point-validation-cloud-events-schema), [CloudEvents webhook specification](https://github.com/cloudevents/spec/blob/main/cloudevents/http-webhook.md)

Event Grid has two handshakes, depending on the output schema of the subscription. Event Grid does not sign deliveries, so the secret in the URL is the authentication.

**Event Grid schema**: a `POST` with the header `aeg-event-type: SubscriptionValidation` and a validation code in the first event. The reply is `{"validationResponse": "<code>"}`.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  challenge:
    method: POST
    match:
      - source: header:aeg-event-type
        equals: SubscriptionValidation
    token: body:[0].data.validationCode
    response:
      format: json
      json:
        validationResponse: "{token}"
```

**CloudEvents schema** (the CloudEvents abuse protection handshake): an `OPTIONS` request with a `WebHook-Request-Origin` header, answered by allowing that origin.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  challenge:
    method: OPTIONS
    token: header:WebHook-Request-Origin
    response:
      format: empty
      headers:
        WebHook-Allowed-Origin: "{token}"
        WebHook-Allowed-Rate: "*"
        Allow: POST
```

A hook has one `challenge`, so use one hook per schema. The callback variants of both handshakes are [not supported](#not-supported).

### Stripe

Docs: [Stripe webhooks](https://docs.stripe.com/webhooks)

Stripe has no registration challenge. `Stripe-Signature` is a comma-separated list such as `t=1700000000,v1=<hex>`: the signature is the hex HMAC-SHA256 of `<t>.<body>` keyed with the endpoint's `whsec_` secret, and Stripe sends several `v1` values while a secret is being rolled. Stripe's default tolerance is 5 minutes.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: custom
  signature:
    algorithm: hmac-sha256
    keys:
      - hive://secret/stripe-webhook-secret
    headers:
      - Stripe-Signature
    format: kv
    separator: ","
    signature_key: v1
    encoding: hex
    payload: "{kv:t}.{body}"
    timestamp:
      source: kv:t
      tolerance: 5m
```

Use the `whsec_...` value as it is shown, including the prefix. During a secret rollover, list both secrets under `keys`.

### PagerDuty

Docs: [Verifying webhook signatures](https://docs.pagerduty.com/developer/verifying-webhook-signatures)

`X-PagerDuty-Signature` holds one or more `v1=<hex>` entries, several during a secret rotation. The signature is the hex HMAC-SHA256 of the body. PagerDuty documents no timestamp.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: custom
  signature:
    algorithm: hmac-sha256
    keys:
      - hive://secret/pagerduty-webhook-secret
    headers:
      - X-PagerDuty-Signature
    format: kv
    separator: ","
    signature_key: v1
    encoding: hex
```

### Box

Docs: [Box webhook signatures v2](https://developer.box.com/guides/webhooks/v2/signatures-v2/)

Box signs with two keys, a primary and a secondary, so you can reset one at a time. The signature is the base64 HMAC-SHA256 of the body followed by the `BOX-DELIVERY-TIMESTAMP` value. A request is valid if either signature verifies, and Box says to reject deliveries older than 10 minutes. Box's documentation describes no registration challenge.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: custom
  signature:
    algorithm: hmac-sha256
    keys:
      - hive://secret/box-primary-key
      - hive://secret/box-secondary-key
    headers:
      - BOX-SIGNATURE-PRIMARY
      - BOX-SIGNATURE-SECONDARY
    encoding: base64
    payload: "{body}{header:BOX-DELIVERY-TIMESTAMP}"
    timestamp:
      source: header:BOX-DELIVERY-TIMESTAMP
      tolerance: 10m
```

### Shopify

Docs: [Shopify HTTPS webhooks](https://shopify.dev/docs/apps/build/webhooks/subscribe/https)

`X-Shopify-Hmac-SHA256` is the base64 HMAC-SHA256 of the body keyed with the app's client secret. Shopify documents no timestamp.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: custom
  signature:
    algorithm: hmac-sha256
    keys:
      - hive://secret/shopify-client-secret
    headers:
      - X-Shopify-Hmac-SHA256
    encoding: base64
```

### Linear

Docs: [Linear webhooks](https://linear.app/developers/webhooks)

`Linear-Signature` is the hex HMAC-SHA256 of the body. The timestamp is in the body as `webhookTimestamp`, in milliseconds, and Linear recommends rejecting deliveries more than about a minute old.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: custom
  signature:
    algorithm: hmac-sha256
    keys:
      - hive://secret/linear-signing-secret
    headers:
      - Linear-Signature
    encoding: hex
    timestamp:
      source: body:webhookTimestamp
      tolerance: 1m
```

### Zendesk

Docs: [Verifying webhooks](https://developer.zendesk.com/documentation/webhooks/verifying/)

`X-Zendesk-Webhook-Signature` is the base64 HMAC-SHA256 of the `X-Zendesk-Webhook-Signature-Timestamp` value immediately followed by the body.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: custom
  signature:
    algorithm: hmac-sha256
    keys:
      - hive://secret/zendesk-signing-secret
    headers:
      - X-Zendesk-Webhook-Signature
    encoding: base64
    payload: "{header:X-Zendesk-Webhook-Signature-Timestamp}{body}"
    timestamp:
      source: header:X-Zendesk-Webhook-Signature-Timestamp
      tolerance: 5m
```

Zendesk's page gives no timestamp tolerance. 5 minutes is a choice, the same as Slack's.

### Svix

Docs: [Verifying payloads manually](https://docs.svix.com/receiving/verifying-payloads/how-manual)

Svix signs like Standard Webhooks but with its own header names, so the `standard-webhooks` scheme (which expects fixed header names) does not apply. The signature is a space-separated list of `v1,<base64>`, the HMAC-SHA256 of `<id>.<timestamp>.<body>`, keyed with the bytes of the signing secret after its `whsec_` prefix, decoded from base64.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: custom
  signature:
    algorithm: hmac-sha256
    keys:
      - "base64:<signing secret without the whsec_ prefix>"
    headers:
      - svix-signature
    prefix: "v1,"
    encoding: base64
    format: list
    separator: " "
    payload: "{header:svix-id}.{header:svix-timestamp}.{body}"
    timestamp:
      source: header:svix-timestamp
      tolerance: 5m
```

Svix's page does not specify a tolerance, so 5 minutes is a choice. The key is written in the record because a `hive://secret/` reference cannot have a prefix removed.

## Platforms that map to the built-in settings

These platforms need no `custom` scheme or `challenge`.

### GitHub

Docs: [Creating webhooks](https://docs.github.com/en/webhooks/using-webhooks/creating-webhooks)

GitHub sends a `ping` event when a webhook is created and only needs a `2xx` reply, which any ingested event gets. Signatures use `X-Hub-Signature-256`.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: hmac-sha256
  signature_secret: hive://secret/github-webhook-secret
```

### Jira Cloud

Docs: [Jira webhooks](https://developer.atlassian.com/cloud/jira/platform/webhooks/)

Jira has no registration challenge. When a secret is set on the webhook, Jira signs in `X-Hub-Signature` as `method=signature`, such as `sha256=<signature>`.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: hmac-sha256
  signature_header: X-Hub-Signature
  signature_secret: hive://secret/jira-webhook-secret
```

Unconfirmed: Atlassian's page does not state whether the signature is hex or base64 encoded, only that it is the HMAC of the payload contents. `hmac-sha256` expects hex, the WebSub convention. If you set no secret on the Jira webhook, leave the scheme out and rely on the URL secret.

### GitLab

Docs: [GitLab webhooks](https://docs.gitlab.com/user/project/integrations/webhooks/)

Use a GitLab signing token with the `standard-webhooks` scheme. The legacy secret token header (`X-Gitlab-Token`) is not recommended by GitLab and the adapter does not read it.

```yaml
sensor_type: webhook
webhook:
  secret: <hook-secret>
  signature_scheme: standard-webhooks
  signature_secret: hive://secret/gitlab-signing-token
```

### Cloudflare notifications

Docs: [Configure webhooks](https://developers.cloudflare.com/notifications/get-started/configure-webhooks/)

Cloudflare has no registration challenge and no signature: it sends your secret in a `cf-webhook-auth` header. The adapter does not read that header, so put the hook secret in the URL Cloudflare is given (`https://<hook-domain>/<oid>/<hook-name>/<secret>`).

## Not supported

These need something the adapter does not do. They cannot be configured with `challenge` or `signature`.

| Platform | Why |
|----------|-----|
| [AWS SNS](https://docs.aws.amazon.com/sns/latest/dg/SendMessageToHttp.prepare.html) | Confirming a subscription means fetching the `SubscribeURL` named in the request, and its signature needs a certificate fetched from a URL in the request. The adapter never fetches a URL a request names. |
| [PayPal](https://developer.paypal.com/api/rest/webhooks/rest/) | The signing certificate is fetched from a URL in the request. |
| [Azure Event Grid and CloudEvents callback modes](https://learn.microsoft.com/en-us/azure/event-grid/end-point-validation-event-grid-events-schema) | They validate by calling a URL (`validationUrl`, `WebHook-Request-Callback`) sent in the request. Use the echo handshakes above. |
| [Google Cloud Pub/Sub push](https://docs.cloud.google.com/pubsub/docs/authenticate-push-subscriptions) | Authenticated with a signed JWT that is checked against Google's published keys. |
| [Microsoft Graph rich notifications](https://learn.microsoft.com/en-us/graph/change-notifications-with-resource-data) | The `validationTokens` are signed JWTs checked against Microsoft's published keys, and the content is encrypted with your own key. Plain Graph notifications are supported, see above. |
| [Plaid](https://plaid.com/docs/api/webhooks/webhook-verification/) | The signature is a JWT whose key is fetched from Plaid's API. |
| [Twilio](https://www.twilio.com/docs/usage/webhooks/webhooks-security) | The signature covers the full request URL and the sorted form parameters, not the body. |
| [Discord interactions](https://docs.discord.com/developers/interactions/overview) | Discord validates the endpoint by sending a `PING` and expecting `{"type": 1}` back, with `type` as a number. A `challenge` reply can only hold text values. |

Square, SendGrid and Adyen are not listed as presets either: their public documentation does not state all the details a signature check needs (the order and encoding of the signed values for Square, the key encoding for SendGrid, and body-field signing for Adyen).
