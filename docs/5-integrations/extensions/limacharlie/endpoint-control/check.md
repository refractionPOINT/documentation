# Checking a machine

There are two questions, and they have different answers:

- **What should happen?** `endpoint-control check` answers from your saved policies and rules.
- **What does the sensor run now?** The sensor's status answers that. They can differ until the sensor has synced.

## What should happen

Ask about a program:

```bash
limacharlie endpoint-control check --area programs --sid "$SID" \
  --path 'C:\Tools\tool.exe' --signer 'C=US, O=Example Corp, CN=Example Corp'
```

Or about a connection:

```bash
limacharlie endpoint-control check --area network --sid "$SID" \
  --path /usr/bin/curl --remote 203.0.113.10 --port 443 --protocol tcp
```

Nothing is changed, and nothing is sent to the machine. It can be offline.

Instead of `--sid`, you can describe a machine, for example to see what a tag would do:

```bash
limacharlie endpoint-control check --area network --platform linux --tag servers \
  --remote 203.0.113.10 --port 443 --protocol tcp
```

Tell it all you know about the program, because a rule can name any of it: `--path`, `--signer`, `--signing-id`, `--signer-root` and `--sha256`. For a connection there are also `--domain`, `--direction` (`outbound` when left out) and `--user`.

### Read the answer

| Field | Meaning |
| --- | --- |
| `policy`, `mode` | The policy that settles this area on the machine, and its mode. |
| `decision` | `allow`, `block`, `report` (allowed, and reported) or `none` (no policy covers the area). |
| `enforced` | Whether the decision takes effect. It is `false` in `audit` and `rehearsal`, where a `block` is only reported. |
| `step` | What settled it, in the [order of decisions](decisions.md): `block`, `app_default`, `allow`, `os_vendor`, `policy_default` or `no_policy`. |
| `rule` | The rule, if one settled it. |
| `reason` | The same in a sentence. |
| `warnings` | What the check couldn't know, or what may be different on the machine. |

The check knows only what you tell it. It can't see what a program is signed with, which addresses the machine has learned for a domain, or whether a trusted installer wrote a file.

## What the sensor runs

A sensor reports its state with every sync, in `APP_CONTROL_STATUS` for programs and `NETWORK_CONTROL_STATUS` for the network. In the console, open the sensor's **Overview**, or the fleet view under **Sensors > Endpoint Control**.

To ask an online sensor about programs now:

```bash
limacharlie task request --sid "$SID" --command app_control_policy
```

The answer also has the sensor's rules. For the network, send `get_debug_data` and read `NETWORK_CONTROL_STATUS` in the `DEBUG_DATA_REP` event:

```bash
limacharlie task send --sid "$SID" --task get_debug_data
```

Look at these fields:

| Field | What to look for |
| --- | --- |
| `..._POLICY_LABEL` | The name of the policy you expect. |
| `..._MODE` | `0` off, `1` audit, `2` rehearsal, `3` enforcing. A number below the one you set means that the sensor fell back. |
| `..._DEGRADED` | `0`. Anything else says what is wrong, for [programs](../../../../8-reference/edr-events.md#app_control_policy_rep) and for the [network](network.md#degraded-bits). |
| `..._REFUSED` | Absent. If it is there, the sensor refused the last policy. See the [reasons](alerts.md#refused-program-policies). |
| `..._ENFORCED` | What the part that blocks says: the Windows driver, the macOS extension or the Linux kernel programs. Its mode should be the same. If it is missing, that part didn't answer. |

On Windows, `audit` for programs doesn't use the driver. A healthy sensor then says mode `1` for itself and mode `0` in `APP_CONTROL_ENFORCED`. Before endpoint agent 5.6.0, it also sets bit `0x040` of `APP_CONTROL_DEGRADED`.

The same name and mode don't prove that your last edit arrived. Make the sensor do something that the edit changes, and look at the events.

## When a change doesn't arrive

1. Has the sensor synced since? It does so every 5 minutes while it is online.
2. Does `check` name the policy you expect? If not, look at `priority`, `platforms` and the tags.
3. Does `limacharlie org errors` name a record or a limit? Then sensors keep what they have. See [When a machine is not turned off](stopping.md#when-a-machine-is-not-turned-off).
4. Does the sensor have an `acl:` tag? The extension needs [access to that scope](../endpoint-control.md#permissions).
5. Is the sensor [new enough](../endpoint-control.md#requirements)?

## Permissions

`check` needs `app_control.get` and `ext.request`. Sending a command to a sensor needs `sensor.task`.

## See also

- [How a decision is made](decisions.md)
- [`app_control_policy` command](../../../../8-reference/endpoint-commands.md#app_control_policy)
