# Config Hive: Yara

## Format

A yara record in `hive` has a very basic format:

```json
{
    "rule": "data"
}
```

The `data` portion of the records in this hive must have a single key called `rule` who's value will be the yara rule content used by various LimaCharlie components.

A single rule record can contain a series of actual Yara rule, like this: <https://github.com/Yara-Rules/rules/blob/master/malware/APT_APT1.yar>

## Permissions

The `yara` hive requires the following permissions for the various operations:

- `yara.get`
- `yara.set`
- `yara.del`
- `yara.get.mtd`
- `yara.set.mtd`

## Usage

Yara rules can be create in the `yara` Hive. Those rules will then be available, either through the `ext-yara` Extension, or directly using the `yara_scan` command directly using the reference `hive://yara/your-rule-name`.

## Programmatic Management

!!! info "Prerequisites"
    All API and SDK examples require an API key with the appropriate permissions. See [API Keys](../access/api-keys.md) for setup instructions.

YARA sources stored in the `yara` hive are managed like any other hive record: with the Hive API, the generic `limacharlie hive` commands, or the hive clients of the Python and Go SDKs.

### List YARA Sources

=== "REST API"

    ```bash
    curl -s -X GET \
      "https://api.limacharlie.io/v1/hive/yara/YOUR_OID" \
      -H "Authorization: Bearer $LC_JWT"
    ```

=== "Python"

    ```python
    from limacharlie.client import Client
    from limacharlie.sdk.organization import Organization
    from limacharlie.sdk.hive import Hive

    client = Client(oid="YOUR_OID", api_key="YOUR_API_KEY")
    org = Organization(client)
    hive = Hive(org, "yara")
    records = hive.list()
    for name, record in records.items():
        print(name, record.data)
    ```

=== "Go"

    ```go
    package main

    import (
        "fmt"
        limacharlie "github.com/refractionPOINT/go-limacharlie/limacharlie"
    )

    func main() {
        client, _ := limacharlie.NewClient(limacharlie.ClientOptions{
            OID:    "YOUR_OID",
            APIKey: "YOUR_API_KEY",
        }, nil)
        org, _ := limacharlie.NewOrganization(client)

        hc := limacharlie.NewHiveClient(org)

        records, _ := hc.List(limacharlie.HiveArgs{
            HiveName:     "yara",
            PartitionKey: "YOUR_OID",
        })
        for name, record := range records {
            fmt.Println(name, record.Data["rule"])
        }
    }
    ```

=== "CLI"

    ```bash
    limacharlie hive list --hive-name yara
    ```

### Get a YARA Source

=== "REST API"

    ```bash
    curl -s -X GET \
      "https://api.limacharlie.io/v1/hive/yara/YOUR_OID/my-rule/data" \
      -H "Authorization: Bearer $LC_JWT"
    ```

=== "Python"

    ```python
    from limacharlie.client import Client
    from limacharlie.sdk.organization import Organization
    from limacharlie.sdk.hive import Hive

    client = Client(oid="YOUR_OID", api_key="YOUR_API_KEY")
    org = Organization(client)
    hive = Hive(org, "yara")
    record = hive.get("my-rule")
    print(record.data)
    ```

=== "Go"

    ```go
    package main

    import (
        "fmt"
        limacharlie "github.com/refractionPOINT/go-limacharlie/limacharlie"
    )

    func main() {
        client, _ := limacharlie.NewClient(limacharlie.ClientOptions{
            OID:    "YOUR_OID",
            APIKey: "YOUR_API_KEY",
        }, nil)
        org, _ := limacharlie.NewOrganization(client)

        hc := limacharlie.NewHiveClient(org)

        record, _ := hc.Get(limacharlie.HiveArgs{
            HiveName:     "yara",
            PartitionKey: "YOUR_OID",
            Key:          "my-rule",
        })
        fmt.Println(record.Data["rule"])
    }
    ```

=== "CLI"

    ```bash
    limacharlie hive get --hive-name yara --key my-rule
    ```

### Create / Update a YARA Source

The data payload uses a `rule` key containing the YARA rule content.

=== "REST API"

    ```bash
    curl -s -X POST \
      "https://api.limacharlie.io/v1/hive/yara/YOUR_OID/my-rule/data" \
      -H "Authorization: Bearer $LC_JWT" \
      --data-urlencode 'data={"rule":"rule ExampleRule { strings: $s = \"suspicious\" condition: $s }"}' \
      -d 'usr_mtd={"enabled":true}'
    ```

