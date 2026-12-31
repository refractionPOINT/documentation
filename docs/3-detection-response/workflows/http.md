---
description: Call an outside HTTPS service from a workflow, with a credential kept in Secrets, hosts the policy lists, and a clear rule for a send whose outcome is unknown.
---

# HTTP to outside services

An MSSP's tenants use their own ticket systems, chat tools and in-house
services. `http.get@1`, `http.query@1` and `http.send@1` let one workflow
read from and write to them, with the credential of each tenant kept in that tenant's
[Secrets](../../7-administration/config-hive/secrets.md). The workflow code
names only a connection alias. Each organization maps it to its own host and
credential, and its policy lists the hosts the workflow may reach.

## Example: comment on a ticket

The workflow reads a ticket, then adds a comment to it:

```python
from limacharlie.workflow import workflow


@workflow
async def main(w, event):
    ticket = await w.read("get_ticket", "ticket",
                          args={"path": "/v2/tickets/{id}", "params": {"id": event["ticket"]}},
                          timeout_s=300)
    sent = await w.effect("add_comment", "http.send@1", connection="tickets", target=event["ticket"],
                          args={"method": "POST", "path": "/v2/tickets/{id}/comments",
                                "params": {"id": event["ticket"]},
                                "json": {"text": "LimaCharlie isolated the host."}},
                          operation_key=event["detect_id"], timeout_s=300)
    return {"before": ticket.get("status", 0), "status": sent.get("status", 0)}
```

