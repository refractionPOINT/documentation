# Apache Kafka

Output events and detections to a Kafka target.

- `dest_host`: the IP or DNS and port to connect to, format `kafka.myorg.com:9092`. The port defaults to `9092`.
- `is_tls`: if `true` will output over TCP/TLS.
- `is_strict_tls`: if `true` will enforce validation of TLS certs.
- `username`: if specified along with `password`, use for Basic authentication.
- `password`: if specified along with `username`, use for Basic authentication.
- `routing_topic`: use the element with this name from the `routing` of the event as the Kafka topic name.
- `literal_topic`: use this specific value as a topic.

**Note on authentication:** if you specify `username` and `password`, the authentication mechanism assumed is SASL_SSL + SCRAM-SHA-512, which should be compatible with services like [AWS Manages Streaming Kafka](https://aws.amazon.com/msk/). If you require different paramaters around authentication please contact us at [support@limacharlie.io](mailto:support@limacharlie.io).

**Note on record size:** LimaCharlie sends records of up to 10 MB. Kafka servers often take less (1 MB by default): raise `message.max.bytes`, or `max.message.bytes` on the topic. A record over either limit is not sent. It shows in the organization's errors with its event type and ID, and the output keeps sending the others.

Example:

```text
dest_host: kafka.corp.com
is_tls: "true"
is_strict_tls: "true"
username: lc
password: letmein
literal_topic: telemetry
```
