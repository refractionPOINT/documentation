# Adapters Release Notes

Release notes for the adapters that bring third-party telemetry into LimaCharlie. For the latest releases of every component, see the [release notes overview](index.md).

!!! tip "Subscribe"
    Get each release as it ships with the [Adapters RSS feed](https://docs.limacharlie.io/10-release-notes/adapters.xml).

## 2026-12-27

### Adapters 1.32.78

Covers every change since 1.32.74.

#### Breaking Changes

These two changes correct data that arrived wrong. Check your detection rules, saved queries and outputs before you upgrade if you use either adapter.

- BigQuery: events now use the column names of your query's result. Before, values were named after the table's columns in order, so a query that selected, renamed or reordered columns could put values under the wrong names. `RECORD` columns are now objects instead of lists. `DATE`, `TIME`, `DATETIME`, `NUMERIC` and `BIGNUMERIC` values are now readable text, such as `2026-12-25` and `12.5`, instead of base64. Rules that match the old names or values need updating.
- IMAP: `max_body_size` is now a size in bytes for each attachment that is uploaded as an artifact. A larger attachment is not uploaded, and the adapter logs a warning. The email itself is always sent whole. Before, the option counted the parts of the email: a value of `1` emptied every email, and other values limited nothing. If you set this option, check that the value is the size you want.

#### Improvements

- BigQuery: `query_interval` is checked when the adapter starts and must be longer than 0. It can be left out when `is_one_time_load` is `true`.
- Security updates: the adapters are built with Go 1.27.5 and an updated `golang.org/x/net`.

#### Bug Fixes

- Windows service: an adapter installed with `-install` and a cloud-managed configuration no longer stops when it starts. It gets its configuration from LimaCharlie and follows later changes.
- File: with `no_follow`, each file is read once and later additions are not sent. A file that is replaced or rewritten is read again. Before, later additions were still sent, and with `inactivity_threshold` also set the whole file could be sent again.
- SentinelOne: a connection that breaks off during a response is retried instead of stopping the adapter.
- Container images for Zeek, Zeek extraction and Kubernetes Pods contain the adapter version that their tag names. They could contain an older one.

---

## 2026-12-17

### Adapters 1.32.74

Covers every change since 1.32.69.

#### New Features

- Syslog: filter data before it is sent to LimaCharlie. `allowed_sources` and `denied_sources` take IP addresses or CIDR ranges, and `drop_patterns` takes regular expressions matched against each raw line. Dropped data never leaves the adapter host, and a summary of what was dropped is logged every 5 minutes. See [Filtering before data is sent](../2-sensors-deployment/adapters/types/syslog.md#filtering-before-data-is-sent).
- Syslog: octet-counted framing (RFC 6587) is accepted over TCP and TLS, and detected automatically. Some senders, such as firewalls in reliable TLS mode, put no line break between messages. The adapter used to buffer such a stream without sending or logging anything. See [Message framing over TCP and TLS](../2-sensors-deployment/adapters/types/syslog.md#message-framing-over-tcp-and-tls).
- `--version` (or `-V`) prints the adapter's version and exits. The version is also in the first line the adapter logs when it starts.

#### Improvements

- Syslog: a message received over TCP or TLS is limited to 1 MiB by default. A larger one is discarded with a warning. Set `max_message_size` (in bytes) to accept larger messages.
- Cloud-managed configurations: an update that cannot be decoded is refused, and the running adapter is left alone. If the adapter does not start with a new configuration, it goes back to the last one that worked.
- Command line: an invalid list index, such as `list[x]` or `list[-1]`, is now an error instead of being ignored.
- Updated two dependencies with known vulnerabilities: `klauspost/compress` (GHSA-fpmh-frq8-7rj8) and `go-openapi/swag/yamlutils` (GHSA-hwp8-w8pv-xq8f).

#### Bug Fixes

- JSON configuration files: each adapter in the file is no longer started twice, which could send events twice or fail to open a listening port.
- Cloud-managed configurations: a field removed in the cloud no longer keeps its previous value, and a change of `sensor_type` is applied. If the adapter stops on its own after an update, the process now exits so that a supervisor can restart it.
- Kubernetes Pods: log lines are no longer sent twice for pods created while the adapter starts, or when logs are rotated. Lines are no longer lost when an older log is deleted or a container restarts.
- Syslog and stdin: a line of a single character is no longer sent empty, and a line no longer loses its last character when that character arrives in a separate read.
- Syslog over UDP: messages larger than 16 KiB are no longer truncated.
- Microsoft 365: an error reported while the adapter is still retrying no longer restarts a cloud-hosted adapter, which made it lose track of the content it had left to retry.
- Command line: in a list of strings, values such as `404` or `true` are kept as strings, and list indexes given out of order no longer crash the adapter.

---

## 2026-12-02

### Adapters 1.32.69

#### New Features

- Crash reporting: when an adapter crashes (an unrecovered panic or a fatal runtime error), it keeps the error and stack trace and sends them to LimaCharlie the next time it connects, so crashes can be found and fixed. A report holds the adapter version, the error and the stack trace (function names, source files and lines). It holds no configuration, credentials, environment variables or event data. Set the environment variable `USP_NO_CRASH_REPORT=1` to turn it off. In a container, set `USP_CRASH_DIR` to a persistent volume so a report survives a restart.
- 1Password: support for the Events API v3, authenticated with OAuth client credentials. Existing configurations keep working unchanged.
- SentinelOne: optional collection of Unified Alert Management (UAM) alerts.

#### Improvements

- The adapter binaries are about 73% smaller: around 60 MB instead of around 220 MB.
- Windows: the executable now shows the LimaCharlie icon and its version, product name and copyright in its file properties.
- macOS: the version is now embedded in the binary.
- The USP client spreads its reconnection attempts with a capped exponential backoff.
- Microsoft Graph based adapters use the right token scopes for national clouds.

#### Bug Fixes

- 1Password: sensitive fields are redacted before an event is truncated, and events without a date are no longer duplicated.
- Okta: clearer errors on invalid pages, and next links with host name variants are followed.

---

## 2026-10-28

### Adapters 1.32.51

#### New Features

- New Windows build for Windows 7 SP1 and Windows Server 2008 R2 (x64), available at [https://downloads.limacharlie.io/adapter/windows/legacy64](https://downloads.limacharlie.io/adapter/windows/legacy64). The standard Windows adapter requires Windows 10 or Windows Server 2016 or later, because current Go releases no longer run on older Windows. The legacy build is the same adapter, built with a community fork of Go that restores Windows 7 support, and is provided on a best-effort basis. See [Adapter Deployment](../2-sensors-deployment/adapters/deployment.md#windows).

---

## 2026-10-27

### Adapters 1.32.50

#### Improvements

- Adapter logs no longer flood the host when a connection keeps failing, for example on a TLS error or an unreachable API. The first occurrence of a message is printed as before. Repeats within a minute are folded into one `last message repeated N more time(s)` line carrying the latest text. Each level is rate limited per adapter, and every line held back is counted and reported, so no error goes unseen. Set the environment variable `USP_LOG_NO_DEDUP=1` to print every line unchanged.
- Syslog over TLS: a sender failing the TLS handshake is reported once per connection as `tls handshake with <address> failed`, naming the sender. A client that connects but never completes the handshake is dropped after 30 seconds. Load balancer and probe health checks that connect and close are not reported.
- Slack, Cato and Google Cloud Pub/Sub adapters now wait longer after each consecutive failure, up to 5 minutes, instead of retrying every few seconds.

#### Bug Fixes

- Slack: the adapter no longer stops when the API is unreachable, and a failed page no longer skips the pages after it. A page that keeps failing is retried from where it stopped, then given up on after 5 attempts with an error.
- Cato: the adapter no longer exits after 11 failed requests, no longer crashes when a query keeps failing, and stops promptly when closed.
- Okta: the adapter follows every page of results and keeps its place through retries and rate limits.
- Microsoft Defender, Entra ID and Azure Event Hubs: collection keeps making progress through vendor retries and paginated results instead of stalling or skipping pages.

---

## 2025-07-10

### LC Adapters v1.30.11

Integration with Cylance, Proofpoint Tap, and Wiz. Big and special thanks to community contributors [shortstack](https://github.com/shortstack) and RagingRedRiot.

!!! note
    These adapters are supported in the downloadable Adapter, but not yet rolled out to the web app as "cloud adapter."

---

## 2025-05-08

### LC Adapter v1.30.1

Adding Sublime adapter. Audit logs from Sublime can be ingested cloud-to-cloud via the API.

---

## 2025-03-28

### Adapters

SentinelOne adapter: connects to SentinelOne MGMT API and sends alerts, threats, and other events of interest to LimaCharlie.

---

## 2025-03-06

### Adapter v1.27.2

Added support for ZenDesk.
