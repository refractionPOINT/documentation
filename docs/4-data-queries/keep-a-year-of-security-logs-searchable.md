---
description: How to keep a year of security logs and endpoint telemetry searchable, comparing Amazon Athena on S3, Elastic, Microsoft Sentinel, Splunk Cloud and LimaCharlie on retention, search and the work each one needs.
---

# How to Keep a Year of Security Logs Searchable

There are two ways to keep a year of security logs searchable at low cost. You can store the logs as files in your own object storage and pay a query engine each time you search them, or you can use a service whose ingestion price already includes a year of searchable retention.

LimaCharlie is the second kind. Every organization keeps 12 months of endpoint telemetry, logs, detections and audit records, and all of it is searched the same way as data from today. There is no cold tier and nothing to restore. Prices are on the [pricing page](https://limacharlie.io/pricing).

## How do the options compare?

| Option | How a year is kept | Searching data from months ago | What you build and run |
| --- | --- | --- | --- |
| Amazon Athena on S3 | Log files in your own S3 bucket | SQL queries, [charged by the bytes each query scans](https://aws.amazon.com/athena/pricing/) | The pipeline that writes the logs, the table definitions, and [partitions to limit how much each query scans](https://docs.aws.amazon.com/athena/latest/ug/partitions.html). Athena itself is [serverless](https://docs.aws.amazon.com/athena/latest/ug/what-is.html). Detection and alerting are separate work. |
| Elastic | Older data moves through data tiers, ending in a frozen tier that [loads data from a snapshot repository](https://www.elastic.co/docs/manage-data/lifecycle/data-tiers) | Searchable, but searches on the frozen tier are typically slower than on the cold tier | The tiers, their sizing and the lifecycle policy. Searchable snapshots [require an Enterprise license](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/searchable-snapshots). |
| Microsoft Sentinel | The analytics tier keeps data for [90 days by default, extensible to two years](https://learn.microsoft.com/en-us/azure/sentinel/log-plans). The [data lake tier](https://learn.microsoft.com/en-us/azure/sentinel/datalake/sentinel-lake-overview) keeps it for up to 12 years. | Analytics tier queries have no charge per query. Data lake queries are [charged per GB of data scanned](https://learn.microsoft.com/en-us/azure/sentinel/billing). | The choice of tier and retention for each table. Detection rules run on analytics tier data. |
| Splunk Cloud Platform | Data stays in searchable storage for the retention period you set, then can move to a [Splunk-managed archive](https://help.splunk.com/en/data-management/splunk-cloud-platform-admin-manual/9.3.2411/manage-your-indexes-and-data-in-splunk-cloud-platform/store-expired-splunk-cloud-platform-data-in-a-splunk-managed-archive) | Archived data must be restored before you can search it. A restore can take up to 24 hours, and the amount you can restore at once is limited. | Retention per index, and restores when an investigation reaches archived data |
| LimaCharlie | 12 months for every organization, included in the price of ingestion | Searched the same way as recent data | Nothing extra |

The first option usually has the lowest storage price per GB, and the most work. The cost of that work, and of each search, is what to compare against a service that includes retention.

## What does LimaCharlie keep for a year?

Three kinds of records are kept for 12 months:

- **Events:** the telemetry from endpoints, and the logs that arrive through [Adapters](../2-sensors-deployment/adapters/index.md) from cloud, identity, SaaS and network sources.
- **Detections:** everything your detection and response rules reported.
- **Audit records:** configuration changes and user actions in LimaCharlie.

For endpoints, the per-endpoint price covers all the telemetry the endpoint produces and its year of retention, whatever the volume. Logs from other sources are priced per GB ingested, and that price also includes the year. [Estimating data ingestion](../7-administration/billing/data-estimation.md) gives typical volumes per source.

[Artifacts](../5-integrations/extensions/limacharlie/artifact.md), such as collected files and packet captures, are stored and billed separately.

## Is all of it searchable, or only stored?

All of it is searchable for the full 12 months. An analyst hunting or doing forensics can use any of these on data from last week or from eleven months ago:

- **Timeline:** browse the events of one endpoint or source around a point in time.
- **Search with LCQL:** query events, detections or audit records across an organization. See [LCQL examples](lcql-examples.md).
- **IOC search:** ask which sensors have seen a domain, IP address, file hash, user or other indicator, and when. See [Cross-tenant IOC search](ioc-search.md).
- **Replay:** run a detection rule against past events to find what it would have caught. See [Replay](../5-integrations/services/replay.md).

A search for PsExec use across the last 30 days:

```lcql
-720h | plat == windows | NEW_PROCESS | event/COMMAND_LINE contains "psexec"
```

The same search from the CLI, for a period earlier in the year. `--start` and `--end` are Unix timestamps in seconds and must fall inside the retention period:

```bash
limacharlie search run --oid YOUR_OID --start <unix-seconds> --end <unix-seconds> \
  --query 'plat == windows | NEW_PROCESS | event/COMMAND_LINE contains "psexec"'
```

A check for one domain across an organization's whole year:

```bash
limacharlie --oid YOUR_OID ioc search --type domain --value evil.example.com
```

A new rule run against a past period before you turn it on:

```bash
limacharlie replay run --name my-rule-name --start <unix-seconds> --end <unix-seconds>
```

## What are the limits on searching a year of data?

- A single search covers at most 1 year.
- A single query can run for roughly 8 to 9 minutes. Searches that return matching events come back a page at a time. Aggregations and searches that correlate several events scan the whole time range first, so split a long range into shorter ones.
- Every organization can run at least 10 queries at the same time.
- LCQL searches and Replay runs are billed by the number of events they evaluate. The API returns an estimated price before a query runs.

[Query limits and performance](query-limits-and-performance.md) has the details and ways to make queries cheaper.

## Can I keep data longer than a year?

Yes. [Extended data retention](../7-administration/extended-retention.md) keeps events, detections and audit records for 18, 24 or 36 months. The older data stays searchable in the Timeline, in LCQL search and in the detection and audit views, one year per search. IOC search still covers only the last 12 months. Extended retention is billed per GB for data past the first 12 months only.

## Can I also keep a copy in my own storage?

Yes. [Outputs](../5-integrations/outputs/index.md) send events, detections and audit records to destinations such as Amazon S3, Google Cloud Storage and BigQuery as they arrive. This suits a team that wants its own archive, or wants to query the data with Athena or BigQuery as well. Output to Google Cloud Storage, Pub/Sub or BigQuery in the same region as your LimaCharlie data center is not billed. See [Output billing](../5-integrations/outputs/billing.md).

## How do I work out the cost?

1. Count your endpoints. Their telemetry and retention are covered by the per-endpoint price.
2. Estimate the daily volume of other log sources with [Estimating data ingestion](../7-administration/billing/data-estimation.md).
3. Read the current prices on the [pricing page](https://limacharlie.io/pricing), or request an estimate from the [Pricing API](../7-administration/billing/pricing-api.md).

## See also

- [Extended data retention](../7-administration/extended-retention.md)
- [Query limits and performance](query-limits-and-performance.md)
- [Use LimaCharlie with an existing EDR](../2-sensors-deployment/adapters/bring-your-own-edr.md)
- [Data residency](../7-administration/data-residency.md)
