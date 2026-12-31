# Service Upgrades

The LimaCharlie endpoint agent consists of two components that are versioned independently:

- **On-disk agent** — the service binary installed on the host. It handles core identity, cryptography, and transport. This component rarely changes and is what gets replaced during a service upgrade.
- **Over-the-air core** — the main functional component that delivers detection and response capabilities. It is downloaded from the LimaCharlie cloud and updated frequently. See [Versioning & Upgrades](versioning-upgrades.md) for managing over-the-air updates.

The on-disk agent is also called HCP (the `rphcp` service) and the over-the-air core is also called HBS. See [Endpoint Agent Components: HCP and HBS](components.md) for how the two relate.

The procedures on this page upgrade the **on-disk agent** only. This is useful when a new service binary is needed for bug fixes, platform compatibility, or to gain support for new on-disk features. Over-the-air core updates happen separately through the LimaCharlie cloud and do not require a service upgrade.

The upgrade process stops the running service, replaces the binary with the new version, and restarts the service. If the service cannot be started on the new version, an automatic rollback to the previous version occurs. The rollback is best effort. It acts on a start that is reported as failed when the upgrade restarts the service, not on a new version that starts and then stops later. On Linux and macOS it also cannot run when restarting the service ends the process that performs the upgrade, which can happen when the upgrade was started by the running sensor.

!!! note "Prerequisites"
    - The command must be run with **root** (Linux/macOS) or **Administrator** (Windows) privileges.
    - No installation key is required for upgrades.

## Upgrade to Latest Version

=== "Linux / macOS"

    ```bash
    curl -L --proto '=https' --tlsv1.2 -sSf https://downloads.limacharlie.io/sensor/posix/install | sudo sh -s -- --upgrade
    ```

=== "Windows (PowerShell)"

    The first command sets TLS 1.2 because older versions of Windows PowerShell may default to an older TLS version.

    ```powershell
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; irm https://downloads.limacharlie.io/sensor/windows/install.ps1 | iex; Upgrade-LCSensor
    ```

## Upgrade or Downgrade to a Specific Version

The `--version` flag can be used to move to any available sensor version, whether newer or older than the currently installed version. This is useful for rolling back to a known-good version or pinning to a specific release.

!!! note
    The `--version` flag requires sensor version **4.33.28 or later**. It is not available on Alpine and other musl-based Linux distributions, where the installer always gets the latest version.

=== "Linux / macOS"

    ```bash
    curl -L --proto '=https' --tlsv1.2 -sSf https://downloads.limacharlie.io/sensor/posix/install | sudo sh -s -- --upgrade --version 4.33.28
    ```

=== "Windows (PowerShell)"

    ```powershell
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; irm https://downloads.limacharlie.io/sensor/windows/install.ps1 | iex; Upgrade-LCSensor -Version "4.33.28"
    ```

## Upgrade Using a Downloaded Sensor Binary

If you have already downloaded a sensor binary, you can upgrade the installed service by running it with the `-u` flag, without needing the shell installer. The binary first reads the release information from `downloads.limacharlie.io`, so the host needs HTTPS access to it even though the binary is local. When a release newer than the binary itself is published, the binary downloads and installs that release instead of itself. Otherwise it installs itself over the installed service, unless the installed service already is the latest release. The version installed on the host is not compared with the binary's. A binary older than the latest release therefore installs the latest release, not its own version: to install a specific version, use `--version` as described above.

The `LC_UPGRADE_SKIP_VERSION_CHECK` environment variable, which older sensors accepted to skip the version comparison, is ignored by sensor 5.3.3 and later.

!!! note
    The `-u` flag requires sensor version **4.33.28 or later**.

=== "Linux / macOS"

    ```bash
    sudo ./hcp_linux_x64_release_4.33.28 -u
    ```

=== "Windows"

    ```bat
    hcp_win_x64_release_4.33.28.exe -u
    ```

## Upgrade from the Cloud with the `upgrade_core` Command (Beta)

Instead of running an installer on the host, you can task a sensor to upgrade its own on-disk agent with the `upgrade_core` sensor command. The sensor downloads, verifies, and installs the requested release itself — no local shell access or installer download is required. The automatic rollback on a failed start applies here as well, with the limits given at the top of this page.

The native upgrade procedure is currently in beta, so the `--beta` flag is required; the command is rejected without it.

```bash
limacharlie task send --sid <SID> --task 'upgrade_core --beta'
```

Optional flags:

- `--force`: upgrade even if the sensor already reports the latest available release.
- `--version`: pin the exact release to install (e.g. `5.3.3`) instead of the latest; downgrades are allowed.

!!! note
    The `upgrade_core` command requires sensor version **5.3.3 or later**. Sensors running an older version silently drop the request and no upgrade takes place.

See the [endpoint commands reference](../../8-reference/endpoint-commands.md#upgrade_core) for more detail.

## Repair the Service Configuration with `repair_core_config`

An upgrade replaces the sensor's binary but leaves the service configuration written at install untouched. To bring that configuration up to what the current sensor expects on hosts that were installed earlier, task the `repair_core_config` command. Run it with `--dry-run` first to find the hosts that need it without changing anything:

```bash
limacharlie task send --sid <SID> --task 'repair_core_config --dry-run'
limacharlie task send --sid <SID> --task 'repair_core_config'
```

The command requires sensor version **5.3.10 or later**. See the [endpoint commands reference](../../8-reference/endpoint-commands.md#repair_core_config) for the settings it covers and how to read its reply.
