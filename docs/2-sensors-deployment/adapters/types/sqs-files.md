# AWS SQS Files

## Overview

This Adapter allows you to ingest files stored in AWS S3 that are announced on an AWS SQS queue. S3, or the product that writes the files, sends a message to the queue for each new file. The Adapter reads the message, downloads the file from S3 and ingests its content.

It is one of three ways to ingest data from AWS:

| Adapter | Reads | Afterwards |
|---------|-------|------------|
| `sqs-files` | The files announced by the messages in a queue | Deletes the message. The files stay in the bucket |
| [`s3`](s3.md) | All the files in a bucket | Deletes the files, unless `single_load` is `true` |
| [`sqs`](sqs.md) | The messages themselves | Deletes the message |

Use `sqs-files` when the bucket is also your archive, when several tools read the same bucket, or when you can't get permission to delete files. Common cases are AWS CloudTrail logs, Carbon Black exports and [CrowdStrike Falcon Data Replicator](../bring-your-own-edr.md#crowdstrike-raw-telemetry).

Each queue can serve one consumer only. If another tool reads the same queue, each of them gets part of the files.

## Set up AWS

Skip this section if the vendor gives you a queue, as CrowdStrike does.

1. Create a standard SQS queue, and a second one to use as its [dead-letter queue](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html). The Adapter leaves messages it can't use in the queue, and the dead-letter queue takes them out of the way.
2. Allow S3 to send to the queue, and add an [event notification](https://docs.aws.amazon.com/AmazonS3/latest/userguide/ways-to-add-notification-config-to-bucket.html) to the bucket for `s3:ObjectCreated:*` with the queue as its destination. Use a prefix filter if the bucket also holds files you don't want to ingest.
3. Create an access key for the Adapter with the permissions below.

```json
{
    "Version": "2012-10-17",
    "Statement": [
      {
        "Effect": "Allow",
        "Action": [
          "sqs:ReceiveMessage",
          "sqs:DeleteMessage",
          "sqs:ChangeMessageVisibility"
        ],
        "Resource": "arn:aws:sqs:us-east-1:123456789012:your-bucket-notifications"
      },
      {
        "Effect": "Allow",
        "Action": [
          "s3:GetObject",
          "s3:GetObjectVersion"
        ],
        "Resource": "arn:aws:s3:::your-bucket-name/*"
      },
      {
        "Effect": "Allow",
        "Action": "s3:ListBucket",
        "Resource": "arn:aws:s3:::your-bucket-name"
      }
    ]
  }
```

- `sqs:ChangeMessageVisibility` is optional. Without it, files that take long to process are more likely to be ingested twice.
- `s3:GetObjectVersion` is only needed when the bucket has versioning turned on.
- `s3:ListBucket` lets S3 tell the Adapter that a file no longer exists. Without it, S3 answers that access is denied, and the Adapter stops.
- If the files are encrypted with your own KMS key, also allow `kms:Decrypt` on that key.

## Configurations

Adapter Type: `sqs-files`

- `client_options`: see [common adapter configuration](../usage.md).
- `access_key`: an Access Key from AWS used to access the queue and the bucket.
- `secret_key`: the secret key associated with the `access_key`.
- `queue_url`: the queue URL for the SQS instance.
- `region`: the AWS region of the queue, for example `us-east-1`. The region of the bucket is detected automatically.
- `bucket_path`: optional, the path of the bucket name in the message (default: `bucket`).
- `file_path`: optional, the path of the file name in the message (default: `files/path`).
- `is_decode_object_key`: optional, if `true`, URL-decode the file names found in the messages (default: `false`). S3 encodes the file names in its event notifications, so set it to `true` for them.
- `bucket`: optional, the name of the bucket, for messages that don't include it. When set, `bucket_path` is not used.
- `parallel_fetch`: optional, how many files to download at the same time (default: 1).

### Where the file name is in the message

`bucket_path` and `file_path` depend on who writes to the queue:

| Messages come from | `bucket_path` | `file_path` | `is_decode_object_key` |
|--------------------|---------------|-------------|------------------------|
| S3 event notifications | `Records/s3/bucket/name` | `Records/s3/object/key` | `true` |
| S3 event notifications through SNS | `Message/Records/s3/bucket/name` | `Message/Records/s3/object/key` | `true` |
| S3 events through Amazon EventBridge | `detail/bucket/name` | `detail/object/key` | `false` |
| CrowdStrike Falcon Data Replicator | leave empty | leave empty | leave empty |

A message can announce several files. They must all be in the same bucket.

### Infrastructure as Code Deployment

This example ingests AWS CloudTrail logs from a bucket that sends S3 event notifications to a queue:

```yaml
sensor_type: "sqs-files"
sqs-files:
  access_key: "hive://secret/aws-access-key-id"
  secret_key: "hive://secret/aws-secret-access-key"
  queue_url: "https://sqs.us-east-1.amazonaws.com/123456789012/your-bucket-notifications"
  region: "us-east-1"
  bucket_path: "Records/s3/bucket/name"
  file_path: "Records/s3/object/key"
  is_decode_object_key: true
  parallel_fetch: 5
  client_options:
    identity:
      oid: "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
      installation_key: "YOUR_LC_INSTALLATION_KEY_SQS_FILES"
    hostname: "aws-cloudtrail"
    platform: "aws"
    sensor_seed_key: "aws-cloudtrail-sqs-files"
```

Set `platform` to the type of data in the files, for example `aws` for CloudTrail, `carbon_black`, `crowdstrike`, `json` or `text`.

You can also create this Adapter in the web app, from the Sensors page with **Add Sensor**.

## Supported files

- Text files with one event per line.
- JSON files with one event per line, or with a single list of events. CloudTrail log files work too: with the `aws` platform, each record becomes an event.
- The same files compressed with gzip, if their name ends in `.gz`.
- Parquet files (`.parquet` and `.parquet.gz`). Each row becomes a JSON event. An Adapter you run on AIX can't read them.

## Delivery

The Adapter deletes a message from the queue only once the content of all its files has been delivered to LimaCharlie. If it is interrupted before that, the message comes back and its files are ingested again. So an event can be ingested twice.

| Situation | What happens |
|-----------|--------------|
| The file no longer exists | The Adapter logs a warning and moves on |
| The file can't be decoded | The Adapter logs a warning with the bucket and the file name, and skips the file |
| The message has no bucket or file name at the configured paths | The Adapter logs a warning and leaves the message in the queue |
| Access to the queue or the bucket is denied | The Adapter reports the error and stops. The message stays in the queue |

When you turn on event notifications, S3 sends a test message (`s3:TestEvent`) that announces no file. The Adapter leaves it in the queue as well, and it moves to the dead-letter queue.

If nothing is ingested and messages pile up in the dead-letter queue, compare one of them with `bucket_path` and `file_path`.

## API Doc

See the official documentation for [SQS](https://aws.amazon.com/sqs/) and [S3 event notifications](https://docs.aws.amazon.com/AmazonS3/latest/userguide/EventNotifications.html).
