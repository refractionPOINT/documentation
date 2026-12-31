# ConnectWise PSA

[ConnectWise PSA](https://www.connectwise.com/platform/psa) (formerly ConnectWise Manage) is a professional services automation platform used by MSPs for ticketing, time tracking and asset management.

With the ConnectWise extension, D&R rules, AI agents and people can work with the tickets, notes, time entries and configurations (assets) of your ConnectWise server. It can also mirror LimaCharlie Cases to tickets.

## Setup

### 1. Create an API member in ConnectWise

In ConnectWise, open **System → Members → API Members** and create an API member for LimaCharlie:

- Give it a security role that allows only what you want LimaCharlie to do. The role decides what the extension can read and change.
- On its **API Keys** tab, create a key. Copy the **public key** and the **private key**. ConnectWise shows the private key only once.

Use this member only for LimaCharlie. [Case mirroring](#case-mirroring) needs to tell its changes from those of your staff.

### 2. Get a ConnectWise client ID

ConnectWise requires a client ID on every API request. It names the integration and is not a secret. Sign in at [developer.connectwise.com/ClientID](https://developer.connectwise.com/ClientID), register an integration and copy its client ID.

### 3. Subscribe to the extension

Subscribe to `ext-connectwise` from the LimaCharlie **Marketplace** (Extensions → Add-Ons).

### 4. Store the private key

In **Secrets Manager**, create a secret (for example `connectwise-private-key`) with the private key as its value.

### 5. Configure the extension

In **Extensions → ext-connectwise → Configuration**, fill in:

| Field | Required | Value |
| --- | --- | --- |
| `instance_url` | yes | The address of your ConnectWise server. For ConnectWise's cloud, the API host of your region, such as `api-na.myconnectwise.net`. For your own server, its host name. It must be reachable from the internet over https. |
| `company_id` | yes | The company ID you type on the ConnectWise login page. It is your own company, not one of your customers. |
| `public_key` | yes | The public key from step 1. |
| `private_key` | yes | A reference to the secret from step 4, such as `hive://secret/connectwise-private-key`. |
| `client_id` | yes | The client ID from step 2. |
| `default_company` | no | The customer company for new tickets that do not name one. |
| `default_board` | no | The service board for new tickets that do not name one. |
| `default_priority` | no | The priority for new tickets that do not name one. |

The fields for mirrored cases are described under [Case mirroring](#case-mirroring).

To check the setup, run the `list_boards` action. It changes nothing.

## Names and ids

You can give a company, board, status, type, priority, configuration type or work type by its exact name or by its numeric id. A company can also be given by its identifier. A member is given by identifier or id. If a name matches nothing, or more than one record, the action fails and changes nothing.

Each board has its own statuses and types. `list_board_statuses` and `list_board_types` show them.

All ids in the answers are text, such as `"12345"`.

## Actions

### `create_ticket`

Create a service ticket.

| Field | Type | Notes |
| --- | --- | --- |
| `summary` | string | **Required.** The title. ConnectWise allows 100 characters; a longer text is cut. |
| `description` | string | The first text in the ticket's discussion. **Your customer can read it.** |
| `internal_note` | string | A first internal note, for your staff only. |
| `company` | string | The customer company. Without it, `default_company` is used. |
| `board` | string | The service board. Without it, `default_board` is used, or ConnectWise chooses. |
| `status` | string | The status. |
| `type` | string | The ticket type. |
| `priority` | string | The priority. Without it, `default_priority` is used, or ConnectWise chooses. |
| `owner` | string | The member who owns the ticket. |
| `external_reference` | string | A text that identifies what the ticket is about, such as the id of a detection. See [Avoiding duplicate tickets](#avoiding-duplicate-tickets). |
| `extra` | object | More fields, with the names of the ConnectWise API. They replace the values of the other parameters. |

Returns `created`, `ticket_id` and `ticket`.

### `update_ticket`

Change fields of a ticket, and add a note if you give one. Only the fields you give are changed.

| Field | Type | Notes |
| --- | --- | --- |
| `ticket_id` | string | **Required.** The number of the ticket. |
| `summary`, `company`, `board`, `status`, `type`, `priority`, `owner`, `external_reference`, `extra` | | As in `create_ticket`, without the defaults. |
| `note` | string | A note to add after the change. |
| `note_customer_visible` | bool | If `true`, your customer can read the note. Default `false`. |
| `notify` | bool | If `true`, ConnectWise sends the notifications that are set up for a new note. |

### `get_ticket`

Get one ticket. Give `ticket_id` or `external_reference`.

| Field | Type | Notes |
| --- | --- | --- |
| `ticket_id` | string | The number of the ticket. A number that does not exist is an error. |
| `external_reference` | string | The reference given when the ticket was created. The answer has `found` (`true` or `false`). |
| `include_notes` | bool | If `true`, also return the 100 newest notes. |

### `search_tickets`

List the tickets that match all the filters you give, newest first.

| Field | Type | Notes |
| --- | --- | --- |
| `company`, `board`, `status`, `priority`, `owner` | string | Only tickets with this value. |
| `closed` | bool | `true` for closed tickets only, `false` for open tickets only. |
| `summary_contains` | string | Only tickets with this text in the title. |
| `updated_since` | string | Only tickets changed at or after this time (UTC), such as `2026-01-02T03:04:05Z`. |
| `conditions` | string | A filter in ConnectWise's own language, used instead of the filters above. |
| `order_by` | string | The field to sort by, such as `id desc`. |
| `fields` | string | Only return these fields, separated by commas. |
| `page`, `page_size` | int | Which page (from `1`), and how many tickets on it (default `25`, at most `200`). If `has_more` is `true` in the answer, ask for the next page. |

!!! warning
    Do not put text from an untrusted source, such as event data, into `conditions`. It can change the filter. The other filters are safe for that.

### `add_note`

Add a note to a ticket.

| Field | Type | Notes |
| --- | --- | --- |
| `ticket_id` | string | **Required.** The number of the ticket. |
| `note` | string | **Required.** The text. |
| `customer_visible` | bool | If `true`, the note goes to the discussion, which your customer can read. Default `false`: an internal note. |
| `notify` | bool | If `true`, ConnectWise sends the notifications that are set up for a new note. Default `false`. |

### `add_time_entry`

Record time worked on a ticket.

| Field | Type | Notes |
| --- | --- | --- |
| `ticket_id` | string | **Required.** The number of the ticket. |
| `hours` | string | **Required.** How long the work took, such as `0.25`. Above 0 and up to 24. |
| `start` | string | When the work started (UTC). Without it, the work is taken to end now. |
| `notes` | string | What was done. Your customer may see it, for example on an invoice. |
| `internal_notes` | string | Notes for your staff only. |
| `member` | string | Who did the work. Without it, ConnectWise uses the API member. |
| `work_type` | string | The work type. |
| `billable` | enum | `Billable`, `DoNotBill`, `NoCharge` or `NoDefault`. Without it, ConnectWise decides from the agreement and work type. |
| `is_project_ticket` | bool | Set to `true` if the ticket belongs to a project. |
| `extra` | object | More fields of the time entry. |

### `link_configuration`

Link a configuration (ConnectWise's word for an asset, such as a computer) to a ticket.

| Field | Type | Notes |
| --- | --- | --- |
| `ticket_id` | string | **Required.** The number of the ticket. |
| `hostname` | string | The name of the configuration. It is searched among the configurations of the ticket's company, by exact name. |
| `configuration_id` | string | The id of the configuration, instead of `hostname`. |
| `create_if_missing` | bool | If `true`, create the configuration when the company has none with this name. Default `false`. |
| `configuration_type` | string | The type of a configuration that is created. Required to create one. |
| `extra` | object | More fields of a configuration that is created. |

### Lookups

| Action | Returns |
| --- | --- |
| `lookup_company` | Customer companies, by a part of their name or identifier. |
| `lookup_member` | Members (ConnectWise users), by a part of their identifier. |
| `list_boards` | The service boards. |
| `list_board_statuses` | The statuses of one `board`. |
| `list_board_types` | The ticket types of one `board`. |
| `list_priorities` | The priorities. |

Each one accepts `name` (a part of the name), `include_inactive`, `page` and `page_size`. Without `board`, `list_board_statuses` and `list_board_types` use `default_board`.

### Any other record

These actions reach any path of the ConnectWise PSA REST API that has no action of its own.

| Action | What it does |
| --- | --- |
| `api_get` | Read from `path`, such as `/company/contacts`. Optional: `conditions`, `child_conditions`, `custom_field_conditions`, `order_by`, `fields`, `page`, `page_size`. |
| `api_create` | Send the new record `body` to `path`. |
| `api_update` | Change the record at `path`. Give `fields` with new values, or `operations` (JSON Patch: `add`, `replace`, `remove`). |

The warning about `conditions` above also applies to `api_get`.

## Avoiding duplicate tickets

Give `create_ticket` an `external_reference`, such as the id of the detection. If a ticket with that reference exists, it is returned with `created: false`, and no second ticket is made. This matters because a request can be sent again after a lost connection.

- A reference has letters, digits, spaces and `. _ : / # @ + = -`, at most 100 characters.
- Two requests with the same reference at the very same moment can still both create a ticket. Later requests all use the older one.
- Notes, time entries and records made with `api_create` have no such reference. If the connection is lost after one was sent, the error says that the outcome is unknown. Check in ConnectWise before you send it again.

## Case mirroring

`mirror_case` creates a ticket for a LimaCharlie Case, or updates the one that exists. `pull_ticket_changes` reads what your staff changed on those tickets. The extension stores nothing itself: the ticket's external reference holds the case id, as `<reference_label>:<case id>`.

These configuration fields control it:

| Field | Value |
| --- | --- |
| `reference_label` | The label in the external reference. Give each organization that shares a ConnectWise server its own label, so that each one reads only its own tickets. If you change it, the link to existing tickets is lost. Default `LimaCharlie`. |
| `integration_user` | The name ConnectWise shows as "updated by" for changes made with this API key. `pull_ticket_changes` leaves those changes out. |
| `mirror_subject_prefix` | The start of the summary of mirrored tickets. Default `LimaCharlie Case`. |
| `mirror_status_map` | Which ticket status each case status becomes, such as `{"new": "New", "in_progress": "In Progress", "resolved": "Completed", "closed": "Closed"}`. Used in both directions. |
| `mirror_priority_map` | Which ticket priority each case severity becomes, such as `{"critical": "Priority 1 - Critical"}`. The severities are `critical`, `high`, `medium`, `low` and `info`. |
| `mirror_customer_visible` | If `true`, your customer can read the text and conclusion of mirrored cases. By default they are internal notes. |

Every ConnectWise server names its own statuses and priorities, so there is no default mapping. A case status or severity that is not in the map leaves the ticket's status or priority as it is.

### `mirror_case`

| Field | Type | Notes |
| --- | --- | --- |
| `case_id` | string | **Required.** The id of the case. |
| `case_number` | int | The number of the case, shown in the ticket's summary. |
| `status` | enum | `new`, `in_progress`, `resolved` or `closed`. |
| `severity` | enum | `critical`, `high`, `medium`, `low` or `info`. |
| `classification` | string | Such as `true_positive`. |
| `summary` | string | The first line becomes the ticket's summary. The whole text goes into a note when the ticket is created. |
| `conclusion` | string | Added to the ticket as a note, once. |
| `assignees`, `tags` | list of string | Listed in the note. |
| `company`, `board` | string | For a new ticket. Without them, the defaults of the configuration are used. |
| `sync_note` | string | An internal note, added each time it is given. |
| `extra` | object | More fields of the ticket. |

Returns `created`, `updated`, `ticket_id` and `ticket`. If a note could not be added, the answer has `warnings`.

### `pull_ticket_changes`

| Field | Type | Notes |
| --- | --- | --- |
| `since` | string | Only changes at or after this time (UTC), oldest first. Leave it empty the first time: you get the latest changes, newest first, and a `watermark` to start from. |
| `limit` | int | How many changed tickets to read. Default `100`, at most `200`. |
| `include_own_changes` | bool | If `true`, also return changes made by `integration_user`. |

Call it on a schedule and pass the last `watermark` as `since`. If `has_more` is `true`, call again right away. The time is inclusive, so the same change can come twice: compare `ticket_id` and `updated_at`.

Each change has `case_id` and `case_status`. `case_status` is empty when `mirror_status_map` does not list the ticket's status.

## Detection & Response

This response opens one ticket per detection. Use it in a rule with `target: detection`, where the detection's name (`.cat`) and id (`.detect_id`) are available:

```yaml
- action: extension request
  extension action: create_ticket
  extension name: ext-connectwise
  extension request:
    summary: '{{ .cat }} - {{ .routing.hostname }}'
    internal_note: '{{ .event }}'
    company: '{{ "AcmeCorp" }}'
    board: '{{ "Help Desk" }}'
    external_reference: '{{ .detect_id }}'
```

> **Wrap literal strings in `{{ "..." }}`.**
> Values under `extension request` are evaluated as templates. A bare string without `{{ }}` is interpreted as a [gjson](https://github.com/tidwall/gjson) path against the event and, if it doesn't resolve, the key is silently dropped from the payload. See [Writing the request values](../../../8-reference/response-actions.md#writing-the-request-values).

A rule does not see the answer of an `extension request`, so the number of the new ticket is not available to a later action in the same rule. To do several steps (open a ticket, link a configuration, add a note), use a [Playbook](../limacharlie/playbook.md) or an AI agent.

## Notes

- ConnectWise servers with a private address cannot be used: the extension only connects to public addresses.
- An answer from ConnectWise can be at most 10 MB, and a page at most 200 records.
