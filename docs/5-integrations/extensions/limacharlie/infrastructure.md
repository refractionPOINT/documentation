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

The extension has three actions, sent as [extension requests](../using-extensions.md#call-an-extension-request):

| Action | What it does | Parameters (all required) |
|---|---|---|
| `fetch` | Returns the organization's current configuration. | `options` |
| `push` | Applies a configuration sent in the request. | `config` (the configuration, as YAML text), `options` |
| `push-from-file` | Applies a configuration that LimaCharlie downloads. | `config_source`, `config_root`, `options` |

For `push-from-file`, `config_source` is an [Authenticated Resource Locator](../../../8-reference/authentication-resource-locator.md) for the files, and `config_root` is the path of the main file in them. The main file can use `include` to load other files from the same source.

### Your permissions apply

These actions run with the permissions of the caller, not those of the extension. The request must therefore carry the caller's own JWT a second time, in `impersonator_jwt`. The CLI does it with `--impersonate`. Without it, the request fails with `IMPERSONATOR_JWT_REQUIRED`.

The caller needs `ext.request`, plus the permissions to read or change what `options` selects.

=== "REST API"

    ```bash
    curl -s -X POST \
      "https://api.limacharlie.io/v1/extension/request/ext-infrastructure" \
      -H "Authorization: Bearer $LC_JWT" \
      --data-urlencode "impersonator_jwt=$LC_JWT" \
      --data-urlencode "oid=YOUR_OID" \
      --data-urlencode "action=fetch" \
      --data-urlencode 'data={"options": {"sync_outputs": true, "sync_hives": {"dr-general": true, "extension_config": true}}}'
    ```

=== "CLI"

    ```bash
    limacharlie extension request \
      --name ext-infrastructure \
      --action fetch \
      --impersonate \
      --data '{"options": {"sync_outputs": true, "sync_hives": {"dr-general": true, "extension_config": true}}}'
    ```

The reply has the configuration in `data.org`, and the hives that were left out in `data.skipped_hives`.

!!! warning "The reply can contain credentials"
    With `sync_outputs`, the reply includes the credentials stored in your outputs, in clear text. Keep it out of logs and shared terminals.

This `push` adds one saved query, as a dry run. Remove `is_dry_run` to apply it:

=== "REST API"

    ```bash
    curl -s -X POST \
      "https://api.limacharlie.io/v1/extension/request/ext-infrastructure" \
      -H "Authorization: Bearer $LC_JWT" \
      --data-urlencode "impersonator_jwt=$LC_JWT" \
      --data-urlencode "oid=YOUR_OID" \
      --data-urlencode "action=push" \
      --data-urlencode 'data={
        "config": "version: 3\nhives:\n  query:\n    powershell-processes:\n      data:\n        query: \"-1h | plat == windows | NEW_PROCESS | event/FILE_PATH ends with \\\"powershell.exe\\\"\"\n      usr_mtd:\n        enabled: true\n",
        "options": {"is_dry_run": true, "sync_hives": {"query": true}}
      }'
    ```

=== "CLI"

    ```bash
    limacharlie extension request \
      --name ext-infrastructure \
      --action push \
      --impersonate \
      --data '{
        "config": "version: 3\nhives:\n  query:\n    powershell-processes:\n      data:\n        query: \"-1h | plat == windows | NEW_PROCESS | event/FILE_PATH ends with \\\"powershell.exe\\\"\"\n      usr_mtd:\n        enabled: true\n",
        "options": {"is_dry_run": true, "sync_hives": {"query": true}}
      }'
    ```

The reply lists each operation in `data.ops`, with `is_added` or `is_removed` set to `true` for what changed:

```json
{
  "data": {
    "errors": [],
    "ops": [
      {
        "is_added": true,
        "is_removed": false,
        "name": "query/powershell-processes",
        "type": "hives"
      }
    ],
    "skipped": []
  }
}
```

### What to sync

`options` selects the parts of the configuration that the request reads or changes. Nothing is selected by default, and a section of the configuration that is not selected is ignored.

| Option | Type | Section of the configuration |
|---|---|---|
| `sync_hives` | object | `hives`. Set each hive to include to `true`, for example `{"dr-general": true, "fp": true, "lookup": true}`. |
| `sync_outputs` | boolean | `outputs` |
| `sync_extensions` | boolean | `extensions`, the extension subscriptions. Their settings are in the `extension_config` hive. |
| `sync_resources` | boolean | `resources`, the other add-on subscriptions |
| `sync_org_values` | boolean | `org-value` |
| `sync_installation_keys` | boolean | `installation_keys` |
| `sync_dr` | boolean | `rules`, the older format for D&R rules. Prefer the `dr-general` and `dr-managed` hives. |
| `sync_fp` | boolean | `fps`, the older format for false positive rules. Prefer the `fp` hive. |

The Exfil, Integrity and Artifact settings are records of the `extension_config` hive, and YARA rules are in the `yara` hive. The older options `sync_exfil`, `sync_integrity`, `sync_artifacts` and `sync_yara` no longer do anything. A request that selects only those fails.

### How to apply it

| Option | Type | Applies to | Description |
|---|---|---|---|
| `is_dry_run` | boolean | `push`, `push-from-file` | Return the changes without making them. |
| `is_force` | boolean | `push`, `push-from-file` | Also delete what is in the organization and not in the configuration, within the selected parts. Without it, a push only adds and updates. |
| `tags` | list of strings | `push`, `push-from-file` | With `is_force`, delete only the hive records that have exactly these tags. |
| `continue_past_refused_records` | boolean | `push`, `push-from-file` | Go on to the other records when a hive record is refused, instead of stopping there. The request still ends in an error that names the refused records. |
| `skip_unauthorized_hives` | boolean | `fetch` | Leave out the hives that the caller cannot read, instead of failing. They are listed in `skipped_hives`. |

!!! warning "`is_force` on a section that is missing"
    With `is_force`, a hive that has no section in the configuration is left as it is. The other selected sections are emptied: `sync_outputs` with no `outputs` in the configuration deletes every output. Do a dry run first, and select only what the configuration contains.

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
