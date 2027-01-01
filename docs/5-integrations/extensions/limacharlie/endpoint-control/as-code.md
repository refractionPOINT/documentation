# Policies and rules as code

Policies and rules are [Config Hive](../../../../7-administration/config-hive/index.md) records, so you can keep them in Git and send the same ones to every organization. This page has what is special about them. How to set up a repository is in [Git Sync](../git-sync.md).

--8<-- "includes/endpoint-control-convert-first.md"

## The file

```yaml
version: 3
hives:
  endpoint_control_policy:
    workstations:
      data:
        priority: 100
        tags: [workstations]
        programs: {mode: audit, default: block}
        network: {mode: audit, inbound: allow, outbound: allow}
      usr_mtd:
        enabled: true
        comment: Everything reports, nothing is blocked yet
  endpoint_control_rule:
    example-corp:
      data:
        apps:
          - signer: 'C=US, S=California, L=San Francisco, O=Example Corp, CN=Example Corp'
        run: allow
        policies: [workstations]
      usr_mtd:
        enabled: true
    block-listed:
      data:
        apps: any
        network:
          block:
            - remote: [{lookup: blocked-destinations}]
      usr_mtd:
        enabled: true
```

!!! warning "Always write `enabled: true`"
    A record without `usr_mtd: {enabled: true}` is saved disabled by Git Sync. A disabled policy covers no machine.

Put quotes around `'off'` and around times like `'17:00'`. Without them, many YAML tools change them into something else.

## With Git Sync

Turn on `endpoint_control_policy` and `endpoint_control_rule` under the hives to sync, and `lookup` if your rules name one. Git Sync's key needs `app_control.get` and `app_control.set`, and `lookup.get` for the Lookups that rules name. If a sync says that one is missing, [give it a new key](../git-sync.md#email-security-cloud-security-and-host-posture).

Git Sync adds and changes records, and never deletes one. To delete a policy, take it out of Git, and then delete it in each organization:

```bash
limacharlie endpoint-control policy delete --key workstations --confirm --oid "$OID"
```

## With `limacharlie sync`

```bash
limacharlie sync pull --config-file endpoint-control.yaml \
  --hive-endpoint-control-policy --hive-endpoint-control-rule
limacharlie sync push --config-file endpoint-control.yaml \
  --hive-endpoint-control-policy --hive-endpoint-control-rule --dry-run
limacharlie sync push --config-file endpoint-control.yaml \
  --hive-endpoint-control-policy --hive-endpoint-control-rule
```

`--all` has both of them.

With `--force`, a push also deletes the policies and rules that are not in the file.

!!! warning "A sync doesn't count machines"
    A push or a pull that removes, disables or retargets a policy turns it off on the machines that nothing else covers, without asking. Read the `--dry-run` first. To see the number for one policy, run `limacharlie endpoint-control policy delete --key <name>` without `--confirm`.

## Many organizations

- **Convert before the first push.** One push of a shared template reaches every organization. In each one that still has old records, [convert them](moving.md#convert-an-organization) first, or its machines are turned off.
- **Let tags decide, not organizations.** Send the same policies everywhere, with tags such as `ec-rehearse` and `ec-enforce`. Each organization moves its machines on by tagging them. Nothing in Git differs.
- **Put what differs in a Lookup.** DNS servers and admin ranges differ for each organization. Give the Lookup the same name everywhere, and its own content in each.
- **Use `policies` in your rules.** A rule without it is for every policy, also those that an organization adds itself.
- **Give your records a prefix,** such as `msp-`, so that they don't collide with names that an organization picks.
- **Keep the `lockdown` and `install-mode` policies in Git too,** with [lower `priority` numbers](lockdown.md#set-them-up) than all the others.
- **Check the result.** A sync that saved everything can still hold a policy that can't be delivered, for instance because a Lookup is missing. `limacharlie org errors` says so.

## See also

- [Git Sync](../git-sync.md)
- [`limacharlie sync` and the Infrastructure extension](../infrastructure.md)
- [Recommended deployment for MSSPs](../../../../1-getting-started/mssp-deployment/index.md)
