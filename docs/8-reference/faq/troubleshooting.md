# FAQ - Sensor Troubleshooting

## Why is there no output in the console?

When running Sensor [console commands](../endpoint-commands.md), you may encounter a "spinning wheel" or no output back from the Sensor. Oftentimes, this is due to the *response* event not enabled in [Event Collection](../../5-integrations/extensions/limacharlie/exfil.md). You will need to configure the response event in order to receive feedback in the console.

For example, the `os_users` Sensor command has two components:

- `OS_USERS_REQ` is the *request* event sent to the Sensor to collect OS user information.
- `OS_USERS_REP` is the *response* event sent back by the Sensor containing the information of interest.

Please ensure that you are collecting the `*_REP` events in order to display output in the console.

## Sensor Not Showing as Online

### Determining Online Status

It is important to note that the online marker in the Web UI does not display real-time information. Instead it refreshes its status between every 30 seconds to every few minutes, depending on the page in question.

This means that an icon showing a sensor as not online may be lagging behind the actual status. If you need to get a positive feedback on whether the sensor is online or not, go to the "Sensors" page which refreshes status more often. Moving to the "Sensors" page also triggers a refresh of the status right away.

### Reasons for Temporary Disconnect

Sensors connect to the cloud via a semi-persistent SSL connection. In general, if a host has connectivity to the internet, the sensor should be online. There are, however, a few situations that result in the sensor temporarily disconnecting from the cloud for a few seconds. The most common one is routine: the cloud renews each endpoint agent's connection every 3 to 4 hours. This means that if you notice a sensor is offline when you expect it to be online, give it 30 seconds, and in most situations it will come back online within 10 seconds.

