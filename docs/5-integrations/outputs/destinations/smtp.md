# SMTP

One option to export data from LimaCharlie is via SMTP, allowing you to send emails directly to a case management inbox or send high-priority detections to an on-call, shared email.

To utilize SMTP output, you will need:

- An SMTP server that supports TLS or STARTTLS
- Username and password to send through the SMTP server (if applicable)
- A destination email, to receive output

## Webapp Configuration

![smtp](../../../assets/images/smtp(1).png)

Output individually each detection, audit, deployment or log through an email. This destination does not support the event stream.

- `dest_host`: the IP or DNS (and optionally port) of the SMTP server to use to send the email. The port defaults to 465.
- `dest_email`: one or more email addresses to send the email to. Multiple addresses can be provided comma-separated (for example `soc@corp.com, oncall@corp.com`), and display names are supported (for example `SOC <soc@corp.com>`). Every address receives a copy and appears in the `To:` header.
- `cc_email`: (optional) one or more comma-separated email addresses to add to the `Cc:` header. Each receives a copy.
- `bcc_email`: (optional) one or more comma-separated email addresses to copy without exposing them in the message headers (blind copy).
- `from_email`: the email address set in the From field. Set it to an address your SMTP server accepts mail from. The default is a `limacharlie.io` address.
- `username`: the username (if any) used to authenticate to the SMTP server.
- `password`: the password (if any) used to authenticate to the SMTP server.
- `secret_key`: (optional) an arbitrary shared secret used to compute an HMAC (SHA256) signature of the email to verify authenticity. The signature is in the body of the email. It covers the record as JSON, not the text produced by `template`. Like `password`, it can refer to a [secret](../../../7-administration/config-hive/secrets.md) as `hive://secret/<name>`.
- `is_readable`: if 'true' the email format will be HTML and designed to be readable by a human instead of a machine.
- `is_starttls`: no longer has any effect. LimaCharlie connects with TLS first, and switches to STARTTLS on its own when the server's port uses it.
- `is_authlogin`: if 'true', authenticate using `AUTH LOGIN` instead of `AUTH PLAIN`.
- `subject`: (optional) a [template string](../../../4-data-queries/template-strings.md) for the subject line. The default is `limacharlie notification`, or `<detection name> detected on <hostname>` with `is_readable`. It can use the `pivot` and `pivots` functions; see [Pivots in Rules and Outputs](../../../cloud-security/rule-pivots.md#outputs).
- `template`: (optional) a [template string](../../../4-data-queries/template-strings.md) for the body of the email. With `is_readable` set to 'true', write it as HTML.

Example:

```text
dest_host: smtp.gmail.com
dest_email: soc@corp.com
from_email: lc@corp.com
username: lc
password: password-for-my-lc-email-user
secret_key: this-is-my-secret-shared-key
is_readable: true
is_authlogin: false
subject: LC Detection- <Name>
```

Example sending to multiple recipients with `Cc` and `Bcc`:

```text
dest_host: smtp.gmail.com
dest_email: soc@corp.com, oncall@corp.com
cc_email: manager@corp.com
bcc_email: audit@corp.com
from_email: lc@corp.com
secret_key: this-is-my-secret-shared-key
is_readable: true
```

> Note: recipients in `dest_email` and `cc_email` appear in the message headers, so they can see each other. Use `bcc_email` for recipients who should receive a copy without being visible to the others. A malformed address in any of these fields will cause the output to fail validation when it is saved.

## Related articles

- [IMAP](../../../2-sensors-deployment/adapters/types/imap.md)

## What's Next

- [Splunk](splunk.md)
