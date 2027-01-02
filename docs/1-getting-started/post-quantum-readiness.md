# Post-Quantum Cryptography Readiness

LimaCharlie reports where your estate is not ready for post-quantum cryptography, and what to change. The reports are an inventory and a posture check. They are not per-connection alerts: nearly all cryptography in use today is RSA or elliptic-curve, and flagging every use would bury the findings that matter.

This page explains why the work matters, the words every LimaCharlie product uses for it, how to decide what to fix first, and where to see the findings.

## Why now

Three things make this work for today:

- **Recorded traffic can be decrypted later.** An adversary who stores encrypted traffic now can decrypt it once its key exchange can be broken ("harvest now, decrypt later"). Anything that must stay secret for years is exposed through the key exchange used today.
- **The risk is no longer only a future quantum computer.** In December 2026 the US government said that new mathematical findings put some of today's public-key cryptography at risk. It asks organizations to move off short elliptic curves, such as P-256 and Ed25519, on an accelerated schedule. No attack was published with that statement.
- **Deadlines are close.** NIST has moved its dates forward. The first one that affects most organizations is the end of 2027.

### NIST's dates

NIST published these dates on 30 December 2026. They replace the ones in NIST SP 800-131A and NIST IR 8547, which had 2030 and 2035.

| Algorithms | Deprecated | Disallowed |
|---|---|---|
| DSA signing; Diffie-Hellman groups 22, 23 and 24 (FIPS 186-type) | | Now |
| Elliptic curves under 384 bits, such as P-256 and Ed25519 | Now | After 31 December 2027 |
| RSA 2048 bits or more, P-384, P-521, Ed448, and safe-prime Diffie-Hellman of 2048 bits or more | After 31 December 2028 | After 31 December 2032 (planned) |

Checking signatures made before a date stays allowed. A short curve can also stay as one half of a hybrid key exchange, so `X25519MLKEM768` and `SecP256r1MLKEM768` remain good choices: their protection comes from ML-KEM.

### What to move to

1. **Post-quantum or hybrid, wherever the software supports it**: ML-KEM hybrids such as `X25519MLKEM768` for key exchange, ML-DSA for signatures.
2. **Until then, P-384 or RSA of 3072 bits or more.** These are an interim step, because their dates come next. Do not move to P-256, Ed25519 or X25519 alone.

### Sources

