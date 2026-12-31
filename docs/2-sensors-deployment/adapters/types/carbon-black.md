# VMWare Carbon Black

## Overview

LimaCharlie can ingest Carbon Black events from a number of storage locations. Typically, an organization would export Carbon Black data via the API to a storage mechanism, such as an S3 bucket, which would then be ingested by LimaCharlie.

Carbon Black events are observable in Detection & Response rules via the `carbon_black` platform.

## Deployment Configurations

All adapters support the same `client_options`, which you should always specify if using the binary adapter or creating a webhook adapter. If you use any of the Adapter helpers in the web app, you will not need to specify these values.

- `client_options.identity.oid`: the LimaCharlie Organization ID (OID) this adapter is used with.
- `client_options.identity.installation_key`: the LimaCharlie Installation Key this adapter should use to identify with LimaCharlie.
- `client_options.platform`: the type of data ingested through this adapter, like `text`, `json`, `gcp`, `carbon_black`, etc.
- `client_options.sensor_seed_key`: an arbitrary name for this adapter which Sensor IDs (SID) are generated from, see below.

## Config File

VMWare Carbon Black data can be exported via the API to an S3 bucket, and then ingested with LimaCharlie.

!!! warning "The S3 adapter deletes files after reading them"
    Unless `single_load` is `true`, each object is deleted from the bucket once it is ingested, and the key needs the `s3:DeleteObject` permission. To collect continuously and still keep the exported data, use the [SQS Files Adapter](#keep-the-exported-files), or point this Adapter at a copy of it. See [S3](s3.md) for the options and required permissions.

The following command utilizes a CLI Adapter to ingest these events:

```bash
./lc_adapter s3 client_options.identity.installation_key=<INSTALLATION_KEY> \
client_options.identity.oid=<OID> \
client_options.platform=carbon_black \
client_options.sensor_seed_key=tests3 \
bucket_name=lc-cb-test \
access_key=YYYYYYYYYY \
secret_key=XXXXXXXX  \
"prefix=events/org_key=NKZAAAEM/"
```

Here's a breakdown of the above example:

- `lc_adapter`: simply the CLI Adapter.
- `s3`: the data will be collected from an AWS S3 bucket.
- `client_options.identity.installation_key=....`: the Installation Key value from LimaCharlie.
- `client_options.identity.oid=....`: the Organization ID from LimaCharlie the installation key above belongs to.
- `client_options.platform=carbon_black`: this indicates the data received will be Carbon Black events from their API.
- `client_options.sensor_seed_key=....`: this is the value that identifies this instance of the Adapter. Record it to re-use the Sensor IDs generated for the Carbon Black sensors from this Adapter later if you have to re-install the Adapter.
- `bucket_name:....`: the name of the S3 bucket holding the data.
- `access_key:....`: the AWS Access Key for the API key below.
- `secret_key:....`: the API key for AWS that has access to this bucket.
- `prefix=....`: the file/directory name prefix that holds the Carbon Black data within the bucket.

### Keep the exported files

The `sqs-files` Adapter reads the files that S3 announces on an SQS queue, and doesn't delete them from the bucket. See [AWS SQS Files](sqs-files.md) for how to set up the queue and the required permissions.

```yaml
sqs-files:
  client_options:
    identity:
      installation_key: <INSTALLATION_KEY>
      oid: <OID>
    platform: carbon_black
    sensor_seed_key: carbon-black
  region: <SQS_REGION>
  access_key: <AWS_ACCESS_KEY>
  secret_key: <AWS_SECRET_KEY>
  queue_url: <SQS_QUEUE_URL>
  bucket_path: Records/s3/bucket/name
  file_path: Records/s3/object/key
  is_decode_object_key: true
```
