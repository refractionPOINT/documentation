# Supported Platforms and Architectures

LimaCharlie runs one endpoint agent across Windows, macOS, Linux, ChromeOS and containers, on x86_64 and ARM64, including Windows on Arm and Apple Silicon. Every platform reports to the same organization and uses the same detection and response rules and the same search.

This page is the single reference for which operating systems, versions and CPU architectures are supported. Each row links to the installation guide for that platform.

## Endpoint agent support matrix

| Platform | Supported versions | x86_64 | ARM64 | x86 (32-bit) | Installation guide |
|---|---|---|---|---|---|
| Windows (desktop) | Windows 7 SP1, 8, 8.1, 10, 11 | Yes | Yes, on Windows 10 and 11 (native build, sensor 4.33.26 and later) | Yes | [Windows](endpoint-agent/windows/installation.md) |
| Windows Server | 2008 R2 SP1, 2012, 2012 R2, 2016, 2019, 2022, 2025 | Yes | Not listed | Yes | [Windows](endpoint-agent/windows/installation.md) |
| macOS | One guide per release range: macOS 15 Sequoia and newer, macOS 10.15 Catalina to 14 Sonoma, and macOS 10.14 Mojave | Yes (Intel) | Yes (Apple Silicon) | No | [macOS 15 and newer](endpoint-agent/macos/sequoia.md), [macOS 10.15 to 14](endpoint-agent/macos/installation.md), [macOS 10.14](endpoint-agent/macos/installation-older.md) |
| Linux (glibc) | Any distribution with glibc 2.12 or later: RHEL, CentOS and Oracle Linux 6 and newer, Debian 7 and newer, Ubuntu 12.04 LTS and newer | Yes | Yes | Yes | [Linux](endpoint-agent/linux/installation.md) |
| Linux (Alpine, musl) | Alpine, and hosts below the glibc baseline. The build is statically linked. | Yes (`alpine64` build) | Not listed | No | [Linux](endpoint-agent/linux/installation.md) |
| ChromeOS and Chrome | Chrome browser and ChromeOS devices, through the LimaCharlie Sensor extension | Yes | Yes | Not applicable | [Chrome](endpoint-agent/chrome/installation.md) |
| Microsoft Edge | Edge browser, through the LimaCharlie Sensor add-on | Yes | Yes | Not applicable | [Edge](endpoint-agent/edge/installation.md) |
| Docker | Linux hosts running Docker | Yes | Not listed | No | [Docker](endpoint-agent/docker/installation.md) |
| Kubernetes | DaemonSet on Linux nodes. Validated on GKE Standard; a separate guide covers Amazon EKS with Bottlerocket. GKE Autopilot is not supported. | Yes | The published manifests target x64 nodes | No | [Container clusters](endpoint-agent/containers/clusters.md), [EKS Bottlerocket](endpoint-agent/containers/eks-bottlerocket.md) |

Notes on the matrix:

- **Windows 7 and Windows Server 2008 R2** need Microsoft's SHA-2 code signing updates, and some sensor versions do not load the kernel driver on them. See the [Windows installation guide](endpoint-agent/windows/installation.md#supported-windows-versions) before deploying. Windows Vista and Windows Server 2008 (not R2) are not supported.
- **macOS** sensors, in current releases (5.4.4 and later), are built for macOS 10.14 Mojave and newer on Intel, and for macOS 11 Big Sur and newer on Apple Silicon. The application and system extension that the agent uses on macOS 10.15 and newer are built for macOS 12 Monterey and newer, so on macOS 10.15 Catalina and macOS 11 Big Sur, confirm on a test machine that the system extension activates before deploying.
- **Linux** is tested regularly against current Debian, Ubuntu, CentOS, RHEL, Rocky, Alma, Amazon Linux and Alpine releases on x86_64 and ARM64. It usually runs unmodified on other distributions.
- **Chrome and Edge** sensors are browser extensions, so they run wherever the browser runs.

## Package formats

| Platform | Formats |
|---|---|
| Windows | EXE and MSI, for x64, x86 and ARM64 |
| macOS | Installer for Intel and for Apple Silicon, and a `.pkg` |
| Linux | Standalone binary, `.deb` and `.rpm`, for x86_64 and ARM64. A 32-bit standalone binary and `.deb`. An `alpine64` binary for musl. |
| Containers | Docker image built from the Linux sensor, and a Kubernetes DaemonSet manifest |
| Browsers | Chrome Web Store extension and Edge Add-on |

## ARM64 support

