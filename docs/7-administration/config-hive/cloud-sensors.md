# Config Hive: Cloud Sensors

## Format

## Permissions

- `cloudsensor.get`
- `cloudsensor.set`
- `cloudsensor.del`
- `cloudsensor.get.mtd`
- `cloudsensor.set.mtd`

## Command-Line Usage

Cloud sensors can be managed from the command line with `limacharlie cloud-adapter`, or with the generic `limacharlie hive` commands and `--hive-name cloud_sensor`:

```bash
limacharlie cloud-adapter list
limacharlie cloud-adapter get --key my-cloud-sensor
limacharlie cloud-adapter set --key my-cloud-sensor --input-file cloud-sensor.yaml --enabled
limacharlie cloud-adapter delete --key my-cloud-sensor --confirm

# The same list with the generic hive command:
limacharlie hive list --hive-name cloud_sensor
```

## Usage

## Example

```json
{
    "sensor_type": "webhook",
    "webhook": {
        "client_options": {
            "hostname": "test-webhook",
            "identity": {
                "installation_key": "3bc13b74-0d27-4633-9773-62293bf940a7",
                "oid": "aecec56a-046c-4078-bc08-8ebdc84dcad5"
            },
            "platform": "json",
            "sensor_seed_key": "test-webhook"
        },
        "secret": "super-secret-hook"
    }
}
```
