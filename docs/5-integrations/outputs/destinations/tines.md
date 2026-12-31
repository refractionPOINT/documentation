# Tines

Output detections, audit, deployment, artifact and tailored records to [Tines](https://tines.io/). This destination does not support the event stream.

- `dest_host`: the Tines-provided `Webhook URL`
- `auth_header_name` and `auth_header_value`: (optional) the name and value of an HTTP header to add to each request, if your Tines webhook checks one. The value can refer to a [secret](../../../7-administration/config-hive/secrets.md) as `hive://secret/<name>`.

Example:

```text
dest_host: https://something.tines.com/webhook/de2314c5f6246d17e82bf7b5742c9eaf/2d2dbcd2ab3845e9592d33c0526bc123
```

Detections and other records sent to Tines via an output can be used to subsequently create cases, or take other actions within Tines.

![image.png](../../../assets/images/image(251).png)

## What's Next

- [Webhook](webhook.md)
