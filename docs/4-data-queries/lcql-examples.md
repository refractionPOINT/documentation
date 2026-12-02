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
    In the Search API, the CLI, and the Query Console, the explicit range (the picker, `startTime` / `endTime`, or `--start` / `--end`) always wins: any time prefix written into the query string is stripped and replaced. The examples on this page include the leading time component (`-24h |`) because they are written as raw LCQL, where the time range is the first component of the query string.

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
-12h | plat == windows | WEL | event/EVENT/System/EventID == "4624" and event/EVENT/EventData/LogonType == "9" and event/EVENT/EventData/AuthenticationPackageName == "Negotiate" and event/EVENT/EventData/LogonProcess == "seclogo" | event/EVENT/EventData/TargetUserName as User event/EVENT/EventData/IpAddress as SrcIP routing/hostname as Host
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
-1h | * | NETWORK_CONNECTIONS | event/PORT > 1024
```

### IP address and CIDR

- Match a CIDR range: `event/IP_ADDRESS cidr "10.0.0.0/8"`
- Public vs private address: `event/IP_ADDRESS is public address` (also `is private address`)

Example - outbound connections to public IPs on high ports:

```lcql
-1h | * | NETWORK_CONNECTIONS | event/IP_ADDRESS is public address and event/PORT > 1024 | event/IP_ADDRESS as IP event/PORT as Port routing/hostname as Host
```

### Field existence

`exists` matches events where a field is present, regardless of value:

```lcql
-1h | plat == windows | NEW_PROCESS | event/PARENT/FILE_PATH exists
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

### Target specific sensors

The sensor field accepts `*` (whole org), a [Sensor Selector](../8-reference/sensor-selector-expressions.md) expression, or a space-separated list of sensor IDs:

```lcql
-1h | 1a2b3c4d-1111-2222-3333-444455556666 5f6e7d8c-9999-8888-7777-666655554444 | NEW_PROCESS | event/FILE_PATH ends with ".exe"
```

