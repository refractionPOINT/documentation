# Integrity

The Integrity Extension helps you manage all aspects of file or registry integrity monitoring (FIM and RIM, respectively). This extension automates integrity checks of file system and registry values through pattern-based rules.

## Enabling the Integrity Extension

To enable the Integrity extension, navigate to the [Integrity extension page](https://app.limacharlie.io/add-ons/extension-detail/ext-integrity) in the marketplace. Select the Organization you wish to enable the extension for, and select **Subscribe**.

![integrity 1(1).png "image(242).png"](../../../assets/images/integrity-1(1).png "image(242).png")

After clicking **Subscribe**, the Integrity extension should be available almost immediately.

## Using the Integrity Extension

Once enabled, you will see an **File/Reg Integrity** option under **Automation** within the LimaCharlie web UI.

![integrity 2.png "image(243).png"](../../../assets/images/integrity-2.png "image(243).png")

Selecting this option allows you to customize **File & Registry Integrity Monitoring** rules, as seen in the screenshot below.

![integrity 3.png "image(244).png"](../../../assets/images/integrity-3.png "image(244).png")

Selecting **Add Monitoring Rule** will allow you to create a FIM or RIM rule, specifying a platform, Tag(s), and pattern(s).

![integrity 4.png "image(245).png"](../../../assets/images/integrity-4.png "image(245).png")

### Rule Patterns

Patterns are file or registry patterns and support wildcards (\*, ?, +). Windows directory separators (backslash, `"\"`) must be escape with a double-slash `"\\"`. A pattern is matched against the whole path, on every platform, so a pattern that names a directory needs a final `*` to cover what is inside it.

When a FIM or RIM rule is tripped, you will see a `FIM_HIT` event in the Sensor(s) timeline.

![integrity 5](../../../assets/images/integrity-5.png)

### Example Rule Patterns

#### Windows **File Monitoring**

| **Monitor a specific directory on all drives** | **Monitor a specific file on a specific drive** |
| --- | --- |
| ?:\\Windows\\System32\\drivers\\\* | C:\\Windows\\System32\\specialfile.exe |
| ?:\\inetpub\\wwwroot\\\* |  |

#### Windows Registry Monitoring

> All registry monitoring patterns MUST begin with **\\REGISTRY**, followed by the hive and then the path or value to monitor.

| Monitor for changes to system Run and RunOnce | Monitor all users for additions to a user's Run |
| --- | --- |
| \\REGISTRY\\MACHINE\\Software\\Microsoft\\Windows\\CurrentVersion\\Run\* | \\REGISTRY\\USER\S-\*\\Software\\Microsoft\\Windows\\CurrentVersion\\Run\* |
| \\REGISTRY\\MACHINE\\Software\\Microsoft\\Windows\\CurrentVersion\\RunOnce\* |  |

#### Linux

| **Monitor for changes to root's authorized\_keys** | **Monitor for changes to all user private ssh directories** |
| --- | --- |
| /root/.ssh/authorized\_keys | /home/\*/.ssh/\* |

#### macOS

| Monitor for changes to user keychains | Monitor for changes to system keychains |
| --- | --- |
| /Users/\*/Library/Keychains/\* | /Library/Keychains/\* |

### Linux Support

FIM is supported on Linux systems, however, support may vary based on Linux distribution and software.

#### Linux with eBPF Support

Linux hosts capable of running with [eBPF](https://ebpf.io/) have file notification and FIM capabilities on par with Windows and macOS.

#### Legacy Support

FIM is partially supported on systems without eBPF. Specified file expressions are actively monitored via `inotify` (as opposed to macOS and Windows, which utilize passive kernel monitoring). Due to [inotify](https://man7.org/linux/man-pages/man7/inotify.7.html) limitations, paths with wildcards are less efficient. The sensor sets no limit on the number of sub-directories a wildcard covers, but the kernel's limit on inotify watches (`fs.inotify.max_user_watches`) applies, and a directory whose path is 255 characters or longer is not monitored. In addition to this, the path expressions should end with a final `*` wildcard when all files under a directory need to be monitored. Omitting the final `*` will result in only the top-level directory being monitored.

## Managing Rules via REST API

The extension has no actions to list, add or remove single rules. The rules are its configuration, the `ext-integrity` record of the `extension_config` hive. To change them over the REST API, read the record, edit it and write it back, as shown in [Extension Configuration CRUD](../using-extensions.md#extension-configuration-crud). A write replaces the whole configuration, so keep the rules that are already there.

For example, this rule applies to Linux sensors that have both tags:

```yaml
fim_rules:
  linux-root-ssh-configs:
    filters:
      platforms:
        - linux
      tags:
        - vip
        - workstation
    patterns:
      - /root/.ssh/*
```

To deploy the same rules to many organizations, see [Infrastructure as Code for MSSPs](../../../1-getting-started/mssp-iac-tutorial.md).

## Related Articles

- [Reference: Endpoint Agent Commands](../../../8-reference/endpoint-commands.md)
- [Detection and Response Examples](../../../3-detection-response/examples.md)
