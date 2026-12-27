# SFTP

Output events and detections over SFTP.

- `dest_host`: the ip:port where to send the data to, like `1.2.3.4:22`. The port defaults to 22.
- `dir`: the directory where to output the files on the remote host.
- `username`: the username to log in with.
- `password`: the password to log in with. Set either `password` or `secret_key`. Both can refer to a [secret](../../../7-administration/config-hive/secrets.md) as `hive://secret/<name>`.
- `secret_key`: the SSH private key to authenticate with.
- `sec_per_file`: the number of seconds after which a file is cut and uploaded (default 120, maximum 3600).
- `is_compression`: if set to "true", data will be gzipped before upload.
- `is_indexing`: if set to "true", files are written under a time-based directory structure (`year/month/day/hour/`) instead of flat files with random names. Missing directories are created, `dir` included, so the user needs permission to create them.
- `is_no_sharding`: with `is_indexing`, do not add a shard directory at the root of the files generated.
- `is_json_list`: if set to "true", each file is a JSON list instead of newline-separated JSON.

Example:

```text
dest_host: storage.corp.com
dir: /uploads/
username: storage_user
password: XXXXXXXXXXXX
```

## What's Next

- [Slack](slack.md)
