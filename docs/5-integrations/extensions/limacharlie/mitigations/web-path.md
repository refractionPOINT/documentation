# Web Path Blocking

The `web_path_deny` action makes the web server on a host refuse requests for the URL path a vulnerable application exposes. It works on Linux with nginx, OpenResty and Apache, and on Windows with IIS. The sensor writes the rule into the server's own configuration, proves the rule with requests to the server, and takes it out again when the mitigation is removed.

This page covers what the action needs on each platform and where it stops. On Linux the action needs sensor version 5.5.0 or later, and header conditions and custom nginx or Apache builds need 5.6.0 or later. On Windows with IIS it needs 5.6.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record on Linux

```yaml
platforms: [linux]
action:
  type: web_path_deny
  args:
    servers: [nginx, apache]        # optional, absent means both
    status: 403                     # optional, 403 (default) or 404
    rules:                          # 1 to 16; a request that any rule matches is refused
      - path: {exact: /api/internal/run_script}   # or prefix, or regex (a regex needs a probe)
        methods: [POST]             # optional
    allow_from: [10.0.0.0/8]        # optional: clients inside are not refused
    app_ports: [{proto: tcp, port: 4000}]   # optional: the application's own port
```

A rule matches the path as the server decoded it, without regard to case. A rule can also name request methods. It can name fields of the query string with `query`, but [those conditions are paused](#query-conditions-are-paused). The server answers with the record's status and the text `LimaCharlie mitigation <id>: blocked`.

Before the sensor reports the mitigation as applied, it sends a request for each rule to every listener of the server and checks for that answer. If the answer is different, it undoes the change and reports `web_path_not_denied`. These requests have no body and carry the user agent `LimaCharlie-mitigation-verify`. If the rule did not hold, the application receives the request, so check a record's `breaks` text before you approve it.

With `app_ports`, the sensor also checks whether the application listens on an address other than loopback. A server rule cannot cover requests that go around the server, so such a host is `applied` but is not counted as mitigated until the application listens on loopback only.

The limits for nginx and Apache:

- A record holds 1 to 16 rules.
- A path is 1 to 256 characters and starts with `/`. It holds letters, digits and `. _ ~ - / : @ ! , + =`. It holds no `%`, no `//` and no `.` or `..` segment.
- A `regex` starts with `/` and may end with `$`. It may use character classes that are not negated, up to 8 groups that are not nested, and up to 16 of the quantifiers `?`, `*` and `+`, none of them after a group or a `/`. It takes no escapes, and it needs a `probe`.
- `methods` is any of `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE` and `OPTIONS`.
- `app_ports` is up to 8 ports. `allow_from` is up to 32 networks, and none may contain `127.0.0.2` or `::1`, which the sensor sends its own test requests from.

## Query conditions are paused

Query conditions exist only in records for Linux. LimaCharlie does not currently apply a record that has one in any of its rules, in enforce or in monitor mode. Use a rule on the path instead, narrowed with `methods` or `headers` if needed, or patch the application.

- `propose`, `approve` and `promote` refuse the record with the code `query_condition_paused`. Automatic proposals leave its hosts out with the same reason.
- The record stays valid: `validate` accepts it and returns a `query_condition_paused` warning. Audits still work, because they change nothing on the host.
- A host that already has such a mitigation keeps it until it expires, the host is patched or someone removes it. A host that was monitoring one keeps monitoring.
- The catalog no longer includes the four records that used a query condition: `wordpress-batch-web-deny-cve-2026-60137`, `wordpress-batch-web-deny-cve-2026-63030`, `joomla-jce-profiles-import-web-deny` and `owncloud-presigned-url-web-deny`. A copy you installed stays in your organization, and proposing it is refused.

## Header conditions (Linux)

A rule can also require request headers. This narrows a path rule to the requests an exploit sends: a method plus a header the exploit needs, for example a `PUT` with a `Content-Range` header.

```yaml
platforms: [linux]
action:
  type: web_path_deny
  args:
    servers: [nginx, apache]
    rules:
      - methods: [PUT]
        headers:                          # 1 to 4 conditions, all must hold
          - {name: Content-Range, present: true}
```

A rule may now hold any of `path`, `query` and `headers`, and needs at least one. A condition is **presence only**: the request carries that header with a non-empty value. The value `0` counts as present.

- A value condition (equals, starts with) is not offered. A decoy duplicate header bypassed it on every server tested: Apache and nginx 1.23 and later join duplicates with a comma, older nginx reads only the first, and the application behind still receives the attack's value.
- `name` is 1 to 64 letters, digits and `-`, starting with a letter or digit, compared without regard to case, and distinct in a rule. Refused names are the framing and hop-by-hop headers the server consumes before any rule runs: `Host`, `Content-Length`, `Transfer-Encoding`, `Connection`, `Upgrade`, `TE`, `Trailer`, `Keep-Alive` and `Proxy-Connection`. `present` must be `true`; any other key is refused.
- `headers` is refused on a Windows record or with `servers: [iis]`: Request Filtering has no header condition of this kind.
- **Underscores.** Stock nginx drops a header whose name has `_`, so it never reaches the application. Apache forwards the `_` spelling to a proxied application as another header and does not match it. A proxied application that maps both spellings to one name could still receive it.

The sensor probes a header rule by sending each condition's header with a test value. A rule with headers only is probed at a path that does not exist, with those headers. A rule's own `probe` may carry `headers` (a list of names).

**Header rules cannot be monitored.** Access logs carry no request headers, so a would-block cannot be judged. A record with such a rule asks for `enforce` and a monitor request is answered `monitor_unsupported`.

**Blocks are inferred.** The access-log reader cannot see a header either. Where the log records the response body size, a line counts as a block of a header-only rule when its status is the record's, the rule's other conditions match, and its logged size equals the length of the sensor's refusal text. The event carries `headers: "inferred"`. Where the log has no body size (Debian's and Ubuntu's Apache combined format logs the size with headers, which moves with keep-alive), a line that matches the path, method and query is reported with `headers: "not_logged"`, a rule with headers only is not reported, and that server's `block_reporting` is `partial`. A `HEAD` request is never reported for a header rule.

**In use.** A request in the last 7 days that matches the rule's other conditions with a 2xx or 3xx status makes the answer `unknown` for a rule with headers, since the header part cannot be judged.

A sensor that predates header conditions refuses the rule, and the proposal shows that the sensor is too old.

## Which Linux servers are covered

The sensor finds the server from the process that is running, not from a list of install paths. These are covered:

- Distribution packages of nginx and Apache (`httpd`, `apache2`).
- OpenResty.
- Servers built from source and installed under `/usr/local`, `/opt` or another directory.
- Servers started by a hosting panel or by a unit with any name.
- Servers started with a configuration file of their own (`nginx -c`, `httpd -f`), with their other layout options (`-p`, `-g`, `-d`, `-D`, `-C`).

For these, the sensor runs the server's own binary with the options the running server was started with, to test the configuration before and after the change and to list its files.

A host is covered when all of these hold:

- **One running instance per server type.** Two nginx masters, or two Apache masters, are two separate servers. The sensor serves one, so it answers `unsupported` and names each process and its main configuration file. Nothing is written.
- **The configuration directory is trusted.** The directory of the main configuration file must be at least two levels deep (`/etc/x`, `/opt/x`, `/usr/local/openresty/nginx/conf`), and it and each parent directory must be owned by root and not writable by group or others. It must not be under `/tmp`, `/var/tmp`, `/dev/shm`, `/proc`, `/sys`, `/run` or `/home`. Otherwise the sensor answers `unsupported` and names the directory and the reason.
- **The files it edits are plain.** Every file the sensor edits must be a regular file owned by root, with one link and no more than 1 MiB. A file outside the configuration directory that would need an edit is refused.
- **The running binary is on disk.** If the server was upgraded and the process still runs the replaced binary, the sensor answers `unsupported` ("the running binary was replaced") until the server restarts.

A server that is stopped is found only if it is a packaged one. A stopped server in a custom location is not seen.

### Servers in containers

A server that runs in a container is not edited. The sensor edits only servers on the host, and it answers `unsupported` ("nginx runs in a container"). It does not answer "not applicable", because the container may serve the path. The host is not counted as mitigated.

### What the sensor writes

| Server | Where the rule goes |
| --- | --- |
| nginx and OpenResty | A drop-in file in a `limacharlie-mitigation/` directory inside the configuration directory, included by two lines after each `server {` line in the files `nginx -T` lists. A rule with `allow_from` also needs exactly one line `http {` in those files. |
| Apache | A drop-in file in a `limacharlie-mitigation/` directory inside the configuration directory, included at the end of the main file. |

On packaged servers the drop-in goes where the distribution already looks for one (`/etc/nginx/limacharlie-mitigation/`, `conf-enabled/`, `conf.d/`). The sensor reloads the server through its systemd unit when the unit has a reload command, and with a signal to the master process otherwise. Removing the mitigation puts every edited file back as it was.

### Where blocks are read from

The sensor reads access logs to count blocks, to show which requests reached the path before the mitigation, and to run [monitor mode](monitor.md). Besides the server's stock log directories, it reads the logs the configuration names:

- nginx: `access_log` lines whose first argument is an absolute path, with no variable in it. `off` and `syslog:` are skipped.
- Apache: `CustomLog` lines whose path has no `%{` and is not a pipe. A relative path is relative to the server root.

Each must be a regular file. The sensor reads at most 8 log files per server, the server's own directories first. The formats read are combined, common, and combined followed by more quoted fields. Blocks arrive within about a minute as [`mitigation.blocked` events](events.md) with `kind: web_path`.

When a log cannot be read or is in another format, the status says `block_reporting: partial` or `none` for that server. That does not change whether the host is mitigated.

## IIS on Windows

On Windows, `web_path_deny` uses IIS Request Filtering. The sensor adds a **deny URL sequence** to the server configuration. IIS then refuses any request whose URL contains the sequence and answers `404.5`. IIS reads the change itself: no restart and no application pool recycle.

### A record for IIS

```yaml
platforms: [windows]
action:
  type: web_path_deny
  args:
    servers: [iis]                  # required on Windows, and alone
    status: 404                     # required on Windows; IIS answers 404.5
    rules:
      - path: {contains: /admin/Sync/Handler.asmx}
        probe: {path: /admin/Sync/Handler.asmx}   # optional
```

- A Windows record must say `servers: [iis]`, and a Linux record must not name `iis`. The engine sends `servers` as written and never fills it in.
- Every rule is a `path` with `contains` and nothing else. The `probe` is optional. When it is absent, the `contains` text itself is requested.
- `contains` must start with `/`, be 8 to 256 characters of `A-Z a-z 0-9 . _ ~ - / : @ ! , + =`, and have no `//`, no `.` or `..` segment and no `%`. It is compared without regard to case.
- Refused as `action_args_invalid`: `methods`, `query`, `regex`, `exact`, `prefix`, `allow_from`, `app_ports`, a `status` other than 404, a `probe` with a query, and `contains` on a record for another server.

### What IIS needs

IIS is present when the World Wide Web Publishing service (`W3SVC`) exists. A host without it answers `not_applicable`. When IIS is there but cannot take the rule, the sensor answers `unsupported` and says which of these is missing:

- `appcmd.exe` in the IIS directory.
- IIS 10 or later (Windows Server 2016 or later).
- The Request Filtering feature.

A stopped IIS is written and checked, but not probed: the reply carries the warning `server_not_running`, and the host is not probed later either, until the mitigation is applied again while IIS runs.

### How the sensor applies it

For each rule, the sensor adds the sequence to the server level of the IIS configuration with `appcmd.exe`. If the server level already has the same sequence, the sensor refuses (`target_exists`) and writes nothing: that entry is yours, and removing the mitigation would remove it. If one write fails, the sensor undoes the ones already made.

After the writes, the sensor checks every site and every application. A site or application whose own `web.config` clears or removes a sequence does not enforce the rule. The sensor does not rewrite a site's configuration, so it answers `unsupported`, names the site, and undoes the change. Fix the site's `web.config`, or leave the host out of the mitigation.

### How the sensor verifies it

The sensor sends requests to the site bindings on the host (HTTP and HTTPS, on `127.0.0.1`, or `::1` when only an IPv6 address is bound, with the binding's host name as the `Host` header and the TLS server name). First it checks that a binding answers a request for a path that does not exist. Then it requests each rule's probe. A probe passes when the answer is 404 **and** it is proven to be Request Filtering's `404.5`:

- the body of the answer carries IIS's request-filtering error text (IIS shows its detailed error page to local clients by default), or
- when the site uses custom error pages, the site's W3C log line for that request has status `404` and substatus `5`.

A 404 that proves neither is reported as unprobed (`substatus_unknown`). Any other status fails the apply and undoes it (`web_path_not_denied`). At least one probe must pass. On a running IIS: if no binding can be probed, or every probe answered 404 but none could be proven to be `404.5` (custom error pages and no readable W3C log), the sensor undoes the change and answers `unsupported` (`web_probe_unavailable`), naming the bindings: on a running IIS it never reports a block it could not see. The sensor sends at most 48 requests, within 10 seconds.

### Blocks, in-use checks and monitor mode

All three read the W3C logs of each site: the log directory the site is set to, or the central W3C log when IIS uses one. Only the W3C format is read, and the log needs these fields: `date`, `time`, `cs-method`, `cs-uri-stem`, `sc-status`, `sc-substatus` and `c-ip`. A log without them is not read, and the status shows `block_reporting: partial` or `none`.

- **Blocks.** A request answered `404.5` for a path a rule matches is reported as a [`mitigation.blocked` event](events.md) with `kind: web_path` and `server: iis`. HTTP.sys writes its logs in buffers, so blocks arrive **within about two minutes**.
- **In use.** A request that a rule matches and that was answered 200 to 399 counts as in use, as on Linux.
- **Monitor mode.** `web_path_deny` for IIS can run in [monitor mode](monitor.md). The sensor writes nothing to IIS and reads these logs for the requests that would have been refused.

### Drift and removal

The sensor checks the IIS configuration file and the `web.config` of each site and application for changes on its regular checks. When one changed, it reads the effective configuration of the sites and applications as they are now (including ones added after the mitigation), and a sequence that is missing anywhere is reported as drift. Removal deletes the sequences the sensor added and no others, then, on a running IIS, waits (up to 15 seconds) until IIS stops answering `404.5` for the probes before it reports the removal. If IIS still answers `404.5` after 15 seconds, the removal is still reported as done (the configuration is restored) and its evidence says `still_denied: true`: IIS serves the change a little later. A sequence that is already gone is reported, not treated as an error. The mitigation survives a reboot and is removed when the sensor is uninstalled.

### Limits on IIS

- Rules are fixed sequences. There are no method, query-string or client conditions, and no patterns.
- A sequence matches anywhere in the URL. `/admin/Sync/Handler.asmx` also matches that text inside a longer path, such as under another prefix, so a feature of another application at that path stops working too. A record's `breaks` text says so.
- A sequence must be at least 8 characters, so that it cannot deny far more than one application.
- A `web.config` in a folder below an application that removes the sequence is found only when a probe requests that folder.
- Blocks are reported from the W3C logs, within about two minutes.
- Windows Server 2016 and later, with Request Filtering installed.

## Limits that apply to every server

- A server rule judges the path as the server decodes it. An application that decodes it differently, or that is reached on its own port, may still be reached. `app_ports` shows the second case.
- A query condition (Linux) sees the query string, never the body of a request.
- A header condition (Linux) tests presence with a non-empty value only. It cannot be monitored, and its blocks are inferred from the logged body size.
- A stopped server in a custom location, and a server in a container, are not covered.
- A mitigation closes one known path. It is not a patch.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
