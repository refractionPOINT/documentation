# Azure Storage Blob

Output events and detections to a Blob Container in Azure Storage Blobs.

- `secret_key`: the secret access key for the Blob Container.
- `blob_container`: the name of the Blob Container to upload to.
- `account_name`: the account name used to authenticate in Azure.
- `dir`: (optional) the folder in the container to write the files to, for example `limacharlie/events`.
- `endpoint_url`: (optional) a custom endpoint URL. Defaults to `https://<account_name>.blob.core.windows.net/`.
- `sec_per_file`: the number of seconds after which a file is cut and uploaded (default 120, maximum 3600).
- `is_compression`: if set to "true", data will be gzipped before upload.
- `is_indexing`: if set to "true", files are written under a time-based directory structure (`year/month/day/hour/`) instead of flat files with random names.
- `is_no_sharding`: with `is_indexing`, do not add a shard directory at the root of the files generated.
- `is_json_list`: if set to "true", each file is a JSON list instead of newline-separated JSON.

Example:

```text
blob_container: testlcdatabucket
account_name: lctestdata
secret_key: dkndsgnlngfdlgfd
```

## Related articles

- [Azure Kubernetes Service (AKS)](../../../2-sensors-deployment/adapters/types/azure/kubernetes-service.md)
- [Azure Monitor](../../../2-sensors-deployment/adapters/types/azure/monitor.md)
- [Azure Network Security Group](../../../2-sensors-deployment/adapters/types/azure/network-security-group.md)
- [Azure SQL Audit Logs](../../../2-sensors-deployment/adapters/types/azure/sql-audit-logs.md)
- [Azure Event Hub](../../../2-sensors-deployment/adapters/types/azure-event-hub.md)
- [Microsoft Entra ID](../../../2-sensors-deployment/adapters/types/microsoft-entra-id.md)
- [Azure](../../extensions/cloud-cli/azure.md)
- [Elastic](elastic.md)