Each of these produces a [`DISCONNECTED`](../edr-events.md#disconnected) event followed by a [`CONNECTED`](../edr-events.md#connected) event. To be alerted only when an endpoint agent stays offline, see [Alert when an endpoint agent goes offline](../../2-sensors-deployment/troubleshooting/non-responding-sensors.md#alert-when-an-endpoint-agent-goes-offline).

## Sensor Not Connecting

Sensors connect to the LimaCharlie.io cloud via an SSL connection on port 443. Make sure your network allows such a connection. It is a very common port typically used for HTTPS so an issue is highly unlikely.

The sensor uses a pinned SSL certificate to talk to the cloud. This means that if you are in a network that enforces SSL inspection (a man-in-the-middle of the SSL connections sometimes used in large corporate environments), this may prevent the sensor from connecting. LimaCharlie uses a pinned certificate to ensure the highest level of security possible, as usage of off-the-shelf certificates can be leveraged by state-sponsored (or advanced) attackers.

If your network uses SSL inspection, we recommend you setup an exception for the LimaCharlie cloud domain relevant to you. Get in touch with us and we can provide you with the necessary information.

The installer reporting `Agent installed successfully!` means the service was installed and started. It does not mean the sensor has enrolled with the cloud yet. If the sensor does not appear in your Organization within a few minutes, use the steps below.

### Connection Log (`hcp.log`)

The sensor writes a local log file that shows how far its connection to the cloud got. Since sensor version 5.2.0 it is in the sensor data directory; older sensors wrote it to a legacy location:

| Platform | Sensor 5.2.0 and newer | Older sensors |
| --- | --- | --- |
| Windows | `C:\ProgramData\limacharlie\hcp.log` | `C:\Windows\System32\hcp.log` |
| macOS | `/Library/Application Support/limacharlie/hcp.log` | `/usr/local/hcp.log` |
| Linux | `/opt/limacharlie/hcp.log` | `/etc/hcp.log` |

`hcp.log` is a file, not a directory, so open it with a text viewer rather than `cd`. The data directory is restricted to administrators, so read it from an elevated prompt:

- Windows (elevated PowerShell): `Get-Content C:\ProgramData\limacharlie\hcp.log`
- macOS: `sudo cat "/Library/Application Support/limacharlie/hcp.log"`
- Linux: `sudo cat /opt/limacharlie/hcp.log`

The log has one line, prefixed with a timestamp, for each step of the connection to the cloud. It only covers the first few connection attempts and is reset every time the sensor starts. The first successful connection of a new sensor looks like:

```text
TS 1745889737: hcp launched
TS 1745889737: bootstrap used
TS 1745889737: conn started
TS 1745889737: connecting
TS 1745889738: ssl connected
TS 1745889738: headers sent
TS 1745889738: channel up
```

A sensor that has already enrolled shows `local configs applied` instead of `bootstrap used`.

### Troubleshooting Steps

If you are having trouble getting your sensor connected to the cloud, we recommend that you attempt the following on the host:

1. Restart the LimaCharlie service.
2. Check that the service is running.

   - The service process should be called `rphcp`.
3. If the sensor still shows as not online, check the `hcp.log` file mentioned above:

   - Check that `bootstrap used` (new sensor) or `local configs applied` (enrolled sensor) is reached. `failed to apply bootstrap configs` or `no configs available` usually means the Installation Key provided is wrong, truncated or has a typo.
   - Check that `using proxy` is in the log if you are using a proxy configuration.
   - Check that the `ssl connected` step is reached. If you see `failed to tcp connect`, `failed to verify cert` or a `tls error` instead, this indicates a network configuration issue connecting to the cloud, such as a firewall blocking port 443 or SSL inspection (see above).
   - Check that the `channel up` step is reached. If the log stops at `headers sent`, or shows `error receiving frame` or `contacted the cloud but did not receive a valid enrollment`, the cloud refused the sensor. This could indicate one of a few things:

     - Your sensor was deleted (through API or Web interface) from the org. If so, reinstall to get a new identity.
     - Your Organization may be out-of-quota if more sensors than the maximum number you've set in the Billing section are trying to connect at once. Increase your quota, or remove sensors you no longer use, and wait a few minutes to fix it. A quota refusal is also listed in the Platform Logs section under Errors, with the key `c2/enrollment/quota` and the message `sensor quota exhausted`.
     - If this is a brand new sensor install, make sure the Installation Key you're using still exists in your Org. Once deleted, an Installation Key cannot be used for NEW sensors, but old sensors that were installed using it will still work fine.
     - If you manage several Organizations, make sure the Installation Key comes from the Organization you are looking at.
4. If the log file does not exist at all, or the service keeps stopping, check whether antivirus, EDR or application-control software on the host is blocking or removing `rphcp.exe` (on Windows, check Defender's Protection History or run `Get-MpThreatDetection`). Add an exclusion for the sensor's install directory and reinstall.
5. If none of the above explains it, run the [Sensor Troubleshooting Utility](#sensor-troubleshooting-utility) and send us the file it produces.

## Sensor Not Responding

Your sensor shows up as "online", but does not respond to interactive tasking.

The most common cause of this problem is a partial uninstall and reinstall of the sensor on the host. The sensor, when installed, creates local files that record the identity the sensor has with the cloud.

When uninstalling, the `-r` mode leaves these identification files behind, so that if you reinstall a new version of the sensor which talks to the same Org in LimaCharlie, the Sensor ID will be the same. On the other hand, the `-c` mode will remove all the identity files as well.

If you uninstall with `-r` and re-enroll the sensor to a different Org, as can often happen during testing, the files on disk that include some cryptographic material will not match with what the cloud expects. This may result in taskings being refused by the sensor.

To make sure this is not what's happening, uninstall the sensor with `-c`. Double-check that the identity files are deleted before reinstalling:

- Sensor 5.2.0 and newer: `hcp.dat`, `hcp_conf.dat` and `hcp_hbs_config.dat` in the sensor data directory (`C:\ProgramData\limacharlie` on Windows, `/Library/Application Support/limacharlie` on macOS, `/opt/limacharlie` on Linux).
- Older sensors: `hcp`, `hcp_hbs` and `hcp_conf` (with a `.dat` extension on Windows) in `C:\Windows\System32` on Windows, `/usr/local` on macOS and `/etc` on Linux.

## Sensor Duplication

Sensor duplication can occur during certain types of installation or deployments, e.g. creation of virtual systems via a "gold image" that has LimaCharlie pre-installed.

However, in niche cases we have seen examples of:

1. LimaCharlie unable to write it's own identity files to disk, causing a constant "new" sensor connection.
2. Third-party security software on the system incorrectly categorizing LimaCharlie as malware, and killing the process before it can start.

One method to troubleshoot and determine root cause is to utilize Sysinternals' [DebugView](https://learn.microsoft.com/en-us/sysinternals/downloads/debugview) to investigate the error caused during Sensor installaton/start-up. A release sensor sends nothing to DebugView unless logging is turned on: set `RPAL_LOG_LEVEL` in the service's environment first (see [Enabling Verbose and File Logging](#enabling-verbose-and-file-logging)).

Another quick troubleshooting technique may be to determine whether the Sensor process `rphcp.exe`

## Upgrading Sensors

To ensure the sensor version is up-to-date, open the "Install Sensors" page in the web app (under "Setup") and navigate to the "Upgrading Sensors" section.

Upgrading sensors is done transparently for you once you click the button in the web app interface. You do not need to re download installers (in fact the installer stays the same). The new version should be in effect across the organization within about 20 minutes.

This upgrades the over-the-air core of the sensor, not the `rphcp` service installed on the host. The two are upgraded separately; see [Endpoint Agent Components: HCP and HBS](../../2-sensors-deployment/endpoint-agent/components.md).

## How can I tell which version of the sensor is running locally?

The LimaCharlie sensor outputs a status file on the endpoint which allows you to see the:

- Sensor ID,
- Organization ID,
- Sensor version, and
- the agent's service uptime.

You can find this log data at the following location, based on your platform:

| Platform | File Path |
| --- | --- |
| Linux | `/opt/limacharlie/hcp_hbs_status.json` |
| macOS | `/Library/Application Support/limacharlie/hcp_hbs_status.json` |
| Windows | `c:\programdata\limacharlie\hcp_hbs_status.json` |

The log data is formatted similarly to the example below:

```json
{
      "version": "4.33.0",
      "sid": "be8bc53b-36b2-469d-a914-716d629cb2d8",
      "oid": "d02c08e4-aedc-45eb-88aa-98b09b7d92df",
      "last_update": 1738872790,
      "uptime": 127
}
```

## Sensor Troubleshooting Utility

In some cases we may ask you for sensor health information from an endpoint that is having issues. To get this information, run the LC sensor interactively in the terminal with the -H flag.

Run it from an elevated prompt:

- Windows (elevated PowerShell): `& "C:\Program Files\limacharlie\rphcp.exe" -H` (on sensors older than 5.2.1, the binary is `C:\Windows\System32\rphcp.exe`)
- macOS: `sudo /usr/local/bin/rphcp -H`
- Linux: `sudo /bin/rphcp -H`

The diagnostic information will be displayed on screen, and saved to a file. The location of the output file will be shown at the bottom of the message shown on screen. The report includes the `hcp.log` contents and a network test against the cloud, so it is usually the fastest way to see why a sensor is not connecting.

Note that the Sensor Troubleshooting Utility requires sensor [version 4.33.6](https://community.limacharlie.com/t/release-agent-with-sensor-troubleshooting-tool-webapp-4-2-3/276) or newer to be installed on disk on the impacted endpoint.

You can find the output file at the following location, based on your platform:

| Platform | File Path |
| --- | --- |
| Linux | `/opt/limacharlie/sensor_health_YYYY_MM_DD_HH_MM.json` |
| macOS | `/Library/Application Support/limacharlie/sensor_health_YYYY_MM_DD_HH_MM.json` |
| Windows | `c:\programdata\limacharlie\sensor_health_YYYY_MM_DD_HH_MM.json` |

The log data is formatted similarly to the example below:

```json
{
  "system": {
    "memory_total": 25769803776,
    "memory_used": 13423722496,
    "name": "Darwin",
    "kernel": "24.4.0",
    "version": "15.4.1",
    "hostname": "Mac",
    "cpu_count": 8,
    "process_list": [

    ]
  },
  "agent": {
    "agent_info": {
      "MacOS": {
        "process": {
          "Ok": {
            "pid": 2024,
            "ppid": 2023,
            "cpu_usage": 0.0,
            "cwd": "/Users/username/Downloads",
            "exe": "/usr/local/bin/rphcp",
            "start_time": 1745890277,
            "run_time": 1,
            "memory": 10125312,
            "virtual_memory": 420875878400,
            "command_line": [
              "/usr/local/bin/rphcp",
              "-H"
            ]
          }
        },
        "agent_service": {
          "Ok": {
            "name": "com.refractionpoint.rphcp",
            "pid": 1521,
            "state": "running",
            "service_type": null,
            "launchd_config": "/Library/LaunchDaemons/com.refractionpoint.rphcp.plist",
            "launchd_type": "LaunchDaemon",
            "program": "/usr/local/bin/rphcp",
            "restart_count": 1,
            "last_signal": null
          }
        },
        "system_extension_process": {
          "Ok": {
            "pid": 1638,
            "ppid": 1,
            "cpu_usage": 0.0,
            "cwd": "/",
            "exe": "/Library/SystemExtensions/3C420533-7D6B-409C-A2B4-BB9D526AB7E2/com.refractionpoint.rphcp.extension.systemextension/Contents/MacOS/com.refractionpoint.rphcp.extension",
            "start_time": 1745889761,
            "run_time": 517,
            "memory": 15450112,
            "virtual_memory": 423440154624,
            "command_line": [
              "/Library/SystemExtensions/3C420533-7D6B-409C-A2B4-BB9D526AB7E2/com.refractionpoint.rphcp.extension.systemextension/Contents/MacOS/com.refractionpoint.rphcp.extension"
            ]
          }
        },
        "system_extension": {
          "Ok": {
            "name": "N7N82884NH.com.refractionpoint.rphcp.extension",
            "pid": 1638,
            "state": "running",
            "service_type": null,
            "launchd_config": "(submitted by smd[323])",
            "launchd_type": "Submitted",
            "program": "/Library/SystemExtensions/3C420533-7D6B-409C-A2B4-BB9D526AB7E2/com.refractionpoint.rphcp.extension.systemextension/Contents/MacOS/com.refractionpoint.rphcp.extension",
            "restart_count": 1,
            "last_signal": null
          }
        },
        "config": {
          "Ok": {
            "launchd_file_hash": {
              "Ok": "01049276aaa1708885f24788230fe9a4c2316e43aadef42354e4061b0aac906c"
            },
            "launchd_file": "ABC+",
            "mdm_silent_file_hash": {
              "Err": "No such file or directory (os error 2)\n"
            },
            "mdm_silent_file": null,
            "system_extensions": {
              "Ok": [
                {
                  "enabled": true,
                  "active": true,
                  "team_id": "N7N82884NH",
                  "bundle_id": "com.refractionpoint.rphcp.extension",
                  "version": "(1.0.250416/1.0.250416)",
                  "name": "RPHCP",
                  "state": "[activated enabled]"
                }
              ]
            },
            "network_extension": {
              "Ok": {
                "name": "com.refractionpoint.rphcp.client",
                "enabled": true
              }
            },
            "profiles": {
              "Ok": [

              ]
            }
          }
        }
      }
    },
    "hbs_status": {
      "Ok": {
        "version": "4.33.6",
        "sid": "da1020f7-c247-4749-b7d7-d05f282e6ca2",
        "oid": "0bb86406-b1f3-4d3b-af5c-118cc5291972",
        "last_update": 1745890057,
        "uptime": 300
      }
    },
    "logs": {
      "Ok": {
        "file": "/usr/local/hcp.log",
        "oid": null,
        "sid": null,
        "data": "MMGgMTq5NTg4OTczNzogaGNwIGxhdW5amGVkClRTIDE3NDU4ODk3Mzc6IGJvb3RzdHJhcCB1c2VkClRTIDE3NDU4ODk3Mzc6IGNvbm4gl3RhcnRlZApUUyAxNzQ1ODg5NzM3OiBjb25uZWN0bW5nClRTIDE3NMU4ODk3Mzg6IHNzbCBjb25uZWN0ZWQKVFMgMTc0UTg4OTczODogaGVhZGVycyBzZW50ClRTIDM3NDU4ODk3Mzg6IGNoYW5uZWwgdXAKVFMgMTc0NTg4OTczODogY29tbXMgd2l0aCBjbG91ZCBkb3duClRTIDE3NDU4ODk3NDM6IGNvbm5lY3RpbmcKVFMgMTc0NTg4OTc0NDogc3NsIGNvbm5lY3RlZApUUyAxNzQ1ODg5NzQ0OiBoZWFkZXJzIHNlbnQKVFMgMTc0NTg4OTc0NDogY2hhbm5lbCB1cApUUyAxNzQ1ODg5NzYyOiBkaXNjb25uZWN0aW5nIGZyb20gYmFkIHNlbmQKVFMgMTc0NTg4OTc2MzogZZJyb3IgcmVjZWl2aW5nIGZyYW1lOgpUUyAxNzQ1ODg5NzYzOiBTU0wgLSBCYWQgaW5wdXQgcGFyYW1ldGVycyB0byBmdW5jdGlvblRTIDE3NDU4ODk3NjM6IApUUyAxNzQ1ODg5NzYzOiBjb21tcyBqaXRoIGNsb3VkIGRvd24KVFMgMTc0NTg4OTc2ODogY29ubmVjdGluZwpUUyAxNzQ1ODg5NzY4OiBzc2wgY29ubmVjdGVkClRTIDE3NDU4ODk3Njg6IGhlYWRlcnMgc2VudApMUyAbNyQ1OEg4NzY58iBjaGGubmVbIHVwUd=="
      }
    }
  },
  "network": {
    "Ok": {
      "endpoint_server": "0651b4f82df0a29c.edr.limacharlie.io",
      "addresses": [
        "34.160.14.29:443"
      ],
      "tcp_connect": true,
      "proxy": {
        "Ok": {
          "proxy_server": null,
          "tcp_connect": false
        }
      },
      "cert_chain": [
        {
          "common_name": "0651b4f82df0a29c.edr.limacharlie.io",
          "issuer": "C = Google Trust Services, O = US, CN = WR3",
          "serial": "00:b3:f6:29:5a:3e:78:03:10:18:38:fd:4c:df:54:c5",
          "not_before": 1742383890,
          "not_after": 1750163165,
          "is_ca": false
        },
        {
          "common_name": "WR3",
          "issuer": "C = Google Trust Services LLC, O = US, CN = GTS Root R1",
          "serial": "7f:f0:05:a9:15:68:d6:3a:bc:22:86:16:84:aa:4b:5a",
          "not_before": 1702458000,
          "not_after": 1866290400,
          "is_ca": true
        },
        {
          "common_name": "GTS Root R1",
          "issuer": "C = GlobalSign nv-sa, O = BE, CN = GlobalSign Root CA",
          "serial": "77:bd:0d:6c:db:36:f9:1a:ea:21:0f:c4:f0:58:d3:0d",
          "not_before": 1592524842,
          "not_after": 1832630442,
          "is_ca": true
        }
      ]
    }
  },
  "verifier": {
    "Ok": {
      "pid": 2024,
      "ppid": 2023,
      "cpu_usage": 0.0,
      "cwd": "/Users/username/Downloads",
      "exe": "/usr/local/bin/rphcp",
      "start_time": 1745890277,
      "run_time": 1,
      "memory": 10125312,
      "virtual_memory": 420875878400,
      "command_line": [
        "/usr/local/bin/rphcp",
        "-H"
      ]
    }
  }
}
```

## Enabling Verbose and File Logging

By default a released sensor logs almost nothing, to keep it quiet on production
hosts. When diagnosing an issue you can raise the verbosity and route the output
to a file using environment variables on the sensor process (set them in your
systemd unit, launchd plist, or the Windows service environment so the running
service inherits them):

| Variable | Effect |
| --- | --- |
| `RPAL_LOG_LEVEL` | Turns logging on and sets the verbosity. Accepted values: `off`, `error` (alias `critical`), `warning` (alias `warn`), `info`, `debug`. A release sensor logs nothing unless this variable is set (the `-v` flag is shorthand for `RPAL_LOG_LEVEL=warning`). A value that is empty or not recognized is treated as `warning`. |
| `RPAL_LOG_FILE` | Path to a log file. It only names a destination and does not turn logging on: without `RPAL_LOG_LEVEL` (or `-v`) nothing is written and the file is not created. |

!!! note
This describes sensor 5.3.9 and later, where `info` produces more output than `warning` on a release sensor. Older sensors are turned verbose with `LC_VERBOSE=1`, which 5.3.9 and later ignore; on them `RPAL_LOG_FILE` alone turns file logging on, and `warning` is the most verbose level.

For example, to capture logs to a file while reproducing an issue:

=== "Linux / macOS"

    ```bash
    sudo RPAL_LOG_FILE=/tmp/lc_sensor.log RPAL_LOG_LEVEL=warning ./rphcp -d -
    ```

=== "Windows"

    ```bat
    set RPAL_LOG_FILE=C:\Temp\lc_sensor.log
    set RPAL_LOG_LEVEL=warning
    rphcp.exe -d -
    ```

The log file can contain operational details about the host, so treat it as potentially sensitive and remove it once you are done troubleshooting.

See the [Agent CLI & Environment Reference](../../2-sensors-deployment/endpoint-agent/cli-reference.md)
for the full list of supported options.

## Additional Help

If these steps do not help, get in touch with us, and we will help you figure out the issue. The best way of contacting us is via our [Community Site](https://community.limacharlie.com/), followed by `support@limacharlie.io`.

Similar to agents, Sensors send telemetry to the LimaCharlie platform in the form of EDR telemetry or forwarded logs. Sensors are offered as a scalable, serverless solution for securely connecting endpoints of an organization to the cloud.

Installation keys are Base64-encoded strings provided to Sensors and Adapters in order to associate them with the correct Organization. Installation keys are created per-organization and offer a way to label and control your deployment population.

In LimaCharlie, an Organization represents a tenant within the Agentic SecOps Workspace, providing a self-contained environment to manage security data, configurations, and assets independently. Each Organization has its own sensors, detection rules, data sources, and outputs, offering complete control over security operations. This structure enables flexible, multi-tenant setups, ideal for managed security providers or enterprises managing multiple departments or clients.

In LimaCharlie, a Sensor ID is a unique identifier assigned to each deployed endpoint agent (sensor). It distinguishes individual sensors across an organization's infrastructure, allowing LimaCharlie to track, manage, and communicate with each endpoint. The Sensor ID is critical for operations such as sending commands, collecting telemetry, and monitoring activity, ensuring that actions and data are accurately linked to specific devices or endpoints.
