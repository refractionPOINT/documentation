# Google BigQuery

## Overview

This Adapter allows you to ingest rows from a [Google BigQuery](https://cloud.google.com/bigquery) table. It runs a SQL query you provide, once or at a regular interval, and ingests each row of the result as a JSON event. Use it for logs that another system already writes to BigQuery.

You run this Adapter yourself, from the [Adapter binary](../deployment.md#adapter-binaries). You can keep its configuration on the host or [manage it from LimaCharlie](../cloud-managed.md). LimaCharlie can't host it for you, and it isn't available on AIX.

To send data from LimaCharlie to BigQuery instead, see the [BigQuery output](../../../5-integrations/outputs/destinations/bigquery.md).

## Requirements

A Google Cloud service account with these roles:

- **BigQuery Job User** (`roles/bigquery.jobUser`) on the project that runs the query.
- **BigQuery Data Viewer** (`roles/bigquery.dataViewer`) on the dataset.

Google bills your project for each query. Filter on the partitioning column of the table to limit how much each query reads.

## Configurations

Adapter Type: `bigquery`

- `client_options`: see [common adapter configuration](../usage.md).
- `project_id`: the Google Cloud project that runs the query and is billed for it.
- `bigquery_project`: the project that holds the dataset. It is often the same as `project_id`.
- `dataset_name`: the name of the dataset.
- `table_name`: the name of the table or view the query reads.
- `sql_query`: the query to run, in GoogleSQL. See [Writing the query](#writing-the-query).
- `query_interval`: how long to wait between two runs of the query, for example `30s`, `15m` or `1h`. Required, unless `is_one_time_load` is `true`. It must be longer than 0.
- `is_one_time_load`: optional, if `true`, run the query once and stop (default: `false`). Don't run such an Adapter as a service that restarts on its own, because each start ingests the rows again.
- `service_account_creds`: optional, the JSON key of the service account, or the path of the file that holds it. When it is not set, the Adapter uses the [default credentials](https://cloud.google.com/docs/authentication/application-default-credentials) of the host.

### Writing the query

This section describes the Adapter from v1.32.78. Update older versions first: they take the names of the columns from `table_name`, so they only work with `SELECT *` and simple column types.

**Select the columns you need.** Each event has the names and values of the query result, so you can choose columns, rename them with `AS`, or join tables. `bigquery_project`, `dataset_name` and `table_name` are required, but only `sql_query` decides what is read. Give every computed column a name.

**Column types.** `RECORD` columns become objects and repeated columns become lists. `DATE`, `TIME`, `DATETIME`, `NUMERIC`, `BIGNUMERIC` and `INTERVAL` values are sent as text, so that no precision is lost. A `RANGE` becomes an object with `start` and `end`.

**Select a time window.** The Adapter doesn't remember which rows it has already ingested: each run ingests everything the query returns. Filter on the time of the rows, with a window a little longer than `query_interval`, because the interval starts when the previous run ends. Rows in the overlap are ingested twice. With no overlap, some rows can be missed.

### Example

This configuration file ingests the last 65 minutes of a `logins` table every hour, with only the useful columns. The query turns the `TIMESTAMP` column into milliseconds, because `event_time_path` can't read a `TIMESTAMP` column:

```yaml
bigquery:
  project_id: "your-gcp-project"
  bigquery_project: "your-gcp-project"
  dataset_name: "security"
  table_name: "logins"
  sql_query: |
    SELECT
      UNIX_MILLIS(event_time) AS event_time_ms,
      action,
      user_email,
      source_ip
    FROM `your-gcp-project.security.logins`
    WHERE event_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 65 MINUTE)
  query_interval: "1h"
  service_account_creds: "/etc/limacharlie/bigquery-service-account.json"
  client_options:
    identity:
      oid: "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
      installation_key: "YOUR_LC_INSTALLATION_KEY_BIGQUERY"
    hostname: "bigquery-logins"
    platform: "json"
    sensor_seed_key: "bigquery-logins"
    mapping:
      event_type_path: "action"
      event_time_path: "event_time_ms"
```

Start the Adapter with it:

```bash
./lc_adapter bigquery bigquery-logins.yaml
```

For an [External Adapter](../cloud-managed.md) record, add `sensor_type: "bigquery"` at the top.

## Troubleshooting

The Adapter stops when a query fails, for example because of a syntax error, a missing permission or a temporary Google error. Run it in a way that starts it again, for example [with systemd](../as-a-service.md#linux-systemd), and check its log for a line that starts with `bigquery error`.

## API Doc

See the [official documentation](https://cloud.google.com/bigquery/docs).
