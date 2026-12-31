# How a Message Is Processed

--8<-- "includes/email-security-availability.md"

This is the page to read first if you are evaluating the product. It follows one
message from the moment your provider says it exists to the moment somebody
decides what to do about it, and it is explicit about which parts happen in one
pass and which parts can happen later.

The first verdict uses the evidence available within the bounded initial pass.
Delayed attachment scans and link detonation can add evidence afterwards; a
changed verdict is recorded as a *revision*. Wait for `EMAIL_ANALYSIS_COMPLETE`
when your workflow needs the initial analysis window to close.

## The stages

| # | Stage | What happens |
|---|---|---|
| 1 | **Notify** | The provider tells us a message exists |
| 2 | **Fetch** | The raw MIME is pulled from the provider |
| 3 | **Parse** | MIME becomes the Message Data Model |
| 4 | **Enrich** | Sender history, lookalike, domain age, link features, attachment explosion. See [what is analyzed](#analysis-applied-to-each-part-of-a-message) |
| 5 | **Score** | Enabled `dr-mail` rules are matched and scored as one set |
| 6 | **Verdict** | One class, one score, and the signals that produced them |
| 7 | **Cluster** | The message is attributed to a campaign, or not |
| 8 | **Persist** | Index row, sealed raw message, sealed judged model |
| 9 | **Emit** | `EMAIL_MESSAGE`, once |
| 10 | **Automate** | Policy automations, `dr-mail` `post_verdict` rules, and ordinary D&R rules |
| 11 | **Triage** | A person or an agent revises the verdict, if it needs revising |
| 12 | **Remediate** | The message is moved at the provider |

Stages 2 through 9 are one function call. If any of them fails, the failure is
emitted as `EMAIL_INGEST_ERROR` rather than swallowed.

### 1. Notify

Email Security connects to the provider's API. **There is no MX change, no mail
routing change, and nothing in the delivery path.** It is post-delivery: the
message has already landed in the mailbox by the time we hear about it.

| Provider | Mechanism |
|---|---|
| Microsoft 365 | A Microsoft Graph change-notification subscription per protected mailbox. Subscriptions are renewed well before Graph's ceiling, and lifecycle notifications are handled on their own endpoint |
| Google Workspace | A Gmail `users.watch` per mailbox publishing to **your own** Pub/Sub topic, which the collector consumes with a pull subscription. Renewed daily; recovery resumes from the stored Gmail history watermark |
| IMAP | One IMAP `IDLE` session on each protected mailbox's Inbox, so new mail is picked up within moments, plus a sweep of every mailbox's folders every 2 minutes as a safety net. Recovery resumes from a per-folder UID watermark |

Microsoft 365 and Google Workspace are push, and provider-record validation
refuses delivery modes the collector does not run. IMAP is notification-assisted
polling: `IDLE` is a latency optimization and the sweep guarantees pickup. See [Connecting Providers](providers.md).

### 2-3. Fetch and parse

The raw MIME is fetched and parsed into the **Message Data Model**: headers with
decomposed addresses and domains, sender, recipients, subject, a
thread-segmented body, links, attachments, parsed SPF/DKIM/DMARC/ARC results,
and the `Received` chain. Every later stage reads the model, never the bytes.

### 4. Enrich

Enrichers run in a fixed order so a given message produces the same model every
time: sender and sender-domain history, then static link features, then
lookalike and VIP impersonation distances, then attachment explosion. Sender
domain registration age is resolved from RDAP through a bounded cache.

**Attachment explosion runs here, inline.** Archives are unpacked recursively,
macros extracted, QR codes decoded, files identified by content rather than by
the extension the sender claimed. It carries a per-message time budget; when the
budget is exhausted the verdict is computed without it and the model says so
(`_meta/explode_timeout`) instead of pretending the file was clean.

Everything an enricher resolves is stamped **into** the message, which is why a
rule reads an enrichment as an ordinary path and why re-reading the event later
shows exactly what the engine saw. An enrichment that could not be resolved is
*absent*, never a reassuring default. See
[Detections & Verdicts](detections.md#enrichments).

#### Analysis applied to each part of a message

The checks below are static. No file is executed, and a link is fetched only by
[link detonation](detections.md#link-detonation), from an isolated environment. For
the threat classes these checks feed, see
[What Email Security looks for](detections.md#what-email-security-looks-for).

##### Headers

- SPF, DKIM, DMARC and ARC results are parsed from the headers, with DMARC alignment.
- The `Received` chain is parsed into hops.
- Mail that came through a gateway the product recognizes is identified from the
  gateway's relay address and ARC seal. That lets the gateway's own authentication
  result be read correctly instead of as a failure at your mail server.

##### Sender

- History for the sender address and for the sender's domain: first contact, how many
  messages in the last 30 days, and how often mail from them was flagged. The counts
  are read before the message itself is counted. See
  [the feedback loop](detections.md#the-sender-history-feedback-loop-and-why-it-is-closed).
- Domain registration age, from RDAP through a bounded cache. When the lookup is not
  available the age is left out, not set to a default.
- Edit distance from the sender's domain to your own domains and to commonly
  impersonated brands, and whether the display name is a brand or an email address.
- Matches against your [VIPs](vips.md), by display name and by address.
- Thread verification: whether a reply continues a conversation your organization
  was part of.
- Recognition of notifications that a platform relays on someone's behalf, such as a
  document share or a receipt. This keeps the platform's own identity fields from
  being read as impersonation.

##### Body

- Plain text and HTML are both read, and a rule is evaluated against each, so a decoy
  in one part cannot hide the other. See
  [the two renderings](detections.md#what-the-rules-can-read).
- Quoted history is separated from what the sender wrote. Rules read the newest
  segment unless they ask for the history.
- Text hidden from the reader, such as `display:none` blocks, is detected and
  recorded.
- Phone numbers, and whether a callback-style call to action goes with them.
- Passwords written in the text, which is how an encrypted attachment's password is
  matched to the file.
- Counts of payment card, IBAN and US Social Security numbers, used by the optional
  outbound [data loss rules](detections.md#outbound-data-loss-detections).

##### Links

- Links are collected from HTML anchors, form actions, plain text and decoded QR
  codes. A QR code's destination becomes an ordinary link of the message with
  `source: qr` and `qr_sources` naming the attachment it was found in, so every check
  below, every link rule and link detonation apply to it exactly as to a link the
  reader could click. A URL that is both in the body and in a QR code is one link:
  it keeps its body label and also records the QR code.
- A gateway's rewrite is removed before anything else looks at the link, so the
  checks apply to the real destination. Recognized wrappers are Microsoft Safe Links,
  Proofpoint URL Defense, Mimecast, Barracuda, Cisco, Symantec ClickTime, Sophos and
  Check Point. Where a gateway keeps the destination on its own servers (Mimecast),
  only a hint can be read. The hint is marked unverified because a sender can write
  it.
- Per link: popularity rank bucket, domain age, mixed-script (homograph) domains,
  credentials in the URL, and a match against the
  [threat feeds you configure](policy.md#threat_feeds).
- [Link detonation](detections.md#what-gets-detonated) follows for suspicious
  messages, and for benign or graymail messages whose automatic verdict depends on
  the links being checked, up to five distinct URLs.

##### Attachments

- Each file is identified by its bytes, whatever its name or declared type says.
  MD5, SHA-1, SHA-256 and a TLSH fuzzy hash are recorded.
- Archives and disk images are unpacked recursively, and every extracted file is
  analyzed like a top-level attachment. Encrypted archives are flagged and not
  opened.
- Office documents have their macros extracted, with auto-run entry points and
  suspicious calls listed.
- PDFs are read for page count, embedded files, links, encryption and phone numbers.
  A PDF's text is not available to rules. The first three pages are also rendered
  as the reader sees them and searched for QR codes, which catches a code drawn as
  vector graphics or cut into image tiles.
- HTML and SVG files are scanned in full for encoded payloads, decoders, download
  calls, redirects and password forms.
- Shortcut files, calendar invitations and RTF documents are read for remote
  targets, embedded files, scripts and structure.
- Attached emails are parsed like the message itself.
- Images go through OCR, QR decoding and brand-logo detection. A logo match is
  supporting evidence only. Only QR codes that decode to an `http` or `https` URL
  become links; Wi-Fi credentials, contact cards, authenticator (`otpauth://`) setup
  codes and plain text are not links. A QR code found by a
  [deferred scan](#knowing-when-initial-analysis-has-finished) becomes a link at that
  point, the message is judged again, and its destination is detonated when the new
  verdict selects the message for detonation.
- Your own [YARA rules](custom-rules.md#scanning-attachments-with-your-own-yara-rules)
  run on every file at every depth.

Attachment analysis has limits. A message submits at most 32 attachments, and the
whole message has a time budget. Whatever is not finished is named in the message
(`explode/truncation_reasons`, `_meta/explode_timeout`) and scored as an inspection
gap, never treated as clean. Skipped attachments are queued for a
[deferred scan](#knowing-when-initial-analysis-has-finished).

### 5-6. Score and decide

Your enabled `dr-mail` `pre_verdict` rules are matched
separately and then **scored together as one set**. That matters more than it
sounds: a custom rule is evidence in the same verdict rather than a second
opinion sitting beside it, so two 50-weight signals from different sources
compound instead of standing at 50 each.

The score is a weighted compounding model, not a "first rule to fire wins"
model. Each signal removes a fraction of the remaining headroom, so five weak
signals cannot outvote one strong one. The arithmetic, the thresholds, the
graymail lane and the exclusion mechanism are all in
[Detections & Verdicts](detections.md#scoring).

The result is one verdict (`malicious`, `suspicious`, `graymail`, `benign`,
`unknown` or `error`), a score, and the signals that produced it.

### 7-9. Cluster, persist, emit

The message is clustered into a [campaign](campaigns.md) if it belongs to one,
then written: an index row, the sealed raw message, and the sealed **judged
model** (the enrichments as resolved and the verdict as stamped).

Then `EMAIL_MESSAGE` is emitted, once. It is immutable, and it carries the whole
model including the enrichments and the verdict, so a D&R rule never has to call
back for context.

### 10-12. Automate, triage, remediate

From here the message is ordinary work: [policy automations](policy.md#automations)
and `post_verdict` rules can dispatch an action, [D&R rules](automation.md) on
the `EMAIL_*` events get the platform's full response set, an analyst or an
[AI triage agent](ai-triage.md) can revise the verdict, and remediation moves
the message at the provider.

## What is synchronous, and what is not

| | |
|---|---|
| **Synchronous, one pass per message** | Fetch, parse, every enrichment including attachment explosion, matching, scoring, the verdict, campaign clustering, persistence, and the emission of `EMAIL_MESSAGE` followed by the engine's own `EMAIL_VERDICT` (`revision/seq: 0`) |
| **Later, and recorded as such** | Link detonation, deferred attachment scans, analysis completion, verdict revisions, remediation outcomes, campaign membership added when a later message joins the cluster |

A revision does **not** rewrite `EMAIL_MESSAGE`. The original event stands as the
record of what the engine decided at ingest, a revision row is appended with its
sequence number, and an `EMAIL_VERDICT` event is emitted carrying the new
conclusion. Two consumers reading the same stream therefore agree on both what
was decided and what it was changed to, which a mutated event could never give
you.

The engine's own verdict gets an `EMAIL_VERDICT` too, at `revision/seq: 0` and
`revision/mode: auto`, emitted at ingest right after that message's
`EMAIL_MESSAGE`. It repeats a verdict that is already inside `EMAIL_MESSAGE`, so
that one rule against `EMAIL_VERDICT` covers the engine's call *and* every later
override instead of needing one rule per event type. The `seq 0` event is not a
revision: a message nobody has overridden still reports zero revisions.

!!! info "Why the first pass is not allowed to wait"
    Anything the pipeline waits on is a mailbox that stays unjudged while it
    waits. So every enricher is bounded, every one of them can fail toward "not
    resolved", and the verdict is computed from whatever resolved in time with
    the gaps named. A slow enrichment degrades one signal. A blocking one
    degrades coverage, which is the thing you bought.

## Knowing when initial analysis has finished

The initial `EMAIL_VERDICT` (`revision/seq: 0`) includes
`analysis: {pending: [...], complete: false}` when delayed work is outstanding.
The closed set of pending kinds is `detonation` and `attachment_scan`. With
nothing outstanding, it carries `pending: []` and `complete: true`.

`attachment_scan` is also pending when your organization's custom YARA rules were
not yet loaded while the message was processed, for example just after a deploy or
restart. The attachments are rescanned with your rules once they load, whatever the
verdict or direction. The matches are recorded on the attachment and the verdict is
judged again. A match changes the score only if a `dr-mail` rule reads it, and no
default rule does, so write one for the matches you care about. See
[the YARA how-to](custom-rules.md#scanning-attachments-with-your-own-yara-rules). If the rules cannot
be loaded before the deadline, the result is `timed_out`, never a clean `completed`.

`EMAIL_ANALYSIS_COMPLETE` closes that initial window for every message emitted
through the live lane, including re-drives that emit and messages with no delayed
work. Initial historical backfill emits no `EMAIL_*` events and has no completion
event; a later live notification can promote that message into the live lane. It carries the final
`revision/verdict`, `revision/score`, `revision/seq`, and known message identity
fields, plus `results` and `timing`. Use this event to start triage that needs the
initial batch of evidence. A completion is a processing fact, **not a safety
verdict**. Its `completion_id` is the message's `msg_uuid` and stays the same
for that immutable snapshot. Delivery is at least once: retries after an interruption can repeat
the snapshot. Use `completion_id` for idempotent triage or the
[completion suppression example](automation.md#triage-after-initial-analysis).

| Result | Meaning |
|---|---|
| `completed` | The analysis finished without changing the verdict |
| `changed_verdict` | The analysis committed a verdict revision |
| `skipped` | The analysis was no longer applicable |
| `shed` | Capacity admission refused the work |
| `failed` | The analysis failed |
| `timed_out` | The initial analysis deadline expired before a terminal result |

Only armed kinds appear in `results`; `{}` means no delayed work was needed.
Pending work is durable. A collector restart or lost in-memory task cannot leave
the window open forever: unresolved work becomes `timed_out` at the configured
deadline, which defaults to 20 minutes. Recovery publishes queued completion
snapshots after a service interruption.

Evidence that arrives after this boundary can still change the verdict. Its
`EMAIL_VERDICT` carries `after_complete: true`; it does not rewrite the completion
snapshot. Keep a revision handler alongside completion-based triage for those
later changes. A later escalation re-runs post-verdict rules and automations;
a downgrade does not automatically restore mail. An explicit operator re-judge
that escalates a message also runs responses against its newly judged evidence,
including a re-judge of historical mail. Re-judge responses run asynchronously
after the stored correction: a changed count does not mean containment has
finished. Dry runs do not act; initial historical ingestion still does not run
automations.

## Processing latency

The MDM's `timestamps` includes optional `notified`, the time the provider's
notification reached LimaCharlie. Historical or periodically discovered mail
may have no notification time. The seq-0 verdict and completion event include
absolute `sent`, `received`, `notified`, `ingested`, `decided`, and `completed`
instants where applicable, with these integer millisecond measurements:

| Timing field | Interval |
|---|---|
| `provider_lag_ms` | Provider received → notification reached LimaCharlie |
| `queue_ms` | Notification reached LimaCharlie → processing began |
| `processing_ms` | Processing began → initial verdict decided |
| `end_to_end_ms` | Provider received → initial verdict decided |
| `analysis_ms` | Initial verdict decided → initial analysis window completed |

`provider_lag_ms` and `queue_ms` are **absent** when `notified` is unknown. A
measured zero is present as `0`. Negative intervals clamp to zero and set
`clock_skew: true`; investigate clock differences before treating those zeros as
fast processing. `sent` comes from the sender's untrusted Date header and is
never used for these calculations. In coalesced Gmail notifications, `notified`
is the batch's receiver observation, not a claim of one notification per message.

The message drawer shows this timeline and each analysis outcome. The API and
`limacharlie mailsec message get <UUID>` expose the same `analysis`
and `timing` state. See [Events & Automation](automation.md#triage-after-initial-analysis)
for completion triage and provider-delay alerts.

## Rules are organization-owned

The organization’s enabled `dr-mail` records are the complete rule set. Defaults
are installed on subscription and updated with each new rule-pack release. An
update replaces your edits to a default and recreates one you deleted, but keeps
your enabled or disabled choice. To turn a default off, disable it in
**Email Security → Detection rules**. To change one, copy it to a rule of your own.
See [default rule ownership](custom-rules.md#default-rules-and-ownership).

An empty scoring set leaves messages `unknown`; there is no embedded fallback. See
[Detection Rules](custom-rules.md).

## The state model

A message carries several **independent** dimensions. They are not stages of one
workflow, and reading them as if they were is the most common way to
misinterpret the queue.

| Dimension | Values | Changed by |
|---|---|---|
| **Verdict** | `malicious`, `suspicious`, `graymail`, `benign`, `unknown`, `error` | The scoring pass, then any revision |
| **Decision mode** | `auto`, `analyst`, `api`, `detonation` | Who last decided. `auto` is the rule pack; `analyst` is a signed-in person and `api` an API key; `detonation` is what a link turned out to lead to. Older records can read `ai` |
| **Revision history** | An append-only sequence | Each revision, with its rationale |
| **Report status** | `open`, `triaging`, `resolved`, plus a disposition | The [abuse-mailbox queue](user-reports.md) |
| **Remediation state** | `delivered`, `quarantined`, `trashed`, `restored`, `bannered`, `spam` | Where the provider had the message when it was collected (`spam` if it was already in the provider's spam folder, otherwise `delivered`), then actions performed at the provider |
| **Campaign membership** | A campaign id, or none | The [clustering engine](campaigns.md) |

Each has exactly one writer. A quarantined message can still be `benign`
(somebody quarantined it anyway), a `malicious` message can still be `delivered`
(nobody acted, or the organization is in `alert_only`), and a resolved report
can sit on a message whose verdict was never revised. Collapsing these into a
single "status" would lose every one of those distinctions.

## Storage and privacy

A mail security product holds the most sensitive data in the tenant, so it is
worth being precise about what is kept, where, and who can read it.

For where the data lives and what can leave the region, see
[Data Residency, Encryption and Data Flows](data-residency.md).

### The raw message

The full original message is stored, compressed and then encrypted with
**AES-256-GCM**. Keys are **per organization**, derived with HKDF from a root key
that is itself KMS-wrapped, so the deployment's secret is ciphertext and only a
workload with decrypt permission on the KMS key can turn it into key material. A
service that cannot reach KMS fails to start rather than falling back to
plaintext.

The object's own storage path is bound into the encryption as additional
authenticated data, which means a copied object cannot be opened somewhere else.

### Two retention lanes

| Lane | Kept | Holds | Shortened by |
|---|---|---|---|
| Transient | **35 days** | Every message | `message_days` |
| Retained | up to **400 days** | Flagged messages and the evidence attached to them | `flagged_days` |

The lane is chosen at ingest from the verdict. A message that becomes evidence
later, because it was reported, re-judged or acted on, is promoted into the
retained lane by re-sealing it there. Both windows are tunable *downwards*
through [`mailsec_policy/retention`](policy.md#retention): 35 and 400 days are
the store's hard limits, policy can only choose within what the store keeps, and
what falls past the horizon you set is deleted.

The searchable message index keeps 35 days as well. `EMAIL_*` events go to the
platform's telemetry lake and follow your ordinary retention, which is why
[LCQL](automation.md#querying-mail-with-lcql) reaches further back than the queue
does.

Both lanes can also be emptied outright rather than waited out: a tenant purge
removes everything this product holds for an organization at once, and the same
deletion runs on its own 30 days after an organization unsubscribes. See
[Data retention and deletion](policy.md#data-retention-and-deletion).

### What lands in telemetry

`EMAIL_MESSAGE` carries parsed body content, so mail text is in your normal
telemetry and is subject to your normal Outputs and access controls. Plan for
that deliberately rather than discovering it.

Body parts are capped at roughly **256 KB each**. When a cap is hit the model
sets `body/truncated` and `_meta/truncations` names the exact paths that were
clipped, so a rule author can tell a short message from a clipped one. The
stored raw message always holds the full content regardless.

### Reading a message back

Opening the drawer serves the **sealed judged model** where it exists, labelled
`mdm_source: stored`. That is what the engine actually decided with, enrichments
included. The fallback re-parses the encrypted raw message with today's parser
(`mdm_source: eml_reparse`) and carries no enrichments at all, and the response
always says which one you are reading. Neither needs a justification: the model
is the product's structured view of the message. Each read is still recorded in the
organization's audit log, see
[Who read a message](messages.md#who-read-a-message-the-content-read-audit-event).

The **original bytes** are gated separately. Downloading the EML requires the
`mailsec.get.eml` permission on top of `mailsec.get`, plus a written
justification that is stored verbatim against your authenticated identity. A
failed attempt is recorded too, and the bytes are not served if the audit write
fails. See [Messages & Triage](messages.md#downloading-the-original-message).

## The historical backfill

When a connection is first made, the collector walks up to `ingest.backfill_days`
(0–90, default **14**) of the mail already in each protected mailbox. That walk
runs the **same** enrich and score stages live mail runs — your enabled `dr-mail` rules, your policy's thresholds and exclusions — so the queue has
real verdicts on your first day, the raw copy and the judged model are stored on
the same retention lanes, a flagged message gets the same 400-day evidence row,
and a hunt or a [rule backtest](policy.md) has a fortnight of your own mail to
run against.

**And it stops there.** For backfilled mail there is:

- no `EMAIL_MESSAGE` and no `EMAIL_VERDICT` — nothing reaches your telemetry, so
  no D&R rule fires and no Output ships a fortnight of history;
- no policy automation and no remediation — nothing is quarantined, moved,
  bannered or trashed;
- no link detonation, and no user-report processing;
- no contribution to [time to verdict](#time-to-verdict) — see below.

The reasoning is one sentence: mail delivered eleven days ago has already been
read, filed and acted on by the person it was addressed to, so quarantining it
now is a surprise, and replaying two weeks of it into your detection rules on the
day you switch the product on is a denial of service on your own alerting.
Judging it is what makes the product useful on day one; acting on it is not.

What backfilled mail *does* feed is the two statistics whose whole purpose is
history: **sender profiles** (including the flagged counter, so a sender who was
attacking you last week is not treated as a stranger this week) and **campaign
clustering** — a campaign that spans the fortnight is shown as one campaign
rather than as its last two messages.

**It is paced.** The walk is bounded both per connection per cycle and per
collector pod, so it can never take ingest capacity from live mail. The
trade-off is time: a small tenant's fortnight fills in over hours, and a very
large estate's over days. Progress is in `coverage.backfill`, and mail that
arrives *during* the walk is ordinary live mail and is judged, emitted and acted
on normally.

The drawer labels each such message `judged_via: backfill` — see
[Messages & Triage](messages.md#which-lane-judged-it). A backfilled message can
therefore show a `malicious` verdict beside an empty action timeline; that is the
lane working, not a fault.

Setting `backfill_days: 0` disables the setup walk. Recovery after an expired
provider watermark can still re-walk the default 14-day window; it is not a
privacy cutoff. See [backfill cleanup](providers.md#cleaning-up-an-unwanted-backfill).

## Time to verdict

End-to-end time for a message is three terms, and only two of them are ours:

| Term | Who owns it |
|---|---|
| **Provider notification delay** | Your mail provider. This is normally the dominant term and it is not ours to shorten |
| **Queue wait** | Time between the notification arriving and a worker picking it up |
| **Processing** | Fetch, parse, enrich, judge, cluster, persist, store, emit |

Within processing, fetching from the provider and exploding attachments are the
expensive stages, and only the second of those is bounded by a budget we choose.
Parsing, matching and scoring are not where the time goes.

### The number you get

`coverage` reports it, per organization, under
`overview.processing_latency_p95`:

```bash
limacharlie mailsec coverage --oid $OID --output yaml \
  --filter 'overview.processing_latency_p95'
```

```yaml
status: available
basis: provider_received_to_event_emitted
value_ms: 4180
p50_ms: 1120
p99_ms: 21400
sample_size: 3907
messages_considered: 4012
```

| Field | |
|---|---|
| `basis` | **`provider_received_to_event_emitted`** — the provider's own delivery timestamp to the moment that message's `EMAIL_MESSAGE` shipped. It is deliberately provider-inclusive: it includes a term we do not control, and it is still the right headline, because it is what you experience and the only version of the question you can check against your own mailbox |
| `value_ms` | The p95, which is what the field is named for |
| `p50_ms`, `p99_ms` | Because one percentile is not a distribution — p95 alone cannot tell "everything takes twenty seconds" from "almost everything is instant and a tail is stuck" |
| `sample_size` | How many messages the percentiles were computed from |
| `messages_considered` | The **denominator**: how many the window looked at. `sample_size / messages_considered` is what says whether a confident number came from most of your mail or from a handful of it |
| `sampled`, `sample_limit` | Present when the read was bound to the window's most recent slice, said out loud rather than left to be assumed |

### When there is no number, it says so

An empty population is never reported as zero. `status` is `not_recorded` and
`reason` distinguishes two genuinely different incidents:

| `reason` | What happened |
|---|---|
| `no_messages_emitted_in_window` | The window held nothing this number can be computed from — a quiet tenant, a connection that has stopped, or a window made up **entirely** of backfilled mail. The `connections` block is what tells you which |
| `no_live_ingests_measured_in_window` | Messages **were** emitted and none of them was measurable: the window is dominated by a backfill or by a re-drive of older mail |

`messages_considered` is reported in both cases, and it is what separates them: a
zero denominator and a large one mean opposite things about whether to worry.

!!! note "Backfilled and re-driven mail is excluded on purpose"
    The [historical backfill](#the-historical-backfill) runs outside the ingest
    path entirely, so it never enters this population — not because it emits
    nothing, but because the walk never passes through the stage that takes the
    measurement. An incident backfill, the emission sweeper's repairs, and the
    mail the walk hands to the live lane because it turned out to be newer than
    the backfill cutoff *do* go back through the same ingest path — one path,
    deliberately — so such a message can be a week old by the time its event
    ships. Those samples would not widen the tail, they would *define* it, and
    one recovery would report a time to verdict measured in days. They are
    identified and left out of this population rather than quietly averaged into
    it.

    A delivery timestamp slightly in our future is ordinary — the provider's
    clock is not ours — so a negative duration is clamped to zero and **counted**
    rather than stored or dropped. Storing it makes a median read as "we answer
    before the mail arrives"; dropping it silently removes exactly the samples a
    skewed clock produces, so the number would look perfect precisely when it is
    not measuring what it claims.

### The per-stage breakdown

The stage vocabulary the pipeline is instrumented against is the same one this
page describes — `end_to_end`, `queue_wait`, `processing`, and then `fetch`,
`parse`, `enrich`, `judge`, `cluster`, `persist`, `store`, `emit` — measured at
p50, p95 and p99 over a rolling five-minute window.

That breakdown is **our** operational telemetry, not a per-tenant surface: it
carries no organization, mailbox or message identity, and it is not returned by
any API. `processing_latency_p95` above is the per-organization number. The
stages are named here because they are what an escalation will be answered in
terms of: `enrich` waits on external lookups, `judge` is CPU over the compiled
rule packs, and `cluster` scales with how much of your history agrees with the
message in hand — so "the p95 doubled" is a different incident depending on which
of them moved.

!!! note "Verdict revisions are a separate clock entirely"
    A revision arrives when a person or an agent gets to the message, which is a
    queue-depth question rather than a pipeline question. It is not in this
    number and should not be.

## Where to go next

| | |
|---|---|
| [Getting Started](getting-started.md) | Connect a tenant and see the first judged message |
| [Detections & Verdicts](detections.md) | The scoring model, the installed rules, and what the rules can read |
| [Custom Rules](custom-rules.md) | Writing `dr-mail` rules, including the installed defaults |
| [Events & Automation](automation.md) | The `EMAIL_*` events and the D&R seat |
| [Messages & Triage](messages.md) | The queue, the drawer, actions and the audit trail |
| [Policy Reference](policy.md) | Every `mailsec_policy` record type |
| [Troubleshooting](troubleshooting.md) | When a stage does not do what this page says |

## Collection and history coverage

Overview's **Collection needs attention** badge identifies collection failures that
need investigation. Open **View coverage** to see the counts, the affected
mailboxes, and plain-language failure summaries. Expand **Technical details** for
the provider error and processing stage.

The badge appears when a connection is failing or degraded, a mailbox has an
error, a real ingestion failure exists, a failure notice is pending or
undelivered, message telemetry is overdue, or historical import has unreadable
mailboxes, skipped messages or skipped mailboxes. Degraded parsing needs attention only when it affects **at least 1%** of
messages in the requested window **and at least 10 messages**. For example, 14
messages out of 17,629 is informational; 10 out of 1,000 needs attention.

These fields are available in the coverage response:

| Field | Meaning |
|---|---|
| `connections.state` | The worst configured connection's health. No configured connection is `unconfigured`, rather than healthy. |
| `mailboxes.error` | Mailboxes whose protection could not be established. Deliberately excluded mailboxes are separate. |
| `ingest_errors.total` / `by_stage` | Real permanent ingestion failures in the requested window, including exhausted retries, authentication failures, unreadable oversized messages, and unsafe parsing failures. |
| `ingest_errors.recent[].category` | Structured failure cause: `auth`, `mailbox_gone`, `oversized`, `fetch`, `parse`, `dead_lettered`, `binding`, `emit`, or `other`. The same category appears on `EMAIL_INGEST_ERROR`; missing or unknown categories display as `other`, without guessing from diagnostic text. |
| `ingest_errors.pending` / `undelivered` | Failure notices still waiting to be delivered, or notices whose delivery was abandoned. Pending notices cover the whole retained backlog, even outside the requested window. |
| `removed_before_scan.total` | Work queued during the requested window whose message was confirmed removed before scanning. This is informational and does not count as an ingestion failure. Retries of the same queued work do not inflate the count. |
| `volume.parse_degraded` / `parse_degraded_rate` | Messages that were successfully scanned using best-effort parsing because their format was malformed. A small count below the threshold above does not raise the badge. |
| `emission.backlog` | Indexed messages whose telemetry is overdue beyond the repair grace period. Messages still processing within that grace period do not raise the badge. |
| `backfill.mailboxes_unreadable` / `messages_skipped` / `mailboxes_skipped` | Historical import gaps, with separate message and mailbox counts. |
| `backfill.mailboxes_skipped_unmeasured` | Mailboxes for which skipped-message counts are unavailable. This is incomplete coverage information, not proof of an ingestion failure. |

**Removed before scanning** means the user deleted or moved a message between its
notification and the fetch. Microsoft sends another notification for a moved
message under its new identifier; Google retains its message identifier across
label moves. A fresh Google not-found response is retried for two minutes to allow
for delivery propagation before it is counted as a removal. Confirmed removals
require no action and produce no `EMAIL_INGEST_ERROR` event.

The removal count uses the original queue time, not the time of a later retry or
the sender's clock. It covers `[window_start, window_end)` and is retained for 35
days. Independently queued notifications in different minutes can count
separately. Windows extending beyond retained coverage cannot reconstruct older
counts. Missing coverage fields are shown as unavailable, rather than as zero.
