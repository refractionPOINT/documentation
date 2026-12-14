# Syslog

Syslog is both a protocol and common logging format that consolidate events to a central location for storage. On \*nix systems, Syslog often outputs to predefined locations, such as `/var/log`. The LimaCharlie Adapter can be configured as a Syslog endpoint to collect events either via TCP or UDP.

Syslog data can also be ingested via other data platforms, such as an S3 bucket.

Syslog events are observed in LimaCharlie as the `text` platform.

A more detailed guide to syslog collection can be found in the [Log Collection Guide](../../log-collection-guide.md).

## Adapter Deployment

Given its ubiquity, Syslog can be ingested via a myriad of methods in both text/log and streaming formats. For non-streaming methods, please refer to the corresponding Adapter type (such as [S3](s3.md), [GCP](google-cloud-pubsub.md), etc.)

### Syslog-specific Configurations

All Adapters share the [common client configuration options](../usage.md). A syslog Adapter has a few unique configuration options not found with other Adapter types. These include:

- `port`: port to listen for syslog from.
- `iface`: the interface name to listen for new connections/packets from, defaults to all.
- `is_udp`: if `true`, listen over UDP instead of TCP. Cannot be combined with SSL/TLS.
- `ssl_cert`: path to a file with the SSL cert to use to receive logs over TCP.
- `ssl_key`: path to a file with the SSL key to use to receive logs over TCP.
- `mutual_tls_cert`: path to a CA certificate file for mutual TLS client authentication.
- `write_timeout_sec`: number of seconds before a write to LimaCharlie times out (default: 600).
- `max_message_size`: largest TCP or TLS syslog message accepted, in bytes (default: 1048576, 1 MiB). See [Message framing over TCP and TLS](#message-framing-over-tcp-and-tls).
- `allowed_sources`: list of IP addresses or CIDR ranges. When set, only these senders are accepted. See [Filtering before data is sent](#filtering-before-data-is-sent).
- `denied_sources`: list of IP addresses or CIDR ranges whose data is always dropped, even if they are also in `allowed_sources`.
- `drop_patterns`: list of regular expressions matched against each raw syslog line. A line matching any of them is dropped.

### Message framing over TCP and TLS

Over TCP and TLS, the Adapter accepts both framings defined in [RFC 6587](https://www.rfc-editor.org/rfc/rfc6587), and works out which one each message uses:

- **Newline-delimited**: each message ends with a line break. Most syslog daemons send this by default over plain TCP.
- **Octet counting**: each message is sent as its length in bytes, a space and the message (`123 <189>date=...`), with no line break between messages. [RFC 5425](https://www.rfc-editor.org/rfc/rfc5425) requires this framing for syslog over TLS. Network devices commonly use it in their reliable or TLS syslog modes, such as FortiGate with `set mode reliable`.

A message is read as octet-counted when it starts with a length, a space and `<`, the start of a syslog priority such as `<189>`. Anything else is read as a line, so plain text lines that start with a number are not affected. When a connection uses octet counting, the Adapter logs it once at debug level:

```text
DBG <date>: connection from 192.0.2.10:24812 uses octet-counted framing (RFC 6587)
```

A message larger than `max_message_size` is discarded, and the Adapter logs a warning naming the sender, for example:

```text
WRN <date>: connection from 192.0.2.10:24812: discarded a message of 2097152 bytes (max_message_size is 1048576 bytes)
```

Each connection logs at most one such warning a minute, with a count of the other messages discarded in between. A sender whose stream never contains a line break, and that the Adapter does not recognize as octet-counted, keeps getting a `still discarding` warning for each `max_message_size` of data. Check that sender's framing setting. A length larger than 64 times `max_message_size` is not treated as octet counting, so such a line is read as text.

Empty lines, including a line break between octet-counted messages, are ignored.

Octet-counted framing and `max_message_size` require Adapter version 1.32.71 or later. Older versions only split messages on line breaks, so they ship nothing from a sender that uses octet counting, and log no error.

UDP is not affected: each datagram is one message.

### Filtering before data is sent

Adapter data is billed on what LimaCharlie receives, so the way to stop paying for a noisy or redundant source is to drop it before the Adapter sends it. The three filtering options do that on the Adapter host. Options under `client_options.mapping`, such as `drop_fields`, run in LimaCharlie after the data is received, so they don't reduce ingestion.

Filtering at the source device (which facilities and severities it forwards) is still the cheapest option. Use the Adapter's filters when you can't change the device, or when one collector receives from many devices.

**By sender.** `allowed_sources` and `denied_sources` take IP addresses (`10.1.2.3`, `2001:db8::5`) and CIDR ranges (`10.20.0.0/16`). Host names and IPv6 zones (`fe80::1%eth0`) are not accepted. An empty list is the same as leaving the option out. A sender is dropped when `allowed_sources` is set and it is not in it, or when it is in `denied_sources`; `denied_sources` always wins. Over TCP and TLS, the Adapter closes a dropped sender's connection as soon as it connects, before the TLS handshake. Over UDP, its packets are discarded on receipt.

These options decide what is worth ingesting; they are not access control. A UDP sender's address can be forged, so use a firewall, or TLS with `mutual_tls_cert`, when only trusted senders may reach the Adapter.

The sender is the address the Adapter sees. If devices reach the Adapter through a relay (another syslog server or a load balancer), the Adapter only sees the relay's address. Use `drop_patterns` on the host name in the syslog header instead.

**By content.** `drop_patterns` are regular expressions in [Go RE2 syntax](https://github.com/google/re2/wiki/Syntax), matched against each raw line as received, header included, before any parsing. The line's trailing line break (LF or CRLF) is removed before matching, so `$` anchors to the end of the message over both TCP and UDP. A line matching any pattern is dropped. Anchor patterns to the part of the line you mean: a bare host name also matches lines that only mention it in the message.

```yaml
syslog:
  port: 1514
  is_udp: true
  client_options:
    # ...
  # Only accept the firewall subnet, except the lab firewall.
  allowed_sources:
    - 10.10.0.0/24
  denied_sources:
    - 10.10.0.99
  # Drop lines from the printers and from cron, matched on the syslog header.
  drop_patterns:
    - '^<\d+>\w{3} [ \d]\d \d\d:\d\d:\d\d printer\d*\.example\.com '
    - '\bCRON\[\d+\]:'
```

From the command line, give each entry an index: `denied_sources[0]=10.10.0.99 "drop_patterns[0]=\bCRON\[\d+\]:"`.

The Adapter refuses to start if an entry is not a valid IP address, CIDR range or regular expression, and names the entry in the error. While filters are set, it logs what it dropped every 5 minutes and when it stops, with the top senders:

```text
WRN <date>: syslog filter dropped 2 connections, 4810 datagrams and 120 lines in the last 5m0s (top senders: 10.10.0.99=4810, 10.10.0.7=122)
```

These options require Adapter version 1.32.70 or later.

### Collecting Syslog via Docker

The following example walks through configuring a Docker container as a syslog Adapter.

```bash
docker run --rm -it -p 1514:1514 refractionpoint/lc-adapter:latest syslog port=1514 \
  client_options.identity.installation_key=e9a3bcdf-efa2-47ae-b6df-579a02f3a54d \
  client_options.identity.oid=8cbe27f4-bfa1-4afb-ba19-138cd51389cd \
  client_options.platform=text "client_options.mapping.parsing_grok=%{DATESTAMP:date} %{HOSTNAME:host} %{WORD:exe}\[%{INT:pid}\]: %{GREEDYDATA:msg}" \
  client_options.sensor_seed_key=testclient1 \
  client_options.mapping.rename_only=true \
  "client_options.mapping.mapping[0].src_field=host" \
  "client_options.mapping.mapping[0].dst_field=syslog_hostname"
```

Here's a breakdown of the above example:

- `docker run --rm`: run a container and don't keep the contents around when it's stopped.
- `-it`: make the container interactive so you can ctrl-c to stop it.
- `-p 1514:1514`: allow the container to listen on port `1514` on the local host and use the same port within the container.
- `refractionpoint/lc-adapter:latest`: this is the name of the public container provided by LimaCharlie.
- `syslog`: the method the Adapter should use to collect data locally. The `syslog` value will operate as a syslog endpoint on the TCP port specified.
- `port=1514`: the TCP port the Adapter should listen on. By default this is a normal TCP connection (not SSL), although SSL options exist.
- `client_options.identity.installation_key=....`: the Installation Key from LimaCharlie.
- `client_options.identity.`OID`=....`: the Organization ID from LimaCharlie the installation key above belongs to.
- `client_options.platform=text`: this indicates the type of data that will be received from this adapter. In this case it's syslog, so `text` lines.
- `client_options.mapping.parsing_grok=....`: this is the grok expression describing how to interpret the text lines and how to convert them to JSON.
- `client_options.sensor_seed_key=....`: this is the value that identifies this instance of the Adapter. Record it to re-use the Sensor generated for this Adapter later if you have to re-install the Adapter.
- `client_options.mapping.rename_only=true`: only rename the field in mapping below, so keep the other original fields.
- `client_options.mapping.mapping[0].src_field=....`: the source field of the first mapping record.
- `client_options.mapping.mapping[0].dst_field=....`: the destination field of the first mapping record.

To test it, assuming we're on the same Debian box as the container, pipe the syslog to the container:

```text
journalctl -f -q | netcat 127.0.0.1 1514
```

### Collecting Syslog via Binary Adapter

The LimaCharlie binary Adapter can be deployed as a syslog listener. This option allows you to configure multiple syslog outputs to a single listener, and ingest multiple types of events with a single Adapter.

#### Step 1: Create an installation key

We recommend utilizing a unique installation key for this deployment, specifically with a `syslog` Tag. This allows for a level of delineation within  rules and outputs via Tags.

#### Step 2: Create an Adapter config file

Syslog events are typically ingested as `text`, however often have specific structures to them. Utilizing a config file allows for easy management of a regex string to extract relevant fields from syslog output.

The following example config file can be a starting point. However, you might need to modify the regex to match your specific message.

```yaml
syslog:
  port: 1514
  iface: "0.0.0.0"
  client_options:
    identity:
      oid: "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
      installation_key: "YOUR_LC_INSTALLATION_KEY_SYSLOG"
    hostname: "syslog-adapter"
    platform: "text"
    sensor_seed_key: "syslog-collector"
    mapping:
      parsing_grok:
        message: "^<%{INT:pri}>%{SYSLOGTIMESTAMP:timestamp}\\s+%{HOSTNAME:hostname}\\s+%{WORD:tag}(?:\\[%{INT:pid}\\])?:\\s+%{GREEDYDATA:message}"
      sensor_hostname_path: "hostname"
      event_type_path: "tag"
      event_time_path: "timestamp"
      event_time_timezone: "America/New_York"  # Required if logs use local time (SYSLOGTIMESTAMP has no timezone)
  # Optional syslog-specific configuration
  is_udp: false                               # TCP (default) vs UDP
  write_timeout_sec: 30                       # Write timeout
  ssl_cert: "/certs/syslog_server.pem"       # Optional SSL cert
  ssl_key: "/certs/syslog_server.key"        # Optional SSL key
  mutual_tls_cert: "/certs/client_ca.pem"    # Optional mTLS
```

#### Step 3: Configure syslog output to send messages to a local listener

This step will depend on the type of syslog daemon you are using (syslog, rsyslog, syslog-ng, etc.) Within the daemon configuration file, configure the desired facility(-ies) to direct to the local listener. In the following example, we configured `auth` and `authpriv` events to write to both `/var/log/audit.log` and `127.0.0.1:1514`.

```text
auth,authpriv.*   /var/log/auth.log
auth,authpriv.*   @@127.0.0.1:1514
```

After applying the appropriate configuration, restart the syslog daemon.

#### Step 4: Confirm that syslog messages are sent to the correct location

Utilizing a tool like `netcat`, you can listen on the appropriate port to confirm that messages are being sent. The following command will spawn a `netcat` listener on port 1514:

```text
nc -l -p 1514
```

#### Step 5: Run the LimaCharlie Adapter

Execute the binary Adapter with the syslog configuration file in order to start the LimaCharlie listener. If started correctly, you should see the following messages in `stdout`:

```text
DBG <date>: usp-client connecting
DBG <date>: usp-client connected
DBG <date>: listening for connections on :1514
```

Double-check the LimaCharlie Sensors list, and you should see the text adapter with the respective hostname sending `Syslog` events.
