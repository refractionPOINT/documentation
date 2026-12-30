# Stateful Rules

## Overview

> It's recommended to first read [Detection & Response rules](tutorials/writing-testing-rules.md) before diving into stateful rules.

In LimaCharlie, a Stateful Rule tracks and remembers the state of past events to make decisions based on historical context. Unlike stateless rules, which evaluate events in isolation, stateful rules can detect patterns over time, such as multiple failed logins within an hour. This enables more complex and accurate detection, allowing users to trigger actions only when specific conditions are met across multiple events or timeframes.

Events in LimaCharlie have well-defined relationships to one another using `routing/this`, `routing/parent`, `routing/target`, and can even be implicitly related by occurring in a similar timeframe. The relation context can be useful for writing more complex rules.

These are called "stateful" rules.

## Detecting Children / Descendants

To detect events in a tree you can use the following parameters:

- `with child`: matches children of the initial event
- `with descendant`: matches descendants (children, grandchildren, etc.) of the initial event

Aside from how deep they match, the `with child` and `with descendant` parameters operate identically: they declare a nested stateful rule.

For example, let's detect a `cmd.exe` process spawning a `calc.exe` process:

```yaml
# Detect initial event
event: NEW_PROCESS
op: ends with
path: event/FILE_PATH
value: cmd.exe
case sensitive: false
with child: # Wait for child matching this nested rule
  op: ends with
  event: NEW_PROCESS
  path: event/FILE_PATH
  value: calc.exe
  case sensitive: false
```

Simply put, this will detect:

```batch
cmd.exe --> calc.exe
```

Because it uses `with child` it will not detect:

```batch
cmd.exe --> firefox.exe --> calc.exe
```

To do that, we could use `with descendant` instead.

## Detecting Proximal Events

To detect repetition of events close together on the same Sensor, we can use `with events`.

The `with events` parameter functions very similarly to `with child` and `with descendant`: it declares a nested stateful rule.

For example, let's detect a scenario where `5` bad login attempts occur within `60` seconds.

```yaml
event: WEL
op: is windows
with events:
  event: WEL
  op: is
  path: event/EVENT/System/EventID
  value: '4625'
  count: 5
  within: 60
```

