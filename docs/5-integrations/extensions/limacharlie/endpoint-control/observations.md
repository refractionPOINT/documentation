# Observations

Observations sum up what sensors reported about **programs**: one row for each program in the whole organization, with the machines it was seen on and the policies that blocked it or would have. Use them to find what to allow before you enforce. Connections aren't part of it. For those, read the [network events](network.md#read-what-would-be-blocked).

You find them in the console under **Sensors > Endpoint Control**, and with the CLI:

```bash
limacharlie endpoint-control status
limacharlie endpoint-control observations summary
limacharlie endpoint-control observations list --status new --sort-by hosts
```

`status` says whether the events that feed the list are collected. If its `state` isn't `ok`, `detail` says what to do.

A program is in the list when a sensor blocked it, would have blocked it, or found it running when a policy arrived. It leaves the list after 30 days without a report. Its status and note come back with it.

Some things to know about the numbers:

- Repeated reports of a program on the same machine are sampled. Use the counts to compare programs, and not as totals.
- Machines with an `acl:` tag are left out, because everyone who can read Observations would see their names. Look at their events before you enforce.
- Unsubscribing from the extension deletes the observations of the organization.

## What would enforcing break

```bash
limacharlie endpoint-control readiness --policy workstations
```

It lists the programs that need attention if you enforced the policy now, the machines they run on, and at least how many blocks a day to expect.

## Look at one program

```bash
limacharlie endpoint-control observations get --app-id "$APP_ID"
limacharlie endpoint-control observations hosts --app-id "$APP_ID"
limacharlie endpoint-control signers --prefix example
```

The `app_id` is in the list. `signers` lists the signers that were seen, spelled as a rule needs them.

## Allow what belongs there

First see which rules would be written:

```bash
limacharlie endpoint-control observations allow --app-id "$APP_ID" --dry-run
```

The plan shows each rule, what it covers, and which programs it leaves out and why. Then write them, with the `plan_digest` from the dry run:

```bash
limacharlie endpoint-control observations allow --app-id "$APP_ID" \
  --plan-digest "$PLAN_DIGEST" --confirm
```

If something changed since the dry run, nothing is written. The result is ordinary `endpoint_control_rule` records, which you can change like any other.

**How the program is named** depends on where it was seen:

| Seen on | The rule names it by |
| --- | --- |
| Windows, macOS | Its `signer` if the signature is valid, else `signing_id` or `signer_root`. An unsigned program by `sha256`. Without a hash too, by `path`, if ordinary users can't write there. |
| Linux | Its `path` if only root can write there, else `sha256`. See [Observations on Linux](linux.md#observations-on-linux). |
| Linux and another platform | Its `sha256`. |

To choose yourself, add `--override "$APP_ID=path"`. A path that ordinary users can write to is refused.

**Which policies the rule is for:** `--scope observed` (the default) names the policies under which the program was seen. `--scope all` is for every policy. `--scope policies --scope-policy workstations` names them. Use the last one after [install mode](lockdown.md#install-mode).

Rules that trust a whole signer or certificate, and trusted installers (`--installer "$APP_ID=signer"`), also need `--confirm-broad`.

## Sort the rest

Each program is `new`, `ignored`, `pending` or `allowed`:

```bash
limacharlie endpoint-control observations set-status --to ignored \
  --app-id "$APP_ID" --note "Used once by the vendor"
limacharlie endpoint-control observations set-status --to pending \
  --all-matching --status new --signer "Example Corp"
```

`ignored` only hides it from your work. It doesn't allow the program.

## From the API

The commands send requests to the `ext-app-control` extension. You can send them yourself, for example with `limacharlie extension request --name ext-app-control --action list_observations --impersonate`. Except for `get_status`, they run with your own permissions, so they need `--impersonate`. All of them need `ext.request`.

| Request | Also needs | Parameters |
| --- | --- | --- |
| `get_status` | | none |
| `list_observations` | `app_control.get` | `filters`, `sort_by` (`last_seen`, `first_seen`, `hosts`, `executions`, `name`), `sort_asc`, `limit` (at most 200), `cursor` |
| `get_observation` | `app_control.get` | `app_id` |
| `list_observation_hosts` | `app_control.get` | `app_id`, `policy`, `hostname_prefix`, `limit`, `cursor` |
| `get_observation_summary` | `app_control.get` | none |
| `get_readiness` | `app_control.get` | `policy` |
| `list_signers` | `app_control.get` | `prefix`, `limit`, `cursor` |
| `set_observation_status` | `app_control.set` | `selection`, `status`, `note`, `cursor`. Call it again with `next_cursor` until there is none. |
| `allow_observations` | `app_control.set` | `selection`, `scope`, `dry_run`, `confirm_broad`, `installers`, `overrides`, `plan_digest` |

- `filters` has `status`, `disposition` (`would_block`, `enforced`, `resident`, `terminated`), `platform`, `policy`, `signer`, `signature_status`, `vendor_trusted`, `denied_by_rule`, `first_seen_from`, `first_seen_to`, `last_seen_from`, `last_seen_to` (in milliseconds) and `search`.
- `selection` is `{"app_ids": [...]}` with at most 500 ids, or `{"filter": {...}, "exclude_ids": [...]}`. One `allow_observations` takes at most 5,000 programs.
- `scope` is `{"mode": "observed"}`, `{"mode": "all"}` or `{"mode": "policies", "policies": [...]}`.

## See also

- [Programs](programs.md)
- [Rules](rules.md)
