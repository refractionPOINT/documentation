# LCQL Examples

LimaCharlie Query Language (LCQL) lets you write well-structured queries to search across telemetry within LimaCharlie. The following examples can help you perform targeted searches or hunts across your telemetry, as well as modify them to build your own. Example queries are sorted by *source*, however can be adjusted for your environment.

Got a Unique Query?

If you've written a unique query or have one you'd like to share with the community, please join us in the [LimaCharlie Community](https://community.limacharlie.com/)!

## Time Range

Every LCQL query is scoped to a time range. Where that range comes from depends on the interface you use:

| Interface | How the time range is set |
|-----------|---------------------------|
| Replay API and raw LCQL query strings | The **first component of the query string**, before the first `\|` (for example `-24h \| ...`). |
| Query Console (web UI) | The **time picker** above the query editor, not the query text. |
| Search API | The **`startTime` and `endTime`** body parameters, in Unix epoch seconds. |
| CLI (`limacharlie search run`) | The **`--start` and `--end`** flags, in Unix epoch seconds. |

!!! note
    In the Search API, the CLI, and the Query Console, the explicit range (the picker, `startTime` / `endTime`, or `--start` / `--end`) always wins: a time prefix written into the query string is stripped and replaced. This works for a prefix that starts with a relative duration such as `-24h`, or for a range written as `YYYY-MM-DD HH:MM:SS to YYYY-MM-DD HH:MM:SS`. Any other form of prefix is left in, and the query is rejected. The examples on this page include the leading time component (`-24h |`) because they are written as raw LCQL, where the time range is the first component of the query string.

### Time Formats in the Query String

When the time range is part of the query (raw LCQL and the Replay API), the first component accepts relative durations, absolute date/times, or a bounded range.

**Relative durations** count backwards from now using Go [duration syntax](https://pkg.go.dev/time#ParseDuration). The units are `h`, `m`, and `s`; there is no day or week unit, so express longer windows in hours (`-168h` is 7 days).

| Value | Meaning |
|-------|---------|
| `-24h` | Last 24 hours |
| `-90m` | Last 90 minutes |
| `-1h30m` | Last 1 hour and 30 minutes |

**Absolute date/times** accept common formats such as `2025-01-16 08:52:54` or `2025-01-16`. When you need precise control, include a timezone offset (for example a trailing `Z` or `+02:00`); a time given without one is interpreted as UTC.

**Bounded ranges** join two values with `to`. Each side may be relative or absolute, and the two can be mixed. A single value with no `to` means "from that time until now".

```lcql
-24h to -12h | plat == windows | NEW_PROCESS | event/FILE_PATH ends with ".exe"
```

## General Queries

Search *all* event types across *all* Windows systems for a particular string showing up in *any* field. The `event/*` selector is a subtree wildcard: it tests the value against every field in the event.

```lcql
-24h | plat == windows | * | event/* contains 'psexec'
```

!!! warning "`event/*` is powerful but slow"
    A subtree wildcard has to test every field of every event, and pairing it with the `*` event-type selector scans every event type - the most expensive shape of query. Use it for broad, exploratory hunts, then narrow to a specific event type and field (for example `NEW_PROCESS | event/COMMAND_LINE contains 'psexec'`) once you know where the value lives. See [Query Limits & Performance](query-limits-and-performance.md#writing-efficient-and-performant-queries).

You can also scope the wildcard to a specific *subtree* instead of the whole event, which is far cheaper than `event/*`. Windows Event Log records nest many fields under `event/EVENT/EventData`; this matches a username in any of those fields without touching the rest of the event:

```lcql
-24h | plat == windows | WEL | event/EVENT/EventData/* contains "administrator"
```

## GitHub Telemetry

GitHub logs can be an excellent source of telemetry to identify potential repository or account abuse or misuse. When ingested properly, GitHub log data can be observed via `plat == github`.

### GitHub Protected Branch Override

Show me all the GitHub branch protection override (force pushing to repo without all approvals) in the past 12h that came from a user outside the United States, with the repo, user and number of infractions.

```lcql
-12h | plat == github | protected_branch.policy_override | event/public_repo is false and event/actor_location/country_code is not "us" | event/repo as repo event/actor as actor COUNT(event) as count GROUP BY(repo actor)
```

which could result in:

| actor    |   count | repo                               |
|----------|---------|------------------------------------|
| alice    |      11 | example-org/frontend               |
| bob      |      11 | example-org/analytics              |
| carol    |       3 | example-org/devops                 |

## Network Telemetry

Network details recorded on endpoints, such as new connections or DNS requests, allow for combined insight. We can also query this data for aggregate details, and display data in an easily-consumed manner.

### Domain Count

Show me all domains resolved by Windows hosts that contain "google" in the last 10 minutes and the number of times each was resolved.

```lcql
-10m | plat == windows | DNS_REQUEST | event/DOMAIN_NAME contains 'google' | event/DOMAIN_NAME as domain COUNT(event) as count GROUP BY(domain)
```

which could result in:

|   count | domain                     |
|---------|----------------------------|
|      14 | logging.googleapis.com     |
|      36 | logging-alv.googleapis.com |

### Domain Prevalence

Show me all domains resolved by Windows hosts that contain "google" in the last 10 minutes and the number of unique Sensors that have resolved them.

```lcql
-10m | plat == windows | DNS_REQUEST | event/DOMAIN_NAME contains 'google' | event/DOMAIN_NAME as domain COUNT_UNIQUE(routing/sid) as count GROUP BY(domain)
```

which could result in:

|   count | domain                     |
|---------|----------------------------|
|       4 | logging.googleapis.com     |
|       3 | logging-alv.googleapis.com |

## Process Activity

### Unsigned Binaries

Grouped and counted.

```lcql
-24h | plat == windows | CODE_IDENTITY | event/SIGNATURE/FILE_IS_SIGNED != 1 | event/FILE_PATH as Path event/HASH as Hash event/ORIGINAL_FILE_NAME as OriginalFileName COUNT(event) as Count GROUP BY(Path Hash OriginalFileName)
```

### Process Command Line Args

```lcql
-1h | plat == windows | NEW_PROCESS EXISTING_PROCESS | event/COMMAND_LINE contains "psexec" | event/FILE_PATH as path event/COMMAND_LINE as cli routing/hostname as host
```

### Stack Children by Parent

```lcql
-12h | plat == windows | NEW_PROCESS | event/PARENT/FILE_PATH contains "cmd.exe" | event/PARENT/FILE_PATH as parent event/FILE_PATH as child COUNT_UNIQUE(event) as count GROUP BY(parent child)
```

## Windows Event Log (WEL)

When ingested with EDR telemetry, or as a separate Adapter, `WEL` type events are easily searchable via LimaCharlie. Sample queries are organized alphabetically, with threat/technique details provided where applicable.

### %COMSPEC% in Service Path

```lcql
-12h | plat == windows | WEL | event/EVENT/System/EventID == "7045" and event/EVENT/EventData/ImagePath contains "COMSPEC" | event/EVENT/EventData/ImagePath as ImagePath routing/hostname as Host
```

### Overpass-the-Hash

```lcql
-12h | plat == windows | WEL | event/EVENT/System/EventID == "4624" and event/EVENT/EventData/LogonType == "9" and event/EVENT/EventData/AuthenticationPackageName == "Negotiate" and event/EVENT/EventData/LogonProcessName == "seclogo" | event/EVENT/EventData/TargetUserName as User event/EVENT/EventData/IpAddress as SrcIP routing/hostname as Host
```

### Taskkill from a Non-System Account

#### Requires process auditing to be enabled

```lcql
-12h | plat == windows | WEL | event/EVENT/System/EventID == "4688" and event/EVENT/EventData/NewProcessName contains "taskkill" and event/EVENT/EventData/SubjectUserName not ends with "!" | event/EVENT/EventData/NewProcessName as Process event/EVENT/EventData/SubjectUserName as User routing/hostname as Host
```

### Logons by Specific LogonType

```lcql
-24h | plat == windows | WEL | event/EVENT/System/EventID == "4624" AND event/EVENT/EventData/LogonType == "10" | event/EVENT/EventData/TargetUserName as User event/EVENT/EventData/IpAddress as SrcIP routing/hostname as Host
```

### Stack/Count All LogonTypes by User

```lcql
-24h | plat == windows | WEL | event/EVENT/System/EventID == "4624" | event/EVENT/EventData/LogonType AS LogonType event/EVENT/EventData/TargetUserName as UserName COUNT_UNIQUE(event) as Count GROUP BY(UserName LogonType)
```

### Failed Logons

```lcql
-1h | plat == windows | WEL | event/EVENT/System/EventID == "4625" | event/EVENT/EventData/IpAddress as SrcIP event/EVENT/EventData/LogonType as LogonType event/EVENT/EventData/TargetUserName as Username event/EVENT/EventData/WorkstationName as SrcHostname
```

---

## Common Operators and Patterns

The filter (the clause before the projection) is a full detection-style expression. These snippets show the operators and patterns you will use most often; combine them with the projection, aggregation, sorting, and limiting clauses shown elsewhere on this page. For the broad `event/*` subtree wildcard, see [General Queries](#general-queries) above.

### String matching

Double-quoted values are case-insensitive; single-quoted values are case-sensitive.

- Contains (case-insensitive): `event/FILE_PATH contains "temp"`
- Contains (case-sensitive): `event/FILE_PATH contains 'Temp'`
- Prefix / suffix: `event/FILE_PATH starts with "c:\\windows"` and `event/FILE_PATH ends with ".exe"`
- Regular expression: `event/COMMAND_LINE matches "(?i)invoke-\\w+"`
- Negation: `event/FILE_PATH not contains "system32"`

Combined example - executables launched from outside `system32`:

```lcql
-1h | plat == windows | NEW_PROCESS | event/FILE_PATH ends with ".exe" and event/FILE_PATH not contains "system32" | event/FILE_PATH as Path event/COMMAND_LINE as CommandLine routing/hostname as Host
```

### Numeric comparison

Use `>` / `<` (or the words `is greater than` / `is lower than`):

```lcql
-1h | * | NEW_TCP4_CONNECTION | event/DESTINATION/PORT > 1024
```

### IP address and CIDR

- Match a CIDR range: `event/DESTINATION/IP_ADDRESS cidr "10.0.0.0/8"`
- Public vs private address: `event/DESTINATION/IP_ADDRESS is public address` (also `is private address`)
- The same test for one IP version: `is public ipv4 address`, `is public ipv6 address`, `is private ipv4 address`, `is private ipv6 address`

Example - outbound connections to public IPs on high ports:

```lcql
-1h | * | NEW_TCP4_CONNECTION | event/IS_OUTGOING == 1 and event/DESTINATION/IP_ADDRESS is public address and event/DESTINATION/PORT > 1024 | event/DESTINATION/IP_ADDRESS as IP event/DESTINATION/PORT as Port routing/hostname as Host
```

### Field existence

`exists` matches events where a field is present, regardless of value:

```lcql
-1h | plat == windows | NEW_PROCESS | event/PARENT/FILE_PATH exists
```

### Paths inside lists

Some events hold a list, such as the connections of a `NETWORK_CONNECTIONS` event. A path can reach into it in three ways:

| Path | What it reads |
|------|---------------|
| `event/NETWORK_ACTIVITY/[0]/DESTINATION/PORT` | The port of the first item only. Positions start at `0`. |
| `event/NETWORK_ACTIVITY/*/DESTINATION/PORT` | Any item. It reads the same values as a path with no position. |
| `event/NETWORK_ACTIVITY/DESTINATION/PORT` | No position: the port of every item. |

In a filter, a path without a position, or with `*`, matches when any item matches. This finds the events with a connection to port 443, wherever it is in the list:

```lcql
-1h | * | NETWORK_CONNECTIONS | event/NETWORK_ACTIVITY/DESTINATION/PORT == 443 | COUNT(event) as Connections
```

In the selected fields, `GROUP BY` and aggregations, a path without a position, or with `*`, returns the value of every item. An event with one item gives that value. An event with several items gives the list of their values, so in a `GROUP BY` it lands in a group of its own for that whole list. To group by one item, name its position:

```lcql
-1h | * | NETWORK_CONNECTIONS | * | event/NETWORK_ACTIVITY/[0]/DESTINATION/PORT as Port COUNT(event) as Connections GROUP BY(Port) ORDER BY(Connections desc) LIMIT 10
```

### Boolean logic and grouping

Combine terms with `and`, `or`, and `not`, and use parentheses to control precedence:

```lcql
-1h | plat == windows | NEW_PROCESS | (event/FILE_PATH ends with "cmd.exe" or event/FILE_PATH ends with "powershell.exe") and event/COMMAND_LINE contains "-enc"
```

### Stateful correlation (with child / with descendant / with events)

Stateful operators match an event only when a *related* event also matches a nested filter (given in parentheses after the operator). They scan the whole time range, so scope them tightly (see [Query Types](query-limits-and-performance.md#query-types)).

**`with child`** matches when the event has a **direct child** matching the nested filter. For process events, "child" means a directly-spawned process. This query looks for `cmd.exe` directly spawning `calc.exe`:

```lcql
-6h | plat == windows | NEW_PROCESS | event/FILE_PATH ends with "cmd.exe" with child (event/FILE_PATH ends with "calc.exe")
```

Against the process trees below it matches the first but not the second, because there `calc.exe` is a grandchild, not a direct child:

```text
cmd.exe --> calc.exe                    (match)
cmd.exe --> firefox.exe --> calc.exe    (no match)
```

**`with descendant`** works exactly like `with child` but matches at **any depth** (child, grandchild, and deeper). Swapping the operator makes both trees above match:

```lcql
-6h | plat == windows | NEW_PROCESS | event/FILE_PATH ends with "cmd.exe" with descendant (event/FILE_PATH ends with "calc.exe")
```

**`with events`** correlates **proximal events on the same sensor** that need not be in a parent/child relationship - it simply requires that another event matching the nested filter also occurred. This example flags a host that ran a credential-dumping command line and, separately, a lateral-movement tool:

```lcql
-6h | plat == windows | NEW_PROCESS | event/COMMAND_LINE contains "sekurlsa" with events (event/COMMAND_LINE contains "psexec")
```

!!! tip "Repetition thresholds (count / within)"
    To match *repeated* events - for example 5 failed logons within 60 seconds - use the `count` and `within` modifiers. Those are available in [D&R stateful rules](../3-detection-response/stateful-rules.md) (YAML), which use the same `with child` / `with descendant` / `with events` model and include additional sample data.

### Sensor tag and platform

`is tagged` and `is platform` test the sensor an event came from, so they take no field: `is tagged "production"`, `is not tagged "test"`, `is platform "windows"`. Use them to combine a tag or a platform with other conditions. To limit the whole query to some sensors, use the sensor field instead (see [Target specific sensors](#target-specific-sensors)).

```lcql
-1h | * | NEW_PROCESS | event/FILE_PATH ends with "powershell.exe" and is not tagged "test"
```

### Target specific sensors

The sensor field accepts `*` (whole org), a [Sensor Selector](../8-reference/sensor-selector-expressions.md) expression, or a space-separated list of sensor IDs:

```lcql
-1h | 1a2b3c4d-1111-2222-3333-444455556666 5f6e7d8c-9999-8888-7777-666655554444 | NEW_PROCESS | event/FILE_PATH ends with ".exe"
```

!!! note "Aggregation functions"
    LCQL provides eight aggregation functions: `COUNT(...)` (number of matching rows), `COUNT_UNIQUE(...)` (number of distinct values of a field), `SUM(...)` (total of a numeric field, see [Summing Numeric Fields](#summing-numeric-fields)), `AVG(...)` (average of a numeric field), `MIN(...)` and `MAX(...)` (smallest and largest value of a field, see [Averages, Minimums and Maximums](#averages-minimums-and-maximums)), and `SUM_UNIQUE(...)` and `AVG_UNIQUE(...)` (sum and average of the distinct numeric values of a field, see [Sums and Averages of Distinct Values](#sums-and-averages-of-distinct-values)). [Aggregation Functions by Example](#aggregation-functions-by-example) runs all eight over the same sample events.

    - Do not wrap a field in `COUNT_UNIQUE` that is also a `GROUP BY` key - the result is always 1.
    - Avoid `GROUP BY` on high-cardinality fields (for example a full command line, a file hash, or a raw timestamp). It produces a very large number of groups, is inefficient, and rarely yields useful insight - group by a coarser field instead.

---

## Aggregation Functions by Example

This section runs every aggregation function over the same small set of events, so you can compare what each one returns. The results shown are exactly what the queries return for these events.

### Sample Events

The examples use 11 network connection events from a flow log ingested through an adapter, with the event type `flow`. Each event records the host that opened the connection (`routing/hostname`), the destination address and port, the number of bytes sent, and the process that opened it:

| #  | `routing/hostname` | `event/dst_ip` | `event/dst_port` | `event/bytes_sent` | `event/process`  |
|----|--------------------|----------------|------------------|--------------------|------------------|
| 1  | web-01             | 198.51.100.10  | 443              | 1200               | nginx            |
| 2  | web-01             | 198.51.100.10  | 443              | 1200               | nginx            |
| 3  | web-01             | 203.0.113.5    | 53               | 64                 | systemd-resolved |
| 4  | web-01             | 198.51.100.22  | 443              | *(missing)*        | curl             |
| 5  | db-02              | 192.0.2.15     | 5432             | 4096               | postgres         |
| 6  | db-02              | 192.0.2.15     | 5432             | 2048               | postgres         |
| 7  | db-02              | 192.0.2.16     | 5432             | `"512"` (text)     | pg_dump          |
| 8  | laptop-anna        | 203.0.113.5    | 53               | 70                 | chrome.exe       |
| 9  | laptop-anna        | 198.51.100.80  | 8080             | 935                | Teams.exe        |
| 10 | printer-03         | 192.0.2.50     | 9100             | `null`             | lpd              |
| 11 | printer-03         | 192.0.2.50     | 9100             | *(missing)*        | lpd              |

Four events are unusual on purpose:

- Event 2 is an exact copy of event 1, as a log collector that delivers the same record twice would produce.
- Event 4 has no `bytes_sent` field at all.
- Event 7 holds the number as text (`"bytes_sent": "512"`), as a log parser that extracts every value as a string would write it.
- Event 10 has `"bytes_sent": null`.

Event 7 looks like this in full:

```json
{
  "routing": { "hostname": "db-02", "event_type": "flow" },
  "event": { "dst_ip": "192.0.2.16", "dst_port": 5432, "bytes_sent": "512", "process": "pg_dump" }
}
```

Without `ORDER BY`, the order of the rows of a `GROUP BY` result is not guaranteed, so every grouped example below sorts them. If no event matches, an aggregation returns no rows at all, with or without `GROUP BY`.

### COUNT

`COUNT(event)` counts the matching events in each group:

```lcql
-1h | * | flow | * | routing/hostname as host COUNT(event) as connections GROUP BY(host) ORDER BY(host)
```

| host        | connections |
|-------------|-------------|
| db-02       |           3 |
| laptop-anna |           2 |
| printer-03  |           2 |
| web-01      |           4 |

Without `GROUP BY`, the result is a single row for all matching events:

```lcql
-1h | * | flow | * | COUNT(event) as connections
```

| connections |
|-------------|
|          11 |

`COUNT` counts events, whatever its argument is: `COUNT(event/bytes_sent)` also returns 4 for web-01, although event 4 has no `bytes_sent`. To count only the events that have the field, filter on it with `exists` (for example `event/bytes_sent exists`).

### COUNT_UNIQUE

`COUNT_UNIQUE(<field>)` counts the distinct values of a field. Next to `COUNT`, it shows how many different destinations each host connected to:

```lcql
-1h | * | flow | * | routing/hostname as host COUNT(event) as connections COUNT_UNIQUE(event/dst_ip) as destinations GROUP BY(host) ORDER BY(host)
```

| host        | connections | destinations |
|-------------|-------------|--------------|
| db-02       |           3 |            2 |
| laptop-anna |           2 |            2 |
| printer-03  |           2 |            1 |
| web-01      |           4 |            3 |

web-01 made 4 connections to 3 addresses, because events 1 and 2 go to the same address. Grouping the other way round gives prevalence: how many hosts used each destination port. Port 53 is the only one used by more than one host:

```lcql
-1h | * | flow | * | event/dst_port as port COUNT(event) as connections COUNT_UNIQUE(routing/hostname) as hosts GROUP BY(port) ORDER BY(port)
```

| port | connections | hosts |
|------|-------------|-------|
|   53 |           2 |     2 |
|  443 |           3 |     1 |
| 5432 |           3 |     1 |
| 8080 |           1 |     1 |
| 9100 |           2 |     1 |

Without `GROUP BY`, the distinct values are counted across all matching events. Events 3 and 8 go to the same address from different hosts, so there are 7 distinct destinations, not 8 as the per-host rows above add up to:

```lcql
-1h | * | flow | * | COUNT(event) as connections COUNT_UNIQUE(event/dst_ip) as destinations COUNT_UNIQUE(routing/hostname) as hosts
```

| connections | destinations | hosts |
|-------------|--------------|-------|
|          11 |            7 |     4 |

A missing or `null` value counts as one more distinct value. For example `COUNT_UNIQUE(event/bytes_sent)` returns 1 for printer-03, where event 10 has `null` and event 11 has no value, and 3 for web-01: the two numbers 1200 and 64 plus event 4's missing value.

### SUM

`SUM(<field>)` adds up a numeric field. The total bytes each host sent, largest first:

```lcql
-1h | * | flow | * | routing/hostname as host COUNT(event) as connections SUM(event/bytes_sent) as sent GROUP BY(host) ORDER BY(sent desc)
```

| host        | connections | sent |
|-------------|-------------|------|
| db-02       |           3 | 6144 |
| web-01      |           4 | 2464 |
| laptop-anna |           2 | 1005 |
| printer-03  |           2 |    0 |

- web-01 is 1200 + 1200 + 64. Event 2 repeats event 1 and is added again, and event 4 has no `bytes_sent` and is skipped. To add each value only once, see [SUM_UNIQUE and AVG_UNIQUE](#sum_unique-and-avg_unique).
- db-02 is 4096 + 2048. Event 7's `"512"` is text, not a number, and is skipped.
- printer-03 has no numeric value at all, so its `SUM` is `0`.

Without `GROUP BY`:

```lcql
-1h | * | flow | * | SUM(event/bytes_sent) as sent
```

| sent |
|------|
| 9613 |

See [How `SUM` Treats Values](#how-sum-treats-values) for the full rules.

### AVG

`AVG(<field>)` is the sum of the numeric values divided by **how many numeric values there are**, not by the number of events:

```lcql
-1h | * | flow | * | routing/hostname as host COUNT(event) as connections SUM(event/bytes_sent) as sent AVG(event/bytes_sent) as avg_sent GROUP BY(host) ORDER BY(host)
```

| host        | connections | sent |          avg_sent |
|-------------|-------------|------|-------------------|
| db-02       |           3 | 6144 |              3072 |
| laptop-anna |           2 | 1005 |             502.5 |
| printer-03  |           2 |    0 |              null |
| web-01      |           4 | 2464 | 821.3333333333334 |

- web-01's average is 2464 / 3, not 2464 / 4 = 616: event 4 has no value and does not count towards the divisor.
- db-02's average is 6144 / 2 = 3072: event 7's text value is skipped, like event 4's missing one.
- printer-03 has no numeric value, so its average is `null`, while its `SUM` is `0`.
- `AVG` is always a floating-point number. A whole-number average such as 3072 is written without a decimal point.

Without `GROUP BY`, the 7 numeric values add up to 9613 across 11 events:

```lcql
-1h | * | flow | * | COUNT(event) as connections SUM(event/bytes_sent) as sent AVG(event/bytes_sent) as avg_sent
```

| connections | sent |           avg_sent |
|-------------|------|--------------------|
|          11 | 9613 | 1373.2857142857142 |

The average is 9613 / 7, returned at full floating-point precision, not rounded.

### MIN and MAX

`MIN(<field>)` and `MAX(<field>)` return the smallest and largest value of a field. Each needs its own alias, because without one both columns would be named after the field:

```lcql
-1h | * | flow | * | routing/hostname as host MIN(event/bytes_sent) as smallest MAX(event/bytes_sent) as largest GROUP BY(host) ORDER BY(host)
```

| host        | smallest | largest |
|-------------|----------|---------|
| db-02       |     2048 | "512"   |
| laptop-anna |       70 | 935     |
| printer-03  |     null | null    |
| web-01      |       64 | 1200    |

- db-02 mixes numbers (4096, 2048) and a string (`"512"`). Numbers sort before strings, so `MIN` returns the smallest number, 2048, and `MAX` returns the string `"512"`, not 4096.
- printer-03 has no usable value, so both are `null`.
- Event 4's missing value is skipped, so web-01's values are 1200, 1200 and 64.

Without `GROUP BY`, the same rule applies across all events: the smallest number is 64, and the only string, `"512"`, is the largest value:

```lcql
-1h | * | flow | * | MIN(event/bytes_sent) as smallest MAX(event/bytes_sent) as largest
```

| smallest | largest |
|----------|---------|
|       64 | "512"   |

If a field can hold both numbers and text, filter the text out before taking `MAX`, or make sure the field is always written as a number.

`MIN` and `MAX` of a text field compare the values byte by byte. The alphabetically first and last process each host connected from:

```lcql
-1h | * | flow | * | routing/hostname as host MIN(event/process) as first_process MAX(event/process) as last_process GROUP BY(host) ORDER BY(host)
```

| host        | first_process | last_process     |
|-------------|---------------|------------------|
| db-02       | pg_dump       | postgres         |
| laptop-anna | Teams.exe     | chrome.exe       |
| printer-03  | lpd           | lpd              |
| web-01      | curl          | systemd-resolved |

The comparison is case-sensitive: every uppercase letter sorts before every lowercase one, so on laptop-anna `Teams.exe` comes before `chrome.exe`. On db-02, `pg_dump` comes before `postgres` because `g` sorts before `o`.

### SUM_UNIQUE and AVG_UNIQUE

`SUM_UNIQUE(<field>)` adds up the **distinct** numeric values of a field, each value once, and `AVG_UNIQUE(<field>)` divides that sum by the number of distinct values. Next to `SUM` and `AVG`, they show what the duplicated event 2 does to web-01's totals:

```lcql
-1h | * | flow | * | routing/hostname as host SUM(event/bytes_sent) as sent SUM_UNIQUE(event/bytes_sent) as distinct_sent AVG(event/bytes_sent) as avg_sent AVG_UNIQUE(event/bytes_sent) as avg_distinct GROUP BY(host) ORDER BY(host)
```

| host        | sent | distinct_sent |          avg_sent | avg_distinct |
|-------------|------|---------------|-------------------|--------------|
| db-02       | 6144 |          6144 |              3072 |         3072 |
| laptop-anna | 1005 |          1005 |             502.5 |        502.5 |
| printer-03  |    0 |             0 |              null |         null |
| web-01      | 2464 |          1264 | 821.3333333333334 |          632 |

- web-01's numeric values are 1200, 1200 and 64. `SUM` adds all three (2464), and `AVG` divides by 3. `SUM_UNIQUE` adds 1200 only once (1200 + 64 = 1264), and `AVG_UNIQUE` divides by the 2 distinct values (1264 / 2 = 632).
- The other hosts have no repeated value, so `SUM_UNIQUE` equals `SUM` and `AVG_UNIQUE` equals `AVG` for them. As for `SUM` and `AVG`, event 7's text `"512"` and the missing and `null` values are skipped.
- printer-03 has no numeric value: `SUM_UNIQUE` reports `0`, like `SUM`, and `AVG_UNIQUE` reports `null`, like `AVG`.

Without `GROUP BY`, the distinct values are taken across all matching events. The 7 numeric values hold 6 distinct ones, 1200, 64, 4096, 2048, 70 and 935:

```lcql
-1h | * | flow | * | SUM(event/bytes_sent) as sent SUM_UNIQUE(event/bytes_sent) as distinct_sent AVG(event/bytes_sent) as avg_sent AVG_UNIQUE(event/bytes_sent) as avg_distinct
```

| sent | distinct_sent |           avg_sent |       avg_distinct |
|------|---------------|--------------------|--------------------|
| 9613 |          8413 | 1373.2857142857142 | 1402.1666666666667 |

`AVG_UNIQUE` is 8413 / 6. Distinct means distinct **values**, not distinct events: if two different hosts had each sent exactly 1200 bytes, the 1200 would also count once here. Use `SUM_UNIQUE` when a repeated value is a repeat of the same fact, such as a duplicated record. See [How `SUM_UNIQUE` and `AVG_UNIQUE` Treat Values](#how-sum_unique-and-avg_unique-treat-values) for the full rules.

### All Aggregations Together

All eight functions can share one projection. The connections, distinct destinations and bytes-sent statistics of each host, by total bytes sent:

```lcql
-1h | * | flow | * | routing/hostname as host COUNT(event) as connections COUNT_UNIQUE(event/dst_ip) as destinations SUM(event/bytes_sent) as sent SUM_UNIQUE(event/bytes_sent) as distinct_sent AVG(event/bytes_sent) as avg_sent AVG_UNIQUE(event/bytes_sent) as avg_distinct MIN(event/bytes_sent) as smallest MAX(event/bytes_sent) as largest GROUP BY(host) ORDER BY(sent desc)
```

| host        | connections | destinations | sent | distinct_sent |          avg_sent | avg_distinct | smallest | largest |
|-------------|-------------|--------------|------|---------------|-------------------|--------------|----------|---------|
| db-02       |           3 |            2 | 6144 |          6144 |              3072 |         3072 |     2048 | "512"   |
| web-01      |           4 |            3 | 2464 |          1264 | 821.3333333333334 |          632 |       64 | 1200    |
| laptop-anna |           2 |            2 | 1005 |          1005 |             502.5 |        502.5 |       70 | 935     |
| printer-03  |           2 |            1 |    0 |             0 |              null |         null |     null | null    |

---

## Summing Numeric Fields

`SUM(<field>)` adds up the values of a numeric field. It is written like `COUNT` and `COUNT_UNIQUE`: give it an alias with `AS`, use it with or without `GROUP BY`, sort on its alias with `ORDER BY`, and mix it with `COUNT` and `COUNT_UNIQUE` in the same projection. The keyword is case-insensitive (`SUM`, `sum`).

### Size of Files Requested from Endpoints by Host

How many files were requested from each host with the `file_get` command over the last week, and the total size of those files, largest first:

```lcql
-168h | * | FILE_GET_REP | * | routing/hostname as host COUNT(event) as files SUM(event/FILE_SIZE) as size GROUP BY(host) ORDER BY(size desc)
```

`FILE_SIZE` is the size of the file on the endpoint, not the number of bytes returned: a read cut short (`IS_TRUNCATED` is `1`, see [file_get](../8-reference/endpoint-commands.md#file_get)) returned less, and failed reads are still counted by `COUNT(event)` and still add their `FILE_SIZE`. To narrow it to complete reads, filter on `event/IS_TRUNCATED == 0` instead of `*`. `IS_TRUNCATED` is sent only by sensors from version 5.4.2, so that filter also drops every reply from older sensors, and it does not exclude failed reads, which carry `ERROR`.

which could result in:

| host        | files |      size |
|-------------|-------|-----------|
| web-01      |    12 |  48210944 |
| dc-02       |     3 |    236640 |

### Bytes Read by `file_grep` Searches

The total amount of data `file_grep` searches read on each host, with the number of files they considered:

```lcql
-24h | * | FILE_GREP_REP | * | routing/hostname as host SUM(event/SCAN_FILES_SCANNED) as files SUM(event/SCAN_BYTES_PROCESSED) as bytes GROUP BY(host) ORDER BY(bytes desc) LIMIT 20
```

Without `GROUP BY`, `SUM` returns a single row with the total across every matching event:

```lcql
-24h | * | FILE_GREP_REP | * | SUM(event/SCAN_BYTES_PROCESSED) as total_bytes
```

### How `SUM` Treats Values

- **Only JSON numbers are summed**, both integers and floating-point values. Events where the field is missing, `null`, a boolean, a string or an object are skipped, not treated as errors.
- **Numeric strings are not summed by default.** A number stored as text, such as `"bytes": "78"` extracted from a parsed log line, is skipped like any other string.
- **Arrays are summed one level deep.** If the field resolves to an array, its numeric elements are added up; nested arrays and objects inside it are skipped.
- **A group with no numeric values reports `0`.**
- **Integer inputs give an exact integer result.** If any value is a floating-point number, or the integer total overflows a 64-bit integer, the result is a floating-point number, and its last digits can vary slightly between runs. A floating-point total that overflows to infinity is returned as `null`.
- **Output names must be unique.** Two aggregated fields with the same output name where one is `SUM` (for example `COUNT(event/FILE_SIZE) SUM(event/FILE_SIZE)` without aliases) are rejected. Give each one its own name with `AS`.
- **`SUM` is additive across time windows**, like `COUNT` and unlike `COUNT_UNIQUE`: you can split a large query into smaller time ranges and add the per-window totals together.
- Like the other aggregations, `SUM` has to scan the whole time range before it returns, so results are not paginated (see [Query Types](query-limits-and-performance.md#query-types)).

## Averages, Minimums and Maximums

`AVG(<field>)` returns the average of a numeric field, and `MIN(<field>)` and `MAX(<field>)` return its smallest and largest value. They are written like `SUM`: give each an alias with `AS`, use them with or without `GROUP BY`, sort on their alias with `ORDER BY`, and mix them with the other aggregations in the same projection. The keywords are case-insensitive (`AVG`, `avg`, `Min`) and are not reserved words: a field such as `event/minute` or an alias such as `AS max` still works.

### File Size Statistics by Host

The number of files requested from each host with the `file_get` command over the last week, with their average, smallest and largest size, largest first:

```lcql
-168h | * | FILE_GET_REP | * | routing/hostname as host COUNT(event) as files AVG(event/FILE_SIZE) as avg_size MIN(event/FILE_SIZE) as min_size MAX(event/FILE_SIZE) as max_size GROUP BY(host) ORDER BY(max_size desc)
```

which could result in:

| host        | files |           avg_size | min_size | max_size |
|-------------|-------|--------------------|----------|----------|
| web-01      |    12 | 4017578.6666666665 |     1024 | 31457280 |
| dc-02       |     3 |              78880 |    12288 |   180224 |

The same caveat as for [`SUM`](#size-of-files-requested-from-endpoints-by-host) applies: `FILE_SIZE` is the size of the file on the endpoint, not the number of bytes returned.

### First and Last Seen

`MIN` and `MAX` of `routing/event_time` (Unix milliseconds) give when something was first and last seen. The 20 domains most recently resolved for the first time in the last day:

```lcql
-24h | * | DNS_REQUEST | * | event/DOMAIN_NAME as domain COUNT(event) as lookups MIN(routing/event_time) as first_seen MAX(routing/event_time) as last_seen GROUP BY(domain) ORDER BY(first_seen desc) LIMIT 20
```

### Text Values

`MIN` and `MAX` also work on text, compared byte by byte. For example, the alphabetically first and last process path started on each host:

```lcql
-24h | * | NEW_PROCESS | * | routing/hostname as host MIN(event/FILE_PATH) as first_path MAX(event/FILE_PATH) as last_path GROUP BY(host)
```

Byte-wise comparison is case-sensitive and not numeric or version-aware: `"Z"` sorts before `"a"`, and `"10.0"` sorts before `"9.0"`.

### How `AVG`, `MIN` and `MAX` Treat Values

- **Missing and `null` values are ignored**, as in SQL. They neither count as zero nor make the result `null`.
- **A group with no usable values reports `null`** for `AVG`, `MIN` and `MAX`. This differs from `SUM`, which reports `0` for such a group, and from `COUNT`, which still reports the number of events in the group.
- **`AVG` is always a floating-point number.** It is the exact sum of the numeric values divided by the number of numeric values, rounded once. Events where the field is missing or not a number do not count towards the divisor, so `AVG(x)` is not the same as `SUM(x)` divided by `COUNT(event)`.
- **`AVG` uses only JSON numbers**, like `SUM`. Strings, booleans and objects are skipped.
- **`MIN` and `MAX` keep the type of the value** they return: an integer stays an integer and a string stays a string. Numbers are compared exactly, whether they are integers or floating-point values.
- **`MIN` and `MAX` accept numbers and strings.** Strings are compared byte by byte. If a group contains both, numbers sort below strings, so `MIN` returns the smallest number and `MAX` returns the largest string. Booleans and objects are skipped.
- **Numeric strings are not treated as numbers by default.** A number stored as text, such as `"12"`, is skipped by `AVG`, and `MIN` and `MAX` compare it as a string.
- **Arrays contribute their elements, one level deep**, as for `SUM`. Nested arrays and objects inside an array are skipped.
- **A result that is not a finite number is returned as `null`**, for example an average whose values overflow.
- **Output names must be unique.** `MIN(event/FILE_SIZE) MAX(event/FILE_SIZE)` without aliases is rejected because both columns would have the same name, and so is an aggregation whose output name matches another aggregated field or a `GROUP BY` key. Give each one its own name with `AS`, for example `MIN(event/FILE_SIZE) as lo MAX(event/FILE_SIZE) as hi`.
- **Combining time windows:** `MIN` and `MAX` results from separate time ranges can be combined by taking the smallest or largest of them. `AVG` results cannot be averaged together unless every window holds the same number of values.
- Like the other aggregations, `AVG`, `MIN` and `MAX` have to scan the whole time range before they return, so results are not paginated (see [Query Types](query-limits-and-performance.md#query-types)).

## Sums and Averages of Distinct Values

`SUM_UNIQUE(<field>)` adds up the **distinct** numeric values of a field, each value once, and `AVG_UNIQUE(<field>)` is that sum divided by how many distinct values there are. They are SQL's `SUM(DISTINCT x)` and `AVG(DISTINCT x)`. They are written like `SUM` and `AVG`: give each an alias with `AS`, use them with or without `GROUP BY`, sort on their alias with `ORDER BY`, and mix them with the other aggregations in the same projection. The keywords are case-insensitive (`SUM_UNIQUE`, `sum_unique`). [SUM_UNIQUE and AVG_UNIQUE](#sum_unique-and-avg_unique) works through both on the sample events.

### How `SUM_UNIQUE` and `AVG_UNIQUE` Treat Values

- **Values are compared as numbers.** `1`, `1.0` and `1.00` are one value, and so are `0` and `-0`. Two numbers are the same value only when they are exactly equal: a large integer and a floating-point number that is close to it but not equal stay two values.
- **Only JSON numbers are used**, as for `SUM` and `AVG`. Events where the field is missing, `null`, a boolean, a string or an object are skipped. Numeric strings are not used by default: a number stored as text, such as `"512"`, is skipped like any other string.
- **Arrays contribute their elements, one level deep.** Nested arrays and objects inside an array are skipped.
- **A group with no numeric values reports `0` for `SUM_UNIQUE` and `null` for `AVG_UNIQUE`**, as `SUM` and `AVG` do.
- **The results are exact.** The distinct values are added up exactly and the result is rounded once, so it does not depend on the order the events were read in and does not vary between runs. An integer result is returned as an integer when it fits a 64-bit integer; `AVG_UNIQUE` is always a floating-point number.
- **A result that is not a finite number is returned as `null`**, for example a sum that overflows.
- **Output names must be unique.** Give each aggregation its own name with `AS` when two would otherwise share one, for example `COUNT_UNIQUE(event/bytes_sent) as n SUM_UNIQUE(event/bytes_sent) as s`.
- **`COUNT_UNIQUE` compares text, not numbers.** On the same field it can differ from the number of values `SUM_UNIQUE` adds up: it counts `1` and `1.0` as two values, and a missing or `null` value as one more.
- **Combining time windows:** `SUM_UNIQUE` and `AVG_UNIQUE` results from separate time ranges cannot be added or averaged together, because a value seen in two windows would count twice.
- **Every distinct value is kept while the query runs**, as for `COUNT_UNIQUE`. When a group holds more distinct values than the limit allows, the query fails with a `distinct value limit exceeded` error instead of returning a sum of only part of the values. Narrow the time range, filter the query, or group it by a finer key (see [Aggregation Limits](query-limits-and-performance.md#aggregation-limits)).
- Like the other aggregations, they have to scan the whole time range before they return, so results are not paginated (see [Query Types](query-limits-and-performance.md#query-types)).

---

## Sorting and Limiting Results

The projection clause supports `ORDER BY(...)` for sorting and `LIMIT N` for capping the result set. These are evaluated after aggregation, so they apply to both raw projections and `GROUP BY` summaries.

### ORDER BY Syntax

```text
ORDER BY(<field> [asc|desc])
ORDER BY(<field>)                       # direction omitted; defaults to ascending
```

The parentheses are optional but recommended: they make it clear where the sort keys end. Direction keywords are case-insensitive but the canonical form is lowercase `asc` / `desc`. Sort keys may reference either raw selectors (e.g. `event/DESTINATION/PORT`) or projection aliases (e.g. `Port`).

!!! note
    `ORDER BY` accepts several sort keys separated by spaces, each with its own direction, for example `ORDER BY(Host asc Connections desc)`. Rows are sorted on the first key, then on the next one where the first is equal.

### LIMIT Syntax

```text
LIMIT <N>
```

`LIMIT` caps the number of rows returned. It comes last in the query: at the end of the projection clause, after any `ORDER BY`, or, in a query with no projection, straight after the filter with no `|` before it.

```lcql
-1h | * | NEW_PROCESS | event/FILE_PATH ends with ".exe" LIMIT 100
```

`| LIMIT 100` is not accepted: after a `|`, `LIMIT` is read as the start of a projection. A negative `LIMIT` is rejected; leave the `LIMIT` out to get every result.

What `LIMIT` does depends on the query:

| Query | What `LIMIT N` returns | Does it scan less? |
|-------|------------------------|--------------------|
| Filter, or a projection that only selects fields | The first `N` matching events found. | Yes. The search can stop once it has `N` events. |
| Stateful filter, such as `with child` | Up to `N` matches. | No |
| `ORDER BY` | The first `N` rows of the whole time range, in sorted order. | No |
| Aggregation (`COUNT`, `SUM`, `GROUP BY`, and similar) | `N` finished groups. Every count, sum and other value covers the whole time range. | No |

`LIMIT` never changes the values of an aggregation. This query returns one row, with the count of every matching event, with or without the `LIMIT`:

```lcql
-1h | * | NETWORK_CONNECTIONS | event/NETWORK_ACTIVITY/[0]/DESTINATION/PORT == 443 | COUNT(event) as Connections LIMIT 5
```

A `GROUP BY` with a `LIMIT` and no `ORDER BY` returns any `N` of the groups, not necessarily the largest ones. Which groups you get, and their order, are not guaranteed and can change between runs or over time, so do not rely on them even if repeated runs return the same groups. The values of each returned group are still complete. To choose the groups, add an `ORDER BY`. For example, `COUNT(event) as n GROUP BY(host) ORDER BY(n desc) LIMIT 10` returns the 10 hosts with the most events.

#### When a LIMIT Leaves Out Groups

When the `LIMIT` of an aggregation leaves out some of its groups, the [Search API](index.md#search-api-endpoint) response has a `limit` object next to `results`:

```json
"limit": {
  "value": 10,
  "groupsTotal": 482,
  "ordered": true
}
```

| Field | Meaning |
|-------|---------|
| `value` | The query's `LIMIT`, which is also the number of groups returned. |
| `groupsTotal` | How many groups the aggregation has in total. If the response also has a `partial` object (see below), the real number can be higher. |
| `ordered` | `true` when an `ORDER BY` chose the returned groups. `false` means they are any `value` of the groups, not the largest ones. |

The object is present only when groups were left out. A `LIMIT` at or above the number of groups does not add it, and neither does a `LIMIT` on a query that does not aggregate. It is not an error: the values of every returned group are complete.

A result that is missing data the query asked for is marked differently, with a `partial` object in the same response, and a response can have both. A `LIMIT` that leaves out groups never adds `partial` by itself.

To make a query with a `LIMIT` faster or cheaper, see [Make LIMIT Queries Scan Less](query-limits-and-performance.md#make-limit-queries-scan-less).

### Top N Noisiest Destination Ports

Sort raw events by a numeric field, no aggregation:

```lcql
-1h | * | NEW_TCP4_CONNECTION | event/DESTINATION/PORT > 1000 | event/DESTINATION/IP_ADDRESS as IP event/DESTINATION/PORT as Port ORDER BY(Port desc) LIMIT 100
```

### Top 50 Failed-Logon Source IPs

Sort an aggregated count, descending:

```lcql
-24h | plat == windows | WEL | event/EVENT/System/EventID == "4625" | event/EVENT/EventData/IpAddress as SourceIP COUNT(event) as FailedAttempts GROUP BY(SourceIP) ORDER BY(FailedAttempts desc) LIMIT 50
```

---

## See Also

- [LCQL Overview](index.md)
- [Query Console](query-console-ui.md)
- [Query Limits & Performance](query-limits-and-performance.md)
- [EDR Events](../8-reference/edr-events.md)
