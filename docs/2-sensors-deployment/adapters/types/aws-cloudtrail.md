# AWS CloudTrail

[AWS CloudTrail](https://docs.aws.amazon.com/cloudtrail/) logs allow you to monitor AWS deployments. CloudTrail logs can provide granular visibility into AWS instances and can be used within D&R rules to identify AWS abuse.

This Adapter allows you to ingest AWS CloudTrail events via either an [S3 bucket](https://aws.amazon.com/s3/) or [SQS message queue](https://aws.amazon.com/sqs/).

CloudTrail events can be addressed in LimaCharlie as the `aws` platform.

## Adapter Deployment

All adapters support the same `client_options`, which you should always specify if using the binary adapter or creating a webhook adapter. If you use any of the Adapter helpers in the web app, you will not need to specify these values.

- `client_options.identity.oid`: the LimaCharlie Organization ID (OID) this adapter is used with.
- `client_options.identity.installation_key`: the LimaCharlie Installation Key this adapter should use to identify with LimaCharlie.
- `client_options.platform`: the type of data ingested through this adapter, like `text`, `json`, `gcp`, `carbon_black`, etc.
- `client_options.sensor_seed_key`: an arbitrary name for this adapter which Sensor IDs (SID) are generated from, see below.

### Adapter-specific Options

CloudTrail logs can be collected via a cloud-to-cloud Adapter, or via the CLI Adapter. Furthermore, within each option, there is a choice of collecting logs from an S3 bucket or an SQS message queue:

| Adapter | Use it when |
|---------|-------------|
| [S3](#collecting-aws-cloudtrail-logs-via-an-s3-bucket) | The bucket only serves LimaCharlie. The files are deleted once ingested |
| [SQS Files](#collecting-aws-cloudtrail-logs-announced-on-an-sqs-queue) | The bucket is also your archive. The Adapter reads the files S3 announces on a queue, and leaves them in the bucket |
| [SQS](#collecting-aws-cloudtrail-logs-via-an-sqs-queue) | The CloudTrail records themselves are in the messages of the queue |

## Cloud-to-Cloud Adapter

Within the LimaCharlie web application, you can create an AWS CloudTrail Cloud Connector using the `+ Add Sensor` option.

![image.png](../../../assets/images/image(160).png)

After providing an Installation Key, you will be guided through connecting either an S3 bucket or SQS queue to ingest AWS CloudTrail events.

### Collecting AWS CloudTrail Logs via an S3 Bucket

If collecting CloudTrail logs via an S3 bucket, you will need the following parameters:

- `bucket_name` - The name of the S3 bucket holding the data)
- `secret_key` - The API key for AWS that has access to the respective bucket.
- `access_key` - The AWS access key for the API key

!!! warning "The S3 adapter deletes files after reading them"
    Unless `single_load` is `true`, each object is deleted from the bucket once it is ingested, and the key needs the `s3:DeleteObject` permission. To collect continuously and still keep your logs, use the [SQS Files](#collecting-aws-cloudtrail-logs-announced-on-an-sqs-queue) Adapter, or point this Adapter at a copy of the data. See [S3](s3.md) for the options and required permissions.

The following sample configuration can be used to create an S3 CLI Adapter for AWS CloudTrail events:

```yaml
s3:
  client_options:
    hostname: aws-cloudtrail-logs
    identity:
      installation_key: <INSTALLATION_KEY>
      oid: <OID>
    platform: aws
    sensor_seed_key: super-special-seed-key
  bucket_name: <S3_BUCKET_NAME>
  secret_key: <S3_SECRET_KEY>
  access_key: <S3_ACCESS_KEY>
```

### Collecting AWS CloudTrail Logs Announced on an SQS Queue

CloudTrail writes its log files to an S3 bucket, and S3 can send a message to an SQS queue for each new file. The `sqs-files` Adapter reads these messages, ingests the files and leaves them in the bucket. See [AWS SQS Files](sqs-files.md) for how to set up the queue, the required permissions and all the options.

The following sample configuration can be used to create an SQS Files CLI Adapter for AWS CloudTrail events:

```yaml
sqs-files:
  client_options:
    hostname: aws-cloudtrail-logs
    identity:
      installation_key: <INSTALLATION_KEY>
      oid: <OID>
    platform: aws
    sensor_seed_key: super-special-seed-key
  region: <SQS_REGION>
  secret_key: <AWS_SECRET_KEY>
  access_key: <AWS_ACCESS_KEY>
  queue_url: <SQS_QUEUE_URL>
  bucket_path: Records/s3/bucket/name
  file_path: Records/s3/object/key
  is_decode_object_key: true
```

### Collecting AWS CloudTrail Logs via an SQS Queue

This option ingests the messages themselves, so each message must contain CloudTrail records. If the queue receives S3 event notifications, use the [SQS Files](#collecting-aws-cloudtrail-logs-announced-on-an-sqs-queue) Adapter instead.

If collecting CloudTrail logs via an SQS queue, you will need the following parameters:

- `secret_key` - The API key for AWS that has access to the respective bucket.
- `access_key` - The AWS access key for the API key
- `region` - The AWS region where the SQS instance lives
- `queue_url` - The URL to the SQS instance

The following sample configuration can be used to create an SQS CLI Adapter for AWS CloudTrail events:

```yaml
sqs:
  client_options:
    hostname: aws-cloudtrail-logs
    identity:
      installation_key: <INSTALLATION_KEY>
      oid: <OID>
    platform: aws
    sensor_seed_key: super-special-seed-key
  region: <SQS_REGION>
  secret_key: <SQS_SECRET_KEY>
  access_key: <SQS_ACCESS_KEY>
  queue_url: <SQS_QUEUE_URL>
```
