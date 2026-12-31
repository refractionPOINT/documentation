# SQS

## Overview

This Adapter allows you to ingest events received from an AWS SQS instance.

It ingests the messages themselves. If the messages announce files in an S3 bucket, such as S3 event notifications, use the [SQS Files](sqs-files.md) Adapter to ingest the content of the files.

## Configurations

Adapter Type: `sqs`

- `client_options`: see [common adapter configuration](../usage.md).
- `access_key`: an Access Key from AWS used to access the queue.
- `secret_key`: the secret key associated with the `access_key` used to access the queue.
- `queue_url`: the queue URL for the SQS instance.
- `region`: the AWS region of the queue, for example `us-east-1`.

### Infrastructure as Code Deployment

```python
sensor_type: "sqs"
sqs:
  queue_url: "https://sqs.us-east-1.amazonaws.com/123456789012/your-security-logs-queue"
  access_key: "hive://secret/aws-access-key-id"
  secret_key: "hive://secret/aws-secret-access-key"
  region: "us-east-1"
  client_options:
    identity:
      oid: "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
      installation_key: "YOUR_LC_INSTALLATION_KEY_SQS"
    hostname: "aws-sqs-adapter"
    platform: "json"
    sensor_seed_key: "aws-sqs-sensor"
    mapping:
      event_type_path: "detail/eventName"
      event_time_path: "time"
    indexing: []
```

## API Doc

See the [official documentation](https://aws.amazon.com/sqs/).