The steps have five minutes, although one call takes 30 seconds at most. A
service that limits its callers can [ask to wait](#when-the-service-says-429),
often for a minute, and the wait counts in `timeout_s`.

```toml
effects = ["http.send@1"]

[connections.tickets]
adapter = "http@1"
operations = ["http.get@1", "http.send@1"]

[reads.ticket]
operation = "http.get@1"
binding = "tickets"
projection = ["/json", "/status"]
max_calls = 1
```

When an answer contains the connection's credential, Workflows withholds the
whole body and sets `omitted: withheld`. A step of the flow that reads a field
of `json` then fails, and its `detail` says why. Test services that echo the
request back, such as httpbin.org, do this on every call that carries the
token. Fields whose names look like credentials, such as `token`, are withheld
one by one: see [Fields that hold credentials](#fields-that-hold-credentials).

Each organization declares the connection and grants it. Create the Secret
`ticketing-token` first, which needs `secret.set`, then write these records:

```yaml
version: 3
hives:
  workflow_connection:
    ticketing:
      data:
        host: api.tickets.example.com
        kind: bearer
        secret: hive://secret/ticketing-token
        idempotency_header: Idempotency-Key
      usr_mtd:
        enabled: true
  workflow:
    ticket-comment:
      data:
        version: 3
        package_sha256: <package_sha256 from publish>
        profiles:
          default:
            connections:
              tickets: ticketing
      usr_mtd:
        enabled: true
  workflow_policy:
    ticket-comment:
      data:
        version: 3
        package_sha256: <package_sha256 from publish>
        profile: default
        profile_sha256: <digest of the default profile>
        allow_manual: true
        operations: [http.get@1, http.send@1]
        shared_connections: {tickets: ticketing}
        http_hosts: [api.tickets.example.com]
      usr_mtd:
        enabled: true
```

Set `idempotency_header` only if the service really applies one request per
value of that header. See [When the outcome is unknown](#when-the-outcome-is-unknown).

`http.send@1` needs no approval. Listing the host, the connection and the
operation in the policy is the consent. Add a `w.approval` before the effect
when a person should decide each send.

An approval can wait for a long time, and the resource can change meanwhile.
Read the resource first with `http.get@1`, and send its version with the
write: in [`If-Match`](#write-only-if-nothing-changed), or in `params`,
`query` or the body when the service checks it there. The service then
refuses the send when the resource changed while the approval was open,
usually with HTTP 412 or 409, and the step fails with `http_refused`.

## What the code can send

The author fixes where a call goes. Run data only fills it in.

- In a flow step, the method, the path template and the names in
  `params`, `query` and `headers` are literals. Only their values, and the
  body, can come from the run. The build refuses anything else with
  `invalid_http_call`. A package made
  another way is refused when it is registered and when its release is
  frozen.
- The path template is ASCII. Write any other character percent-encoded.
  The build refuses it otherwise.
- `params` fill the `{name}` placeholders of the path. Each value is
  percent-encoded into one path segment, so data cannot change the endpoint.
  These values are refused `invalid_request` before sending:
  - An empty value.
  - A value with `/` or `\`. Many servers read `%2F` as `/`, so an ID of
    `7/delete` could ask for something you did not write. Write a fixed
    slash as `%2F` in the template: `/projects/{group}%2F{name}`.
  - A value that a server could read as a step in the path once decoded:
    `.` or `..`, alone or between slashes, also before a `;`.
- A `:` is allowed in a value, because IDs such as `urn:item:7` have one.
  Some services read what follows a `:` as an action (`/items/7:cancel`).
  Check a value from an event in the flow before you call such a service.
- `query` takes up to 32 names.
- Up to 8 `headers`. Never `Idempotency-Key`, the credential's own
  header, the connection's `idempotency_header`, headers the client sets
  itself (`Host`, `Connection`, `Expect`), headers that control how the
  request is routed, read or answered (`Content-*`, `Accept*`, `If-*`
  except [`If-Match` and `If-Unmodified-Since`](#write-only-if-nothing-changed)
  on `http.send@1`,
  `Range`, `Cache-Control`, `Pragma`, `Date`, `User-Agent`, `Via`, `Origin`,
  `Referer`, `Proxy*`, `Forwarded`, `X-Forwarded*`, `X-Real-Ip`, `Sec-*`,
  `X-Lc-*`, method overrides and URL rewrites), headers that say who calls
  (`Remote-User`, `X-Remote-*`, `Impersonate-*`), or authentication headers
  (`Authorization`, `Cookie`, `DPoP`, and names with `auth`, `password`,
  `passwd`, `passphrase`, `secret`, `token`, `apikey`, `api-key`, `cookie`,
  `credential`, `privatekey`, `private-key`, `signature`, `session`, `jwt` or
  `dpop`).
  `_` counts as `-` in these names.
- A header value is printable ASCII, at most 1024 bytes. Anything else is
  refused `invalid_request`, and nothing is sent. A value from the run is part
  of the arguments: an approval shows it, `[redacted]` where it looks like a
  credential, and the operation key covers it. History, logs and refusals
  never show it.
- The run never fills a header with `access-key` or `accesskey` in its name.
  Write such a header as fixed text, or put the key in the connection.
- A header can choose whom a service acts for, such as `X-Account-Id` or
  `X-On-Behalf-Of`, and at some services even the operation, such as
  `SOAPAction` or `X-Amz-Target`. Write such a header as fixed text, or check
  a value from an event in the flow before you send it.
- `http.send@1` takes `POST`, `PUT`, `PATCH` or `DELETE`, and one body:
  `json`, `text` or `form`. `http.get@1` sends no body.
- `form` is a dict of 1 to 256 fields, each a text or a list of texts for a
  field sent more than once: `{"form": {"to": event.to, "tag": ["a", "b"]}}`.
  Write a number as text. It is sent as `application/x-www-form-urlencoded`,
  `json` as `application/json` and `text` as `text/plain`. Leave the
  `Content-Type` header out: the body decides it.

The response is `status`, `content_type`, and the body in `json`
(`application/json` or `+json`) or `text` (`text/*`). Any other type keeps
its status and sets `omitted: unsupported_type`, and a JSON body that isn't
valid sets `omitted: invalid_json`. JSON nested deeper than 32
levels keeps its status and sets `omitted: too_deep`. `omitted` is there
whenever the body was left out, whatever the `projection` names. A read keeps
only the fields its `projection` selects. `capture_fields` can name `<step>.status`
of an `http.get@1` read even when the projection leaves the status out: a
refusal always has it.

### Large numbers and odd characters in JSON

A workflow computes with numbers up to 9007199254740991 (2^53-1). Services send
larger ones, mostly as IDs. One such value does not cost you the answer:

- A number that a workflow cannot hold arrives as text, with the digits the
  service sent: `{"id": 9223372036854775807}` gives
  `{"id": "9223372036854775807"}`.
- Control characters in a text, such as `\u0000`, are kept. Half of a surrogate
  pair becomes `U+FFFD`. Of a name that comes twice, the last value counts.
- A body that says it is JSON and is not one is left out, with its status kept
  and `omitted: invalid_json`. The call in the run history says that it is not
  JSON.

So the same field can be a number in one answer and text in the next. Where an
ID can be large, compare it as text in an activity, and give the flow the
result:

```python
def find_ticket(ctx, inputs):
    wanted = str(inputs["ticket_id"])
    for ticket in inputs["answer"]["json"]["tickets"]:
        if str(ticket["id"]) == wanted:
            return {"found": True, "id": wanted}
    return {"found": False, "id": wanted}
```

Many services send a text form beside the number, such as `id_str`: read that
one if there is one. The fakes of `limacharlie workflow test` follow the same
rules.

### Keep only part of a send's answer

`http.send@1` takes a `projection` too, where the flow sends it. Unlike a
read, a send can select a member below `/json`. A read takes `/json` whole:
pick its fields in an activity.

```python
job = await w.effect("submit_file", "http.send@1", connection="sandbox", target=event["sha256"],
                     args={"method": "POST", "path": "/v1/jobs", "json": {"sha256": event["sha256"]}},
                     operation_key=event["detect_id"], projection=["/json/id", "/status"],
                     timeout_s=300)
```

The step's value then has these members only, in a live run, in a suite and in
a replay.

- The list is fixed text with 1 to 32 members: `/status`, `/content_type`,
  `/text`, `/omitted`, `/json` or a member below it. An item of a list has no
  name, so select the whole list.
- A field whose name looks like a credential is there only when the list
  names it. See [Fields that hold credentials](#fields-that-hold-credentials).
- A member that this answer lacks is left out. The write was made, so that is
  no failure. Read a member that may be missing with `.get()`.
- The build refuses a flow that reads a member its projection does not name.
  It also refuses one that reads the answer in too many ways to check: one
  value from more than 64 places of the answer, which takes `if`/`else` after
  `if`/`else` that each pick another part, or more than 4,096 member names
  in one step.
- `capture_fields` may name exactly the members of the projection, such as
  `submit_file.json.id`, and `submit_file.status`. With all of them, a replay of
  the run is complete. A member whose name has a `.`, a `/` or a `~` cannot
  be captured.
- The `response` of an `http_refused` has the members of the projection that
  the refusal has, and always the status. Select the service's error field too
  when a handler reads it.
- A suite gives the whole answer, as the service does.
- The engine keeps the whole first answer for the operation key. Each step with
  that key selects its own part.

Without a `projection`, the flow gets the whole answer. No other action takes
one.

To ask the service again until a job is done, use
[`w.poll`](language.md#ask-until-it-is-ready).

### From an activity

An activity's code handles untrusted data too. A read of `http.get@1` that
an activity uses lists the path templates it may ask in `paths`:

```toml
[reads.ticket]
operation = "http.get@1"
binding = "tickets"
paths = ["/v2/tickets/{id}"]
projection = ["/json", "/status"]
max_calls = 8
```

```python
def ticket_states(ctx, inputs):
    states, missing = [], []
    for n, ticket in enumerate(inputs["tickets"]):
        page = ctx.read("ticket", {"path": "/v2/tickets/{id}", "params": {"id": ticket}}, key=f"t-{n}")
        if "json" not in page:
            # No body: omitted says why, such as "withheld" or "too_large".
            missing.append({"ticket": ticket, "why": page.get("omitted", "")})
            continue
        states.append(page["json"]["state"])
    return {"states": states, "missing": missing}
```

The code of an activity gets no hint when the body is missing:
`page["json"]` raises a plain `KeyError`. Check for it first, as above.

- List up to 16 paths, in sorted order.
- `ctx.read` passes one of them as `path`, with its `params`. Any other path
  is refused before anything is planned, and the step ends
  `invalid_request`.
- A read that no activity lists refuses `paths`. A flow step's own path
  needs no entry.
- In a local test, an unlisted path stops the test with a message that names
  the path to add.

## Reads sent by POST

Some services take a search as a `POST`: Cloud Logging, CloudTrail's
`LookupEvents`, GraphQL APIs and many search endpoints. `http.query@1` sends
such a call as a read, with no approval and no operation key. The connection
record declares each call in `reads`, and a step can give only what that
entry leaves free.

!!! warning "A write declared as a read runs without approval"
    Workflows refuses entries that look like writes, but it can't be sure. A
    call declared in `reads` runs without approval, and can be sent more than
    once: like a read of `http.get@1`, it is sent again with the same bytes
    after a 408, a 429, a 5xx or no answer. A search can then run twice, and
    the service may bill it twice. Give the connection's key read permissions
    only, so that a wrong entry fails at the service.

    When an entry runs a query or another program, Workflows refuses a text
    that begins with a word that writes, such as `INSERT` or `DROP`. That is
    only a safety net: a query that begins with `CALL` or `WITH` passes, and
    it can still change something. Whoever writes the entry is responsible
    for it being a read.

The connection record declares the call:

```yaml
version: 3
hives:
  workflow_connection:
    gcp-logs:
      data:
        host: logging.googleapis.com
        kind: google_service_account
        secret: hive://secret/gcp-logs
        scope: https://www.googleapis.com/auth/logging.read
        reads:
          - name: log_entries
            path: /v2/entries:list
            fixed:
              resourceNames: [projects/acme-prod]
            free: [filter, orderBy, pageSize, pageToken]
      usr_mtd:
        enabled: true
```

The project reads through it:

```toml
[connections.logs]
adapter = "http@1"
operations = ["http.query@1"]

[reads.logs]
operation = "http.query@1"
binding = "logs"
projection = ["/json/entries", "/json/nextPageToken"]
max_calls = 5
```

```python
page = await w.read("read_logs", "logs", args={"entry": "log_entries",
    "json": {"filter": 'severity>=ERROR', "pageSize": 100}}, timeout_s=300)
```

The policy lists `http.query@1` in `operations`. Because this connection
signs in to Google, `http_hosts` lists both hosts:
`[logging.googleapis.com, oauth2.googleapis.com]`.

### An entry of `reads`

Only a `workflow_connection` record has `reads`, not a policy's inline
`connections`. It holds 1 to 64 entries, each at most 16 KB as JSON, and
64 KB together.

| Field | Meaning |
| --- | --- |
| `name` | Required. Lowercase letters, digits, `_` and `-`, starting with a letter, at most 64. Once per connection. |
| `path` | Required. As the `path` of `http.get@1`, with `{name}` for each value. No `?`, `#`, `.` or `..`. |
| `body` | `json` or `form`. Without it `json`, or `form` when `action` is the name of an `Action`. |
| `query`, `headers` | The query parameters (at most 32) and headers (at most 8) that a call has, each `{value: "..."}`, sent every time, or `{free: true}`, sent when the step gives it. Without them, none. |
| `action` | With `kind: aws` only, and required there on the path `/`. With a `.` in it, it is sent as `X-Amz-Target`; without one, as the field `Action` of the form. Leave it out for services whose method and path say what the call does. |
| `fixed` | 1 to 64 top-level members of the body, or fields of the form, that Workflows always sends |
| `free` | 1 to 64 names of top-level members of the body, or fields of the form, that a step may give. Without it, a step gives none. |

```yaml
reads:
  - name: lookup_events
    path: /
    action: com.amazonaws.cloudtrail.v20131101.CloudTrail_20131101.LookupEvents
    free: [LookupAttributes, StartTime, EndTime, MaxResults, NextToken]
  - name: search_devices
    path: /v1/{tenant}/devices/search
    query:
      api-version: {value: "2026-06-01"}
      cursor: {free: true}
    headers:
      X-Region: {value: eu}
    free: [filter, limit]
```

- A fixed `value` is text. In YAML, write it in quotes, such as
  `{value: "010"}`.
- `fixed` and `free` are about the top level of the body. Where a service puts
  everything below one member, that member is fixed whole or free whole.
- `SOAPAction` and `X-Amz-Target` can't be free. For AWS, the action goes in
  `action`, never in `query`, `headers`, `fixed` or `free`. Older AWS services
  also need `Version`, such as `fixed: {Version: "2016-11-15"}` for EC2.
- Two names count as the same when their letters and digits are the same,
  whatever the case: `resource_names` and `resourceNames`, or `$filter` and
  `filter`. An entry can't have both.
- A connection record can hold up to 96 KB.

### Entries that are refused

Saving the record refuses an entry that isn't surely a read, with the field
and the rule, such as `reads[2].path: the last part is only a place, so the
value would choose the operation`. The engine checks the same again when it
freezes a release. Make such a call with `http.send@1`. Among the entries
refused:

- A path whose last part is a value, such as `/api/{what}`, or ends in a word
  that writes, such as `/v1/items:batchUpdate` or `_delete_by_query`. A path
  that ends in `start`, `run`, `execute` or `submit`, unless it also says
  search, query, report or hunt.
- At Google, a path whose last part doesn't say that it reads. At AWS, an
  `action` whose first word doesn't read, such as `PutObject`, any `POST` of
  Amazon S3, and a path that AWS doesn't list as a read.
- `$batch`, `composite`, `batch` and `bulk` calls.
- GraphQL, unless `fixed.query` is a whole document of queries only, `free`
  has only `variables`, and `fixed` only `query`, `operationName` and
  `variables`. A `mutation` or `subscription` in `fixed.query` is refused on
  any path.
- JSON-RPC without a fixed `method` that reads, and a call that runs a
  program, such as a SQL statement, unless its text is fixed.
- A free name that chooses the operation or the method, such as `action`,
  `operation`, `command`, `method`, `op`, `verb` or `_method`.
- A call that answers with a credential, such as `GetSecretValue`, and an
  entry that holds a credential. Put it in the Secret.

### The step

| Argument | Meaning |
| --- | --- |
| `entry` | Required. The name of the entry. In a step of the flow, text in quotes. |
| `params` | Exactly the places of the entry's path |
| `query`, `headers` | Only names that the entry has as `{free: true}` |
| `json` | An object, never a list, with only members in `free` |
| `form` | As in `http.send@1`, with only fields in `free` |

Give `json` or `form` as the entry's `body` says, or neither: then Workflows
sends `fixed` alone, or `{}`. There is no `text`, `path` or `method`.

- The answer, the `projection` and the [outcomes](#outcomes) are those of
  `http.get@1`. A 404 is an answer.
- An activity's code lists the entries it calls in `entries` of the read, 1 to
  16, sorted, as `paths` for `http.get@1`:
  `ctx.read("logs", {"entry": "log_entries", "json": {"filter": text}}, key="errors")`.
- A call that doesn't fit its entry sends nothing and ends with
  `invalid_request`, and `detail` says why. The `detail_code` is
  `query_call_refused` with a cause after the dot:

  | Cause | Meaning |
  | --- | --- |
  | `entry_missing` | The connection has no entry of that name |
  | `entry_refused` | The entry isn't allowed any more |
  | `places` | `params` doesn't have exactly the places of the entry's path |
  | `fixed_name` | The step gives a field that the connection fixes |
  | `not_free` | The step gives a field, query parameter or header that isn't free in the entry |
  | `body_json`, `body_form` | The body isn't written as the entry's `body` says |
  | `graphql_writes` | The text in `query` has a mutation or a subscription |
  | `path_action`, `path_writes`, `path_value` | A value of `params` adds an action to the path, makes it end in a word that writes, or has a `;` |
  | `too_large` | With what the connection fixes, the body is over 64 KiB |

- A suite doesn't know the connection record, so it checks only the form of
  the arguments. Freezing the release checks the entry: one that the record
  doesn't have, or that is refused, gives `REFERENCE_INVALID` on the field
  `connections.<alias>`.
- Changing an entry that a release calls needs a new release, which the next
  start makes; a new entry changes no release. A run under way
  of the old one ends `blocked` with `authorization_revoked` at its next call
  through that connection.
- `limacharlie workflow connection check` takes `--operation http.query@1`. It
  signs in and sends none of the reads. **Try this read** really sends the
  `POST`, once, with the entry from the saved record, and waits up to 20
  seconds for the answer, like any [preview](data.md#preview-one-read).

## What a reviewer sees

The [release review](releases.md#optional-review) lists every call the
release can make in `http_calls`. Each entry has:

- `connection`, `host`, `method` and `path`, the template.
- `token_host`, the host that an `oauth2` connection sends its client's secret
  to, or the one that gives an `aws` or `google_service_account` connection its
  temporary credential.
- `action`, the action of AWS that the call names, and the `role_arn`, `scope`
  and `subject` of an `aws` or `google_service_account` connection.
- `host_readable` and `token_host_readable`, the same hosts in their own
  letters when they are international names. `host` stays the `xn--` form
  that is called: read it first, because a readable name can look like
  another one.
- `headers`, names and values, and `query`, a list of `{name, value}`
  sorted by name. A query entry without `value` is filled by the run.
- `filled_headers`, the sorted names of the headers whose value the run
  fills. In `headers` they show the text `(filled by the run)`. A workflow
  can send that text as a fixed value too, so read `filled_headers` to tell.
- `activity` when an activity's code asks. That code chooses its headers and
  query itself, so the entry has none, and says
  `code_chooses: ["headers", "query"]`.
- For [`http.query@1`](#reads-sent-by-post): `declared_read: true`, `entry`,
  `body`, `fixed`, and `sets`, the complete list of names in the body that
  the step sets. `changed_by` and `changed_by_label` name who last changed the
  connection record, when that is known. `path_unclear: true` says that
  neither the path nor the action says that the call reads. For an activity's
  code, `code_chooses` also has `body`.

The console shows beside such a call: "Sent as POST, declared as a read by
the connection `gcp-logs`, last changed by `ann@example.com`. It runs without
approval and may be sent more than once." With `path_unclear`, it adds: "The
path doesn't say that this reads. A POST to such a path often creates
something."

Header and query values that look like a credential show as `[redacted]`.
Hidden characters are escaped, and nothing is cut. Workflows computes the
list when it freezes the release, from the plan, the declared reads and the
bound connections, so the list is complete. A package with more than 128
calls, or more than 64 KiB of text in them, is refused. An empty list says
the release calls nothing. A child workflow's calls are in the child's own
release and its own review.

An approval of an `http.send@1` shows the same `host_readable`, and for an
`oauth2` connection `token_host` and `token_host_readable` too. For AWS and
Google it shows `action`, `role_arn`, `subject` and `token_host`.

The host is the one the release bound. If the connection record's host
changes later, the release is stale, and nothing is sent until a new release
is made and, when the policy requires review, approved. The next start makes
it; see [When to write the policy again](releases.md#when-to-write-the-policy-again).

## Where it connects

- Only hosts in the policy's `http_hosts`, and only the connection's own
  host. Write an international name in its `xn--` form, also in a
  `token_url`. A name in other letters is refused when the release is
  frozen, and the refusal gives the form to write, for example
  `write it as "xn--bcher-kva.example"`. An `xn--` label that is not a valid
  international name is refused. LimaCharlie's own domains and API hosts are refused, also as the
  token URL of an `oauth2` connection.
- Port 443, TLS with a public certificate for the host, no proxy, and no
  redirect followed.
- The platform resolves the host itself. If any address in the answer is
  not public (private, shared, loopback, link-local, metadata, reserved or
  multicast), the call is refused `address_refused`. It then connects to an
  address it checked, so a changed DNS answer cannot redirect it.
- IPv4 only. A host with no IPv4 address is refused `no_ipv4_address`.
- Both refusals happen before anything is sent.
- Requests leave from the platform's regional addresses, which change. A
  service that accepts only listed source addresses cannot be used yet.

## The credential

The `workflow_connection` record has these fields:

| Field | Meaning |
| --- | --- |
| `host` | The host the calls go to. Required. |
| `kind` | How the credential is used: `bearer`, `basic`, `api_key`, `oauth2`, `aws` or `google_service_account`. Required. |
| `secret` | `hive://secret/<name>`. Required. What the Secret holds depends on `kind`. |
| `header` | With `api_key` only, and required there: the header that carries the key. |
| `token_url` | With `oauth2` only, and required there: the `https` URL that gives out access tokens. List its host in the policy's `http_hosts` too. |
| `scope` | With `oauth2`, and required with `google_service_account`: the scope to ask for. Separate several with spaces. |
| `token_params` | With `oauth2` only: up to 8 more fields that the token service wants, such as `audience`, `resource` or `member_cid`. Leave it out when there are none. A name that holds a credential, such as `client_secret` or `password`, is refused. |
| `client_auth` | With `oauth2` only: how the client proves who it is. `body` sends its ID and secret as form fields, `basic` in the `Authorization` header. `private_key_jwt` sends no secret, but a short text signed with the client's private key; see [Sign in with a private key](#sign-in-with-a-private-key). Without the field, a Secret with a `refresh_token` uses `basic`, and one without uses `body`. A Secret with a `private_key` needs `client_auth: private_key_jwt`, or it is refused with `credential_incomplete.key_unused`. |
| `region`, `service` | With `aws` only, and required there: what the requests are signed for, such as `eu-west-1` and `ec2`. |
| `role_arn` | With `aws` only: a role that the key takes. |
| `external_id` | With `role_arn` only: the external ID that the role's trust policy asks for. |
| `subject` | With `google_service_account` only: the Google Workspace user to act as. |
| `idempotency_header` | The header from which the service reads an idempotency key. Not the credential's header, and not with `aws`. |
| `test_secret` | Not used. Leave it out. |

| `kind` | The Secret holds | The request gets |
| --- | --- | --- |
| `bearer` | The token | `Authorization: Bearer <token>` |
| `basic` | `user:password` | `Authorization: Basic ...` |
| `api_key` | The key | The key alone, in `header` |
| `oauth2` | JSON: `client_id` and `client_secret`, and a `refresh_token` only when the service wants one. With `client_auth: private_key_jwt`: `client_id`, `private_key`, and `key_id` or `certificate`. Never a `scope`: it belongs in the connection. | `Authorization: Bearer <access token>`, or `Authorization: DPoP <access token>` with a `DPoP` header when the service asks for [DPoP](#sign-in-with-a-client-id-and-secret). See [Sign in with a client ID and secret](#sign-in-with-a-client-id-and-secret) and [Sign in with a private key](#sign-in-with-a-private-key). |
| `aws` | JSON: `access_key_id` and `secret_access_key`, and `session_token` for a temporary key | An AWS signature. See [Sign in to AWS](#sign-in-to-aws). |
| `google_service_account` | The key file of the service account, the whole JSON as Google gave it | `Authorization: Bearer <access token>`. See [Sign in to Google Cloud and Google Workspace](#sign-in-to-google-cloud-and-google-workspace). |

Only a `workflow_connection` record can have the kinds `aws` and
`google_service_account`. A policy's inline `connections` cannot.

The platform reads the
Secret at each send, so a rotated value applies at once, and adds it after
the request is built, only for the connection's host. Code, suites, logs,
captures and replays see only the connection name. If a response contains
the credential, its body is withheld (`omitted: withheld`). The check finds
it plain, in base64, and behind URL, HTML or JSON escapes, up to three deep.

`idempotency_header` exists on `workflow_connection` records only, not on a
policy's inline `connections`. Setting or changing it needs read access to
the connection's Secrets, and a new release.

### Fields that hold credentials

An outside service can answer with credentials of its own, such as a new
token. Workflows withholds such fields from the answers of `http.get@1`,
[`http.query@1`](#reads-sent-by-post) and `http.send@1`, also from the
`response` of an `http_refused`, with and without a `projection`. LimaCharlie's own data, such as events, detections, searches,
lookups and tables, arrives whole.

A field is withheld when its name ends with `password`, `passwd`,
`passphrase`, `secret`, `authorization`, `token`, `jwt`, `api_key`,
`access_key`, `private_key` or `secret_key`, in any spelling and also in the
plural, such as `clientSecret`, `X-Api-Key` or `accesstoken`. What it
withholds is a text that isn't empty, a number, or a list that holds one of
them, as a whole. These stay:

- A page or version mark: a name that ends with `token` after `next`, `page`,
  `pagination`, `continuation`, `sync`, `skip`, `delta`, `resume`, `start`,
  `change`, `forward`, `backward`, `lock` or `update`, such as
  `nextPageToken`, `NextToken` or `$skipToken`.
- A number under a plural name, which is a count, such as `total_tokens`.
- `true`, `false` and `null`.
- Other names, such as `signature`, `headers`, `cookie`, `session_id`,
  `author`, `password_hash` and `token_type`.

An object under such a name is read by the same rule, member by member:
`{"token": {"id": "t1", "token": "..."}}` keeps `id`.

When something was withheld, the answer has two more members:

- `withheld_fields`: where, as 1 to 32 sorted JSON pointers, with `*` for each
  item of a list: `["/json/items/*/secret", "/json/token"]`. With a
  `projection`, only what is missing from the selected members.
- `withheld_more: true`: there were more, or a place too long to list.

Both count toward the 64 KiB kept of an answer.

**To use one, name it in the `projection`**, such as
`["/json/id", "/json/token"]`. An item of a list has no name, so a field
inside a list of objects can't be named, and the build refuses a flow that
reads one. A reviewer of the release sees each named field, for each of the
three operations, in `credential_fields` of the call: "The workflow reads
`/json/token`, a field that looks like a credential."

A named credential stays between the steps and outside services. The steps
of the run, the code of activities and child workflows get it, and it can go
out in another `http.get@1`, `http.query@1` or `http.send@1`. Everywhere else `[redacted]`
stands in its place, also inside a longer text, escaped or in base64: in
history, step values, the run's output, activity logs, approvals, evidence
and the run's subject. A text shorter than 6 bytes, and a number, are
redacted only under their own name.

- In a text for people, such as the `text` of `notify.person@2` or a case
  note, `[redacted]` stands in its place.
- Where LimaCharlie would store it or work with it, such as a table row, a
  tag, the key of a lookup, a query, an `operation_key`, or the key of a map
  item or of a claim, the step ends `blocked` with `credential_in_data`.
  Nothing is sent or written, and `detail` names the argument. A `ctx.read`
  with one ends its step `failed`, with the same reason.
- A `w.claim` also ends `blocked` with `credential_in_data` when the run's
  input holds one, as in a child run that got one from its parent.
- A run holds at most 256 such values, 128 KiB together. What is over that is
  withheld from the step. A map, a join or a child run whose results bring
  the run over it fails with `result_limit`.
- A replay of the run is `incomplete`, with the reason `withheld` in
  `missing` for that step.

Such a name can't be used in `capture_fields`, `inspect_fields`, `[about]`,
a fact of an approval, or the answer of `w.ask`. Only the last name of a place
counts: `create.json.token.id` is allowed, and `input.tokens.0` isn't, because
an item of a list has the name of its list.

A suite gives the whole answer, credentials too, and the step gets what it
would get live. Write invented values.

### Sign in with a client ID and secret

Many security and cloud services give an app a client ID and a secret, and want
a short-lived access token with each call. With `kind: oauth2`, Workflows gets
that token by itself. For Microsoft Graph, store this in a Secret:

```json
{"client_id": "<application ID>", "client_secret": "<client secret>"}
```

and write the connection:

```yaml
version: 3
hives:
  workflow_connection:
    graph:
      data:
        host: graph.microsoft.com
        kind: oauth2
        secret: hive://secret/graph-app
        token_url: https://login.microsoftonline.com/<tenant ID>/oauth2/v2.0/token
        scope: https://graph.microsoft.com/.default
      usr_mtd:
        enabled: true
```

The policy lists both hosts: `http_hosts: [graph.microsoft.com, login.microsoftonline.com]`.

| Service | `token_url` | Other fields |
| --- | --- | --- |
| Microsoft Graph | `https://login.microsoftonline.com/<tenant ID>/oauth2/v2.0/token` | `scope: https://graph.microsoft.com/.default` |
| Microsoft Defender for Endpoint | The same | `scope: https://api.securitycenter.microsoft.com/.default` |
| CrowdStrike Falcon | `https://<your API host>/oauth2/token` | For a child account: `token_params: {member_cid: <CID>}` |
| ServiceNow | `https://<instance>.service-now.com/oauth_token.do` | Turn on the client credentials grant in the instance first. If the default is refused, try `client_auth: basic`. |
| Zscaler OneAPI, with a client secret | `https://<vanity domain>.zslogin.net/oauth2/v1/token` | `token_params: {audience: https://api.zscaler.com}` |
| Okta, custom authorization server | `https://<domain>/oauth2/<server ID>/v1/token` | `client_auth: basic`, and the `scope` you defined there |

Okta's own API does not take a client secret from a service app: sign in
[with a private key](#sign-in-with-a-private-key) instead. An API token works
too: `kind: api_key`, `header: Authorization` and a Secret that holds
`SSWS <token>`.

- **When the token is renewed.** Workflows keeps a token in memory only, and
  asks for a new one a minute before it ends. Runs of the same organization and
  connection share it. When the service answers 401, Workflows gets a new token
  and sends the same request once more: a 401 means that nothing was done. A
  call without a complete answer is never repeated for this. Without a
  `refresh_token` it does this every ten seconds at most, when the new token
  gets a 401 too.
- **When there is no new token after a 401.** If the token service is away, the
  step waits for it. If it refuses, a call with a `refresh_token` ends
  `not_sent` with `token_refused`, and any other call ends `http_refused` with
  the 401.
- **A new secret** counts from the next call. A changed connection needs a new
  release.
- **A new permission** for the app at the service counts for new tokens only.
  Until the current one ends, often after an hour, the service can go on
  answering 403.
- **With a `refresh_token`** in the Secret, Workflows signs in with that
  instead. When the service replaces the refresh token, the new one is not
  stored, so use an app setting that keeps it valid.
- **The Secret** takes only the fields that its `client_auth` needs (see the
  `oauth2` row of the [Secret table](#the-credential)), with lower-case names. A
  `scope` in it is refused: write it in the connection.
- **DPoP** (Demonstrating Proof of Possession) needs nothing from you. When
  the service asks for it, Workflows sends the proof with the token request
  and with each call. There is no field for it in the connection or the
  Secret. When DPoP is turned on or off at the service later, the connection
  needs no change either: a call can fail once or twice, and calls work again
  about ten seconds later.

### Sign in with a private key

With `client_auth: private_key_jwt`, an `oauth2` connection signs in with a
private key instead of a client secret. Workflows signs a short text with the
key for each token request and sends no secret. Okta's own API takes nothing
else from a service app, and Microsoft recommends a certificate over a client
secret.

- **The key** is PEM text without a passphrase: RSA with 2048 to 4096 bits, or
  EC with the curve P-256. Nobody chooses the algorithm: Workflows signs with
  `RS256` or `ES256`, and with `PS256` when the Secret has a certificate, which
  needs an RSA key.
- **The Secret** takes `client_id`, `private_key`, and either `key_id` (the ID
  that the service gave the public key, as Okta does) or `certificate` (as
  Microsoft Entra ID wants), never both. The key is never in the connection.
- **The check** of the key's type and size, and of the certificate, happens
  when you save a policy that uses the connection, as a warning, and in a
  [connection check](actions.md#check-a-connection). Saving the Secret
  doesn't check it.
- **To replace a key** without a stop, add the new public key or certificate
  at the service, store the new Secret, and run a connection check. Remove
  the old key at the service an hour later. No new release is needed.

The commands below write the Secret without a file of its own. Delete
`key.pem` once the Secret is stored.

#### Okta

1. In the Admin Console, go to **Applications and Resources** >
   **Applications**, select **Create App Integration**, and choose
   **API Services**.
2. In the app's **General** tab, select **Edit** under **Client
   Credentials** and choose **Public key/Private key**. Leave the DPoP
   setting as it is: Workflows [sends DPoP](#sign-in-with-a-client-id-and-secret)
   when the app asks for it. Select **Add key**, then **Generate new key**. Select **PEM** and copy
   the private key into `key.pem`: Okta shows it only once. Select **Done**
   and **Save**. The key's ID (`kid`) is in the **Public Keys** table.
3. In the **Okta API Scopes** tab, select **Grant** for each scope the
   workflow needs, such as `okta.users.read`. In the **Admin Roles** tab,
   assign the smallest role that covers the workflow's calls: without a
   role, Okta refuses them.
4. Store the Secret, with `key_id` always. Without it, the sign-in fails as
   soon as the app has a second key:

    ```bash
    jq -n --arg id "<client ID>" --arg kid "<key ID>" --rawfile key key.pem \
      '{secret: ({client_id: $id, key_id: $kid, private_key: $key} | tojson)}' \
      | limacharlie --oid "$OID" secret set --key okta-app --enabled
    ```

5. Write the connection:

    ```yaml
    version: 3
    hives:
      workflow_connection:
        okta:
          data:
            host: example.okta.com
            kind: oauth2
            secret: hive://secret/okta-app
            token_url: https://example.okta.com/oauth2/v1/token
            scope: okta.users.read
            client_auth: private_key_jwt
          usr_mtd:
            enabled: true
    ```

    The policy lists the host: `http_hosts: [example.okta.com]`.

Okta says a key generated in its console is for testing only. For
production, use a key of your own: add its public half under **Add key** as
a JWK with a `kid` that you choose, and store that `kid` as `key_id`.

#### Microsoft Entra ID

1. Make a key and a certificate for it:

    ```bash
    openssl req -x509 -newkey rsa:2048 -nodes -keyout key.pem -out cert.pem \
      -days 365 -subj /CN=limacharlie-workflows
    ```

2. In the Microsoft Entra admin center, open the app under **App
   registrations**. Under **Certificates & secrets** > **Certificates**,
   select **Upload certificate**, choose `cert.pem`, and select **Add**.
3. Under **API permissions**, select **Add a permission** > **Microsoft
   Graph** > **Application permissions**, add what the workflow needs, and
   select **Grant admin consent**.
4. Store the Secret, with the certificate and without `key_id`:

    ```bash
    jq -n --arg id "<application ID>" --rawfile key key.pem --rawfile cert cert.pem \
      '{secret: ({client_id: $id, private_key: $key, certificate: $cert} | tojson)}' \
      | limacharlie --oid "$OID" secret set --key graph-app --enabled
    ```

5. Write the connection as in [Sign in with a client ID and
   secret](#sign-in-with-a-client-id-and-secret), with
   `client_auth: private_key_jwt`:

    ```yaml
    version: 3
    hives:
      workflow_connection:
        graph:
          data:
            host: graph.microsoft.com
            kind: oauth2
            secret: hive://secret/graph-app
            token_url: https://login.microsoftonline.com/<tenant ID>/oauth2/v2.0/token
            scope: https://graph.microsoft.com/.default
            client_auth: private_key_jwt
          usr_mtd:
            enabled: true
    ```

    The policy lists both hosts:
    `http_hosts: [graph.microsoft.com, login.microsoftonline.com]`.

Upload a new certificate before the old one expires. A certificate in the
Secret that has expired, or isn't valid yet, is refused with
`credential_incomplete.certificate_dates`.

### Sign in to AWS

With `kind: aws`, Workflows signs each request with an access key. Store the key
in a Secret:

```json
{"access_key_id": "<access key ID>", "secret_access_key": "<secret access key>"}
```

and write the connection. This one lets the key take a role in the account that
the workflow works in:

```yaml
version: 3
hives:
  workflow_connection:
    ec2:
      data:
        host: ec2.eu-west-1.amazonaws.com
        kind: aws
        secret: hive://secret/aws-responder
        region: eu-west-1
        service: ec2
        role_arn: arn:aws:iam::<account ID>:role/<role name>
        external_id: <external ID>
      usr_mtd:
        enabled: true
```

The policy lists the host, and with a `role_arn` also the host of STS in the same
region, which gives out the keys of the role:
`http_hosts: [ec2.eu-west-1.amazonaws.com, sts.eu-west-1.amazonaws.com]`.

The workflow can do what the key or its role may do. Give it only the
permissions that the workflow needs.

This stops an instance after a person agreed:

```python
plan = w.intent("plan_stop", "http.send@1", connection="ec2", target=event["instance"],
                args={"method": "POST", "path": "/",
                      "form": {"Action": "StopInstances", "Version": "2016-11-15",
                               "InstanceId.1": event["instance"]}},
                operation_key=event["detect_id"])
vote = await w.approval("ask_stop", plan, timeout_s=3600)
await w.effect("stop", plan, approval=vote, timeout_s=60)
```

- **The host** is the service's own host in the region. `service` is the name
  that AWS signs with, which is not always the one in the host. When Workflows
  knows the host, saving a connection whose `region` or `service` does not fit it
  is refused, and the message says what fits.
- **The action** of most AWS services is in the request and not in its path. Write
  it as fixed text, in one place: the field `Action` of `query` or `form`, or the
  header `X-Amz-Target` for services that take JSON. The reviewer and the approver
  see it. The run cannot fill it in.
- **`http.get@1`** takes only actions whose names begin with `Describe`, `Get`,
  `List`, `Lookup`, `Search` or `BatchGet`. Declare another read, and any read
  with `X-Amz-Target`, such as CloudTrail's `LookupEvents`, as an entry of
  [`http.query@1`](#reads-sent-by-post). Send a write with `http.send@1`.
- **An activity's code** cannot choose an action of AWS, because a reviewer
  would not see it. Read such a service in a step of the flow, and pass the
  answer to the activity. The code can read services whose path says what a
  call does, such as Amazon S3 and AWS Lambda.
- **The signature** is made by Workflows. The headers and `query` fields that
  belong to it, such as `X-Amz-Date`, are refused.
- **The keys of a role** stay in memory only. They are renewed before they end,
  and the runs of the same organization and connection share them.
- **When AWS refuses the signature or the key**, it did nothing. The step ends
  `http_refused` with the status and `omitted: withheld`, and `detail` says what
  to correct. A missing permission is an answer like any other: the step has the
  text of AWS.
- **To send at most once**, use the field that the action has for it, such as
  `ClientToken`. AWS has no header for this.

### Sign in to Google Cloud and Google Workspace

With `kind: google_service_account`, Workflows signs in with the key of a service
account. Store the whole JSON key file in a Secret, as Google gave it to you, and
write the connection:

```yaml
version: 3
hives:
  workflow_connection:
    directory:
      data:
        host: admin.googleapis.com
        kind: google_service_account
        secret: hive://secret/google-responder
        scope: https://www.googleapis.com/auth/admin.directory.user
        subject: <address of an administrator>
      usr_mtd:
        enabled: true
```

The policy lists the host, and the one that gives out the access tokens:
`http_hosts: [admin.googleapis.com, oauth2.googleapis.com]`.

- **The host** is one below `googleapis.com`.
- **`subject`** is for Google Workspace: the service account acts as this user. It
  needs [domain-wide delegation](https://developers.google.com/identity/protocols/oauth2/service-account#delegatingauthority)
  for each scope. Leave it out for Google Cloud, where the service account has
  roles of its own.
- **The access token** is kept and renewed as for a client ID and secret.
- **A path with `$rpc`** and the `query` fields `$httpHeaders`, `$req` and `$ct`
  are refused. Use the method and path of the REST API.

### Calls that hand out a credential

At `aws` and `google_service_account` connections, a call that answers with a
credential is refused: a new access key, a session, the value of a stored secret,
a login token of a registry. Its answer would be readable in the data of the run.
Keep such a value in Secrets, and let a connection use it.

This protects against a mistake. It is no limit for an author who looks for a way
around it: only the permissions of the key are.

A call that breaks one of the rules of these two kinds is refused when the release
is frozen, with the reason, and checked again before it goes out. There the step
ends `not_sent`, and its `detail_code` begins with `cloud_call_refused`.

### When the sign-in fails

Workflows says what is wrong, and never shows the credential or what the token
service wrote:

- When you save the policy, a warning names a connection whose Secret is not
  what its `kind` needs. The policy is saved.
- [`limacharlie workflow connection check`](actions.md#check-a-connection) signs
  in and answers with a `code` and a `message`.
- The step and the run show it as `detail_code` and `detail`, and the health of
  the workflow as a warning, until a call gets through.

| `detail_code` | What happened | The step |
| --- | --- | --- |
| `credential_incomplete` | The Secret lacks something, has a field that does not belong there, or holds a key or certificate that can't be used | It ends `not_sent`. The `retry` of a read and the checks of a poll go on, as for a service that cannot be reached |
| `token_refused` | The token service refused the client, the scope or the grant, `token_url` is not its address, or AWS or Google refused the key, the role or the user | The same. When AWS refuses the signature of the call itself, the step ends `http_refused` |
| `token_unavailable` | The token service did not answer, or was busy | It waits and asks again until `timeout_s`, then ends `destination_busy` |

Most codes have the cause after a dot, such as `token_refused.invalid_client` or
`credential_incomplete.aws_secret`, and `detail` says what to correct. New causes
can come, so a script should compare what is before the dot.

`token_refused.dpop` is the one cause with nothing to correct: the token
service doesn't accept the proof of possession (DPoP) that LimaCharlie made for
the token. Nothing in the connection or its Secret is wrong. Try again, and
contact support when it stays.

Nothing was done at the service itself in any of these cases, so the operation
key of a send stays free: correct the Secret or the connection, and start again.

## Limits

| Limit | Value |
| --- | --- |
| Request body | 64 KiB |
| Response | Read up to 256 KiB, kept up to 64 KiB. A larger one keeps its status with `omitted: too_large`. For `http.get@1` and `http.query@1`, only the members of `json` that the `projection` names count for the 64 KiB: `["/json/next", "/json/total"]` gets both from a body of 200 KiB, and `/json` names all of it. |
| Response headers | 32 KiB |
| Whole call | 30 seconds |
| Calls per organization | 50 a second, and 10 a second to one host |
| Calls in flight | 8 per engine process, and 4 to one host |

While more than half of the places of a process or a host are taken, each
organization gets fewer of them, and always one while a place is free. A
request for an access token counts for the host of its `token_url`. Over a
limit, the step waits, then ends `capacity_busy` with nothing sent.
Responses are not decompressed. Each engine process parses at most four
response bodies at a time. A read whose body gets no turn in time is lost,
and its retries apply. It never answers without its body.

## Outcomes

| Answer | `http.get@1` | `http.send@1` |
| --- | --- | --- |
| 2xx | The response | Applied, with the response. A body that was dropped leaves it applied. |
| 3xx | Refused `redirect_refused` | Unknown: the service may have acted |
| 404 | The response, with `status: 404` | Refused `http_refused` |
| 408 | Lost: retries, then `failed` with the status | Unknown |
| 429 | Lost: retries, then `failed` with the status | [Sent again after a wait](#when-the-service-says-429), or refused `rate_limited` |
| Other 4xx | Refused `http_refused` | Refused `http_refused` |
| 5xx | Lost: retries, then `failed` with the status | Unknown |
| Timeout, connection lost after sending | Lost: retries, then `timed_out` | Unknown |
| DNS, connection or TLS failed | Lost | `not_sent`: nothing left, and starting again is safe |

A refusal or `not_sent` fails the step. Without a handler, the run ends
`failed` with that reason. [`except Failed`](failures.md) catches it, and
the handler gets the reason and the HTTP status. `http_refused` carries the
response (status and kept body), so the handler and the run page see what
the service said. Of a read, and of a send with a `projection`, it holds the
status and what the projection selects. A selected field that this body
lacks is left out. An unknown outcome is never caught: the step waits for a
person.

A read that is still lost after its retries ends with the reason `unknown`.
When the service answered the last try with 408, 429 or 5xx, the step is
`failed` with the `detail_code` `service_error`, and the run shows the
status. It is `timed_out` only when the last try got no answer in time, and
`not_sent` when the read never went out (DNS, connection or TLS failed).
Only the last try counts. It does so with or without a handler. Only such a read, or one
whose time ran out, can go to an
[`except NoAnswer:`](language.md#continue-after-a-denial-or-no-answer)
handler. Without one, [`except Failed:`](failures.md) catches it too. To tell a missing object from an error, read it first: a 404 from
`http.get@1` is an answer with `status: 404`, and the flow can branch on it.

An `http.send@1` that gets such an error answer still has an unknown
outcome, because a 500 does not prove that nothing happened. It is settled
as after no answer: see [When the outcome is unknown](#when-the-outcome-is-unknown).

## When the service says 429

A 429 means the service has not applied the request. So Workflows waits and
sends the identical `http.send@1` again by itself, under the same approval and
the same operation key.

- It waits as long as `Retry-After` says, in seconds or as a date. Without it,
  it waits 10 seconds, then twice as long each time, up to a minute. In a step
  that has already waited a long time, each pause grows to a twentieth of that
  time. A random part of up to half the pause is added, so runs that were
  refused together do not come back together.
- Some services say when their limit starts anew instead, in
  `X-RateLimit-RetryAfter`, `X-Rate-Limit-Reset` or `X-RateLimit-Reset`. The
  step shows that time in `detail` and does not wait for it: it can be an hour
  away while the service takes the next request in a minute.
- The step's `timeout_s` is the limit, and the wait does not renew it. When the
  next send does not fit in it, the step ends at once with `rate_limited`.
  `retry` does not apply.
- When the approval runs out first, the step ends with `rate_limited` too.
- So does a send that is held up, by a full `max_parallel_jobs` for example,
  until less than 2 seconds of the step are left.
- A `Retry-After` holds every call of the organization through that
  connection for up to a minute. One that comes with a 503, on a read, or on
  a request sent again after its reply was lost counts too. The outcome of
  such a request stays unknown.
- So a run can wait for the 429 that another run got. Its step says so: the
  `detail_code` is `service_asked_to_wait`, and `detail` has the time until
  which no call goes out. A step whose `timeout_s` ends before that ends
  `capacity_busy` with the same detail, and nothing was sent.
- Give a step a `timeout_s` that is longer than the waits its service asks for:
  300 seconds fits most, 900 a service with strict limits.
- While it waits, the step uses no worker and takes no place among the calls
  in flight or the run's parallel jobs.
- A 503 stays an unknown outcome: the service may have acted before it
  answered.

While the step waits, it is `ready` with the reason `rate_limited`, and the
job's `resend` says what happens: `reason`, `sends` (how often it went out),
`sent_ms` (the last time), `again_ms` (when it goes out again) and
`approval_id`, when a person approved it. The same holds for a step that waits
because the destination was busy. For a write that another run sent, such a
step sends nothing: `sends` and `again_ms` are about its looks at the
outcome. The run's history has an event for each send. A suite and a replay do not wait: they show only how the step ended.

## Write only if nothing changed

`http.send@1` can send the version that the workflow read in `If-Match`. A
service that supports it writes only when the object still has that version:

```python
user = await w.read("get_user", "user",
                    args={"path": "/v2/users/{id}", "params": {"id": event["user_id"]}},
                    timeout_s=300)
plan = w.intent("deactivate", "http.send@1", connection="directory", target=event["user_id"],
                args={"method": "PUT", "path": "/v2/users/{id}", "params": {"id": event["user_id"]},
                      "headers": {"If-Match": user["json"]["etag"]}, "json": {"active": False}},
                operation_key=w.run_id)
approved = await w.approval("approve_deactivate", plan, timeout_s=14400)
await w.effect("deactivate_user", plan, approval=approved, timeout_s=300)
```

- When somebody changed the object since, the service answers 412, and the
  step ends `http_refused` with `status` 412. Nothing was written. Read the
  object again, decide again, and use a new operation key. The same key with
  a newer version is another request under the same key, and ends
  `operation_conflict`.
- A person's denial holds for the write whatever the version is.
- Not every service checks `If-Match`. One that doesn't writes anyway, so
  check its documentation first.
- The double quotes are part of the version: `"33a64df5"`. Many services
  skip a version without them and write. A weak version, `W/"33a64df5"`, can
  be sent, but a service that follows the standard answers 412 to it every
  time: use it only where the service's documentation says so. When the
  service gives the version without quotes, add them in an activity:
  `{"etag": '"' + version + '"'}`.
- `If-Unmodified-Since` works too, with the date that the service gave, in
  the form `Thu, 24 Dec 2026 08:00:00 GMT`. Never use the time of the run: a
  date in the future always passes the check. It counts whole seconds, so a
  change within the same second is not noticed. Prefer `If-Match` where the
  service has both.
- These are refused `invalid_request`, also as fixed text, and nothing is
  sent: both headers in one call, a blank value, `*`, a version without its
  double quotes or with a comma or a space in it, a list of versions, and an
  `If-Unmodified-Since` that is not a date after 1970 in that form.
  `http.get@1` takes neither header, and no other `If-*` header is allowed.
- A workflow gets the body of an answer, not its headers, so the version
  has to be in the body, for example as `etag`.
- After a lost answer on a connection with an `idempotency_header`, Workflows
  sends the same request again. A 412 then may come from the run's own first
  request, so it settles nothing: the outcome stays unknown until a success,
  or until a person says what happened.

## When the outcome is unknown

Every `http.send@1` carries the header `Idempotency-Key` with the operation
ID: the lowercase hex SHA-256 of the workflow and the operation key. It is
the same for every send of that key.

- **With `idempotency_header`.** The key is also sent in that header. The
  platform sends the identical request again, under the same key, after 35
  seconds, then 1, 2 and 4 minutes. The first success settles it. A refusal
  of a repeated request says nothing about the first one: the service
  promises to apply a key once, not to repeat its first answer. The outcome
  then stays unknown, and after the last attempt a person decides. Nothing
  is sent again later than 15 minutes after the first request, also when
  the engine was away meanwhile: a person decides then too, because a
  service may keep a key for a limited time.
- **Without it.** The request is never sent again. The step waits for a
  person as `needs_resolution`.

A person then checks the service: did the comment, ticket or change arrive?
Open the job in **Runs** and record what you found as **Applied** or **Not
applied**, with evidence such as the ticket number. See
[Reconcile an unknown write](operations.md#reconcile-an-unknown-write).
Never start a duplicate run to find out.

Cancelling the run, or its deadline, during a send also leaves the outcome
unknown, not failed. So does a run that is cancelled, stopped, out of time or
no longer allowed to go on while the step waits to send the request again:
nothing is sent or looked up any more, and a person is asked at once. The
step is `needs_resolution` with the reason `outcome_unknown` and the
`detail_code` `not_checked`, so check the service before you settle it. The
action stays open past the run's time limit, until somebody settles it or its
answer comes. A replay never calls out: it uses the recorded answer.

A run that sends with an operation key whose request was already applied
sends nothing. Its step gets the whole first response, and the run stores
only its status.

## Tests

In pytest, fake the read with `fakes.reads["ticket"] = {"status": 200, "json": {...}}`
and the send with `fakes.effects["http.send@1"]`. Raise
`Fault("failed", "http_refused")` for a refusal. A JSON suite can give the
refusal its response:

```json
{"status": "failed", "code": "http_refused", "value": {"status": 409, "json": {"error": "closed"}}}
```

## History

Run history keeps the connection, host, method, path template, status,
sizes, duration and operation ID. It never keeps path values, query values,
headers or bodies. Events and jobs show them as `call` to anyone who can
read their `detail`, where the same is one sentence, such as `POST
https://example.com/v2/users/{id} through tracker: status 201, 23 bytes sent,
11 received, 5 ms, operation <64 hex>`:

```json
{"connection": "tracker", "host": "example.com", "method": "POST",
 "path": "/v2/users/{id}", "status": 201, "sent_bytes": 23,
 "received_bytes": 11, "duration_ms": 5, "operation_id": "<64 hex>"}
```

A call of `http.query@1` also has `entry`, the name of the connection's
entry, and its method is `POST`.

- `connection` is the connection record the release binds, not its alias in
  the package. `path` is the template, without the query, in at most 512
  bytes.
- `status` is absent when no answer came. Only `http.send@1` has an
  `operation_id`, the value of its `Idempotency-Key`.
- On an event, `call` is the call whose outcome that event records. Each call
  is on one event only, so you can count them. When the step is tried again,
  the call is on the `ready` event of the next attempt. Each resend is a call
  of its own.
- On a job, `call` is the last call of the step.
- A call that an activity makes with `ctx.read` has an event of its own. A
  read answered from an earlier attempt calls nothing and has none.
