# Strelka

## Strelka Extension Pricing

ext-strelka is billed at [[price:strelka]] per GB of data scanned: the size of each file it scans. On top of that, its usage incurs Artifact export of the processed artifacts as well as webhook data received in LimaCharlie, with the related costs. The [Pricing API](../../../7-administration/billing/pricing-api.md) returns the prices that apply to you (the standard list price is shown here), as the `strelka` product, and the rates of the artifact products.

[Strelka](https://github.com/target/strelka) is a real-time file scanning system used for threat hunting, threat detection, and incident response.

The Strelka extension receives files using Artifacts by specifying an `artifact_id` in the `run_on` request. The extension will then process the file and return the results to the caller as well as send the results to its related Sensor.

## Configuration

Example  rule that processes all Artifacts ingested with the type `zeek-extract`:

**Detect:**

```yaml
event: ingest
op: is
path: routing/log_type
target: artifact_event
value: zeek-extract
```

**Respond:**

```yaml
- action: extension request
  extension action: run_on
  extension name: ext-strelka
  extension request:
    artifact_id: '{{ .routing.log_id }}'
```

## Usage

The LimaCharlie [Zeek](zeek.md) extension does not create `zeek-extract` artifacts: it sends its logs as events to the `ext-zeek` sensor. To use the rule above, extract the files from the network capture yourself and upload them as artifacts of type `zeek-extract`. The rule below only runs Zeek on each ingested PCAP, next to Strelka.

**Detect:**

```yaml
op: exists
event: ingest
artifact type: pcap
path: /
target: artifact_event
```

**Respond:**

```yaml
- action: extension request
  extension action: run_on
  extension name: ext-zeek
  extension request:
    artifact_id: '{{ .routing.log_id }}'
    retention: 30
```
