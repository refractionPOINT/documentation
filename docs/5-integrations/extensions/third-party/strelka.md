# Strelka

## Strelka Extension Pricing

ext-strelka is billed at [[price:strelka]] per GB of data scanned: the size of each file it scans. On top of that, its usage incurs Artifact export of the processed artifacts as well as webhook data received in LimaCharlie, with the related costs. The [Pricing API](../../../7-administration/billing/pricing-api.md) returns the prices that apply to you (the standard list price is shown here), as the `strelka` product, and the rates of the artifact products.

[Strelka](https://github.com/target/strelka) is a real-time file scanning system used for threat hunting, threat detection, and incident response. It identifies a file's type, extracts the files inside it (archives, documents, installers), and reports what it finds in each one: hashes, metadata, macros, executable headers and more.

The Strelka extension scans one [artifact](../limacharlie/artifact.md) at a time. You give it an `artifact_id` in a `run_on` request. It returns the results to the caller and also sends them as events to the `ext-strelka` sensor.

## Scan Documents and Scripts as They Appear

This example collects each new Office document, script or shortcut written on a Windows endpoint, then scans it with Strelka. It needs the [Artifact](../limacharlie/artifact.md) extension and two D&R rules.

The first rule collects the file as an artifact of type `strelka`. That type is a name of your choice: it tells the second rule which artifacts to scan.

**Detect:**

```yaml
event: NEW_DOCUMENT
op: and
rules:
  - op: is windows
  - op: exists
    path: event/HASH
  - op: matches
    path: event/FILE_PATH
    re: \.(doc|docm|xlsm|pptm|rtf|hta|js|vbs|lnk)$
    case sensitive: false
```

**Respond:**

```yaml
- action: task
  command: artifact_get --file "{{ .event.FILE_PATH }}" --type strelka --days-retention 7
  suppression:
    max_count: 1
    period: 24h
    is_global: true
    keys:
      - strelka
      - '{{ .event.HASH }}'
```

The suppression collects a given file once a day at most, on however many endpoints it appears. Every file collected is billed as an artifact and as a scan, so start with a few extensions, or limit the rule to some endpoints with a [sensor tag](../../../2-sensors-deployment/sensor-tags.md).

The second rule sends each of those artifacts to Strelka when it arrives:

**Detect:**

```yaml
target: artifact_event
event: ingest
artifact type: strelka
op: exists
path: /
```

**Respond:**

```yaml
- action: extension request
  extension name: ext-strelka
  extension action: run_on
  extension request:
    artifact_id: '{{ .routing.log_id }}'
```

To try it, collect a file by hand from the sensor's console: `artifact_get --file "C:\Users\Public\test.docm" --type strelka`. A `scan` event appears on the `ext-strelka` sensor.

## Scan New Executables

If you use [BinLib](../limacharlie/binlib.md), it already collects the executables it sees for the first time, as artifacts of type `ext-binlib-bin`. To scan them, use the second rule above with `artifact type: ext-binlib-bin`. You don't need the first rule.

## Results

Strelka sends one `scan` event for the file, and one more for each file it extracted from it:

| Field | Description |
|---|---|
| `artifact_id` | The artifact that was scanned |
| `bytes_scanned` | Size of the artifact |
| `strelka_output/file` | What the file is: `name`, `size`, `flavors` (its detected types), `scanners` (the scanners that ran), and `depth` (`0` for the artifact itself, `1` or more for a file extracted from it) |
| `strelka_output/scan` | The result of each scanner, under its name: `hash`, `exiftool`, `pe`, `vba` and so on |

In the reply to a `run_on` request, the results of the extracted files are in `strelka_additional_outputs`.

This rule reports an executable found inside another file:

**Detect:**

```yaml
event: scan
op: and
rules:
  - op: is tagged
    tag: ext:ext-strelka
  - op: is greater than
    path: event/strelka_output/file/depth
    value: 0
  - op: is
    path: event/strelka_output/file/flavors/yara/?
    value: mz_file
```

**Respond:**

```yaml
- action: report
  name: strelka-embedded-executable
```

## Manual Scan

=== "REST API"

    ```bash
    curl -s -X POST \
      "https://api.limacharlie.io/v1/extension/request/ext-strelka" \
      -H "Authorization: Bearer $LC_JWT" \
      -d oid="YOUR_OID" \
      -d action="run_on" \
      -d data='{"artifact_id": "ARTIFACT_ID"}'
    ```

=== "CLI"

    ```bash
    limacharlie extension request --name ext-strelka --action run_on \
      --data '{"artifact_id": "ARTIFACT_ID"}'
    ```