The top-level rule filters down meaningful events to `WEL` ones sent from Windows sensors using the `is windows` operator, and then it declares a stateful rule inside `with events`. It uses `count` and `within` to declare a suitable timespan to evaluate matching events. See [Counting Events](#counting-events) for how the two work.

!!! note "Process exits reset `with events`"
    When any process exits on the sensor, `with events` forgets what it matched so far. The exception is a rule like the one above, where the only thing under `with events` is a single `count` with a `within`. A count combined with another event, such as 5 failed logons and then a successful one, is still forgotten. To detect one event followed by a different one some time later, use a [sensor variable](sensor-variables.md) with a `ttl` instead.

## Stateful Rules

Stateful rules — the rules declared within `with child`, `with descendant` or `with events` — have full range. They can do anything a normal rule might do, including declaring nested stateful rules or using `and`/`or` operators to write more complex rules.

### Name the Event in Every Nested Rule

Set `event` (or `events`) on the nested rule, or on each branch of its `and`/`or`, as every example on this page does.

On live traffic, a nested rule with no `event` is only given process start and exit events, sensor start and stop events, and the event types named elsewhere in the rule. [Replay](../5-integrations/services/replay.md) gives it every event, so the same rule can match in Replay and never match live.

### Combining Conditions

Here's a stateful rule that uses `and` to detect a specific combination of child events:

```yaml
event: NEW_PROCESS
op: ends with
path: event/FILE_PATH
value: outlook.exe
case sensitive: false
with child:
  op: and
  rules:
    - op: ends with
      event: NEW_PROCESS
      path: event/FILE_PATH
      value: chrome.exe
      case sensitive: false
    - op: ends with
      event: NEW_DOCUMENT
      path: event/FILE_PATH
      value: .ps1
      case sensitive: false
```

The above example is looking for an `outlook.exe` process that spawns a `chrome.exe` process and drops a `.ps1` (powershell) file to disk. Like this:

```text
outlook.exe
|--+--> chrome.exe
|--+--> .ps1 file
```

The two conditions are met by two different events. When both must be true of the same event, add [`is stateless: true`](#flipping-back-to-stateless).

### Chains of Three or More Processes

A `with child` rule only looks at direct children, so a `with child` nested in another `with child` never sees the third process. Use `with descendant` at every level but the last. This detects `outlook.exe --> cmd.exe --> powershell.exe`:

```yaml
event: NEW_PROCESS
op: ends with
path: event/FILE_PATH
value: outlook.exe
case sensitive: false
with descendant:
  event: NEW_PROCESS
  op: ends with
  path: event/FILE_PATH
  value: cmd.exe
  case sensitive: false
  with child:
    event: NEW_PROCESS
    op: ends with
    path: event/FILE_PATH
    value: powershell.exe
    case sensitive: false
```

It also matches when other processes sit between `outlook.exe` and `cmd.exe`.

### Counting Events

Nested rules can use `count` and `within` to match only when enough events occur close together:

| Parameter | Description |
|---|---|
| `count` | How many events must match, `1` or more. Defaults to `1`. |
| `within` | Number of seconds in which they must all occur. |

Write both as plain numbers. A quoted value such as `count: "5"` or `within: "60"` is ignored without an error: the first rule then matches on a single event, and the second has no time limit.

Always set `within` next to `count`. Without it the count has no time limit, and under `with events` it goes back to zero each time a process exits on the sensor.

For example, a rule that matches on Outlook writing 5 new `.ps1` documents within 60 seconds:

```yaml
event: NEW_PROCESS
op: ends with
path: event/FILE_PATH
value: outlook.exe
case sensitive: false
with child:
  op: ends with
  event: NEW_DOCUMENT
  path: event/FILE_PATH
  value: .ps1
  case sensitive: false
  count: 5
  within: 60
```

#### Counting Events That Match Several Conditions

To count events with an `and` or an `or`, add `is stateless: true` next to `count`. This matches on 5 failed remote desktop logons within 60 seconds:

```yaml
event: WEL
op: is windows
with events:
  event: WEL
  op: and
  is stateless: true
  count: 5
  within: 60
  rules:
    - op: is
      path: event/EVENT/System/EventID
      value: '4625'
    - op: is
      path: event/EVENT/EventData/LogonType
      value: '10'
```

!!! warning "Without `is stateless: true`, unrelated events are counted"
    In a nested rule, a condition that was met once stays met. After one failed remote desktop logon both conditions above are met, and any `WEL` event that follows adds one to the count. One failed logon and four unrelated events would match.

#### Counting with `contains`

The [`contains`](../8-reference/detection-logic-operators.md#contains) operator has a `count` of its own: the number of times the text must appear in the value. In a nested rule, one `count` on a `contains` sets both. To count events, put the `contains` in an `and` and set `count` there:

```yaml
with child:
  event: NEW_PROCESS
  op: and
  is stateless: true
  count: 3
  within: 60
  rules:
    - op: contains
      path: event/COMMAND_LINE
      value: -enc
```

### Choosing Event to Report

A reported detection will include a copy of the event that was detected. When writing detections that match multiple events, the default behavior will be to include a copy of the initial parent event.

In many cases it's more desirable to get the latest event in the chain instead. For this, there's a `report latest event: true` flag that can be set. Piggy-backing on the earlier example:

```yaml
# Detection
event: NEW_PROCESS
op: ends with
path: event/FILE_PATH
value: outlook.exe
case sensitive: false
report latest event: true
with child:
  op: and
  rules:
    - op: ends with
      event: NEW_PROCESS
      path: event/FILE_PATH
      value: chrome.exe
      case sensitive: false
    - op: ends with
      event: NEW_DOCUMENT
      path: event/FILE_PATH
      value: .ps1
      case sensitive: false

# Response
- action: report
  name: Outlook Spawning Chrome & Powershell
```

The event returned in the detection will be either the `chrome.exe` `NEW_PROCESS` event or the `.ps1` `NEW_DOCUMENT` event, whichever was last. Without `report latest event: true` being set, it would default to including the `outlook.exe` `NEW PROCESS` event.

### Flipping back to stateless

Since all operators under the `with child` and `with descentant` are operating in stateful mode (meaning all the nodes don't have to match a single event, but can match over multiple events), sometimes you want a operator and the operators underneath to flip back to stateless mode where they must match a single event. You can achieve this by setting `is stateless: true` in the operator like:

```yaml
# Detection
event: NEW_PROCESS
op: ends with
path: event/FILE_PATH
value: outlook.exe
case sensitive: false
report latest event: true
with child:
  op: and
  is stateless: true
  rules:
    - op: ends with
      event: NEW_PROCESS
      path: event/FILE_PATH
      value: evil.exe
      case sensitive: false
    - op: contains
      event: NEW_PROCESS
      path: event/COMMAND_LINE
      value: something-else
      case sensitive: false
```

This matches one `evil.exe` process whose own command line contains `something-else`. Without `is stateless: true` it would also match `evil.exe` and another child with `something-else` in its command line. All the conditions are tested on one event, so give them all the same `event`.

## Caveats

### Testing Stateful Rules

Stateful rules are forward-looking only and changing a rule will reset its state.

Practically speaking, this means that if you change a rule that detects `excel.exe -> cmd.exe`, `excel.exe` will need to be relaunched while the updated rule is running for it to then begin watching for `cmd.exe`.

[Rule unit tests](unit-tests.md) do not cover stateful rules. They evaluate the `detect` block one event at a time with no cross-event state, so a rule using `with child`, `with descendant` or `with events` is **rejected outright when it carries a `tests` block**:

```text
error parsing rule: rule context does not support stateful operators
```

Use [Replay](../5-integrations/services/replay.md) to exercise a stateful rule instead — it compiles the rule with the full engine and runs it over historical sensor traffic or a list of events supplied in the request, so the correlation is actually evaluated.

### Using Events in Actions

Using `report` to report a detection works according to the [Choosing Event to Report](#choosing-event-to-report) section earlier. Other actions have a subtle difference: they will *always* observe the latest event in the chain.

Consider the `excel.exe -> cmd.exe` example. The `cmd.exe` event will be referenced inside the response action if using lookbacks (i.e. `<<routing/this>>`). If we wanted to end the `excel.exe` process (and its descendants), we would write a `task` that references the parent of the current event (`cmd.exe`):

```yaml
- action: task
  command: deny_tree <<routing/parent>>
```

---

## See Also

- [D&R Rules Overview](index.md)
- [Writing Rules](tutorials/writing-testing-rules.md)
