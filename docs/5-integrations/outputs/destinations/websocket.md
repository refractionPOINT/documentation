# WebSocket

Output events, detections, audit, deployment, artifact, tailored and billing records to a WebSocket server you run. LimaCharlie opens the connection to your server and sends each record as one text message that holds a JSON object. Use it to feed a service that processes records as they arrive.

- `dest_host`: the IP or DNS name of the server, and optionally the port, format `stream.corp.com:8443`. The port defaults to 443. Don't include a scheme or a path.
- `is_no_header`: (optional) if set to "true", do not send the [header message](#header-message) at the start of each connection.

Example:

```text
dest_host: stream.corp.com:8443
```

## What your server needs

- **TLS.** The connection is always `wss://`. The server needs a certificate from a public certificate authority that matches the name in `dest_host`. A self-signed certificate is refused.
- **The root path.** LimaCharlie connects to `/`.
- **A way to restrict access.** This output has no option for a password, a token or a signature. Restrict who can reach the server at the network level, and don't treat the header message as proof of who is connecting.
- **No replies.** Your server should only read. LimaCharlie does not use messages your server sends, and one sent right after a connection opens can be taken as an error.

## Header message

Unless `is_no_header` is "true", the first message on each connection says which output it belongs to:

```json
{"stream_id": "my-websocket-output", "oid": "8cbe27f4-aaaa-aaaa-aaaa-138cd51389cd"}
```

- `stream_id`: the name of the output.
- `oid`: the Organization ID.

All the messages after it are records. See [Output Stream Structures](../stream-structures.md) for their format.

The [common options](../stream-structures.md#common-options) apply to the records, not to the header message.

## Delivery

There is no acknowledgement: a record counts as delivered once LimaCharlie has written it to the connection. When the connection breaks, LimaCharlie connects again and sends a new header message. If your server stays unreachable, the output is disabled for a while and records are dropped. See [Output Delivery Guarantees](../delivery.md).

## Related articles

- [Webhook (Bulk)](webhook-bulk.md)
- [Syslog](syslog.md)
