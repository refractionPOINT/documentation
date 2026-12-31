# Zeek

## Zeek Extension Pricing

While it is free to enable the Zeek extension, it is billed at [[price:zeek]] per GB of PCAP processed. Artifact storage and export of the input PCAP, and the ingestion of the resulting Zeek logs as events, apply separately. The [Pricing API](../../../7-administration/billing/pricing-api.md) returns the prices that apply to you (the standard list price is shown here), as the `zeek` product.

[Zeek](https://zeek.org/) is a comprehensive platform for network traffic analysis and intrusion detection.

Once enabled, this extension allows you to generate Zeek logs from packet capture (PCAP) files collected via Artifacts. The resulting Zeek log files are subsequently parsed and pushed into the `ext-zeek` Sensor timeline as JSON. You can create detection & response rules to automate based on Zeek log data.

LimaCharlie will automatically kick off Zeek based on the artifact ID provided in a rule action.

## Configuration

To enable the Zeek extension, navigate to the [Zeek extension page](https://app.limacharlie.io/add-ons/extension-detail/ext-zeek) in the marketplace. Select the Organization you wish to enable the extension for, and select Subscribe.

When enabled, you may configure the response of a D&R rule to run Zeek against an artifact event. Here is an example D&R rule:

**Detect:**

```yaml
artifact type: pcap
event: ingest
op: exists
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

## Results

```text
/opt/zeek/bin/zeek -C LogAscii::use_json=T --no-checksums --readfile /path/to/your.pcap
```

Upon running Zeek, several JSON log files are generated. The log files are parsed and pushed into the `ext-zeek` sensor timeline.

![Screenshot 2024-02-20 1.04.52 PM.png](../../../assets/images/Screenshot-2024-02-20-1.04.52-PM.png)

## Usage

### Via Automatic PCAP Collection

#### Note: This is only available on Linux sensors

Enable PCAP collection on your Linux sensors via a PCAP capture rule within the artifact collection extension.

For example, if you have an interface `ens4` and would like to gather PCAPs of network traffic on that interface on TCP port 80, you would craft the following rule.

![zeek 2](../../../assets/images/zeek-2.png)

Once ~30MB of traffic has been collected, a PCAP will be uploaded as an artifact in LimaCharlie. Subsequent PCAPs will continue to be uploaded as additional PCAPs as they hit the size threshold.

All PCAPs uploaded will trigger the [D&R rule below](#dr-rule).

### Via Manual PCAP Upload

If you have already generated a PCAP on a system or systems, you can manually ingest those as artifacts by running the following in your sensor console:

```text
artifact_get --file /path/to/your.pcap --type pcap
```

This will trigger the [D&R rule below](#dr-rule).

### D&R Rule

**Detect:**

```yaml
artifact type: pcap
event: ingest
op: exists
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
