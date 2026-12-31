# Reference: Audit Events

LimaCharlie writes an audit event when somebody, or something acting for them, changes your organization: a user is added, a rule is edited, a sensor is isolated. Use this page to find the name of the event you want to alert on, search for or forward.

You can use audit events in four places:

- **Web app:** **Platform Logs**, **Audit** tab.
- **CLI:** `limacharlie audit list`.
- **D&R rules:** rules with [`target: audit`](../3-detection-response/alternate-targets.md#target-audit).
- **Outputs:** the [`audit` stream](../5-integrations/outputs/stream-structures.md#3-audit-stream-structure).

## Common Fields

| Field | Contents |
|-------|----------|
| `etype` | The name of the event, from the tables below |
| `oid` | The organization |
| `time` | When it happened, in milliseconds |
| `ident` | Who did it: a user, an API key, an extension or a D&R rule |
| `origin` | An older field with the same purpose as `ident`. Many events don't have it, so use `ident` |
| `msg` | A description for people. The wording can change, so don't match on it |
| `entity` | What was changed |
| `mtd` | Details of the change |

`ident`, `entity` and `mtd` are absent or empty on some events. The tables show the keys of `entity` and `mtd` for each event. In a rule, write them as a path, such as `entity/sid` or `mtd/tags`.

## Users and Permissions

| Event | When | `entity` | `mtd` |
|-------|------|----------|-------|
| `add_user` | A user was added to the organization | `ident` | `role` |
| `remove_user` | A user was removed | `ident` | |
| `user_set_role` | A user was given a predefined role | `ident` | `role`, `permissions` |
| `user_add_perm` | A permission was given to a user | `ident` | `permission` |
| `user_remove_perm` | A permission was taken from a user | `ident` | `permission` |
| `user_set_perms` | The whole list of permissions of a user was replaced | `ident` | `permissions_added`, `permissions_removed`, `permissions_final` |
| `add_org_group` | The organization was added to an Organization Group | | |
| `remove_org_group` | The organization was removed from an Organization Group | | |

Here `entity/ident` is the user that was changed, and the top-level `ident` is who made the change. For the two group events, the group is only named in `msg`.

## API Keys and Installation Keys

| Event | When | `entity` | `mtd` |
|-------|------|----------|-------|
| `add_api_key` | An API key was created | `api_key_name` | `permissions` |
| `remove_api_key` | An API key was deleted | `api_key_name` | |
| `create_installation_key` | An installation key was created | `iid` | |
| `edit_installation_key` | An installation key was changed | `iid` | |
| `remove_installation_key` | An installation key was deleted. If all of them were deleted at once, `entity` has `oid` instead | `iid` or `oid` | |

## Sensors

| Event | When | `entity` | `mtd` |
|-------|------|----------|-------|
| `send_task` | A command was sent to a sensor | `sid` | `task` |
| `tag_sensor` | Tags were added | `sid` | `tags` |
| `untag_sensor` | Tags were removed | `sid` | `tags` |
| `isolate_sensor` | A sensor was isolated from the network (`true`) or allowed to rejoin (`false`) | `sid` | `is_isolated` |
| `seal_sensor` | A sensor was sealed (`true`) or unsealed (`false`) | `sid` | `is_sealed` |
| `unseal_token_issued` | A token to unseal a sensor was created | `sid` | `issued_at`, `expiry` |
| `remove_sensor` | A sensor was deleted | `sid` | `is_del` |
| `restore_sensor` | A deleted sensor was restored | `sid` | `is_del` |

`mtd/tags` is a list, so a rule reads one tag with `mtd/tags/?`.

## Configuration Records

D&R rules, lookups, secrets, extension settings and most of the other configuration are records in the [Config Hive](../7-administration/config-hive/index.md). They all use the same events. `entity/hive_name` says what kind of record it is.

| Event | When |
|-------|------|
| `hive_set` | The data of a record was created or changed |
| `hive_set_mtd` | Only the metadata of a record was changed: enabled or disabled, tags, comment or expiry |
| `hive_del` | A record was deleted |
| `hive_restart` | A cloud adapter was restarted on request |

All of them have the same `entity`:

| Key | Contents |
|-----|----------|
| `hive_name` | The hive, such as `dr-general` or `secret`. See [Hive Types](../7-administration/config-hive/index.md#hive-types) |
| `hive_record_name` | The name of the record |
| `hive_partition` | The organization ID |

The events don't have the content of the record.

## Organization, Outputs and Extensions

| Event | When | `entity` | `mtd` |
|-------|------|----------|-------|
| `create_org` | The organization was created | `org_name`, `oid` | |
| `remove_org` | The organization was deleted | `oid` | |
| `rename_org` | The organization was renamed | | |
| `set_org_color` | The color of the organization in the web app was changed | | |
| `set_config` | An organization setting was changed. The value is not included | `conf_name` | |
| `set_retention` | The [data retention](../7-administration/extended-retention.md) was changed | `conf_name` | `retention_months`, `applied_now` |
| `sensor_quota_change` | The sensor quota was changed | | `old_quota`, `new_quota` |
| `output_enabled` | An output was created or changed | `output_name` | `module`, `stream` |
| `output_disabled` | An output was removed | `output_name` | |
| `extension_subscribe` | The organization subscribed to an extension | `oid` | `extension` |
| `extension_unsubscribe` | The organization unsubscribed from an extension | `oid` | `extension` |
| `extension_rekey` | The API key of an extension was replaced | `oid` | `extension`, and `outcome` when the change did not finish cleanly |
| `subscribe_resource` | The organization subscribed to an add-on that is not an extension, such as a public lookup | `res_cat`, `res_name` | |
| `unsubscribe_resource` | The organization unsubscribed from such an add-on | `res_cat`, `res_name` | |
| `adapter_disabled` | A cloud adapter was disabled because it kept failing | `adapter`, `error` | |
| `replay_request` | A [Replay](../5-integrations/services/replay.md) job was run | `stream` | `n_billed`, `n_free` |

## Email Security

| Event | When | `entity` | `mtd` |
|-------|------|----------|-------|
| `mailsec_message_content_read` | Somebody read the content of a message. See [Audit who read mail](../email-security/access-control.md#step-4-audit-who-read-mail) | `msg_uuid`, `mailbox_address` | `content`, `actor_kind`, `provider`, `verdict` and, depending on `content`, `mdm_source` or `bytes` and `justification` |
| `mailsec_link_detonation_requested` | Somebody asked for the links of a message to be opened in the sandbox | `msg_uuid`, `request_id` | `link_indices`, `inv_id`, `event_id`, `attribution` |
| `mailsec_link_detonation_refused` | Such a request was refused | `msg_uuid` | `reason`, `inv_id` |
| `mailsec_sample_submitted` | A message was [submitted to LimaCharlie](../email-security/sample-submission.md) as a sample | `msg_uuid` | `submission_id`, `source`, `category`, `reason` |
| `mailsec_sample_withdrawn` | A submitted sample was withdrawn | `msg_uuid` | `submission_id`, `source`, `reason` |
| `mailsec_analyze_org_context` | Settings of the organization were read to analyze an uploaded message | | `context`, `actor_kind`, `unavailable_evidence` |
| `mailsec_purge_tenant` | The Email Security data of the organization was deleted, in full or in part | `oid` | `reason`, and what was deleted |

## Examples

### Alert on a New API Key

```yaml
detect:
  target: audit
  event: add_api_key
  op: exists
  path: entity/api_key_name
respond:
  - action: report
    name: API key created
```

### Alert on Deleted D&R Rules

```yaml
detect:
  target: audit
  event: hive_del
  op: starts with
  path: entity/hive_name
  value: dr-
respond:
  - action: report
    name: D&R rule deleted
```

### List One Kind of Event

`--start` and `--end` are Unix timestamps in seconds.

```bash
limacharlie --oid YOUR_OID audit list --event-type isolate_sensor \
  --start $(date -d '7 days ago' +%s) --end $(date +%s)
```

## See Also

- [Detection on Alternate Targets](../3-detection-response/alternate-targets.md#target-audit)
- [Platform Events](platform-events.md)
- [Output Stream Structures](../5-integrations/outputs/stream-structures.md)
