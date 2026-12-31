# Deception: Requests

You drive Deception with extension requests, from the CLI, the API, MCP or a D&R rule. From version 5.15.0, the LimaCharlie CLI has a command for each request, with a flag for each field (`limacharlie deception <command> --ai-help` lists them; see the [command reference](https://github.com/refractionPOINT/python-limacharlie/blob/master/doc/cli/deception.md)):

| Request | CLI command |
| --- | --- |
| `plan`, `deploy`, `coverage`, `verify`, `rotate`, `remove`, `uninstall` | `limacharlie deception plan`, `deploy`, ... (`remove` and `uninstall` need `--confirm`) |
| `list`, `list_hosts`, `list_hits`, `list_readers`, `list_test_runs`, `list_test_paths` | `limacharlie deception list`, `list-hosts`, `list-hits`, `list-readers`, `list-test-runs`, `list-test-paths` |
| `test_fire`, `rollout_status`, `restore_rules`, `uninstall_status`, `list_kinds` | `limacharlie deception test-fire`, `rollout-status`, `restore-rules`, `uninstall-status`, `kinds` |
| `create_drop`, `list_drops`, `get_drop`, `update_drop`, `rotate_drop`, `delete_drop`, `draft_drop_document` | `limacharlie deception drops create`, `list`, `get`, `update`, `rotate`, `delete` (needs `--confirm`), `draft-document` |

Any CLI version can send a request with its fields as JSON:

```bash
limacharlie extension request --name ext-deception --action <action> --data '<json>' --oid "$OID"
```

Every request is idempotent and listed in the extension's request schema, so the CLI, the web app and MCP discover them. Sending a request needs the `ext.request` permission. Requests that plan, place, remove, verify or test decoys, and the token requests, are refused for an organization that is not subscribed or is being unsubscribed (`not_subscribed`).

Requests that read your policies and templates are refused while the `ext-deception` configuration record is disabled (`config_disabled`): see [Enabling the configuration record](configuration.md#enabling-the-configuration-record). `list_hits`, `list_test_runs`, `list_readers`, `rollout_status`, `uninstall` and `uninstall_status`, and `list` or `list_hosts` without a policy, keep working.

Secret values of decoys placed on hosts never appear in any response: decoys are described by instance id, template, path and type. The one exception is a token, whose value is what you paste: `create_drop`, `get_drop` and `rotate_drop` return it (see [Tokens](drops.md)).

| Action | Purpose |
| --- | --- |
| [`plan`](#plan) | Read-only preview of what `deploy` would do, with rollout progress. |
| [`deploy`](#deploy) | Install what the extension needs, then start a rollout. |
| [`rollout_status`](#rollout_status) | Read how far the rollout is, cheaply enough to poll. |
| [`restore_rules`](#restore_rules) | Put shipped detection rules back as shipped and enabled, without a rollout. |
| [`list`](#list) | Page through decoys, with filters and an optional summary by failure cause. |
| [`list_hosts`](#list_hosts) | Page through every targeted sensor, with a status and its last rollout visit. |
| [`verify`](#verify-rotate-and-remove) | Re-check that decoys are still in place. |
| [`rotate`](#verify-rotate-and-remove) | Retire decoys and plant replacements. |
| [`remove`](#verify-rotate-and-remove) | Remove decoys from their hosts. |
| [`test_fire`](#test_fire) | Check the synthetic detection path of each alert, or of one token. |
| [`list_test_runs`](#list_test_runs) | Page through recent `test_fire` runs and their outcomes. |
| [`list_test_paths`](#list_test_paths) | Every alert path with its latest test result, or why no test proves it. |
| [`list_hits`](#list_hits) | Page through the hits the extension recorded. |
| [`list_readers`](#list_readers) | Who reads the decoys, and an allowlist entry to approve each. |
| [`coverage`](#coverage) | What is active, unavailable, partial or broken, per template and layer. |
| [`list_kinds`](#list_kinds) | Decoy kinds, their schemas, the template library and the benign-reader starter list. |
| [`create_drop`, `list_drops`, `get_drop`, `update_drop`, `rotate_drop`, `delete_drop`](drops.md) | Tokens. |
| [`draft_drop_document`](#draft_drop_document) | The content a document token would be generated with. |
| [`uninstall`](operations.md#uninstalling-before-you-unsubscribe) | Remove everything the extension owns, before you unsubscribe. |
| [`uninstall_status`](#uninstall_status) | Read where an uninstall stands, without changing anything. |

Every `list*` request applies its filters before it cuts a page, so a page holds `page_size` rows unless it is the last one, and `next_page_token` is empty exactly when nothing more exists. A page token is tied to the filters it was issued for. `page_size` is at most 500, default 100. For `list_hosts` it is at most 100: a larger value still returns pages of 100 sensors.

Most requests accept `policy` (limit to one policy) and `sid` (limit to one sensor). Requests that read your configuration reject an unknown policy name (`unknown_policy`). The exception is `remove`, `verify`, `list` and `list_hosts`: they also accept the name of a policy that is deleted or renamed while a live decoy (planned, placed or verified) is still recorded under it, so you can list, verify or remove those decoys by name before the [daily run](operations.md#the-daily-run) retires them or hands them to another policy (see [When a policy is deleted or disabled](configuration.md#when-a-policy-is-deleted-or-disabled)). A test decoy counts only for a request that reaches it: `remove`, `list` and `list_hosts` with `include_test`, and `verify` when it names `instance_ids` (a `verify` by name alone never acts on test decoys). With no live decoy the request can reach under the name, the answer is still `unknown_policy`, and a disabled or unreadable configuration record keeps its own error. `rotate`, `deploy`, `plan`, `coverage`, `test_fire` and `list_test_paths` are computed from the configuration and still refuse a name it does not have.

The extension's own rules also send requests to it. They are not listed here, and you do not need to send them.

## Errors and refusal codes

A refused request says what is wrong in English, naming the field, and ends with a **stable code** in brackets:

```text
drop limit reached for the organization [drop_cap]
```

The sentence may be reworded in a later release; the code will not. Scripts, pipelines and AI agents should react to the code: take the **last** bracketed token of the message (your own input, such as a quoted policy name, comes before it).

Codes also appear in `issues` (of `deploy`, `plan`, `verify`, `rotate`, `remove`, `test_fire` and `uninstall`), as a `code` field next to the `reason`: a refusal's code from the tables below, or a [note code](#codes-notes). A step that failed on the extension's side carries `step_failed`.

A failure on the extension's side never shows its internal text. It reads `internal error (ref <id>)`. Quote the id when you contact LimaCharlie support.

A code's meaning never changes; new codes may be added.

### Codes: the organization and its configuration

| Code | Meaning |
| --- | --- |
| `not_subscribed` | The organization is not subscribed to ext-deception, or is being unsubscribed. |
| `subscribed_again` | The organization subscribed again while a cleanup of its earlier subscription ran; the cleanup was abandoned. |
| `free_tier_limit` | The [Community Edition](../deception.md#free-tier-limits) places decoys on up to 2 endpoints, and that many already hold them. |
| `config_disabled` | The ext-deception configuration record is disabled, so there are no policies. |
| `config_unreadable` | The configuration record could not be read just now; try again. |
| `invalid_config` | The configuration is invalid; the text names the fields. |
| `responses_removed`, `observe_until_removed` | The configuration (or a token request) sets a key that is no longer accepted: `responses`, `isolation_cap_per_hour` or `observe_until`. Remove the key. A stored record that still has one keeps working with the key ignored, and `plan` notes it with the same code. |
| `config_etag_mismatch` | The configuration record changed while it was being written. |
| `config_change_pending` | The configuration record does not read as written yet, or changed while it was applied; the request is retried. |
| `entry_not_owned` | The extension refused to change an entry it did not create. |
| `request_timeout` | The request ran out of time before it finished; it is retried. |

### Codes: the platform refusing the extension

| Code | Meaning |
| --- | --- |
| `extension_permission_missing` | The extension's API key is missing a permission (named in the text when the platform says which). Run `limacharlie extension rekey --name ext-deception`. |
| `platform_forbidden` | The platform refused the extension's permissions or credentials for this organization. |
| `sensor_not_in_org` | The platform says the sensor does not exist in this organization. |
| `sensor_offline` | The sensor is offline or unreachable. |
| `sensor_busy` | The sensor is online, but its link is still delivering an earlier task, so this one was not sent. It is sent again later. |
| `task_delivery_in_progress` | The platform answered while the task was still being delivered to the sensor over a slow link. The task will most likely arrive and is not sent again. |
| `platform_rate_limited` | The platform is rate limiting the organization or its quota is used up. |
| `acl_restricted` | The sensor's `acl:` tags name a scope the extension's API key is not a member of. |

### Codes: request shape and filters

| Code | Meaning |
| --- | --- |
| `bad_request_type` | The request's data does not have the shape of the action. |
| `fleet_too_many_orgs` | A `fleet_summary` request names more than 1,000 organizations. |
| `invalid_oid` | An organization id in a `fleet_summary` request is not a lowercase UUID. |
| `unknown_policy` | The request names a policy that is not in the configuration. |
| `unknown_state` | A state filter or value is not one the request accepts. |
| `unknown_layer` | A layer filter is not a known alert layer. |
| `unknown_event_type` | An event_types filter names an unknown hit event type. |
| `too_many_event_types` | The event_types filter lists more types than exist. |
| `unknown_classification` | A classification filter is not a known classification. |
| `unknown_mode` | A mode is not one the request accepts. |
| `unknown_platform` | A platform is not windows, linux or macos. |
| `filter_text_too_long` | A text filter is longer than allowed. |
| `invalid_time_window` | Since is not before until. |
| `invalid_days` | Days is out of range. |
| `invalid_page_token` | The page token is not the next_page_token of the previous page. |
| `scope_required` | Rotate or remove names no instance_ids, sid, policy or template: it would act on every decoy of the organization. |
| `unknown_failure_cause` | A cause filter is not a known failure cause. |
| `failure_cause_state` | A cause filter is given with states other than failed. |
| `unknown_host_status` | A status filter is not a known [host status](decoys.md#host-status). |
| `unknown_host_sort` | A `list_hosts` `sort` is not `problems` or `sid`. |
| `include_deleted_with_gone` | `list_hosts` `include_deleted` is given with `gone` among the states. |
| `invalid_draft` | A draft plan names `policy` or `sid`, has `draft_templates` without `draft_policy` or too many of them, or the configuration with the draft cannot be read. |
| `invalid_hit_group` | `group_id` is not a group id from a grouped hit listing, or is combined with `group`. |
| `invalid_hit_id` | `hit_id` is not a hit id, or is combined with `group` or `group_id`. |
| `invalid_case_group_key` | `case_group_key` is not the `case_group_key` of a hit. |
| `test_fire_target_conflict` | Test_fire names a policy and a drop_id; it takes one. |
| `rules_required` | Restore_rules names no rule. |
| `unknown_pack_rule` | Restore_rules names a rule that is not a shipped detection rule. |

### Codes: decoys, sensors and operations

| Code | Meaning |
| --- | --- |
| `sensor_not_found` | The sensor is not one the extension knows in this organization. |
| `sensor_gone` | The decoy's sensor is gone. |
| `instance_not_found` | The decoy instance is not one the extension knows in this organization. |
| `too_many_instances` | The sensor holds more decoy instances than one request processes. |
| `unsupported_platform` | The sensor's platform is not supported. |
| `rotation_contended` | Other requests are changing the same decoys; try again. |
| `test_fire_incomplete` | Earlier attempts of this test request did not complete; retry with a new request. |

### Codes: uninstall

| Code | Meaning |
| --- | --- |
| `uninstalling` | An uninstall is in progress: nothing is placed or reinstalled. |
| `uninstall_flags_conflict` | Uninstall was given force and cancel together. |
| `uninstall_superseded` | The uninstall request belongs to an earlier subscription of the organization. |
| `uninstall_moved` | The uninstall state changed while the request ran; run it again. |
| `cleanup_running` | The final cleanup is running and cannot be cancelled now. |
| `entries_left_unsubscribed` | Entries of the extension remain in the configuration of extensions the organization left, and the platform refuses their removal. |
| `org_inactive` | The organization is unsubscribed. |

### Codes: tokens (drops)

| Code | Meaning |
| --- | --- |
| `drops_unavailable` | Tokens are not available in this deployment. |
| `drop_not_found` | The drop is not one of the organization's. |
| `invalid_drop_id` | The drop_id does not have the shape of a drop id. |
| `drop_cap` | The organization has reached its drop limit. |
| `drop_rate` | Too many drops were created in the last hour. |
| `drop_rotations` | The drop was rotated too often recently. |
| `drop_version_conflict` | The drop changed since it was read; read it again and retry with its version. |
| `drop_deleted` | The drop is deleted and cannot change. |
| `drop_invalid` | The drop write is out of bounds; the text says which. |
| `drop_contended` | The drop kept changing while the request read or deleted it; retry. |
| `unknown_form` | The drop form is not url, qr, hostname or document. |
| `invalid_label` | The drop label is missing, too long or holds control characters. |
| `invalid_memo` | The drop memo is too long or holds control characters. |
| `unknown_domain` | The domain is not one of LimaCharlie's decoy domains. |
| `format_document_only` | A format is given for a drop that is not a document. |
| `format_unavailable` | The document format is not available. |
| `format_required` | A document drop needs a format. |
| `unknown_format` | The document format is unknown. |
| `invalid_document` | The document content breaks its rule (a field too long, a control character, a bad file name); the text names the field. |
| `document_drop_only` | Document content is given for a drop that is not a document. |
| `invalid_state_change` | Update_drop sets a state other than active or disabled. |
| `drop_not_active` | The drop is disabled or deleted, so it cannot be tested. |
| `drop_test_unavailable` | Tokens cannot be tested in this deployment. |
| `drop_test_timed_out` | The request's earlier drop tests timed out without a detection; the next request tests again. |
| `redirect_flagged` | Google Web Risk lists the redirect target as malware, social engineering or unwanted software. |
| `redirect_check_unavailable` | The redirect target could not be checked against Google Web Risk right now; try again later. |
| `redirect_unavailable` | Redirect targets are not available in this deployment. |
| `redirect_form` | A redirect applies to url and qr drops only. |
| `redirect_invalid` | The redirect_url is not an acceptable public https URL; the text says why. |
| `target_check_rate_hour` | Too many redirect target checks for the organization in the last hour. |
| `target_check_rate_minute` | Too many redirect target checks for the organization this minute. |
| `drop_config_managed` | The drop is declared in the configuration's drops: change or remove its entry there instead. |
| `drop_config_immutable` | A drops entry changes its drop's form, format or domain, which cannot change: give the entry a new name. |
| `drop_ref_required` | Get_drop takes a drop_id or a name, exactly one of them. |
| `unknown_managed_by` | A managed_by filter is neither config nor api. |
| `unknown_drop_sort` | A `list_drops` `sort` is neither `created` nor `last_hit`. |
| `invalid_last_hit_filter` | A `list_drops` `last_hit` is not `never`, `since` or `not_since`, its `last_hit_since` is missing or not an RFC 3339 time, `last_hit_since` is given without `since` or `not_since`, or `since` or `not_since` is combined with an explicit `sort: created` (left out, they list by last hit). |
| `last_hit_of_deleted` | Deleted tokens are not listed by last hit: leave `deleted` out of `states`. |
| `drop_sync_backlog` | The configuration's `drops` are not all applied within one sync pass; the request is retried to continue. |

### Codes: notes

An entry of `issues` that is not a refusal still has a `code`, and names what it is about in fields next to the sentence (each absent when it does not apply): `sid`, `hostname`, `instance_id`, `policy`, `template`, `layer` (or `layers`), `field` (the configuration field, for example `templates[3].spec.file_name`), `rule`, `lookup`, `status`, and `count` with `total` when the sentence is about "N of M". A note that means what a refusal means reuses the refusal's code (for example `sensor_offline` or `drop_cap`). The common note codes:

| Code | Meaning |
|---|---|
| `step_failed` | A step failed on the extension's side; the text names the step. |
| `more_issues` | More issues than one answer lists; count is how many were left out. |
| `request_already_completed` | This request already completed: nothing was started again. |
| `config_problem` | A field of the configuration has a problem; field names it. |
| `config_record_skipped` | A record of the configuration was skipped on read; field names it. |
| `policy_schema_too_new`, `template_schema_too_new`, `template_kind_version_too_new` | The record is newer than this extension understands: it is skipped. |
| `template_disabled` | The template is disabled: the policy places none of it. |
| `template_not_found` | The policy names a template that is not in the configuration. |
| `template_unknown_kind` | The template's kind is not one this extension knows: it is skipped. |
| `template_spec_invalid` | The template's spec is not valid for its kind; the text says why. |
| `template_plan_failed` | The template could not be planned on the sensor; the text says why. |
| `placement_skipped` | A planned decoy was not placed on the sensor this time; the text says why. |
| `host_cloud_sensor` | The sensor is an adapter or cloud sensor: no decoy is ever placed on it. |
| `sensor_too_old`, `sensor_core_too_old`, `sensor_driver_too_old`, `sensor_container_kernel_unsupported`, `sensor_no_host_fs`, `sensor_host_fs_read_only`, `sensor_state_unwritable`, `sensor_clock_off`, `file_events_unavailable` | The sensor cannot place files right now: nothing is planned for the host. See [Sensor requirements for placement](decoys.md#sensor-requirements-for-placement). |
| `sensor_version_unread` | The sensor's version was not read yet: decoys are placed once it is. |
| `host_sleeper_mode` | The sensor is in lc:sleeper mode: no decoy can be placed. |
| `host_epp_mode` | The sensor is in lc:epp mode: its file forensics collector is off, so no decoy can be placed. |
| `host_no_eligible_user` | The template's decoy goes in a user's home and the host has no user that can hold it (on Windows: no enabled account whose profile folder exists): none is placed there. |
| `host_user_account_unknown` | The template's decoy goes in the folder of a Windows user whose account name is not known: the folder belongs to a domain or Entra ID account that neither the sensor nor Windows' own records on the host name. None is placed there, because its owner would be a guess. Windows records the name when the user signs in at the screen or over Remote Desktop, and the host is checked again every day. |
| `host_only_unavailable_templates` | Every template that targets the sensor is unavailable: nothing is placed on it. |
| `target_count_lower_bound`, `decoy_count_lower_bound` | The policy's count is a lower bound. |
| `detail_first_sensors` | Placed, to-place and to-retire cover the first targeted sensors only (count is how many). |
| `plan_stopped` | Plan ran out of time before every sensor was planned. |
| `no_inventory_today` | Sensors have no inventory from today: what would be placed on them is not counted (deploy collects it first). |
| `sensor_not_targeted` | No enabled policy targets the sensor. |
| `deploy_policy_disabled` | The policy is disabled: nothing to deploy. |
| `no_enabled_policy` | No policy is enabled: nothing to deploy. |
| `observe_no_end` | The policy is in observe mode: its on-host hits alert at low priority until mode is set to live. |
| `observe_rule_not_shipped` | A detection rule that judges observe-mode hits is not the shipped one; rule names it. |
| `respond_rule_kept` | Your edited copy of the retired `deception-respond` rule was left in place. It calls a request that no longer exists: delete it, or change it into your own response. |
| `use_only_policy` | The policy alerts on use only: on-host touches of its decoys are recorded for context and never alert. |
| `use_only_template_no_use` | A use-only policy selects a template that raises no use alert; template names it. |
| `lookup_approves_nothing` | A reader allowlist Lookup approves no reader; lookup names it, status says why. |
| `lookup_invalid_records` | Records of a reader allowlist Lookup are not valid allowlist entries and approve nothing. |
| `signal_matcher_invalid` | A template's path, command-line or domain matcher is unsafe (empty, a wildcard, too short) and is skipped; the text says why. |
| `watch_entry_skipped`, `fim_entry_skipped` | The template's ext-exfil or ext-integrity rule cannot be built; the text says why. |
| `rollout_all_policies` | The rollout round places every enabled policy together, the named one included. |
| `rollout_continues` | The rollout continues on its own; count is the targeted sensors done, total all of them when known. |
| `rollout_resumes_later` | The rollout resumes within 30 minutes. |
| `rollout_idle` | No rollout pass ran now; the text says why. |
| `instance_ids_truncated` | More instance_ids than one request processes; count is how many were processed. |
| `instance_other_policy`, `instance_other_sensor`, `instance_other_template` | The decoy belongs to another policy, sensor or template than the request names. |
| `sensors_offline` | Sensors were offline; count is how many, the text says what happens to their work. |
| `sensors_busy` | Sensors have an inventory or planning pass already running: they are placed when it completes. |
| `more_decoys_match` | More decoys match: send the request again to continue. |
| `test_decoy_not_rotated` | Test decoys are not rotated. |
| `teardown_stopped` | The cleanup after an unsubscribe stopped before every decoy was handled. |
| `teardown_left_behind` | You unsubscribed without an uninstall, and some decoys could not be proven removed: their files may still be on those hosts. |
| `no_sign_in_source` | A policy selects a template that needs Entra ID or Okta sign-in logs, and none is connected; policy and template name it. |
| `retire_held_config_disabled` | The configuration record is disabled: no decoy is retired until it is enabled. |
| `retire_held_config_skipped` | Part of the configuration could not be read: no decoy is retired for configuration reasons until it is fixed. |
| `rollout_fail_streak` | The rollout pass stopped after too many sensors in a row failed. The next pass retries them. |
| `failed_placements_redeployed` | Sensors whose last placement failed were deployed again. |
| `test_run_pending` | The alert path already has a test running: not tested again until it ends (`retry_at`). |
| `test_hourly_limit` | The test decoy had the most tests an hour allows: not tested again until `retry_at`. |
| `pack_check_failed` | The shipped detection rules could not be checked this time. |
| `pack_rule_broken` | A shipped detection rule is missing or disabled; rule names it. |
| `nothing_to_test` | No alert path to test: no enabled policy selects a usable template. |
| `path_not_testable` | The alert path is not tested because of its coverage status (status). |
| `path_unavailable_in_release` | The alert path is unavailable: not tested. |
| `more_paths` | More alert paths than one test_fire request tests: call it again to continue (count). |
| `test_decoy_lacks_file_events` | The test decoy's sensor cannot report the file events this path needs: not tested. |
| `test_decoy_placing` | Not tested yet: the test decoy is being placed (test_fire again in a few minutes). |
| `test_decoy_ready` | Not tested yet: the test decoy is in place; the next test run tests this path. |
| `test_decoy_failed` | Not tested yet: the last test decoy could not be placed on its sensor (sid, cause). |
| `test_not_run_yet` | Not tested yet: the daily run or test_fire tests it. |
| `test_rules_settling` | Not tested yet: the test decoy is new and the template's watch rules are still reaching its sensor. |
| `test_tag_restored` | Not tested yet: the test decoy's sensor had lost the template's tag, which is back. |
| `test_sensor_search_continues` | Not tested yet: no sensor looked at so far can take the test decoy; test_fire again to keep looking. |
| `test_no_candidate_sensor` | Not tested: the policy targets no sensor the extension knows yet. |
| `test_no_sensor_with_file_events` | Not tested: no online sensor of the policy can report the file events the path needs. |
| `test_no_sensor_with_inventory` | Not tested: no online sensor of the policy has an inventory from today. |
| `test_result_unread` | The latest test result of this path could not be read this time: ask again. |
| `test_rule_off` | The `deception-test` rule is missing or disabled, so no test is started. |
| `test_not_proven` | The path's latest test produced no detection while every rule and source it needs is fine. |
| `layer_has_no_test` | No test proves this path (a test never deletes its decoy). |
| `check_failed`, `drop_rule_broken`, `rule_edited`, `not_tested`, `test_not_detected` | A token form's coverage: its rules could not be checked, a rule is missing or disabled, a rule was edited, the form is not tested yet, or its latest test was not detected. |
| `requirement_missing` | Coverage item: the path lacks a requirement; `missing` names it. |
| `context_only` | Coverage item: the policy alerts on use only, so this path's hits are recorded for context and raise no alert. |
| `source_note` | Coverage item: no sign-in observed recently from a source the path needs; the path stays active. |
| `file_events_unavailable` | Coverage item: the sensors cannot report the file events the path needs. |
| `file_events_version_unknown` | Coverage item: the sensor's version is not known, so its file events are not confirmed. |
| `decoys_placing` | Coverage item: decoys of the template are still being placed or verified. |
| `placements_failed` | Coverage item: placements of the template failed (`sensors_failed` counts their sensors). |
| `decoys_skipped` | Coverage item: sensors skipped the template on purpose because its folder is not on them. |
| `template_tag_missing`, `template_tag_partial` | Coverage item: none, or some, of the sensors holding a verified decoy carry the template's tag yet. |
| `registry_capped` | Coverage item: the counts are lower bounds. |

## plan

Read-only. Shows, per policy, how many sensors it targets, how many hold its decoys already, what would be placed or retired, and what is unavailable and why.

- `sensors` is the number of sensors the policy targets (`sensors_exact` false when it is a lower bound). `sensors_with_decoys` is the number of sensors holding a placed or verified decoy of the policy. With `sensors` it is the rollout's progress per policy.
- `already_placed`, `to_place` and `to_retire` are computed over at most 100 sensors (`detail.complete` says whether that is every targeted sensor). `to_retire` follows the daily run's rule for a policy's own decoys, for example after it dropped a template: a decoy the run would hand over to another policy is not counted. A deleted policy has no row, so its decoys are counted nowhere. Send `sid` to plan one sensor. A sensor with no inventory from today is not counted in `to_place` (`deploy` collects the inventory first).
- Why a template could not be placed is in `plan.issues`, most frequent first, each with its `code`, `policy`, `template`, `field`, and `count` (the sensors it applies to) with `total`.

It also reports:

- `plan.deploy`: `in_progress` while a [rollout](operations.md#rollouts) round is running, and `rollout`, its progress.
- `pack`: the state of each shipped detection rule (`missing`, `current` or `modified`). `modified` compares the rule's content: a rule that was only disabled, or whose tags or expiry changed, is `current` here. For a modified rule it includes the current shipped version, so you can compare it with yours. A newer shipped version is never applied on its own (see [Upgrading](operations.md#upgrading)).
- `watch_budget`: Exfil watch rules per sensor against the limit of 100 (see [Watch-rule budget](decoys.md#watch-rule-budget)).
- `sources`: which of `ext-exfil`, `ext-integrity` are subscribed and which adapters the organization has. It also says whether `ext-artifact` is subscribed (`ext_artifact`), which decoys no longer need.
- `reader_lookups`: every Lookup the reader allowlists reference, read now, with its `status`, records, entries, where it is used and its invalid records (see [Lookups](configuration.md#share-one-list-across-organizations-lookups)).
- `drops`: what the next sync of your declared tokens would do (see [Declare tokens in the configuration](drops.md#declare-tokens-in-the-configuration)).
- `warnings` and `warning_details` (the same warnings, each with its `code` and subject fields): configuration records skipped on read, unsafe template matchers that were skipped, policies that observe, use-only policies, shipped observe rules that are missing or not current, and Lookups that approve nothing.

**Plan a policy before you save it.** `draft_policy` takes a policy record as the configuration would store it, and plans it as if it were saved and enabled; nothing is written. `draft_templates` (only with `draft_policy`) lists template records the save would add, such as a library template; a template name the configuration already holds keeps the configuration's record. A draft plan takes neither `policy` nor `sid`, and the answer then has only `draft`:

- `policy`, `hosts_matched` (from the targeting alone) with `hosts_matched_exact`, and `by_platform` (the matched hosts per platform; absent when the policy names `sids`).
- `decoys_planned` (over at most 100 planned sensors) with `decoys_planned_exact`, and `decoys_planned_max`, an upper bound (each matched host times the most decoys the policy places on a host of its platform), absent when `hosts_matched` is a lower bound or nothing is planned. `hosts_not_counted` is the matched hosts with no inventory from today.
- `unavailable`, `issues` (plan's notes about the draft) and `problems`: each with its `code` and `field` (`draft_policy.<field>` or `draft_templates[i].<field>`), what the save would refuse or skip.

A malformed draft (with `policy` or `sid`, `draft_templates` without `draft_policy` or too many of them) is refused with `invalid_draft`. The web app's policy editor uses it to show what a policy would do before you save it.

```bash
limacharlie deception plan --draft-policy policy.yaml --draft-templates templates.yaml --oid "$OID"
```

```bash
limacharlie deception plan --policy linux-servers --oid "$OID"
```

```json
{
  "plan": {
    "policies": [
      {"policy": "linux-servers", "enabled": true,
       "sensors": 4200, "sensors_exact": true,
       "sensors_with_decoys": 1310, "sensors_with_decoys_exact": true,
       "already_placed": 62, "to_place": 76, "to_retire": 0,
       "unavailable": [{"id": "ext-exfil", "human": "Subscribe ext-exfil"}]}
    ],
    "detail": {"sensors": 100, "complete": false},
    "deploy": {"in_progress": true,
               "rollout": {"state": "running", "trigger": "deploy", "done": 1450, "total": 4200,
                           "total_exact": true, "remaining": 2750, "started": 1300, "offline": 120,
                           "skipped": 25, "failed": 5, "passes": 14}}
  },
  "pack": [{"name": "deception-alert", "state": "current"}],
  "watch_budget": {"limit": 100, "sensors": 100, "sid": "…", "owned": 3, "customer": 12, "total": 15, "over": false},
  "sources": {"ext_artifact": false, "ext_exfil": false, "ext_integrity": true}
}
```

## deploy

Idempotent. Installs or repairs, in order: the webhook adapter, the extension's own rules in `dr-service`, the missing shipped detection rules in `dr-general` (never overwriting one you edited, and never replacing one with a newer shipped version unless you ask with `apply_pack`), and the `ext-deception-` entries in the `ext-exfil` and `ext-integrity` configurations. It then applies your declared tokens (`drops`) and starts the organization's [rollout](operations.md#rollouts) round when none is running, and returns its progress. The round goes on by itself after the request returns: you do not need to call `deploy` again. With `policy`, the round still places every enabled policy, that one included. With `sid`, only that sensor is deployed, at once. It never subscribes the organization to another extension: extensions it needs that are not subscribed are listed in `not_subscribed`.

| Parameter | Meaning |
| --- | --- |
| `policy`, `sid` | `sid` deploys to one sensor now (the web app's **Place on this host now**). |
| `apply_pack` | List of shipped rule names to overwrite with the current shipped version, for example `["deception-alert"]`. The rule is restored as a whole, including its tags and expiry. **Naming a rule here also enables it**, even if you had disabled it. |
| `apply_all_pack` | Overwrite every shipped rule and enable each one. Replaces your edits. |

!!! warning "Infrastructure as code that keeps a shipped rule off"
    A `deploy` without `apply_pack`, the daily run and a configuration update never enable a shipped rule you disabled. Only naming it in `apply_pack` or `restore_rules`, or sending `apply_all_pack`, does. If your pipeline switches a shipped rule off on purpose, never name that rule in `apply_pack` and never send `apply_all_pack`.

```bash
limacharlie deception deploy --oid "$OID"
limacharlie deception deploy --apply-pack deception-alert --oid "$OID"
```

The response has `ops` (`started`, `skipped`, `issues`, `rollout` with the round's progress, and `more`, true while the round is not finished), `pack_installed`, `pack_applied`, `not_subscribed`, `drops` and `warnings`. Placement is asynchronous: sensors reply later, and a decoy counts only after its hash is verified. Use `plan`, `list` and `coverage` to follow it.

## list

Paginated list of decoys, ordered by state then id. Test decoys are hidden unless you ask.

| Parameter | Meaning |
| --- | --- |
| `policy`, `sid` | Filters. |
| `template`, `kind` | Only decoys of this template name, or of this kind. |
| `states` | Any of `planned`, `placed`, `verified`, `retired`, `gone`, `failed`. Default: `planned`, `placed`, `verified`. |
| `cause` | Only failed decoys of this cause (below). `states` must then be empty or `failed`. |
| `text` | Only decoys whose path, template, policy, hostname or sensor id contains this text (case-insensitive, at most 128 characters). |
| `summary` | Also count every decoy the filters match, before paging (below). |
| `include_test` | Include test-fire decoys. |
| `include_superseded` | Include earlier failed attempts that a later attempt replaced. |
| `exclude_skipped` | With `states: ["failed"]`, leave out the decoys skipped on purpose, so only faults are listed. |
| `page_token`, `page_size` | Paging. |

```json
{"instances": [{
  "id": "…", "sid": "…", "hostname": "web-01", "policy": "linux-servers", "template": "kubeconfig-backup",
  "kind": "file", "state": "verified", "path": "/root/.kube/config.prod-old",
  "sha256": "…", "layers": ["read", "modify", "delete", "use"], "is_test": false,
  "created_at": "…", "verified_at": "…"}],
 "next_page_token": ""}
```

`hostname` is the sensor's hostname when the decoy was placed; the sensor id is the identity. `reason` explains a `failed`, `retired` or `gone` state. Instance states:

| State | Meaning |
| --- | --- |
| `planned` | Chosen, not yet sent. |
| `placed` | The sensor acknowledged, not yet verified. |
| `verified` | The file's hash matched on the host. This is the state that counts as covered. |
| `retired` | Changed or removed. Never overwritten. |
| `gone` | The sensor is gone. Its secrets keep alerting for a retention period. |
| `failed` | Placement or removal failed. |

The `failed` filter, the `cause` filter and the summary show **current** failures only (see [Failed decoys](decoys.md#failed-decoys)). A failed decoy carries a `cause`: `directory_missing`, `path_in_use`, `directory_appeared`, `placement_not_started`, `task_not_sent`, `helper_refused`, `helper_failed`, `placement_check_failed`, `never_landed`, `timed_out`, `org_inactive` or `other`. `helper_refused` means the sensor refused the placement (its `reason` says why, for example "the sensor refused the placement: the decoy's folder is on a file system decoys are never placed on") and `helper_failed` that the sensor could not finish it; the two codes keep their names from an earlier release, and no helper program is involved. `directory_missing` is a decoy **skipped on purpose**, not a fault: the template's fixed folder (such as `~/.aws`) is not on the host. It has `skipped: true` next to its `cause`.

With `summary: true` the answer adds `summary`: the number of `decoys` and distinct `sensors` the filters match, `failed` and `skipped` (each `{decoys, sensors}`), and `causes` (each with its decoy and sensor counts and one sample reason, largest first). Past 100,000 matching decoys, `capped` is true and the counts are lower bounds.

## list_hosts

Paginated by sensor id: every **targeted** sensor, with a decoy or not, with its hostname, a `status`, its decoys and the last rollout visit. It answers "which of my targeted hosts are not protected". The web app shows it as **Host decoys** > **View: Hosts** and on each sensor's Overview page.

| Parameter | Meaning |
| --- | --- |
| `policy`, `template` | Filters. `template` keeps the sensors that have a decoy of that template. |
| `sid` | One sensor. |
| `status` | Only sensors of this [status](decoys.md#host-status): `protected`, `partial`, `pending`, `failed`, `skipped`, `no_decoy`, `not_reached`, `restricted` or `none`. |
| `text` | Only sensors whose hostname, sensor id, or a decoy's path, template or policy contains this text (case-insensitive). |
| `states` | Default: `planned`, `placed`, `verified`, `failed`. |
| `include_test` | Include test-fire decoys. |
| `include_superseded` | Judge the status over every failed attempt, not only the current ones. |
| `summary` | Also return `summary`: `{hosts, by_status, capped}`, the number of hosts of each status, ignoring the `status` filter. |
| `file_events_unavailable` | Only the targeted hosts whose sensor [can't report file activity](board.md#hosts-that-cant-report-file-activity). The answer then says `file_events_unavailable_exact`: false when the list may not hold all of them. |
| `include_deleted` | Also list the sensors removed from the platform (`deleted`, status `none`) with their gone decoys. Not with `gone` in `states` (`include_deleted_with_gone`). |
| `sort` | `sid` (default): by sensor id. `problems`: `failed`, `partial`, `restricted`, `no_decoy`, `not_reached`, `pending`, `none`, `skipped`, then `protected`, by sensor id within each. No effect with `status` or `sid`. A page token belongs to the order it came from. Another value is refused (`unknown_host_sort`). |
| `page_token`, `page_size` | Paging. |

Each row has the counts per state (`counts.failed` counts faults only, and `skipped` counts the skips), and up to 50 decoys in the same shape as `list` (`more` marks a cut list).

Every row carries `rollout`: `{outcome, detail, code, visited_at, policies}`, what the last rollout round did when it reached the host. `outcome` is `offline`, `blocked` (nothing can be placed on it; `code` is the reason, for example `host_cloud_sensor`, `host_sleeper_mode`, `host_epp_mode`, `sensor_too_old` or `host_only_unavailable_templates`), `inventory` (its inventory was started; decoys follow), `planned`, `nothing_planned` (no room, or no template fits) or `failed` (retried next round). It is the state at that visit, not live.

A host can also carry `warnings`: one `{code: test_not_proven, policy, template, layer, run_id, at}` per path whose latest [self-check](board.md#the-self-check) test ran on this host and produced no detection, and one `{code: decoy_locked, policy, template, path, instance_id, since, at}` per verified decoy on this host that another program has open, so it could not be re-checked since `since` (`at` is the latest check). Such a decoy is still in place and still alerts (see [Sensor requirements for placement](decoys.md#sensor-requirements-for-placement)). A warning never changes the host's `status` or any count. `warnings_incomplete: true` on the answer means some warnings could not be learned this time, so a host with none may still have one.

A targeted sensor the rollout has not reached yet is listed as `not_reached` once it has connected since the last round. One that has not connected since has no row yet (`coverage.sensors.unlisted` counts them).

## verify, rotate and remove

All three act on the decoys named by `instance_ids`, or on the live decoys of a scope: a `sid`, a `policy`, a `template`, or a combination of them (for example every decoy of one template on one host). `template` need not be in your configuration any more, so the decoys of a removed template stay reachable. `rotate` and `remove` refuse to act on the whole organization: one of `instance_ids`, `sid`, `policy` or `template` is required (`scope_required`). A scoped `verify` or `rotate` never includes test decoys; a scoped `remove` does.

Each call handles a bounded batch and answers `more: true` when there is more: send it again to continue. The web app's **All decoys of …** menu on the **Host decoys** tab does this for you.

- **`verify`** checks the hash of each decoy on its host. The daily run also verifies decoys. An offline sensor is not queued: run it again when the sensor is online.
- **`rotate`** retires the decoys and plants replacements with new secrets at new paths, for example after a decoy leaked. A replacement is planted only where the path is free: if a changed file still occupies it, the replacement fails as `path in use`. For decoys on offline sensors, rotate the ones its issues name by `instance_ids` later: running the scoped rotation again would rotate the whole scope again, its new replacements included.
- **`remove`** removes the decoys from their hosts after checking that each file is still the one the extension placed. A file the extension cannot prove is its own is left in place and the instance is retired. A removal for an offline sensor is queued and runs when it connects. While a policy still selects the template, the next rollout round plants a replacement. `policy` may name a policy that was deleted or renamed, while its decoys are still live (see above). For a full cleanup before unsubscribing, use [`uninstall`](operations.md#uninstalling-before-you-unsubscribe).

```bash
limacharlie deception rotate --template kubeconfig-backup --oid "$OID"
```

## test_fire

Fires the test-only decoys of a policy, one run per alert path (for example read, modify and use of a credential file are separate runs), to check that each path reaches a detection. Deletion is not tested. The detection is the synthetic `deception-test` rule: a passing test does not prove that the real-alert rules, cases or your response rules work. See [Test-fire](detections.md#test-fire).

```bash
limacharlie deception test-fire --policy linux-servers --oid "$OID"
```

`test_fire` takes an optional `policy`, or a `drop_id` to fire one token instead (not both). The extension picks the test decoys and their sensors. The response lists the started `runs` (run id, policy, template, layer, deadline), `issues` (each "not tested" outcome with its [note code](#codes-notes), `policy`, `template` and `layer`), and a `pack_check` object with the [rule integrity](decoys.md#rule-integrity) result. When the `deception-test` rule is missing or disabled, nothing is started and `not_run` is `test_rule_off`. A call starts at most 20 runs: call it again to continue, and the daily run walks a large configuration over time. Refused while an uninstall is in progress.

A run is final as soon as its detection comes back, or, when none does, about an hour after it starts. Read the outcome with `list_test_runs` and `coverage`.

## list_test_runs

Read-only, paginated, newest first: the `test_fire` runs of the last 30 days, one per alert path.

| Parameter | Meaning |
| --- | --- |
| `policy`, `template`, `layer` | Filters. `layer` is `read`, `modify`, `delete` or `use`. |
| `state` | `pending` (outcome not recorded yet) or `finished`. Default: both. |
| `page_token`, `page_size` | Paging. |

Each run has `run_id`, `policy`, `template`, `layer`, `instance_id`, `state`, `opened_at`, `deadline` and, for a pending run, `expected_final_at`, or for a finished one `finalized_at`. The `state` is `pending`, `detected` or `not_detected`.

## list_hits

Read-only, paginated, newest first: the hits the extension recorded (kept for 90 days).

| Parameter | Meaning |
| --- | --- |
| `since`, `until` | Unix seconds. `until` is exclusive. |
| `layer`, `template`, `policy`, `sid` | Filters. |
| `classification` | `unknown`, `human-likely`, `automated`, `ai-agent-likely`, `system-likely`, `scanner-likely`, `sanctioned-agent-touched-decoy`, `copied-decoy` or `link-preview-likely` (tokens). |
| `mode` | `live`, `observe` or `context` (the on-host touches a [use-only policy](configuration.md#alert-on-use-only) records without alerting). |
| `event_type` | `deception_hit`, `deception_drop_hit` or `deception_coverage_warning`. Default: every type. `event_types` takes a list instead. |
| `drop_id` | Only the hits of this token. |
| `case_group_key` | Only the hits of one incident: a hit's `case_group_key` (`<sid>:<incident id>`). With `group`, the incident's groups. A value that is not a hit's key is refused (`invalid_case_group_key`). |
| `group` | List hit groups instead of hits: one row per incident on one decoy or token, by layer, event type, classification, mode and source, most recently seen first. The filters select whole groups; `since` and `until` keep the groups that overlap the window. |
| `group_id` | Only the hits of this group (a `group_id` from a grouped listing), newest first. Not with `group` (`invalid_hit_group`). |
| `hit_id` | Only this hit, whatever its type, a test hit included; the other filters are not applied. Not with `group` or `group_id` (`invalid_hit_id`). |
| `include_test` | Include the synthetic hits of `test_fire` runs, which are left out by default. |
| `page_token`, `page_size` | Paging. |

On the first page, `total` counts the matches across every page. It reads at most the newest 10,000 hits (or groups) of the window: `total_capped: true` means it is a lower bound.

With `group`, the answer has `groups` instead of `hits`: each with `group_id`, `count`, `first_seen`, `last_seen`, `latest` (the group's newest hit) and, for a collector group, `request` (the group's most telling request: `api`, `operation`, `model`, `service`, with its `hit_id` and `time`).

A row is the [`deception_hit` event](detections.md#the-deception_hit-event) (or the [token hit](drops.md#what-a-hit-looks-like)): `hit_id`, `event_type`, `time`, `decoy_id`, `kind`, `template`, `policy`, `layer`, `sid`, `hostname`, `on_host`, `classification`, `classification_basis`, `mode`, `platform`, `reader_key`, `synthetic`, `case_group_key`, `source_ip`, `user_agent`, `process` and `details`, plus `drop_id` and `label` on token hits. A listed hit also has:

- `matched`: which of the decoy's secrets was presented (`kind`: `api_key`, `access_key`, `token`, `link`, `hostname`, `username` or `password`, and `vendor` when its style names one, such as `aws` or `github`).
- `request`: what a collector request asked for (`api` `anthropic`, `openai`, `aws` or `mcp`, `operation`, `model`, `service`).
- `related`: up to 5 related hits of the same decoy. On a use, its reads, modifications and deletions in the 24 hours before (`relation: read_before_use`); on one of those, its uses in the 24 hours after (`used_after_read`). Each has `hit_id`, `event_type`, `time`, `relation`, `layer`, `mode`, `on_host`, `hostname`, `reporting_sid`, `source_ip` and `process` (`pid`, `image_path`). Open one with `hit_id`. Empty with `group`. Approved reads are not hits and are not listed: they are [`deception_read_allowed`](configuration.md#every-approved-read-is-recorded) events in your telemetry.

```bash
limacharlie deception list-hits --layer read --mode observe --page-size 50 --oid "$OID"
```

## list_readers

Read-only, paginated by reader: who reads the decoys. It groups the recorded on-host reads and modifications of decoys (not uses, not test hits) of the last `days` days by reader identity (platform, image path, and the code signer on Windows and macOS or the SHA-256 on Linux) and by the policy whose decoys it read. Use it with [observe mode](configuration.md#observe-mode) to build your allowlist.

| Parameter | Meaning |
| --- | --- |
| `days` | The window, ending now: default 30, at most 90. |
| `policy`, `template`, `platform` | Filters. |
| `page_token`, `page_size` | Paging. |

Each row of `readers` has `reader_key`, `policy`, `platform`, `image_path`, `signer` or `file_hash`, the counts `hits`, `observe_hits`, `live_hits`, `context_hits`, `decoys` and `hosts`, `first_seen`, `last_seen`, and:

- `allowed` and `allowed_by`: whether the current allowlist approves the reader for that policy's decoys, and by which entries. An entry that also constrains the user, package or ancestry is marked `conditional`.
- `approvable` and `allowlist_entry`: an entry to paste into `reader_allowlist` as is, when the identity has what one needs; otherwise `not_approvable_reason`. A shared interpreter or an unknown platform is never approvable. A Windows reader whose events name no signer is offered a `match: path` entry, with its `user`, only when the starter list holds that path (see [Windows program paths](configuration.md#windows-program-paths)). A Linux reader is offered a `match: path` entry only when the file event named it, it is not in a container, and the [starter list](configuration.md#starter-list-of-benign-readers) lists a program at exactly that path. A macOS reader is offered one when it is not in a container, the path passes the [macOS rules](configuration.md#macos-program-paths) and the starter list holds that path (compared ignoring case), whichever event named it; a path the rules refuse comes with the reason (`xpcproxy`, for example, is explained), and any other macOS path is yours to write by hand (see [Reader allowlist](configuration.md#reader-allowlist)).
- `library_id`: the starter-list entry this reader is, if any.

The first page also has `unknown_process`: reads whose event named no process, which can never be approved. When the window holds more than 50,000 hits, `window.capped` is true and `window.since` is the oldest hit read.

## coverage

Per template and layer: `active`, `unavailable` with the missing piece, `partial` or `broken` (see [Coverage statuses](decoys.md#coverage-statuses)). This per-template view is organization-level: `active` is not proof that every selected host is covered. Use the host counts below, and `list_hosts`, for that. It also returns:

- `coverage.sensors`: `targeted`, `with_decoys` and `total` (every sensor a decoy can go on), each with an `_exact` flag that is false when the count is a lower bound. With `policy`, the counts are that policy's own, except `total`.
- `coverage.sensors.by_status`: the targeted hosts by [host status](decoys.md#host-status), judged as `list_hosts` judges them. `offline` counts the targeted hosts whose last rollout visit found them offline, and `offline_now` the targeted sensors offline now; both overlap the statuses, so do not add them to them. `unlisted` is the targeted sensors with no host row yet.
- `coverage.sensors.file_events_unavailable`: the targeted hosts whose sensor [can't report file activity](board.md#hosts-that-cant-report-file-activity), with `file_events_unavailable_exact`.
- Per item, `sensors_verified`, `sensors_failed` and `sensors_skipped`, and, with skips, `skipped_platforms`: the skipped sensors by platform, to pick a template whose folder exists on those hosts.
- Per item with a `note`, `note_code` and `note_codes` (one per sentence, in order; see [note codes](#codes-notes)), so a program never parses the sentence.
- `coverage.tag_gaps`: verified decoys on sensors that do not carry the template's tag yet.
- `drops`: one row per token form in use (see [Testing and coverage](drops.md#testing-and-coverage)). A form that is not `active` has a `reason`. A broken or edited rule row has `rule`, the name to pass to [`restore_rules`](#restore_rules).
- `edition`: whether the [free tier limits](../deception.md#free-tier-limits) apply. `edition` is `community` or `standard`, `is_free_tier` says the same as a boolean, and `tier_state` is `current`, `stale` or `unknown` (with `tier_checked_at`). On the free tier, `endpoints` and `drops` each give `limit`, `used` and `used_exact`.
- `sources`: what the organization sends.
- `metering`: the last completed UTC day's `covered_sensors` and `covered_sensors_distinct`, and `active_drops`.
- `coverage.pack_check` and `coverage.pack_issues`: the [rule integrity](decoys.md#rule-integrity) result. Each issue has `edited`: whether restoring the rule would replace a change you made to its content.
- `alert_paths.alerting`: `paths`, the alert paths that raise an alert now; `touch`, the paths whose detection tells a touch apart; and `touch_alerting`, how many of them alert. With `touch_alerting` at 0, only a deletion can still alert.
- `verdict` (organization-wide requests): `state` is `working`, `gaps` or `not_alerting`, and `reasons` the [board's](board.md#one-verdict) reasons that decide it, the same answer as the organization's board row.
- `self_check` (organization-wide requests): the daily test's last run (see [The self-check](board.md#the-self-check)).
- `observing`: the enabled policies in [observe mode](configuration.md#observe-mode) now. Their items say `observe: true` on the read, modify and delete layers. Items of a [use-only policy](configuration.md#alert-on-use-only) say `context_only: true` on those layers.
- An item whose latest test produced no detection while every rule and source it needs is fine keeps its status, with note code `test_not_proven` and `not_proven` (`run_id`, `at`, and when known the host's `sid`, `hostname` and `offline_now`).
- `coverage.time_to_protected_seconds`, per policy: the average time from a sensor's enrollment (or the policy's first decoy, whichever is later) to its first verified decoy, estimated from a sample, when known.

On a very large organization the counts are lower bounds and the item's note says so. An organization-wide `coverage` also refreshes the organization's row on the [Deception board](board.md#the-deception-board).

## rollout_status

Read-only and cheap enough to poll: where the organization's [rollout](operations.md#rollouts) round stands as of its last pass. It takes no parameters and answers `deploy`, the same block `plan` returns: `in_progress` and `rollout` with the round's progress, absent when the organization never had a round.

```bash
limacharlie deception rollout-status --oid "$OID"
```

## restore_rules

Writes the current shipped version of each named shipped detection rule over your organization's copy and enables it: the repair for a shipped rule that is disabled, missing, expired or edited (`coverage`'s `pack_issues`, `plan`'s `pack`). It places nothing; `deploy` with `apply_pack` writes the same and then deploys to the sensors. `rules` (required) names the rules; an unknown name is refused (`unknown_pack_rule`), and the request is refused while an uninstall is in progress. The answer has one row per rule: `name`, `restored`, `enabled`, and `error` and `code` when it was not restored. The CLI command exits 1 unless every rule was restored and reads enabled.

Restoring replaces the whole rule: any change you made to it (its detection, response, scopes, tags or expiry) is lost. Check `edited` in `coverage`'s `pack_issues` (or `rule_edited` on a token form's row) before you restore a rule you may have changed.

```bash
limacharlie deception restore-rules --rule deception-alert --oid "$OID"
```

## list_test_paths

Read-only, paginated: one row per alert path of the enabled policies (and per token form in use) with its latest test result. A path `test_fire` tests is `passed`, `rule_off` (its test passed but its shipped alert rule is missing or disabled), `test_rule_off` (the `deception-test` rule was off), `failed` or `untested`; an untested row says why with its [note code](#codes-notes). A path no test covers is `not_testable` with its code (`layer_has_no_test`, `path_not_testable` or `path_unavailable_in_release`). Filters: `policy`, `template`, `state` (any of the states, or `testable` for all but `not_testable`).

The answer also has `counts` (the paths by state), `last_result_at`, `oldest_pass_at`, and `proven` with `not_proven`, the first reason that applies: `nothing_testable`, `test_failing`, `alert_rule_off`, `test_rule_off`, `results_unread`, `untested` or `results_old`. Proven means every testable path passed within 48 hours, with its alert rule and the test rule on. This is a troubleshooting answer for the [self-check](board.md#the-self-check): no board status or verdict depends on it.

- A row of code `test_no_sensor_with_inventory` has `blockers`: the sensors the test looked at, counted by why none can take the test decoy (`offline`, `no_inventory`, `restricted`, `directory_missing`, `refused`, `no_decoy`, `other`).
- A `failed` row has `last_result.sid` and `last_result.hostname`: the sensor the latest test ran on, when still known.
- A row whose shipped alert rule is missing or disabled has `alert_rule_ok: false` and `alert_rule`, the rule's name. Fix it with [`restore_rules`](#restore_rules).
- `last_run`: the latest test fire that started runs, with `at` and `trigger` (`daily` or `manual`). `next_daily_test_at`: when the daily run is expected to test again.

```bash
limacharlie deception list-test-paths --state failed --oid "$OID"
```

## draft_drop_document

Read-only: the content a [document token](drops.md) would be generated with, as `create_drop` would generate it (a library template of the format, picked at random each call, filled from your organization's vocabulary). It takes `format` (`docx` or `svg`, required) and an optional `document` whose fields are checked as `create_drop` checks them and kept. The answer is `document` with `file_name`, `title`, `lines`, `link_text` and `author`. The web app fills its create form with it.

```bash
limacharlie deception drops draft-document --format docx --oid "$OID"
```

## list_kinds

Every decoy kind with its settings version and JSON schema, plus `library` (the default templates), `library_alerts` and `template_alerts` (per library template and per template of yours, whether it raises a read alert and a use alert, and what triggers each), `benign_readers` (the [starter list of benign readers](configuration.md#starter-list-of-benign-readers)) and the record `schema_version`. Use it to write a valid template for a kind you have not used, including from an AI agent.

When copying a complete entry from `library` into `templates`, omit `recommended`. It marks a suggested starter template in the library. The configuration rejects it as an unknown field. **Add from library** in the web app handles this for you.

## uninstall_status

Read-only view of the [uninstall](operations.md#uninstalling-before-you-unsubscribe): it never starts, advances or cancels anything, and takes no parameters. It answers with `state` (`not_started`, `removing_decoys`, `removing_rules`, `done`, `cancelled` or `engine_unavailable`), `safe_to_unsubscribe`, a `message`, the `decoys` counts, `rules_kept`, `leftovers`, `tags_left`, `started_at` and, once done, `finished_at`.
