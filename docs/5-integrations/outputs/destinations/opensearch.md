# OpenSearch

Output events and detections to [OpenSearch](https://opensearch.org/).

- `addresses`: the IPs or DNS where to send the data to, separated by commas.
- `index`: the index name to send data to. It cannot use the `pivot` and `pivots` template functions.
- `username`: user name if using username/password auth
- `password`: password if using username/password auth
- `sec_per_file`: the number of seconds after which a batch is cut and sent (default 120, maximum 3600).

Example:

```text
addresses: https://1.2.3.4:9200, https://elastic.mydomain.com:9200
username: some
password: pass1234
index: limacharlie-events
```

## Related articles

- [Elastic](elastic.md)
- [ASW](scp.md)
