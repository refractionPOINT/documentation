# Post-Quantum Readiness

Cloud Security inventories the cryptography of your cloud estate and reports where it is not ready for post-quantum cryptography. It is part of LimaCharlie's [post-quantum readiness](../1-getting-started/post-quantum-readiness.md) work and uses the same words for every finding: `crypto_use`, `pq_status` and `crypto_algorithm`.

!!! note "Rolling out"
    The cryptography inventory fields and CSV columns appear as the collector release reaches your region, except for the resources that only the staged `pqc` area reads (EC2 key pairs, Site-to-Site VPN connections, Azure Key Vault keys). The `pqc-*` findings belong to the staged `pqc` area and the mail domain findings below to the staged `mail_crypto` area. Neither is on for production organizations yet: until an area is enabled, its findings do not appear, and the `pqc-readiness` controls that depend on the `pqc` area read `NOT_ASSESSED`. This page describes what they report once enabled.

## Crypto inventory

Inventory rows that carry cryptography have a `crypto` object in their properties (`props.crypto` in the API and in JSON). It is an inventory fact, not a verdict: most rows read `classical`, because nearly all cryptography in use today is RSA or elliptic-curve. Findings are reserved for what has an action.

| Field | Meaning |
|---|---|
| `crypto_use` | `key_exchange` (TLS, IPsec), `signature`, `certificate` or `encryption` |
| `crypto_algorithm` | For example `RSA-2048`, `ECDSA-P256`, `ML-DSA-65`, `X25519MLKEM768` |
| `pq_status` | `pq` (post-quantum), `hybrid` (classical plus post-quantum), `classical` (sound today, quantum-vulnerable), `legacy` (weak today) or `unknown` |
| `tls_policy`, `tls_policies` | The weakest TLS policy on the resource, and every policy it carries |
| `min_tls` | The lowest TLS version the resource accepts |
| `pq_available` | `true` when the provider offers a post-quantum or hybrid option for this resource, `false` when it does not, absent when unknown |
| `recommended` | The provider setting to move to, such as `ELBSecurityPolicy-TLS13-1-2-PQ-2025-09` or a KMS `ML_DSA_*` key spec |
| `key_size` | Key length in bits, where it applies (RSA) |
| `truncated` | Not every member was read, so `pq_status` is a lower bound |

A resource with several members, such as a load balancer's listeners or an API Gateway domain seen by both REST and HTTP APIs, shows its worst member's status.

Covered resources:

