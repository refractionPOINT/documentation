# Web Path Blocking

The `web_path_deny` action makes the web server on a host refuse requests for the URL path a vulnerable application exposes, or requests that carry a given header. It works on Linux with nginx, OpenResty and Apache, and on Windows with IIS. The sensor writes the rule into the server's own configuration, proves the rule with requests to the server, and takes it out again when the mitigation is removed.

This page covers what the action needs on each platform and where it stops. On Linux the action needs sensor version 5.5.0 or later, and header conditions on nginx and Apache, and custom builds of either, need 5.6.0 or later. On Windows with IIS it needs 5.6.0 or later, and header conditions on IIS need a release newer than 5.6.1. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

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

- A value condition (equals, starts with) is not offered on nginx or Apache. A decoy duplicate header bypassed it on every server tested: Apache and nginx 1.23 and later join duplicates with a comma, older nginx reads only the first, and the application behind still receives the attack's value.
- `name` is 1 to 64 letters, digits and `-`, starting with a letter or digit, compared without regard to case, and distinct in a rule. Refused names are the framing and hop-by-hop headers the server consumes before any rule runs: `Host`, `Content-Length`, `Transfer-Encoding`, `Connection`, `Upgrade`, `TE`, `Trailer`, `Keep-Alive` and `Proxy-Connection`. `present` must be `true`; any other key is refused, and `contains` is refused without `servers: [iis]`.
- With `servers: [iis]` a header condition takes another form, a string the header must hold, and presence cannot be tested. See [Header conditions on IIS](#header-conditions-on-iis).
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

On Windows, `web_path_deny` uses IIS Request Filtering. The sensor adds a **deny URL sequence** to the server configuration. IIS then refuses any request whose URL contains the sequence and answers `404.5`. A rule can instead refuse a request whose header holds a string, answered `404.19` (see [Header conditions on IIS](#header-conditions-on-iis)). IIS reads the change itself: no restart and no application pool recycle.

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
- Every rule is either a `path` with `contains` and nothing else, or a single header condition (see [Header conditions on IIS](#header-conditions-on-iis)). The `probe` is optional. When it is absent, a path rule's `contains` text itself is requested, and a header rule is probed at a path that does not exist.
- A path's `contains` must start with `/`, be 8 to 256 characters of `A-Z a-z 0-9 . _ ~ - / : @ ! , + =`, and have no `//`, no `.` or `..` segment and no `%`. It is compared without regard to case.
- Refused as `action_args_invalid`: `methods`, `query`, `regex`, `exact`, `prefix`, `allow_from`, `app_ports`, a `status` other than 404, a `probe` with a query, and `contains` on a record for another server.

### Header conditions on IIS

A rule for IIS can refuse a request whose header holds a string, on any path. It was added for an exploited HTTP.sys flaw (CVE-2026-145705) that needs a `Range` header asking for two or more pieces of a file. Microsoft offers no workaround short of the update. The only machine-wide switch, turning HTTP/2 and HTTP/3 off, takes effect only after a restart of the HTTP service or a reboot.

A rule that refuses a `Range` header holding a comma refused every multi-range form tested, on Windows Server 2016, 2019 and 2022 over HTTP/1.1 and HTTP/2, and on 2022 also over HTTP/3 and without the update, with no restart. Requests for a single range, and requests with no `Range` header, were served as before. These tests checked that the requests are refused. They did not run an exploit. Install Microsoft's update as soon as you can.

The rule protects only what IIS serves. Other programs that use HTTP.sys (WinRM, AD FS, SQL Server Reporting Services and others) stay exposed on the same host, and a host without IIS answers `not_applicable` even if it needs the update.

```yaml
platforms: [windows]
action:
  type: web_path_deny
  args:
    servers: [iis]
    status: 404
    rules:
      - headers: [{name: Range, contains: ",", probe_value: "bytes=0-0,2-2"}]
```

- With `servers: [iis]`, a header condition is `{name, contains, probe_value}`. `present` is refused: Request Filtering refuses a string in a header and cannot test whether one is there.
- `contains` is 1 to 64 printable ASCII characters, with no space and none of `"` `'` `%` `[` `\` `]`.
- `probe_value` is the value the sensor's check sends the header with. It is required, is 1 to 128 printable ASCII characters with no space at either end, and must hold `contains` (letter case aside): otherwise the check would prove nothing.
- `name` follows the same rules and refused names as on Linux. `User-Agent` and `Accept` are refused too, because the sensor's check sends its own.
- A rule has exactly one header condition and no `path`: Request Filtering cannot require two headers, or a path and a header, together. Two rules are not a substitute: each refuses on its own, so a request that matches either one is refused. A mitigation with two header rules also reports no header blocks (see below). The same header and string twice in one record is refused.
- A rule's own `probe` may carry `headers`, naming its condition's header, to send it at the probe's path.
- Everything refused for IIS above stays refused: `methods`, `query`, `allow_from`, `app_ports` and a status other than 404.

**What it matches.** A request is refused when it carries a header of that name (in any letter case) whose value, without the spaces and tabs around it, holds the string anywhere, in any letter case. One matching header is enough. HTTP.sys answers 400 to a request with two `Range` headers before IIS runs, so a decoy second header cannot hide the value. With a made-up header sent twice, IIS refused the request when either copy held the string (tested on Windows Server 2016 and 2019). How IIS treats two copies of any other standard header has not been measured. Before you write a record for one, test it on your own server. By Microsoft's documentation (we have not tested it), IIS may also refuse a request whose header holds a `%` that is not followed by two hex digits. A valid `Range` header never does, but a cookie or a `Referer` can.

**How the sensor applies it.** For each header rule, the sensor adds one filtering rule at the server level of the IIS configuration, named `zz-limacharlie-mitigation-<id>-r<n>` (the mitigation's id and the rule's position in the record, counted from 0). It scans only that header, never the URL or the query string, and denies only that string. If the server level already has a filtering rule with that name, the sensor refuses (`target_exists`) and writes nothing. Your own filtering rules are left alone. The sensor never locks the entry: a lock can make a site whose `web.config` changes request filtering fail with `500.19`. In tests on Windows Server 2019 and 2022, pages already in HTTP.sys's kernel cache were refused to matching requests too, and no page entered the cache while the rule held.

As with sequences, every site and application must enforce the rule. A site or application whose `web.config` clears the filtering rules, removes this one or changes it does not, so the sensor answers `unsupported` (`enforcement_unavailable`), names it and undoes the change.

**How the sensor verifies it.** The probe is a `GET` for a path that does not exist, sent with the header set to `probe_value`. It passes when the answer is 404 and is proven to be Request Filtering's `404.19`: the body carries `404.19`, or the site's W3C log line for that request has status `404` and substatus `19`. Otherwise the rules for sequences apply: a 404 that proves neither is unprobed (`substatus_unknown`), and on a running IIS where nothing could be proven, the change is undone (`web_probe_unavailable`).

**Blocks, in use and monitor mode.** The W3C log does not record request headers.

- **Blocks are inferred.** A W3C line answered `404.19` is reported as a [`mitigation.blocked` event](events.md) with `kind: web_path`, `server: iis` and `headers: "inferred"`, but only when the mitigation has exactly one header rule and neither the server level nor any site or application had another filtering rule when the sensor last read them. Otherwise IIS's substatus cannot tell whose rule refused the request: the line is not reported, and the status shows `block_reporting: partial`. A site or application whose configuration could not be read counts as having another filtering rule. Two mitigations with header rules on one host also hide each other's blocks.
- **In use** is `unknown` for a header rule. IIS answers `206` to a `Range` request whether it asked for one piece or several. So `when_in_use: skip` never holds a header rule back: read the record's `breaks` text before you approve it.
- **Monitor mode** is not available for a header rule (`monitor_unsupported`), as on Linux.

Drift and removal work as for sequences. Removal deletes the filtering rule with its header and string in one step. A sensor that predates header conditions on IIS refuses the rule, and the proposal shows that the sensor is too old: nothing is applied halfway.

**What it breaks.** For `Range`, downloads that ask for several pieces of a file at once (some PDF viewers and download managers) get an error and must fall back to one piece or the whole file. Ordinary pages and single-piece resumes keep working.

### What IIS needs

IIS is present when the World Wide Web Publishing service (`W3SVC`) exists. A host without it answers `not_applicable`. When IIS is there but cannot take the rule, the sensor answers `unsupported` and says which of these is missing:

- `appcmd.exe` in the IIS directory.
- IIS 10 or later (Windows Server 2016 or later).
- The Request Filtering feature.

A stopped IIS is written and checked, but not probed: the reply carries the warning `server_not_running`, and the host is not probed later either, until the mitigation is applied again while IIS runs.

### How the sensor applies it

For each path rule, the sensor adds the sequence to the server level of the IIS configuration with `appcmd.exe`. If the server level already has the same sequence, the sensor refuses (`target_exists`) and writes nothing: that entry is yours, and removing the mitigation would remove it. If one write fails, the sensor undoes the ones already made.

After the writes, the sensor checks every site and every application. A site or application whose own `web.config` clears or removes a sequence does not enforce the rule. The sensor does not rewrite a site's configuration, so it answers `unsupported`, names the site, and undoes the change. Fix the site's `web.config`, or leave the host out of the mitigation.

### How the sensor verifies it

The sensor sends requests to the site bindings on the host (HTTP and HTTPS, on `127.0.0.1`, or `::1` when only an IPv6 address is bound, with the binding's host name as the `Host` header and the TLS server name). First it checks that a binding answers a request for a path that does not exist. Then it requests each rule's probe. A probe passes when the answer is 404 **and** it is proven to be Request Filtering's `404.5`:

- the body of the answer carries IIS's request-filtering error text (IIS shows its detailed error page to local clients by default), or
- when the site uses custom error pages, the site's W3C log line for that request has status `404` and substatus `5`.

A 404 that proves neither is reported as unprobed (`substatus_unknown`). Any other status fails the apply and undoes it (`web_path_not_denied`). At least one probe must pass. On a running IIS: if no binding can be probed, or every probe answered 404 but none could be proven to be `404.5` (custom error pages and no readable W3C log), the sensor undoes the change and answers `unsupported` (`web_probe_unavailable`), naming the bindings: on a running IIS it never reports a block it could not see. The sensor sends at most 48 requests, within 10 seconds.

For header rules, see [Header conditions on IIS](#header-conditions-on-iis).

### Blocks, in-use checks and monitor mode

All three read the W3C logs of each site: the log directory the site is set to, or the central W3C log when IIS uses one. Only the W3C format is read, and the log needs these fields: `date`, `time`, `cs-method`, `cs-uri-stem`, `sc-status`, `sc-substatus` and `c-ip`. A log without them is not read, and the status shows `block_reporting: partial` or `none`.

- **Blocks.** For a path rule, a request answered `404.5` for a path the rule matches is reported as a [`mitigation.blocked` event](events.md) with `kind: web_path` and `server: iis`. HTTP.sys writes its logs in buffers, so blocks arrive **within about two minutes**.
- **In use.** A request that a path rule matches and that was answered 200 to 399 counts as in use, as on Linux.
- **Monitor mode.** `web_path_deny` for IIS can run in [monitor mode](monitor.md) when no rule has a header condition. The sensor writes nothing to IIS and reads these logs for the requests that would have been refused.

### Drift and removal

The sensor checks the IIS configuration file and the `web.config` of each site and application for changes on its regular checks. When one changed, it reads the effective configuration of the sites and applications as they are now (including ones added after the mitigation), and a sequence that is missing anywhere is reported as drift. Removal deletes the sequences the sensor added and no others, then, on a running IIS, waits (up to 15 seconds) until IIS stops answering `404.5` (or `404.19` for a header rule) for the probes before it reports the removal. If IIS still answers `404.5` or `404.19` after 15 seconds, the removal is still reported as done (the configuration is restored) and its evidence says `still_denied: true`: IIS serves the change a little later. A sequence that is already gone is reported, not treated as an error. The mitigation survives a reboot and is removed when the sensor is uninstalled.

### Limits on IIS

- Path rules are fixed sequences, and header rules are fixed strings in one header. There are no method, query-string or client conditions, and no patterns.
- A sequence matches anywhere in the URL. `/admin/Sync/Handler.asmx` also matches that text inside a longer path, such as under another prefix, so a feature of another application at that path stops working too. A record's `breaks` text says so.
- A sequence must be at least 8 characters, so that it cannot deny far more than one application.
- A `web.config` in a folder below an application that removes the sequence is found only when a probe requests that folder.
- Blocks are reported from the W3C logs, within about two minutes.
- Windows Server 2016 and later, with Request Filtering installed.
- A header condition refuses its string anywhere in that header's value, on every path and method of every site on the host.
- Of the standard headers, only `Range` has been measured for header conditions (HTTP/3 on Windows Server 2022 only). Windows Server 2025 has not been measured, nor how real clients react to a refused multi-range request.
- Programs that use HTTP.sys without IIS (WinRM, AD FS, SQL Server Reporting Services and others) are not covered by a header condition.
- A `web.config` in a folder below an application that removes the header rule is found only when a probe requests that folder.
- Blocks of a header rule are inferred from substatus 19, and are not reported while the server, a site or an application has another filtering rule. A filtering rule in a folder's own `web.config` is not seen, and its refusals would be reported as this mitigation's.

## Limits that apply to every server

- A path rule judges the path as the server decodes it. An application that decodes it differently, or that is reached on its own port, may still be reached. `app_ports` shows the second case.
- A query condition (Linux) sees the query string, never the body of a request.
- A header condition on nginx or Apache tests presence with a non-empty value only. On IIS it tests for a string in the header's value. Neither can be monitored, and their blocks are inferred.
- A stopped server in a custom location, and a server in a container, are not covered.
- A mitigation closes one known way in. It is not a patch.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
