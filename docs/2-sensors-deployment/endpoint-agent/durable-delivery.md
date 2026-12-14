# Durable Telemetry Delivery

Durable telemetry delivery is a mode of the native Endpoint Agent
(Windows, Linux and macOS). In this mode the sensor keeps a bounded, in-memory
copy of the telemetry it sent until LimaCharlie confirms that the telemetry is
stored. If the confirmation does not arrive, for example because a LimaCharlie
endpoint server was lost, the sensor sends the telemetry again.

## What It Protects Against

Without this mode, a sensor discards telemetry as soon as it has been written
to its connection to the cloud. LimaCharlie then stores that telemetry in
batches, which takes a couple of minutes. If the LimaCharlie endpoint server
that received the telemetry dies during that time, for example because it
crashes or its machine is lost, the telemetry it had not yet stored is lost.

Durable delivery removes that loss window: the sensor keeps what it sent until
LimaCharlie confirms that the telemetry is stored, and sends it again if the
confirmation does not come. LimaCharlie confirms telemetry only once its events
are stored and the detections your rules reported from them are stored too, so
a detection is not lost either when a server is lost before storing it: the
sensor sends the events again and the rules make the detection again. It does
this within the limits listed under
[What It Does Not Cover](#what-it-does-not-cover).

## Availability

The mode is turned on per organization by LimaCharlie. There is nothing to
configure on the sensor and no setting in the web application.

It also needs a sensor version that supports it. Support is part of an
upcoming sensor release; the
[release notes](../../10-release-notes/endpoint-agent.md) will list the first
version that has it. Sensors that do not support it keep working exactly as
before, and sensors that do support it stay idle until the mode is on for
the organization.

When the mode is turned off for an organization, its sensors leave it within
about five minutes, which is the interval at which sensors report their state.

## At-Least-Once Delivery

With durable delivery, an event that the sensor sent reaches LimaCharlie at
least once, within the limits listed under
[What It Does Not Cover](#what-it-does-not-cover). This is not exactly once:
after a sensor reconnects or a LimaCharlie endpoint server is
lost, the sensor sends again what was not yet confirmed, and some of it may
already have been stored. In that case the same event is received twice.

LimaCharlie asks the sensor to send its unconfirmed telemetry again each time
the sensor starts a new session with it. To make this visible, an event that
the sensor sent again at that request carries `routing.replayed` set to `true`,
and it keeps the `routing.event_id` of the first copy. Events that were not
sent again do not carry the field at all. In rare cases an event that the
sensor itself had to resend in a new batch before LimaCharlie asked for it,
such as a reply to a command, comes back with a new `routing.event_id`; a
system that drops duplicates by event ID then keeps both copies. A replayed event is either a repeat
of an event you already have or the only copy, if the original was lost.

```json
{
  "routing": {
    "event_type": "NEW_PROCESS",
    "event_time": 1656959942437,
    "event_id": "5f0c3a9e-6f0e-4d3e-9a43-4a8d7f2b1c10",
    "sid": "bb4b30af-aaaa-aaaa-aaaa-f014ada33345",
    "hostname": "workstation-01",
    "replayed": true
  },
  "event": {
    "FILE_PATH": "C:\\Windows\\System32\\cmd.exe",
    "COMMAND_LINE": "cmd.exe /c whoami"
  }
}
```

The field is documented with the other fields in
[The `routing` Section](../../8-reference/routing.md).

!!! note "No indicator that the mode is on"
    The only sign of the mode in your data is the `routing.replayed` field on
    events that were sent again. Replays are rare, so the absence of the field
    does not show that the mode is off.

## What Changes for Detections and Outputs

A replayed event is processed like any other event:

- **Detection and Response rules** run on it. For a rule whose response only
  reports detections (`report` actions, optionally with `wait`), LimaCharlie
  usually does not report again a detection it already stored for the
  original event. This is best effort, and the rule can still report a second
  time, for example when the replay arrives before the original detection was
  stored, or more than about 20 minutes after it was. A rule whose response
  does anything else (adds a tag, sends a task, calls an extension, sends the
  event to an output, and so on) responds to the replay again, all of its
  actions included, so that nothing it was doing when a server was lost is
  dropped. A replay can also be the only copy that reaches LimaCharlie, in
  which case the rule responds to it and produces a detection that would
  otherwise have been missed. The detection created from a replayed event
  carries `routing.replayed` too, so you can tell it apart.
- **Detection outputs** can receive a detection twice, for the reasons above
  or when a server was lost after it sent the detection to your outputs but
  before the detection was stored. Both copies carry the same source
  `routing.event_id`.
- **Outputs** (webhook, S3, and so on) receive the replayed event as well, so
  the receiving system can see the same activity twice.
- **Event IDs**: a replayed event keeps the `routing.event_id` of the first
  copy (with the rare exception above), so the receiving system can drop
  duplicate events by event ID. A
  detection carries the `routing.event_id` of the event it was made from, and
  one event can match several rules, so compare detections on the event ID
  together with the rule that made them (`source`, `source_rule`) and the
  detection name (`cat`).

### Excluding Replayed Events in a D&R Rule

A replayed event has `routing/replayed` set to `true`. Events that are not
replays do not have the field, so an `is` check on it does not match them.

To keep a rule from matching replayed events at all, for example a rule whose
actions should not run twice, add a negated `is` check on `routing/replayed`:

```yaml
detect:
  event: NEW_PROCESS
  op: and
  rules:
    - op: ends with
      path: event/FILE_PATH
      value: cmd.exe
    - op: is
      not: true
      path: routing/replayed
      value: true
respond:
  - action: report
    name: cmd-exe-launched
```

Think before adding this check to every rule. If the original copy of an event
was lost with a failed cloud node, the replayed copy is the only one, and a rule
that ignores replays does not fire on it. Excluding replays suits rules whose
response is not safe to repeat, or whose duplicate alerts are costly.

To match only replayed events, for example to count them or to review what was
sent again, use:

```yaml
detect:
  event: NEW_PROCESS
  op: is
  path: routing/replayed
  value: true
respond:
  - action: report
    name: replayed-event-seen
```

The same condition works with the `exists` operator on `routing/replayed`. See
[Detection Logic Operators](../../8-reference/detection-logic-operators.md) for
the operators and [Response Actions](../../8-reference/response-actions.md) for
actions such as `suppression`.

### Outputs

The documented output filters are by event type, sensor tag and detection
category (see
[Filtering and Transforming Streams](../../5-integrations/outputs/stream-structures.md#filtering-and-transforming-streams)).
There is no output filter on a field such as `routing.replayed`. If the
system that receives the data should not keep duplicates, drop an event whose
`routing.event_id` it already has (for detections, the same event ID, rule
and detection name): a replayed event keeps the `event_id` of the first copy,
so this removes repeats and keeps a replay that is the only copy.
Dropping every record with `"replayed": true` instead trades duplicates for
possible loss, since a replay may be the only copy if the original was lost.
Events without the field were not sent again.

## What It Does Not Cover

- **Sensor restart or host crash.** The copy the sensor keeps is in memory, not
  on disk. If the sensor process or the host stops, the copy is gone.
- **Very high telemetry rates.** The copy is bounded (see below). A sensor that
  produces more telemetry than the bound can hold while it waits for a
  confirmation releases its oldest copies, and those are no longer protected.
  Behavior for them is the same as without the mode.
- **LimaCharlie not answering.** If the sensor receives no message from
  LimaCharlie for 10 minutes after it sent telemetry in this mode, it releases
  its copy and leaves the mode until LimaCharlie turns it on again.
- **Delivery to your own outputs.** Only the telemetry LimaCharlie stores for
  your organization is confirmed. LimaCharlie does not wait for, or confirm,
  delivery to a webhook, a storage bucket or any other output you configured.
- **Telemetry sent before the mode is on.** After a sensor starts, the first
  telemetry it sends before the cloud enables the mode is not protected.

## Sensor Resource Use

By default, the sensor keeps at most 100,000 events or 24 MiB (estimated size)
of recently sent telemetry, whichever comes first. The copy is held in memory
and has a limit of its own, separate from the queue of telemetry waiting to be
sent, which keeps its usual limits. A sensor that sends little telemetry
typically holds little: the copy only has to cover the time until LimaCharlie
confirms the storage, a couple of minutes.

The memory the copy uses is larger than the estimated size. In the worst case,
a sensor that sends a very large number of small events can use about 100 MB of
additional memory. Plan for that on hosts with little memory.

## Questions

**Will I see duplicates all the time?**
No. Replays happen after a sensor reconnects or a cloud node is lost, and most
events are never replayed.

**Does it change what is stored or how long it is kept?**
No. Retention settings are unchanged. The differences are the possible
duplicates and the `routing.replayed` field on events that were sent again.

**What happens to a sensor that does not support it?**
Nothing. It keeps working as before, and nothing is sent to it.

## Related Documentation

- [The `routing` Section](../../8-reference/routing.md)
- [Detection Logic Operators](../../8-reference/detection-logic-operators.md)
- [Output Stream Structures](../../5-integrations/outputs/stream-structures.md)
- [Endpoint Agent Versioning and Upgrades](versioning-upgrades.md)