- **US government follow-up joint statement** (30 December 2026, from ODNI, ONCD, NSA, CISA and NIST). It lists what to migrate first: DSA, the deprecated Diffie-Hellman groups (such as IKE groups 22, 23 and 24), pairing-based cryptography, and prime-field elliptic curves other than P-384 and P-521 (such as ECDH P-256, ECDSA P-256 and Ed25519). The first three are the most vulnerable and should be fixed immediately. Among systems with the same algorithms, high-value and internet-facing ones come first. See the [statement at NIST](https://www.nist.gov/news-events/news/2026/12/usg-follow-joint-statement-post-quantum-cryptography).
- **NIST Cryptographic Algorithm Transitions** has the dates above, for every algorithm. See [NIST's transition page](https://csrc.nist.gov/projects/crypto-transitions).
- **NSA, "Immediate Actions to Push Toward Post-Quantum"** (publication PP-26-4956, 2 December 2026, with a joint statement from NSA, CISA and the Office of the National Cyber Director). It recommends that organizations inventory their cryptography across TLS, IPsec, SSH, PKI and code signing; move servers to TLS 1.3 with post-quantum or hybrid key exchange; use post-quantum capable certificate authorities and roots of trust; reissue X.509 certificates and re-sign firmware; take vendor updates that disable legacy defaults; and isolate systems that cannot be upgraded while detecting residual weak cryptography on the network.
  <!-- TODO(pqc-docs): add the direct nsa.gov link to PP-26-4956 once the publication URL is confirmed. -->
- **NSA CNSA 2.0** is for US national security systems. It names ML-KEM-1024 for key establishment, ML-DSA-87 for signatures, LMS and XMSS for firmware and software signing, AES-256, and SHA-384 or SHA-512. Where CNSA 2.0 is not possible yet, those systems use CNSA 1.0 in the meantime. See the [CNSA 2.0 FAQ](https://media.defense.gov/2022/Sep/07/2003071836/-1/-1/0/CSI_CNSA_2.0_FAQ_.PDF).

## What LimaCharlie does about it

The goal is to tell you, per host, which cryptography is weak today and which is merely quantum-vulnerable, with the exact change that fixes it: a version to upgrade to, a policy name, a configuration line.

Findings are an inventory:

- Nothing is raised per connection.
- A finding says what is wrong on which host, why it matters, and what to do.
- Findings are declared in configuration and apply to every organization the same way. There is no per-organization tuning step. A managed service provider with thousands of tenants declares each piece once; what each tenant still needs is listed in [Rolling it out](#rolling-it-out-across-many-organizations).

## Shared vocabulary

Every product that reports cryptography uses the same three fields, so findings can be filtered and compared across products.

### `crypto_use`: what the algorithm is used for

| Value | Meaning |
|---|---|
| `key_exchange` | Negotiating the session keys of a connection (TLS, SSH). This is where recorded traffic is exposed. |
| `signature` | Signing and verifying, such as SSH host keys or DKIM. |
| `certificate` | The certificate or the key it carries. |
| `encryption` | Bulk encryption and message authentication (ciphers, MACs). |
| `library` | A cryptographic library as a whole. |

### `pq_status`: how ready the algorithm is

| Value | Meaning | Examples |
|---|---|---|
| `pq` | Post-quantum only. | ML-KEM, ML-DSA, SLH-DSA, LMS, XMSS |
| `hybrid` | Classical plus post-quantum together. | X25519MLKEM768, SecP256r1MLKEM768, `sntrup761x25519-sha512`, `mlkem768x25519-sha256` |
| `classical` | Not post-quantum, and on NIST's [list of dates](#nists-dates). Curves under 384 bits have the earliest date. | RSA keys and signatures of 2048 bits or larger, ECDSA and ECDH on P-256 or larger, X25519, Ed25519, Diffie-Hellman 2048 or larger |
| `legacy` | Weak even today. | RSA below 2048, DSA, TLS before 1.2, SSLv2 and SSLv3, SHA-1 signatures, 3DES, RC4, CBC with SHA-1, Diffie-Hellman below 2048, IKE groups 22, 23 and 24, RSA key exchange in TLS 1.2 (the `TLS_RSA_WITH_...` cipher suites; endpoint agent releases after 5.6.1) |
| `unknown` | The available data does not tell. | A distribution build that may carry a backported fix |

`sntrup761x25519-sha512` counts as `hybrid`, but NIST has not approved sntrup761. If you must follow NIST standards, use an ML-KEM hybrid such as `mlkem768x25519-sha256`.

### `crypto_algorithm`: the algorithm itself

A normalized name such as `RSA-2048`, `ECDSA-P256`, `Ed25519`, `X25519`, `X25519MLKEM768`, `ML-KEM-768`, `ML-DSA-65`, `TLS1.2` or `TLS1.3`. Some findings describe a group of algorithms and use a joined label such as `RC4/3DES/CBC-SHA1`.

## What to fix first

Work in this order.

1. **`legacy` first.** These are weak today, with or without a quantum computer. DSA and IKE groups 22, 23 and 24 belong here: the US government asks to fix them immediately. `legacy` findings are also usually the cheapest to fix: remove a line from a configuration file.
2. **Key exchange next** (`crypto_use` is `key_exchange`, `pq_status` is `classical`). This is the harvest-now-decrypt-later exposure. Moving a server or client to a software version that negotiates a hybrid key exchange by default protects recorded traffic without touching certificates.
3. **Signatures, certificates and signing keys on short elliptic curves** (P-256, Ed25519). NIST disallows them after 2027. Start with the keys that others depend on, such as private certificate authorities and code signing keys, and with internet-facing systems.
4. **Other signatures and certificates** (RSA 2048 or larger, P-384, P-521). NIST deprecates them after 2028 and plans to disallow them after 2032. Plan their replacement, and use post-quantum certificates as your certificate authorities start to offer them.

Within each step, start with high-value and internet-facing systems.

## Where findings show up

| Product | What it checks | What you see | Page |
|---|---|---|---|
| **Host Posture** | On Linux and macOS, the configuration and host keys of the SSH server. On Linux, the configuration of nginx and Apache. On Linux, Windows and macOS, the certificate authorities the host trusts | One result per host and rule, with evidence such as `crypto_use`, `pq_status` and `crypto_algorithm` | [Host Posture: post-quantum readiness rules](../5-integrations/extensions/limacharlie/host-posture.md#post-quantum-readiness-rules) |
| **Vulnerability Reporting** | The installed versions of cryptographic libraries, tools, browsers, and the TLS stack of Windows and macOS | Crypto readiness findings, in the web app and through the API | [Vulnerability Reporting: post-quantum crypto readiness](../5-integrations/extensions/limacharlie/vulnerability-reporting.md#post-quantum-crypto-readiness) |
| **Endpoint sensor** | The certificates a host trusts, the signature on each binary, and (Linux and macOS) the TLS and SSH handshakes its connections negotiate | Key and signature algorithms with a `PQ_STATUS` on `cert_store_list` and `CODE_IDENTITY`; a `NETWORK_CRYPTO` event per process and destination | [Endpoint events: certificate and signature cryptography](../8-reference/edr-events.md#certificate-and-signature-cryptography) and [`NETWORK_CRYPTO`](../8-reference/edr-events.md#network_crypto) |
| **Cloud Security** | TLS policies, VPN key exchange, KMS and certificate keys of AWS, GCP and Azure, and the DKIM and inbound transport of your mail domains | A `crypto` inventory facet on each resource, `pqc-` findings, and the `pqc-readiness` compliance framework | [Cloud Security: post-quantum readiness](../cloud-security/pqc-readiness.md) |
| **Email Security** | The TLS session of each relay hop and the algorithm of each DKIM and ARC signature on a message | A `crypto` object on the message model, and a "Transport & signing crypto" section in the message drawer | [Messages: the drawer](../email-security/messages.md#the-drawer) and [the `crypto` object](../email-security/rule-reference.md#crypto) |

The two are complementary. Vulnerability Reporting knows what software is installed and whether that version can do a post-quantum key exchange at all. Host Posture reads what the configuration does with it: a server on a modern OpenSSH can still pin a key-exchange list that turns the hybrid off.

## One page for all of it

The Crypto Readiness page of the web app lists the findings of Vulnerability Reporting, Host Posture and Cloud Security in one list, in the fixed order of [what to fix first](#what-to-fix-first): `legacy`, then key exchange, then short elliptic-curve keys (**Short EC keys**), then other signatures, then everything else. The **Short EC keys** group arrives with the next web app release; until then, those findings are listed under **Signatures**. Each product keeps its own data and the page reads it with your own permissions. A source you cannot read shows **No access** or **Not subscribed**, never a zero. When your access scopes do not cover every sensor in the organization, some Cloud Security findings may be hidden from you: the page says so above the counts, because they can be lower than the organization's totals. The network upgrade worklist (`NETWORK_CRYPTO`) and the email worklist (`EMAIL_MESSAGE`) are LCQL searches over a window you choose (1, 7 or 30 days). They are billed by events scanned, so they run only when you click Run, and the page asks first when the run would cost a cent or more, or when its cost cannot be estimated. The network worklist runs four searches, the email worklist two; each run's searches are priced together.

### The readiness headline

The top of the page states how much of your estate needs work: **"N of M hosts need a crypto upgrade"**.

- **N** is the number of hosts with a `legacy` finding or a key-exchange finding (software that cannot negotiate a post-quantum key exchange, or does not by default) from [Vulnerability Reporting](../5-integrations/extensions/limacharlie/vulnerability-reporting.md#post-quantum-crypto-readiness), which reads installed software.
- **M** is the number of hosts whose installed software has been assessed, with or without findings. A host counts in M from its next package scan after the feature is released. Until then, M can be smaller than the real fleet, and it also counts the hosts that already hold findings, so N never exceeds M.

When Vulnerability Reporting does not report M (an older version of the extension), the headline drops the denominator and reads **"N hosts need a crypto upgrade"**. Under the headline, a line says which hosts N counts: hosts whose installed software has a Legacy or Key exchange finding.

Below it, a second line gives the number of Legacy items across every source the page counts: **"N legacy items to fix first."**, or **"No legacy items to fix."**. When some findings may be hidden from you, it says **"No legacy items to fix among the findings you can see."** instead. When a source could not be read, the line also says how many sources were not counted. When some of the legacy items are on internet-facing assets, the line gives their number too; it leaves the number out when a source cannot tell. There is no trend yet.

The page bands Cloud Security findings by the control of the `pqc-readiness` framework that maps their rule, with one exception: `mail-inbound-tls-downgradable` (a mail domain without an MTA-STS policy in `enforce` mode or DANE) is counted under **Other**, not Legacy, although its control `pqc-5.1` is Legacy. `legacy` means weak cryptography in use or accepted today, and a missing enforcement policy is a hardening gap that nearly every domain has, so counting it as `legacy` would hide the weak cryptography that matters. The other rules of `pqc-5.1` (the legacy VPN IKE groups and IPsec ciphers) stay under Legacy. The rule's severity and the control's grading in Cloud Security are unchanged, and observed plaintext SMTP in the [email worklist](#the-email-worklist) stays `legacy`.

### Internet-facing assets first

Weak cryptography on a service exposed to the internet is more urgent than the same finding on an internal host. The **Internet-facing** filter at the top of the page limits the headline, the counts and the fixes to assets known to be internet-facing. The filter is kept in the address of the page (`?exposure=internet-facing`), so you can share or bookmark that view.

| Source | An asset is internet-facing when |
|---|---|
| Vulnerability Reporting, Host Posture | The host has the [asset tag](../2-sensors-deployment/asset-tags.md) `lc:asset:exposure:internet-facing`. |
| Cloud Security | Cloud Security found the resource reachable from the internet. |

LimaCharlie does not guess: an asset outside this view is not proven to be internal. A host that nobody tagged is left out, so tag your internet-facing hosts, for example through the installation key. When a source cannot say which of its assets are exposed, the page says so instead of showing zero.

The filter does not change the exports: they always cover all assets.

### Findings grouped by fix

Within each band (Legacy, Key exchange, Short EC keys, Signatures, Other or Unknown), the page lists each fix once, instead of once per host. Unknown holds the findings the source could not decide, such as a distribution build that may carry a backported fix. Each source groups its findings its own way, and every count comes from the source's own totals, so it is exact:

| Source | One fix is |
|---|---|
| Vulnerability Reporting | One product at one readiness level (for example, one OpenSSL line that cannot negotiate a post-quantum key exchange). |
| Host Posture | One rule. |
| Cloud Security | One rule. |

Each fix shows its number of affected assets, its fix text and its severity. A fix that affects internet-facing assets shows how many. Within each source, fixes with an internet-facing asset come first, then those with the most affected assets, then the more severe (Cloud Security fixes are not sorted by severity). Fixes about TLS or SSH carry that label. When a band has more than one kind, a **Protocol** filter shows only TLS, only SSH, or only the others (such as VPN, mail and root certificates), because different teams often own them. A source shows its first ten fixes; **Show more fixes** reveals more. **Show the N affected assets** expands a fix into the assets it covers, each with an **Open** link to the finding in its own product, and the list loads more as you ask. A source with no finding in the selected band is not given an empty section: one line, **No findings in this band from:** followed by the sources, says so. The post-quantum status of a fix is shown only when the findings of the band differ in status.

The fix text is shown in full instead of cut to a line:

- A fix with several steps is numbered.
- Files and commands (multi-line text after a colon, or text in backticks) are shown as code blocks with a **Copy** button.
- The command that checks a Vulnerability Reporting fix on the host appears as **Check the fix**.
- The **Upgrade to:** line appears only when the finding has no other fix text.
- A Cloud Security fix shows the steps written for its first affected resource, and names that resource with its provider, account and region ("Steps written for one of the 3 affected resources: my-project (GCP · my-project / global). Each resource has its own steps in Cloud Security."), because those steps name that resource's domains and selectors.
- The fix for a mail domain without MTA-STS has four steps, testing first and enforcing last: serve the policy file in `testing` mode, publish the `_mta-sts` DNS record, publish the `_smtp._tls` (TLS-RPT) record so reports show what would have failed, then change the policy to `enforce`.

### Which add-ons fill which section

The page works with any mix of the add-ons, including none: an organization that only runs the endpoint sensor ("EDR only") gets the page and the network upgrade worklist, as long as the person can read events (the `insight.evt.get` permission). Each add-on fills one part of the page:

| Section of the page | Add-on that fills it |
|---|---|
| Findings by priority, Vulnerabilities rows | [Vulnerability Reporting](../5-integrations/extensions/limacharlie/vulnerability-reporting.md#post-quantum-crypto-readiness) |
| Findings by priority, Host Posture rows | [Host Posture](../5-integrations/extensions/limacharlie/host-posture.md#post-quantum-readiness-rules) |
| Findings by priority, Cloud Security rows | [Cloud Security](../cloud-security/pqc-readiness.md) |
| Observed in traffic, network upgrade worklist | None: the endpoint sensor's `NETWORK_CRYPTO` events (Linux, and macOS from sensor 5.5; Windows not yet), once `NETWORK_CRYPTO` is in the organization's exfil rules |
| Observed in traffic, email worklist | [Email Security](../email-security/messages.md#the-drawer) |

A section whose add-on the organization does not have is never shown as zero or as clean. The by-source table says **Not subscribed**, the totals count only the sources that answered, and the page lists the add-ons that are not enabled in one line below the findings (**Add-ons not enabled, so not counted here:**), each name linking to its page in the Marketplace, where an administrator can subscribe. Only when no section can be read does the page expand that list to say what each add-on would add. The exports leave those sources out and say so: the CBOM records each one as excluded with its reason in its metadata properties, and the CSV export names them in the notice shown after the export. Only when no section at all can be read (no add-on, and no permission to read events) does the page show an empty state, with the same links.

### The network upgrade worklist

The **Observed in traffic** section turns the `NETWORK_CRYPTO` handshakes of the window into a list of places to upgrade, sorted by who has to act. The search backend computes it over the whole window. Each row covers one process (or one external server) with one protocol, version, algorithm and status, and gives:

- **Where**: the process and its port, the program and how many destinations it reached, or the external server and how many of your processes reached it. A process the sensor did not report shows as **Unknown process** and is still counted.
- **Negotiated**: the status (`legacy`, `classical` or `unknown`), the protocol version and the algorithm: the key exchange, or for a `legacy` row the weak item that was found.
- **Service Support** (connections your services accepted): whether the service itself does post-quantum key exchange, see [What Service Support means](#what-service-support-means).
- **Hosts**: the number of hosts in exactly that row. A host can appear in several rows.
- **What to do**: the change to make, written for that row's protocol and version.
- **View hosts**: opens the Query Console on a search that lists the hosts of that row.

Rows that use `legacy` crypto (broken or deprecated, such as TLS 1.0 or a SHA-1 Diffie-Hellman) are marked urgent and listed first in every section, then the services seen exposed to the internet. The top of the list gives the number of legacy rows and how many of them are on a service exposed to the internet, or says there was none in the window. It also counts the handshakes that already used a hybrid or post-quantum key exchange ("N handshakes already used post-quantum key exchange").

The list has its own two filters, separate from the one at the top of the page: internet-facing, and TLS or SSH. The internet-facing one hides the software and the external services, because exposure does not apply to connections your hosts make. Both apply to the complete result, without a new search, and leave the totals above them as they are.

The sections, most actionable first. Sections that are for awareness only, where nothing changes on your side, are collapsed by default:

| Section | What it lists | Who acts |
|---|---|---|
| **Your services to upgrade** | Services on your hosts that accepted connections with a classical key exchange because the service does not support a post-quantum one (`UPGRADE_TARGET` `server` or `both` on inbound connections), and every service that accepted `legacy` crypto, whichever side was behind. One row per process, port and negotiated parameters. | You. For `legacy` crypto, change what is weak on the service: the protocol version or cipher, the key exchange, the signature algorithm, the SSH host key or the certificate. For TLS, enable the `X25519MLKEM768` hybrid group (OpenSSL 3.5 and later and Go 1.24 and later offer it by default) or upgrade the TLS library; a service still on TLS 1.2 needs TLS 1.3 first. For SSH, enable `mlkem768x25519-sha256` or `sntrup761x25519-sha512` in `KexAlgorithms`, or upgrade to OpenSSH 9.9 or later. |
| **Your software to upgrade** | Programs on your hosts whose TLS or SSH stack did not offer a post-quantum key exchange when connecting out (`UPGRADE_TARGET` `client` or `both` on outbound connections), and programs whose connection used `legacy` crypto although its key exchange was post-quantum. One row per program. | You. Upgrade the program or its TLS or SSH library, or turn the hybrid group on in its configuration. A program that connected with TLS 1.2 or older needs TLS 1.3. For `legacy` crypto, fix the weak item on the server if it is yours, or make the program refuse it. |
| **External services without post-quantum** | Servers your software reached that refused the post-quantum key exchange it offered (`UPGRADE_TARGET` `server` on outbound connections). One row per server. | The server's owner. Upgrade it if it is yours; otherwise ask the provider. Nothing changes on your hosts. |
| **Clients connecting without post-quantum** (collapsed by default) | Clients that connected to your services without offering a post-quantum key exchange (`UPGRADE_TARGET` `client` on inbound connections). Rows with `legacy` crypto are under **Your services to upgrade** instead. One row per process, port and negotiated parameters. | Usually nobody: these are remote clients you do not control. Upgrade them if they are yours. |
| **Services using post-quantum** (collapsed by default) | Services on your hosts that selected a hybrid or post-quantum key exchange with a client that offered it. One row per process, port and negotiated parameters. | Nobody. The same service can also be listed above for clients that did not. |

Each section shows its number of rows and the first ten; **Show more** adds ten at a time, over the complete result.

The fix text comes from the structured fields of the event (direction, `UPGRADE_TARGET`, protocol and version), not from the sensor's `REMEDIATION` text.

#### What Service Support means

A library that supports `X25519MLKEM768` proves little: the group can be off, or never selected. The **Service Support** column states what the handshakes prove:

| Value | What was seen |
|---|---|
| **Post-quantum on** | The service selected a post-quantum key exchange in this row, or with other clients on at least as many hosts and with no sign of it answering without. For SSH, where both sides send their full list, the service offers one. |
| **Not on everywhere** | The same process and port selected it with some clients, but answered without it where it was the side behind, or was seen selecting it on fewer hosts than the row has. |
| **Post-quantum not on** | TLS: a client offered a post-quantum key exchange, or TLS 1.3, and the service answered without it. SSH: the service's list has no post-quantum key exchange. |
| **Not tested** | No connection of the service shows either, usually because its clients did not offer it. |

The rows of one service (same process and port) are read together, over all your hosts. A row that itself used post-quantum always reads **Post-quantum on**, even when another row of the service reads **Not on everywhere**. "At least N hosts" is the largest group of hosts where the service selected it; they are not always the hosts of the row.

#### Which services are exposed to the internet

A row of a service on your hosts is marked **Internet-facing** when, in the window, a client with a public address made a connection of that row, or when the host has the tag `lc:asset:exposure:internet-facing`. When only some of the row's hosts are exposed, the row gives their number and a second link lists them. In this list the tag counts from the events sent after you add it.

When the exposure was seen only in another row of the same process and port, the row reads **Internet exposure seen in another row of this service**. It may be on another host, so the filter does not keep that row.

The other rows read **No internet exposure seen**. That is not proof that a service is internal: the sensor keeps only a few client addresses per service each day, and behind a load balancer or a proxy the service sees the address of the proxy. The address ranges Google Cloud uses for its load balancers and health checks, and the address Azure uses for its health probe, are not counted as internet clients. Tag the hosts you know to be exposed.

#### Results are kept, and running again

The result of the last completed run is kept for each worklist (network or email) and time range, so opening **View hosts** or **View messages** in the Query Console and coming back with the browser's Back button shows the same result, without a new search. The panel says when it ran (for example, **Ran 12 minutes ago**). The result is kept for 12 hours in the memory of the browser tab, so reloading the page, or opening it in another tab, starts over. Nothing is re-run on its own. **Run again** runs the searches again, after the same cost estimate and confirmation as a first run, and billed by events scanned like it.

#### When there are no `NETWORK_CRYPTO` events

An organization whose sensors do not send `NETWORK_CRYPTO` has nothing for this worklist to read. The empty state then offers a **Collect NETWORK_CRYPTO** button, which adds the rule `crypto-readiness-network-crypto` to the organization's [exfil rules](../5-integrations/extensions/limacharlie/exfil.md#network-crypto-telemetry) (the Event Collection rules in the console). The rule collects `NETWORK_CRYPTO` from Linux and macOS sensors. A confirmation dialog comes first; know that:

- The button is offered to a person with both the `ext.conf.get` and `ext.conf.set` permissions, the ones the Event Collection page needs, in an organization subscribed to the Exfil extension. Anyone else sees a link to the Event Collection rules instead.
- It adds event volume, and events are billed like any others.
- Linux hosts, and macOS hosts running sensor 5.5 or later, send the event. Windows hosts do not yet.
- If a rule already collects `NETWORK_CRYPTO`, the page names that rule instead of offering the button.

The worklist fills once sensors have received the rule and seen connections; run the summary again after that.

### The email worklist

The **Mail transport and signatures** panel of **Observed in traffic** lists the `legacy` mail crypto (weak even today) that Email Security recorded on the messages of the window, sorted by who has to act. It reads two fields of the message's [`crypto` object](../email-security/rule-reference.md#crypto), each a `;`-separated list of the message's legacy items with who owns each one:

- `crypto.legacy_signature_keys`: one entry per legacy signature, `owner|kind|domain|selector|crypto_algorithm|key_bits|legacy_reason`. The owner is `org` (mail you sent, outbound or internal, signed by a domain aligned with the From address), `sending_service` (mail you sent, signed by another domain, such as an email-sending service's shared key) or `external` (mail you received from outside). Your own domain's key therefore shows as `org` on your internal mail and lands in **DKIM keys to rotate**.
- `crypto.transport.legacy_hop_keys`: one entry per legacy hop, `owner|by|transport|tls_version|legacy_reason`. The owner is `org` (your mail server), `provider` (your mail provider's server) or `external` (a third party's relay).

The search backend groups the messages of the window by these lists and the sender domain, so every count is exact: a message counts once per key, once per server and once per partner.

The headline states the problem: **"N messages (x%) carried legacy email crypto"**, or says "No legacy email crypto found in the last N days". It is marked **Urgent** only when there are rows under **DKIM keys to rotate** or **Your mail servers with weak connections**. Otherwise a note says none of it is yours to fix and the items are listed for awareness.

| Section | What it lists | What to do |
|---|---|---|
| **DKIM keys to rotate** | One row per signing key with legacy crypto (an RSA key under 2048 bits, or SHA-1), with its domain and selector, algorithm and key size, why it is weak, and how many messages it signed. Keys of your own domain come first, then keys of sending services, named by the domain they sign as. | Your domain's key: publish a new key under a new selector, switch signing to it, then retire the old selector. Use an RSA key of 3072 bits or more where your provider supports it, and 2048 bits otherwise. A 2048-bit key that only signs with `rsa-sha1` needs signing switched to `rsa-sha256`. A sending service's key: set up custom DKIM for your domain at that service. |
| **Your mail servers with weak connections** | One row per server of yours that sent or accepted mail without TLS, with TLS older than 1.2, or with a weak cipher suite or key exchange, with each kind of weak connection seen there and the number of messages. | Without TLS or with old TLS: require TLS 1.2 or later on that server, and enable TLS 1.3 where it supports it. Weak cipher suite: turn off RC4, 3DES and CBC with SHA-1. Weak key exchange: use the `X25519MLKEM768` hybrid group where the server supports it, otherwise ECDHE on P-384 or a standard Diffie-Hellman group of 2048 bits or more. |
| **Provider hops** | Weak hops recorded by your mail provider's own servers, shown only when there are some. Collapsed by default. | Nothing on your side: listed for awareness. |
| **Partners sending you mail insecurely** (collapsed by default) | One row per sender domain whose mail reached you with a legacy DKIM signature or over a weak connection on their side (no TLS, old TLS, a weak cipher suite or key exchange), with the keys and relays involved. | Ask them to fix it. For a relay that sent without TLS, you can also require TLS for mail from that domain in your mail settings. |

Each row's **View messages** opens the Query Console on a search of exactly the messages behind it. Each section shows ten rows at a time; **Show more** adds ten more, over the complete result.

ARC seals and ARC message signatures are added in transit by forwarders and mailing lists. They do not decide whether mail from your domain authenticates, so they are not rows: the panel only says how many messages carried a legacy one.

Messages collected before Email Security recorded these two lists have no per-key detail. They still count in the top line, which reads `crypto.pq_status`. When the window has messages without per-key detail, the panel says how many and an empty section reads "None found among the messages with per-key detail", never "none found". Messages with no `crypto` object at all (stored before it existed, or with neither a Received header nor a signature) are not counted anywhere on the panel.

The panel also notes three limits:

- **Post-quantum status of mail transport is mostly unknown.** Few mail servers write the key exchange into the `Received` header, so most hops read `unknown`, not `classical`.
- **DKIM has no post-quantum standard yet.** A classical DKIM key (RSA 2048 bits or more, Ed25519) is not a finding. For new keys use RSA, because NIST disallows Ed25519 after 2027: 3072 bits or more where your provider supports it, and 2048 bits otherwise.
- **Delivery to your recipients is not visible.** Your copy of a sent message does not show how the recipient's server received it. Publish [MTA-STS](https://datatracker.ietf.org/doc/html/rfc8461) and [TLS-RPT](https://datatracker.ietf.org/doc/html/rfc8460) for your domains to require TLS on delivery and get reports when it fails.

### Exports

The page exports a CSV of every source and a CycloneDX 1.6 cryptographic bill of materials (CBOM) for the organization: algorithms, vulnerable libraries, host and cloud TLS and IKE configurations, network handshakes and certificates. Key material is never included. An export contains only what you can see: when your access scopes may hide some Cloud Security results, the page warns you, and the CBOM metadata carries the property `limacharlie:source:cloud_inventory:access_limited`.

Once a worklist was run, both files carry its rows. In the CSV each network worklist row has `source` `network`, its `section` (`services`, `software`, `external`, `clients` or `ready`), the process, port or destination, `tls_version`, the host and observation counts, the status and algorithm, and the fix in the `Remediation` column; `source_ref` holds the LCQL that lists its hosts. Rows of the sections `services`, `clients` and `ready` also have `service_pq` (`enabled`, `partial`, `not_enabled` or `not_tested`) and `internet_hosts`, the number of the row's hosts seen exposed to the internet (0 means none was seen, not that the service is internal). The CBOM has one protocol component per row of your own services (those already using post-quantum included), software and clients, with the same two values as properties. External servers are not assets of your organization, so they are in the CSV only. Email worklist rows have `source` `email`, their `section` (`dkim`, `servers`, `providerHops` or `partners`), the key, server or sender domain, `owner`, `legacy_reason`, the message count and the fix; `source_ref` holds the LCQL that lists their messages. The CBOM carries your own domain's DKIM keys (as public keys, with algorithm and size) and your own mail servers' weak connections. Sending services' keys, provider hops and partners are not assets of your organization, so they are in the CSV only. A worklist that was not run is listed as left out of both files.

## Rolling it out across many organizations

Everything here is declared in configuration, so one change applies the same way to every organization. There is no per-organization testing step and nothing that tunes itself. Each tenant still needs the Host Posture pack installed and the Vulnerability Reporting extension subscribed, and the opt-in event (`NETWORK_CRYPTO`) and the compliance assignment need a decision. The rest is on once those are in place.

!!! note "Availability"
    The endpoint fields (`cert_store_list` and `CODE_IDENTITY` cryptography, `NETWORK_CRYPTO`) require endpoint agent 5.5.0 or later. Older sensors send none of them. `NETWORK_CRYPTO` is captured on Linux and macOS. It also reads the certificate and key exchange of TLS 1.2 handshakes and the STARTTLS upgrade of mail, LDAP and PostgreSQL connections, and it names short-lived processes. Capture on Windows is coming in a later sensor release. The Cloud Security checks (`pqc` and `mail_crypto`) are live, including Cloud VPN, CloudHSM, IAM certificates, Key Vault certificates and VPN ciphers, see [Cloud Security: post-quantum readiness](../cloud-security/pqc-readiness.md).

| Product | What to do in each tenant | How to do it for many |
|---|---|---|
| **Host Posture** | Install the default pack: `limacharlie host-posture install-defaults` (add `--update` where the pack was installed earlier). The rules carry the tag `threat-pack:pqc-readiness` | Run the command in a loop over your organizations, or keep the `host_posture_rule` records in [Git Sync](../5-integrations/extensions/limacharlie/git-sync.md) so each tenant receives them |
| **Vulnerability Reporting** | Subscribe to the extension and to [Reliable Tasking](../5-integrations/extensions/limacharlie/reliable-tasking.md), which it needs to task sensors. The rules ship inside it and apply on the next package scan | Subscribe each tenant to both extensions. There is nothing to configure |
| **Endpoint: certificates and signatures** | `cert_store_list` and `CODE_IDENTITY` carry the new fields once sensors run agent 5.5.0 or later. Task `cert_store_list` with [Reliable Tasking](../5-integrations/extensions/limacharlie/reliable-tasking.md) by tag to inventory the trust stores of a fleet, even hosts that are offline now. The default [exfil rules](../5-integrations/extensions/limacharlie/exfil.md) do not include its reply, so add `CERT_STORE_LIST_REP` to yours first | A D&R rule on `CODE_IDENTITY` where `event/SIGNATURE/SIGNATURE_DIGEST_ALGORITHM` is `SHA-1` finds binaries signed over SHA-1. Ship it in a rule set or your Git Sync repository |
| **Endpoint: network crypto** | Add an [Event Collection Rule](../5-integrations/extensions/limacharlie/exfil.md#network-crypto-telemetry) that lists `NETWORK_CRYPTO` for Linux and macOS (`linux` and `mac`). On macOS the sensor's network content filter must also be enabled and approved, for example by MDM. Without the rule, no sensor runs the capture | The `exfil_rules` of `extension_config/ext-exfil` is an ordinary hive record, so it travels in [Git Sync](../5-integrations/extensions/limacharlie/git-sync.md). Start with a tag if you want a subset. Pair it with the [`pqc-legacy-network-crypto` rule](../8-reference/edr-events.md#network_crypto), which reports each weak handshake once a week per process and destination |
| **Cloud Security** | Connect the providers as usual. The inventory fields and the extra cloud resources fill in on each connection's next sweep. Assign or report on the `pqc-readiness` framework: `limacharlie cloudsec compliance report --framework pqc-readiness` | Keep the Cloud Security policy records in Git Sync like the rest of your configuration. `limacharlie cloudsec fleet overview` rolls risk up across tenants |
| **Email Security** | Nothing to switch on: the `crypto` object is written on every message from the release that added it. Messages stored earlier show "not recorded" | Author any `dr-mail` rule that reads `crypto` once, in the hive, and sync it to every tenant |

Reading the results at scale:

- Host Posture and Vulnerability Reporting filter and page on the server, so one query or script covers a fleet. Vulnerability Reporting also accepts a sensor selector, to scope a query to a tag or platform.
- LCQL over `NETWORK_CRYPTO` answers fleet questions in one query per tenant (see the [saved readiness queries](../8-reference/edr-events.md#network_crypto)).
- The inventory CSV from Cloud Security carries the crypto columns, one export per tenant.

## What this does not cover

- **Live connections are only seen on Linux and macOS endpoints that send `NETWORK_CRYPTO`.** Elsewhere the inventory looks at software versions, configuration files, certificates and cloud settings, so a connection that falls back to a classical key exchange is not reported as such. `NETWORK_CRYPTO` reads the unencrypted start of a connection, so it reads the certificate of a TLS 1.2 handshake but not that of a TLS 1.3 handshake, which is encrypted. Capture on Windows is coming in a later sensor release.
- **Certificate authorities and firmware signing are only partly inventoried.** `cert_store_list` reports what each host trusts and its algorithms, and `CODE_IDENTITY` the signature on each binary. Host Posture reports the trusted authorities with [weak or small keys](../5-integrations/extensions/limacharlie/host-posture.md#trusted-certificate-authority-rules). Whether a certificate authority can issue post-quantum certificates, and re-signing firmware, are controls you attest to in the `pqc-readiness` framework.
- **Mail is judged from what headers claim.** The transport and signature cryptography of a message is read from its headers, and a header is whatever the relay or sender wrote. The Cloud Security mail checks read your published DNS, not a live session.
- A finding that says a version "supports but does not use by default" cannot see the configuration. Pair it with the matching Host Posture rule where one exists.
