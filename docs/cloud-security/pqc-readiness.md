# Post-Quantum Readiness

Cloud Security inventories the cryptography of your cloud estate and reports where it is not ready for post-quantum cryptography. It is part of LimaCharlie's [post-quantum readiness](../1-getting-started/post-quantum-readiness.md) work and uses the same words for every finding: `crypto_use`, `pq_status` and `crypto_algorithm`.

!!! note "Availability"
    The crypto inventory, the `pqc-*` findings, the mail domain checks and the `pqc-readiness` framework are live, including Cloud VPN, CloudHSM, IAM certificates and Key Vault certificates. Rows and findings fill in as each connection's next sweep runs. The [Crypto Readiness page](../1-getting-started/post-quantum-readiness.md#one-page-for-all-of-it) in the console reads them.

## Crypto inventory

Inventory rows that carry cryptography have a `crypto` object in their properties (`props.crypto` in the API and in JSON). It is an inventory fact, not a verdict: most rows read `classical`, because nearly all cryptography in use today is RSA or elliptic-curve. Findings are reserved for what has an action.

| Field | Meaning |
|---|---|
| `crypto_use` | `key_exchange` (TLS, IPsec), `signature`, `certificate` or `encryption` |
| `crypto_algorithm` | For example `RSA-2048`, `ECDSA-P256`, `ML-DSA-65`, `X25519MLKEM768` |
| `pq_status` | `pq` (post-quantum), `hybrid` (classical plus post-quantum), `classical` (not post-quantum, with an end date at [NIST](../1-getting-started/post-quantum-readiness.md#nists-dates)), `legacy` (weak today) or `unknown` |
| `tls_policy`, `tls_policies` | The weakest TLS policy on the resource, and every policy it carries |
| `min_tls` | The lowest TLS version the resource accepts |
| `pq_available` | `true` when the provider offers a post-quantum or hybrid option for this resource, `false` when it does not, absent when unknown |
| `recommended` | The provider setting to move to, such as `ELBSecurityPolicy-TLS13-1-2-PQ-2025-09` or a KMS `ML_DSA_*` key spec |
| `key_size` | Key length in bits, where it applies (RSA) |
| `truncated` | Not every member was read, so `pq_status` is a lower bound |

A resource with several members, such as a load balancer's listeners or an API Gateway domain seen by both REST and HTTP APIs, shows its worst member's status.

Covered resources:

- **AWS**: ALB and NLB listeners, CloudFront viewer TLS, API Gateway custom domains, ACM certificates, KMS keys, EC2 key pairs, Site-to-Site VPN connections (IKE groups and ciphers), CloudHSM clusters, and IAM server and signing certificates.
- **GCP**: Cloud KMS keys, SSL policies (load balancers whose post-quantum key exchange is deferred), Cloud DNS zones that sign with DNSSEC, and Cloud VPN tunnels.
- **Azure**: Key Vault keys and certificates, and VPN gateway connections (the IKE groups and ciphers of custom IPsec policies).
- **Mail domains** (Microsoft 365 and Google Workspace connections): DKIM keys and inbound mail transport. See [Mail domains](#mail-domains).

The inventory CSV export (`limacharlie cloudsec export inventory`, or `?format=csv` on `inventory`) carries the same facts as extra columns after the existing ones: `crypto_use`, `crypto_algorithm`, `pq_status`, `tls_policy`, `min_tls`, `pq_available`, `crypto_recommended`, `tls_policies` (`;`-separated), `key_size`, `crypto_truncated` and `signature_algorithm` (the signature algorithm of an IAM certificate, for example `SHA256-RSA`). They are empty on a row without cryptography. See [CSV export](automation.md#csv-export).

### More resources

| Cloud | Resource | What the `crypto` object shows |
|---|---|---|
| Google Cloud | **Cloud VPN tunnels** (HA and Classic), new rows of kind `gcp_vpn_tunnel` | The IKE version and custom cipher suite, if one is set, and the Diffie-Hellman groups and weak ciphers the tunnel can negotiate. A cipher-suite setting left empty falls back to Google's default list, which includes DH groups 2, 5 and 22, 3DES and HMAC-MD5. `pq_available` is `false`: Cloud VPN has no post-quantum key exchange yet |
| AWS | **Site-to-Site VPN tunnels** | In addition to the DH groups: the phase 1 and phase 2 encryption and integrity algorithms, and the IKE versions |
| AWS | **CloudHSM clusters**, new `cloudhsm_cluster` rows | The HSM type, FIPS or non-FIPS mode, state and HSM count. `pq_status` is always `unknown`, because the keys inside an HSM cannot be read through AWS APIs. `pq_available` is `true` on `hsm2m.medium`, which supports ML-DSA keys with CloudHSM Client SDK 5.18.0 or later. `hsm1.medium` clusters are past end of support and recommend `hsm2m.medium` |
| AWS | **IAM server certificates**, new `iam_server_certificate` rows | The key algorithm and size, and the issuing signature algorithm (`signature_algorithm`, for example `SHA256-RSA`), read from the certificate. The certificate itself is not stored |
| AWS | **IAM user signing certificates**, new `iam_signing_certificate` rows | The same fields, for X.509 signing certificates of users that have an active one, plus their Active or Inactive status |
| Azure | **VPN gateway connections** | In addition to the DH and PFS groups: the custom policy's IKE and IPsec encryption and integrity algorithms, and the connection protocol (IKEv1 or IKEv2) |
| Azure | **Key Vault certificates** | On the vault's row: `certificate_algorithm_counts` (certificates by key type, for example `RSA-2048: 3`). The weakest certificate key counts toward the vault's `pq_status`. Certificate names are never stored. Key Vault has no post-quantum key type |

Not covered: the keys inside CloudHSM (no AWS API exposes them), and post-quantum options on Azure VPN Gateway and Google Cloud VPN (neither provider offers one yet).

## Findings

Rules named `pqc-` follow the order the [overview](../1-getting-started/post-quantum-readiness.md#what-to-fix-first) recommends: weak today first, then key exchange that could use a hybrid post-quantum group and does not, then keys and certificates on elliptic curves under 384 bits, then other classical keys where the provider already offers a post-quantum key type.

The `short-curve` rules raise one finding per account, with the affected resources listed in it. A key or certificate is in one rule only: a P-256 KMS key is in `pqc-kms-short-curve-key` and not in `pqc-kms-classical-key-pq-available`.

Both KMS rules skip keys that cannot be used: AWS keys that are disabled or pending deletion, and GCP keys with no enabled version. A GCP key is judged on its weakest enabled version, so after you move it to a new algorithm it stays listed until you disable the old versions. This needs a [permission](#permissions) that custom roles may lack. Without it, the key is judged on the algorithm set for its next version and stays listed even when all its versions are disabled.

| Rule | Severity | Meaning |
|---|---|---|
| `pqc-aws-ec2-key-pair-weak-rsa` | Medium | An EC2 key pair is RSA under 2048 bits |
| `pqc-aws-vpn-legacy-ike-group` | Medium | A Site-to-Site VPN tunnel allows a legacy IKE Diffie-Hellman group |
| `pqc-azure-vpn-legacy-ike-group` | Medium | An Azure IPsec or VNet-to-VNet connection policy allows a weak Diffie-Hellman or PFS group. A weak cipher has its own rule below |
| `pqc-azure-vpn-legacy-ipsec-cipher` | Medium | An Azure connection's custom IPsec or IKE policy allows DES, 3DES, MD5 or no IPsec encryption (`None`) |
| `pqc-gcp-vpn-tunnel-ikev1-legacy-dh` | Medium | A Cloud VPN tunnel uses IKEv1, which always negotiates Diffie-Hellman group 2. Recreate the tunnel on IKEv2 with a custom cipher suite |
| `pqc-aws-iam-server-certificate-weak` | Medium | An IAM server certificate has an RSA key under 2048 bits, a DSA key or a curve below P-256, or is signed with SHA-1 or MD5 |
| `pqc-aws-iam-signing-certificate-weak` | Medium | The same check, for an active IAM user signing certificate. The fix deactivates it: `aws iam update-signing-certificate --user-name <user> --certificate-id <id> --status Inactive` |
| `pqc-gcp-vpn-tunnel-legacy-ike` | Low | A Cloud VPN tunnel allows legacy IKE algorithms: Google's default cipher list includes DH groups 2, 5 and 22, 3DES and HMAC-MD5, but the tunnel does not necessarily negotiate them. Recreate the tunnel with a custom cipher suite of strong algorithms only, for example `gcloud compute vpn-tunnels create ... --ike-version 2 --phase1-encryption AES-GCM-16-256 --phase1-prf PRF-HMAC-SHA2-384 --phase1-dh Group-20 --phase2-encryption AES-GCM-16-256 --phase2-pfs Group-20`, or choose a custom cipher selection in the console. Ciphers cannot be changed on an existing tunnel. A custom suite in which every entry of a role is weak is reported by this rule too, and the evidence says the tunnel negotiates a legacy algorithm |
| `pqc-aws-lb-listener-no-pq-key-exchange` | Low | TLS listeners use a policy without hybrid post-quantum key exchange where AWS offers one. One finding per account |
| `pqc-aws-apigw-domain-no-pq-key-exchange` | Low | A regional API Gateway domain uses a policy without post-quantum key exchange |
| `pqc-aws-vpn-no-pq-key-exchange` | Low | A VPN tunnel's IKE does not include ML-KEM. The fix also moves IKEv1-only tunnels to IKEv2, because ML-KEM additional key exchanges exist only in IKEv2 |
| `pqc-gcp-ssl-policy-pq-deferred` | Low | Load balancers whose SSL policy defers post-quantum key exchange |
| `pqc-kms-short-curve-key` | Info | An AWS or GCP KMS key is on an elliptic curve under 384 bits, such as P-256 or Ed25519. Move to an ML-DSA or ML-KEM key; until then, use P-384 |
| `pqc-aws-acm-certificate-short-curve` | Info | An ACM certificate has a key on an elliptic curve under 384 bits. Replace it with a P-384 certificate, or import one with an RSA key of 3072 bits or more |
| `pqc-aws-iam-server-certificate-short-curve` | Info | The same check, for an IAM server certificate |
| `pqc-aws-iam-signing-certificate-short-curve` | Info | The same check, for an active IAM user signing certificate |
| `pqc-aws-ec2-key-pair-short-curve` | Info | An EC2 key pair is Ed25519. EC2 accepts only Ed25519 and RSA keys, so import a 4096-bit RSA key |
| `pqc-azure-key-vault-short-curve-key` | Info | An Azure Key Vault holds keys or certificates on elliptic curves under 384 bits. Key Vault has no post-quantum key type yet, so use P-384, or RSA of 3072 bits or more |
| `pqc-kms-classical-key-pq-available` | Info | An AWS or GCP KMS key is RSA, P-384 or P-521 and its key service offers a post-quantum key spec |

The existing weak-TLS finding for AWS load balancers (`aws-lb-listener-weak-tls-policy`) now recommends the post-quantum policy that matches the listener. A FIPS listener gets the FIPS post-quantum policy.

### Crypto labels on findings

A finding of a `pqc-` rule, a mail crypto rule or a rule the `pqc-readiness` framework grades carries a `crypto` object, so you can filter and report on it without parsing the evidence text. It uses the same words as the inventory:

| Field | Meaning |
|---|---|
| `crypto_use` | `key_exchange`, `signature`, `certificate` or `encryption` |
| `pq_status` | `legacy` (the rule reports something weak today) or `classical` (the rule reports quantum-vulnerable cryptography that NIST has set an end date for) |
| `crypto_algorithm` | The algorithm the rule judged, for example `TLS1.0`, `RSA-1024` or `RSASHA1`. Absent when the rule's evidence names none, such as a rule that counts load balancers with different policies |
| `crypto_algorithms` | Rollup findings only: the distinct algorithms of the affected resources, sorted, at most 10 |
| `crypto_algorithms_truncated` | Rollup findings only: `true` when more than 10 distinct algorithms were seen and the list is cut |

```json
{
  "rule_id": "pqc-aws-ec2-key-pair-weak-rsa",
  "crypto": {"crypto_use": "signature", "crypto_algorithm": "RSA-1024", "pq_status": "legacy"}
}
```

An account-level rollup finding, such as `pqc-aws-lb-listener-no-pq-key-exchange`, takes the worst `pq_status` of its members and sets `crypto_use` only when they all agree. It sets `crypto_algorithm` only when every member names the same algorithm, and lists the distinct ones in `crypto_algorithms`. Findings raised before the labels existed gain them at their organization's next collection. See the [finding shape](api-reference.md#finding-shape).

The Crypto Readiness page's CSV export in the console, which ships with that page, has a `crypto_algorithm` column. A rollup writes its algorithms there as a `;`-separated list, for example `RSA-1024;TLS1.0`.

## Mail domains

For every mail domain a Microsoft 365 or Google Workspace connection already knows (verified domains, mailbox domains, and any [internal domains](../email-security/internal-domains.md) declared on the connection), Cloud Security reads public DNS and reports:

- **DKIM keys**: the key type and size behind each known selector (`selector1` and `selector2` on Microsoft 365, `google` on Google Workspace), on the existing `DkimConfig` inventory rows.
- **Inbound mail transport**: one `MailDomainTransport` inventory row per domain, with the MX hosts, the MTA-STS record and policy mode, the TLS-RPT record, and DANE TLSA records on the MX hosts with their DNSSEC status.

`*.onmicrosoft.com` domains are skipped because Microsoft manages their DNS.

Each mail row has a readable name: a DKIM row is named after its selector record (`selector1._domainkey.contoso.com`) and a transport row after its domain. The name shows in findings and in the `name` column of the inventory CSV. Rows written earlier get one on their next sweep.

| Field | Values |
|---|---|
| `crypto_use` | `signature` (DKIM) or `key_exchange` (transport) |
| `pq_status` | `legacy`, `classical` or `unknown` |
| `crypto_algorithm` | For example `RSA-1024`, `RSA-2048`, `Ed25519` |
| `key_type`, `key_bits` | The DKIM key type (`rsa`, `ed25519`) and the RSA modulus size |
| `inbound_tls_status` | `enforced`, `opportunistic` (a sender can be downgraded to plaintext), `not_applicable` (no MX or a null MX) or `unknown` (a lookup did not complete) |
| `mta_sts.effective_mode` | `enforce`, `testing` or `none` |
| `dane_status` | `all_mx`, `partial` or `none` |

DANE needs DNSSEC-signed MX hosts. A domain whose MX hosts are not DNSSEC-signed cannot use DANE: its `dane_status` is `none` and, unless MTA-STS in `enforce` mode covers it, its `inbound_tls_status` is `opportunistic` and `mail-inbound-tls-downgradable` reports it.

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
| `mail-inbound-tls-downgradable` | Medium | Inbound mail can be downgraded to plaintext: no MTA-STS in `enforce` mode and no DNSSEC-validated DANE on every MX | Publish an MTA-STS policy (the finding includes the file with your MX hosts and the TXT records), start in `testing`, then move to `enforce`. When your MX records point to Exchange Online, Microsoft 365 can instead enable inbound SMTP DANE: enable DNSSEC on the domain's zone and publish the DS record at the registrar, run `Enable-DnssecForVerifiedDomain` and replace the legacy `*.mail.protection.outlook.com` MX with the `*.mx.microsoft` value it returns, then run `Enable-SmtpDaneInbound`. A domain whose MX already points at `*.mx.microsoft` needs only the zone DNSSEC step and a check that `Enable-SmtpDaneInbound` has run. The steps in the finding follow your MX provider, not the connection that found the domain |
| `mail-mta-sts-policy-mx-mismatch` | Medium | An enforced MTA-STS policy does not list every MX host, so policy-aware senders refuse those hosts | Add the MX hosts to the policy, or remove stale MX records, and publish a new policy id |
| `mail-mta-sts-policy-unusable` | Low | An `_mta-sts` record is published but the record or policy is unusable (host missing, certificate, HTTP status, syntax) | Fix the named fault. The finding includes a valid policy file |
| `mail-tls-rpt-missing` | Low | No valid TLS-RPT record, so TLS failures go unreported | Publish `_smtp._tls.<domain>` as a TXT record `v=TLSRPTv1; rua=mailto:<address>` |
| `mail-dane-tlsa-not-dnssec-validated` | Low | TLSA records exist but are not DNSSEC-validated, so senders ignore them | Sign the zone with DNSSEC and publish the DS record at the registrar (Microsoft 365: `Enable-DnssecForVerifiedDomain`, `Enable-SmtpDaneInbound`) |
| `mail-dkim-key-quantum-vulnerable` | Info | Inventory only: the DKIM key is RSA 2048 or larger, or Ed25519. No post-quantum DKIM algorithm is standardized yet | Keep RSA keys at 2048 bits or more, and plan to replace them once your provider supports a post-quantum algorithm. Replace an Ed25519 key before the end of 2027, when NIST disallows it, with an RSA key of 3072 bits or more where your provider supports it, and 2048 bits otherwise |

A lookup that fails (a DNS error, or a policy host that times out or refuses the connection) never opens or closes a finding: the previous state is kept until the next successful read.

These rules read `DkimConfig` and `MailDomainTransport` rows. [Custom posture rules](custom-rules.md) can target both. The [mail posture rules](mail-posture-rules.md) page covers the other mail resource types.

## The `pqc-readiness` compliance framework

The `pqc-readiness` framework ("Post-Quantum Cryptography Readiness", NSA immediate actions and CNSA 2.0) assesses the six actions in the NSA advisory, so a report shows where the estate stands against them. Its dates are [the ones NIST published on 30 December 2026](../1-getting-started/post-quantum-readiness.md#nists-dates). See [Compliance](compliance.md) for how a report is computed and exported.

| Control | What it asks | Graded by |
|---|---|---|
| `pqc-1.1` | Cryptography across TLS, IPsec, SSH, PKI and key management is inventoried | Manual attestation |
| `pqc-2.1` | TLS endpoints negotiate hybrid post-quantum key exchange where the platform offers it | `pqc-aws-lb-listener-no-pq-key-exchange`, `pqc-aws-apigw-domain-no-pq-key-exchange`, `pqc-gcp-ssl-policy-pq-deferred` |
| `pqc-2.2` | TLS endpoints refuse protocol versions older than TLS 1.2 | `aws-opensearch-weak-tls-policy`, `gcp-lb-weak-ssl-policy`, `store-min-tls-below-1.2`, `min-tls-below-1.2` |
| `pqc-2.2a` | AWS and Azure edge TLS endpoints refuse protocol versions older than TLS 1.2 | `aws-lb-listener-weak-tls-policy`, `aws-cloudfront-weak-viewer-tls`, `aws-cloudfront-origin-weak-ssl`, `aws-apigw-domain-weak-tls`, `azure-webapp-min-tls-below-1.2`, `azure-appgw-tls-below-1.2` |
| `pqc-2.3` | IPsec VPN key exchange includes a post-quantum KEM where the platform offers it. Azure VPN Gateway and Google Cloud VPN offer no ML-KEM yet: their tunnels are inventoried with `pq_available: false` and graded only for weak algorithms | `pqc-aws-vpn-no-pq-key-exchange` |
| `pqc-3.1` | Cloud key-management keys have post-quantum replacements where the key service offers them | `pqc-kms-classical-key-pq-available` |
| `pqc-3.1a` | Keys and certificates are moved off elliptic curves under 384 bits | `pqc-kms-short-curve-key`, `pqc-aws-acm-certificate-short-curve`, `pqc-aws-iam-server-certificate-short-curve`, `pqc-aws-iam-signing-certificate-short-curve`, `pqc-aws-ec2-key-pair-short-curve`, `pqc-azure-key-vault-short-curve-key` |
| `pqc-3.2` | Certificate authorities and hardware roots of trust can issue and verify post-quantum signatures | Manual attestation |
| `pqc-4.1` | Certificates, keys and signatures meet today's minimum strength | `pqc-aws-ec2-key-pair-weak-rsa`, `pqc-aws-iam-server-certificate-weak`, `pqc-aws-iam-signing-certificate-weak`, the Cloud DNS RSASHA1 DNSSEC rules (`gcp-dns-dnssec-ksk-rsasha1`, `gcp-dns-dnssec-zsk-rsasha1`), `mail-dkim-key-below-2048-bit` |
| `pqc-4.1a` | ACM certificates meet today's minimum strength | `aws-acm-certificate-weak-key` |
| `pqc-4.2` | X.509 certificates are reissued and firmware re-signed with post-quantum algorithms as they become available | Manual attestation |
| `pqc-5.1` | Legacy key-exchange and cipher defaults are disabled | `pqc-aws-vpn-legacy-ike-group`, `pqc-azure-vpn-legacy-ike-group`, `pqc-azure-vpn-legacy-ipsec-cipher`, `pqc-gcp-vpn-tunnel-legacy-ike`, `pqc-gcp-vpn-tunnel-ikev1-legacy-dh`, `mail-inbound-tls-downgradable` (see the note below) |
| `pqc-5.1a` | Azure API Management legacy ciphers are disabled | `azure-apim-weak-protocols` |
| `pqc-6.1` | Systems that cannot be upgraded are isolated and residual weak cryptography is detected on the network | Manual attestation |

The framework has 14 controls: 10 are graded automatically and 4 are manual.

Control 3.1a is separate from 3.1 because these curves have an earlier date. It is graded on its own rules like any other automatic control, and 3.1 does not depend on it. On the console's Crypto Readiness page its findings have their own group, **Short EC keys**, from the next web app release; until then they are listed under **Signatures**.

Controls 2.2, 4.1 and 5.1 each have a sibling control with an `a` suffix (2.2a, 4.1a, 5.1a) that holds the AWS and Azure edge and API-management parity rules. Such a parity control (3.1a is not one) reads `NOT_ASSESSED` until the posture areas it grades are enabled for the deployment, so the base control grades its own rules in the meantime. The ids 2.2, 4.1 and 5.1 are unchanged. A parity rule is now graded in the `a` control: `NOT_ASSESSED` until its areas are enabled, a failure after. An estate that failed a base control only on a parity rule therefore no longer fails it.

For the manual controls, [write an attestation](compliance.md#attest-a-manual-control) and save a run. For `pqc-6.1`, the endpoint `NETWORK_CRYPTO` event and the Host Posture rules described in the [overview](../1-getting-started/post-quantum-readiness.md) are evidence you can attach.

On the console's Crypto Readiness page, `mail-inbound-tls-downgradable` is counted under **Other**, not **Legacy**. The rest of `pqc-5.1` (the VPN rules) and `pqc-5.1a` stay under **Legacy**. **Legacy** means weak cryptography in use or accepted today. A mail domain without an enforced MTA-STS policy or DANE is a hardening gap that nearly every domain has, and counting it as legacy would bury the weak cryptography that needs fixing first. Observed plaintext SMTP in the [email worklist](../1-getting-started/post-quantum-readiness.md#the-email-worklist) remains **Legacy**. The control, its grading and the findings' severity in Cloud Security are unchanged.

The fix shown for `mail-inbound-tls-downgradable` on the page is staged: publish the MTA-STS policy in `testing` mode, collect TLS-RPT reports to see what would have failed, then switch the policy to `enforce`.

Findings that only inventory what exists, such as `mail-dkim-key-quantum-vulnerable`, are not mapped to a control: they would fail every estate for using the only algorithms that exist. The other mail rules (`mail-mta-sts-policy-mx-mismatch`, `mail-mta-sts-policy-unusable`, `mail-tls-rpt-missing`, `mail-dane-tlsa-not-dnssec-validated`) are configuration hygiene or reporting and are not mapped either.

## Permissions

- **AWS**: the existing SecurityAudit-based role covers the inventory above: `ec2:DescribeKeyPairs`, `ec2:DescribeVpnConnections`, and for the IAM certificates `iam:GetServerCertificate`, `iam:ListSigningCertificates` and the credential report. **CloudHSM is the exception:** it needs `cloudhsm:DescribeClusters`, which is not in SecurityAudit (it is in ReadOnlyAccess). Without it, CloudHSM clusters are missing from the inventory, and the connection test and the Providers page name the permission.
- **Azure**: Reader, including `Microsoft.KeyVault/vaults/keys/read`. Only key metadata is read, never key material. Key Vault certificate key types use the Key Vault Reader access already required for certificate checks.
- **GCP**: `compute.vpnTunnels.list` for Cloud VPN tunnels, which Viewer, Compute Network Viewer and Security Reviewer include. `cloudkms.cryptoKeyVersions.list` for the enabled versions of KMS keys, which Viewer and the required Security Reviewer role include. If a custom role lacks it, the connection test does not report it: add it to the role yourself.

## See also

- [Post-Quantum Cryptography Readiness](../1-getting-started/post-quantum-readiness.md)
- [Findings & Triage](findings.md)
- [Compliance](compliance.md)
- [Email Security rule reference](../email-security/rule-reference.md#crypto)
