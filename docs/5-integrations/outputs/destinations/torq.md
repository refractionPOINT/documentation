# Torq

Output detections, audit, deployment, artifact and tailored records to a [Torq](https://torq.io/) workflow. Each record is sent as JSON in its own HTTPS POST to a Torq webhook, and starts the workflow behind it. This destination does not support the event stream.

- `dest_host`: the URL of your webhook integration in Torq.
- `auth_header_name` and `auth_header_value`: (optional) the name and value of an HTTP header to add to each request, if your Torq webhook checks one.

Example:

```text
dest_host: https://hooks.torq.io/v1/webhooks/your-webhook-id
auth_header_name: x-my-auth
auth_header_value: hive://secret/torq-webhook-auth
```

`dest_host` and `auth_header_value` can refer to a [secret](../../../7-administration/config-hive/secrets.md) as `hive://secret/<name>`.

Torq outputs do not accept the `is_flat` and `is_prefix_data` options. The other [common options](../stream-structures.md#common-options) apply. To choose the fields Torq receives, use a [`custom_transform`](../../../4-data-queries/template-transforms.md).

To start a workflow from chosen events, use a D&R [`output`](../../../8-reference/response-actions.md#output) action and an output on the `tailored` stream.

## Related articles

- [Output Delivery Guarantees](../delivery.md#webhook)
- [Webhook](webhook.md)
- [Tines](tines.md)