=== "Python"

    ```python
    from limacharlie.client import Client
    from limacharlie.sdk.organization import Organization
    from limacharlie.sdk.hive import Hive, HiveRecord

    client = Client(oid="YOUR_OID", api_key="YOUR_API_KEY")
    org = Organization(client)
    hive = Hive(org, "yara")

    yara_content = """
    rule ExampleRule {
        strings:
            $s = "suspicious"
        condition:
            $s
    }
    """
    # New hive records are disabled by default — pass enabled=True so
    # the rule is picked up by YARA scans.
    record = HiveRecord("my-rule", data={"rule": yara_content}, enabled=True)
    hive.set(record)
    ```

=== "Go"

    ```go
    package main

    import (
        limacharlie "github.com/refractionPOINT/go-limacharlie/limacharlie"
    )

    func main() {
        client, _ := limacharlie.NewClient(limacharlie.ClientOptions{
            OID:    "YOUR_OID",
            APIKey: "YOUR_API_KEY",
        }, nil)
        org, _ := limacharlie.NewOrganization(client)

        yaraContent := `rule ExampleRule {
        strings:
            $s = "suspicious"
        condition:
            $s
    }`
        enabled := true
        hc := limacharlie.NewHiveClient(org)
        hc.Add(limacharlie.HiveArgs{
            HiveName:     "yara",
            PartitionKey: "YOUR_OID",
            Key:          "my-rule",
            Data:         limacharlie.Dict{"rule": yaraContent},
            Enabled:      &enabled,
        })
    }
    ```

=== "CLI"

    ```bash
    limacharlie hive set --hive-name yara --key my-rule \
      --input-file rule.yaml --enabled
    ```

    Where `rule.yaml` contains your YARA rule under `data.rule`:

    ```yaml
    data:
      rule: |
        rule ExampleRule {
            strings:
                $s = "suspicious"
            condition:
                $s
        }
    ```

### Delete a YARA Source

=== "REST API"

    ```bash
    curl -s -X DELETE \
      "https://api.limacharlie.io/v1/hive/yara/YOUR_OID/my-rule" \
      -H "Authorization: Bearer $LC_JWT"
    ```

=== "Python"

    ```python
    from limacharlie.client import Client
    from limacharlie.sdk.organization import Organization
    from limacharlie.sdk.hive import Hive

    client = Client(oid="YOUR_OID", api_key="YOUR_API_KEY")
    org = Organization(client)
    hive = Hive(org, "yara")
    hive.delete("my-rule")
    ```

=== "Go"

    ```go
    package main

    import (
        limacharlie "github.com/refractionPOINT/go-limacharlie/limacharlie"
    )

    func main() {
        client, _ := limacharlie.NewClient(limacharlie.ClientOptions{
            OID:    "YOUR_OID",
            APIKey: "YOUR_API_KEY",
        }, nil)
        org, _ := limacharlie.NewOrganization(client)

        hc := limacharlie.NewHiveClient(org)

        hc.Remove(limacharlie.HiveArgs{
            HiveName:     "yara",
            PartitionKey: "YOUR_OID",
            Key:          "my-rule",
        })
    }
    ```

=== "CLI"

    ```bash
    limacharlie hive delete --hive-name yara --key my-rule --confirm
    ```

## Example

Let's create a new Yara rule using the LimaCharlie CLI in a terminal.
First, create a `rule.yaml` file that holds the record, with your Yara rule under `data.rule`:

```yaml
data:
  rule: |
    rule ExampleRule {
        strings:
            $s = "suspicious"
        condition:
            $s
    }
```

Load the rule in the LimaCharlie Hive via the CLI:

```bash
limacharlie hive set --hive-name yara --key my-rule --input-file rule.yaml --enabled
```

You should get a confirmation that the rule was created, including metadata of the rule associated OID:

```json
{
  "guid": "d88826b7-d583-4bcc-b7d3-4f450a12e1be",
  "hive": {
    "name": "yara",
    "partition": "8cbe27f4-aaaa-bbbb-cccc-138cd51389cd"
  },
  "name": "my-rule"
}
```

Next, assuming you want to issue a scan command directly to a Sensor (via the Console or a rule):

```text
yara_scan hive://yara/my-rule
```
