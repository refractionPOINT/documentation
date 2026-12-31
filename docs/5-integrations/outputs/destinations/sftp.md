# SFTP

Output events and detections over SFTP.

- `dest_host`: the ip:port where to send the data to, like `1.2.3.4:22`.
- `dir`: the directory where to output the files on the remote host.
- `username`: the username to log in with.
- `password`: optional password to use to login with.
- `secret_key`: the optional SSH private key to authenticate with.
- `sec_per_file`: the number of seconds after which a file is cut and uploaded (default 120, maximum 3600).
- `is_compression`: if set to "true", data will be gzipped before upload.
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