- **Windows on Arm:** a native ARM64 build ships as both EXE and MSI, for Windows 10 and 11, from sensor version 4.33.26. Use the ARM64 installer on these devices; from sensor 5.4.4 the x64 MSI refuses to install on Windows on Arm.
- **Apple Silicon:** macOS has a native Apple Silicon installer alongside the Intel one.
- **Linux ARM64:** the standalone binary, `.deb` and `.rpm` packages are all published for ARM64.
- **ARM64 Kubernetes nodes:** the published DaemonSet manifests target x64 nodes. If an Amazon EKS cluster has Graviton (ARM64) node groups, contact LimaCharlie support before rolling the sensor out to them.

## Linux telemetry by kernel version

The Linux agent is one binary. At startup it picks the most capable collection mode the host kernel supports, so older systems are still covered with reduced telemetry.

| Kernel | Collection mode | What you get |
|---|---|---|
| Any kernel that exposes BTF (`/sys/kernel/btf/vmlinux`); 5.7 and later recommended | eBPF | Full in-kernel telemetry: process execution with command lines, file I/O, TCP and UDP connections, and DNS queries |
| 2.6.15 and later | netlink process connector | Live process create and exit events. Command lines and paths are read from `/proc` after the event, so very short-lived processes can be missed. |
| Any | User mode only | Process inventory, host metadata, live response, file integrity monitoring, USB monitoring and YARA scans. No real-time kernel events. |

The agent does not need eBPF tooling, kernel headers or `bpftool` on the host. The eBPF programs are compiled into the binary. See [Kernel Feature Tiers](endpoint-agent/linux/installation.md#kernel-feature-tiers) for the details of each mode.

In containers, kernel-level telemetry needs a glibc-based image, x64 or ARM64. An Alpine-based image runs the sensor in user mode.

## Beyond the endpoint agent

The endpoint agent is one of several ways to bring a system into LimaCharlie. Systems that cannot run the agent are still covered.

### Cloud and SaaS sources

[Adapters](adapters/index.md) bring in telemetry from cloud and SaaS sources. Many of them connect cloud-to-cloud, with nothing to install. Sources include AWS CloudTrail and GuardDuty, Azure Event Hub, Google Cloud Pub/Sub, Microsoft 365, Microsoft Entra ID, Google Workspace, Okta, Duo, 1Password, Slack audit logs, and other EDR products such as Microsoft Defender, CrowdStrike, SentinelOne, Sophos and Carbon Black. Each adapter's page says how it is deployed.

### The LimaCharlie Adapter

The LimaCharlie Adapter is an open source binary (Apache 2.0, [refractionPOINT/usp-adapters](https://github.com/refractionPOINT/usp-adapters)) that collects from a local or remote source and forwards it to LimaCharlie. It reads syslog, files, standard input, JSON, Windows Event Logs, EVTX files, IIS logs, macOS Unified Logging and Kubernetes pod logs, among others. That makes it the way to cover network devices, appliances and operating systems that have no endpoint agent.

| Adapter platform | Architectures |
|---|---|
| Linux | x86_64, ARM, ARM64 |
| Windows | x64 (Windows 10 and Windows Server 2016 and later). A legacy x64 build covers Windows 7 SP1 and Windows Server 2008 R2 on a best-effort basis. |
| macOS | Intel and Apple Silicon |
| FreeBSD, OpenBSD, NetBSD | 64-bit |
| Solaris | 64-bit |
| AIX | ppc64 |
| Docker | `refractionpoint/lc-adapter` image |

See [Adapter Deployment](adapters/deployment.md) for downloads and configuration.

## Frequently asked questions

**Does LimaCharlie support Windows on Arm laptops?**
Yes. A native ARM64 sensor is available for Windows 10 and 11 as an EXE and an MSI, from sensor version 4.33.26.

**Does LimaCharlie support Apple Silicon Macs?**
Yes. macOS has a native Apple Silicon installer and an Intel installer.

**Can one deployment cover Windows, macOS, Linux and ARM devices?**
Yes. All platforms enroll into the same organization and share the same detection and response rules and the same search.

**Does LimaCharlie still support Windows 7 and Windows Server 2008 R2?**
Yes, at Service Pack 1, with Microsoft's SHA-2 code signing updates installed and a sensor version whose kernel driver loads on them. The Windows installation guide lists the versions.

**What about systems with no agent, such as firewalls, BSD or AIX hosts?**
Use the LimaCharlie Adapter to forward their logs, or a cloud adapter for cloud and SaaS sources.