- **AWS**: ALB and NLB listeners, CloudFront viewer TLS, API Gateway custom domains, ACM certificates, KMS keys, EC2 key pairs and Site-to-Site VPN connections.
- **GCP**: Cloud KMS keys, SSL policies (load balancers whose post-quantum key exchange is deferred) and Cloud DNS zones that sign with DNSSEC.
- **Azure**: Key Vault keys and VPN gateway connections (the IKE groups of custom IPsec policies).
- **Mail domains** (Microsoft 365 and Google Workspace connections): DKIM keys and inbound mail transport. See [Mail domains](#mail-domains).

The inventory CSV export (`limacharlie cloudsec export inventory`, or `?format=csv` on `inventory`) carries the same facts as extra columns after the existing ones: `crypto_use`, `crypto_algorithm`, `pq_status`, `tls_policy`, `min_tls`, `pq_available`, `crypto_recommended`, `tls_policies` (`;`-separated), `key_size` and `crypto_truncated`. They are empty on a row without cryptography. See [CSV export](automation.md#csv-export).

Not collected yet: GCP Cloud VPN tunnels, AWS CloudHSM, IAM signing and server certificates, and Azure Key Vault certificate key types.

## Findings

Rules named `pqc-` follow the order the [overview](../1-getting-started/post-quantum-readiness.md#what-to-fix-first) recommends: weak today first, then key exchange that could use a hybrid post-quantum group and does not, then classical keys where the provider already offers a post-quantum key type.

| Rule | Severity | Meaning |
|---|---|---|
| `pqc-aws-ec2-key-pair-weak-rsa` | Medium | An EC2 key pair is RSA under 2048 bits |
| `pqc-aws-vpn-legacy-ike-group` | Medium | A Site-to-Site VPN tunnel allows a legacy IKE Diffie-Hellman group |
| `pqc-azure-vpn-legacy-ike-group` | Medium | An Azure IPsec or VNet-to-VNet connection policy allows a legacy IKE group |
| `pqc-aws-lb-listener-no-pq-key-exchange` | Low | TLS listeners use a policy without hybrid post-quantum key exchange where AWS offers one. One finding per account |
| `pqc-aws-apigw-domain-no-pq-key-exchange` | Low | A regional API Gateway domain uses a policy without post-quantum key exchange |
| `pqc-aws-vpn-no-pq-key-exchange` | Low | A VPN tunnel's IKE does not include ML-KEM |
| `pqc-gcp-ssl-policy-pq-deferred` | Low | Load balancers whose SSL policy defers post-quantum key exchange |
| `pqc-kms-classical-key-pq-available` | Info | An enabled AWS or GCP KMS key is classical and its key service offers a post-quantum key spec |

The existing weak-TLS finding for AWS load balancers (`aws-lb-listener-weak-tls-policy`) now recommends the post-quantum policy that matches the listener. A FIPS listener gets the FIPS post-quantum policy.

## Mail domains

!!! note "Rolling out"
    Mail domain checks run in the staged `mail_crypto` area. Production collection is unchanged until it is enabled.

For every mail domain a Microsoft 365 or Google Workspace connection already knows (verified domains, mailbox domains, and any [internal domains](../email-security/internal-domains.md) declared on the connection), Cloud Security reads public DNS and reports:

- **DKIM keys**: the key type and size behind each known selector (`selector1` and `selector2` on Microsoft 365, `google` on Google Workspace), on the existing `DkimConfig` inventory rows.
- **Inbound mail transport**: one `MailDomainTransport` inventory row per domain, with the MX hosts, the MTA-STS record and policy mode, the TLS-RPT record, and DANE TLSA records on the MX hosts with their DNSSEC status.

`*.onmicrosoft.com` domains are skipped because Microsoft manages their DNS.

| Field | Values |
|---|---|
| `crypto_use` | `signature` (DKIM) or `key_exchange` (transport) |
| `pq_status` | `legacy`, `classical` or `unknown` |
| `crypto_algorithm` | For example `RSA-1024`, `RSA-2048`, `Ed25519` |
| `key_type`, `key_bits` | The DKIM key type (`rsa`, `ed25519`) and the RSA modulus size |
| `inbound_tls_status` | `enforced`, `opportunistic`, `not_applicable` (no MX or a null MX) or `unknown` (a lookup did not complete) |
| `mta_sts.effective_mode` | `enforce`, `testing` or `none` |
| `dane_status` | `all_mx`, `partial` or `none` |

```json
{
  "domain": "contoso.com",
  "accepts_mail": true,
  "mx_hosts": [{"host": "contoso-com.mail.protection.outlook.com", "preference": 0, "tlsa_observed": true, "dane_usable": false}],
  "mta_sts": {"observed": true, "record_present": false, "policy_status": "not_fetched", "effective_mode": "none"},
  "tls_rpt": {"observed": true, "present": false},
  "dane_status": "none",
  "inbound_tls_status": "opportunistic",
  "crypto_use": "key_exchange",
  "pq_status": "legacy"
}
```

| Rule | Severity | Meaning | What to do |
|---|---|---|---|
| `mail-dkim-key-below-2048-bit` | Medium | A DKIM key is RSA under 2048 bits, so signatures can be forged | Microsoft 365: `Rotate-DkimSigningConfig -Identity <domain> -KeySize 2048`, then run it again after the rotation to upgrade the other selector. Google Workspace: Admin console, Apps, Google Workspace, Gmail, Authenticate email, then generate a new record with a 2048-bit key |
| `mail-inbound-tls-downgradable` | Medium | Inbound mail can be downgraded to plaintext: no MTA-STS in `enforce` mode and no DNSSEC-validated DANE on every MX | Publish an MTA-STS policy (the finding includes the file with your MX hosts and the TXT records), start in `testing`, then move to `enforce`. Microsoft 365 can instead enable inbound SMTP DANE |
| `mail-mta-sts-policy-mx-mismatch` | Medium | An enforced MTA-STS policy does not list every MX host, so policy-aware senders refuse those hosts | Add the MX hosts to the policy, or remove stale MX records, and publish a new policy id |
| `mail-mta-sts-policy-unusable` | Low | An `_mta-sts` record is published but the record or policy is unusable (host missing, certificate, HTTP status, syntax) | Fix the named fault. The finding includes a valid policy file |
| `mail-tls-rpt-missing` | Low | No valid TLS-RPT record, so TLS failures go unreported | Publish `_smtp._tls.<domain>` as a TXT record `v=TLSRPTv1; rua=mailto:<address>` |
| `mail-dane-tlsa-not-dnssec-validated` | Low | TLSA records exist but are not DNSSEC-validated, so senders ignore them | Sign the zone with DNSSEC and publish the DS record at the registrar (Microsoft 365: `Enable-DnssecForVerifiedDomain`, `Enable-SmtpDaneInbound`) |
| `mail-dkim-key-quantum-vulnerable` | Info | Inventory only: the DKIM key is RSA 2048 or larger, or Ed25519. No post-quantum DKIM algorithm is standardized yet | No action today. Keep keys at 2048 bits or more and plan to replace them once your provider supports a post-quantum algorithm |

A lookup that fails (a DNS error, or a policy host that times out or refuses the connection) never opens or closes a finding: the previous state is kept until the next successful read.

These rules read `MailDomainTransport` rows, which [custom posture rules](custom-rules.md) cannot yet target. The existing [mail posture rules](mail-posture-rules.md) cover the other mail resource types.

## The `pqc-readiness` compliance framework

The `pqc-readiness` framework ("Post-Quantum Cryptography Readiness", NSA immediate actions and CNSA 2.0) assesses the six actions in the NSA advisory, so a report shows where the estate stands against them. See [Compliance](compliance.md) for how a report is computed and exported.

| Control | What it asks | Graded by |
|---|---|---|
| `pqc-1.1` | Cryptography across TLS, IPsec, SSH, PKI and key management is inventoried | Manual attestation |
| `pqc-2.1` | TLS endpoints negotiate hybrid post-quantum key exchange where the platform offers it | `pqc-aws-lb-listener-no-pq-key-exchange`, `pqc-aws-apigw-domain-no-pq-key-exchange`, `pqc-gcp-ssl-policy-pq-deferred` |
| `pqc-2.2` | TLS endpoints refuse protocol versions older than TLS 1.2 | The existing weak-TLS rules for AWS, GCP and Azure |
| `pqc-2.3` | IPsec VPN key exchange includes a post-quantum KEM where the platform offers it | `pqc-aws-vpn-no-pq-key-exchange` |
| `pqc-3.1` | Cloud key-management keys have post-quantum replacements where the key service offers them | `pqc-kms-classical-key-pq-available` |
| `pqc-3.2` | Certificate authorities and hardware roots of trust can issue and verify post-quantum signatures | Manual attestation |
| `pqc-4.1` | Certificates, keys and signatures meet today's minimum strength | `aws-acm-certificate-weak-key`, `pqc-aws-ec2-key-pair-weak-rsa`, the Cloud DNS RSASHA1 DNSSEC rules, `mail-dkim-key-below-2048-bit` |
| `pqc-4.2` | X.509 certificates are reissued and firmware re-signed with post-quantum algorithms as they become available | Manual attestation |
| `pqc-5.1` | Legacy key-exchange and cipher defaults are disabled | `pqc-aws-vpn-legacy-ike-group`, `pqc-azure-vpn-legacy-ike-group`, `azure-apim-weak-protocols`, `mail-inbound-tls-downgradable` |
| `pqc-6.1` | Systems that cannot be upgraded are isolated and residual weak cryptography is detected on the network | Manual attestation |

The manual controls take [scoped evidence](compliance.md#scoped-assignments) like any other manual control. For `pqc-6.1`, the endpoint `NETWORK_CRYPTO` event and the Host Posture rules described in the [overview](../1-getting-started/post-quantum-readiness.md) are evidence you can attach.

Findings that only inventory what exists, such as `mail-dkim-key-quantum-vulnerable`, are not mapped to a control: they would fail every estate for using the only algorithms that exist. The other mail rules (`mail-mta-sts-policy-mx-mismatch`, `mail-mta-sts-policy-unusable`, `mail-tls-rpt-missing`, `mail-dane-tlsa-not-dnssec-validated`) are configuration hygiene or reporting and are not mapped either.

## Permissions

- **AWS**: the existing SecurityAudit-based role covers it. The new reads are `ec2:DescribeKeyPairs` and `ec2:DescribeVpnConnections`.
- **Azure**: Reader, including `Microsoft.KeyVault/vaults/keys/read`. Only key metadata is read, never key material.
- **GCP**: nothing new.

## See also

- [Post-Quantum Cryptography Readiness](../1-getting-started/post-quantum-readiness.md)
- [Findings & Triage](findings.md)
- [Compliance](compliance.md)
- [Email Security rule reference](../email-security/rule-reference.md#crypto)
