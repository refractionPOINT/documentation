# Infrastructure

The Infrastructure Extension allows you to perform infrastructure-as-code (IaC) modifications to your Organization. IaC modifications can be made in the web UI or via the LimaCharlie [CLI tool](https://github.com/refractionPOINT/python-limacharlie). Users can create new organizations from known templates or maintain a common configuration across multiple organizations.

> Scaling Organization Management
>
> If you're a managed service company or need to manage a large number of Organizations, keep the configuration in a Git repository and apply it with the [Git Sync](git-sync.md) extension. The [MSSP Git Sync tutorial](../../../1-getting-started/mssp-iac-tutorial.md) sets it up step by step.

## Enabling the Infrastructure Extension

To enable the Infrastructure extension, navigate to the [Infrastructure extension page](https://app.limacharlie.io/add-ons/extension-detail/ext-infrastructure) in the marketplace. Select the organization you wish to enable the extension for, and select **Subscribe**.

![infra 1.png "image(234).png"](../../../assets/images/infra-1.png "image(234).png")

After clicking **Subscribe**, the Infrastructure extension should be available almost immediately.

> Where to start?
>
> IaC can be a powerful tool for rapidly deploying and managing Organizations within LimaCharlie. We provide [example templates and configurations](https://github.com/refractionPOINT/templates) on GitHub.

## Using the Infrastructure Extension

Once enabled, you will see an Infrastructure as Code option under the **Organization Settings** within the LimaCharlie web UI. The extension also becomes available via the REST API.

![infra 2.png "image(240).png"](../../../assets/images/infra-2.png "image(240).png")

Within the Infrastructure As Code module, you can:

- **Apply New Config** to an existing organization. Changes are made additively, and are good for merging new configuration parameters into your organization.
- **Edit Entire Config** for an existing organization. This is your current configuration, and can be modified directly in the web UI.
- Perform **Fetch**, **Push**, or **Push-from-file** operations.

![infra 3.png "image(241).png"](../../../assets/images/infra-3.png "image(241).png")

## Workflows

[Workflows](../../../3-detection-response/workflows/index.md) are plain hive
records. Select `workflow`, `workflow_policy`, `workflow_table`,
`workflow_connection` and `workflow_library` individually in
`options.sync_hives`; the permission-based editor and bulk defaults leave
them out. Use the same `push` and `push-from-file` actions as for other
records.

```json
{
  "sync_hives": {
    "workflow_table": true,
    "workflow": true,
    "workflow_policy": true
  }
}
```

Writing an enabled `workflow_policy` activates the workflow; there is no
other apply step and no approval payload. Publish the package in each target
region first. A policy with `require_review` waits until somebody with
`workflow.approve` approves it, which can be the person who wrote it. See
[Optional review](../../../3-detection-response/workflows/releases.md#optional-review).
Check the result with `limacharlie workflow status get NAME`.

When the API refuses a record, the push fails. The error names the record,
the reason, the field and what is allowed:

```text
push refused 1 record(s):
workflow_policy/triage add: invalid (queue.ttl_seconds): queue.ttl_seconds must be a whole number from 300 to 604800
```

See [the reasons for policies](../../../3-detection-response/workflows/releases.md#write-the-policy).

Earlier records in the same push can already be written. Fix the cause and
push again: an equal policy selects the same release. Backups hold package
digests and Secret names, not packages or Secret values; provision those
separately.

## Actions via REST API

The REST interface for the Infrastructure extension mimics the CLI tool. The following REST API actions can be sent to interact with the Infrastructure extension:

```json
{
  "params": {
    "sync_artifacts": {
      "type": "bool",
      "desc": "applies to artifacts"
    },
    "is_force": {
      "type": "bool",
      "desc": "make the org an exact copy of the configuration provided."
    },
    "is_dry_run": {
      "type": "bool",
      "desc": "do not apply config, just simulate."
    },
    "sync_integrity": {
      "type": "bool",
      "desc": "applies to integrity"
    },
    "action": {
      "is_required": true,
      "values": [
        "push",
        "fetch"
      ],
      "type": "enum",
      "desc": "action to take."
    },
    "sync_org_values": {
      "type": "bool",
      "desc": "applies to org_values"
    },
    "sync_resources": {
      "type": "bool",
      "desc": "applies to resources"
    },
    "config": {
      "type": "str",
      "desc": "configuration to apply."
    },
    "config_source": {
      "type": "str",
      "desc": "ARL where configs to apply are located."
    },
    "ignore_inaccessible": {
      "desc": "ignore resources which are inaccessible like locked or segmented.",
      "type": "bool"
    },
    "sync_fp": {
      "type": "bool",
      "desc": "applies to fp"
    },
    "sync_exfil": {
      "desc": "applies to exfil",
      "type": "bool"
    },
    "sync_dr": {
      "type": "bool",
      "desc": "applies to dr"
    },
    "sync_outputs": {
      "type": "bool",
      "desc": "applies to outputs"
    },
    "config_root": {
      "type": "str",
      "desc": "file name of the root config within config_source to apply."
    }
  }
}
```

## Backing up an organization with the CLI

`limacharlie sync pull` writes the organization's configuration to a YAML file. Two flags select every resource type and hive except the [Workflows](#workflows) hives (`--all-available` needs CLI 5.14.0 or later). To back up workflows too, add `--hive-workflow`, `--hive-workflow-policy`, `--hive-workflow-table`, `--hive-workflow-connection` and `--hive-workflow-library`.

- `--all` pulls the whole set. It is strict: if the API key cannot read one of the hives, the pull fails with the missing permission. Hives that do not exist for the organization are still skipped (see below).
- `--all-available` pulls the same set but skips the hives the key has no permission for, so a scheduled backup does not break when LimaCharlie adds a hive or a permission.

```bash
limacharlie sync pull --config-file org.yaml --all-available
```

Both flags include the `secret` and `acl` hives when the key can read them. If the key can read the `secret` hive, the file holds secret values in plain text: store it encrypted with restricted access, or use a key without `secret.get` so that `--all-available` leaves that hive out.

For each skipped hive, the CLI prints a warning to stderr, also with `--quiet`, and the command still exits 0:

```text
Warning: skipped hive host_posture_rule: this key lacks host_posture.get; grant it to include this hive in the sync.
```

A hive that does not exist for the organization (a product not yet available in its region) is always skipped, with `--all` too, because there is nothing in it to back up. The CLI prints a note instead of a warning:

```text
Note: skipped hive host_posture_rule: it is not available for this organization, so there is nothing to back up.
```

Grant the permission named in the warning to include that hive in the file. Use `--all-available` for nightly backups, and `--all` when you want a missing permission to be an error. A file written by `--all-available` has no section for a skipped hive, and nothing in the file records which hives were skipped, so keep the warnings in your job's log. Restoring such a file leaves the skipped hives as they are in LimaCharlie, even with `sync push --all --force`: `push` only reads and writes the hives that have records in the file, and `--force` only deletes records missing from those hives. A hive with no records in the file is never emptied. The restore therefore does not bring the skipped hives back, and it does not need access to them. The two flags cannot be combined. `--all-available` is for `pull` only.

## Related Articles

- [Integrity](integrity.md)
