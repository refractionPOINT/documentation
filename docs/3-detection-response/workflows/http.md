---
description: Call an outside HTTPS service from a workflow, with a credential kept in Secrets, hosts the policy lists, and a clear rule for a send whose outcome is unknown.
---

# HTTP to outside services

An MSSP's tenants use their own ticket systems, chat tools and in-house
services. `http.get@1` and `http.send@1` let one workflow read from and write
to them, with the credential of each tenant kept in that tenant's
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
                          timeout_s=30)
    plan = w.intent("comment", "http.send@1", connection="tickets", target=event["ticket"],
                    args={"method": "POST", "path": "/v2/tickets/{id}/comments",
                          "params": {"id": event["ticket"]},
                          "json": {"text": "LimaCharlie isolated the host."}},
                    operation_key=event["detect_id"])
    sent = await w.effect("add_comment", plan, timeout_s=30)
    return {"before": ticket.get("status", 0), "status": sent.get("status", 0)}
```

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

Each organization declares the connection and grants it. Create the Secret
`ticketing-token` first, then write these records:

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

## What the code can send

The author fixes where a call goes. Run data only fills it in.

- In a flow step, the method, the path template, the names and values of
  `headers`, and the names in `params` and `query` are literals. Only the
  values of `params` and `query`, and the body, can come from the run. The
  build refuses anything else with `invalid_http_call`. A package made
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
  itself (`Host`, `Connection`), headers that control how the request is read
  (`Content-*`, `Accept*`, `If-*`, `Proxy-*`, `Forwarded`, `X-Forwarded-*`,
  method overrides), headers that say who calls (`Remote-User`,
  `X-Remote-*`, `Impersonate-*`), or authentication headers (`Authorization`, `Cookie`,
  `X-Api-Key`, and names with `auth`, `token`, `secret` or `session`).
  `_` counts as `-` in these names.
- `http.send@1` takes `POST`, `PUT`, `PATCH` or `DELETE`, and a body in
  either `json` or `text`, never both. `http.get@1` sends no body.

The response is `status`, `content_type`, and the body in `json`
(`application/json` or `+json`) or `text` (`text/*`). Any other type keeps
its status and sets `omitted: unsupported_type`. JSON nested deeper than 32
levels keeps its status and sets `omitted: too_deep`. A read keeps only the
fields its `projection` selects.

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
    states = []
    for n, ticket in enumerate(inputs["tickets"]):
        page = ctx.read("ticket", {"path": "/v2/tickets/{id}", "params": {"id": ticket}}, key=f"t-{n}")
        states.append(page["status"])
    return {"states": states}
```

- List up to 16 paths, in sorted order.
- `ctx.read` passes one of them as `path`, with its `params`. Any other path
  is refused before anything is planned, and the step ends
  `invalid_request`.
- A read that no activity lists refuses `paths`. A flow step's own path
  needs no entry.
- In a local test, an unlisted path stops the test with a message that names
  the path to add.

## What a reviewer sees

The [release review](releases.md#optional-review) lists every call the
release can make in `http_calls`. Each entry has:

- `connection`, `host`, `method` and `path`, the template.
- `token_host`, the host that an `oauth2` connection sends its refresh token
  to.
- `headers`, names and values, and `query`, a list of `{name, value}`
  sorted by name. A query entry without `value` is filled by the run.
- `activity` when an activity's code asks. That code chooses its headers and
  query itself, so the entry has none, and says
  `code_chooses: ["headers", "query"]`.

Header and query values that look like a credential show as `[redacted]`.
Hidden characters are escaped, and nothing is cut. Workflows computes the
list when it freezes the release, from the plan, the declared reads and the
bound connections, so the list is complete. A package with more than 128
calls, or more than 64 KiB of text in them, is refused. An empty list says
the release calls nothing. A child workflow's calls are in the child's own
release and its own review.

The host is the one the release bound. If the connection record's host
changes later, the release is stale, and nothing is sent until a new release
is frozen and, when the policy requires review, reviewed.

## Where it connects

- Only hosts in the policy's `http_hosts`, and only the connection's own
  host. LimaCharlie's own domains and API hosts are refused, also as the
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

`kind` is `bearer`, `basic`, `api_key` or `oauth2`. The platform reads the
Secret at each send, so a rotated value applies at once, and adds it after
the request is built, only for the connection's host. Code, suites, logs,
captures and replays see only the connection name. If a response contains
the credential, its body is withheld (`omitted: withheld`). The check finds
it plain, in base64, and behind URL, HTML or JSON escapes, up to three deep.

`idempotency_header` exists on `workflow_connection` records only, not on a
policy's inline `connections`. Setting or changing it needs read access to
the connection's Secrets, and a new release.

## Limits

| Limit | Value |
| --- | --- |
| Request body | 64 KiB |
| Response | Read up to 256 KiB, kept up to 64 KiB. A larger one keeps its status with `omitted: too_large`. |
| Response headers | 32 KiB |
| Whole call | 30 seconds |
| Calls per organization | 50 a second, and 10 a second to one host |
| Calls in flight | 8 per engine process, and 4 to one host |

While more than half of the places of a process or a host are taken, each
organization gets fewer of them, and always one while a place is free. A
call through an `oauth2` connection counts for the host of its token URL
too. Over a limit, the step waits, then ends `capacity_busy` with nothing
sent.
Responses are not decompressed. Each engine process parses at most four
response bodies at a time. A read whose body gets no turn in time is lost,
and its retries apply. It never answers without its body.

## Outcomes

| Answer | `http.get@1` | `http.send@1` |
| --- | --- | --- |
| 2xx | The response | Applied, with the response. A body that was dropped leaves it applied. |
| 3xx | Refused `redirect_refused` | Unknown: the service may have acted |
| 404 | The response, with `status: 404` | Refused `http_refused` |
| 408 | Lost: retries apply | Unknown |
| 429 | Lost: retries apply | Refused `rate_limited` |
| Other 4xx | Refused `http_refused` | Refused `http_refused` |
| 5xx, timeout, connection lost after sending | Lost: retries, then `timed_out` | Unknown |
| DNS, connection or TLS failed | Lost | `not_sent`: nothing left, and starting again is safe |

A refusal or `not_sent` fails the step. Without a handler, the run ends
`failed` with that reason. [`except Failed`](failures.md) catches it, and
the handler gets the reason and the HTTP status. `http_refused` carries the
response (status and kept body), so the handler and the run page see what
the service said. Of a read, it holds the status and what the read's
`projection` selects. An unknown outcome is never caught: the step waits for
a person.

A read that is still lost after its retries ends `timed_out` with the
reason `unknown`, or `not_sent` when it never went out (DNS, connection or
TLS failed). It does so with or without a handler. Only such a read, or one
whose time ran out, can go to an
[`except NoAnswer:`](language.md#continue-after-a-denial-or-no-answer)
handler. Without one, [`except Failed:`](failures.md) catches it too. To tell a missing object from an error, read it first: a 404 from
`http.get@1` is an answer with `status: 404`, and the flow can branch on it.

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
unknown, not failed. A replay never calls out: it uses the recorded answer.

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
