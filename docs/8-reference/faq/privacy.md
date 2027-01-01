# FAQ - Privacy

LimaCharlie is a highly configurable security infrastructure-as-a-service platform. It allows users to control which data they ingest into the platform from various locations, including endpoints and cloud services.

## Collection of personally identifiable information (PII)

The LimaCharlie platform focuses on the collection of machine telemetry. This type of telemetry does not generally contain personally identifiable information. The LimaCharlie Sensor does not typically monitor PII-heavy areas such as the contents of email messages or documents. Consequently, manually stripping PII generally is not necessary. Users may choose to ingest their own sources of information. In those cases where LimaCharlie does not have knowledge of the nature of the ingested data, configuration mechanisms are available to users to specify fields they wish to drop or transform in order to better preserve privacy.

We urge users to take a thoughtful approach to the types of data they collect, as they play a crucial role in preserving the privacy of their users. This sense of responsibility is key to maintaining a secure environment.

## Types of data LimaCharlie collects

The LimaCharlie Sensor gathers telemetry from endpoints. The type of data collected is user-configurable and controlled behind role-based access controls. This telemetry contains basic details about endpoints, such as IP address, platform name, OS & package version numbers, IP addresses, etc.

Core sensor telemetry is collected and presented in JSON format.

*Example telemetry:*

```json
{
  "event": {
    "COMMAND_LINE": "C:\\WINDOWS\\system32\\svchost.exe -k NetworkService -p",
    "CREATION_TIME": 1726927583937,
    "FILE_IS_SIGNED": 1,
    "FILE_PATH": "C:\\WINDOWS\\system32\\svchost.exe",
    "HASH": "0ad27dc6b692903c4e129b1ad75ee8188da4b9ce34c309fed34a25fe86fb176d",
    "NETWORK_ACTIVITY": [
      {
        "DESTINATION": {
          "IP_ADDRESS": "ff02::fb",
          "PORT": 5353
        },
        "IS_OUTGOING": 1,
        "PROTOCOL": "udp6",
        "SOURCE": {
          "IP_ADDRESS": "fe80::77d6:f691:a738:9c7d",
          "PORT": 5353
        },
        "TIMESTAMP": 1727414615732
      },
      {
        "DESTINATION": {
          "IP_ADDRESS": "192.168.3.1",
          "PORT": 53
        },
        "IS_OUTGOING": 1,
        "PROTOCOL": "udp4",
        "SOURCE": {
          "IP_ADDRESS": "192.168.3.40",
          "PORT": 62283
        },
        "TIMESTAMP": 1727414631067
      }
    ],
    "PARENT_PROCESS_ID": 888,
    "PROCESS_ID": 2384,
    "USER_NAME": "NT AUTHORITY\\NETWORK SERVICE"
  },
  "routing": {
    "arch": 2,
    "did": "",
    "event_id": "68ff82ba-c580-4a19-990e-4455effb7255",
    "event_time": 1727414635585,
    "event_type": "NETWORK_CONNECTIONS",
    "ext_ip": "172.16.162.191",
    "hostname": "workstation",
    "iid": "c4cd7ab1-630d-40b4-b46c-2b817183117d",
    "int_ip": "192.168.3.40",
    "moduleid": 2,
    "oid": "e946c975-2f02-4044-be5f-945b9c43d061",
    "parent": "55f56dc5e19c460042d8179f66eed2f2",
    "plat": 268435456,
    "sid": "a8f8ca97-8614-438d-qb26-19100e8c90e3",
    "tags": [
      "workstations"
    ],
    "this": "4fef24a89ce77af24365721066f6416b"
  },
  "ts": "2024-09-27 05:23:55"
}
```

By default, the following types of telemetry are collected on Windows-based systems:

- **Processes and programs:** processes that start, stop or were already running (`NEW_PROCESS`, `TERMINATE_PROCESS`, `EXISTING_PROCESS`), with their command line and user, and the hash and signature of the programs that run (`CODE_IDENTITY`).
- **Signs of tampering with a process:** `THREAD_INJECTION`, `SENSITIVE_PROCESS_ACCESS`, `HIDDEN_MODULE_DETECTED`, `MODULE_MEM_DISK_MISMATCH` and `EXEC_OOB`.
- **Network:** DNS requests (`DNS_REQUEST`) and a summary of the connections each process makes (`NETWORK_CONNECTIONS`). The content of the traffic is not collected.
- **Files and volumes:** the path and hash of new documents, scripts and programs (`NEW_DOCUMENT`), programs that open certain file types such as documents and archives (`FILE_TYPE_ACCESSED`), changes to the files you choose to monitor (`FIM_HIT`), and volumes that are mounted or unmounted (`VOLUME_MOUNT`, `VOLUME_UNMOUNT`).
- **Users:** the user accounts seen on the host (`USER_OBSERVED`).
- **System changes:** changes to services, drivers and programs that start automatically (`SERVICE_CHANGE`, `DRIVER_CHANGE`, `AUTORUN_CHANGE`).
- **Windows Event Logs:** the logs you choose to collect (`WEL`).
- **Detections and blocks made on the host:** YARA matches (`YARA_DETECTION`), and the programs and connections that Endpoint Control and mitigations blocked, reported or would have blocked, when you use those features.
- **State of the sensor:** its connections to LimaCharlie (`CONNECTED`) and its answers to the commands it receives (`RECEIPT`).
- **Replies to commands:** the events with a name that ends in `_REP`, such as `OS_PROCESSES_REP` or `FILE_GET_REP`. The sensor sends one only when a user, a rule or an extension asks for that information.

The defaults on macOS and Linux are similar. macOS also collects local and SSH logins and logouts, and the entries of the macOS Unified Log you choose to collect.

Users can opt in / out of collection of event types on a per-platform basis with the [Exfil extension](../../5-integrations/extensions/limacharlie/exfil.md), where the exact list for each platform is shown. The default list varies based on OS platform and may change over time. For a full list of events, along with descriptions and samples, please see [EDR Events](../edr-events.md).

## Examples of LimaCharlie Sensor Data

1. Sensor Overview
   ![sensor 01](../../assets/images/sensor-01.png)
2. Artifacts
   ![sensor 03](../../assets/images/sensor-03.png)
3. Autoruns
   ![sensor 04](../../assets/images/sensor-04.png)
4. Console
   ![sensor 05](../../assets/images/sensor-05.png)
5. Detections
   ![sensor 06a](../../assets/images/sensor-06a.png)
6. Drivers
   ![sensor 07](../../assets/images/sensor-07.png)
7. File System
   ![sensor 08](../../assets/images/sensor-08.png)
8. File Integrity Monitoring
   ![sensor 09](../../assets/images/sensor-09(1).png)
9. Network Connections
   ![sensor 10](../../assets/images/sensor-10.png)
10. Packages
    ![sensor 11](../../assets/images/sensor-11.png)
11. Processes
    ![sensor 12](../../assets/images/sensor-12.png)
12. Services
    ![sensor 13](../../assets/images/sensor-13.png)
13. Timeline with Event Details
    ![sensor 14](../../assets/images/sensor-14.png)
14. Users
    ![sensor 15](../../assets/images/sensor-15.png)
