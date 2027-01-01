# Lockdown and install mode

Both put one machine in another state for a while, with a sensor tag:

- **Lockdown** contains a machine during an incident. Only the operating system, the sensor and the programs you allow keep running. The network stays up.
- **Install mode** lets somebody install or update software on a machine that normally blocks it. Everything runs, and you can review afterwards what did.

Neither is a feature of its own. Each is an ordinary [policy](policies.md) that matches one tag and is checked before your other policies:

| | Lockdown | Install mode |
| --- | --- | --- |
| Policy name | `lockdown` | `install-mode` |
| Tag | `appctl-lockdown` | `appctl-install-mode` |
| Mode | `enforcing` | `audit` |
| Running programs that the policy blocks | Stopped | Reported |
| Rules that apply | Those without `policies`, or that name `lockdown` | Those without `policies`, or that name `install-mode` |
| Ends | When you remove the tag, or after a time you set | After the time you set |
| With both tags | Lockdown wins | |

Both policies have only a `programs` area. What the machine may connect to stays as it was.

## Set them up

In the console, set up lockdown once under **Sensors > Endpoint Control**, or let the first use create the policy. With records, save these two:

```yaml
hives:
  endpoint_control_policy:
    lockdown:
      data:
        priority: -2000
        tags: [appctl-lockdown]
        programs:
          mode: enforcing
          default: block
          trust_os_vendor: true
          on_enable: terminate
      usr_mtd: {enabled: true}
    install-mode:
      data:
        priority: -1000
        tags: [appctl-install-mode]
        programs:
          mode: audit
          default: block
      usr_mtd: {enabled: true}
```

They only work if they are checked first. `lockdown` needs a lower `priority` number than every other policy that has a `programs` area, and `install-mode` needs the next lowest. Keep both enabled, and don't add other tags or platforms to them.

Nothing happens until a machine has the tag. One exception: if the organization still has App Control or Network Control records, [convert them first](moving.md). Otherwise this first new policy turns off the machines that only the old records cover.

## Lockdown

### Start it

From the console, choose lockdown on the sensor's page, or for a selection in the sensor list. The console asks for a reason, and keeps it in a second tag on the sensor. Don't put secrets in it.

With the CLI, add the tag:

```bash
limacharlie tag add --sid "$SID" --tag appctl-lockdown
```

Add `--ttl 3600` to end it after an hour. Without it, lockdown stays until you remove the tag.

!!! warning "Lockdown is not immediate"
    The machine gets the policy at its next sync, usually within 5 minutes. An offline machine gets it when it comes back. The tag says that you asked for lockdown, and not that it is in place. To be sure, [read the sensor's status](check.md#what-the-sensor-runs). To cut the machine off from the network as well, [isolate it](../../../../8-reference/endpoint-commands.md#segregate_network).

### What keeps running

- The programs of the operating system, and the sensor.
- What your rules allow, if a rule has no `policies` or names `lockdown`. To allow your response tools only during lockdown, name only `lockdown`:

    ```yaml
    apps:
      - path: 'C:\IR-Tools\'
    run: allow
    policies: [lockdown]
    ```

- What a [trusted installer](rules.md#trusted-installers) starts or wrote, under the same condition. Such a rule is a wide gap in a lockdown. Name the policies it is for.
- A few programs that are [never stopped](programs.md#programs-that-are-already-running).

Everything else is stopped, and can't start again.

On Linux, that is every program from outside the distribution's own packages: Docker CE, software from other repositories, snaps and programs under `/opt`. The distribution's own SSH server keeps working. Containers that run may go on, but without their runtime you can't start or manage them. A Linux machine on which the sensor finds no package information [only reports](linux.md#when-the-host-has-no-package-information).

### End it

Choose the release in the console, or remove the tag:

```bash
limacharlie tag remove --sid "$SID" --tag appctl-lockdown
```

At its next sync, the machine gets the policy it would have without the tag. If no other policy covers its programs, they are [no longer controlled](stopping.md). Programs that were stopped aren't started again.

### Start it from a D&R rule

This rule locks a machine down when it runs a file you know to be malicious. Put in your own hash:

```yaml
detect:
  event: NEW_PROCESS
  op: is
  path: event/HASH
  value: REPLACE_WITH_A_SHA256
respond:
  - action: add tag
    tag: appctl-lockdown
    ttl: 3600
```

- The rule only adds the tag. Save the `lockdown` policy first.
- Without `ttl`, somebody has to release the machine.
- Adding the tag again with a `ttl` starts the time again.

## Install mode

### Start it

From the console, choose install mode on the sensor's page, or for a selection in the sensor list, and a time of up to 168 hours. With the CLI, for four hours:

```bash
limacharlie tag add --sid "$SID" --tag appctl-install-mode --ttl 14400
```

!!! warning "Always set a time"
    Without `--ttl`, the machine stays open until somebody removes the tag.

The console adds a second tag, `appctl-install-mode-until-<time>`, to show when it ends. It isn't needed for anything else.

### Afterwards

When the tag is gone, the machine goes back to its normal policy at the next sync. What ran and wasn't allowed by a rule for `install-mode` was reported under that policy. List it, and allow what belongs there:

```bash
limacharlie endpoint-control observations list --policy install-mode
```

To allow one, [name the machine's normal policy](observations.md#allow-what-belongs-there) in the scope. By default the rule is for the policy the program was seen in, which is `install-mode`.

## Who can use them

Anyone who can change a sensor's tags can start and end both, or can write a D&R rule that does. The policies can only be changed with `app_control.set`. Give out `sensor.tag` and write access to D&R rules with that in mind, and look now and then at which sensors have the two tags:

```bash
limacharlie tag find --tag appctl-install-mode
```

## See also

- [Policies](policies.md)
- [When a policy stops](stopping.md)
- [Sensor tags](../../../../2-sensors-deployment/sensor-tags.md)
- [Add tag and remove tag in D&R rules](../../../../8-reference/response-actions.md#add-tag-remove-tag)
