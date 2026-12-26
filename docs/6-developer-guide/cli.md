# CLI Extension

The `limacharlie-cli` extension allows you to run [LimaCharlie CLI commands](sdk-overview.md) from within D&R rule response actions. This is useful for automating changes (tagging sensors, managing Hive records, etc.) in response to detections.

!!! note
    This page documents the `limacharlie-cli` **extension** for use in D&R rules. For the CLI tool itself, see the [Command Line Interface](sdk-overview.md) page.

## Usage

Trigger a CLI command as a D&R rule response action using `extension request`:

```yaml
- action: extension request
  extension action: run
  extension name: limacharlie-cli
  extension request:
    command_line: '{{ "sensors --selector \"plat == windows\"" }}'
    credentials: '{{ "hive://secret/secret-name" }}'
```

Field descriptions:

- `command_line`: the CLI command to execute, without the leading `limacharlie`.
- `command_tokens`: the same command as a list of arguments. Use it instead of `command_line` when an argument can contain spaces or quotes, such as a value taken from the event.
- `credentials`: a reference to stored credentials in the [secrets manager](../7-administration/config-hive/secrets.md), used to authenticate the CLI command. The secret holds `ORG_ID/API_KEY`, or `ORG_ID/API_KEY/USER_ID` for a user API key.

The extension runs version 4 of the CLI, so use the [v4 syntax](sdks/python-sdk-v4.md). The command must start with one of `replay`, `query`, `configs`, `spotcheck`, `detections`, `events`, `audit`, `hive`, `create_org`, `schema`, `mass-tag` or `sensors`. A request cannot attach files, so commands that read a local file, such as `configs push`, cannot be used.
