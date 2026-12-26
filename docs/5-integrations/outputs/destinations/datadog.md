# Datadog

Output events, detections, audit, deployment, artifact and tailored records to [Datadog](https://www.datadoghq.com/) as logs. Each record is sent as JSON in its own HTTPS POST to the Datadog logs intake.

- `dest_host`: the URL of the Datadog logs intake, with your Datadog API key in the `dd-api-key` query parameter.

Example:

```text
dest_host: https://http-intake.logs.datadoghq.com/api/v2/logs?dd-api-key=YOUR_DATADOG_API_KEY&ddsource=limacharlie&service=detections
```

This output has no option for an authentication header, so the API key has to be in the URL. To keep the key out of the output's configuration, store the whole URL as a [secret](../../../7-administration/config-hive/secrets.md) and set `dest_host` to `hive://secret/<name>`.

- The host name of the intake depends on your Datadog site. See [Send logs](https://docs.datadoghq.com/api/latest/logs/send-logs/) in the Datadog documentation for the list.
- `ddsource` and `service` are optional. Datadog sets them on every log it receives through this URL.

The [common options](../stream-structures.md#common-options), such as `is_flat`, apply to this destination.

Datadog outputs send one request per record, so they suit low-volume streams. LimaCharlie accepts a Datadog output on the `event` stream, but we don't recommend it: the output may not keep up with the volume. To send only chosen events, use a D&R [`output`](../../../8-reference/response-actions.md#output) action and an output on the `tailored` stream.

## Related articles

- [Output Delivery Guarantees](../delivery.md#webhook)
- [Webhook](webhook.md)
