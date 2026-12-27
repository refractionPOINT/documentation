# Datadog

Output events, detections, audit, deployment, artifact and tailored records to [Datadog](https://www.datadoghq.com/) as logs. Each record is sent as JSON in its own HTTPS POST to the Datadog logs intake.

- `dest_host`: the URL of the Datadog logs intake.
- `auth_header_name`: the HTTP header that carries your Datadog API key, `DD-API-KEY`.
- `auth_header_value`: your Datadog API key.

Example:

```text
dest_host: https://http-intake.logs.datadoghq.com/api/v2/logs?ddsource=limacharlie&service=detections
auth_header_name: DD-API-KEY
auth_header_value: hive://secret/datadog-api-key
```

`dest_host` and `auth_header_value` can refer to a [secret](../../../7-administration/config-hive/secrets.md) as `hive://secret/<name>`. An output that has the key in the `dd-api-key` parameter of the URL keeps working.

- The host name of the intake depends on your Datadog site. See [Send logs](https://docs.datadoghq.com/api/latest/logs/send-logs/) in the Datadog documentation for the list.
- `ddsource` and `service` are optional. Datadog sets them on every log it receives through this URL.

The [common options](../stream-structures.md#common-options), such as `is_flat`, apply to this destination, except [`is_delete_on_failure`](../delivery.md#after-a-failure), which Datadog outputs do not accept.

Datadog outputs send one request per record, so they suit low-volume streams. LimaCharlie accepts a Datadog output on the `event` stream, but we don't recommend it: the output may not keep up with the volume. To send only chosen events, use a D&R [`output`](../../../8-reference/response-actions.md#output) action and an output on the `tailored` stream.

## Related articles

- [Output Delivery Guarantees](../delivery.md#webhook)
- [Webhook](webhook.md)
