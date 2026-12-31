# Troubleshooting

--8<-- "includes/email-security-availability.md"

Most Email Security problems are one of a small number of shapes, and the product
is built so that each of them says so somewhere rather than looking like silence.
This page is the map from a symptom to the thing that reports it.

`coverage` is the first place to look for almost all of them:

```bash
limacharlie mailsec coverage --oid $OID --output yaml
```

Read `connections` first, before any of the counts. A screen reporting 1,400
protected mailboxes next to a connection that has not completed a pass since
Tuesday is lying with true numbers.

!!! warning "A `403` on that command is itself the answer"
    Every `/v1/mailsec/*` route — reads included — requires the organization to
    be subscribed to `ext-email-security`. If `coverage` comes back `403`, stop
    here and go to [the subscription check](#1-check-the-subscription): the
    product is off for this organization, and no other command on this page will
    answer either.

## Nothing is being ingested at all

### 1. Check the subscription

Email Security is gated on the `ext-email-security` subscription, and the gate is
enforced where mail is actually read rather than only at the API. An organization
that unsubscribes stops being ingested.

```bash
limacharlie extension list --oid $OID
```

What unsubscribing does, precisely:

| | |
|---|---|
| **No new mail is read** | Every arriving notification is discarded |
| **No discovery, no subscription creation, no watch renewal** | The provider's own watches then expire on their own schedule, and the provider stops sending |
| **The whole API surface is refused** | Every `/v1/mailsec/*` route returns `403`, reads included, so the CLI and the console cannot show you the queue either. The console shows a subscribe screen instead of the product |
| **Existing data is untouched** | A gate is not a deletion. The [retention lanes](policy.md#data-retention-and-deletion) still govern expiry, and your `mailsec_provider` and `mailsec_policy` records are preserved so a resubscribe needs no reconfiguration |

The two halves are enforced in different places and for different reasons — the
API refuses because the subscription is the product's enable gate, and the
collector stops reading mail because a cancelled customer's mail must not be
read. Neither one alone would be enough.

!!! danger "Mail that arrives while you are unsubscribed is never read, and is never backfilled"
    This is a design decision, not a gap waiting to be filled. Resubscribing
    resumes ingestion of mail that arrives **after** it. It does not replay the
    window the product was off for, and there is no way to ask it to.

    If you are turning the subscription off to stop billing or to test something,
    that window is a permanent hole in your mail history. The
    [`enabled` flag on a `mailsec_provider` record](providers.md) is the
    reversible way to stop one connection.

Timings, both directions:

| | |
|---|---|
| Ingestion stops after unsubscribing | Within **5 minutes** |
| Discovery and subscription/watch renewal stop | Within **10 minutes** of that |
| Resubscribing recovers | On the same bounds, with no restart and no support ticket |

### 2. Check the entitlement block

Once `coverage` answers at all, its `entitlement` block reports what the platform
believes about this organization:

```bash
limacharlie mailsec coverage --oid $OID --output yaml --filter 'entitlement'
```

| Field | |
|---|---|
| `resolved` | **Read this first.** `false` means the plan could not be resolved. It is not a claim that you have no limits — it means nothing looked |
| `subscribed` | Whether the extension subscription was found |
| `gate_reason` | Present only when mail is **not** being worked, naming why. Absent is the healthy state — branch on the key, not on an empty string. `not_subscribed` describes an organization whose `coverage` call is itself refused, so you will not normally see it here. Older deployments can still send `trial_expired` (collection paused because a former trial ended); treat it as "collection paused, upgrade to resume". Current deployments never send it, because the free tier does not expire |
| `plan` | `free` (sensor quota 2 or less: perpetual, capped at 10 mailboxes) or `paid`. Older deployments can still send `trial` during a rollout; read it as `free`. There is no trial clock: nothing here counts down or expires. Omitted when `resolved` is `false` |
| `mailbox_cap`, `mailbox_cap_enforced` | For a free organization, the protected-mailbox ceiling (**10**), and whether it is actually being enforced. Omitted when `resolved` is `false` |
| `mailboxes_active`, `mailboxes_held_by_cap`, `mailboxes_over_cap`, `mailbox_cap_reached` | For a free organization: how many mailboxes are protected, how many were found and are waiting because the cap is full, how many are still protected above the cap until the extras are moved out, and whether the cap is reached. `mailboxes_held_by_cap` is the shortfall as a **number**: how much of the estate is not covered. `mailboxes_over_cap` is normally `0`, which does not mean every mailbox is protected |
| `purge_schedule_available` | `false` means the schedule could not be **read**, so the pending-deletion fields are absent rather than rendered as "nothing scheduled" |
| `purge_scheduled_at`, `purge_reason`, `purge_days_remaining`, `purge_cancellable` | A pending deletion, why, when, and whether undoing the condition withdraws it |

`resolved: false` omits the **plan and the cap** and nothing else: the
subscription facts and any pending deletion are still reported, because those are
read separately and a failure in one does not make the other unknown.

Where a mailbox ceiling applies, mailboxes past it stay in state `discovered` —
found, and not being watched. Not `excluded` (your own scope decision) and not
`error` (a fault to fix). If a free organization has more than 10 protected
mailboxes, for example after moving down from a paid plan, the extras are moved
out of protection and reported as `discovered` too, and 10 stay protected. Mail
that was already analyzed is not deleted.

`mailbox_cap_enforced` is worth reading rather than assuming: a deployment can
resolve every organization's plan and report what *would* apply while refusing
nobody, and in that posture the cap is a number to plan against rather than one
that is turning mailboxes away.

The free tier, its mailbox cap and how to raise it are in
[Plans, the free tier, and the mailbox cap](policy.md#plans-the-free-tier-and-the-mailbox-cap).

!!! note "A paused collection is not the same as an unsubscribe"
    An organization that is still **subscribed** keeps the API even when
    collection is paused: you can search the queue, read a message and remediate
    mail that was already ingested. What stops is ingestion. An organization that
    unsubscribed loses the API as well — that is the difference between the two
    rows of `gate_reason`.

### 3. Check the connection itself

```bash
limacharlie mailsec connection test <record> --oid $OID --output yaml
```

Every requirement is probed independently and a failure names the step to fix.
`connections.state` in `coverage` summarizes to the **worst** connection, and an
organization with no connection at all reads `unconfigured`, never `ok`.

A first connection that appears to do nothing is very often a `mailsec_provider`
record that was created without `--enabled`. A disabled record is not a
connection — see [Getting Started](getting-started.md#4-connect-the-mail-tenant).

## One mailbox went quiet and the rest are fine

This is the failure with the fewest natural symptoms, so it is worth knowing by
name.

A mailbox is identified in several places that never see each other: your
provider's directory, the notification subscription built from it, the resource
path the provider echoes back on every notification, and the row the product
stored. If any two of those fold the address differently — a difference of case
is enough — notifications keep arriving and nothing claims them. There is no
error, because each attempt fails *retryably*: the item is retried rather than
reported, for days, and then dead-lettered.

**What you see:** one mailbox produces no `EMAIL_MESSAGE` events while its
neighbours on the same connection do, and `coverage` still reports it
`protected`. Nothing is in `error`.

Internally this is counted, and the **shape** of the count is the signal rather
than the value:

- a burst that decays is a connection's ownership moving between workers during a
  platform update — the new owner's discovery pass repopulates the inventory and
  every one of those retries into success;
- a trickle that never decays is a spelling mismatch, which is the fault.

If a single mailbox has gone silent while the rest of its connection is healthy,
open a support ticket naming the mailbox. It is fixable in place and it is not
something you can resolve from the console.

## Some messages never appear

A message that could not be fetched or processed is reported, not swallowed.

```yaml
op: is
path: routing/event_type
value: EMAIL_INGEST_ERROR
```

| Field | |
|---|---|
| `provider` | Which mail tenant |
| `stage` | Where it failed |
| `error` | Why |
| `external/provider_message_id` | The provider's own id for the message |
| `mailbox/id` | The mailbox, when it is known |
| `subscription_id` | The notification subscription, when set |
| `attempts` | How many delivery attempts the platform made before retiring the work item (present when the failure is a retirement, not a first-pass fetch or parse error) |
| `failed_at` | When the mail was lost, which is not necessarily when the event shipped: an organization whose connection was down for a day gets its whole backlog with the original times |

Three things about it are deliberate and worth knowing:

- **It carries no message content.** A fetch that failed has none, and a parse
  that failed must not put a hostile subject line into your telemetry as a side
  effect of reporting that it was hostile. Identifiers and a reason, nothing else.
- **It means the message will never be ingested** — it is a fact about the
  message, not about one delivery attempt. Transient failures are retried and
  produce no event.
- **It is emitted once per message**, not once per attempt.
- **It is durable.** A failure is recorded first and emitted second, so a message
  lost while your connection was down is still reported once the connection is
  back. `stage: dead_lettered` is the retirement case: a message the platform
  tried to process `attempts` times and gave up on.

Work that could not even be attributed to an organization — an undecodable
payload — is retired to an internal sink and produces **no** event in anyone's
telemetry, because an unattributable payload must not let a caller write into
some tenant's error feed.

Alert on it. Pair it with `coverage`'s `ingest_errors` block, which counts the
same failures over the coverage window (`total`, `by_stage`, plus `pending`
rows that have been recorded but not yet shipped to your telemetry and
`undelivered` rows the platform gave up shipping), with its mailboxes-in-`error`
count, its parse-degradation rate and its emission backlog. See
[Events & Automation](automation.md#watching-your-own-coverage).

## Some of the history never arrives

The historical backfill walks the mail already in a mailbox when you connect it.
Some of that mail is simply not retrievable, and that is normal rather than a
fault:

- a message deleted between the moment the provider listed it and the moment we
  asked for it;
- a message whose raw size is above the provider's own transport ceiling for the
  API we read it through.

**These do not produce `EMAIL_INGEST_ERROR`, on purpose.** That event means "this
message will never be ingested" and exists so that a mailbox quietly falling out
of coverage is visible to you. A first connection over a large estate produces
routine unretrievable history in the thousands, and putting those on the same
feed would bury every real coverage loss under mail that was never going to be
readable by anyone.

Mail the walk deliberately does not take — drafts, and sent mail on a connection
configured not to observe outbound — is not in these numbers either. That is your
policy, not a loss.

They are counted instead. `coverage` reports them in its `backfill` block:

| Field | |
|---|---|
| `messages_skipped` | Historical messages the provider would not give us, across the organization |
| `mailboxes_skipped` | How many mailboxes lost at least one |
| `mailboxes_skipped_unmeasured` | How many mailboxes these numbers cannot speak for |

Read the pair together, because the same total means different things:

- **Spread thin** — a few hundred over a few hundred mailboxes is the provider's
  size ceiling doing its job, and needs nothing from you.
- **Concentrated** — a few hundred in one mailbox is that mailbox, and is worth
  looking at. Very large mail, a mailbox being emptied while the first walk ran,
  or an archive being moved during onboarding all produce it.

Two things to know about the numbers:

- **They cover history, not live mail.** Live delivery failures are
  `EMAIL_INGEST_ERROR`, above. A mailbox can have zero skipped history and still
  be losing live mail, and the two blocks are read together for that reason.
- **They count the walk that is current.** If a mailbox's history walk has to
  start over — the provider expires the continuation we resume from if a walk is
  interrupted for long enough — the count starts over with it, so it always
  describes the walk that produced your current history rather than accumulating
  across attempts.
- **Zero is only zero next to `mailboxes_skipped_unmeasured`.** Three
  populations cannot be spoken for and are reported there rather than folded
  into the zeroes: a mailbox whose walk finished before this count existed
  (nothing restarts a finished walk, so it stays unmeasured for good), a walk
  that was already under way when the count arrived (until it restarts), and
  every mailbox of a connection with `backfill_days: 0`, which is marked done
  without ever being walked. If most of your mailboxes are unmeasured,
  `messages_skipped: 0` means "we cannot tell you", not "nothing was lost".

Skipped history does **not** hold `backfill.complete` open. A page containing a
message the provider refuses has still been walked, and waiting on mail that
cannot be retrieved would leave the progress bar short of 100% forever.

!!! note "A mailbox we cannot read is a different number, and it *does* hold `complete` open"
    `messages_skipped` is history the provider refused one message at a time. A
    protected mailbox whose history *page* fails three walks in a row is parked
    instead, counted in `backfill.mailboxes_unreadable` — a subset of
    `mailboxes_pending` — and retried after a cooldown. Parking does not make
    history covered, so `complete` stays false while one exists. A backfill that
    is stuck short of 100% is this number, not the skipped one.

## A short gap right after a platform update

Each mail connection is owned by exactly one worker at a time, and that ownership
is what holds the provider credentials, the compiled rules and the resolved
policy. On a rolling update the outgoing worker **releases** its connections
before it stops rather than letting them lapse, so another worker picks them up
in the time it takes to notice — seconds, not minutes.

The failure mode this replaced is worth knowing because it is what a gap looks
like: a lapsed ownership is only re-acquirable after a grace period, so a worker
that is killed rather than drained leaves that connection dark for the length of
it. Mail arriving in that window is not lost — the provider's notification is
retried and ingested by the new owner — but it is judged late, and that lateness
is deliberately **not** counted in the
[time-to-verdict number](pipeline.md#time-to-verdict), which measures live
ingests only.

If you see a burst of retries that decays after an update, that is this and it is
expected. A burst that does not decay is not.

## "Why does my organization have a `mailsec` installation key?"

Email Security ships its telemetry the same way every other LimaCharlie data
source does. Each connection authenticates with an installation key tagged
`mailsec`, and its mail appears as one sensor per mailbox on platform `email`,
plus one connection-level sensor named `mailsec-<connection name>`.

**One key per connection**, and it is *ensured* rather than minted: the id is
derived, so the same connection reconnecting — after an update, a failover or a
restart — reuses the key it already has instead of creating another. An
organization with two mail connections has two such keys and stays at two.

If you are looking at far more `mailsec`-tagged installation keys than you have
mail connections, that is the signature of an older build that minted one per
connection attempt rather than reusing one. It is fixed, and the surplus keys are
inert — but telling them apart from the ones your connections are actually using
is not something the console shows you, so **open a support ticket rather than
deleting them by hand.** Deleting a key a connection is using costs that
connection an ingestion gap.

## We unsubscribed — what happens to our data?

Unsubscribing deletes nothing immediately. It stops ingestion (above) and starts
a clock.

| | |
|---|---|
| **30 days** after unsubscribing | Everything Email Security holds for the organization is permanently deleted |
| **Resubscribing inside those 30 days** | Cancels the scheduled deletion, and ingestion resumes |
| **Deleting the organization** | Everything is permanently deleted after a **7-day** grace period |

The 30 days exist so that an accidental unsubscribe, a lapsed card or a
reorganization of who pays for what is recoverable. Nothing can reconstruct last
month's mail once it is gone.

**You are told twice.** A notice is delivered to the organization's error stream
when the deletion is first scheduled, and again in the final seven days. Both
name the exact date and say plainly that resubscribing before it cancels the
deletion and that nothing has been deleted yet. They arrive on the same rail the
subscription gate speaks on, so there is one place to look for "Email Security is
telling me something".

`coverage`'s `entitlement` block carries the same facts as data —
`purge_scheduled_at`, `purge_reason`, `purge_days_remaining` and
`purge_cancellable` — so you can check without waiting for a notice.

What a deletion removes, and how it differs from the retention clocks that run on
their own, is in
[Data retention and deletion](policy.md#data-retention-and-deletion). Asking for
one immediately is a [tenant purge](cli.md#the-tenant-purge-is-irreversible).

## Actions report `alert_only` and nothing moves

An organization with no automation in `enforce` mode is in alert-only mode, and
that withholds **every** action — including one a person starts from the console,
the CLI or the API. The response carries `force_required: true`. Either repeat
the action with `force` (the console asks *"Quarantine anyway?"*, the CLI takes
`--force`) — see
[Forcing an action in alert-only mode](remediation.md#forcing-an-action-in-alert-only-mode)
— or, if the organization should act on its own, put an automation into
[`enforce`](policy.md#mode).

## A policy record has no effect

A `mailsec_policy` record that is **disabled** in the Hive is not applied — very
often it was written without `--enabled`. The organization's error stream says so,
under component `mailsec/policy`, about once a day while the record stays
disabled (each collector instance keeps its own schedule, so a busy deployment
can show the notice more than once a day):

```text
mailsec_policy record "<name>" is DISABLED and is NOT in force. If that is not intended, enable the record; the organization's other policy records are still applied.
```

If you disabled it on purpose, nothing is wrong. Otherwise enable it:

```bash
limacharlie hive enable --hive-name mailsec_policy --key <name> --oid $OID
```

## Quick reference

| Symptom | Where it is reported |
|---|---|
| No mail at all | `extension list` **first** (a `403` from `coverage` means unsubscribed), then `coverage.connections` and `coverage.entitlement.gate_reason` |
| A connection in error | `mailsec connection test <record>` — each requirement, independently |
| Mailboxes found but not watched | `coverage.mailboxes.discovered`, plus `mailbox_cap` where one applies |
| Individual messages missing | `EMAIL_INGEST_ERROR`, `coverage` parse-degradation rate |
| History incomplete after onboarding | `coverage.backfill.messages_skipped` and `mailboxes_skipped` — read as a pair; `mailboxes_unreadable` for a walk that is stuck |
| Judged but not emitted | `coverage` emission backlog |
| Slow verdicts | `coverage.overview.processing_latency_p95` — and its `basis`, which includes your provider's own notification delay |
| Automations decided but nothing moved | Action `result: alert_only` — see [`automations`](policy.md#automations) |
| A person's action reports `alert_only` | Alert-only mode withholds every action — [force it](remediation.md#forcing-an-action-in-alert-only-mode) |
| A policy record has no effect | A `mailsec/policy` error naming the record as `DISABLED` — see [above](#a-policy-record-has-no-effect) |
| A verdict you disagree with | [`message revisions`](detections.md#revising-a-verdict), and the `top_signals` on the message |
| Data scheduled for deletion | `coverage.entitlement.purge_scheduled_at` |