!!! note "Aggregation functions"
    LCQL provides these aggregation functions: `COUNT(...)` (number of matching rows), `COUNT_UNIQUE(...)` (number of distinct values of a field), and `SUM_UNIQUE(...)` and `AVG_UNIQUE(...)` (sum and average of the distinct numeric values of a field, see [Sums and Averages of Distinct Values](#sums-and-averages-of-distinct-values)).

    - Do not wrap a field in `COUNT_UNIQUE` that is also a `GROUP BY` key - the result is always 1.
    - Avoid `GROUP BY` on high-cardinality fields (for example a full command line, a file hash, or a raw timestamp). It produces a very large number of groups, is inefficient, and rarely yields useful insight - group by a coarser field instead.

---

## Sums and Averages of Distinct Values

`SUM_UNIQUE(<field>)` adds up the **distinct** numeric values of a field, each value once, and `AVG_UNIQUE(<field>)` is that sum divided by how many distinct values there are. They are SQL's `SUM(DISTINCT x)` and `AVG(DISTINCT x)`. Give each an alias with `AS`, use them with or without `GROUP BY`, sort on their alias with `ORDER BY`, and mix them with the other aggregations in the same projection. The keywords are case-insensitive (`SUM_UNIQUE`, `sum_unique`).

### Sample Events

The examples below use 10 events from a flow log ingested through an adapter, with the event type `flow`. Each records the host that sent data (`routing/hostname`) and how many bytes it sent (`event/bytes_sent`). The log collector delivered some records twice, so the same transfer appears more than once:

| #  | `routing/hostname` | `event/bytes_sent`   |
|----|--------------------|----------------------|
| 1  | web-01             | 1200                 |
| 2  | web-01             | 1200                 |
| 3  | web-01             | 800                  |
| 4  | web-01             | `"800"` (text)       |
| 5  | web-01             | *(missing)*          |
| 6  | db-02              | 4096                 |
| 7  | db-02              | 4096.0               |
| 8  | db-02              | 2048.5               |
| 9  | db-02              | `[512, 4096]` (array) |
| 10 | printer-03         | `null`               |

### Per Host

```lcql
-1h | * | flow | * | routing/hostname as host COUNT(event) as records SUM_UNIQUE(event/bytes_sent) as distinct_sent AVG_UNIQUE(event/bytes_sent) as avg_distinct GROUP BY(host) ORDER BY(host)
```

| host       | records | distinct_sent |       avg_distinct |
|------------|---------|---------------|--------------------|
| db-02      |       4 |        6656.5 | 2218.8333333333335 |
| printer-03 |       1 |             0 |               null |
| web-01     |       5 |          2000 |               1000 |

- web-01's distinct values are 1200 and 800: event 2 repeats event 1, event 4's `"800"` is text and is skipped, and event 5 has no value. Its sum is 2000 and its average 2000 / 2 = 1000.
- db-02's distinct values are 4096, 2048.5 and 512. Event 7's `4096.0` is the same number as event 6's `4096`, and so is the second element of event 9's array, so 4096 counts once. The sum is 6656.5 and the average 6656.5 / 3.
- printer-03 has no numeric value: `SUM_UNIQUE` reports `0` and `AVG_UNIQUE` reports `null`.

### Across All Events

Without `GROUP BY`, the distinct values are taken across all matching events. 4096 appears on db-02 three times but counts once, so the five distinct values are 1200, 800, 4096, 2048.5 and 512:

```lcql
-1h | * | flow | * | COUNT(event) as records SUM_UNIQUE(event/bytes_sent) as distinct_sent AVG_UNIQUE(event/bytes_sent) as avg_distinct
```

| records | distinct_sent | avg_distinct |
|---------|---------------|--------------|
|      10 |        8656.5 |       1731.3 |

Distinct means distinct **values**, not distinct events: two different transfers of exactly 1200 bytes also count once. `SUM_UNIQUE` removes repeated values, so use it when a repeated value is a repeat of the same fact, such as a duplicated record or the same file size reported for one file by several events.

### How `SUM_UNIQUE` and `AVG_UNIQUE` Treat Values

- **Values are compared as numbers.** `1`, `1.0` and `1.00` are one value, and so are `0` and `-0`. Two numbers are the same value only when they are exactly equal: a large integer and a floating-point number that is close to it but not equal stay two values.
- **Only JSON numbers are used.** Events where the field is missing, `null`, a boolean, a string or an object are skipped. A number stored as text, such as `"800"`, is skipped like any other string.
- **Arrays contribute their elements, one level deep.** Nested arrays and objects inside an array are skipped.
- **A group with no numeric values reports `0` for `SUM_UNIQUE` and `null` for `AVG_UNIQUE`.**
- **The results are exact.** The distinct values are added up exactly and the result is rounded once, so it does not depend on the order the events were read in and does not vary between runs. An integer result is returned as an integer when it fits a 64-bit integer; `AVG_UNIQUE` is always a floating-point number.
- **A result that is not a finite number is returned as `null`**, for example a sum that overflows.
- **Output names must be unique.** Give each aggregation its own name with `AS` when two would otherwise share one, for example `COUNT_UNIQUE(event/bytes_sent) as n SUM_UNIQUE(event/bytes_sent) as s`.
- **`COUNT_UNIQUE` compares text, not numbers.** On the same field it can differ from the number of values `SUM_UNIQUE` adds up: it counts `1` and `1.0` as two values, and a missing or `null` value as one more.
- **Combining time windows:** `SUM_UNIQUE` and `AVG_UNIQUE` results from separate time ranges cannot be added or averaged together, because a value seen in two windows would count twice.
- **Every distinct value is kept while the query runs**, as for `COUNT_UNIQUE`, so the same guidance on the number of distinct values applies (see [Aggregation Limits](query-limits-and-performance.md#aggregation-limits)).
- Like the other aggregations, they have to scan the whole time range before they return, so results are not paginated (see [Query Types](query-limits-and-performance.md#query-types)).

---

## Sorting and Limiting Results

The projection clause supports `ORDER BY(...)` for sorting and `LIMIT N` for capping the result set. These are evaluated after aggregation, so they apply to both raw projections and `GROUP BY` summaries.

### ORDER BY Syntax

```text
ORDER BY(<field> [asc|desc])
ORDER BY(<field>)                       # direction omitted; defaults to ascending
```

The parentheses are mandatory - they delimit the operator's arguments inside the space-delimited projection clause. Direction keywords are case-insensitive but the canonical form is lowercase `asc` / `desc`. Sort keys may reference either raw selectors (e.g. `event/PORT`) or projection aliases (e.g. `Port`).

!!! note
    `ORDER BY` currently sorts on a single key. Multi-key sort expressions are not supported by the backend at this time.

### LIMIT Syntax

```text
LIMIT <N>
```

`LIMIT` caps the number of rows returned. It appears at the end of the projection clause, after any `ORDER BY`.

### Top N Noisiest Destination Ports

Sort raw events by a numeric field, no aggregation:

```lcql
-1h | * | NETWORK_CONNECTIONS | event/PORT > 1000 | event/IP_ADDRESS as IP event/PORT as Port ORDER BY(Port desc) LIMIT 100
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
