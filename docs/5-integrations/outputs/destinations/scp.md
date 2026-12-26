# SCP

Output events and detections over SCP (SSH file transfer).

- `dest_host`: the ip:port where to send the data to, like `1.2.3.4:22`. The port defaults to 22.
- `dir`: the directory where to output the files on the remote host.
- `username`: the SSH username to log in with.
- `password`: the password to log in with. Set either `password` or `secret_key`.
- `secret_key`: the SSH private key to authenticate with. It can refer to a [secret](../../../7-administration/config-hive/secrets.md) as `hive://secret/<name>`. `password` cannot.
- `sec_per_file`: the number of seconds after which a file is cut and uploaded (default 120, maximum 3600).
- `is_json_list`: if set to "true", each file is a JSON list instead of newline-separated JSON.

Example:

```text
dest_host: storage.corp.com
dir: /uploads/
username: storage_user
password: XXXXXXXXXXXX
```
