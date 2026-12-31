# Query with CLI

The `limacharlie` CLI runs LCQL queries with its `limacharlie search` commands. Install it with `pip install limacharlie`.

## Query Format

A query has these parts, separated by `|`:

1. The sensors whose data is queried, like `plat == windows`, in the [sensor selector](../8-reference/sensor-selector-expressions.md) grammar. Use `*` for all sensors.
2. The events to query, separated by spaces, like `NEW_PROCESS DNS_REQUEST`. Use `*` for all events.
3. The filter. Use `*` to keep every event.
4. The projection (optional).

Set the time range with `--start` and `--end`, in Unix epoch seconds.

## Run a Query

```bash
START=$(date -d '3 hours ago' +%s)
END=$(date +%s)

limacharlie search run \
  --query "* | DNS_REQUEST | event/DOMAIN_NAME contains 'google' | event/DOMAIN_NAME as domain COUNT_UNIQUE(routing/sid) as count GROUP BY(domain)" \
  --start "$START" --end "$END"
```

The command fetches all the pages of results. Useful options:

- `--limit` sets the maximum number of results.
- `--stream` selects the data to search: `event`, `detection` or `audit`.
- `--output` sets the format: `json`, `jsonl`, `yaml`, `toon`, `csv` or `table`.
- `--expand` shows each event as a full JSON block.
- `--checkpoint <file>` saves the results to a file as they arrive. If the search is interrupted, continue it with `limacharlie search run --resume --checkpoint <file>`.

`SUM` adds up a numeric field, for example the total size of the files requested from each host:

```lcql
* | FILE_GET_REP | * | routing/hostname as host SUM(event/FILE_SIZE) as bytes GROUP BY(host) ORDER BY(bytes desc)
```

`AVG`, `MIN` and `MAX` work the same way, for example the average and largest file size requested from each host:

```lcql
* | FILE_GET_REP | * | routing/hostname as host AVG(event/FILE_SIZE) as avg_size MAX(event/FILE_SIZE) as max_size GROUP BY(host) ORDER BY(max_size desc)
```

## Validate and Estimate

Check a query without running it:

```bash
limacharlie search validate --query "* | NEW_PROCESS | event/COMMAND_LINE contains 'powershell'"
```

Get an approximate worst-case cost for a query over a time range, without running it:

```bash
limacharlie search estimate \
  --query "* | NEW_PROCESS | event/COMMAND_LINE contains 'powershell'" \
  --start "$START" --end "$END"
```
