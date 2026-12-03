# Post-Quantum Cryptography Readiness

LimaCharlie reports where your estate is not ready for post-quantum cryptography, and what to change. The reports are an inventory and a posture check. They are not per-connection alerts: nearly all cryptography in use today is RSA or elliptic-curve, and flagging every use would bury the findings that matter.

This page explains why the work matters, the words every LimaCharlie product uses for it, how to decide what to fix first, and where to see the findings.

## Why now

A quantum computer large enough to break RSA and elliptic-curve cryptography does not exist yet. Two things make it a problem to work on today:

- **Recorded traffic can be decrypted later.** An adversary who stores encrypted traffic now can decrypt it once such a computer exists ("harvest now, decrypt later"). Anything that must stay secret for years is exposed through the key exchange used today.
- **Deadlines are set.** The standards bodies have published algorithms and dates, so migration is planned work with a schedule.

The sources worth knowing:

- **NSA, "Immediate Actions to Push Toward Post-Quantum"** (publication PP-26-4956, 2 December 2026, with a joint statement from NSA, CISA and the Office of the National Cyber Director). It recommends that organizations inventory their cryptography across TLS, IPsec, SSH, PKI and code signing; move servers to TLS 1.3 with post-quantum or hybrid key exchange; use post-quantum capable certificate authorities and roots of trust; reissue X.509 certificates and re-sign firmware; take vendor updates that disable legacy defaults; and isolate systems that cannot be upgraded while detecting residual weak cryptography on the network.
  <!-- TODO(pqc-docs): add the direct nsa.gov link to PP-26-4956 once the publication URL is confirmed. -->
- **NSA CNSA 2.0** names the approved algorithms: ML-KEM-1024 for key establishment, ML-DSA-87 for signatures, LMS and XMSS for firmware and software signing, AES-256, and SHA-384 or SHA-512. See the [CNSA 2.0 FAQ](https://media.defense.gov/2022/Sep/07/2003071836/-1/-1/0/CSI_CNSA_2.0_FAQ_.PDF).
- **NIST IR 8547, "Transition to Post-Quantum Cryptography Standards"** (final, October 2026) says NIST will deprecate quantum-vulnerable public-key cryptography after 2030 and disallow its use under NIST standards and guidelines after 2035. See [NIST IR 8547](https://csrc.nist.gov/pubs/ir/8547/final).

## What LimaCharlie does about it

The goal is to tell you, per host, which cryptography is weak today and which is merely quantum-vulnerable, with the exact change that fixes it: a version to upgrade to, a policy name, a configuration line.

Findings are an inventory:

- Nothing is raised per connection.
- A finding says what is wrong on which host, why it matters, and what to do.
- Findings are declared in configuration and apply to every organization the same way. There is no per-organization tuning step. A managed service provider with thousands of tenants runs one command per organization for Host Posture (see [Rolling it out](#rolling-it-out-across-many-organizations)) and nothing at all for Vulnerability Reporting.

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
| `classical` | Quantum-vulnerable but acceptable today. | RSA 2048 or larger, ECDSA and ECDH on P-256 or larger, X25519, Ed25519, Diffie-Hellman 2048 or larger |
| `legacy` | Weak even today. | RSA below 2048, DSA, TLS before 1.2, SSLv2 and SSLv3, SHA-1 signatures, 3DES, RC4, CBC with SHA-1, Diffie-Hellman below 2048 |
| `unknown` | The available data does not tell. | A distribution build that may carry a backported fix |

### `crypto_algorithm`: the algorithm itself

A normalized name such as `RSA-2048`, `ECDSA-P256`, `Ed25519`, `X25519`, `X25519MLKEM768`, `ML-KEM-768`, `ML-DSA-65`, `TLS1.2` or `TLS1.3`. Some findings describe a group of algorithms and use a joined label such as `RC4/3DES/CBC-SHA1`.

## What to fix first

Work in this order.

1. **`legacy` first.** These are weak today, with or without a quantum computer. They are also usually the cheapest to fix: remove a line from a configuration file.
2. **Key exchange next** (`crypto_use` is `key_exchange`, `pq_status` is `classical`). This is the harvest-now-decrypt-later exposure. Moving a server or client to a software version that negotiates a hybrid key exchange by default protects recorded traffic without touching certificates.
3. **Signatures and certificates last.** A forged signature needs a quantum computer at the time of the attack, not before, and post-quantum certificate infrastructure is still being built. Inventory these and plan; do not rush them.

Many `classical` findings can wait for a normal upgrade cycle. A `legacy` finding or a `key_exchange` finding on a system that carries long-lived secrets is the one to act on.

## Where findings show up

| Product | What it checks | What you see | Page |
|---|---|---|---|
| **Host Posture** | Configuration files on the host: the SSH server, nginx and Apache | One result per host and rule, with `crypto_use`, `pq_status` and `crypto_algorithm` in the evidence | [Host Posture: post-quantum readiness rules](../5-integrations/extensions/limacharlie/host-posture.md#post-quantum-readiness-rules) |
| **Vulnerability Reporting** | The installed versions of cryptographic libraries, tools, browsers, and the TLS stack of Windows and macOS | Crypto readiness findings, in the web app and through the API | [Vulnerability Reporting: post-quantum crypto readiness](../5-integrations/extensions/limacharlie/vulnerability-reporting.md#post-quantum-crypto-readiness) |

The two are complementary. Vulnerability Reporting knows what software is installed and whether that version can do a post-quantum key exchange at all. Host Posture reads what the configuration does with it: a server on a modern OpenSSH can still pin a key-exchange list that turns the hybrid off.

<!-- TODO(pqc-docs): add Cloud Security mail signing and transport crypto (DKIM key size, MTA-STS, DANE) once the mail_crypto area is live in production. -->
<!-- TODO(pqc-docs): add Email Security findings once they ship. -->
<!-- TODO(pqc-docs): add endpoint network crypto telemetry (TLS and SSH handshake capture) once it ships; today it is a design only. -->

## Rolling it out across many organizations

- **Host Posture.** Install the default pack in each organization with `limacharlie host-posture install-defaults`, or run it with `--update` in organizations that already installed it. See [Host Posture](../5-integrations/extensions/limacharlie/host-posture.md#the-default-rule-pack). Rules carry the tag `threat-pack:pqc-readiness`, so you can find them in each hive.
- **Vulnerability Reporting.** Subscribe to the extension. The rules ship inside the extension and apply to every host on its next package scan. There is nothing to configure and no per-organization step.
- **Reading the results.** Both products filter and page on the server, so one query or script covers a fleet. Vulnerability Reporting also accepts a sensor selector, to scope a query to a tag or platform.

## What this does not cover

- The inventory looks at software versions and configuration files. It does not observe live connections, so a connection that falls back to a classical key exchange is not reported as such.
- Certificate chains, certificate authorities and firmware signing are not inventoried yet.
- A finding that says a version "supports but does not use by default" cannot see the configuration. Pair it with the matching Host Posture rule where one exists.
