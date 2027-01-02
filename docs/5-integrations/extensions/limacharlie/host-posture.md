# Host Posture

## Overview

Host Posture checks your Windows, macOS and Linux sensors for misconfigurations: a firewall that is off, an SSH server that allows root login, a kernel setting that leaves a known exploit open. It tells you which hosts fail which check, shows the evidence, and says how to fix it.

- The checks are **rules** stored in your organization's [`host_posture_rule`](../../../7-administration/config-hive/host-posture-rule.md) hive. You install LimaCharlie's default pack, edit it, and add your own.
- Rules run **on the host**, by the sensor. They only read: a rule cannot name or choose a command to run, and cannot change anything on the host. Only what a rule reports leaves the host: its evidence, its instance strings and the message of an expression error.
- For each scan, the sensor starts its own evaluator, `posture_eval` (`posture_eval.exe` on Windows), as a separate process. Where a rule needs them, the sensor also runs fixed system tools: `rpm` on a Linux host with an RPM database, for rules that read installed packages, and `fdesetup`, `socketfilterfw` and `profiles` on macOS, for rules that read FileVault, firewall or MDM enrollment state. Expect these processes under the sensor when a scan runs.
- Hosts are checked on a **schedule** and **on demand**. Results are kept **per host**.
- If the organization is also subscribed to Cloud Security, each failing rule additionally becomes one rolled-up finding there. See [Cloud Security integration](#cloud-security-integration).

## Requirements

- The `ext-host-posture` extension subscribed in the organization. See [Enabling the extension](#enabling-the-extension).
- Windows, macOS or Linux sensors on version 5.4.4 or later. Host Posture does not scan an older sensor: it lists the host as [needing a sensor update](#why-a-host-has-no-results), and the next sweep after the update scans it. Rules that scan files or process memory with YARA, or read the installed programs of Windows, need sensor 5.4.5 or later. Windows policy rules (password and lockout policy, advanced audit policy, user rights, and Intune policy keys) need a sensor whose evaluator is 1.5, and rules that read per-user settings of logged-on users (`HKCU`) need evaluator 1.6. The [Linux root encryption and firewall rules](#linux-root-encryption-and-firewall) need evaluator 1.7. A sensor that cannot run a rule reports it `unsupported`, never passing. The exception is a 32-bit x86 Linux sensor: the evaluator does not run there, and every rule reports `error`.
- The [Exfil](exfil.md) extension (`ext-exfil`) subscribed. Sensors send their scan results only for events an exfil rule names, and Host Posture adds its own rule (`ext-host-posture-scan-replies`) for the scan reply, the `POSTURE_SCAN_REP` event, to that configuration. `limacharlie host-posture status` reports it under `scan_replies`, and says plainly when the organization's sensors cannot send results.
- [Permissions](#permissions): `host_posture.get` and `host_posture.set` for rules (saving, enabling, disabling or setting the expiry of a rule also needs `sensor.task`), and `ext.request` to scan, sweep, install the default pack and read results.

## Enabling the extension

Open the Host Posture page in the Add-Ons marketplace, choose the organization and select **Subscribe**.

Subscribing sets up the extension's adapter and the managed rules that turn findings into events and detections. It does not install any host posture rule, so by itself it checks nothing. Install the [default pack](#the-default-rule-pack) next.

## How it works

1. A **rule** says what to read on the host and what counts as a problem. Rules live in the `host_posture_rule` hive, one record per rule.
2. At each sweep the extension picks, for each sensor, the enabled rules whose platform matches and whose [scope](../../../7-administration/config-hive/host-posture-rule.md#scope) admits the sensor's tags.
3. It sends the selected rules to the sensor. A sensor accepts at most 256 rules and 512 KB per request, so a larger set is split into several requests (up to 16), each sent at least 15 minutes after the sensor answered the previous one. Enabled rules past the organization's cap of 2,000, or that a sensor's 16 requests cannot hold, are reported as an `error` result with the reason `over_capacity`, never dropped silently.
4. The sensor evaluates every rule and replies. The extension stores one result per host, rule and instance, and raises `config_finding` events when something changes.

Every rule is equally trusted. On sensor 5.4.4 and later, a rule from LimaCharlie's pack and a rule you wrote run the same way and have the same abilities. The `lc.` prefix of the pack's rule ids only tells you where a rule came from.

### Results

Every rule gets one result on every host it was evaluated on:

| Result | Meaning |
| --- | --- |
| `pass` | Everything the rule needed was read, and the host is not affected. |
| `fail` | The host has the problem. Each affected item is an instance, with its evidence. |
| `error` | The rule could not be decided, for example because a file was unreadable. An error is never treated as a pass, and it never closes an existing failure. |
| `not_applicable` | The rule does not apply to this host, for example because the software it checks is not installed. |
| `unsupported` | The sensor cannot run the rule: an older sensor or evaluator, or a platform the rule does not cover. |

A failure stays open until a later check proves it gone. A check that errors, or that cannot see the subject any more, leaves it as it was.

## The default rule pack

LimaCharlie maintains a pack of rules for common misconfigurations and for recent local-exploit preconditions. It covers, among other things, Windows credential protection, SMB and RDP settings, Defender and firewall state, Linux kernel and filesystem hardening, SSH and nginx settings, container runtime exposure, and macOS protections such as SIP, FileVault and Gatekeeper.

The pack is not applied for you. You install it into your own hive, and from then on its rules are ordinary records. After that, the extension [keeps the pack up to date](#keeping-the-pack-up-to-date) unless you turn that off. To install it:

- In the web app, open the Host Posture page and choose **Install default rule pack**.
- With the CLI:

```bash
limacharlie host-posture install-defaults
```

Both write the rules with **your** permissions, so you need `host_posture.set` and `sensor.task`, plus `host_posture.get` and `ext.request` to compare your hive with the pack.

`install-defaults` is careful with what you already have:

- A rule that is not in your hive is created and enabled. Pass `--disabled` to create them disabled and review them first, and `--id <rule id>` (repeatable) to install only some rules.
- A rule that already exists is left alone. The command lists what it skipped.
- `--update` replaces a rule with a newer version from the pack, but only a rule you have not edited. The replacement is conditional on the record not having changed since it was read. Your enabled or disabled state, expiry and comment are kept.
- A rule you edited, or one whose version is higher than the pack's, is never overwritten unless you pass `--force`.
- If a rule changes while the command runs (a new rule that appeared, or an update that lost the race), nothing is retried: the rule is skipped, and the output shows the state it is in now (`state_now`).
- `--dry-run` shows what would happen and writes nothing.

To decide what to do, the command asks the extension how each rule of your hive compares with the pack. Each pack rule is in one of these states:

| State | Meaning |
| --- | --- |
| `new` | You have no record for it. It is created. |
| `current` | Your record is the pack's rule, unedited, at the same version. Nothing to do. |
| `update_available` | Your record is unedited and the pack has a newer version. `--update` replaces it. |
| `edited` | Your record differs from what the pack installed, or has no digest tag. This is checked first. Needs `--force`. |
| `org_newer` | Your record is unedited but its version is higher than the pack's. Needs `--force`. |

Every installed rule carries a tag `lc:pack-sha256:<digest>`. The CLI also adds the tag `lc:default-pack` and a comment naming the pack version; the web app writes the digest tag only. The extension computes the digest of what it handed out, over the rule and its scope, and recognizes an edit by comparing it with the record as it is now. A rule without the digest tag, for example one you created yourself, counts as edited, and so does a pack rule whose scope you changed.

A pack rule whose scope alone you changed reads `edited` in this table, but its check is still the pack's. The extension's `pack_status` response marks it with `check_matches_pack: true`, and [automatic updates](#keeping-the-pack-up-to-date) keep its check current while keeping your scope.

Because the pack lives in your hive, you can disable a rule that does not suit your environment, change its [scope](../../../7-administration/config-hive/host-posture-rule.md#scope), or delete it. A rule you delete is not added back, and a rule you disable stays disabled, whether or not automatic updates are on.

### Keeping the pack up to date

Once your organization holds the default pack, the extension keeps it current. This is the `auto_deploy_new_rules` setting of the [extension configuration](#extension-configuration), shown in the web app as **Keep the default rules up to date automatically** on the **Host Posture > Settings** page. New installs have it on unless you set it to `false`. In an organization that installed Host Posture before this feature, automatic updates stay off until an Owner [refreshes the extension's key](#if-you-installed-host-posture-before-this-feature).

While it is on:

- A rule LimaCharlie adds to the pack is added to your hive, **enabled**.
- A pack rule LimaCharlie changes (its `version` goes up) is updated in place.

The extension checks every 30 minutes, so a pack change usually reaches your hive within half an hour of its release.

LimaCharlie keeps each pack rule's check current. You decide whether the rule runs, which hosts it runs on, and whether it is there at all:

| What you did | What the extension does |
| --- | --- |
| Never installed the pack (no rule carries an `lc:pack-sha256:` tag) | Nothing. The pack is never installed for you. |
| Deleted a pack rule | Never adds it again. |
| Left a rule out when you installed the pack | Does not add it. It stays listed as `new` in the install dialog, so you can add it yourself. |
| Disabled a pack rule | Updates its check and leaves it disabled. If you enable it later, it runs the current check. |
| Changed only a rule's [scope](../../../7-administration/config-hive/host-posture-rule.md#scope) | Updates its check and keeps your scope. |
| Changed anything else in the rule, or gave it a higher `version` than the pack's | Never touches it again. To take the pack's version, use `install-defaults --update --force` for that rule. |

An update replaces only the rule's check and its pack tag. The rule's enabled state, scope, other tags, comment and expiry are kept.

Disable a pack rule from the console, or with a tool that keeps its tags. An API update that writes only the enabled flag drops the pack tag, and the extension then treats the rule as your own and no longer updates it.

If you delete a rule in the same instant the extension updates it, the rule can come back once. Delete it again and it stays deleted.

The extension never deletes a rule. A rule LimaCharlie removes from the pack stays in your hive and keeps running until you delete it.

Only rules that LimaCharlie adds to the pack after you installed the pack are added for you, and only while the setting is on. A rule that was already in the pack when you installed it, or that was released while the setting was off, is never added for you. It shows as `new` in the install dialog, and you decide whether to add it. So a rule you left out when you installed the pack stays out. An organization that installed Host Posture before this feature, once it turns automatic updates on, starts from the newest pack rule it holds. Rules added to the pack after that one are added, including one you may have seen and left out in the install dialog since. If you do not want it, delete it, and it is not added again.

New rules arrive enabled, even if you installed the pack with **Install new rules disabled** ticked or with `--disabled`, because that choice is not stored. If you want to review each new rule before it runs, turn the setting off and add new rules yourself from the install dialog.

#### What you will see

- Rules the extension adds or updates show the extension as their author (a name starting with `_ext-host-posture-`).
- Rules it adds also carry the tag `lc:auto-deployed`, next to the pack's `lc:pack-sha256:` tag.
- A new rule opens findings, and so `config_finding` detections, on the next sweep of the hosts it applies to.
- An update moves a finding only when its result changes. An update that changes a rule's severity sends a new detection for each open finding of that rule. An update that changes how a rule names what it found closes the old findings and opens new ones.

#### Turning it off

Clear **Keep the default rules up to date automatically** on the **Host Posture > Settings** page, or set `auto_deploy_new_rules` to `false` in the [extension configuration](#extension-configuration). From then on nothing is added or updated, and nothing already added is removed.

If you turn it on again, pack rules you have not changed are brought up to date, including updates released while it was off, and rules released after that are added. Only the new rules released while it was off stay out. They show as `new` in the install dialog.

#### Checking that it works

`limacharlie host-posture status` reports `auto_deploy_new_rules` (the value in effect) and `pack_sync`:

| `pack_sync.state` | Meaning |
| --- | --- |
| `current` | Your pack rules are up to date with the pack. |
| `pending` | Not synced yet, or changes are left for the next cycle. A large pack change is written over several 30-minute cycles. A conflict that keeps coming back is retried later, at `next_retry_at`. |
| `off` | The setting is `false`. |
| `no_pack` | The organization holds no pack rule, so there is nothing to keep current. |
| `older_install` | The organization installed Host Posture before this feature, so automatic updates are off. `pack_sync.note` says so. An Owner can [turn them on](#if-you-installed-host-posture-before-this-feature). |
| `error` | The last attempt failed. `pack_sync.error` says why. The extension tries again on its own, waiting longer each time, up to once a day (`next_retry_at` says when). |

`pack_sync` also has `last_sync_at`, `added` and `updated` (rules the extension added and updated), `left_alone` (pack rules it does not touch because you deleted, left out or changed them, or because yours has a higher version), `parked` (the number of pack rules your organization's rule store refused to save), `parked_rules` (which rules, why they were refused, and when each is tried again: once a day and with the next pack release), `next_retry_at` (when the extension tries again after an error or a repeated conflict), `note` (a plain explanation, for example on `older_install`), `generation` (the pack release the extension last checked your organization against, a number that goes up with each pack release) and `pack_generation` (the pack release the extension serves now). When `generation` is lower than `pack_generation`, your organization has not caught up yet.

#### If you installed Host Posture before this feature

In an organization that installed Host Posture before automatic updates existed, automatic updates are off. While the organization holds a pack rule, the extension checks its own permissions once a day, and right after the setting is turned on, so within a day of the setting being on, `pack_sync.state` shows `older_install`, with a `note` that says how to turn automatic updates on. This is expected, not an error, and nothing is logged for it: the extension's key in that organization was made before the extension could write rules, so the extension keeps working as before and leaves your rules to you. An organization that holds no pack rule reads `no_pack` until it installs the pack.

To turn automatic updates on, an Owner of the organization refreshes the extension's key once (the call needs `billing.ctrl` and `user.ctrl`):

```bash
limacharlie extension rekey --name ext-host-posture
```

This replaces the extension's key with one that holds `host_posture.set`. It changes no setting, rule or result. Within about a day, `pack_sync.state` leaves `older_install` and the extension starts keeping the pack up to date. It reads `pending` first when many rules are waiting to be written, then `current`. If the permission check gets an unexpected answer, the state is `error`, and the check is retried after about an hour, then with longer waits. The `auto_deploy_new_rules` setting still decides from then on.

Do not unsubscribe and subscribe again to get a new key. Unsubscribing deletes the organization's stored results, and after subscribing again the rules released since you installed the pack count as already offered, so they are never added for you.

#### Rules managed as code

- `limacharlie extension config-set`, and any tool that writes the whole extension configuration, replaces it. Include `auto_deploy_new_rules` in what you write. A configuration without the field reads as on.
- If your organization's rules are managed as code (for example with [Git Sync](git-sync.md) and `--force`), set `auto_deploy_new_rules` to `false` and add pack rules to your files yourself. With the setting on, a forced sync deletes the rules the extension added, because they are not in your files, and the extension does not add them again. A push of an older copy of a pack rule undoes the update until the next pack release.

## Linux root encryption and firewall

In **Rules**, choose **Install default rule pack** and select the two Linux rules below. If you installed the pack earlier, reopen the same dialog and choose **Install selected** after checking the new rules, unless [automatic updates](#keeping-the-pack-up-to-date) already added them. Both require evaluator 1.7. Older evaluators report `unsupported` for these rules and continue to run the other checks.

- **Root encryption** (`lc.linux.disk.root-without-dm-crypt`) follows the devices backing the mounted root filesystem. LVM on LUKS passes. An encrypted data disk or an entry in `/etc/crypttab` alone cannot make an unprotected root pass. The check measures dm-crypt coverage inside Linux. A cloud provider may also encrypt the underlying disk independently.
- **Host firewall** (`lc.linux.network.firewall-inactive`) checks the live nftables and iptables rules, including rules loaded by UFW or firewalld. It looks for an inbound drop policy or a rule that can drop or reject traffic destined for the host. Enabling a service or adding container forwarding rules alone does not qualify. A pass means filtering is active on at least one IP family. It does not establish that a particular port is blocked.

See the [Linux catalog](host-posture-rule-reference.md#linux) for the values you can use in your own rules, including how to require both IPv4 and IPv6.

## Post-quantum readiness rules

Nineteen rules of the default pack are the host side of LimaCharlie's [post-quantum cryptography readiness](../../../1-getting-started/post-quantum-readiness.md) inventory. They carry the rule tag `threat-pack:pqc-readiness` and cover two areas:

- **Servers** (14 rules). They read the configuration of the SSH server, nginx and Apache, and the SSH host keys. They report settings and keys that are weak today, settings that switch off the post-quantum methods current software offers by default, and which host keys to replace first.
- **Trusted certificate authorities** (5 rules). They read the certificates each host trusts and report authorities with weak or small keys. These rules also run on Windows.

Each failing instance carries evidence fields from the [shared vocabulary](../../../1-getting-started/post-quantum-readiness.md#shared-vocabulary): `crypto_use`, `pq_status` and `crypto_algorithm`. Two SSH rules carry fewer: `pq-signatures-removed` has no `crypto_algorithm`, and `warn-weak-crypto-off` has only `crypto_use`. For the rules that judge a server setting, the algorithm shown is representative of the finding (for example `X25519`) or a joined label (`RC4/3DES/CBC-SHA1`), not read from the file. For the rules that judge a key or a certificate, it is the algorithm of that key. Each rule also carries what it judged as evidence, such as the settings or the certificates, and every rule's remediation text says what to change.

The `legacy` rules are the priority: they are weak today. The `classical` ones are quantum-vulnerable, and [NIST's dates](../../../1-getting-started/post-quantum-readiness.md#nists-dates) say how long each algorithm stays allowed. Rules about keys on elliptic curves under 384 bits (P-256, Ed25519) also carry the tag `pqc:short-curve`: NIST deprecated those curves on 30 December 2026 and disallows new signatures with them after 31 December 2027, so they come before RSA and P-384 keys.

### Server rules

| Rule | Severity | Platforms | `pq_status` | What it reports |
| --- | --- | --- | --- | --- |
| `lc.app.sshd.legacy-kex` | medium | Linux, macOS | `legacy` | `KexAlgorithms` enables `diffie-hellman-group1-sha1`, `diffie-hellman-group14-sha1` or `diffie-hellman-group-exchange-sha1`. |
| `lc.app.sshd.legacy-ciphers-macs` | medium | Linux, macOS | `legacy` | `Ciphers` or `MACs` enables CBC ciphers, `3des-cbc`, blowfish, cast128, arcfour (RC4), or the MD5, RIPEMD-160, 96-bit SHA-1 or 64-bit UMAC MACs. Plain `hmac-sha1` is not reported. |
| `lc.app.sshd.legacy-host-keys` | medium | Linux, macOS | `legacy` | A DSA `HostKey`, or `ssh-dss` or `ssh-rsa` (RSA with SHA-1) in `HostKeyAlgorithms` or `PubkeyAcceptedAlgorithms` (also read under its old name `PubkeyAcceptedKeyTypes`). |
| `lc.app.sshd.no-pq-kex` | low | Linux, macOS | `classical` | `KexAlgorithms` is a fixed list with no `mlkem768x25519-sha256` or `sntrup761x25519-sha512`, or it removes them from the defaults. |
| `lc.app.sshd.pq-kex-unavailable` | info | Linux | `classical` | No `KexAlgorithms` replacement line, and the installed OpenSSH has no hybrid in its defaults: older than 8.9, or older than 9.9 with a `-` line that removes its only hybrid. |
| `lc.app.sshd.weak-rsa-host-key` | medium | Linux, macOS | `legacy` | A host public key in `/etc/ssh` is an RSA key under 2048 bits. |
| `lc.app.sshd.short-curve-host-key` | info | Linux, macOS | `classical` | The host public keys in `/etc/ssh` include an Ed25519 or ECDSA P-256 key, and none is a post-quantum key. Tagged `pqc:short-curve`. |
| `lc.app.sshd.no-pq-host-key` | info | Linux, macOS | `classical` | None of the host public keys in `/etc/ssh` is a post-quantum key, and none is Ed25519 or P-256 either: they are all RSA, P-384 or P-521. |
| `lc.app.sshd.pq-signatures-removed` | low | Linux | `classical` | OpenSSH is 10.6 or later, but `HostKeyAlgorithms` or `PubkeyAcceptedAlgorithms` leaves out `ssh-mldsa44-ed25519`. |
| `lc.app.sshd.warn-weak-crypto-off` | low | Linux, macOS | None | `WarnWeakCrypto` is off, so the SSH server no longer logs the clients that connect without a post-quantum key exchange. You need that log to find old clients. |
| `lc.app.nginx.no-pq-tls` | low | Linux | `classical` | `ssl_protocols` leaves out TLSv1.3, or `ssl_ecdh_curve` or `ssl_conf_command Groups` pins a list with no ML-KEM hybrid. |
| `lc.app.apache.no-pq-tls` | low | Linux | `classical` | `SSLProtocol` leaves out TLSv1.3, or `SSLOpenSSLConfCmd Groups` or `Curves` pins a list with no ML-KEM hybrid. |
| `lc.app.apache.legacy-tls` | medium | Linux | `legacy` | `SSLProtocol` enables SSLv3, TLSv1 or TLSv1.1, by name or through `all` without removing each of them (the stock `all -SSLv3` still leaves TLS 1.0 and 1.1 on), where the installed OpenSSL would serve them. |
| `lc.app.apache.legacy-ciphers` | medium | Linux | `legacy` | `SSLCipherSuite` enables RC4, 3DES or DES, export, NULL, MD5, SEED, IDEA, or CBC-with-SHA-1 suites (names ending in `-SHA`). A name removed with `!` or `-` is not reported. |

OpenSSH offers `sntrup761x25519-sha512` by default from 8.9, prefers it from 9.0, adds `mlkem768x25519-sha256` in 9.9 and makes it the default in 10.0 ([OpenSSH release notes](https://www.openssh.com/releasenotes.html)). OpenSSL 3.5 and later add the hybrid TLS groups `X25519MLKEM768`, `SecP256r1MLKEM768` and `SecP384r1MLKEM1024` to their default group list ([OpenSSL 3.5 notes](https://www.openssl.org/news/openssl-3.5-notes.html)). So for the `no-pq` rules, the usual fix is to delete the pinned line and upgrade the software. If you must keep a list, name the hybrid first, as each rule's remediation shows.

The host key rules read only the public halves of the keys (`/etc/ssh/ssh_host_*_key.pub`), never the private keys. `short-curve-host-key` and `no-pq-host-key` never report the same server. OpenSSH creates an Ed25519 and a P-256 host key by default, so expect `short-curve-host-key` on almost every SSH server: it is an inventory of which servers to move, not an alarm. Adding a post-quantum host key (`ssh-mldsa44-ed25519`, OpenSSH 10.6 or later) closes either one, even while the old keys stay for older clients. On most hosts the first step is an OpenSSH upgrade.

### Trusted certificate authority rules

These five rules run on Linux, Windows and macOS and need evaluator 1.4 (sensor 5.5.0 or later). An older sensor reports them `unsupported`. Each trust store with a matching authority is one instance, and its evidence lists the certificates by subject and SHA-256. Expired certificates are not reported.

| Rule | Severity | `pq_status` | What it reports |
| --- | --- | --- | --- |
| `lc.trust.roots.legacy-crypto-admin` | medium | `legacy` | An authority your side added has weak cryptography: an RSA key under 2048 bits, a DSA key, an elliptic-curve key under 256 bits, or, when it is not self-signed, an MD2, MD4, MD5 or SHA-1 signature. |
| `lc.trust.roots.legacy-crypto-vendor` | low | `legacy` | The same weaknesses, in an authority the operating system or a runtime such as Java ships. |
| `lc.trust.roots.short-curve-admin` | low | `classical` | An authority your side added is not weak today, but its key is on an elliptic curve under 384 bits, such as P-256 or Ed25519. Replace it before the end of 2027. Tagged `pqc:short-curve`. |
| `lc.trust.roots.small-key-admin` | low | `classical` | An authority your side added is not weak today, but its RSA key is under 3072 bits, for example RSA-2048. Plan its replacement. |
| `lc.trust.roots.p256-vendor` | info | `classical` | An authority the operating system or a runtime ships has an ECDSA P-256 key. Tagged `pqc:short-curve`. |

An authority **your side added** is a file in a CA anchor directory on Linux, an admin trust setting on macOS, or a certificate in a Group Policy or Active Directory enterprise store on Windows. Start with the three `admin` rules: you own the authority, and every host that trusts it has to learn its replacement. The `vendor` rules are an inventory. The usual fix is to keep the operating system, its CA package and your runtimes up to date.

### Standards mapping

Only three of the 19 rules map to a [standards](#standards) control, all PCI DSS 4.0: `lc.app.sshd.legacy-kex` and `lc.app.sshd.legacy-host-keys` cite requirement 2.2.7 (non-console administrative access is encrypted with strong cryptography), and `lc.app.apache.legacy-tls` cites 4.2.1. The cipher and MAC rules (`lc.app.sshd.legacy-ciphers-macs`, `lc.app.apache.legacy-ciphers`) and all the other rules carry no standards reference. A rule with no mapping never shows up in the Standards view.

### An existing nginx rule that changed

`lc.app.nginx.legacy-tls` already existed in the pack. It carries no `crypto_*` evidence fields, but its behaviour changed with the same release as `lc.app.apache.legacy-tls`, which behaves the same way:

- OpenSSL 3.1 and later refuse TLS 1.0 and 1.1 at their default security level, and so do Debian's and Ubuntu's `libssl3` (OpenSSL 3.0.x) and Ubuntu 20.04's OpenSSL 1.1.1f. On such a host the configured protocols are not served, so the rule no longer reports them.
- It still reports when the security level is lowered to 0 (`@SECLEVEL=0` in `ssl_ciphers`, `ssl_conf_command CipherString` or the system `openssl.cnf`; for Apache, in `SSLCipherSuite`, `SSLOpenSSLConfCmd` or `openssl.cnf`).
- It still reports on Debian 11 (OpenSSL 1.1.1w, which serves TLS 1.0 and 1.1), when no OpenSSL package is found, and on every Red Hat family host.

### Getting the rules

The rules are part of the default pack. If [automatic updates](#keeping-the-pack-up-to-date) are on, rules released after you installed the pack are added for you, and rules you have not edited are updated. Otherwise, `limacharlie host-posture install-defaults` creates the ones your organization does not have yet, whether or not it installed the pack before. To also bring unedited rules to their current version, add `--update`. Do this when you add the `pqc:short-curve` rules: an earlier version of `lc.app.sshd.no-pq-host-key` or `lc.trust.roots.small-key-admin` still reports the same servers and authorities as they do. See [The default rule pack](#the-default-rule-pack) for what is left alone. There is nothing else to configure.

### Limits to know about

- **`Include` is not followed.** The sshd probe reads `/etc/ssh/sshd_config`, `/usr/etc/ssh/sshd_config` and the `.conf` files of `/etc/ssh/sshd_config.d` and `/usr/etc/ssh/sshd_config.d`, and it never follows an `Include` outside those directories. The effective value across files is not computed: only the first global line of each keyword in each file is judged, and `Match` blocks are ignored. For `no-pq-kex`, a hybrid method named in any file makes the rule pass.
- **Wildcards are not expanded** in sshd lists.
- **Red Hat and Fedora crypto-policies are not read.** `/etc/crypto-policies` is a set of symlinks out of the tree the sensor reads, so a `LEGACY` policy is not seen by the sshd rules, and the legacy-TLS rules keep reporting every Red Hat family host because they cannot see whether a policy lowers the security level.
- **Package versions decide `pq-kex-unavailable` and `pq-signatures-removed`.** They use the upstream OpenSSH version in the package, since the sensor does not run `sshd`. For `pq-kex-unavailable`, a distribution that backports a hybrid method into an older OpenSSH is still reported: check with `sshd -T | grep kexalgorithms` before acting. A source-built OpenSSH is not seen.
- **The OpenSSL version behind nginx and Apache is not read** by the `no-pq-tls` rules. Removing the pinned directive is not enough on an OpenSSL older than 3.5: the library must be upgraded too.
- **Alpine is unsupported by the legacy-TLS rules.** They decide from the installed OpenSSL packages, and the sensor cannot read Alpine's package manager. This differs from a host whose package manager is readable but has no OpenSSL package: that host is still reported.
- **macOS.** The sshd rules run on macOS, except `pq-kex-unavailable` and `pq-signatures-removed`, which are Linux only: there is no package probe for OpenSSH on macOS and no verified source for which hybrid methods Apple's build offers. The nginx and Apache rules are Linux only.
- **Servers without TLS** are not told apart from servers with TLS, and a virtual host that overrides a good global value is reported on its own file.

## Scheduled and on-demand scans

### Scheduled sweeps

The extension sweeps your sensors on the `schedule` of its [configuration](#extension-configuration): daily by default, or weekly, or off. Sweeps use [reliable tasking](reliable-tasking.md), so a sensor that is offline when the sweep starts is checked when it comes back, and start times are spread out so that your fleet does not report at once.

A small organization is swept in one go. In a large one, the sweep is spread over several hours (up to 18 hours on a daily schedule), so results come in gradually. Each sensor is still checked once per day or week, as scheduled.

Rules are sent only to sensors that need them: a sweep sends each sensor the rules for its platform and its tags.

### Sweep now

Start a sweep without waiting for the schedule, for the sensors that `scope_tags` covers, or for the ones carrying given tags instead (`--tag` replaces `scope_tags` for that sweep; each rule's scope still applies):

```bash
limacharlie host-posture sweep
limacharlie host-posture sweep --tag prod --tag web
```

A sweep reaches offline sensors the same way a scheduled one does. The response gives a `job_id` and the number of sensors tasked.

If a scheduled sweep is still running, `sweep` does not start a new one. It moves the running sweep forward, which means:

- Sensors that sweep has already reached are not scanned again.
- `--tag` has no effect: the running sweep keeps the sensors it started with.

`limacharlie host-posture status` shows whether a sweep is running. To check one sensor again right away, [scan that host](#scan-one-host).

### Scan one host

Check one online sensor right away, for example after you fixed something:

```bash
limacharlie host-posture scan --sid 11111111-2222-3333-4444-555555555555
```

The response gives a `job_id`, the sensor's platform and the number of tasks issued. The scan needs the sensor to be online. Use `sweep` for sensors that may be offline. The results show up on the host as the sensor replies. A sensor that is already running a scan, or that has started 4 scans in the last hour, refuses the request and returns no result for it (see [Limits](#limits)).

## Reading the results

Results are stored per host, in a store the extension owns. You read them in the web app's Host Posture page and with the CLI:

```bash
# Counts across the org: hosts scanned and failing, results by status,
# failing by severity, enabled rules, last sweep, Cloud Security state
limacharlie host-posture results summary

# Hosts, worst first, filtered on the server
limacharlie host-posture results hosts --severity high --platform windows

# Hosts whose operating system is not identified yet
limacharlie host-posture results hosts --os-state unknown

# One host: every rule, its status, evidence and when it was first and last seen
limacharlie host-posture results host --sid 11111111-2222-3333-4444-555555555555

# Rules with their pass and fail counts, and the hosts failing one rule
limacharlie host-posture results rules --severity critical
limacharlie host-posture results rule-hosts --rule-id lc.windows.network.smb-signing-not-required --status fail

# Controls of the standards your rules check, and the hosts failing them
limacharlie host-posture results standards --status fail
limacharlie host-posture results standard cis/ubuntu-22.04/5.2.6

# Every framework and benchmark the extension knows
limacharlie host-posture results benchmarks
```

Lists are filtered and paged on the server. Use the `next_cursor` of a page, as `--cursor`, to get the next one. `--limit` defaults to 50 and is at most 200 for the host and rule lists. The `standards` commands have their own limits: see [From the CLI](#from-the-cli).

Statuses are `pass`, `fail`, `error`, `not_applicable` and `unsupported`. Severities are `critical`, `high`, `medium`, `low` and `info`.

### The Host Posture page

In the web app, **Host Posture** in the organization's menu opens six pages: **Overview**, **Hosts**, **Results by rule**, **Standards**, **Rules** and **Settings**. They show the same data as the commands above.

- **First run.** With no enabled rule, the Hosts and Results by rule pages say so and point to the Rules page, where you can install the default rule pack or write your own. With rules enabled but nothing scanned yet, the Overview and Standards pages point to **Scan** and **Sweep**.
- **Scan and Sweep failures.** If a scan or a sweep does not start, a plain notice stays on the page, with **Retry** and **Dismiss**, until you act on it. It does not disappear like a toast. When the extension did not answer, it says the scan or sweep may not have started.
- **Rule list.** The Results by rule page shows how much of the list is loaded ("50 of 110 rules loaded"), counting every rule that matches the filters, not only the pages loaded.
- **Host links.** A host opens in a side sheet whose address you can share, and the hosts listed in a rule's sheet link to it too. A link to a sensor that Host Posture has no record of says so, with a way back to the list. A link that does not name a host at all says "Not a host link".
- **Times.** Times on a host's results, and the "counts as of" time of the Standards page, follow the time zone in your preferences, and the Standards page names the zone.

### Hosts scanned, and what "assessed" means

The word "assessed" has been used for three different numbers, so check which one you are reading. In the web app, Standards and Results by rule both show hosts with a `pass`, `fail` or `error` result as assessed, and the summary counts hosts scanned:

| Where | What it counts |
| --- | --- |
| Standards (`results standards`, `results standard`, and the host counts of every control and benchmark) | Hosts with a `pass`, `fail` or `error` result. |
| Results by rule (`results rules`) | The same number, shown as **Assessed** in the web app. The API field is `evaluated` (pass + fail + error), split exactly into `failing`, `errors` and `passing`. |
| The summary (`results summary`, field `hosts_assessed`) | Hosts that hold a current result of any status, which means every host that answered a scan. The web app and this page call it "hosts scanned". |

The `assessed` field of `query_rules` is a different, older definition (pass + fail + `subject_not_found`, errors left out) that Cloud Security uses to resolve findings. Read `evaluated` for the number of hosts a rule assessed. `subject_not_found` counts the hosts where a failure closed because the thing it checked is gone. An older extension build does not return `evaluated`.

### Why a host has no results

Every host that Host Posture knows has a scan state. In the web app it is the **Scan** column of the **Hosts** page, which you can filter on. In the API it is `scan_state`:

| `scan_state` | In the web app | Meaning | What to do |
| --- | --- | --- | --- |
| `scanned` | Scanned | The host answered at least one scan. | Nothing. |
| `waiting_for_answer` | Waiting for answer | The online sensor received its first scan request and has not answered yet. | Wait. Results usually arrive within minutes. |
| `waiting_for_sensor` | Sensor offline | The host was never scanned, and its sensor is offline. The request waits for it until `request_expires_at`. After that, the next sweep asks again. | Nothing. The host is scanned when it reconnects. |
| `update_needed` | Sensor update needed | The sensor is older than 5.4.4, so it is not scanned. An empty `sensor_version` means the version is not known, but the sensor never answered a scan. | Update the sensor. The next sweep scans the host. |
| `access_restricted` | Restricted by an access scope | The sensor carries an [`acl:` tag](../../../7-administration/access/resource-acls.md) for a scope that Host Posture is not a member of, so scan requests do not reach it. | See [below](#hosts-restricted-by-an-access-scope). |

Results from an earlier scan stay, with their date, when a host moves to `update_needed` or `access_restricted`.

To see the counts and list the hosts in one state:

```bash
# hosts_by_state, and the progress of the running sweep
limacharlie host-posture results summary

# the hosts that need a sensor update
limacharlie extension request --name ext-host-posture --action query_hosts --data '{"state": "update_needed"}'
```

`limacharlie host-posture results host --sid <sensor id>` shows `scan_state`, `sensor_version`, `requested_at` and `request_expires_at` for one host.

A host can also be missing from the list, because Host Posture has not reached it yet. The first sweep of an organization is spread over about two hours. Later scheduled sweeps of a large fleet are spread over up to three quarters of the period: 18 hours on a daily schedule, a little over 5 days on a weekly one. Small fleets are done much sooner. While a sweep runs, `results summary` reports it under `sweep`: `progress_pct`, `sensors_tasked`, `finish_by`, and the sensors left out as `sensors_update_needed` and `sensors_access_restricted`. `first_scans_waiting` means new hosts are queued for their first scan. They are scanned without any action from you.

#### Hosts restricted by an access scope

To let Host Posture scan a host in `access_restricted`, an organization administrator does one of these:

- Adds the organization's API keys whose names start with `_ext-host-posture-` and `_ext-reliable-tasking-` as members of each scope on the sensor. Add the one that starts with `_ext-exfil-` too if it is not a member yet. `results host` lists the sensor's scopes in `access_scopes`.
- Removes the scope's `acl:` tag from the sensor. This is the only way for a bare `acl:` tag with no scope name.

The host is scanned at its next scheduled sweep.

Access scopes also limit what each person or API key sees. A caller sees only the hosts whose scopes they are all a member of, and every count covers only those hosts. So two people can see different totals. While Host Posture sorts the hosts by scope, for example right after the first scope is enforced, answers carry `access_scopes_pending: true` and counts read 0 for callers with limited access. The numbers fill in by themselves.

### A host's operating system

Each host row has `os`, a display name such as `Ubuntu 22.04` (empty when not known), and `os_state`:

| `os_state` | Meaning |
| --- | --- |
| `identified` | The OS is known precisely enough to count the host under OS-specific benchmarks: the product for Windows (such as Windows Server 2022), the version for other systems. |
| `pending` | The host has not answered the OS question yet. Its next scan asks, so it is identified after that scan. |
| `undetermined` | The host answered, but its OS cannot be classified; `os_reason` says why (see below). Scans keep asking, but another scan rarely changes it, so do not wait for one. |

A host that is **not identified** (`pending` or `undetermined`) is not counted under OS-specific benchmarks, because LimaCharlie cannot tell which of them applies to it. `results hosts --os-state` (and the `os_state` parameter of `query_hosts`) lists hosts in one state; `unknown` means `pending` or `undetermined`. `os`, `os_state` and `os_reason` are also on `results host`, on the hosts of `results standard` and on the hosts of `results rule-hosts`.

For an `undetermined` host, `os_reason` says why. It is empty for any other state. In every case another scan is unlikely to change the answer, so do not wait for one:

| `os_reason` | What happened | What `os` reads |
| --- | --- | --- |
| `ambiguous_build` | A Windows build that a client and a server release share (14393 is both Windows 10 and Windows Server 2016), and the host did not say which. | `Windows` |
| `unrecognized_build` | A Windows build the extension cannot place in one known product: a server build newer than its table, or a very old build. | `Windows` or `Windows Server` |
| `no_distribution` | A Linux host whose release files name no distribution, so only the kernel is known. | Empty |
| `no_version` | The distribution (or macOS) is known but not its version, as on a rolling release. | The distribution's name |

New reasons may be added later. A tool that reads `os_reason` should show a generic sentence ("the OS could not be told from what the host reported") for a value it does not know.

Check the extension's own health, including the number of rules, any record it could not read, and whether the default pack is [kept up to date](#checking-that-it-works):

```bash
limacharlie host-posture status
```

## Standards

The Standards view answers "which controls of CIS, DISA STIG, NIST SP 800-53 or PCI DSS do my hosts fail?". It does this by grouping results by the controls that rules declare in their [`standards`](host-posture-rule-reference.md#standards) field. The same data is available in the web app, in the CLI and through two extension actions, so a script or an AI assistant can read it too.

### What a control is

A control is one requirement of one benchmark, for example `5.2.6` of the CIS Ubuntu 22.04 benchmark or `RHEL-09-255045` of the DISA STIG for Red Hat Enterprise Linux 9. Its key has three parts:

```text
<framework>/<benchmark>/<control>
cis/ubuntu-22.04/5.2.6
stig/rhel-9/RHEL-09-255045
nist/800-53r5/CM-6
```

The benchmark is part of the identity because control numbers repeat across benchmarks: CIS `5.2.1` for Linux and CIS `5.2.1` for Kubernetes are two different controls, and they are two different rows. A reference that a rule wrote without a benchmark gets the framework's default (`800-53r5` for NIST, `4.0` for PCI DSS). For other frameworks the benchmark is empty, and the key looks like `cis//5.2.1`; the web app calls it "Unspecified benchmark". To list only these controls, filter on the unspecified benchmark: `--unspecified` in the CLI, `"benchmark": "-"` in the API, or the "Unspecified benchmark" card above the list in the web app. `-` is never a real benchmark.

A control appears only when at least one enabled rule maps to it. A rule can map to several controls, and a control can have several rules. CCE identifiers are a cross-reference registry, not a standard, and are not listed. They stay on findings.

#### Your own frameworks

A rule can use any valid framework key in `standards`, for example `acme-baseline` for an internal baseline. The Standards view lists those controls too: the framework shows as written in the framework filter, the controls get keys such as `acme-baseline//ACME-12` (or `acme-baseline/linux/ACME-12` when the reference names a benchmark), and their counts, status and rules work like any other control. What a custom framework does not have is catalog data. LimaCharlie ships that only for the [built-in benchmarks](#built-in-benchmarks), so for your own framework `benchmark_name`, `title`, `url` and `version` are empty, `platforms` is `[]`, `controls_total` is `null` (the view cannot say "checks N of M"), and `os_specific` is `false`: every host that runs a rule mapped to the control is counted, whatever its OS. Only a malformed framework key is ignored (see the [limits](host-posture-rule-reference.md#limits-on-the-standards-field)).

### How the numbers are computed

For each control, the extension looks at the hosts that have a current result for **any** of its enabled rules (for an OS-specific benchmark, only the hosts running that OS, see [below](#controls-of-an-os-specific-benchmark-count-only-hosts-running-that-os)).

| Number | Meaning |
| --- | --- |
| Assessed hosts | Hosts with a `pass`, `fail` or `error` result for at least one rule of the control. `not_applicable` and `unsupported` results do not count. (This is the "assessed" of Standards; see [what "assessed" means](#hosts-scanned-and-what-assessed-means).) |
| Failing hosts | Assessed hosts that fail at least one rule of the control. |
| Error hosts | Assessed hosts that fail no rule, but have at least one rule that errored. The web app calls them **Errors only**. |
| Passing hosts | The other assessed hosts. |

Hosts are counted once per control, however many of its rules they fail, and the three groups add up exactly to the assessed hosts. Because a host that fails one rule and errors on another counts as failing, the error hosts are not every host with an error. `query_standard` therefore also returns `error_any` for a control: the hosts with at least one rule in error, whatever their status. `error_any - error` is the number of failing hosts that also have errors, which the web app shows as "8 failing, 5 of them also with errors". **Errors only** is the `error` count (nothing fails on those hosts), and "N failing, M also with errors" is `failing` and `error_any - error`. `error_any` is absent while some hosts are still counted under an earlier mapping (see below): the web app then shows only the Errors only wording, and a script must not read a missing `error_any` as 0. The counts are exact distinct hosts, not estimates, under the mapping of rules to controls each host was counted with. While the `complete` of a `query_standards` response (or the `results standards` output) is `false`, some hosts are still counted under an earlier mapping (after a rule was enabled, disabled or had its `standards` edited, or after the extension was upgraded), so a control's counts mix hosts counted under the old and the new mapping. `complete_detail` says what is mixed. See [How fast counts converge](#how-fast-counts-converge).

#### How fast counts converge

Re-counting runs with every scan reply and every 30 minutes. How fast it finishes depends on scans replying, and these figures are estimates, not measurements:

- A change that touches a few rules (enabling a rule, editing its `standards`) reaches a fleet of 100,000 hosts in roughly one to two 30-minute ticks. A change to rules of a large benchmark takes more ticks, because each host that moves re-reads its rows of every benchmark the change touches.
- The full re-count after the extension is upgraded takes about one to two hours with a daily sweep, several hours with a weekly sweep, and days when no sweep runs. Right after an upgrade, hosts recorded by an earlier version are also sorted by operating system, roughly 10,000 hosts per tick (an estimate), and until that finishes `complete` is `false` and OS-specific benchmarks leave them out of `hosts_in_scope`.

The 30-minute tick re-counts results the extension already holds. What waits for a **scan** is anything that needs the host to answer again, such as a host whose OS is `pending`: it is identified when it next replies, which with a weekly [sweep](#scheduled-sweeps) can be up to a week away, and never when no sweep runs and nobody scans it. That is why the "several hours" and "days" figures above are about re-counting stored results, and why a host can stay not identified longer than `complete` stays `false`.

If you call the API, ask again periodically, for example every few minutes, until `complete` is `true`. Do not poll in a tight loop: the counts only move as scans reply and on the 30-minute ticks.

#### Controls of an OS-specific benchmark count only hosts running that OS

One rule can map to controls of several benchmarks: a rule that checks `sshd_config` may map to a control of the RHEL 9 STIG and to a control of the CIS Ubuntu 22.04 benchmark. An Ubuntu host that fails that rule fails the Ubuntu control. It is not counted under the RHEL 9 control.

So for a benchmark written for one operating system and version (RHEL 9, Ubuntu 22.04, Windows Server 2022 and so on), a control counts only the hosts whose operating system matches. Benchmarks that are not tied to one OS, such as NIST SP 800-53, PCI DSS, CIS Docker and CIS Kubernetes, count every host that runs a rule mapped to the control.

Host Posture learns each host's operating system during its scans: it asks the sensor for the OS version along with each posture scan. A host is therefore counted under an OS-specific benchmark once it is **identified** (see [A host's operating system](#a-hosts-operating-system)), normally after its first scan. A host that is `pending` is identified by its next scan. A host that is `undetermined` answered but cannot be classified (`os_reason` says why), so another scan rarely changes it. Neither is counted for OS-specific benchmarks.

Each benchmark reports two host numbers that answer different questions:

- `hosts_in_scope`: how many hosts the benchmark applies to. For an OS-specific benchmark, the identified hosts whose OS matches it, **with or without results yet**. For any other benchmark, the hosts with a result on any of its controls.
- `hosts_os_unknown`: the number of hosts that run a rule mapped to that benchmark, on the benchmark's platform, whose OS is not identified, so they are not counted under it. A new or never-scanned host raises it. Its `hosts_os_pending` part drops as sweeps run; its `hosts_os_undetermined` part rarely does.

`hosts_os_unknown` splits exactly into two numbers, `hosts_os_pending` and `hosts_os_undetermined` (`hosts_os_pending + hosts_os_undetermined = hosts_os_unknown`, per benchmark and at the top level):

- `hosts_os_pending`: hosts that have not answered the OS question yet. Their next scan asks, and they are counted under the benchmark if the answer identifies its OS.
- `hosts_os_undetermined`: every other unidentified host. They answered, but their OS cannot be told precisely enough (for example an ambiguous Windows build, a Linux host with no distribution, or, rarely, a host whose `os_state` is `identified` but whose version is less precise than the benchmark needs, such as `22` for a `22.04` benchmark; such a host has no `os_reason` and is not listed by `results hosts --os-state unknown`). Another scan is unlikely to change them, so never promise one will.

Say "these hosts will be identified after their next scan" only when every unidentified host is pending (`hosts_os_undetermined` is 0), and even then the answer can still leave a host undetermined. If both numbers are present and `hosts_os_undetermined` is above 0, say only that the hosts could not be identified. While `complete` is `false` right after an upgrade, hosts not re-counted yet are counted in `hosts_os_undetermined` even when they are pending. An older extension does not send the split: do not promise the next scan then either.

The response also has a top-level `hosts_total`: the distinct hosts that answered at least one scan (they hold a current result of any status), whatever their OS and whatever the filters. It is the same number as `hosts_assessed` of `results summary`, read at the response's `as_of`. What a `hosts_in_scope` of 0 means depends on `hosts_total` and on the benchmark:

- **`hosts_total` is 0**: nothing has been scanned yet, for example in a new organization before its first sweep. Every benchmark then has no hosts because nothing was looked at, not because none applies. The web app says **"No hosts scanned yet"** (in the normal colour) on every benchmark, never "No hosts on this OS".
- **OS-specific benchmark, `hosts_total` above 0**: no identified host runs that OS. The web app shows **"No hosts on this OS"**, and the benchmark's `not_assessed` controls are not waiting for a scan. Only say this for an OS-specific benchmark, and even then 0 can still change while `hosts_os_unknown` is above 0 or `complete` is `false`, because some hosts may turn out to run that OS.
- **Any other benchmark** (NIST SP 800-53, PCI DSS, CIS Docker, CIS Kubernetes, your own frameworks): no host has a result on it yet. That does not mean it does not apply, and the web app does not say "No hosts on this OS".

An extension that does not send `hosts_total` is read the same way when no benchmark has hosts in scope and `hosts_os_unknown` is 0.

The benchmark's `hosts` (`assessed`, `failing`, `error`, `passing`) counts distinct hosts with a result on any of its controls: a host fails the benchmark if it fails any of its controls, else it errors if any control errored, else it passes. A host is counted once, however many controls it fails.

The top-level `hosts_os_unknown` of the response is the number of distinct hosts counted in at least one benchmark's `hosts_os_unknown`, whatever the filters, and the top-level `hosts_os_pending` and `hosts_os_undetermined` split it. The per-benchmark values overlap (one host can be unidentified for several benchmarks), so never add them up, for `hosts_os_pending` and `hosts_os_undetermined` too. The list that `results hosts --os-state unknown` returns is nearly always a superset of that number (the rare identified host with a version too imprecise for a benchmark is counted there but not listed), because it also holds unidentified hosts that ran no rule of an OS-specific benchmark, whose OS changes no count. A link such as "View unidentified hosts" is accurate; "N hosts" next to the list is not, as the list can be longer.

#### Status, severity and order

The control's **status** follows from its host counts:

| Status | When |
| --- | --- |
| `fail` | At least one host fails. |
| `error` | No host fails, and at least one host errored. |
| `pass` | Hosts were assessed, and none fails or errored. |
| `not_assessed` | A rule maps to the control, but no host is assessed for it: a sweep has not run, no host is in scope, or, for an OS-specific benchmark, no identified host runs that OS (see `hosts_in_scope` and `hosts_os_unknown`). |

The **worst severity** of a control is the highest severity among its failing rules, or among all its rules when none fails. Controls are sorted `fail`, `error`, `not_assessed`, then `pass`, then by the number of failing hosts.

### Coverage is partial

Host Posture checks the controls that rules exist for. It does not check every control of a benchmark, and some controls cannot be checked from a host at all (a policy document, a process). Each benchmark in the view shows **"checks N of M controls"**: N is the number of its controls that an enabled rule maps to, and M is the size of the benchmark. When the size of a benchmark is not known, only N is shown.

A `pass` means the checks that exist pass. It does not mean the host complies with the benchmark, and the view is not a compliance attestation or a compliance percentage. Use it to find and fix failing controls, and to see where your rules do not reach yet. To cover more controls, [write a rule](#writing-your-own-rules) that declares them.

CIS and PCI DSS controls are shown by their id, with a link to the benchmark, without titles. DISA STIG and NIST controls also show their title.

### Built-in benchmarks

LimaCharlie ships a catalog of these benchmarks. A benchmark in the catalog has a name, a version, a link and, for most, its size (the "M" of "checks N of M controls"). OS-specific benchmarks (every benchmark except those named under the table) count only the hosts running that OS.

| Framework | Benchmarks (slug, version) |
| --- | --- |
| `cis` | `docker` 1.6.0, `kubernetes` 2.0, `macos-15` 1.1.0, `macos-26` 1.1.0, `rhel-8` 4.0.0, `rhel-9` 2.0.0, `ubuntu-22.04` 2.0.0, `ubuntu-24.04` 1.0.0, `windows-11` 3.0.0, `windows-server-2022` 4.0.0 |
| `stig` | `kubernetes` V2R6, `macos-15` V1R8, `macos-26` V1R4, `nginx` V1R2, `ol-7` V3R5, `ol-8` V2R10, `ol-9` V1R7, `rhel-8` V2R9, `rhel-9` V2R10, `sles-12` V3R5, `ubuntu-22.04` V2R10, `ubuntu-24.04` V1R7, `windows-11` V2R11, `windows-server-2022` V2R11 |
| `nist` | `800-53r5` 5.2.0 (NIST SP 800-53 Rev. 5, the default benchmark) |
| `pcidss` | `4.0` 4.0.1 (PCI DSS v4.0, the default benchmark) |

Each benchmark also has a short name for compact labels, such as `RHEL 9 STIG`, `CIS Ubuntu 22.04`, `NIST 800-53 r5`, `PCI DSS 4.0` or `Windows Server 2022 STIG` (`short_name`, and `benchmark_short_name` on each control). A benchmark that is not in the catalog has an empty short name. To read the whole catalog, used by a rule or not, run `limacharlie host-posture results benchmarks` or the [`list_benchmarks`](#extension-actions) action, for example to check the benchmark slug of a rule's `standards` reference.

Everything except `docker`, `kubernetes`, `nginx`, `800-53r5` and `4.0` is OS-specific. CIS and PCI DSS entries carry only the control id and a link, no control text; DISA STIG and NIST entries also carry the control title. A reference to a benchmark that is not in this table (a CIS benchmark LimaCharlie does not ship, say) is still listed, like a [custom framework](#your-own-frameworks): without name, version or size, and counted on every host.

### In the web app

The **Host Posture > Standards** page lists the controls, one row each, with its framework and benchmark, its status, its worst severity and its exact host counts. Above the list, one card per benchmark shows how many controls it checks and how many fail.

- Filter by framework, benchmark and status, and search by control id, title, benchmark name (or short name, such as "RHEL 9 STIG") or the id or title of a rule mapped to the control. Filtering, sorting and paging happen on the server, so the list and the counts always cover every control, not only the rows loaded in the browser. Selecting the **Unspecified benchmark** card above the list shows only the controls with no benchmark.
- When you search, each row says why it matched: the control id, its title, its benchmark, or a rule mapped to it (the rule is named, even when it is not among the 25 rules a row lists).
- A control's host counts show **Errors only** for hosts where a rule could not be evaluated and none fails, and "N failing, M of them also with errors" for failing hosts that also have errors. A host that fails one rule and errors on another counts under failing, and is listed under Fail in the panel. While counts are being re-counted, only "Errors only" is shown, because the number of failing hosts with errors is not known yet.
- A benchmark with no host in scope says **"No hosts scanned yet"** when nothing has been scanned in the organization, and **"No hosts on this OS"** only when hosts were scanned and none of the identified ones runs that OS. Hosts whose OS is not identified are explained in plain words: a pending host "is waiting to report its OS" and may count toward the benchmark after its next scan, while an undetermined host "could not be identified from what it reported" and the benchmark leaves it out. The host list shows the reason of an undetermined OS.
- Select a row to open its panel. It shows the control, its rules with their own host counts, each rule's description and remediation, and the hosts behind the numbers: failing hosts by default, or hosts that errored or pass. Each host shows its operating system and the rules it fails. For an OS-specific benchmark, the number of hosts whose OS is not identified yet is shown too. A benchmark with no host on its OS says "No hosts on this OS", and only an OS-specific benchmark can say it (see [above](#controls-of-an-os-specific-benchmark-count-only-hosts-running-that-os)).
- Export the filtered list to CSV.
- While counts are being re-counted (`complete` is `false`), a "counts are updating" note above the list shows the `complete_detail`. A "counts as of" time shows the `as_of` of the page you are looking at.
- The filters and the selected control are in the page address, so you can bookmark or share a view.

### From the CLI

```bash
# All failing controls
limacharlie host-posture results standards --status fail

# One framework or benchmark, every page
limacharlie host-posture results standards --framework stig --benchmark rhel-9 --all

# Search by control id, title, benchmark name, or a rule's id or title
limacharlie host-posture results standards --search ssh

# Only the controls that name no benchmark (keys like cis//5.2.1)
limacharlie host-posture results standards --unspecified --framework cis

# One control: its rules, and the failing hosts
limacharlie host-posture results standard cis/ubuntu-22.04/5.2.6

# The hosts that pass it, or that errored
limacharlie host-posture results standard cis/ubuntu-22.04/5.2.6 --host-status pass
```

`results standards` takes `--framework` (`cis`, `stig`, `nist` or `pcidss`; for a framework of your own, call [`query_standards`](#extension-actions) with `limacharlie extension request`), `--benchmark`, `--unspecified`, `--status` (`fail`, `error`, `pass` or `not_assessed`), `--search`, `--limit` (default 200, at most 1000) and `--cursor`. `--unspecified` (the same as `--benchmark -`) lists only the controls with no benchmark; it combines with the other filters and is refused together with a `--benchmark` other than `-`. `--search` also matches a benchmark's short name, and each row then says why it matched (`matched_on`, see [`query_standards`](#extension-actions)). `--all` follows every page. If the cursor expires while it pages (see [cursors](#extension-actions)), `--all` starts again from the first page. Its output includes `as_of`, `complete` and, when `complete` is `false`, `complete_detail`; with `--all`, `complete` is `true` only when every page was complete. `results standard <key>` takes `--host-status` (`fail`, the default, `error` or `pass`), `--limit` (default 100, at most 500) and `--cursor`. Copy `<key>` from the `key` of a `results standards` row. `results standard` prints neither `as_of` nor `complete`: to know whether a control's counts are final, read `complete` from `results standards`.

`results hosts` takes `--os-state` (`unknown`, `identified`, `pending` or `undetermined`) besides `--platform`, `--severity`, `--status` (`fail`, `error` or `pass`) and `--search`. The output of every command is the extension's answer as is, so the fields described on this page (`hosts_total`, `hosts_os_pending`, `hosts_os_undetermined`, `matched_on`, `error_any`, `os_reason`) appear in it as soon as the extension sends them, and `limacharlie host-posture results standards --ai-help` (and the same for `hosts`, `standard` and `rule-hosts`) explains each of them. `results benchmarks` takes no options and prints `{frameworks, benchmarks}`: see [`list_benchmarks`](#extension-actions).

### Extension actions

The actions behind the CLI can be called with `limacharlie extension request` by anything that holds `ext.request`. Besides `query_standards` and `query_standard` below, the results actions are `query_summary`, `query_hosts`, `query_host`, `query_rules`, `query_rule_hosts`, `query_rule_counts` and `list_benchmarks`. `query_rule_counts` takes `rule_ids` (1 to 100 rule ids) and an optional sensor `selector`, and returns how many of the matching hosts fail each rule. `default_pack` takes no parameters and returns the default rules with their `pack_version`. The `record` of each entry in `rules` is exactly what a `host_posture_rule` hive record holds.

`query_hosts` takes `platform`, `severity`, `status` (`fail`, `error` or `pass`), `search`, `os_state` (`unknown`, `identified`, `pending` or `undetermined`, see [A host's operating system](#a-hosts-operating-system)), `state` (a scan state, see [Why a host has no results](#why-a-host-has-no-results)), `cursor` and `limit`. Hosts are ordered worst first, also with `os_state`. With `search` and no `os_state`, they are ordered by hostname. Each host has `sid`, `hostname`, `platform`, `failing`, `errors`, `worst_severity`, `last_scan_at`, `scan_state`, `sensor_version`, `requested_at`, `request_expires_at`, `os`, `os_state` and `os_reason` (empty unless `os_state` is `undetermined`, see [A host's operating system](#a-hosts-operating-system)). `query_host` also returns `os`, `os_state` and `os_reason`, and `found`: `false` means Host Posture has no record of that sensor id (it was never tasked or scanned by the extension, or was removed with its sensor), and the call still succeeds, with empty fields and no results. `found: true` with no results and `last_scan_at` null is a sensor that is known but has not answered a scan yet. `query_rule_hosts` takes `rule_id`, `status`, `cursor` and `limit`, and each host has `sid`, `hostname`, `platform`, `instances`, `first_seen`, `last_seen`, `os`, `os_state` and `os_reason`. `query_rules` returns for each rule `evaluated`, `failing`, `errors`, `passing`, `subject_not_found`, `not_applicable` and `assessed`, as described under [what "assessed" means](#hosts-scanned-and-what-assessed-means). It also returns `total`: the number of enabled rules matching the `severity`, `platform` and `search` filters, whatever the `cursor` and `limit`, so a client can say "50 of 110 rules loaded". It is the same on every page.

`list_benchmarks` takes no parameters and returns the whole catalog, whether an enabled rule uses a benchmark or not:

```bash
limacharlie extension request --name ext-host-posture --action list_benchmarks
```

- `frameworks`: `id`, `name`, `cross_reference` (`true` for CCE, an id registry that is never shown as a standard) and `default_benchmark` (the benchmark an unqualified reference belongs to, such as `800-53r5` for NIST; empty when the framework has none).
- `benchmarks`: `framework`, `benchmark` (the slug used in references, such as `rhel-9`), `name`, `short_name`, `version` (the benchmark release the catalog targets), `platforms`, `os_specific`, `url` and `controls_total` (`null` when not known).

A rule's `standards` entry is `<benchmark>:<control>`. A benchmark slug that is not in this list is accepted but has no name, link or OS attribution, so use the list to catch a typo in a slug.

`query_standards` lists controls:

```bash
limacharlie extension request --name ext-host-posture --action query_standards --data '{
  "framework": "stig",
  "benchmark": "rhel-9",
  "status": "fail",
  "limit": 100
}'
```

| Parameter | Description |
| --- | --- |
| `framework` | `cis`, `stig`, `nist`, `pcidss`, or the key of a [framework of your own](#your-own-frameworks) that an enabled rule uses. `cce` is never listed. |
| `benchmark` | A benchmark, such as `rhel-9`, `ubuntu-22.04` or `kubernetes`, or `-` for only the controls that have no benchmark (keys `framework//control`). `-` is exact and server-side, combines with `framework`, `status` and `search`, and like any `benchmark` value narrows `standards` and `summary`, not `benchmarks`. |
| `status` | `fail`, `error`, `pass` or `not_assessed`. |
| `search` | Case-insensitive text matched against the control id (or its full key), its title, the benchmark's name, short name (such as `RHEL 9 STIG`) or `framework/benchmark` slug, and the id or title of a mapped rule. Each returned row then says why it matched, see `matched_on` below. |
| `cursor` | The `next_cursor` of the previous page, with the same filters. Every page of one listing reads the counts as of the first page (`as_of`), so results that land meanwhile neither skip nor repeat a control. A cursor expires 50 minutes after the first page, and also when the enabled rules change after it. The request then fails with an error asking you to "request the first page again": call again without a cursor. |
| `limit` | Controls per page. Default 200, at most 1000. |

All parameters are optional. The response has:

- `summary`: the number of controls in total and by status, over everything that matches the filters, before paging.
- `benchmarks`: one entry per benchmark with enabled rules (after the `framework` filter), with its `name`, `short_name` (such as `RHEL 9 STIG`; empty for a benchmark that is not in the catalog), `version`, `url`, `platforms`, `controls_checked`, `controls_total` (`null` when not known), `os_specific` (`true` when only hosts running that OS are counted), `hosts_in_scope` (the hosts the benchmark applies to: for an `os_specific` benchmark the identified hosts whose OS matches, with or without results; otherwise the hosts with a result on it. 0 means "no hosts on this OS" only when `os_specific` is `true`), `hosts` (`assessed`, `failing`, `error`, `passing`: distinct hosts with a result on any of its controls), `hosts_os_unknown` (hosts that ran a rule mapped to an `os_specific` benchmark but whose OS is not identified, so they are not counted under it; see [above](#controls-of-an-os-specific-benchmark-count-only-hosts-running-that-os)) and its own status counts. A benchmark that is not in the [built-in catalog](#built-in-benchmarks), such as one of your own frameworks, has an empty `name`, `version` and `url`, `platforms` of `[]`, `controls_total` of `null` and `os_specific` of `false`.
- `standards`: the page of controls. Each has its `key`, `framework`, `benchmark`, `control`, `benchmark_name`, `benchmark_short_name`, `title` (empty when none), `url`, `status`, `worst_severity`, `hosts` (`assessed`, `failing`, `error`, `passing`) and `rules` (each with its `rule_id`, `title`, `severity`, `platforms` and own `hosts` counts) and `rules_total`. A list row carries at most 25 rules, most failing first, so `rules_total` can be larger than `rules`. `query_standard` lists every rule of a control, without the cap. When `search` is set, every row also has `matched_on`, the first reason that matches in this order: `control` (the control id or its full key), `title` (the control's title), `benchmark` (the benchmark's name, short name or `framework/benchmark` slug) or `rule` (the id or title of a rule mapped to the control). With `rule`, `matched_rule_id` and `matched_rule_title` name the first matching rule by id, which can be one of the rules beyond the 25 on the row; otherwise both are empty strings. Without `search` these three fields are absent. Controls with no benchmark are listed too, with an empty `benchmark`.
- `next_cursor`: empty on the last page.
- `as_of`: when the counts were read (RFC 3339). Every page of one listing has the same value.
- `complete`: `false` while some hosts are still counted under an earlier mapping of rules to controls, for example after you change a rule's `standards`, enable or disable a rule, or after the extension is upgraded. Right after an upgrade it is also `false` while hosts recorded by an earlier version are being sorted by operating system. While it is `false`, a control's counts mix hosts counted under the old and the new mapping. A caller that needs final numbers should call again until `complete` is `true`, every few minutes rather than in a tight loop. See [How fast counts converge](#how-fast-counts-converge).
- `complete_detail`: set when `complete` is `false`. It says what is mixed and how it converges.
- `frameworks`: `id` and `name` of every framework of the enabled rules, whatever the filters (for building a filter list), in catalog order (`cis`, `stig`, `nist`, `pcidss`) and then your own frameworks by id. A framework of your own has its id as `name`.
- `hosts_total`: the distinct hosts that answered at least one scan (they hold a current result of any status), whatever their OS and the filters. It is the `hosts_assessed` of `query_summary`, read at `as_of`. `0` means nothing has been scanned yet: say "no hosts scanned yet", not "no hosts on this OS". Absent from an older extension.
- `hosts_os_unknown`: the distinct hosts that are not identified in at least one benchmark, whatever the filters. The per-benchmark values overlap, so never add them up.
- `hosts_os_pending` and `hosts_os_undetermined`: an exact split of `hosts_os_unknown`, at the top level and in each benchmark (`hosts_os_pending + hosts_os_undetermined = hosts_os_unknown`). `pending` hosts have not answered the OS question yet, so their next scan asks. `undetermined` is every other unidentified host: another scan is unlikely to change it, so never promise one will. Only when `hosts_os_undetermined` is 0 can you say the unidentified hosts will be identified after their next scan. Absent from an older extension. Never add the per-benchmark values across benchmarks.

`query_standard` returns one control and the hosts behind it:

```bash
limacharlie extension request --name ext-host-posture --action query_standard --data '{
  "key": "cis/ubuntu-22.04/5.2.6",
  "host_status": "fail"
}'
```

| Parameter | Description |
| --- | --- |
| `key` | Required. The control's `<framework>/<benchmark>/<control>` key. An unknown key fails with `control not found`. |
| `host_status` | Which hosts to list: `fail` (default), `error` or `pass`. |
| `cursor` | The `next_cursor` of the previous page of hosts. |
| `limit` | Hosts per page. Default 100, at most 500. |

The response has three keys, and no `as_of`, `complete` or `complete_detail`: those belong to `query_standards`. To know whether a control's counts are final, read `complete` from `query_standards` (the CLI's `results standards`).

- `control`: the same row `query_standards` returns, with three differences: `rules` lists **every** rule mapped to the control (the list view stops at 25), each rule also has its `description` and `remediation` (both strings: `remediation` is the rule's `remediation.text`, the manual fix), and `hosts` also has `error_any`. `rules_total` is present here too and equals the length of `rules`.
- `control.hosts.error_any`: the distinct hosts with at least one of the control's rules in error, whatever their worst status. `hosts.error` counts only hosts whose worst status is error (they fail no rule), so `error_any >= error`, and `error_any - error` is the number of failing hosts that also have errors ("8 failing, 5 of them also with errors"). `error_any` is **absent** while some hosts are still being re-counted under the current mapping of rules to controls (after a rule or catalog change, or right after an upgrade), and then only the "errors only" reading is possible: never read a missing `error_any` as 0. It is not on the rows of `query_standards` and not per rule.
- `hosts`: a page of the hosts with the requested `host_status`. Each has `sid`, `hostname`, `platform`, `os` (a display string such as `Ubuntu 22.04`, empty when unknown), `os_state` (`identified`, `pending` or `undetermined`), `os_reason` (empty unless `os_state` is `undetermined`, see [A host's operating system](#a-hosts-operating-system)), `status`, `failing_rules`, `error_rules` and `last_seen`. `failing_rules` and `error_rules` name the rules that put the host in that status.
- `next_cursor`: empty on the last page.

```json
{
  "control": {
    "key": "cis/ubuntu-22.04/5.2.6",
    "framework": "cis",
    "benchmark": "ubuntu-22.04",
    "control": "5.2.6",
    "status": "fail",
    "worst_severity": "low",
    "hosts": { "assessed": 50, "failing": 12, "error": 1, "error_any": 4, "passing": 37 },
    "rules": [
      {
        "rule_id": "acme.linux.sshd.max-auth-tries",
        "title": "SSH allows more than 4 authentication attempts per connection",
        "severity": "low",
        "hosts": { "assessed": 50, "failing": 12, "error": 1, "passing": 37 },
        "description": "...",
        "remediation": "..."
      }
    ]
  },
  "hosts": [
    {
      "sid": "11111111-2222-3333-4444-555555555555",
      "hostname": "web-01",
      "platform": "linux",
      "os": "Ubuntu 22.04",
      "os_state": "identified",
      "os_reason": "",
      "status": "fail",
      "failing_rules": ["acme.linux.sshd.max-auth-tries"],
      "error_rules": [],
      "last_seen": "2026-11-30T14:03:00Z"
    }
  ],
  "next_cursor": ""
}
```

The example leaves out some of the control's fields (`benchmark_name`, `title`, `url`, `rules_total`, and each rule's `platforms`) for brevity. Note that `hosts` appears twice: inside `control` it holds the counts, and at the top level it is the list of hosts.

## Extension configuration

Organization-wide settings are the extension's configuration (the `extension_config` hive, key `ext-host-posture`):

```json
{
    "schedule": "daily",
    "scope_tags": [],
    "auto_deploy_new_rules": true
}
```

| Field | Default | Description |
| --- | --- | --- |
| `schedule` | `daily` | `daily`, `weekly` or `off`. Scheduled sweeps use reliable tasking with jitter. |
| `scope_tags` | `[]` | If not empty, sweeps cover only sensors that carry at least one of these tags. Empty means every supported sensor. A `sweep` given tags uses its own tags instead, and a scan of one sensor ignores `scope_tags`. |
| `auto_deploy_new_rules` | `true` | Keep the default pack current: add rules LimaCharlie adds to the pack and update pack rules it changes. `false` stops it. A missing field means `true`. See [Keeping the pack up to date](#keeping-the-pack-up-to-date). |

There are no other settings. Per-rule targeting is in each rule's [`scope`](../../../7-administration/config-hive/host-posture-rule.md#scope).

```bash
limacharlie extension config-set --name ext-host-posture --input-file config.json
```

`config-set` replaces the whole configuration, so put every field you want in the file. A file without `auto_deploy_new_rules` turns automatic updates on.

## Cloud Security integration

Host Posture and [Cloud Security](../../../cloud-security/index.md) are separate subscriptions that work independently.

- **Only Host Posture:** you get every per-host result, in the web app, the CLI and as events.
- **Both subscribed:** the extension also sends Cloud Security a rolled-up view, one finding per failing rule (class `host_config`) rather than one per host. The finding carries the rule's severity, its standards, the number of assessed and failing hosts and a sample of the failing hosts with their evidence. The risk of a finding can rise when failing hosts are critical assets. The per-host results stay in Host Posture.

How the finding follows the rule:

- It exists while at least one assessed host fails the rule.
- It **resolves** only when hosts were assessed against the rule and they all pass. A host that errored does not count as passing.
- It closes as **"rule removed"**, not as resolved, when you disable, delete or expire the rule. Removing a rule never shows a problem as fixed.
- It closes as **"no hosts in scope"**, not as resolved, when no host is in scope for the rule any more, for example because you changed its scope tags or the sensors were removed.
- It closes as **"source turned off"** when you unsubscribe from Host Posture.

`limacharlie host-posture results summary` reports `cloud_security` as `published`, `not_subscribed` or `error`. An organization that subscribes to Cloud Security later is picked up within about an hour, and the full set of findings is sent as soon as the connection works.

## Events and detections

Each time a host's state for a rule changes, the extension emits an event through its adapter. An unchanged failure emits nothing, so a host that fails the same five rules every day produces five events on the first day and none after.

| Event | When |
| --- | --- |
| `config_finding` | A finding opens for a host (one per instance), or an `error` finding opens or changes its reason (after a scan in which the evaluator failed, only once the next scan confirms it, see below). |
| `config_finding_closed` | A finding closes: the host now passes, the rule no longer applies, or the rule was retired. |
| `config_finding_subject_not_found` | A finding's subject disappeared (for example its configuration file was deleted), so it can no longer be checked. The finding keeps its history and closes later, when a check proves the problem gone. |

**When the evaluator fails, events wait for the next scan.** Sometimes the evaluator itself fails on a host: it times out, crashes or cannot start, and no rule gets an answer. Every rule is then reported as `error` with a reason that starts with `evaluator_`. The errors show in the web app and in the results right away, but the extension holds their events until the host's next scan:

- A rule that ends in `error` again sends its `config_finding`, once.
- A rule that gets an answer sends no event for the error. If the answer is a failure, that failure's event is sent as usual.

Only a scan in which no rule got an answer is held. If some rules got an answer, or a rule could not be checked for a reason of its own, every event is sent at once. A host whose scan fails only every other time, that never answers again, or that is not scanned again because scheduled scans are off, shows its errors without sending an event for them. An error never counts as a pass.

A `config_finding` event carries the host (`sid`, `hostname`), the rule (`rule_id`, `signature_version`, `severity`, `title`, `description`), the remediation text, the rule's `standards` and the `references` built from them, the `instance` (and `config_path` when the instance is a path) with its evidence, and the evaluator version that produced it. An `error` finding carries its `reason`, and its title starts with "Could not evaluate". A managed D&R rule reports each `config_finding` as a detection. Because that rule is in your organization, you can tune it, for example to alert only on `high` and `critical`, or to send findings to an output.

The events reach LimaCharlie through the extension's adapter, but the detection names the host the finding is about: the rule's report sets `case_sid` and `case_hostname` from the event's `sid` and `hostname`. With [Cases](cases.md), a finding's case is therefore filed under that host, grouped with the host's other detections by your auto-grouping settings, and `limacharlie case list --sid <sensor id>` finds it. If you edit the rule, keep those two metadata keys in its `report` action.

## Writing your own rules

### Create a rule with AI

On the **Host Posture > Rules** page, **Create with AI** opens an AI session for writing a rule. The session reads the rule documentation, asks what you want to detect, writes the rule together with its tests, validates it, and saves it to your `host_posture_rule` hive. Review the rule it saved before you rely on it: it is an ordinary record, so you can read it, edit it, or disable it like any other rule. To have it count in the [Standards view](#standards), tell the assistant which benchmark and control the check maps to.

### Writing a rule yourself

A rule is a YAML or JSON document in the `lc-posture/v1` language. Three pages cover it:

- [Writing rules](host-posture-writing-rules.md): a walkthrough from the question to a tested rule running on a host, and a checklist.
- [Rule language reference](host-posture-rule-reference.md): every field, probe, function, result, error reason and limit.
- [Rule examples](host-posture-rule-examples.md): complete, tested rules for each probe type.

To store one, see [Host Posture rules](../../../7-administration/config-hive/host-posture-rule.md).

## Permissions

| Permission | Allows |
| --- | --- |
| `host_posture.get` | Read rules and their metadata. |
| `host_posture.set` | Create, edit, enable, disable and delete rules, and their metadata. |
| `ext.request` | Use the extension: scan, sweep, status, install the default pack, and read results. |

Saving a rule, and enabling, disabling or setting the expiry of one, also needs `sensor.task`, because a rule runs on your sensors. Deleting a rule needs only `host_posture.set`. The permissions are checked when you change a rule, not at each sweep.

The extension's own key in your organization holds `sensor.task` and `host_posture.set`, so that it can [keep the default pack up to date](#keeping-the-pack-up-to-date). It never deletes a rule. In organizations that installed Host Posture before this feature, the key lacks `host_posture.set` until an Owner [refreshes it](#if-you-installed-host-posture-before-this-feature).

By default the Owner, Administrator and Operator roles have all of them, and the Viewer role has `host_posture.get`. See [Permissions](../../../8-reference/permissions.md#host-posture).

## Limits

- A rule document: 128 KiB as JSON.
- The extension runs at most 2,000 enabled rules per organization, in record-name order. Rules past the cap are reported as `error` with the reason `over_capacity`. A sensor's rules are sent in up to 16 requests of at most 256 rules and 512 KB each, and rules that do not fit in them are `over_capacity` too.
- A sensor runs one scan at a time and starts at most 4 scans per hour, from a sweep or on demand. Each request of a rule set sent in several requests counts as one scan. A request past either limit is refused: the sensor runs none of its rules and returns no result for them.
- A host runs the rules of one scan within a fixed budget of time and CPU and, on Linux and Windows, of memory (macOS sets no memory limit). A rule the host did not get to before the time or CPU ran out is reported as `error` with the reason `evaluator_timeout`, never as passing.
- At most 64 instances per rule per host. The extension keeps at most 2 KB of a rule's evidence per host, cutting long values and leaving out labels that still do not fit. The sensor does not shorten evidence: a rule result over 64 KiB is rejected, together with the results of the rules evaluated with it, which report `error` with the reason `evaluator_protocol`. See [Evidence](host-posture-rule-reference.md#evidence).

## See Also

- [Host Posture rules (Config Hive)](../../../7-administration/config-hive/host-posture-rule.md)
- [Writing rules](host-posture-writing-rules.md)
- [Rule language reference](host-posture-rule-reference.md)
- [Rule examples](host-posture-rule-examples.md)
- [Post-Quantum Cryptography Readiness](../../../1-getting-started/post-quantum-readiness.md)
- [Vulnerability Reporting](vulnerability-reporting.md)
- [Reliable Tasking](reliable-tasking.md)
- [Permissions](../../../8-reference/permissions.md#host-posture)
