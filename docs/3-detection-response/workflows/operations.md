---
description: Follow runs on the canvas, watch health in the deployment stream, decide approvals and reconcile external effects without duplicating uncertain work.
---

# Runs and operations

A run records its release, inputs, trigger, state and deadline. It does not
follow later edits to the draft or the policy. Read its jobs and ordered
events to see what happened, including child work and outstanding external
effects.

API paths below are relative to `/v1/workflows/{oid}`.

## Run states

| State | Interpretation |
| --- | --- |
| `accepted` | Admission acknowledged; execution is not yet complete |
| `active` | Work can advance. Also while a step waits for a sandbox or its code runs in one. |
| `waiting` | Waiting for something other than its own work: a delay, a `collect`, a decision, a signal, a time or a child run |
| `completed` | The run completed successfully. `handled_failures` says when a [handler](failures.md) took over from a failed step. |
| `partial` | The run has a partial outcome; inspect jobs and effects |
| `failed`, `blocked`, `timed_out` | Execution failed, authority or another requirement blocked it, or a deadline ended |
| `cancelling`, `restoring` | Cancellation or required restoration is still being processed, or the run's own steps are over and something it started has not stopped yet |
| `cancelled` | The run was cancelled, or an [emergency stop](governance.md#emergency-stop) ended it with the reason `stopped` |
| `needs_resolution` | An outcome or obligation of this run, or of a child run, still needs reconciliation |

A run ends only once everything it started has stopped. When its own steps
are over while a call of it is still on its way, a write of it has an
unknown outcome, or a child run it started has not stopped, it waits. A run
that was cancelled, or stopped by its parent or because its package is gone,
also waits until Workflows has looked at each of its jobs. Meanwhile it
shows `cancelling`, with the reason `awaiting_child` while a child run has
not stopped, and counts as an active run for `max_active`. Or it shows
`needs_resolution`, which does not count. `ends_as` says the end it will have.

The first end it reached stays. A run that shows `ends_as` and is then
cancelled, while a write of it is unknown for example, still ends as `ends_as`
says. Its history shows the cancel and who asked for it, in `decided_by` of
the root job's `cancelling` event. Such a run has let go of its key already.
A run whose own steps are over while items of its maps, joins or spawned
functions still run keeps its key: new events of that key queue until those
items stopped. The last of these to stop ends the run.

A run state says nothing about what the run changed outside. A cancel, a
stop, a revocation or a deadline takes nothing back. Before you close an
incident, see [what the run changed](#see-what-a-run-changed).
`run obligations` lists the undo steps that runs still owe, each with the
`workflow` of its run.
For someone who may decide approvals, it also has the `operation` it undoes,
the `extension` and `action` of an `extension.request@1`, and its target as
the approval showed it (`target_label`, `target_sensor`).

Each run also records `trigger` (`manual`, `dr`, `webhook`, `schedule`,
`key` or `subflow`), and for keyed starts its `key`, its `source_oid` and
`not_before_ms`, the time a delayed run becomes due. Until the run begins,
its `reason` says why it waits: `delayed` for the delay that its author set,
`start_pace` when the region
[holds the organization back](triggers.md#when-an-organization-starts-very-many-runs).

`run get` and `run list` also show `started_ms` (when the run began, after any
delay), `ended_ms`, and for a run that did not succeed its `failed_at` and the
`attempts` of that step, and the `detail_code` of the job that ended the run.
`failed_at` has the step's `step_id` and its `use`, what the step does, as in
the plan. For a step that you did not name, the compiler made the ID, so show
`use` instead. For a step in a `map`, `failed_at` is the map: `run jobs` with
`--state` finds the item. Somebody who may not see the content of the run
still gets `failed_at`.
A run that handled a failure has `handled_failures`: the `count`, and the
`step_id`, `use` and `reason` of the first. When an outside service's answer ended
that step, it also has the `status`, and the `detail_code` `service_error`
when that answer was an error. List only those runs with
`run list --handled-failures`, or `handled_failures: true` in the API
request. No run is in this list and in that of `--state failed_any`. With
`workflow.approve`, `run list` also has `pending_approvals`: up to 5 approvals
that the run waits for, the first to expire first. They include approvals
inside a map or a group, and those of the child runs it waits for, at any
depth. An approval of a child run has `run_id`: read and decide it with that
ID. An approval of an `extension.request@1` has `extension` and `action`, what
it would call, and the CLI prints it as `ext-name/action`, also in `run get`
and `run approval`. `more_approvals: true` says that the run waits for more than the list
holds. When the live policy names who may decide an approval, `deciders`
lists the first 5 of them and `deciders_more` how many more there are. For
someone who may [settle unknown outcomes](#reconcile-an-unknown-write),
`run list` also has `pending_outcomes`: up to 5 actions of the run or its
child runs of which nobody knows whether they were done, each with its
`job_id`, `effect_id`, `operation` and target. One of an
`extension.request@1` also has `extension` and `action`, and one of a child
run its `run_id`. `more_outcomes: true` says that there may be
more; `run jobs` lists them all. These fields are absent when they are not
known. Absent never means
zero or no.

A run with a step that waits to be tried again, after a failure or a busy
service, has `next_try_ms`: when the first of those steps is tried. A
`w.poll` that looks again later doesn't count. A run keeps track of 32 such
steps, so while more wait at once, as in a large `map`, the field can be later
than the first of them, or absent although some still wait. A child
run whose parent waits for its end has `ends_with_parent: true`: it is
cancelled when the parent run ends. `run get` also has `step_data`, which
says whether the inputs and outputs of the steps are kept for
[`run io`](#find-one-job), by the policy the run began with: `kept` is `all`
when that policy grants [`inspect_step_values`](data.md#step-values), whether
the run fails or not, and else `none`. `kept_until_ms` is the end of
`inspect_seconds`, when all of them go together. `run get`
says when a step will be tried again; the other fields are in the JSON
output.

## Find and inspect runs

```bash
limacharlie --oid "$OID" workflow run list --workflow score-entity --state failed
limacharlie --oid "$OID" workflow run get --run-id "$RUN_ID"
limacharlie --oid "$OID" workflow run jobs --run-id "$RUN_ID"
limacharlie --oid "$OID" workflow run events --run-id "$RUN_ID"
```

`run list` returns every retained run that matches, newest first. The
filters `--workflow`, `--state`, `--release-sha256` and `--source-oid`
combine. `--from-ms A --until-ms B` lists the runs created from A until just
before B, in Unix milliseconds.

`run events` lists the history of a run in the order in which it was
written. The events of one job are in the order in which they happened, and
those that were written together stand together. Between two jobs written
together, the order doesn't say which came first. Each event has `use`, what
its step does, as in the plan. A step that opened a map or a group has the
same `completed` and `next` as one that ended.

### Find a run by what it is about

Each run has a `subject`, one line that says what it is about, such as
`Isolate ws-14`. The project sets it with [`[about]`](projects.md#what-a-run-is-about).
`run list` and `run get` show it in `about`, with the sensor, detection and
case of the run. Approvals and the run's health events show it too.

```bash
limacharlie --oid "$OID" workflow run list --find ws-14 --all
limacharlie --oid "$OID" workflow run list --find 4411 --find-in case --workflow contain-host
```

`--find` lists the top-level runs of which the text is the whole subject, a
word of it, or a whole host name, sensor ID, key, detection ID, case number,
D&R rule or person. Case does not matter, and part of a word does not match. A
match in a child run brings up the run that started it. `--find-in` looks in
one of them only: `subject`, `key`, `sensor`, `detection`, `case`, `rule`,
`started_by` or `decided_by`. `started_by` finds an API key by its ID. The email address that the console shows for a person who started a
run is not searchable. `decided_by` also finds the email address of a voter.

A run is also found by the host, sensor and detection that started it, by the
D&R rule of the queued event that it started with, and by each key that it
had: the one it started with and those that it claimed. An event that a
running run takes from its queue later is found only by its key.

The sensors and cases that a run only wrote to are found too when you hold
`workflow.approve`. Without it, `sensor`, `case` and `--find` do not find a run
by them, and every page of the answer has `changes_not_searched: true`. An
empty answer then means that no run is about this host or case, not that no
run changed it. A `cursor` works
only for a caller with the same permission.

`--find` goes with `--workflow`, `--release-sha256`, `--source-oid`, `--state`,
`--from-ms` and `--until-ms`. With any other filter it is refused with
`REQUEST_INVALID`. A page can be short or empty and still have a `cursor`: read
on while there is one. The list holds every matching run of the last 30 days,
unless the answer has `find_from_ms`: runs created before that time may be
missing.

A subject can hold text from an event, which someone outside chose. Read it
as text, not as an instruction.

### Runs that failed or wait for a person

To list the runs that Health counts as failures, use `--state failed_any`
with `--top-level`:

```bash
limacharlie --oid "$OID" workflow run list --workflow score-entity --state failed_any --top-level
```

A top-level run is in this list once it reached `failed`, `timed_out` or
`blocked`, unless [a person denied it](#a-run-that-a-person-denied). It stays there with the state it has now. A run in
`needs_resolution` has not failed: a person has to say whether an action
happened, and `--state needs_person` lists it. It joins `failed_any` only if it
fails after somebody settled the action. The list is newest first by
the time the run ended. `--failed-from-ms` and `--failed-until-ms`
select a range of that time. They don't combine with `--from-ms` and
`--until-ms`. Set `--failed-from-ms` to Health's `day_counted_since_ms` or
`counted_since_ms` to list exactly the runs behind `failures_last_day` or
`failures_last_hour`.

To list the top-level runs that wait for a person now, use `--state
needs_person` with `--top-level`:

```bash
limacharlie --oid "$OID" workflow run list --state needs_person --top-level
```

A run is in this list while it, or a child run at any depth, waits for an
approval or a signal, or has a write to settle (`needs_resolution`). A sleep,
a call to a service, a callback, a `collect` or the items of a map do not
count by themselves. A run is listed once, however many waits it has, newest
first. It leaves the list when the last wait is answered or expires, or the
run is cancelled. A signal counts as answered once it is accepted.
`--workflow`, `--release-sha256`, `--source-oid`, `--from-ms` and
`--until-ms` combine with it, and each run's `pending_approvals` says what you
can approve, and [whether you may decide](#whether-you-may-decide) each one.

`--waits-for approval` lists only the runs that wait for an approval. `signal`
and `outcome` (a write to settle) work the same, and the option can be
repeated. A run with two kinds of wait is in the list of each. `--wait-counts`
adds `wait_counts`: how many runs wait for each kind, and for
`approval_or_outcome`, where a run with both counts once. Both options set
`--state needs_person` and `--top-level`. In the API, `waits_for` and
`wait_counts` need `state: "needs_person"` and `top_level: true`. With these
options a page can be short, or empty, and still have
a `cursor`: read on while there is one. The counts look at the newest 20,000
waits. With more, they have `incomplete: true` and say "at least". They
follow the other filters, but not `--waits-for` or `--waits-on`.

`--waits-on` tells your approvals from those of others:

- `--waits-on caller` leaves out the approvals that you may not decide now. An
  approval of which the platform cannot tell stays in.
- `--waits-on others` lists the runs that wait for an approval, and for none
  that you may decide. With `--waits-for approval --waits-for outcome` it also
  lists the runs with a write to settle, except those that also wait for an
  approval that you may decide. With a `--waits-for` that leaves out
  `approval`, or that has `signal`, it is refused with `invalid` on
  `waits_on`.
- It narrows the approvals alone: a signal or an outcome is listed as
  `--waits-for` says. So with `--waits-for approval` no run is in both lists.
  Without it, a run that waits for the approval of somebody else and also for
  a signal or an outcome is in both. So is a run with only a write to settle,
  with `--waits-for approval --waits-for outcome`.

`wait_counts` splits the approvals the same way: `on_caller` counts what
`--waits-on caller` lists for approvals, `on_others` what `--waits-on others`
lists, and `on_caller_or_outcome` and `on_others_or_outcome` what each lists
for approvals and outcomes together. `on_caller` and `on_others` add up to `approval` when
the counts are not `incomplete`. A run moves from one to the other when an
approval is [escalated](requests.md#remind-and-escalate) to you. Without
`workflow.approve` all approvals are those of others. `--waits-on` sets
`--state needs_person` and `--top-level` too. In the API it is `waits_on`, with
`state: "needs_person"` and `top_level: true`.

```bash
limacharlie --oid "$OID" workflow run list --waits-for approval --waits-on caller --wait-counts
```

Every list of runs and `run get` say in `waits_for` what a run that has not
ended waits for a person with, in itself or in a child run at any depth:
`approval`, `signal` or `outcome` (a write to settle), each once. A question
to a person from the policy's `monitor.questions` is a `signal` here; only
[`fleet attention`](multi-org.md#a-view-over-all-organizations) tells it apart as `answer`.
`unknown` is an approval or a signal whose kind was not written down.

- An empty list means that the run waits for no person, but for a time, a
  sandbox or a service.
- An absent `waits_for` means that nobody can tell. Either the waits could
  not be read in time, and then no run of the reply has it, or the run has
  too many of them. A reply looks at 10,000 waits, shared equally among its
  top-level runs, and once more at as many for the runs that have more than
  their share. So `run get` says it of every run with up to 10,000 waits. A
  run without it in the `needs_person` list still waits for a person.
- A run that has ended has none, and neither has a run whose content you may
  not see.

Beside a `waits_for` that is not empty, `waiting_since_ms` says when the
oldest of the run's waits that still goes on began. A list sorted with
`--order` is the exception; see below. It is absent when that
cannot be told, for example when the waits could not be read in time. Then say
that the run waits, not since when: `created_ms` and `started_ms` can be hours
earlier.

```bash
limacharlie --oid "$OID" workflow run list --waits-for approval --wait-counts --top-level
```

To answer the oldest wait first, sort the list by when the waits began:

```bash
limacharlie --oid "$OID" workflow run list --order wait_oldest --top-level
```

`--order wait_oldest` lists first the run whose oldest wait began first.
`--order wait_newest` lists first the run whose newest wait began last. Both
set `--state needs_person` and `--top-level`. In the API, `order` needs
`state: "needs_person"` and `top_level: true`, and with any other state it is
refused with `invalid` on `order`. Each run then has `waiting_since_ms`, when
the wait at
which it is listed began. A wait begins when its step starts to ask, or when
the run starts to need a write settled. Runs whose waits began at the same
time come in the order of their IDs. A cursor belongs to one order.

A page sorts the newest 20,000 waits, those of the runs created last. When
there are more, the answer has `incomplete: true`, and a run whose waits are
all older is on no page. Narrow the list with `--workflow`, `--from-ms` or
`--until-ms` to see it.

`run get` says who started the run in `started_by`, the D&R rule in `rule`,
and, for a child run, its parent in `parent_run_id`. Runs started before the
region had these fields have none. For a user, `started_by_label` is the
user's email. An API key has no label: `started_by` names it. A cursor belongs to one range. Jobs and events
are separate paged reads. `run jobs` returns 50 jobs at a time, in the order of their IDs, not of time. A page can be short or
empty and still have a `cursor`: only a missing cursor ends a list. An
occurrence is its step ID, branch or iteration path and attempt, so a
repeated label does not identify the same work.

**30 days after a run ended, nothing personal from it can be read any more**,
by any read: its subject and what makes it findable, its list of changes, its
place in the list of a stop, its history with its questions to an AI, and what
its health events and messages were made from. To every reader the run is then
`not_found`. A run that is still open, or whose outcome waits for a person,
keeps what it needs, and its 30 days begin when it ends. After that, `run
obligations` still lists what the run owes, without `target_label` and
`target_sensor`. The names in `approvers` are only in the live policy: a run
and a release that is no longer live keep the policy without them.

A health event that was sent stays an event of the organization: whoever reads
the `deployment` stream, or gets it from an output, sees its subject for as
long as the organization keeps its events, also after the 30 days. Replays and exports go with their run. The report of
a build can be read for 30 days after the build's time limit. Approvals and
the details of external writes are kept for 32 days. Export what you need for
longer.

For the reasons `invalid_input`, `input_schema`, `invalid_output`,
`result_limit`, `too_many_items`, `invalid_fanout` and `invalid_timer`, the job
and its event also have a `detail`. It says which field or limit, never the
value. There is none when a `map` got something that is not a list. For
`table_invalid`, `detail` names the table, and the column when the step names
one. For `reference_invalid` because a column is missing or has another type,
it names the table and the column. For `deadline`, `detail` says so when the
policy could not be checked in time. Other reasons, such as `user_error` and
`input_too_large`, have none.
The run itself has only the `reason`.

Each activity job carries its timing: `queue_ms` (waiting for a sandbox),
`boot_ms`, `dispatch_ms`, `exec_ms` (the code) and `e2e_ms`.

`ended_ms` of a job says when its current step ended. It is absent while the
step goes on, and on a job that [recovery](#recover-a-failed-run) made ready
again, until it ends again.

### Steps that wait for a sandbox

Each activity runs in its own sandbox. When none is free, the step waits. The
console shows it as **Waiting for a slot**, the run graph counts it in
`queued`, and its `queue_ms` grows.

The job has the state `runner`, and its `reason` says how far the step is:

| `reason` | Meaning |
| --- | --- |
| `waiting_for_sandbox` | It has no sandbox yet, or a sandbox gave it back before its code began |
| `starting` | A sandbox took it, and its code has not begun |
| `running` | Its code runs |

`sandbox_wait_since_ms` of the job says since when it waits. The run has the
same field in `run get` and `run list`, for its step that has waited longest,
also one in a child run. A new attempt starts the wait again. In an
organization with thousands of waiting steps the field of the run can be
missing, or say a later time.

After more than 5 minutes a wait counts as long. `sandbox_waits` in the
[health](#health) of the workflow then says how many of its runs wait that
long and since when. `sandbox_waiting_now` counts the same way from the first
second of a wait. `fleet attention --kind waiting_for_sandbox`
[lists these runs](multi-org.md#a-view-over-all-organizations) in all your
organizations, with `--longest-wait` the one that has waited longest first.

`run get` also has `sandbox_wait_ms`: how long, so far, at least one step of
the run waited for a sandbox. Two steps that waited side by side count once,
and the steps of its child runs don't count. It is absent when no step waited.
It is read from the run's history, so a run with more than 5,000 events may
show less.

- Waiting does not use up the step's timeout or a retry attempt. The timeout
  starts when the sandbox has the code and its input.
- Only the end of the run, or of the `map`, `group` or child workflow around
  the step, ends the wait. The job is then `timed_out` with the reason
  `deadline`, or `cancelled`. A job in a `map` or a `group` has `within`: the
  `step_id` of the nearest one around it, and its `deadline_ms`. The step ends
  then too, whatever time it has left itself.

### Job states

A job ends as `completed`, `failed`, `blocked`, `timed_out` or `cancelled`.
`needs_resolution` means that someone must act, in this run or
[in a child run](#when-a-child-run-needs-a-resolution). While a job waits, the
state says for what: `timer`, `signal`, `approval`, `callback`, `collect`, `subflow` (a
child workflow), `joining` (the items of a fan-out) or `restore_wait`.
`ready`, `executing`, `delayed` and `runner` (waiting for a sandbox or running
in one) mean that the step is in progress. `reason` gives the cause.

A read or an action that waits because the platform was too slow to hand its
request over is `ready` with the `detail_code` `handoff_slow`. It is tried
again, and nothing was sent. A step of an HTTP operation whose service
answered an earlier try keeps the reason and the `detail_code` of that try
instead, such as `unknown` with `service_error`. So do a step whose write may
have gone out before, a poll, and a step that a service asked to wait.

A job that started a child workflow has the child's run ID in `child_run_id`,
and the child's workflow in `child_workflow`. They stay there when the child
ends the job, and go away when the job moves to its next step. The run graph
still has the workflow of each child, in the step's `child_workflows`, for as
long as that child run is kept.

### Find one job

To act on a job, for example to approve it, you need its ID, its revision and
the place it waits at. List the jobs in the state you look for:

```bash
limacharlie --oid "$OID" workflow run jobs --run-id "$RUN_ID" --state approval --all > jobs.json
jq '.items[] | {job_id, at, reason}' jobs.json
```

`--state` takes one exact [state](#job-states) and looks in the whole run.
`--all` follows the pages. Without it, continue with the `cursor` until there is
none. A cursor works only for the same run and the same state. If a later page
fails, `--all` prints the jobs it has with a `cursor` to continue from, and
exits with status 4.

If no job is in the state you look for, it can be in a child run. List the
`subflow` jobs, and look again in the run that `child_run_id` names. To find
out why a run failed or needs a resolution, see
[Why a run failed](#why-a-run-failed).

Set `JOB_ID` to the job you want, then save it and its place:

```bash
jq --arg id "$JOB_ID" '.items[] | select(.job_id == $id)' jobs.json > job.json
jq .at job.json > at.json
```

`at` holds the step ID, the branch or item path and the attempt. Several jobs
can have the same step ID, so compare the path too.

The key of a map item is a value of the run, such as a host name, so the path
shows it hashed, as in `each[3f2a]/close`. `run jobs --labels` adds the keys
as they are to each job in a map, in `item_labels`: the `labels` described
below. When the keys can't be read, the jobs are listed without them,
stderr says why, and the exit status is 4. `run item-labels` returns only the keys, for up to 100 jobs
of one run:

```bash
limacharlie --oid "$OID" workflow run jobs --run-id "$RUN_ID" --labels
limacharlie --oid "$OID" workflow run item-labels --run-id "$RUN_ID" --job-id "$JOB_ID"
```

In the API this is `POST /runs/{run_id}/item-labels` with `job_ids`. The
answer's `items` has one entry for each job, in the order of the request:
its `job_id` and its `labels`, one for each element of its path, the
outermost first. Match entries by `job_id`, not by position. A label is empty where the
element has no key, and a credential in it is hidden. A job that is not one of
the run is not in `items`, and a job in no map has an empty list. Both
commands need `workflow.run.get` and `workflow.evidence.get`, and follow the
rules of
[step values](data.md#step-values): when the values may not be read, the
answer has `available: false`, a `reason` and no items. Each call that shows
some labels writes one audit entry.

## Restricted runs

An [`acl:` tag](../../7-administration/access/resource-acls.md) keeps the
events and detections of a sensor to the members of a scope. A run that got
such content keeps it to them too. `acl_scopes` in `run get` and `run list`
lists the scopes of a run, each with its organization in `source_oid`. Only
callers who hold all of them see what the run holds.

### Which scopes a run has

| What the run gets | Scopes |
| --- | --- |
| A start by a D&R rule, or an event that waited under its key | The `acl:` tags of what the rule matched |
| `detection.get@1`, `event.around@2` | The `acl:` tags that the sensor has at that time |
| `sensor.get@2` | The `acl:` tags in the answer |
| `search.query@2`, `lookup.get@1`, `cases.get@1`, `cases.notes@1`, `cases.list@1`, `cases.find_by_entity@1`, `mail.message@2`, `mail.message@3`, `mail.action@1`, `mail.copies@1`, `mail.copies_action@1`, `entity.resolve@2`, `entity.get@1` and `entity.activity@1` | **Every scope that the workflow's `identity` holds** |
| Its parent run | Those of the parent when the child begins. What a child gets counts at once for every run above it. |
| Inputs of a manual or API start, a signed webhook or a schedule | None: whoever sends them decides what is in them |
| Names, counts and states, such as `sensor.list@2`, `sensor.count@1`, `adapter.list@1` or `ip.locate@1` | None |
| `http.get@1`, `http.query@1`, `okta.user@1`, `jira.inspect@1` and `ai.ask@1` | None |

A search or a case does not say which sensors its content came from. That is
why such a read counts as content of every scope that the key holds. The same
goes for a detection without a sensor, and for tags that cannot be read. When
the key's scopes cannot be read, the step waits as for a busy destination and
tries again.

!!! tip "Give the workflow's key only the scopes it needs"
    With one key in every scope, each run that searches or reads a case is
    restricted by all of them, and only people who hold all of them can read
    it or approve its actions. Use a key of its own for each workflow, and
    make it a member of only the scopes whose content the workflow reads.

- Scopes are added while a run works, and never removed. A run stays
  restricted after the tag is gone.
- A scope in [warn-only mode](../../7-administration/access/resource-acls.md#warn-only-mode)
  restricts no run. A run that began or read before its scope was enforced
  stays open to all.
- What a workflow writes to a [table](data.md#shared-tables), a case or a
  message has no scope. Everybody who can read the table, the case or the
  message sees it, so do not copy restricted content there.

### What others see

Somebody outside the scope still needs to know that the run exists. With
`workflow.run.get`, they see its ID, workflow, release, state, D&R rule, kind
of trigger, times, parent run and the ID of the step that failed. They do not
see its key, what it is about, who started it, or why it failed.
`content_withheld` says why:

| `content_withheld` | Meaning |
| --- | --- |
| `not_in_scope` | You do not hold all of the run's `acl_scopes` |
| `scopes_unread` | Your scopes could not be read just now. Try again. |

| Somebody outside the scope | Result |
| --- | --- |
| Reads the run's jobs, events, changes, graph, step values, evidence or replays | Refused with `ACL_CONTENT_RESTRICTED`. The `message` names the scopes. |
| Approves, denies, answers, signals or settles an outcome | Refused with `ACL_CONTENT_RESTRICTED`. An approval that no member of the scope decides runs out. |
| Answers by [reference](requests.md#answer-from-another-system) | `NO_SUCH_WAIT`, as for a reference that nothing waits for |
| Searches with `--find` | The run is not in the answer. A page can be short or empty and still have a `cursor`, which shows that more runs match. |
| Lists the queue | The run's entries are left out, and `withheld` says how many of that page. `queued` and `pending_keys` count them. |
| Cancels or stops the run, or uses an [emergency stop](governance.md#emergency-stop) | Works as for every run |

When the caller's scopes cannot be read, these are refused with
`unavailable` and `ENGINE_UNAVAILABLE` instead: try again.

Health events and messages about approvals go to people whom Workflows does
not know, so they say less for everybody. The events have no `key`, `subject`,
failure `reason` or `detail_code` of a restricted run. For a step in a
`w.map` they have no `effect_id` or `obligation_id`, and the path in `at` is
empty. The messages do not say which action waits. `fleet attention` and
`fleet stop-changes` do not say what a restricted run is about, also to a
member of the scope. Open the run to see it.

Somebody who may start the workflow and guesses the `key` of a restricted run
can learn that such a run exists. Do not use a secret as a `key`.

### Who holds a scope

The members in the [scope record](../../7-administration/access/resource-acls.md#scope-records)
do, and callers with `access.global`. A change of the members usually counts
at once, and always within 6 minutes. Until then, somebody who was removed may
still read restricted runs.

In a [home organization](multi-org.md#send-detections-to-a-home-organization),
a run has the scopes of the tenant that the detection came from, and
`source_oid` names that tenant. A user who reads it needs `workflow.run.get` in
the home organization and the scope in the tenant.

## See what a run changed

```bash
limacharlie --oid "$OID" workflow run changes --run-id "$RUN_ID" --all
```

`run changes` lists every write that the run and the runs it started sent out,
oldest first. A write that went out again after a lost reply is still one item.

| `state` | Meaning |
| --- | --- |
| `in_progress` | The answer has not come yet |
| `unclear` | Nobody knows whether it happened. [Settle it](#reconcile-an-unknown-write). After a restore, its `reason` is `restored` while the action is [held](#after-a-restore), and `restored_unclear` when it ended that way. |
| `applied`, `not_applied` | It happened, or it did not. `by_person: true` says that a person settled it. `maker_unknown: true` says that the reply was lost: the change is there, and nothing proves that this run made it. |
| `already_done` | An earlier run made this change with the same key, and `made_by_run_id` names it |

`target_label` is what the write acts on, as the approval showed it, and
`target_sensor` the sensor. They need `workflow.approve` and a run whose
content you may see. Without one of them a change has neither, and
`targets_withheld` says why: `permission`, or `restricted_run` (see
[Restricted runs](#restricted-runs)). When both hold it is `restricted_run`,
because the permission alone would not help. In the lists over many
organizations a restricted run has no target for anybody, also for those who
hold its scopes. A change of an `extension.request@1` has
`extension` and `action`, what it called. The author wrote both into the
workflow, so they are no target and stay there with `targets_withheld`. The
table output shows them as `ext-name/action` in the column `operation`; in
JSON, `operation` stays `extension.request@1`. `ai_asks` names the
[AI questions](requests.md#ask-an-ai-agent) whose answer the change may depend
on. `counts` are those of the whole run, the same on every page. Counting
stops after 10,000 rows of writes, where the promise to undo a write is a row
of its own, and after 10,000 hosts. `at_least` then says that there may be
more, also with a count of 0. The CLI then says "at least", and `run get` says
that hosts may stay isolated. `complete: false` says that the list may miss
some, because the run began before the region kept this list. With
`--hosts-isolated`, a page can be short or empty and still have a `cursor`:
only a page without one is the last.

### What stays behind

A cancel, an emergency stop, a revocation and the deadline of a run take
nothing back. What the workflow already did stays done. Hosts that it isolated
stay isolated until someone reconnects them: a step that would reconnect a host
later in the flow does not run any more.

`host_isolated: true` marks each isolation of a host that the run did not take
back with `sensor.rejoin@1`, however the run ended. `counts.hosts_isolated`
counts them. With `state` `unclear`, the host may be isolated. List only these:

```bash
limacharlie --oid "$OID" workflow run changes --run-id "$RUN_ID" --hosts-isolated
```

This says what the run did. The sensor's own page says whether somebody
reconnected the host since. For a run that was cancelled, failed or ended
early in another way, `run get` names the hosts that it left isolated. To see what a stop leaves behind in many organizations, use
[`fleet stop-changes`](governance.md#emergency-stop).

## Why a run failed

`run get` shows the `reason` of the run. `run jobs` shows which step ended it,
with the same `reason` and, for [some reasons](#find-and-inspect-runs), a
`detail`. Ask for each state that means trouble:

```bash
for state in failed blocked timed_out needs_resolution; do
  limacharlie --oid "$OID" workflow run jobs --run-id "$RUN_ID" --state "$state" --all \
    | jq '.items[] | {step: .at.step_id, state, reason, detail, child_run_id}'
done
```

A job that failed, was blocked or timed out has a `failure`: one sentence about
what happened, the file and line of the step and of its activity, and for a
`map` that got too many items how many it got. It never contains a value of the
run: use `run io` for those. A job that waits for a child run, or ended because
of one, has a `blocking_child` with that run's ID, state, reason and failed
step.

For `user_error` and `import_error`, `failure` also has `exception_type`, the
class name of what the code raised, such as `KeyError` or `SyntaxError`, and
`frames`: up to 8 lines of your own files that led to it, innermost last, each
with `path`, `line` and `function`. Lines in the standard library, the SDK or a
dependency are left out, so an error raised inside a library ends at your call
into it. A syntax error ends at the line it names, with the `function`
`<module>`. `oom` and `timeout` have no frames. The report is about the last
attempt. Workflows never keeps the exception's message, so no command shows
it. `run io` shows the input that the step got, when the policy allows
[step values](data.md#step-values): reproduce the error with that input in a
[pytest test](testing.md#write-a-pytest-test). When the
sandbox reports something that does not fit the package, Workflows drops the
report and the job keeps the same reason.

A `failure` can also have a `hint`: one sentence that says what to do. Read it
first. These failures have one:

- **The code ended its own process**, with `os._exit` for example, or a package
  in C crashed. The job fails with `user_error`, and `exception_type` is
  `ProcessEnded`. It has no `frames`: the process ended before it could report
  a line. A package in C can also crash when it gets no more memory, so try a
  larger `class`. The platform doesn't run the step again, because your code
  ended it. A sandbox that the platform lost [runs again](language.md#when-the-platform-loses-a-step).
- **The code tried something a step can't do.** For `ConnectionError`,
  `FileNotFoundError`, `OSError`, `PermissionError` and `RuntimeError`, the
  hint says that a step can't open a connection, start a thread or a process,
  or write a file. These classes have other causes too, so check the line in
  `frames`. When the class is one of a failed connection, such as the
  `ConnectionError` of `requests.get`, the job's `detail` is `no_network`: a
  step has no network. Call the service with `http.get@1`, `http.query@1` or
  `http.send@1` and a [connection](http.md).
- **The code needs a file that the build left out.** An import from, or a file
  in, a folder named `tests` of a package fails, and the job's `detail_code` is
  `not_in_package`. Copy what your code needs into your files, or try another
  version of the package. See
  [What is left out of a package](packages.md#what-is-left-out-of-a-package).

If a job has a `child_run_id`, repeat this with that run ID. If all four lists
are empty, look at two more states:

- `subflow`: nothing failed in this run so far. The step waits for the run in
  `child_run_id`.
- `cancelled`: the steps of a run that was cancelled.

An item that failed in a `map` is a `failed` job of its own, also when the map
[allows failed items](language.md#results-of-a-map) and the run completes.

### Your code

| Reason | What happened | What to do |
| --- | --- | --- |
| `user_error` | The activity raised, returned a value that does not fit its output schema, broke a [limit of `ctx`](language.md#what-ctx-gives-an-activity), used the reserved key `object_id`, or made a `ctx.read` that the policy refused. With the `exception_type` `ProcessEnded`, the code [ended its own process](#why-a-run-failed). | Read the `hint` of `failure` when it has one. Reproduce it with a [pytest test](testing.md#write-a-pytest-test) and the same input. Add `"exception"` to `retry` only if a second try can work. With the `detail_code` `not_in_package`, see [What is left out of a package](packages.md#what-is-left-out-of-a-package). |
| `import_error` | The activity module could not be imported | Add the missing file to `include` or the missing package to the lock. With the `detail_code` `not_in_package`, the build left the file out: see [What is left out of a package](packages.md#what-is-left-out-of-a-package). |
| `timeout` | The activity ran past its timeout | Raise `timeout_seconds` (at most 120), or give it less work |
| `oom` | The activity used more memory than its class has: Python raised `MemoryError`, or the sandbox was stopped for it. The sentence names the class and its size, such as "The code of activity `score` used more memory in step `rate` than its class `small` has (1024 MiB)." A stopped sandbox can take up to 30 seconds to show it, and a step whose time limit ends first fails with `timeout` instead. | Use a bigger `class`, and allow it in `activity_classes`, or hold less data in memory at once. The platform doesn't run it again, and neither does `retry`. A [handler](failures.md) gets it with the reason `oom`. |
| `output_too_large` | The activity returned more than 128 KiB | Return less |
| `number_too_large` | The activity passed `ctx.read` a number past 2^53-1 (9007199254740991), which JSON cannot carry exactly. Nothing was read. | Send such a number, an ID for example, as text. `retry` does not run it again. |
| `lease_expired` | The sandbox was lost while the code ran, and the platform's [reruns](language.md#when-the-platform-loses-a-step) were lost too | Start again. `retry` covers this. |
| `infrastructure` | The sandbox could not start three times in a row, a `ctx.read` got no usable answer, or Workflows could not confirm that the run may use a result | Start again. If the step wrote something outside, [check it first](#recover-a-failed-run). |
| `read_limit` | The `ctx.read` results of one step are over 256 KiB together, across its attempts | [Read fewer or smaller pages](language.md#page-through-a-list) in one step. `retry` does not help. |

### Values and limits

| Reason | What happened | What to do |
| --- | --- | --- |
| `input_schema` | The inputs of an activity or a child do not fit its schema | Read `detail`. Make the field optional, or send it. |
| `invalid_input` | A value that a step uses is missing or has the wrong type. When a part of a value is missing, the `detail_code` is `value_missing`, and `missing_value` names the `pointer` of that part and the `step_id` whose value lacks it. Without `step_id` it is a part of the run's input. | Read `detail`. Use `.get("name", default)` for a field that can be missing. |
| `decision_outdated` | The message in `decided_on` of `mail.quarantine_copies@2` is not among the listed copies at that version: it changed since its verdict was read, or it is not in the list. Nobody was asked and nothing was sent. | Read the message and decide again. See [Quarantine every copy of an email](actions.md#quarantine-every-copy-of-an-email). |
| `input_too_large` | The input of a step is over 512 KiB, or its expressions measure and compare more than 64 MiB of values, such as hundreds of `==` between values of 100 KiB | Pass less, or compare a smaller value |
| `invalid_output` | A result is missing or does not fit its output schema | Read `detail` and fix the schema or the value |
| `result_limit` | The output of the workflow is over 128 KiB, the results of one `map` are over 512 KiB together, or the results of a map, a join or a child run bring the run over 256 [values that look like credentials](http.md#fields-that-hold-credentials), or 128 KiB of them | Read `detail`. Return less, or save the values in a table. |
| `credential_in_data` | A step would store or work with a value that looks like a credential, which the workflow [named in a `projection`](http.md#fields-that-hold-credentials): in a table row, a tag, a lookup key, a query, an `operation_key`, the key of a map item or of a claim. A `w.claim` also when the run's input holds one. The step is `blocked`, and nothing was sent or written. A `ctx.read` with one ends its step `failed`. | Read `detail`, which names the argument. Pass something else, such as an ID. |
| `too_many_items` | A `map` got more than 256 items | Read `detail`, which has the count. [Split the list](language.md#items-of-a-map). |
| `invalid_fanout` | A `map` got something that is not a list, or a key that is missing, repeated, or not text of 1 to 128 bytes | Read `detail`. Without one, the value is not a list. Remove duplicates in an activity first, or use another `key_pointer`. |
| `invalid_timer` | The time given to `sleep_until` is not a whole number of milliseconds | Convert it in an activity |
| `table_invalid` | A table step has a wrong key, operation or type, or uses more than 4 tables | Compare the step with the table's `columns` |
| `reference_invalid` | A table was deleted or recreated, or it lost a column that the workflow uses since the release. Then `detail` names the table and the column, and the `detail_code` is `table_column_missing`. It is `table_column_retyped` when the column has another type than at the release, or the record holds an older value of another type. | For a deleted or recreated table, [write the policy again](releases.md#when-to-write-the-policy-again). For a missing column, [add it again](data.md#change-the-columns-of-a-table), or change the workflow and release it. For another type, check the workflow and write the policy again; for an older value, write that column of the record again. |
| `unsupported_package` | The environment of this package can no longer be run safely, and the date that [`rebuild_required`](#numbers) announced has passed | Run `limacharlie workflow lock --upgrade` with a current CLI, publish again and write the policy |
| `package_gone` | The run cannot go on: its package, or that of a child workflow it was about to start, is no longer in the region or no longer accepted there. Work it had under way is settled | Release the workflow again and start a new run |

### Calls to other services

| Reason | What happened | What to do |
| --- | --- | --- |
| `not_sent` | Nothing was sent | Start again. It is safe. |
| `send_window_passed` | The platform couldn't hand the request over within 10 minutes, or the step's `timeout_s` when that is longer, or within the time of its permission to send, and nothing was sent. Until then the step waited and tried again, under the same approval and without using a retry. The approval was not used up. The `detail` of the job says that the platform was too slow, and whether anything was sent before, to everybody who may read the run. | It counts as `not_sent`. The step's `retry` or `except Failed` applies. Starting again is safe. |
| `conflict` | The service refused the read or the change without a reason the operation declares | Read the object, then propose a new change with a new `operation_key`. For `lookup.get@1` with the `detail_code` `lookup_not_found`, the Lookup is not there: create it, correct its name in the workflow, or check its access tags and its expiry. |
| `access_denied`, `case_changed`, `case_merged`, `sensor_not_found` and the other [refusals](actions.md#when-a-destination-refuses) | The destination refused the read or the change for good. Nothing was written. | The `reason` names the refusal, and `merged_into` names the remaining case for `case_merged`. Fix the identity's permissions, or read the object again and decide again. A retry gets the same answer. |
| `destination_busy` | The destination asked to be tried later, and kept asking until the step's time limit. Nothing was written. With the `detail_code` `searches_busy`, a search found no free place for as long as its run had time, or an activity's search for as long as the activity had. With `search_service_busy`, the search service had no room for any organization. | It counts as `not_sent`, and the step fails. Start again later, or give the step more time. For `searches_busy`, give the run more time, or search in a step instead of an activity; see [Detections, events and searches](actions.md#detections-events-and-searches). |
| `gateway_refused`, `request_refused` | The API gateway or the extension is older than the engine and does not take the action yet. Nothing was written. | Wait until the region updates it, then start again |
| `unknown` | A read got no usable answer. A [`w.poll`](language.md#ask-until-it-is-ready) ends so when none of its checks got one in time. | Start again, or [recover the step](#recover-a-failed-run) |
| `not_ready` | A `w.poll` ran out of time, and no answer met its condition | Give the poll more time, or check the service |
| `http_refused` | An outside service answered a [`http.get@1`, `http.query@1` or `http.send@1`](http.md#outcomes) with a 4xx status | The run page and `run io` show what the service said, when the policy allows [step values](data.md#step-values). Fix the request or the account, and start again |
| `redirect_refused` | An `http.get@1` or `http.query@1` got a redirect, which is never followed | Point the connection or the path at the final address |
| `address_refused`, `no_ipv4_address` | The host resolves to an address that is [not public](http.md#where-it-connects), or has no IPv4 address. Nothing was sent. | Check the host and its DNS |
| `capacity_busy` | The organization's or the host's [call limit](http.md#limits), or that of [extension calls](extensions.md#limits), stayed full until the step's time ran out, or, with the `detail_code` `service_asked_to_wait`, the service had [asked to wait](http.md#when-the-service-says-429) for longer than that. Nothing was sent. In the code of an activity, a read of LimaCharlie that waited for its turn until the activity's time ran out; the `detail_code` names the [limit](actions.md#limits-of-calls-to-limacharlie). | Start again later, or give the step more time |
| `not_applied` | A write whose outcome was unknown did not happen: a person [said so](#settle-it-as-applied-or-not-applied), or a check proved it | Start again, or catch it with [`except Failed`](failures.md) |
| `rate_limited` | The service answered 429, and the step had no time left to [wait and send again](http.md#when-the-service-says-429) | Give the step more time, or send less often |
| `outcome_unknown` | A write got no usable answer, and may have happened | [Reconcile it](#reconcile-an-unknown-write). Do not start a second run. |
| `restored` | The region was restored from a backup, and the action may have gone out before that. It is held. | [Send it or drop it](#after-a-restore) after you checked the target |
| `restored_unclear` | A held action was dropped, nobody decided in time, its run ended first, or it was sent again and that had no effect. Nobody knows whether the first one happened. | Check the target. Start a new run if the action is still needed. |
| `operation_conflict` | The same `operation_key` was already used for a different change, through a [connection that changed since](actions.md#business-keys-and-receipts), or for a change that the service refused without a reason (`conflict`) | Nothing was sent now. Check the destination. Build the key from the event that this change handles, and use a new key for a new change. |
| `invalid_operation` | The `operation_key` is empty or over 256 bytes, the arguments do not fit the operation, or a required approval is missing | Fix the action in the code: the `w.effect`, or the `w.intent` it sends |
| `operation_unavailable` | The region does not offer this operation now | Check the [catalog](connectors.md) |

### Permissions and policy

| Reason | What happened | What to do |
| --- | --- | --- |
| `denied` | A person denied the approval. This is [no failure](#a-run-that-a-person-denied). A denial in an item of a map, a joined line or a child run ends the step above it, and its run, with `denied` too, unless another item ended without success for another reason (`child_outcome`). The `failure` of the step above then names the step that was denied, and the child workflow it is in. | Read the approval job |
| `authorization_revoked` | The policy does not allow what the step asked for, the release was revoked, the draft or the policy was disabled or deleted, the policy no longer grants what the run uses, the [child workflow](language.md#subflow) that the step starts is paused, or a record that the run uses was [recreated or changed](releases.md#when-to-write-the-policy-again). A check of the policy that answered too late is made again and is never this reason. Nothing runs or is sent until a check answers in time; see `deadline` when none does. | Run `workflow status get`. `STALE_REFERENCES`: restore or enable the record if it was deleted or disabled. A changed connection, Secret or AI agent needs no write: the new run gets a new release; with `require_review`, approve it first. For a change that [still needs a save](releases.md#when-to-write-the-policy-again), such as a recreated table, write the policy again. Revoked: [clear the revocation](governance.md#revocation) first. Disabled, or a grant is missing: correct the policy. `POLICY_PAUSED` with a `blocking_child`: end the pause of that child. Then start a new run. |
| `denied_by_person` | A person denied the same action earlier, in this run or a run above it. Nothing was asked or sent. | Read the earlier denial. Propose a different change, or start a new run once the reason is gone. |
| `approval_mismatch` | The approval is for another change, already used or expired | Ask for a new approval |
| `budget_exceeded` | The run, or a parent run, reached a value of the policy's [`limits`](governance.md#run-limits) or the platform cap. What a child uses counts for its parents too. | Raise the limit if it is below the cap, or do less in one run |
| `too_few_approvers` | The policy's [`approvers`](requests.md#choose-who-may-approve) list fewer people than the approval needs votes. Nobody was asked. | Add people to `approvers`, or ask for fewer votes |
| `capture_unavailable` | `capture.required` is on and the evidence could not be kept, for example because the run outlived `retention_seconds` | Raise `retention_seconds`, capture less, or turn `required` off |

### Time, cancellation and children

| Reason | What happened | What to do |
| --- | --- | --- |
| `deadline` | The step or the run ran out of time. Also when no check of the policy answered in time before the deadline: then `detail` says that the policy could not be checked in time, and a write whose outcome nobody knows waits for a person instead (`needs_resolution`). | Raise the step's `timeout_s` or [`limits.run_seconds`](governance.md#run-limits). For a policy that could not be checked, start a new run. |
| `cancelled` | Someone cancelled the run | See [what stays behind](#what-stays-behind) |
| `stopped` | An [emergency stop](governance.md#emergency-stop) ended the run | See [what stays behind](#what-stays-behind). Start new runs once the stop is lifted. |
| `ancestor_stopped` | The `map`, `group` or parent run around this step ended first | Look at the step that ended it |
| `child_outcome` | A child workflow did not complete, or an item of a fan-out was blocked or too few of them completed, and not only because a person denied it (that is `denied`) | For a child, open the run in the job's `child_run_id` and read its reason. For an item, read the reason of its own job. |
| `child_needs_resolution` | A child run has a write whose outcome nobody knows | [Resolve it in the child](#when-a-child-run-needs-a-resolution). This run then continues. |
| `child_timeout` | The step's `timeout_s`, or `limits.run_seconds` in the child's policy, passed before the child ended | Raise the lower of the two, or make the child faster |
| `discarded_completion` | A result arrived after the step had ended, and was not used | If it was a write, check the destination |

### Rare outcomes

| Reason | What happened | What to do |
| --- | --- | --- |
| `receipt_reconciled` | The run was already cancelled or timed out when its write was confirmed | Nothing. The write happened. |
| `invalid_receipt` | The service's confirmation does not match the request | Check the destination |
| `invalid` | Workflows refused the step's request | Check the arguments of the step |
| `callback_unavailable`, `missing_restore` | The operation has no callback or no restore | Remove that step. No operation has them [today](actions.md#restores-and-callbacks). |
| `unverified_restore` | A restore could not be confirmed | Check the destination |

A job in `needs_resolution` can also show what was recorded last:
`late_receipt` (a late reply is saved, use `lookup`), `answer_needed` (a
person found the action applied in the run that sent it, and this step
requires a field of its answer that nobody entered: [enter it here](#settle-it-as-applied-or-not-applied))
or `reservation_released` (a person released the
[hold](#release-a-hold-for-future-changes)). Older jobs can show
`operator_finding`, a finding that did not move the run. Answer them again.
A job that still waits shows what it waits for, such as `capacity` or
`awaiting_approval`. With `capacity` and a `detail_code`, that names the
[limit of calls](actions.md#limits-of-calls-to-limacharlie) that it waits
for, and it goes on by itself.

## The canvas

The console draws the compiled plan as a read-only canvas. Open a workflow
and select **Canvas**: branches are diamonds with their `then` and `else`
edges, `map` and `spawn` are containers, `collect`, timers, reads, tables
and effects each have their own shape, and a reviewed operation carries a
shield. Select a step to see its settings, then **Open code** to see its
source. To see the canvas of an older release, select **View canvas** next to
it in the **Releases** tab.

The canvas never changes a workflow. In the project editor it also follows
the [Assistant](projects.md#build-a-workflow-with-the-assistant) while it
writes the code.

Open a run to see its own canvas, with the state of each step: the dominant
state, counts for fan-out, attempts, timing and the branch actually taken. It
is computed on the server per step, so a 256-item `map` is one node with
counts. While a run is active, the picture can be up to 5 seconds old.

```bash
limacharlie --oid "$OID" workflow run graph --run-id "$RUN_ID"
limacharlie --oid "$OID" workflow run io --run-id "$RUN_ID" --job-id "$JOB_ID"
```

`run graph` lists the steps with `states` (a count per state), `queued`,
`attempts`, `branches`, the average `timing`, a `reason`, up to 5 `job_ids`
and, for a child workflow, up to 5 `child_run_ids`. `child_runs` says how many
runs the step started in all. The jobs that need a resolution come first, and
so do the child runs that failed or need one.

To list every run that a run started itself:

```bash
limacharlie --oid "$OID" workflow run list --parent-run-id "$RUN_ID" --all
```

It lists the child runs of that run, not theirs, each once, in the order of
the run's history: the runs of one step come together, and a step that ran
again lists its next run after the one before. `--parent-run-id` goes with no
other filter: with one, the request is refused with `REQUEST_INVALID`, and
`field` names the other filter. A page reads at most 4,000 events of the
history, so it can be short, or empty, and still have a `cursor`. A run that
the parent starts while you page may be missed: read again from the first page
to see it. `not_kept` counts the child runs whose own record is no longer
kept, which the list leaves out. With `--all` it is the sum of all pages.

The history of a run keeps each event for 60 days from the event. A run that
started with a delay, or was open for more than 30 days, can lose its oldest
events before the run itself is gone. Once an event of a run's history is
gone, the list is refused with `not_found` and the reason `HISTORY_GONE`, never answered
short or empty, and `run graph` has `incomplete: true`: every count of the
graph is at least what it says. The refusal can also come after the first page
when an older version of the platform wrote part of the history. It voids the
pages before it.

The `reason` of a step is the reason of one of its jobs: one that failed or
needs a resolution if there is one, then a cancelled one, then one that is
still going. A step whose jobs all completed has no `reason`, even if one was
retried or recovered.

`run io` returns a step's input and output, when the policy allows it, and
for a step that ended `http_refused` or `extension_refused` what the service
or the extension said (`response`, and `response_truncated`); see
[Step values](data.md#step-values). A step never has both `output` and
`response`. With `--step-id`, it reads another step of the same job: name the
refused step when the job went on after it, to a handler or to the `raise`
that ends one. `run get` of a run that failed with `http_refused` or
`extension_refused` prints that `run io` command under the cause. To review the plan before deploying, render it offline with [`workflow graph`](testing.md#render-the-plan).

## Health

### Numbers

```bash
limacharlie --oid "$OID" workflow health get score-entity
limacharlie --oid "$OID" workflow health list
limacharlie --oid "$OID" workflow queue list score-entity
```

`health get` (`GET /health/{workflow}`, `workflow.run.get`) returns
`active`, `waiting`, `sandbox_waits`, `sandbox_waiting_now`, `pending_keys`, `queued_events`,
`oldest_pending_ms`, `lag_ms`, `starts_last_hour`, `events_last_hour`,
`failures_last_hour`, `denied_last_hour`, `refusals_last_hour` per limit,
`starts_waiting_for_limit`, `rule_faults` (rule starts that
[began no run](triggers.md#fields-that-can-be-missing)), the configured
thresholds, a `state` of `ok` or `alerting`, and the open alerts. A run whose
code is running now counts in `active`. `queued_events` also counts the
[starts that wait for a place](triggers.md#starts-that-wait-for-a-place). `needs_resolution` counts the runs
with an outcome that somebody has to [settle](#reconcile-an-unknown-write),
also runs that ended. They are in neither `active` nor `waiting`, and the
count stops at 1,000. `health list` pages every workflow of the
organization.

`sandbox_waits` is about the runs with a step that has
[waited for a sandbox](#steps-that-wait-for-a-sandbox) for more than 5
minutes. `runs` counts them, `since_ms` is since when the oldest of these
waits goes on, and `at_least` says that the organization had more waiting
steps than one read covers, so there may be more. The field is missing when
no run waits that long. `sandbox_waiting_now` has the same fields for the
top-level runs with a step that waits for a sandbox now, however briefly. The
numbers are cheap to poll every minute for dashboards.

The `*_last_hour` numbers count the previous UTC clock hour and the
current one so far, so they cover between one and two hours.
`counted_since_ms` is the time they start from. The policy's
[hourly limits](governance.md#live-controls) and `volume_per_hour` count the
current clock hour alone, so do not compare them with these numbers.
`starts_held_last_hour` and `starts_dropped_last_hour` count the starts that
[waited or were dropped](triggers.md#when-an-organization-starts-very-many-runs)
while the region held back a burst, and are absent when there were none.
`starts_held_last_hour` also counts, once each, the starts by D&R rules that
wait for the next hour because the organization reached its
[shared start limit](governance.md#admission). In a very large burst it
can miss some. It also counts the alerts that wait above an
[hourly limit](triggers.md#alerts-above-an-hourly-limit) of the workflow,
and the [starts that wait for a place](triggers.md#starts-that-wait-for-a-place),
once each: the same request again doesn't count again. Under heavy load it
can count a few rule starts too many. They are never in `refusals_last_hour`.

Four numbers are about starts that
[could not begin at once](triggers.md#when-a-start-cant-begin-at-once):
alerts of D&R rules, and the
[starts that wait for a place](triggers.md#starts-that-wait-for-a-place).
Each is missing when there is none.

- `late_starts_last_hour`: the starts by D&R rules that ran after they came
  through the queue for late starts or waited for a place, however short the
  wait. Webhooks and schedule slots that waited are not in it: their delay
  is the `late_ms` of the run.
- `last_late_start_ms`: when the last of them was taken.
- `lost_starts_last_hour`: every start that was taken in and never ran. An
  alert of a D&R rule is in it when it waited longer than
  `max_start_delay_seconds` allows, came to its last try or could not be
  queued, or a limit refused it at once. A start by a rule, a webhook or a
  schedule that waited for a place is in it when its time was over, or a
  stop, a pause or a used-up run budget ended it. So is each keyed event
  that a stop drops. Each counts once, and
  `starts_waiting_for_limit` below splits the number by cause. With one,
  `state` is `alerting`, also when `alerts` is empty. An alert that a limit
  refused at once is in `refusals_last_hour` too. A start by a webhook, a
  person or an API key that is refused at once is not in it: it is only in
  `refusals_last_hour`, because its caller has the answer. Also not in it: a
  late start that the policy refuses when it arrives (a paused or inactive
  workflow, a rule that is no longer allowed), and a rule fault in
  `rule_faults` below. Every start in `starts_dropped_last_hour` is in it
  too, but not the other way round.
- `last_lost_start_ms`: when the last one was lost.

`rule_faults` counts the starts of D&R rules that began no run because they
[didn't fit the workflow](triggers.md#fields-that-can-be-missing): one entry
for each `reason` (`input_missing`, `input_invalid`, `key_missing`), with
`last_hour`, `last_ms` (when the last one came), `rule` (the rule of that last
one) and `inputs` (the inputs it was about, the first names up to 1 KiB
together). `rule` has its hive in front:
`general.failed-login` is the rule `failed-login` in `dr-general`, `managed.`
stands for `dr-managed` and `service.` for `dr-service`. `rule` is absent for a
rule of another organization, and `inputs` when the refusal may not show their
names. With an entry, `state` is `alerting`. These starts are neither in
`lost_starts_last_hour` nor in `refusals_last_hour`. Starts through the API or
a webhook don't count: their caller gets the refusal. A number can be up to a
minute behind. It says how often this happens, not exactly how many events
there were: see [Fields that can be missing](triggers.md#fields-that-can-be-missing).

`starts_waiting_for_limit` has one entry for each cause that holds starts
now, or held starts that were lost in this clock hour or the one before. It
covers alerts of D&R rules, the
[starts that wait for a place](triggers.md#starts-that-wait-for-a-place),
and events with a [key](triggers.md#keyed-starts) while no run has the key.
A workflow shows here, and in the `start_limit` row of `fleet attention`, up
to about a minute after its first start began to wait, so starts that wait
less than that may never show. None of them is lost, and the counts of the
hour are right. Each entry has:

- `limit`: what held them, one of `max_starts_per_hour`,
  `max_events_per_hour`, `max_events_per_source_hour`, `start_pace`,
  `max_active`, `review`, `queue_full`, `run_budget`, `platform_delay`,
  `stopped` and `paused`. `review` is for those that only an update under
  [review](releases.md#while-an-update-waits-for-its-review) allows, whatever
  they waited for before. The
  [table of causes](triggers.md#alerts-above-an-hourly-limit) says what to
  do about each.
- `scope`, for `max_starts_per_hour` and `run_budget`: `workflow` when the
  limit is the workflow's own, `organization` when it is the organization's.
- `waiting`: how many starts wait now. A key counts once, not each of its
  events. For `review` it stops at 10,000. It can be a little off for a few
  hours after a restart in the region. It is 0 for the causes that only lose
  starts.
- `since_ms`: about since when the first of them waits. For an alert of a
  rule that is when it matched, for a webhook when it was accepted, and for
  a schedule slot when Workflows took the slot up, moments after its time.
  It can be a little earlier than the oldest start that waits now, when the
  first one has already begun. For an hourly limit it is the first start that
  came to wait in that clock hour, so it can be up to an hour early.
- `expired_last_hour`: how many were lost. Together, the entries split
  `lost_starts_last_hour` by cause. A start that was lost counts once, with
  what held the workflow's starts last. After a restart in the region, it can
  miss the last few seconds of lost starts from before the restart.
- `last_lost_ms`: when the last of them was lost, which says whether it still
  goes on.
- `sources`, for `max_events_per_source_hour` only: how many source
  organizations are over the limit now, 1,000 at most.

A start that finds several limits reached is in the entry of the one that
held it first. A key that waits for a place is in the entry of the limit
that holds the workflow's starts now, until about 5 minutes after that limit
let go. Keys that wait because the runs of the month are used up are only in
`pending_keys`. An entry does not mean that the limit is reached. After an
outage, old alerts can wait or expire because the room is kept for new ones.
While a limit itself is reached, `state` is `alerting` from the first start
that has to wait, with the open alert of that limit, as for every other
limit. That holds for an hourly limit, `max_active` and `queue_full`. When
starts wait although no limit is reached, such as behind `start_pace` or
after an outage, `state` stays `ok`, and becomes `alerting` once one of them
is lost. The field is missing
when no start waits or expired.

`health get` and `health list` also have `alert_details`: for each open alert,
the `value` and `threshold` when it was raised, and `since_ms`. With
`workflow_policy.get`, they have `monitor_configured`, which says whether the
policy asks for any alert, and `failure_alert_configured`, which says whether
it sends a message when a run fails. It is `true` only when the message can
go out: `monitor.failures`, a `channel`, an `identity` and the Feedback
grant are all set. It does not check the secret that `identity` names: when
that secret is missing or disabled, it still says `true`, and no message goes
out. Nor does it check the output behind the channel: when that output was
deleted, only [`workflow_message_undelivered`](#when-a-message-to-somebody-is-lost)
tells you. When it is `false`, no message goes out; see
[When nobody wrote a handler](failures.md#when-nobody-wrote-a-handler).

With `workflow_policy.get`, `health get` and `health list` also have
`monitor_warnings`: what keeps the messages of the policy's `monitor` from
their channels, each with a `code`, the `field` and a `message`:

- `channel_not_found`: Feedback has no channel of that name.
- `channel_unusable`: a web channel, which delivers no messages. A channel
  whose output was deleted has no warning.
- `messages_not_granted`: the policy names a channel but lacks `identity`,
  or `ext-feedback/send_notification` in `extensions`, so no message goes
  out. `field` names the one that is missing. Not when the monitor sends
  nothing to that channel anyway, such as an `approval_channel` without
  `approvals` or `questions`.

When a message would go to one of those channels, or the policy lacks the
grant, `state` is `alerting`, also without an open alert. `monitor.channel`
always counts, since the notice that a workflow
needs a rebuild goes there. `failure_alert_configured` is `false` when
`monitor.channel` is one of them. When the channels cannot be read, nothing
is said about them.

Child runs are not in the failure counts. A run counts once, when it ends
`failed`, `timed_out` or `blocked`, unless
[a person denied it](#a-run-that-a-person-denied). A run in
`needs_resolution` waits for a person and has not failed: it counts by how it
ends, at that time. To list those runs, see
[Find and inspect runs](#find-and-inspect-runs).

`handled_failures_last_hour` and `handled_failures_last_day` count top-level
runs that ended without failing and that a [handler](failures.md) kept going
after a failed step. `failures_last_hour` and `failures_last_day` do not
include them.

`denied_last_hour` and `denied_last_day` count the top-level runs that
[a person denied](#a-run-that-a-person-denied), over the same two windows as
the failure counts.

`slow_handoffs_last_hour` counts the reads and actions of the workflow that
waited because the platform was too slow to hand their request over, each
step once. It is absent when there were none.

`unmatched_answers_last_hour` counts [answers by reference](requests.md#answer-from-another-system)
that found no wait. A rising number means another system answers runs that
have ended or never bound that reference.

`starts_last_day` and `failures_last_day` count the current UTC clock hour and
the 23 before it, from `day_counted_since_ms`. For about a day after a region
starts to keep a full day of counts, that time is later, and the numbers cover
the shorter window it states.

`recent_runs` lists up to 20 of the workflow's latest runs, newest first, each
with `run_id`, `state` and `created_ms`. A run that ended without
succeeding also has `reason`, the same code as the run's own
[reason](#why-a-run-failed), never a sentence, and the run's `failed_at`. A run with a step that waits
to be tried again has `next_try_ms`, as in `run get`. A run whose content is under
an access scope you don't hold, from a
[rule match on restricted content](triggers.md#from-a-dr-rule), has no
`reason` here, nor in the fleet lists.
`health get` has it whenever the
workflow has a run. `health list` has it only with `--recent-runs N`, N from 1
to 20 runs per workflow.

`triggers` lists what can start the workflow now: each trigger that the active
release declares and the live policy allows. Its `kind` is `manual`, `dr`,
`webhook`, `schedule` or `subflow`. A `schedule` adds its `cron` and
`timezone`. A `dr` trigger lists its rules in `rules` only for a caller with
`workflow_policy.get`. The list is empty while the policy, or that of a
[child workflow](language.md#subflow), is paused. Without an active
release, or when the release can't be read, `triggers` is absent.

While an update [waits for its review](releases.md#while-an-update-waits-for-its-review),
`triggers`, `rebuild_required`, `rebuild_by_ms` and the connections below are
about the version that runs until then.

`connection_problems` says that connections of the workflow to
[outside services](http.md) can't sign in. `health get` and `health list` have
it with `workflow_policy.get`, and it is absent when there is no problem:

```json
{"connection_problems": {"count": 1, "code": "credential_incomplete.client_id"}}
```

- `count` is the number of connections. `code` is one of their problems:
  `credential_incomplete`, the Secret is not what the connection's `kind`
  needs, or `token_refused`, its token service, AWS or Google refused it. The
  cause follows after a dot. More codes and causes can come.
- `health get` also names up to four of these connections in
  `monitor_warnings`, with the `field` `shared_connections.<alias>`.
  `since_ms` is when the first call failed.
- It says what the last call showed, for about 30 days after that call. It
  changes neither `state` nor the alerts.
- It ends when a call gets through, or a
  [connection check](actions.md#check-a-connection) does. After you correct a
  Secret with `credential_incomplete`, `health get` sees it at once, and
  `health list` once somebody asked `health get`.
- A connection check is refused while the workflow is paused or an update
  waits for its review.

An engine update or a newer Python environment never asks you to rebuild a
workflow. `rebuild_required: true` is for the exception: the environment that
the release was built for can no longer be run safely, for example because
its Python version gets no security fixes any more. `rebuild_by_ms` is the
date the region stops running it. Before then the workflow works as before.
Rebuild it: run `limacharlie workflow lock --upgrade` with a current CLI,
publish the project again, children first, and write the policy. With many
organizations, rebuild once in Git and
[release it to the fleet](multi-org.md#release-a-new-version), then check
that no organization is left with `fleet status --expect`.

After that date, new starts are refused with `unprocessable` and
`UNSUPPORTED_VERSION` (field `package_sha256`), and a step of a run in flight
fails with `unsupported_package` as soon as the engine reaches it. A schedule
of such a release ends at its next slot, and only another release arms it
again.

The organization is told ahead without any setting, by one
`workflow_rebuild_required` event for all its live workflows:

- `state` is `first` when the first one needs a rebuild, then `14_days` and
  `3_days` before the date. `added` names workflows that came to need one
  since the last event, such as when a pause ended, at most once a day.
- `workflows` names them, at most 100, and `workflow` is the first. `count`
  is how many there are, and stops at 1,000. `rebuild_by_ms` is the date.
- A policy with a `monitor.channel`, an `identity` and the grant
  `ext-feedback/send_notification` also gets one message in that channel.
  `list_monitors` shows it with `reason: rebuild`.

To be alerted:

```yaml
detect:
  target: deployment
  event: workflow_rebuild_required
  op: exists
  path: event/rebuild_by_ms
respond:
  - action: report
    name: workflows-need-a-rebuild
```

A region that runs an older engine than the one that built the release, such
as after a rollback, refuses starts with `unavailable` and
`ENGINE_OLDER_THAN_PACKAGE`. Nothing needs a rebuild, and `rebuild_required`
stays false. Runs in progress wait, and starts work again once the region is
back on the newer engine.

In the console, open a workflow and select **Health**. The labels show the
time the numbers start from, such as **Events since 9:00 AM**.

### A run that a person denied

A run that ends because a person denied its approval is `blocked` with the
reason `denied`. The approval did its job, so this is no failure:

- It sends no `workflow_run_failed` event and no `monitor.failures` message.
  It is not in `failures_last_hour` or `failures_last_day`, in
  `--state failed_any`, or in the `failed` runs of
  [`fleet attention`](multi-org.md#a-view-over-all-organizations).
  `denied_last_hour` and `denied_last_day` count it instead.
- Every other list of runs has it, also `--state blocked`, and so do the run
  history and `recent_runs`, each with its reason. `monitor.slow_seconds`
  counts the time it waited, as for any run.
- `workflow run list` and `run events` show it as `denied (blocked)`.
  `workflow run get` says that a person denied it and exits with 0. In JSON,
  `state` stays `blocked` and `reason` is `denied`. `run start --wait` exits
  with 0 only for a run that completed, so not for a denied one.
- The run's `denied_step` is the step that the person denied: its `step_id`,
  and its `use` as in `failed_at`. The two differ for a denial in a map, a
  group or a child run, where `failed_at` is the step that waited for it.
  `denied_step` has `workflow` when the step is in a child run, the workflow
  of that run. When people denied several steps, it is the first. Somebody
  who may not see the content of the run doesn't get it, because it says why
  the run ended.
- These stay failures: a step that the policy does not allow
  (`authorization_revoked`), an approval that nobody answered in time
  (`timed_out`), and a run that asks again for an action that a person denied
  in it (`failed` with `denied_by_person`). The workflow has to handle the
  denial.
- A run that failed, was [recovered](#recover-a-failed-run) and was then
  denied stays a failure of the time when it failed, and counts as denied
  too. `fleet attention` no longer lists it.

### Health events

Workflows writes health events into the organization's `deployment`
stream, where D&R rules with `target: deployment` and
[outputs](../../5-integrations/outputs/index.md) with `stream: deployment`
receive them. Each event has the type `workflow_<kind>`:

| Event | When |
| --- | --- |
| `workflow_run_failed` | A run ends `failed`, `timed_out` or `blocked`, unless [a person denied it](#a-run-that-a-person-denied). At most 60 per minute per workflow. It has the run's `subject`, and `subject_from` says where it came from. For a [restricted run](#restricted-runs) it has no `subject`, `reason` or `detail_code`. |
| `workflow_run_unclear` | Nobody knows whether an action happened, and a person has to [settle it](#reconcile-an-unknown-write). Once for each action, also after a stop or a cancel, with `run_id`, `workflow`, `at` (the step), `effect_id`, `state: needs_resolution` and `reason`. For a child run, `top_run_id` names the run that it belongs to. With `obligation_id`, it is about the undo of that action. A rule on `workflow_run_failed` alone does not see these runs: add this event. For a step in a `w.map` of a [restricted run](#restricted-runs) it has no `effect_id` or `obligation_id`, and the path in `at` is empty. |
| `workflow_run_unclear_cleared` | That action was settled. The same names, without `state` and `reason`. It says nothing of the outcome. |
| `workflow_restored` | The region was [restored from a backup](#after-a-restore). Every organization with a workflow gets one without `count` right after the region opens, with `message`, `forbidden_known_until_ms`, `still_forbidden`, `tables_behind` and `tables_not_compared`; see [What stays forbidden](#what-stays-forbidden). A second one, with `count`, `hosts_isolated`, `workflow` of the first held action and `restored` (`data_until_ms`, `opened_ms`), comes when an action is held. A rule on the event alone can match twice for one restore. |
| `workflow_failures_suppressed` | Once a minute with the `count` of failures over that cap. The two `workflow_run_unclear` events have the same cap: what is over it becomes one event with `reason: summary`, `count` and `window_s`. |
| `workflow_failure_handled` | A run ends without failing after a [handler](failures.md) took over from a failed step. Once per run, with `state`, `failed_step` (the `step_id` of `handled_failures`) and `reason` of the first, and `count`. Same cap as `workflow_run_failed`. A run that fails in the end sends only `workflow_run_failed`. For a [restricted run](#restricted-runs) it has no `reason` or `detail_code`. |
| `workflow_limit_reached`, `workflow_limit_cleared` | A limit starts refusing work or making starts wait, then goes a minute without refusing any or making one wait. An hourly limit stays reached until its clock hour ends or it has room again, for example because somebody raised it. `limit` is `max_active`, `max_starts_per_hour`, `max_events_per_hour`, `max_events_per_source_hour` (with `source_oid`), `run_budget` or `queue_full` (an event was refused because the queue of its key is full, or a webhook because the events and starts that wait in the workflow reached `queue.max_total`). `run_budget` comes once a month and is cleared differently; see [When a run budget is reached](governance.md#when-a-run-budget-is-reached). With `starts_wait: true`, starts wait for the limit and are not refused: alerts from D&R rules [above an hourly limit](triggers.md#alerts-above-an-hourly-limit), and starts by rules, webhooks and schedules [that wait for a place](triggers.md#starts-that-wait-for-a-place). For an hourly limit, `workflow_limit_cleared` then comes when the clock hour ends, or within about 5 minutes after somebody raises the limit. For `max_active` and `queue_full`, it comes about a minute after the last waiting start got its place. |
| `workflow_queue_full` | The number of queued events reached `monitor.queue_depth`. An early warning: nothing is refused yet. Going back under sends `workflow_limit_cleared` with `limit: queue_full` and `reason: queue_depth`. When a real refusal clears, that event has no `reason`. |
| `workflow_events_dropped` | Queued keyed events, or [starts that waited for a place](triggers.md#starts-that-wait-for-a-place), were dropped, with a `count` and a `reason`; see below |
| `workflow_backlog`, `workflow_backlog_cleared` | The backlog reached `monitor.backlog_runs`, or went back under it |
| `workflow_lag`, `workflow_lag_cleared` | The [lag](governance.md#health-checks) reached `monitor.lag_seconds`, or went back under it |
| `workflow_activation_changed` | The state, reason or release in the [activation status](releases.md#check-activation-status) changed, except for a release that takes the place of one that waited for a review because a record changed. It also comes after a pause, a resume, a disable or a delete of the policy. `state_before` is the state it had. With state `disabled`, `disabled_because` says why, and `expired_at_ms` when the policy expired. It also comes when only the expiry of the policy moved, with the new `expires_at_ms`, or without it when the policy no longer expires. With `standing: true`, the event is about the version that runs [while an update waits for its review](releases.md#while-an-update-waits-for-its-review). When a workflow begins to wait for a review there is one event, and the next one says that it runs, was denied or was stopped, however many [records change](releases.md#when-to-write-the-policy-again) meanwhile. The release in the event may have been replaced by the time somebody acts on it, so an automation that approves takes the release from the status or from the review queue, not from the event. |
| `workflow_policy_expiring` | The policy of a workflow that is on expires in 7 days, with `expires_at_ms` and `state`. It comes once per expiry, at once when you save a policy with less time left, and again 7 days before a new expiry if you move it. At the expiry, `workflow_activation_changed` comes with state `disabled` and `disabled_because: expired`. Neither event comes for a policy with an access tag that hides it from Workflows. |
| `workflow_monitor_alert` | A [monitor](governance.md#monitors-and-health-thresholds) alert, with its `reason` |
| `workflow_starts_late` | Starts that [could not begin at once](triggers.md#when-a-start-cant-begin-at-once) ran later. `reason: start_pace` when the region [held back a burst](triggers.md#when-an-organization-starts-very-many-runs) of the organization, and `reason: start_limit` when alerts waited for an [hourly limit](triggers.md#alerts-above-an-hourly-limit) of the workflow, or starts [waited for a place](triggers.md#starts-that-wait-for-a-place). One per workflow and outage or burst, with `count` (runs that began late), `late_ms` (the longest delay), `too_old` (starts whose time was over before they could begin), `refused` and `window_s`. A start less than a minute late is not counted, and a schedule slot that waited for a place is never in `count`. It is sent once no late start has arrived for 2 minutes, or after an hour. For a schedule it has `trigger: "schedule"` and `too_old`, the number of [slots skipped](triggers.md#late-and-missed-slots) in a row, without `reason`, `count` or `late_ms`. A slot that waited for a place until its time was over counts in `too_old` of an event with `reason: start_limit`. A stop, a pause or a used-up run budget ends waiting starts with `workflow_events_dropped` instead. |
| `workflow_rebuild_required` | The environment of live workflows can no longer be run safely, and they must be [rebuilt](#numbers) before a date. One event for all of them, with `state`, `workflows`, `count` and `rebuild_by_ms`. |
| `workflow_message_undelivered` | A message that asks somebody to act, or an alert of the policy's `monitor`, ended without reaching anybody; see [When a message to somebody is lost](#when-a-message-to-somebody-is-lost). Once per message, with `state`, `reason` and `detail_code`. |
| `workflow_trigger_refused` | A start from one of your D&R rules was refused. It goes to the organization that owns the rule, with `home_oid`, `workflow`, `rule` and `reason`. Each of our servers sends it at most once a minute for a rule and reason, so a large organization can get several a minute: add `suppression` to a rule that tells you, as in [refused starts](triggers.md#refused-starts). A start given up because Workflows didn't take it after several tries, with `ENGINE_UNAVAILABLE`, `REGION_PAUSED` or `CAPACITY_BUSY`, is reported at most once in 10 minutes for a rule and reason in the whole region. A start that waited too long ([`START_TOO_OLD`](triggers.md#when-a-start-cant-begin-at-once)) is reported with the others of its workflow, rule and reason in one event, with `count` and `window_s`, once no late start has arrived for 2 minutes, or after an hour. A start whose [rendered values can't be used](triggers.md#refused-starts) is reported too, with the rule engine's reason, such as `field_missing`. A start that lacks an input that the workflow requires, or its `key`, comes with `INPUT_INVALID` and with `inputs_missing` (the inputs the event had no value for) or `key_missing: true`; see [Fields that can be missing](triggers.md#fields-that-can-be-missing). |

Failure events cover runs you or a trigger started; a failed child shows in
its parent. Failures and limit events need no configuration. Threshold
events need the matching `monitor` field. Events fire on changes, not on
every check.

| `workflow_events_dropped` reason | Cause |
| --- | --- |
| `expired` | No run owned the key for `queue.ttl_seconds`, see [Keyed starts](triggers.md#keyed-starts), or the event waited 90 days since it was received |
| `denied` | The policy no longer allows the rule, the source organization or the trigger that sent them, or somebody denied the update that a waiting start needed |
| `invalid_input` | The live release's input schema no longer accepts them |
| `missing` | The stored event could not be found |
| `stopped` | An [emergency stop](governance.md#emergency-stop) holds the workflow. The keyed events and the starts that waited for a place count as lost, one for each. |
| `paused` | The policy was paused while starts waited for a place. They count as lost. Events that wait for a key stay. |
| `run_budget` | A [run budget](governance.md#when-a-run-budget-is-reached) was used up while starts waited for a place. They count as lost. |
| `summary` | More than 60 drops in a minute, added up in one event |

Only a stop, a pause or a used-up run budget makes a drop count in
`lost_starts_last_hour`. Keyed events dropped for their age or a denial
come with this event only.

A full key queue refuses new events, and says so. So does a workflow whose
waiting events and [starts](triggers.md#starts-that-wait-for-a-place)
reached `queue.max_total`: a webhook is refused, a schedule slot is skipped,
and a rule's start waits in the queue for late starts.
`workflow_limit_reached` with `limit: queue_full` comes when the refusals
start, and
`refusals_last_hour` of `workflow health get` counts them under
`queue_full`. `workflow_queue_full` comes once `monitor.queue_depth` events
wait in all the workflow's queues together, so it warns before a refusal
only when that number is below the limit that refuses. To size the queues
for a burst, see [Keyed starts](triggers.md#keyed-starts).

```json
{
  "routing": {
    "oid": "8cbe27f4-aaaa-cccc-bbbb-138cd51389cd",
    "event_type": "workflow_run_failed",
    "event_time": 1767225600000
  },
  "event": {
    "event_id": "5b0e...",
    "workflow": "score-entity",
    "release_sha256": "9f1c...",
    "run_id": "3f9a62c1...",
    "state": "failed",
    "trigger": "dr"
  }
}
```

The event body can also carry `package_sha256`, `reason`, `source_oid`,
`key`, `limit`, `value`, `threshold`, `count` and `window_s`. Delivery is
at least once; use `event_id` to remove duplicates. Health delivery never
blocks or fails a run.

### Hear about failures without a channel

A workflow without `monitor.channel` tells nobody when a run fails or a
start is lost. [Health](#numbers) has to be asked and keeps counts, while
these events go to the `deployment` stream as they happen, with or without a
channel. Some are grouped or limited, as the table of health events says.
This rule raises a detection for every event, so your usual outputs carry it:

```yaml
detect:
  target: deployment
  events:
    - workflow_run_failed
    - workflow_failures_suppressed
    - workflow_run_unclear
    - workflow_trigger_refused
    - workflow_starts_late
    - workflow_events_dropped
    - workflow_limit_reached
    - workflow_monitor_alert
    - workflow_message_undelivered
    - workflow_rebuild_required
  op: exists
  path: event/workflow
respond:
  - action: report
    name: workflow-needs-attention
```

| Event | What happened | Fields to read |
| --- | --- | --- |
| `workflow_run_failed` | A run ended `failed`, `timed_out` or `blocked`, and no person denied it | `workflow`, `run_id`, `state`, `reason`, `subject` |
| `workflow_failures_suppressed` | More than 60 runs of the workflow failed in a minute: the others are only counted here | `workflow`, `count`, `window_s` |
| `workflow_run_unclear` | A person has to settle an action | `workflow`, `run_id`, `at`, `effect_id`, `reason` |
| `workflow_trigger_refused` | Workflows refused a start from one of your D&R rules | `workflow`, `rule`, `reason`, and with `INPUT_INVALID` also `inputs_missing` or `key_missing` |
| `workflow_starts_late` | Starts began late, or were lost: `too_old` and `refused` count the lost ones | `workflow`, `count`, `too_old`, `refused`, `late_ms` |
| `workflow_events_dropped` | Queued keyed events, or starts that waited for a place, were dropped | `workflow`, `count`, `reason` |
| `workflow_limit_reached` | A limit refuses work, or makes starts wait when it has `starts_wait: true` | `workflow`, `limit`, `value`, `threshold`, `starts_wait` |
| `workflow_policy_expiring` | The policy expires in 7 days. Renew its expiry, or let it end. | `workflow`, `expires_at_ms`, `state` |
| `workflow_monitor_alert` | A [monitor](governance.md#monitors-and-health-thresholds) alert. `reason: silence` needs `monitor.silence_seconds`, and no channel. | `workflow`, `reason` |
| `workflow_message_undelivered` | A message or an alert reached nobody | `workflow`, `state`, `reason`, `detail_code` |
| `workflow_rebuild_required` | The environment of live workflows can no longer be run safely: they must be [rebuilt](#numbers) before a date, when they stop. One event for all of them: `workflow` is only the first. | `workflows`, `count`, `rebuild_by_ms`, `state` |

The fields are under `event/`, and `routing/event_type` names the event.
For a [restricted run](#restricted-runs), `workflow_run_failed` has no
`reason`, `detail_code` or `subject`, `workflow_failure_handled` has no
`reason` or `detail_code`, and for a step in a `w.map`,
`workflow_run_unclear` has no `effect_id` or `obligation_id`, and the path in
`at` is empty. `workflow_trigger_refused` can come several times a minute for the same rule.
To get fewer detections for it, take it out of this rule's `events` and use
the rule with `suppression` in [refused starts](triggers.md#refused-starts).

To watch one workflow only:

```yaml
detect:
  target: deployment
  event: workflow_run_failed
  op: is
  path: event/workflow
  value: score-entity
respond:
  - action: report
    name: workflow-score-entity-failed
```

Alert when any workflow hits a limit or drops queued events:

```yaml
detect:
  target: deployment
  op: or
  rules:
    - op: is
      path: routing/event_type
      value: workflow_limit_reached
    - op: is
      path: routing/event_type
      value: workflow_events_dropped
respond:
  - action: report
    name: workflow-capacity
```

Do not start a workflow from its own health events: a failing workflow
would feed itself. Start a different workflow, or add
[suppression](../../8-reference/response-actions.md#suppression) to the rule.

### When a message to somebody is lost

A message can end without reaching anybody: the channel's login expired, the
output behind the channel was deleted, the policy switched the alert
off or names another channel or identity by now, the release was revoked or denied, or the platform
could not send it in time. An approval, a question or an action whose outcome
is open then waits on, or a run failed, and nobody was told. The health event
`workflow_message_undelivered` says so.

- It comes once for each message, when the message ended for good.
  `reason` is the kind of message: `approval`, `reminder`, `escalation`,
  `question` or `unclear`, or for an alert of the policy's
  [`monitor`](governance.md#monitors-and-health-thresholds) `failure`,
  `slow`, `silence`, `volume` or `start_limit` (the notice about the
  [shared start limit](governance.md#admission)). A message that is tried
  again and arrives sends no event, and neither does one that nobody needs
  any more, because the wait was answered or the run stopped before it left.
  When the time to answer ran out before the message left, the event comes.
- It also comes when the policy names a channel but lacks the `identity` or
  the Feedback grant to send to it. A policy without a channel asks for no
  message, so there is no event. The notice that a workflow needs a rebuild
  has its own event, `workflow_rebuild_required`.
- `state` is `not_sent` when nobody got the message, and `unconfirmed` when
  nobody knows. `detail_code` says why, where that is known, with the
  [codes of a step](actions.md#when-a-destination-refuses), such as
  `channel_login_refused`, `channel_not_found`, or `channel_unusable` when
  the output behind the channel was deleted. A message that the policy or a
  revocation kept back has no `detail_code`.
- A message about a run goes out also when another release is live by then,
  or when the policy was changed to require a review.
- It has `run_id` and the run's workflow. It has only the workflow when the
  message was about several runs or its run is gone. For a child run, the
  workflow is the one whose policy asked for the message. It never names the
  channel or what the message said.
- What is over the cap of a workflow and minute becomes one event with
  `reason: summary`, `count` and `window_s`.

Add a D&R rule on the event, so that you notice a broken alert channel. Its
response must go another way than the channel that failed, for example a
detection or another output:

```yaml
detect:
  target: deployment
  event: workflow_message_undelivered
  op: exists
  path: event/workflow
respond:
  - action: report
    name: workflow-message-undelivered
```

## Approvals

Open **Approvals**. Under **Paused runs**, find a run that waits for approval
and select **Review**. Check the operation, destination, arguments and
business key. Expand **Approval · Details** before deciding, especially if the
summary flags missing or extra fields. Check the expiry and vote count, then
select **Approve** or **Deny**.
Credentials in the text show as `[redacted]`, and a text over 2 KiB is cut
and says so.

An approval of `http.send@1` shows the host, the method and the path
template, and the rest of the request: `params`, `query` and `headers`, and
the body as `json`, `text` or `form`. Nothing is cut. Each text in `params`,
`query`, `headers`, `json` and `form` that looks like a credential is redacted
by itself. Outside `params`, the value under a name such as `password` or
`access_token` is redacted whole. A value of `params` is redacted by its form
only, because it says what the call acts on, as in `/tokens/{token}`.
Reading an approval takes `workflow.run.get` and `workflow.approve`.
Everybody who can read it sees these fields, also whoever started the run and
people who are not in `approvers`. A call that the platform can't tie to a
user or an organization API key gets `fields_withheld: true`. The credential and the headers the platform
adds, such as `Idempotency-Key`, are never shown. When the platform cannot
show the whole request, reading the approval answers `unavailable`, so
nobody approves a request they could not read. A request whose shown text
would pass 1,000 KiB is one of them.

The same people also see `address`: the path and the query exactly as they
are sent, percent-encoded, as a list of `{text, filled?, hidden?}`. After
`https://` and the host, the texts in a row are the URL. `filled: true` marks
a value of `params` or `query`; the rest is the author's. `hidden: true`
marks a piece that looks like a credential, or a `query` value whose name is
one, and its text is `[redacted]`. Read `hidden`, not the text, to tell.
Check `address` for what goes out. In `params` and `query` an invisible
character shows escaped, so U+202E looks like a value that holds the six
characters `\u202e`, while `address` has `%E2%80%AE` for the one and
`%5Cu202e` for the other. Someone who sees these fields and gets no `address`
reads a request that would be refused with `invalid_request`, and nothing is
sent. `cannot_send` then says why. Its `why` is about the value of `params`
that `param` names: it is `empty`, it has a `slash` or a backslash, or its
segment of the path would be `.` or `..` (`dots`). `other` is any other
reason, and has no `param`.

An approval of an action on a sensor (`sensor.isolate@1`, `sensor.rejoin@1`
or `sensor.tag@1`) also has `target_sensor`: the `sid` that the approval
binds, and the `hostname` the sensor had when the approval was asked for. A
sensor chooses its own name and two can share one, so check the ID.
`hostname` is absent when it could not be read.

With the CLI, read the approval first. `run approval` shows what would be
sent, such as the extension, the action and the data of an
`extension.request@1` or the host of an `http.send@1`, and prints the whole
command that decides it. Run that command:

```bash
limacharlie --oid "$OID" workflow run approval --run-id "$RUN_ID" --approval-id "$APPROVAL_ID"
limacharlie --oid "$OID" workflow run decide --run-id "$RUN_ID" --approval-id "$APPROVAL_ID" \
  --intent-sha256 "$INTENT_SHA256" --decision approve
```

- `--intent-sha256` says which action you looked at. Approving needs it: without
  it, `run decide` sends nothing and prints the `run approval` command to run
  first. A decision about another action than this one is refused.
- `run decide` reads the job, its place in the run and its revision from the
  run, which needs `workflow.run.get`.
- `run list --waits-for approval` and the [job](#find-one-job) whose state is
  `approval` give the `approval_id`.
- Before it sends, `run decide` prints the request with its idempotency key.
  To send the same decision again, give that with `--file`.

Denying sends nothing out, so it needs only the run and the approval:

```bash
limacharlie --oid "$OID" workflow run decide --run-id "$RUN_ID" --approval-id "$APPROVAL_ID" \
  --decision deny
```

A job in the state `approval` has `approval_expires_at_ms`. For someone who
may decide, it also has `voted`: whether they voted on it already, with any of
their keys. A second vote by the same person is refused.

`run approval` lists in `failed_inputs` the steps of the run that ended without
a value, and `feeds_action` says whether the action is computed from them.
`inputs_checked: true` means that Workflows looked: only then does a missing
list mean that no step failed. Steps of a `map` around the approval, and of a
parent run, are not covered. The console shows these steps on the approval,
and says for each one whether the action uses it.

A `conflict` means that the job changed: run `run approval` again. A denial
takes effect when the job changed too, so a busy run cannot hold it up. Use
one idempotency key per decision, and the same key when you repeat it.

When the approval no longer waits, `run approval` is refused with `denied` and
a reason:

| Reason | `field` | Why |
| --- | --- | --- |
| `APPROVAL_DECIDED` | `approval_id` | A decision was recorded, approved or denied. A vote short of the quorum is not one. A decision wins over whatever happened to the run afterwards. |
| `RUN_CANCELLED` | `run_id` | The run was cancelled before the approval's time passed |
| `RUN_ENDED` | `run_id` | The run ended in another way first: it failed, timed out, reached its deadline, lost its package, or reached its end while its other steps still stopped |
| `APPROVAL_EXPIRED` | `approval_id` | Its time passed with no decision, before the run was cancelled or ended |

The answer does not change as the run settles. The reason goes only to a
caller with `workflow.approve` who passes what an open approval asks of the
run: the policy still allows it, and no revocation covers its release or the
runs above it. That includes the person who started the run. Anyone else gets
`denied` with no reason, for an open approval and for a closed one alike.
`denied` with no reason can also mean that the approval no longer waits and
none of these cases holds: read the run's jobs.

An approval can say why the run asks, in the words of the workflow's author
with values of the run. The console shows that `reason` first, and each value
in quotes, so a value cannot pass for the author's words. A value comes from
the run and can hold text that someone outside wrote. The reason is part of
what you approve. See [Say why the run asks](requests.md#say-why-the-run-asks).

### A note with a decision

Say why you deny with `--note`, one line of plain text of 1 to 512
characters:

```bash
limacharlie --oid "$OID" workflow run decide --run-id "$RUN_ID" --approval-id "$APPROVAL_ID" \
  --decision deny --note "Not during the change freeze"
```

- `run events` shows it as `decision_note` beside `decided_by`, and so does
  `run jobs` until the workflow goes on after the denial.
- An approval takes no note, and is refused with `REQUEST_INVALID` and the
  field `note`. A note on an approval would read like a condition that nobody
  checks.
- It is for people. No workflow can read it: it is in no output of the
  approval step, in no input of a handler or a child, and no `ai.ask` step,
  message or health event gets it.
- A note is content of the run. A run that a
  [rule match on restricted content](triggers.md#from-a-dr-rule) started
  shows it only to those who may see the rest of the run.
- The same idempotency key with another note is another request, and is
  refused with `KEY_REUSED`.

The answer of a decision has what a record of it elsewhere needs, such as an
audit log: `workflow`, and `operation`, such as `sensor.isolate@1`. Both come
from the workflow, not from the data of the run. `operation` is absent for an
approval that covers no single operation. `content_restricted: true` says that
the run had access scopes when the decision was recorded: leave the note out
of such a record then. The same request once more gets the same answer.

### Who can decide

A user or an API key with `workflow.run.get` and `workflow.approve` can
decide, also whoever started the run or gave it input. Only the permission
decides.

A person in `approvers` can still approve a run they started themselves. For
a second person to look at each action, name in the policy's
[`approvers`](requests.md#choose-who-may-approve) only people who don't start
runs, or give `workflow.approve` only to such people. That is configuration
that somebody writes, and it is the only way to separate who starts a run
from who approves it.

The policy can narrow this to named people with
[`approvers`](requests.md#choose-who-may-approve). Somebody who is not on the
list is refused with `DECIDER_NOT_ALLOWED` and the field `approvers`. The
approval's `deciders` shows who may decide, who is added at an escalation
(`escalation_entries`, at `escalates_at_ms`), and the approval says
[whether you may decide now](#whether-you-may-decide). `run list` shows the
first 5 who may decide each pending approval in its `deciders`.

Each person votes once. If an approval needs several votes, each must come
from a different person, and whoever started the run may be one of them. A
user and all of that user's API keys are one person. An organization API key
is its own person, separate from every user and every other organization
key. One **Deny** ends the job as `blocked` with the
reason `denied`. A vote that was cast stays, also when its voter leaves
`approvers` or loses `workflow.approve` later. A vote cannot be withdrawn. The
only way to undo it is to deny, which ends the approval for everyone.

The event of each vote and decision names who cast it in `decided_by`:
`user:<uid>` or `apikey:<key-id>`, with `decided_by_label` for display.

An old approval cannot authorize a changed intent, another branch or a later
run. A denied, expired or cancelled approval does not permit the effect to run.
A release review and a run approval are separate decisions.

#### Whether you may decide

Each of a run's `pending_approvals` (`run list`, `run get`) and the approval
that `run approval` shows have `may_decide`, also when no policy names
`approvers`: whoever voted already may not vote again. When it is `false`,
`cannot_decide` says why. A decision that is refused with
`DECIDER_NOT_ALLOWED` has the same word in `cannot_decide`:

| `cannot_decide` | You |
| --- | --- |
| `not_listed` | are not one of the policy's `approvers`, and no escalation adds you |
| `not_yet` | may decide once the approval is escalated to you, at `may_decide_from_ms` |
| `already_voted` | voted on this approval already, with any of your keys |
| `unnamed` | are somebody of whom the platform cannot tell who they are |

- No `may_decide` means that the platform does not know, never that you may
  not. That happens when your address could not be looked up, when a policy
  could not be read, or when a list reads the policies of more than 64
  workflows or takes more than 2 seconds. Show such an approval like one that
  you may decide, without saying that you may: the vote checks it again.
- An approval that you may not decide stays in `pending_approvals`. Show it
  with the reason.
- It is about who decides. An approval can still be refused for another
  reason, such as a policy that no longer allows the run.
- Without `workflow.approve` you see no `pending_approvals`.

#### When the policy changed while the run waited

The live policy may no longer allow the run: somebody removed the policy or
created it again, took the operation out of it, or lowered a limit. Then:

- An approval is refused with `POLICY_CHANGED` or `LIMIT_REACHED`.
- A denial by somebody who may deny is still accepted. The run ends as `blocked` with the reason
  `denied`. The workflow's own steps for a denial
  ([`except Denied`](language.md#continue-after-a-denial-or-no-answer)) do not run.
- `approvers` still says who may deny. A child run whose policy has no list
  any more uses the list of the nearest run above it that has one. Without
  any list, everybody with `workflow.approve` may deny.
- The request can no longer be read. The console says so and offers no
  decision, and `run approval` is refused with the reason `POLICY_CHANGED`
  or, for a lower limit, `LIMIT_REACHED`. Deny with the CLI:
  `run decide` with `--run-id`, `--approval-id` and `--decision deny`, as
  above. Or cancel the run.

#### When the connection changed while the run waited

When the connection that the action uses, or its Secret, was changed,
replaced, turned off or deleted after the run started, the action can't be
sent any more, although the policy still names the connection. `run approval`
says so before anybody tries: it has `cannot_approve: connection_changed`, and
the rest of the answer is what the run asked for, with the connection that it
started with. `may_decide` then says whether you may deny it. The list of runs
doesn't show this; read the approval. An approval is refused with
`CONNECTION_CHANGED`, until the same record is on again, unchanged. It can
only be denied: use `run decide` with `--run-id`, `--approval-id` and
`--decision deny`, as above, or cancel the run. A denial by somebody who may
deny is accepted, and the run ends as
`blocked` with the reason `denied`. Start the workflow again if the action is
still needed. See
[When to write the policy again](releases.md#when-to-write-the-policy-again).

## Send a signal

A signal answers a `w.signal` step. Name the step, and the CLI reads the job,
its place and its revision from the run:

```bash
echo '{"owner": "finance"}' > value.json
limacharlie --oid "$OID" workflow run signal --run-id "$RUN_ID" --step ask_owner \
  --name owner_answer --value-file value.json
```

`--name` is the name in the step, `w.signal("ask_owner", "owner_answer", ...)`.
Without `--step`, the signal answers the run's next wait for that name. For one
item of a map, give `--job-id` instead. The CLI prints the idempotency key on
stderr before it sends: send the same command with `--idempotency-key` and that
key if you lose the answer. The
value is any JSON value up to 64 KiB. It needs `workflow.run.get` and
`workflow.exec`. A signal does not replace an approval and does not settle an
unknown write.

The run's history says who answered: `decided_by` on the `completed` event of
the `w.signal` step, and `run events` shows "answered by" there. It names
nobody when a webhook sent the answer.

### Send a signal before the wait

A run may not have reached its wait when the answer is ready, for example
when a ticket system replies within seconds and the run is still on an
earlier step. Send the signal without a step, and the run's next wait of
that name takes it:

```bash
limacharlie --oid "$OID" workflow run signal --run-id "$RUN_ID" --name owner_answer \
  --value-file value.json
```

The command makes an idempotency key and prints it before it sends, unless
you give `--idempotency-key`. With the API, leave out `job_id`, `at` and
`expected_revision`:

```bash
curl -s -X POST "https://api.limacharlie.io/v1/workflows/$OID/runs/$RUN_ID/signal" \
  -H "Authorization: Bearer $JWT" -H "Content-Type: application/json" \
  -d '{"name": "owner_answer", "value": {"owner": "finance"}, "idempotency_key": "'"$KEY"'"}'
```

- The receipt has `kept: true` when no wait was open yet.
- A run keeps up to 8 early signals of up to 64 KiB each. A ninth gets
  `409 TOO_MANY_WAITING`. One that an open wait already has does not
  count. When a wait opens, an answer to the reference of its own line goes
  first, then the oldest.
- A wait takes one answer: the first one accepted, from a signal or an
  [answer by reference](requests.md#answer-from-another-system). A signal
  that names a wait that already has its answer gets `409 STATE_CHANGED`.
  One that names no wait is kept for the next.
- An answer counts when it arrives before the wait's end, which never moves.
  The wait may end a little after that time, while the sender is checked
  once more. An answer whose sender may no longer signal the run is dropped,
  and the wait takes the next one.
- Permissions are checked when the signal arrives, and again when a wait
  takes it.
- Early signals the run never used go when it ends.
- An [answer by reference](requests.md#answer-from-another-system) that
  arrives after `w.reference` ran, but before its wait opens, is kept the
  same way.

## Reconcile an unknown write

An external service can commit a change even if its reply is lost. Keep the
operation unresolved while the result is `unknown`. Never start a duplicate
run to find out what happened.

A step with the `detail_code` `not_checked` lost its answer when its run
ended or ran out of time, and Workflows no longer checks it: look at the
target yourself first. The action stays open past the run's time limit, until
somebody settles it or its answer comes.

Open the original job in **Runs**. Enter an audit ticket ID or another
reference in **Evidence**. **Look up receipt** checks for a verified result.
**Applied** and **Not applied** [settle the step](#settle-it-as-applied-or-not-applied)
and move the run. A [hold release](#release-a-hold-for-future-changes) does
not.

```bash
limacharlie --oid "$OID" workflow run reconcile --run-id "$RUN_ID" \
  --outcome lookup --evidence-ref TICKET-123
```

The command reads the job, its step, its action and its revision from the
run. When the outcome of several actions is unknown, add `--step` with the
step ID, or `--job-id` for one item of a map. It prints the idempotency key
it made on stderr: pass it with `--idempotency-key` to send the same request
again.
A job that can be looked up this way has `can_check_again: true`, also an
action that is held after a restore. It is absent for an action that has no
lookup, such as `http.send@1`, and when the package of the run is gone. When
another run is sending the same action again at that moment, the lookup is
still refused with `STATE_CHANGED`, and the message says what to wait for.
`can_go_on: true` says that once somebody settles the action, the run goes on
from this step, if its policy still allows it. Without it, the answer is only
recorded: the run was stopped or cancelled, it has no time left, or the group
or map around the step has ended.
The API request is `POST /runs/{run_id}/effects/{effect_id}/reconcile`. Use `lookup` to check
for a late reply saved by Workflows, or to ask the destination. It never
repeats the original write. `lookup` can confirm:

- `cases.create@2` and `cases.note@2`, by their receipt for the operation
  key
- `sensor.isolate@1`, `sensor.rejoin@1`, `sensor.tag@1`, `cases.update@2`,
  `cases.link@1`, `cases.merge@2`, `cases.add_entity@1`,
  `mail.quarantine_copies@2` and `adapter.restart@1`, by reading the object
  back
- any write whose late reply Workflows saved

For any other write it is refused: "this action has no lookup; report what you
found with applied or not_applied". For quota increases and ticket sync, Workflows can
verify a saved late reply against the original request. Neither operation
supports remote receipt lookup. A missing receipt does not prove that the
change failed.

For an `http.send@1`, the job also has `address`: the path and query that went
out, in parts, as the approval of the step showed them. Look the request up at
the service with it. `filled` marks a part that the run filled in, and a
credential is `[REDACTED]`, with `hidden`. `run jobs` shows the address below
the table. It needs `workflow.approve`: without it, the job has
`address_withheld: true` instead. The addresses of one page share 256 KiB. A
job past that has `address_omitted: true`: read the jobs with `--all --limit 1`
to see each one.

`run reconcile` needs `workflow.run.get`, `workflow.approve` and
`workflow.exec`, and checks them when you send it.

### Settle it as applied or not applied

When you checked the destination and know what happened, say so. Your answer
moves the run:

| Outcome | What happens |
| --- | --- |
| `not_applied` | The step fails with the reason `not_applied`. An [`except Failed`](failures.md) handler runs if the flow has one. Otherwise the run fails. The operation key is free again for the same change. |
| `applied` | The run goes on. The step's answer is what the request already says, such as the `sid` of a tag, plus the fields you enter. |

This works for every deployed workflow, without a new build.

When the flow reads fields of the action's answer later, enter them.
`limacharlie --oid "$OID" workflow run jobs --run-id "$RUN_ID" --state needs_resolution`
shows them. The job's `answer_fields` lists them, with `pointer`, `required`,
`some_paths` and a JSON `schema`. An empty list means `applied` needs no
answer. Nobody has to make up a value that the action didn't give them:

| Field | The flow reads it | An answer without it |
| --- | --- | --- |
| `required` | without a default, on every path from here to an end of the flow | is refused |
| `some_paths` | without a default, and at least one path to an end does not | is taken, and `answer_missing` in the answer of `run reconcile` names the field |
| neither | only with a default (`.get()`) | is taken: the flow uses its default |

Workflows looks at the plan, not at the way the run will take. A path goes
along the plan from the step's success to an end of the flow, or of the
`w.map` or `w.group` that the step is in. Both sides of a branch count, and so
do the ways to a handler (`except Failed`, a denial, a timeout). An end by
`raise` reads no return value. The right side of an `and` or `or` is read on
some paths only.

The table output of `run jobs` lists the fields under "To enter with run
reconcile", each with one of these texts:

```text
/json/id (required)
/json/url (only some paths read it; without it a run that takes such a path fails there)
/json/note (optional: the flow has a default for it)
```

`answer_missing` lists, sorted and at most 32, what the answer lacks of what
some paths read. When the run later takes a path that reads one, that step
fails as it would with an answer of the service that lacks the field:
`invalid_input`, and `detail` names it. A run that ends with the settlement
has no `answer_missing`, because nothing reads the answer. When the answer
lacks such a field, `run reconcile` also says so in a line, such as
`The answer lacks /json/url. Only some paths of the flow read that: a run that takes such a path can fail there (invalid_input).`
An empty path in `answer_missing` stands for the answer as a whole. There is
no field to name, so that line starts `The answer lacks a value.`

The refusal message and `answer_missing` name a place as the flow reads it,
also inside a member without a schema of its own, such as `json` of
`http.send@1` or `data` of `extension.request@1`: `/data/id`. For an item of
a list, `answer_fields` lists the whole list: `/data/items` for
`/data/items/0/id`. The list is named when it wasn't entered, and the item
when the list is there without it. A place that the flow takes as a whole on
some paths is named even when only part of it was entered, and the step that
takes it then gets that part.

A field can have `members`: the pointers below it that every later path
reads without a default, whether or not its schema names them, such as
`/json/id` below `json` of `http.send@1`. An answer that lacks one of them is
refused, as for a `required` field.

A flow that passes the whole answer on needs all of it, with the pointer `""`.
So does one that reads more than 32 fields, or reads it in ways that can each
pick another part (one value from more than 64 places of the answer, or more
than 4,096 member names in one step). Give the answer with `--answer`, or in
a file with `--answer-file`:

```bash
limacharlie --oid "$OID" workflow run reconcile --run-id "$RUN_ID" --outcome applied \
  --answer '{"json": {"id": "7"}}' --note "Ticket 7 exists" --evidence-ref TICKET-123
```

In the API request, these are two more fields:

- `answer`: one JSON object in the shape of the operation's result, such as
  `{"json": {"id": "7"}}`, up to 64 KiB. With `applied` only. For an action
  with a callback, it is the callback's value.
- `note`: 1 to 512 characters, with `applied` or `not_applied`. The run page
  and the history show it.

An answer that lacks a required field, or has one that does not fit, is
refused with `REQUEST_INVALID` on `answer`, and the message names the
fields. Nothing changes.

The job and its event then have `finding`: `outcome`, `by`, `by_label`,
`at_ms`, `evidence_ref`, `note`, `fields`, the names of the fields you
entered, and `answer_missing` as in the answer of `run reconcile`. The values
are with the step's output, never in the history. The
run has `findings`, with `count` and `contradicted`.

- The permissions are those of `run reconcile`.
- While the request, a lookup or a resend of it may still bring the answer,
  from any run, you cannot settle the action: the answer is `STATE_CHANGED`,
  and the message says until when. Try again then.
- Until you settle it, the service's own answer comes first. If it arrived
  meanwhile (`late_receipt`), or a callback came before the reply, `applied`
  uses it, and `not_applied` is refused.
- Nothing automatic changes your answer. A reply that comes later is kept.
  When it disagrees, the finding has `contradicted: true`, and the history
  gets an event at the step.
- An action that another run sent under the same operation key is settled
  in that run, and the refusal names it. The runs that wait for it then go
  on by themselves. A run that requires a field nobody entered waits with
  `answer_needed`: enter what is missing there, and what is known already
  stays. It waits until the deadline of its run or its map. Then, or when it
  is cancelled, it ends by itself, and the action counts as applied.
- When the region can no longer open the run's package, you can still settle
  the write, by `lookup` or with what you found. Without the package nobody
  reads an `answer`, so leave it out. The run then ends `failed` with
  `unsupported_package` or `package_gone`. When the package cannot be opened
  just now, the answer is `unavailable`: try again.
- When the rest of `run reconcile` fails after a lookup, for example with
  `unavailable`, send the same command again. It goes on with what the lookup
  found, and nothing is looked up or charged a second time.
- The run's deadline keeps running while it waits. An answer after the
  deadline, or in a cancelled run, is recorded, and the run ends as it would
  without it. No handler runs.

### When a child run needs a resolution

When a child run has an unknown write, the parent waits too. Its job is
`needs_resolution` with the reason `child_needs_resolution`. It has a
`child_run_id` and no `effect_id`, because the write belongs to the child. The
run itself has that reason too, for as long as any of its children needs a
resolution.

1. List the `needs_resolution` jobs of the run in `child_run_id`. If one has the
   reason `child_needs_resolution` again, go on to its own `child_run_id`.
   In a child that was cancelled or timed out, list its `cancelled` and
   `timed_out` jobs too, and follow their `child_run_id`.
2. Reconcile the job that has an `effect_id`, in its own run.

When a `lookup` confirms the write, the child continues, and then the parent:
you do nothing in the parent. The child ends instead if it was cancelled, ran
out of time or lost its permission in the meantime.

When you [settle the write](#settle-it-as-applied-or-not-applied) as
`applied`, the child goes on, and so does the parent. When you settle it as
`not_applied`, the child fails, and the parent can catch that with
[`except Failed`](failures.md) as `child_outcome`.

The parent waits as long as the child's write is unresolved, also past the
`timeout_s` of its `w.subflow` step. When that time passes, the platform
stops the child, and an `except NoAnswer:` handler of the step runs only
once the child has stopped. Until then the parent stays `needs_resolution`,
also after it is cancelled or reaches its own deadline. Only once the write
is settled does the parent end, or run its handler.

`run reconcile` and `run recover` on the parent's job are refused with
`STATE_CHANGED`, and the message names the child run.

### Release a hold for future changes

A lost reply can pause all workflow quota increases for one organization or
all syncs on one ticket pair. Only the original job shows `held_reservation`
(`sensor_quota` or `ticket_pair`). A duplicate run cannot release the hold.

1. Check the billing record or the linked case and ticket. Wait until the original
   request can no longer be in flight. If a saved reply exists, use `lookup`.
2. If the reply is unavailable and you have verified that a new change is
   safe, release the hold as a user or an API key with `workflow.run.get`,
   `workflow.approve` and `workflow.exec`.
3. On the original job, enter the reference in **Evidence**. Confirm that
   you checked the destination, select **Release hold** and confirm the
   specific quota change or ticket pair. With the CLI:

    ```bash
    limacharlie --oid "$OID" workflow run reconcile --run-id "$RUN_ID" \
      --job-id "$JOB_ID" --outcome release_reservation --evidence-ref AUDIT-123
    ```

    For the API, use the same reconcile endpoint with `outcome` set to
    `release_reservation`. Provide the original job ID, occurrence, current
    revision, a nonblank `evidence_ref` such as an audit ticket ID, and a new
    idempotency key. Reuse that key and request if you lose the response.

4. Check that the hold is gone. Inspect the destination again and get
   separate approval for any new change.
   For a [ticket sync](actions.md#sync-a-linked-case-and-jira-issue),
   compare both records before approving. Until the next confirmed write
   to the released field, Workflows can miss edits made on both sides.

Workflows records the operator, evidence reference and original action. It
leaves the operation `unknown` and the original run in `needs_resolution`.
If you know what happened, [settle the step](#settle-it-as-applied-or-not-applied)
instead: that releases the hold too. `not_applied` gives the quota request
back or leaves the ticket pair as it was. `applied` counts the quota as
requested and starts the cooldown, or moves the pair on.
Releasing the hold never sends the original request again, marks it successful
or resumes the run. A later reply cannot take ownership of a newer request.

## After a restore

If a region loses its data, it goes on from a backup. The backup does not
have what runs did between the time of the backup and the time the region
opened again. Nobody can tell from it which actions went out in that time.
So a run from before the restore does not send an outside action by itself.
The action is **held** until a person sends it or drops it.

The organization gets a [`workflow_restored`](#health-events) event as soon
as one of its actions is held, with `count`, `hosts_isolated` (how many held
actions would reconnect a host), `workflow` of the first one, and `restored`
with the two times: `data_until_ms`, the time of the backup, and `opened_ms`,
when the region opened again. Each held action also sends its own
`workflow_run_unclear` with `reason: restored`. The run and the step are
`needs_resolution`, with the reason `restored`.

### What is held

- Every outside action of a run that began before the region opened, of its
  child runs, and of a run that a schedule or an event from before that time
  starts later. An event counts from when it happened.
- A step that was about to send and only waited, for its turn, a busy
  destination or another run, is held too.

These are not held:

- `cases.create@2` and `cases.note@2`: Cases refuses the same case or note
  twice.
- Reads and waits.
- An action whose approval was given after the region opened. The approval
  shows `restored`, so whoever decides knows.
- An undo that a run promised: Workflows checks first that the change is
  still its own.
- An `http.send@1` whose outcome Workflows was checking at the time of the
  backup, on a connection with an [`idempotency_header`](http.md#when-the-outcome-is-unknown).
  It goes out again within the usual 15 minutes.

A run whose time was over when the region opened ends `timed_out`, and
nothing of it is held, although its last action may have gone out. It has
`restored`, like every run from before the restore.

### What else changes for such a run

- A [failure handler](failures.md) or a `timed_out` branch takes over only
  from a read or a Python step. After any other step, such as an action, an
  approval, a signal, a child run or a map, nobody knows how far the run got,
  so a handler could undo what really happened. The step ends with its own
  reason, nothing after it runs, and its `detail_code` is
  `restored_no_handler`. The run counts as failed: it shows in the failure
  numbers, and `monitor.failures` tells of it. The `denied` branch of an
  approval runs as always.
- A `map` that may go on without some items (mode `settled`, or a `quorum`)
  goes on only when every item completed.
- The run goes on from the backup, so a read, an answer or an activity can
  give something else than the first time, and the run can take another
  branch. Every outside action on that branch is held too.

### Decide what to send

`workflow held list` shows the held actions. Those that would reconnect an
isolated host come first: the host stays isolated until you decide. A held
`extension.request@1` has `extension` and `action`, as in
[`run changes`](#see-what-a-run-changed), and `held list`, `held send` and
`held drop` show it as `ext-name/action`.

```bash
limacharlie --oid "$OID" workflow held list
```

Before you send an action, look at its target: did the change, the message or
the ticket already arrive? A held action may have been done before the
restore, so sending it can do it a second time. Then send it or drop it:

```bash
limacharlie --oid "$OID" workflow held send --run-id "$RUN_ID"
limacharlie --oid "$OID" workflow held drop --run-id "$RUN_ID"
```

Add `--step`, `--job-id` or `--effect-id` when a run holds several actions.
For many at once, use `--workflow NAME` or `--everything` with `--reason`,
for the organization you use or with `--group`, `--oid`, `--oids` or
`--all-orgs`. `--dry-run` shows what would happen. A decision about many also
covers what the same runs would hold later, so you do not have to come back
for each step. When a decision about many fails part way, run it again with
the same `--decision-id`: nothing is done twice.

- **Who may decide:** a user or an API key with `workflow.run.get` and
  `workflow.approve`. To send an action whose approval is still valid, you
  must be somebody who [could have given that approval](#who-can-decide).
  Otherwise the send is refused with `DECIDER_NOT_ALLOWED`, and
  [`cannot_decide`](#whether-you-may-decide) says why. An action whose approval has
  expired asks for it again, for exactly the same action, and goes out only
  once it is given. A "send" about many is no approval where the policy names
  `approvers`: such an action asks for its approval again.
- **Drop:** the step ends `failed` with the reason `restored_unclear`
  (`cancelled` in a run that was cancelled or stopped), no handler takes over,
  and nothing after it runs. It never says "not sent": the action may have
  gone out before the restore. A host that the action would have reconnected
  stays isolated: `held drop` prints how to reconnect each one, and
  `--reconnect-file` writes those commands to a file first. Keep it, because
  nothing lists these hosts again.
- **A drop is final.** A later "send" about many leaves out what an earlier
  "drop" covers, and says how many it left out in `already_dropped`. After a
  "drop" of one workflow, a "send" about everything sends everything but that
  workflow, also what it holds later. Only a "send" for that workflow lifts it,
  and only for what is held after it. A "drop" after a "send" still stops what
  has not gone out yet. A request that is already on its way is not taken
  back, and when its answer is lost, it waits for a person.
  `held send --run-id` is refused with `STATE_CHANGED` for an action that is
  dropped. One case differs: an action that still waits for its approval when
  you drop. When every vote of its approval comes clearly after the drop, the
  approval is a new decision about that one action, and the action sends. A
  vote given before the drop, or at about the same time, leaves it dropped. To
  do any other dropped action after all, start a new run.
- **Without a decision**, a held step waits 7 days. The time limits of the
  step and its run move by as much. Then it ends as if it were dropped. When
  the run ends or is stopped first, the step ends the same way.
- **Receipt and note:** the answer of a send or a drop of one action names
  the `workflow` and the `operation`, as the answer of an approval does. In the
  API, a send or a drop can say why in `note`, which shows as `decision_note`
  like [a note with a decision](#a-note-with-a-decision).
- **Settle it yourself:** when you find at the target that the action was
  done, [settle the step](#settle-it-as-applied-or-not-applied) as `applied`.
  Nothing sends or drops it after that.
- When the service refuses what was sent after the restore, that says nothing
  of the first action: the service may refuse it because it was done. The step
  ends with the refusal, and [the run's changes](#see-what-a-run-changed) show
  the action as `unclear` with `restored_unclear`.

If the region is restored once more, what is still held waits 7 days again,
and the earlier decisions about many no longer count.

### What stays forbidden

What people forbade stays forbidden after a restore, also when they did it
after the backup: stops, revocations, denied releases, a lower monthly run
limit, cancelled runs, denied actions and deleted evidence. A run that ends
for such a reason holds nothing.

What somebody allowed again after the backup is forbidden once more, because
a restore cannot tell a real decision from a mistake: a lifted stop, a
cleared revocation, the approval of a denied release, and a higher monthly
run limit. The reason of such a stop or revocation then ends with
"[restored: this was allowed again at TIME, after the backup, and is
forbidden until somebody allows it once more]". One exception: a stop that
was both made and lifted after the backup stays lifted.

Right after the region opens, every organization with a workflow gets a
[`workflow_restored`](#health-events) event without `count`. Its `message`
reads: "The region was restored from a backup, and its data goes until TIME
UTC. Stops, denials, revocations and run budgets are known until TIME UTC.
One that was made in the last moments before the failure could be missing,
so please check those that matter to you."

- `forbidden_known_until_ms` is until when the region knows what was
  forbidden. A stop, denial or revocation from the last moments before the
  failure, up to about 2 minutes, may be missing, so check the ones that
  matter to you and make them again.
- `still_forbidden` lists what is forbidden again, at most 20, and
  `still_forbidden_more` counts the rest. Each has a `kind` (`stop`,
  `revocation`, `release` or `budget`), the ID of that kind, `allowed_ms`,
  when it was allowed after the backup, and `allow_again`, how to allow it
  once more: [lift the stop](governance.md#lift-a-stop) again,
  [clear the revocation](governance.md#revocation) again,
  [approve the release](releases.md#optional-review) again, or set the
  [monthly run limit](governance.md#monthly-run-limits) again.
- `tables_behind` lists the tables whose records went back to the backup, at
  most 20, with `tables_behind_more`. `tables_not_compared` lists those of
  which the region cannot tell, with `tables_not_compared_more`.
- `workflow` names one workflow of the organization: the first that is still
  forbidden, if any.

What a person allowed is not kept either. An approval given after the backup
is asked for again, and a release made after the backup is made and reviewed
again. The counts behind every limit go back to the backup, so the starts of
the lost time do not count toward the month: a month can have more runs than
its limit.

### What new runs cannot know

Nothing is held of a run that begins after the restore for something new. It
still misses what the lost time wrote:

- A [table](data.md#shared-tables) is as it was at the time of the backup,
  without the rows written since. A restore does not change
  [Lookups](../../7-administration/config-hive/lookups.md), so keep a list that keeps things safe, such as hosts that
  must never be isolated, in a Lookup and read it with `lookup.get@1`. The step
  [fails when the Lookup is not there](actions.md#detections-events-and-searches).
- An operation key used in that time is free again, so a business key does not
  stop a second write.
- A start that a webhook or a client sends again, because the first answer was
  lost, starts a new run: neither the first run nor its idempotency key is in
  the backup. A start by a D&R rule or a schedule counts from when it happened,
  so that run is held instead.

So after a restore, check whether the first start did its work before you send
it again.

## Recover a failed run

Recovery runs the step that ended a run once more, and the run goes on from
it. It works only when all of this is true:

- The step is a read or an activity, it ended `failed` or `blocked`, and it is
  not inside a `map`, `spawn` or `group`.
- The run did not end by a `raise` in a [`Failed` handler](failures.md). The
  handler already acted.
- It has run fewer than 4 times, or more for a step that
  [polls](language.md#ask-until-it-is-ready).
- The run is over, was not cancelled, is not a child, and has no unknown
  write or open restore.
- The run's time limit (`run_seconds`) has not passed, the policy still
  allows the step, and the connection that the step uses is the same.
- Nobody [stopped](governance.md#emergency-stop) or revoked the workflow
  since. A run from before a stop never goes on, also after the stop is
  lifted: recovery is refused with `WORKFLOW_STOPPED`.

The job of such a step has `can_recover: true` in `run jobs`, and `run get`
prints the command. Then this is enough:

```bash
limacharlie --oid "$OID" workflow run recover --run-id "$RUN_ID"
```

It finds the step, reads what it needs from the run, and prints the request
on stderr. It needs `workflow.run.get`, `workflow.approve` and
`workflow.exec`.

Without `can_recover`, recovery would be refused as things are now, or
Workflows could not find out in time: read the job again. It can still be
refused with `can_recover` when something changed since, or when the workflow
has as many active runs as `max_active` allows. To ask for a given job all the
same, add `--job-id`.

If a write is `unknown`, [reconcile it](#reconcile-an-unknown-write) first and do
not start a new run. In any other case, fix the cause and start a new run with
the same `operation_key` values: writes that already happened are not repeated.

A key [cannot be used again](actions.md#business-keys-and-receipts) after its
write ended as `conflict`, or after the connection it used changed. Check the
destination first, then use a new key only if the change is still needed.

A provider can finish an action while Workflows is checking whether the run
may use the result. If that permission check expires, Workflows can repeat
the check without sending the action again. If the checks keep expiring,
the run can fail with `infrastructure` even though the action succeeded.
Check the receipt before deciding what to do next. An uncertain write still
requires reconciliation.

If a run recovery request loses its reply, send exactly the request that the
command printed again, with `--file`. A new key is a new command.

## Cancel a run

```bash
limacharlie --oid "$OID" workflow run cancel --run-id "$RUN_ID" \
  --expected-revision "$(limacharlie --oid "$OID" workflow run get --run-id "$RUN_ID" | jq -r .revision)" \
  --idempotency-key "$KEY"
```

A cancel works at the first try. A busy run has another revision with every
step, so Workflows takes the cancel whatever revision it names.

No new step is scheduled. A Python step that was just starting may still
start within 2 seconds of the cancel. Reads it asks for after the cancel are
refused, its result does not move the run on, and it is normally stopped
within 5 seconds, or about 14 when the platform cannot reach it. A call that
was already sent can still complete.

A cancel takes nothing back. What the run already did stays done, and hosts
that it isolated stay isolated until someone reconnects them. A step that would
reconnect them later in the flow does not run. `run get` names the hosts that
the run left isolated, and [`run changes`](#see-what-a-run-changed) lists every
change of the run. Undo by hand what you need to.

To end every run of a workflow, in one organization or many, use an
[emergency stop](governance.md#emergency-stop).

## Operations summary

The operations, monitor, obligation and health endpoints provide bounded
views for operators. Follow pagination and inspect exact runs when diagnosing an
aggregate. Monitor alerts are notifications, not authority to restart a run or
submit another effect.

## Test changes and roll back

Use [tests and replay](testing.md) for decisions against fixtures or
captured observations. A replay does not repeat the original writes. It needs a
run [recorded with `capture`](data.md#capture-evidence-deliberately).

[Rolling back](releases.md#roll-back) selects a retained release for new
runs with one policy write. It does not cancel runs in progress or undo
their external effects.

## Delete an organization with Workflows

Cancelling stops further eligible work on one run. Rolling back changes the
release for future runs. [Deleting the organization](../../7-administration/org-lifecycle.md#deleting-an-organization)
stops all its workflows for good and removes its runs, schedules, queues,
tables, history and packages in the background.

Deletion does not wait for pending approvals, unknown writes or restores,
and it cannot recall a request already sent to an external service. Settle
[unknown writes](#reconcile-an-unknown-write) and finish restores first if
the outcome matters.
