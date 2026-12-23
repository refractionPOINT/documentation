# Emergency Stop

This page is for the day you need every sensor out of the way at once, for example because you suspect a bad sensor version, stolen LimaCharlie credentials, or a compromise of the platform itself. Read it and try the steps on a test organization before you need them.

There are two ways to do it. Which one to use depends on whether you still trust and can reach the LimaCharlie cloud.

| | Put the sensors to sleep | Block the network |
| --- | --- | --- |
| Use it when | LimaCharlie works and you control your organization | You cannot reach LimaCharlie, or do not trust it |
| Who does it | Someone with the `org.get`, `module.update`, `sensor.list` and `sensor.tag` permissions | Your network or firewall team |
| What stops | Telemetry, detection, response and the kernel component | All commands from, and all data to, LimaCharlie |
| What keeps running | The small [on-disk agent](components.md), connected to the cloud | The whole sensor, cut off, until it restarts |
| How fast | About 10 to 20 minutes for online endpoints. Offline ones when they reconnect | As soon as the block is in place |

!!! warning "Both turn protection off"
    While the sensors are stopped or cut off, LimaCharlie does not detect or respond to anything on those endpoints.

## Put the sensors to sleep

The cloud loads the main part of the sensor into the on-disk agent. In sleep, the cloud unloads that part, and the kernel component with it. The endpoints need no reboot, and the sensors stay installed.

### One organization

```bash
limacharlie --oid <OID> org info
limacharlie --oid <OID> sensor set-version --sleep
```

Write down the `sensor_version` that the first command shows. Sleep replaces it, and you need it to wake the sensors.

Some endpoints do not follow the organization, and need one more step:

- An endpoint with a [version tag](versioning-upgrades.md#managing-versioning-for-sensors) (`lc:stable`, `lc:latest`, `lc:experimental` or `lc:version:...`) keeps running. Add the `lc:sleeper` tag to it.
- An endpoint with the [`lc:limit-update`](../sensor-tags.md#lclimit-update) tag keeps running until the sensor restarts. Remove that tag.

To wake the sensors, set the version you wrote down, without the `lc_sensor_` prefix, and undo the tag changes:

```bash
limacharlie --oid <OID> sensor set-version --version 5.3.24
```

The sensors count toward the organization's quota again, as before the stop. If you lowered the quota in the meantime, raise it first.

### Many organizations

The [emergency stop script](https://github.com/refractionPOINT/python-limacharlie/blob/master/doc/emergency-stop.md) does all of the above for a list of organizations, an organization group, or every organization you can access. It records the versions and tags in a file, and restores them from that file.

```bash
# Shows what it would do, and changes nothing
python scripts/org_emergency_stop.py stop --all-orgs

# Stops the sensors, after you type a confirmation
python scripts/org_emergency_stop.py stop --all-orgs --execute

# Brings them back
python scripts/org_emergency_stop.py resume --state <FILE> --execute
```

The first command is also a good drill: it finds missing permissions before they matter.

### What sleep does not do

- It does not stop adapters, browser sensors or extensions.
- It does not keep an endpoint isolated. The components that unload also enforce [network isolation](../../8-reference/endpoint-commands.md#segregate_network), so an isolated endpoint can get its network access back.
- It does not uninstall the sensor, and a sleeping sensor cannot run the `uninstall` command. To [remove the sensors](uninstallation.md) from the cloud, do it before you put them to sleep.
- It does not hold endpoints that change later. An endpoint that enrolls with a version tag, or gets one from a D&R rule, runs again.
- It does not stop somebody with access to your organization from waking the sensors. If you suspect stolen credentials, revoke them too.

## Block the network

This works without LimaCharlie, and nobody can undo it from the LimaCharlie side.

1. Find the hostnames and IP addresses of your region in [What Hostnames and IPs does LimaCharlie use for each region?](../../8-reference/faq/sensor-installation.md#what-hostnames-and-ips-does-limacharlie-use-for-each-region) Organizations in different regions use different addresses.
2. Block outbound TCP port 443 to **both the primary and the standby IP address** of each hostname. The `.lc.` and `.edr.` hostnames serve the Windows, macOS and Linux sensors, `.wss.` serves browser sensors and adapters, and `.ingest.` receives logs and files.
3. Drop the connections that are already open. The sensor keeps one connection to the cloud, and many firewalls apply a new rule only to new connections.
4. For laptops and other endpoints outside your network, set the same block in the host firewall through your device management tool.

Do not rely on a DNS block alone. It does not close open connections, and the sensor can use an address it already knows.

Keep the rule ready in your firewall, disabled, so that an emergency only takes turning it on.

A blocked sensor does not stop: it keeps its components in memory and tries to reconnect. To unload them, restart the sensor's service or the endpoint while the block is in place. The on-disk agent then runs alone, because it gets the other components from the cloud each time it starts.

When you remove the block, the sensors reconnect and go back to normal. If you want them to sleep instead, put their organizations to sleep before you remove it.

## Remove the sensor from an endpoint

With or without the cloud, an administrator can uninstall the sensor on the endpoint itself: see [Endpoint Agent Uninstallation](uninstallation.md). A [sealed](tamper-resistance.md) sensor refuses a local uninstall. For a sealed endpoint that is cut off from LimaCharlie, you need an [unseal code](tamper-resistance.md#unsealing-a-host-that-cannot-reach-limacharlie), which you can only get while the LimaCharlie API works. A code covers one sensor and lasts 7 days at most.
