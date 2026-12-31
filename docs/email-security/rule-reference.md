# Mail Rule Reference

--8<-- "includes/email-security-availability.md"

Use this reference with [Detection Rules](custom-rules.md). It describes
`dr-mail` rules and the Message Data Model (MDM) they read. Platform D&R rules on
`EMAIL_*` events and [cloud posture rules](../cloud-security/mail-posture-rules.md)
have different wrappers and validation rules.

## Paths and phases

| Context | Example path |
|---|---|
| `dr-mail`, either phase | `sender/email/domain/root` |
| `dr-mail`, `post_verdict` only | `verdict/verdict` |
| `dr-general` on `EMAIL_MESSAGE` | `event/sender/email/domain/root` |
| `dr-general` on `EMAIL_VERDICT` or `EMAIL_ANALYSIS_COMPLETE` | `event/revision/verdict` |
| `dr-general` on `EMAIL_DISPOSITION` or `EMAIL_REPORT_RESOLVED` | `event/disposition` |
| Inside `scope` with `path: links` | `href_url/domain/root` |

The MDM is the root of a mail rule. Do not add `mdm/` or `event/`. The Hive
rejects `mdm/` paths and pre-verdict reads of `verdict`. Use a literal `?` segment to
walk a list, and `scope` when several conditions must describe the same element.
`dr-mail` paths with `*` or other glob segments are rejected.

## Operators

The complete `dr-mail` operator allowlist is:

`and`, `or`, `scope`, `exists`, `is`, `contains`, `starts with`, `ends with`,
`matches`, `is greater than`, `is lower than`, `is older than`, `cidr`,
`string distance`, `lookup`.

Use `not: true` on a condition to negate it; `is not` is not an operator.
`and` and `or` take `rules`; `scope` takes a single `rule`. See the platform's
[Detection Operators](../8-reference/detection-logic-operators.md) for operand syntax;
only the operators listed above are available in `dr-mail`.

`lookup` accepts only `hive://lookup/<name>` and reads the organization's lookup
Hive. Sensor-variable values (`[[name]]`) and template values (`{{ … }}`) are
rejected inside `detect`. Response templates are separate: the
[post-verdict example](custom-rules.md#what-a-post_verdict-rule-may-respond-with)
uses `{{ .msg_uuid }}` to bind an action to its message.

## Limits

| Per-rule limit | Maximum |
|---|---:|
| Record name (no prefix is reserved) | 64 bytes |
| Human-readable `name` | 256 bytes |
| Serialized `detect` JSON | 8 KiB |
| Detection nesting | 32 levels |
| `scope` operators | 2; nesting a scope inside another is rejected |
| `lookup` operators | 4 |
| Compiled regex instructions, one expression | 1,000 |
| Compiled regex instructions, all expressions | 5,000 |
| `respond` actions | 16 |
| Serialized `respond` JSON | 8 KiB |

Regex limits measure compiled instructions, not pattern characters. Validate
rules after changing regexes. Both `name` and `fp_notes` must be non-empty.
Scoring classes require `weight` from 1 to 100; graymail records must omit it.
`weight: 0` is accepted only for an inspection-only rule: a `pre_verdict` `signal`
with `severity: informational`, the tag `coverage`, no actions and no `shared_fact`.

## Choosing fields

| Question | Field or array scope |
|---|---|
| Who sent it? | `sender/email/local`, `sender/email/domain/root`, `sender/display_name` |
| Where would a reply go? | `headers/reply_to` (array of addresses), `sender/reply_to_mismatch` |
| Did authentication fail? | `auth/spf/result`, `auth/dmarc/result`; scope `auth/dkim` for individual signatures |
| What does the newest reply say? | `body/current_thread/text` or `body/current_thread/visible_text` |
| Does it claim to be a reply to a known conversation? | `body/is_reply`, `enrichments/thread_verification/known`, `enrichments/thread_verification/unverified_reply` |
| What kind of message does it appear to be? | `mail_type/type`; purpose classification is separate from the security verdict |
| Does one link disguise its destination? | Scope `links`; compare `href_url/domain/root` and `mismatched` |
| Is a link's domain new or suspicious? | Scope `enrichments/link_features`; read `domain`, `domain_age_days`, `popularity_bucket` |
| Does an attachment match an IOC? | Scope `attachments`; read `sha256` or another hash |
| What did attachment analysis actually inspect? | Scope `attachments`; inspect `explode/scanners` before interpreting scanner-specific results |
| Is this a known sender? | `enrichments/sender_profile/prevalence` (`none`, `new`, `rare`, `common`) |
| Is the sender impersonating an organization? | `enrichments/lookalike/org_domain_distance`, `enrichments/lookalike/vip_hit` |
| Is the display name a well-known brand over an address that is not the brand's? | `enrichments/lookalike/display_name_brand` |
| Does it contain validated payment cards, IBANs or US Social Security numbers? | `enrichments/pii/card_numbers`, `ibans`, `us_ssns`; counts only, with `truncated` for incomplete inspection. See [PIIFindings](#piifindings) |
| Does the message tell the reader to call a number (callback phishing)? | `enrichments/phone_numbers/body` and `enrichments/phone_numbers/attachments`; read `call_to_action`, `lure_terms`, `toll_free`. See [PhoneNumbers](#phonenumbers) |
| Is this attachment a web page that builds a file in the browser (HTML smuggling)? | Scope `attachments`; read `html/base64_bytes`, `html/payload_types`, `html/blob_download`, `html/atob`. See [HTMLIndicators](#htmlindicators) |
| Is a PDF short, locked, or carrying phone numbers? | Scope `attachments`; read `explode/pdf`. See [PDFInfo](#pdfinfo) |
| How much of the message does the reader actually see? | `body/current_thread/visible_chars` |
| What happened after a link was fetched? | `enrichments/detonation`; see [Link detonation](detections.md#link-detonation) |
| Was parsing or analysis incomplete? | `_meta/truncations`, `_meta/errors`, `_meta/explode_timeout`, `body/truncated` |

`scope` processes objects, not scalar strings. A scalar equality test on a whole
string array is not a membership test. To test membership in a string array, end
the path in `?`, such as `headers/domains/?`. Glob segments such as `*` are not
accepted in `dr-mail`.

An email address is decomposed into `local` and `domain`; `sender/email` is an
object, not a string containing `user@example.com`. A domain's `raw` is the full
host, while `root` is its registrable domain. Use an exact comparison on `root`
for an ownership test; a substring search can also match `example.com.evil.test`.
An IP literal has no registrable root domain.

`links` and `enrichments/link_features` are separate arrays. A scope on one does
not bind an element of the other. Match related features in a single
`link_features` scope using its own `domain` field.

## Presence and missing evidence

Optional fields are omitted when empty; pointer fields are omitted when unset.
A pointer to a number can preserve zero, such as domain age zero or an exact
lookalike distance of zero. Many boolean fields omit `false`, so `op: is` with
`value: false` is not a general test for a negative result. A missing enrichment
can mean that the work never ran or could not finish.

For example, this condition requires a measured sender-domain age:

```yaml
op: and
rules:
  - op: exists
    path: enrichments/sender_domain/age_days
  - op: is lower than
    path: enrichments/sender_domain/age_days
    value: 7
```

A presence check distinguishes missing data from a measured zero. It does not
turn an omitted boolean into proof of a negative result. Use the parent result
and its scanner or completion indicators when that distinction matters.

`external/spam_folder` is the clearest case: it is `true` for mail the provider had
already filed as junk (Gmail's Spam label, Microsoft 365's Junk Email folder) when it
was collected, and **absent** otherwise. Write "in the provider's spam folder" as
`op: is`, `value: true`, and "not in it" as that same condition with `not: true`;
`value: false` never matches. Both `external/spam_folder` and `external/folder` can be
read in either phase. Provider placement is context for what a rule *does*, not
evidence of a threat: the managed detections do not read it and it never changes a
score.

Profiles and external enrichments are available only when the pipeline stamps
them. Detonation arrives after the first verdict. A rule referencing it will not
match during the initial pass. The [backtest](custom-rules.md#what-a-backtest-can-evaluate)
does not reconstruct the original enrichment stamps.

## Message fields

The tables below describe the JSON objects reachable from an MDM. They are not
exhaustive: an MDM can carry fields that are not listed here. Each field
name is **relative to the object in that table**, not a complete detection path.
Follow the linked object types to build a path; use `scope` for arrays of objects.
For example, MDM → sender → email → domain → root becomes
`sender/email/domain/root`.

**Presence** describes JSON serialization, not whether collection succeeded:

- **Always**: emitted whenever its containing object exists; may still be empty.
- **Non-empty**: omitted for an empty string/list, zero number, or false boolean.
- **When set**: optional object or pointer; a set numeric pointer can contain zero.

Timestamps are RFC 3339 strings. `direction` is `inbound`, `outbound`, or
`internal`; `provider` is `m365`, `gworkspace` or `imap`. The verdict object is available
only after scoring. Recursive attachment children and attached messages remain
subject to parser and analysis depth limits.

### MDM

| Field | Type | Presence |
|---|---|---|
| `mdm_version` | integer | Always |
| `direction` | string | Always |
| `provider` | string | Always |
| `provider_host` | string | Non-empty. The mail server, for IMAP connections only |
| `msg_uuid` | string | Non-empty |
| `group_id` | string | Non-empty. The [message group](groups.md) this copy belongs to |
| `mailbox` | [Mailbox](#mailbox) | Always |
| `external` | [External](#external) | Always |
| `timestamps` | [Timestamps](#timestamps) | Always |
| `headers` | [Headers](#headers) | Always |
| `sender` | [Sender](#sender) | Always |
| `recipients` | [Recipients](#recipients) | Always |
| `subject` | string | Always |
| `body` | [Body](#body) | Always |
| `links` | array of [Link object](#link) | Non-empty |
| `attachments` | array of [Attachment](#attachment) | Non-empty |
| `auth` | [Auth](#auth) | Always |
| `hops` | array of [Hop](#hop) | Non-empty |
| `crypto` | [Crypto](#crypto) | When set |
| `enrichments` | [Enrichments](#enrichments) | When set |
| `verdict` | [VerdictInfo](#verdictinfo) | When set |
| `mail_type` | [MailTypeInfo](#mailtypeinfo) | When set |
| `_meta` | [Meta](#meta) | When set |

### MailTypeInfo

| Field | Type | Presence |
|---|---|---|
| `type` | string | Always |
| `reasons` | array of [MailTypeReason](#mailtypereason) | Always |
| `classifier_version` | string | Always |

`type` describes apparent purpose: `correspondence`, `transactional`,
`notification`, `marketing`, `solicitation`, or `unknown`. It does not establish
safety, authenticity, consent, or whether a recipient wants the message. Keep
unfamiliar values when reading newer data. An absent `mail_type` means not
classified, including historical messages; `unknown` is an explicit abstention.
Neither should suppress threat evidence or authorize a response.

Use `mail_type/type` in a `dr-mail` rule or `event/mail_type/type` in a platform
D&R rule on `EMAIL_MESSAGE`. Message-list filtering does not accept `mail_type`.

### MailTypeReason

| Field | Type | Presence |
|---|---|---|
| `code` | string | Always |
| `description` | string | Always |

### Mailbox

| Field | Type | Presence |
|---|---|---|
| `id` | string | Non-empty |
| `address` | string | Always |
| `upn` | string | Non-empty |
| `display_name` | string | Non-empty |

`upn` is the sign-in name of the mailbox owner. On Microsoft 365 it can differ from
`address`, so use it to match an email event to a sign-in event. An absent `upn`
means the provider did not report one.

### External

| Field | Type | Presence |
|---|---|---|
| `provider_message_id` | string | Always |
| `thread_id` | string | Non-empty |
| `folder` | string | Non-empty |
| `spam_folder` | boolean | Non-empty |

### Timestamps

| Field | Type | Presence |
|---|---|---|
| `sent` | timestamp | When set |
| `received` | timestamp | Always |
| `notified` | timestamp | When the provider notification reached LimaCharlie; absent for mail without a known notification |
| `ingested` | timestamp | Always |

### Headers

| Field | Type | Presence |
|---|---|---|
| `from` | [Address](#address) | Always |
| `reply_to` | array of [Address](#address) | Non-empty |
| `return_path` | [Address](#address) | When set |
| `null_return_path` | boolean | Non-empty |
| `message_id` | string | Non-empty |
| `in_reply_to` | string | Non-empty |
| `references` | array of string | Non-empty |
| `mailer` | string | Non-empty |
| `delivered_to` | string | Non-empty |
| `x_originating_ip` | string | Non-empty |
| `all` | array of [Header](#header) | Non-empty |
| `domains` | array of string | Non-empty |
| `ips` | array of string | Non-empty |

### Address

| Field | Type | Presence |
|---|---|---|
| `display_name` | string | Non-empty |
| `email` | [EmailAddress](#emailaddress) | Always |

### EmailAddress

| Field | Type | Presence |
|---|---|---|
| `local` | string | Non-empty |
| `domain` | [DomainInfo](#domaininfo) | Always |

### DomainInfo

| Field | Type | Presence |
|---|---|---|
| `raw` | string | Non-empty |
| `root` | string | Non-empty |
| `sld` | string | Non-empty |
| `tld` | string | Non-empty |
| `subdomain` | string | Non-empty |
| `punycode` | string | Non-empty |
| `is_idn` | boolean | Non-empty |

### Header

| Field | Type | Presence |
|---|---|---|
| `name` | string | Always |
| `value` | string | Always |

### Sender

| Field | Type | Presence |
|---|---|---|
| `display_name` | string | Non-empty |
| `email` | [EmailAddress](#emailaddress) | When set |
| `reply_to_mismatch` | boolean | Non-empty |
| `display_name_email` | string | Non-empty |
| `free_mail` | boolean | Non-empty |
| `disposable` | boolean | Non-empty |

### Recipients

| Field | Type | Presence |
|---|---|---|
| `to` | array of [Address](#address) | Non-empty |
| `cc` | array of [Address](#address) | Non-empty |
| `bcc` | array of [Address](#address) | Non-empty |
| `count` | integer | Non-empty |
| `undisclosed` | boolean | Non-empty |

### Body

| Field | Type | Presence |
|---|---|---|
| `html` | [HTMLBody](#htmlbody) | When set |
| `plain` | [PlainBody](#plainbody) | When set |
| `current_thread` | [ThreadSegment](#threadsegment) | When set |
| `previous_threads` | array of [PreviousThread](#previousthread) | Non-empty |
| `is_reply` | boolean | Non-empty |
| `ips` | array of string | Non-empty |
| `has_remote_images` | boolean | Non-empty |
| `hidden_text_present` | boolean | Non-empty |
| `language` | string | Non-empty |
| `truncated` | boolean | Non-empty |

`is_reply` records an unauthenticated header claim. Check
[ThreadVerification](#threadverification) before trusting the quoted history;
the pipeline includes the whole body in `current_thread` for an unverified reply.

### HTMLBody

| Field | Type | Presence |
|---|---|---|
| `raw` | string | Non-empty |
| `inner_text` | string | Non-empty |
| `display_text` | string | Non-empty |
| `charset` | string | Non-empty |
| `indicators` | [HTMLIndicators](#htmlindicators) | When the scan found something |

### PlainBody

| Field | Type | Presence |
|---|---|---|
| `raw` | string | Non-empty |

### ThreadSegment

| Field | Type | Presence |
|---|---|---|
| `text` | string | Non-empty |
| `renderings` | array of [ThreadRendering](#threadrendering) | Non-empty |
| `visible_text` | string | Non-empty |
| `visible_chars` | integer | Non-empty |
| `links` | array of [Link object](#link) | Non-empty |

`visible_chars` is the number of non-whitespace characters in `visible_text`. It
measures how much the reader is shown, and blank-line padding cannot inflate it.
A mail rule cannot compute a length itself because its regular expressions are
limited to short repeat counts, so use this field for "the message is a two-line
note" conditions.

### ThreadRendering

| Field | Type | Presence |
|---|---|---|
| `kind` | string | Always |
| `text` | string | Non-empty |
| `links` | array of [Link object](#link) | Non-empty |

### Link

| Field | Type | Presence |
|---|---|---|
| `href_url` | [URLInfo](#urlinfo) | Always |
| `display_text` | string | Non-empty |
| `display_url` | string | Non-empty |
| `mismatched` | boolean | Non-empty |
| `visible` | boolean | Non-empty |
| `source` | string | Non-empty |
| `from_form` | boolean | Non-empty |
| `form_password_input` | boolean | Non-empty |
| `rewritten_by` | string | Non-empty |
| `rewritten_url` | string | Non-empty |
| `unverified_hint` | boolean | Non-empty |
| `hint_mismatch` | boolean | Non-empty |
| `gateway_stand_in` | boolean | Non-empty |
| `redirects_resolved` | array of string | Non-empty |
| `qr_sources` | array of [QRSource](#qrsource) | Non-empty |
| `display_text_varies` | boolean | Non-empty |
| `display_text_unseen` | boolean | Non-empty |
| `landing_inspected` | boolean | Non-empty |
| `landing_password_input` | boolean | Non-empty |
| `landing_form_action_hosts` | array of string | Non-empty |

`source` is `html`, `plain` or `qr`. To ask whether a link came from a QR code, test
that `qr_sources` exists. A link that is both in the body and in a QR code keeps the
source of the body link and also carries `qr_sources`.

`display_text_varies` means the same URL appears under more than one label, and
`display_text` holds only the first. `display_text_unseen` means `display_text` is
not text the reader sees, such as hidden text or an image's alternative text.

The `landing_*` fields describe the page this link led to when
[link detonation](detections.md#link-detonation) read it. Read the other two only
when `landing_inspected` is `true`. Without it, the page is unknown, not clean. Like
the rest of detonation, they arrive after the first verdict.

`unverified_hint` marks a destination derived from an author-controlled hint,
rather than decoded from a gateway wrapper. It is a lead to investigate, not
proof of where a click goes. `hint_mismatch` marks disagreement between that hint
and a decoded destination; when both links are emitted, it is set on both.

`gateway_stand_in` marks an address that was not in the message. Some gateways
(Mimecast) keep the full destination on their own servers and show only its host
name, so the parser adds an address for that host next to the gateway's own link.
Domain checks run on the added address. Link detonation opens the gateway's link,
because that one leads to the real page. Only the parser sets this field, and
messages processed before it existed do not carry it.

### QRSource

Where a QR code that carries the link was found.

| Field | Type | Presence |
|---|---|---|
| `attachment` | string | Non-empty. Name of the attachment the reader received |
| `attachment_sha256` | string | Non-empty |
| `file` | string | Non-empty. Name of the inner file, when the code was in a file extracted from the attachment |
| `file_sha256` | string | Non-empty |

For example, this condition matches a QR code that leads to a bare IP address:

```yaml
op: scope
path: links
rule:
  op: and
  rules:
    - op: exists
      path: qr_sources
    - op: is
      path: href_url/is_ip
      value: true
```

### URLInfo

| Field | Type | Presence |
|---|---|---|
| `raw` | string | Non-empty |
| `scheme` | string | Non-empty |
| `domain` | [DomainInfo](#domaininfo) | Always |
| `path` | string | Non-empty |
| `query` | string | Non-empty |
| `fragment` | string | Non-empty |
| `is_ip` | boolean | Non-empty |
| `port` | integer | Non-empty |

### PreviousThread

| Field | Type | Presence |
|---|---|---|
| `sender` | string | Non-empty |
| `ts` | timestamp | When set |
| `text_excerpt` | string | Non-empty |

### Attachment

| Field | Type | Presence |
|---|---|---|
| `file_name` | string | Non-empty |
| `file_extension` | string | Non-empty |
| `content_type` | string | Non-empty |
| `content_disposition` | string | Non-empty |
| `content_id` | string | Non-empty |
| `size` | integer | Non-empty |
| `md5` | string | Non-empty |
| `sha1` | string | Non-empty |
| `sha256` | string | Non-empty |
| `tlsh` | string | Non-empty |
| `magic_type` | string | Non-empty |
| `is_inline` | boolean | Non-empty |
| `html` | [HTMLIndicators](#htmlindicators) | When the part is HTML-like |
| `static` | [StaticScan](#staticscan) | When a static reader recognised the part |
| `explode` | [Explode](#explode) | When set |

`html` is computed from the attachment's own bytes when the message is parsed, so
it does not depend on attachment analysis. It is present exactly when the part
was recognised as HTML-like (an HTML or SVG file, or any part whose first bytes
open like a web page, whatever it is called). An absent block means "not a web
page", never "a clean web page".

### HTMLIndicators

Structural facts from a bounded scan of an HTML-like document: an attachment, or
the HTML body. HTML smuggling is a structure, not a string: a large blob of
encoded data, a few lines of script that decode it, and a browser call that
saves the result as a download. No single field below is a finding, because HTML
exports embed images as base64 and ordinary pages call `atob`. Combine them.
Keyword fields are matched on a normalised view of the document (lower case,
whitespace and quotes removed), so spacing and case do not matter, but splitting a
word across string pieces (`'at'+'ob'`) defeats them. The encoded data and its
decoded type are reported for that reason.

| Field | Type | Presence |
|---|---|---|
| `scripts` | integer | Non-empty |
| `event_handlers` | boolean | Non-empty |
| `base64_bytes` | integer | Non-empty |
| `base64_max_run` | integer | Non-empty |
| `numeric_array_bytes` | integer | Non-empty |
| `payload_types` | array of string | Non-empty |
| `atob` | boolean | Non-empty |
| `eval` | boolean | Non-empty |
| `from_char_code` | boolean | Non-empty |
| `unescape` | boolean | Non-empty |
| `document_write` | boolean | Non-empty |
| `blob_download` | boolean | Non-empty |
| `download_attr` | boolean | Non-empty |
| `auto_click` | boolean | Non-empty |
| `js_redirect` | boolean | Non-empty |
| `meta_refresh` | boolean | Non-empty |
| `password_input` | boolean | Non-empty |
| `remote_form_action` | boolean | Non-empty |
| `truncated` | boolean | Non-empty |

- `scripts` counts `<script` elements. `event_handlers` means an inline `on*`
  attribute (`onload`, `onerror`, `onclick`, and similar) appears. Both are
  ordinary in web pages and meaningful in an SVG image or a message body.
- `base64_bytes` is the total length of base64 runs of at least 256 characters;
  `base64_max_run` is the longest single run; `numeric_array_bytes` is the
  longest run of only digits and commas (a payload written as a decimal array).
- `payload_types` are the file types the first encoded runs decode to, in the
  same vocabulary as `magic_type` (`Zip archive`, `PE executable`, ...). Empty
  means none decoded to a recognised format, not that none is a payload.
- `blob_download` means the page builds a `Blob` and hands it to the browser to
  save. `download_attr` means a `download` attribute or property is set, and
  `auto_click` that script clicks or dispatches an event.
- `js_redirect` and `meta_refresh` mean the page navigates itself.
  `password_input` means a password field; `remote_form_action` means a form
  posts to an absolute URL.
- `truncated` means the scan stopped at its byte limit (16 MiB); everything else
  describes the prefix.

### Explode

| Field | Type | Presence |
|---|---|---|
| `depth` | integer | Non-empty |
| `children` | array of [Attachment](#attachment) | Non-empty |
| `message` | [MDM](#mdm) | When set |
| `vba` | [VBAInfo](#vbainfo) | When set |
| `qr` | array of [QRCode](#qrcode) | Non-empty |
| `ocr_excerpt` | string | Non-empty |
| `logos` | array of [LogoMatch](#logomatch) | Non-empty |
| `logo_brand_count` | integer | Non-empty |
| `logo_incomplete` | boolean | Non-empty |
| `pdf` | [PDFInfo](#pdfinfo) | When set |
| `yara_matches` | array of string | Non-empty |
| `archive` | [ArchiveInfo](#archiveinfo) | When set |
| `flavors` | array of string | Non-empty |
| `scanners` | array of string | Non-empty |
| `file_count` | integer | Non-empty |
| `truncated` | boolean | Non-empty |
| `truncation_reasons` | array of string | Non-empty |

`logos` lists the well-known brands whose logo the scanner found in an image, or on
the first page of a PDF. Like `ocr_excerpt`, it covers the attachment's whole tree.
There is one entry per brand, highest score first. `logo_brand_count` is the length
of that list, because a rule cannot take an array's length. Use it to ask for two or
more brands. `logo_incomplete` means the logo scanner did not examine at least one
file, because it timed out, failed or could not decode the image. It tells "no logo
found" apart from "not looked". Logo matching is supporting evidence. It misses some
logos and can match a look-alike, so an absent logo means nothing and a present one is
never conclusive alone.

### LogoMatch

| Field | Type | Presence |
|---|---|---|
| `brand` | string | Always. The same brand names the display-name rules use |
| `score` | number | Always. Scanner confidence above 0 and up to 1 |
| `method` | string | Always. `hash` when the image is the logo, `sift` when a logo appears within the image |

### StaticScan

Facts the parser reads from an attachment's own bytes, so they exist whether or not
attachment analysis ran. An absent block means no static reader recognised the part.
It never means the part was inspected and found clean. Every reader is bounded, and a
part larger than the bytes kept for reading is not read at all.

| Field | Type | Presence |
|---|---|---|
| `shortcuts` | array of shortcut objects | Non-empty |
| `calendar` | calendar object | For an iCalendar part |
| `zip` | zip object | When the reading found something to report |
| `rtf_font_entries` | integer | Non-empty |
| `file_scheme_link` | boolean | Non-empty |

- `shortcuts` covers `.lnk`, `.url`, `.library-ms` and `.searchConnector-ms` files, and
  those inside a small archive. Each entry has `kind`, `in_archive`, `arguments` (the
  clipped command line of a `.lnk`) and `network_target`, which means the shortcut,
  its icon or its library location names a remote host. Opening or viewing such a file
  makes Windows authenticate to that host.
- `calendar` describes an `.ics` attachment or a `text/calendar` part: `method`,
  `scale`, `prod_id`, `events`, `attendees` (the largest count in one event),
  `summary`, `description`, `url_count`, `url_hosts`, `embedded_binary`,
  `embedded_file_names`, `hidden_chars` (invisible and text-reordering characters),
  and the script flags `atob`, `eval` and `document_write`. Calendar URLs are not
  merged into the message's `links`, so a rule over them reads these fields.
- `zip` describes a ZIP container small enough to read whole, which includes Office
  documents. It carries `spoofed_extension_path`, `html_file_scheme_link`,
  `ooxml_external` and `unread`, which means an entry that would have been opened was
  encrypted, too large or past the byte budget.
- `rtf_font_entries` counts font definitions in an RTF document. A real document has a
  handful. Tens of thousands is the trigger for a known Office parser flaw.
- `file_scheme_link` means a web page attachment names a `file:` URL in a link, image
  or form.

### PDFInfo

What the analyzer's PDF scanner reported about one file. Unlike the other
findings, it does not aggregate over the tree: a PDF inside an archive carries
its own block on its own child. The analyzer does not return a PDF's text, so
this is everything a rule gets about a PDF's content.

| Field | Type | Presence |
|---|---|---|
| `pages` | integer | Non-empty |
| `words` | integer | Non-empty |
| `images` | integer | Non-empty |
| `encrypted` | boolean | Non-empty |
| `needs_password` | boolean | Non-empty |
| `embedded_files` | integer | Non-empty |
| `links` | integer | Non-empty |
| `phones` | array of string | Non-empty |

`encrypted` includes owner-password restrictions on a readable PDF.
`needs_password` means opening requires a password; the analyzer stops without
examining its content. A locked PDF is unexamined, not empty. An owner password
alone does not make a PDF opaque.
`phones` holds the telephone numbers the analyzer read from the text layer, digits
only, exactly as it reported them (separators and any leading `+` are dropped), at
most 16. They are raw evidence: read
[`enrichments/phone_numbers`](#phonenumbers) instead, which validates them.

### VBAInfo

| Field | Type | Presence |
|---|---|---|
| `auto_exec` | array of string | Non-empty |
| `suspicious` | array of string | Non-empty |
| `hex_strings` | array of string | Non-empty |

### QRCode

| Field | Type | Presence |
|---|---|---|
| `url` | string | Non-empty |

### ArchiveInfo

| Field | Type | Presence |
|---|---|---|
| `encrypted` | boolean | Non-empty |
| `file_count` | integer | Non-empty |
| `max_depth_hit` | boolean | Non-empty |

### Auth

| Field | Type | Presence |
|---|---|---|
| `spf` | [SPFResult](#spfresult) | When set |
| `dkim` | array of [DKIMResult](#dkimresult) | Non-empty |
| `dmarc` | [DMARCResult](#dmarcresult) | When set |
| `arc` | [ARCResult](#arcresult) | When set |
| `compauth` | [CompAuthResult](#compauthresult) | When set |
| `dmarc_source` | string | Non-empty |

`dmarc_source` tells a missing DMARC record apart from a missing answer:

| Value | Meaning |
|---|---|
| `header` | The receiving provider reported a DMARC result |
| `no_record` | The provider reported SPF or DKIM but no DMARC result, because the sender's domain publishes no DMARC record |
| `unavailable` | No trusted provider header was found. The DMARC result is unknown, and `dmarc` is absent |

### SPFResult

| Field | Type | Presence |
|---|---|---|
| `result` | string | Non-empty |
| `domain` | string | Non-empty |

### DKIMResult

| Field | Type | Presence |
|---|---|---|
| `result` | string | Non-empty |
| `domain` | string | Non-empty |
| `selector` | string | Non-empty |

### DMARCResult

| Field | Type | Presence |
|---|---|---|
| `result` | string | Non-empty |
| `policy` | string | Non-empty |
| `alignment` | boolean | Non-empty |
| `no_record` | boolean | Non-empty. The sender's domain publishes no DMARC record |
| `inferred` | boolean | Non-empty. The provider reported no DMARC result, so `result` was filled in as `none` |
| `spf_aligned` | boolean | Non-empty. SPF passed for a domain that matches the From domain |
| `dkim_aligned` | boolean | Non-empty. A DKIM signature passed for a domain that matches the From domain |

`spf_aligned` and `dkim_aligned` compare organizational domains (relaxed alignment).

### ARCResult

| Field | Type | Presence |
|---|---|---|
| `result` | string | Non-empty |

### CompAuthResult

| Field | Type | Presence |
|---|---|---|
| `result` | string | Non-empty |
| `reason` | string | Non-empty |

### Hop

| Field | Type | Presence |
|---|---|---|
| `by` | string | Non-empty |
| `from` | string | Non-empty |
| `ip` | string | Non-empty |
| `protocol` | string | Non-empty |
| `ts` | timestamp | When set |
| `delay_s` | integer | Non-empty |
| `transport` | string | Non-empty |
| `tls` | [HopTLS](#hoptls) | When set |
| `crypto_use` | string | Non-empty |
| `crypto_algorithm` | string | Non-empty |
| `pq_status` | string | Non-empty |
| `legacy_reason` | string | Non-empty |

`transport` is `tls` (the hop's own header says TLS was used), `plaintext` (a network SMTP session with a non-loopback peer and no sign of TLS) or `unknown` (the header does not say; internal hand-offs land here, never in `plaintext`). `tls` is set only when `transport` is `tls`. `crypto_use` is `key_exchange`. `crypto_algorithm` is the key-exchange group when the header reports one, otherwise the TLS version (`X25519MLKEM768`, `TLS1.3`). `pq_status` is `pq`, `hybrid`, `classical`, `legacy` or `unknown`, and `legacy_reason` says why a hop is `legacy`: `plaintext_smtp`, `tls_version`, `weak_cipher` or `key_exchange`. A hop that says nothing about its session is `unknown`, never `classical`. Messages stored before these fields existed have none of them. See [Crypto](#crypto) for how they are read.

### HopTLS

What one Received header reports about its TLS session. Most MTAs report only part of it, so every field is optional; a bare `with ESMTPS` yields an empty object.

| Field | Type | Presence |
|---|---|---|
| `version` | string | Non-empty |
| `cipher` | string | Non-empty |
| `cipher_bits` | integer | Non-empty |
| `key_exchange` | string | Non-empty |

`version` is normalized (`TLS1.3`, `TLS1.2`, `TLS1.1`, `TLS1.0`, `SSL3`, `SSL2`). `cipher` is the suite as the MTA wrote it. `key_exchange` is the group when the header reports one (`X25519`, `P-256`, `P-384`, `X25519MLKEM768`, `DHE-2048`); only a few MTAs do.

### Crypto

The cryptography the message reports about itself: the TLS session of each relay and the algorithm of every DKIM and ARC signature. It feeds the [post-quantum readiness](../1-getting-started/post-quantum-readiness.md) inventory and is informational: it never changes a score or a verdict. Absent when the message carried neither a Received header nor a signature, and on messages stored before this field existed.

Every value is what a header claims. The topmost Received headers were written by your own provider, the lower ones by relays further upstream and the lowest by the sender, and a signature is whatever the sender typed. The model records the chain as found and makes no trust judgement; a rule that wants only your own hops picks them from `hops` with your topology in hand.

| Field | Type | Presence |
|---|---|---|
| `pq_status` | string | Always |
| `transport` | [TransportCrypto](#transportcrypto) | Always |
| `weakest_signature_pq_status` | string | Non-empty |
| `legacy_signatures` | integer | Non-empty |
| `legacy_signature_keys` | string | Non-empty |
| `signatures_total` | integer | Non-empty |
| `signatures` | array of [SignatureCrypto](#signaturecrypto) | Non-empty |

`pq_status` is the weakest status across every hop and signature (`legacy`, then `classical`, `hybrid`, `pq`); `unknown` when none could be classified. `signatures` lists at most 32 entries; when the message carried more, `signatures_total` says how many.

`legacy_signature_keys` lists the message's `legacy` signatures only, one entry per signature as `owner|kind|domain|selector|crypto_algorithm|key_bits|legacy_reason`, sorted, de-duplicated and joined with `;` (at most 32 entries). `owner` is `org` (mail you sent, outbound or internal, signed by a domain aligned with the From address), `sending_service` (mail you sent, outbound or internal, signed by another domain, such as an email-sending service's shared key) or `external` (mail you received from outside). `key_bits` is empty when unknown. A value never contains `|` or `;`. It is one string so an LCQL search can group messages by it: the [Crypto Readiness email worklist](../1-getting-started/post-quantum-readiness.md#the-email-worklist) is built that way.

### TransportCrypto

| Field | Type | Presence |
|---|---|---|
| `hops` | integer | Always |
| `tls_hops` | integer | Always |
| `plaintext_hops` | integer | Always |
| `unknown_hops` | integer | Always |
| `legacy_hops` | integer | Always |
| `weakest_pq_status` | string | Non-empty |
| `min_tls_version` | string | Non-empty |
| `legacy_hop_keys` | string | Non-empty |

`legacy_hops` counts hops that are plaintext and hops that used TLS with a weak version, cipher or key exchange. A hop that says `ESMTPS` and nothing else counts as a TLS hop with `pq_status` `unknown`. `min_tls_version` is the lowest version any hop reported.

`legacy_hop_keys` lists the message's `legacy` hops only, one entry per hop as `owner|by|transport|tls_version|legacy_reason`, in the same format as `legacy_signature_keys`. `owner` is `org` (your own mail server: on mail you sent, a host under your domain; on mail you received, only the hop where your provider accepted the message from a host under your mailbox's domain or from your inbound gateway), `provider` (your mail provider's own servers) or `external` (everything else).

### SignatureCrypto

| Field | Type | Presence |
|---|---|---|
| `kind` | string | Always |
| `instance` | integer | Non-empty |
| `domain` | string | Non-empty |
| `selector` | string | Non-empty |
| `algorithm` | string | Non-empty |
| `hash` | string | Non-empty |
| `crypto_use` | string | Always |
| `crypto_algorithm` | string | Non-empty |
| `key_bits` | integer | Non-empty |
| `pq_status` | string | Always |
| `legacy_reason` | string | Non-empty |
| `result` | string | Non-empty |

`kind` is `dkim`, `arc-seal` or `arc-message-signature`; `instance` is the ARC instance and absent for DKIM. `algorithm` is the `a=` tag in lower case (`rsa-sha256`, `ed25519-sha256`) and `hash` its digest. `crypto_use` is `signature`. `crypto_algorithm` is normalized (`RSA-2048`, `RSA-1024`, `Ed25519`); `RSA` when the key size could not be read. `key_bits` is the RSA modulus size, read from the length of the signature value, so no DNS lookup is involved. `legacy_reason` is `sha1` or `rsa_key_size`. `result` is the pass or fail the provider reported for the DKIM signature with the same domain and selector, when exactly one matches; empty means no verdict was reported, not a failure.

Example conditions. Mail that crossed any plaintext SMTP hop:

```yaml
op: is greater than
path: crypto/transport/plaintext_hops
value: 0
```

A signature that is weak today, for example a SHA-1 DKIM signature or an RSA key under 2048 bits, read in one scope, so the test is applied to each signature on its own:

```yaml
op: scope
path: crypto/signatures
rule:
  op: is
  path: pq_status
  value: legacy
```

Because `crypto` is informational and often absent, treat a missing field as unknown, not as a pass (see [Presence and missing evidence](#presence-and-missing-evidence)).

### Enrichments

| Field | Type | Presence |
|---|---|---|
| `sender_profile` | [SenderProfile](#senderprofile) | When set |
| `domain_profile` | [SenderProfile](#senderprofile) | When set |
| `sender_domain` | [SenderDomain](#senderdomain) | When set |
| `link_features` | array of [LinkFeature](#linkfeature) | Non-empty |
| `lookalike` | [Lookalike](#lookalike) | When set |
| `thread_verification` | [ThreadVerification](#threadverification) | When set |
| `password_in_body` | boolean | Non-empty |
| `detonation` | [Detonation](#detonation) | When set |
| `detonation_results` | array of [Detonation](#detonation) | Non-empty. One result per URL that was opened; `detonation` is the most serious of them |
| `brand_claims` | [BrandClaims](#brandclaims) | When a brand was recognised |
| `phone_numbers` | [PhoneNumbers](#phonenumbers) | When a number was found |
| `pii` | [PIIFindings](#piifindings) | When a validated value was found or inspection was truncated |
| `template` | [Template](#template) | When the message is a recognised platform notification |

### Template

Set when the message is a canonical notification relayed by a platform, such as a
document share, a code-hosting notification, a meeting recording share, an event
registration or a payment receipt. It records what the identity fields in the
message mean, so that a notification sent on someone's behalf is not read as
impersonation. It never says the content is safe. Absent means not recognised, which
includes messages too large to be examined whole.

| Field | Type | Presence |
|---|---|---|
| `kind` | string | Always inside `template`. The recognised flow, for example `google-drive-share` |
| `actor_identity` | object | When the notification carries an actor identity |
| `actor_name_only` | boolean | Non-empty. The notification names an actor that is not bound to an account. It grants no identity discount |
| `actor_display` | boolean | Non-empty. The From display name and address are exactly what this template explains |
| `actor_reply_to` | boolean | Non-empty. Every Reply-To entry is a canonical participant of the event |
| `merchant_reply_to` | boolean | Non-empty. A receipt's reply address matches its support field |
| `receipt_support_only` | boolean | Non-empty. Phone numbers appear only in the expected support footer, with no charge, refund or cancel alarm |

Each flag is proven separately, so recognising a platform never sets all of them.

### PIIFindings

Counts of distinct validated values across the subject, plain body, HTML text,
attachment OCR and attached messages. Quoted and hidden body text count because
that text was sent too. Repeating a value in two body renderings counts once.
The facts contain no values, masked values, prefixes or hashes.

| Field | Type | Presence |
|---|---|---|
| `card_numbers` | integer | Always inside `pii`, including zero |
| `ibans` | integer | Always inside `pii`, including zero |
| `us_ssns` | integer | Always inside `pii`, including zero |
| `truncated` | boolean | Only when inspection was incomplete |

Payment cards require a supported issuer prefix and length and a valid Luhn
checksum. IBANs require registered country length and structure plus valid mod-97
check digits. US Social Security numbers require valid area, group and serial
shapes; common published placeholders are excluded. Dashed `NNN-NN-NNNN` values
need no label, so similarly shaped internal IDs can match. Spaced or contiguous
forms need a preceding SSN or social-security label. These validators recognize
plausible values; they cannot establish that an account or identity exists.

Scanning is bounded to 512 KiB per text, 2 MiB total and 1,000 distinct values per
kind. `truncated: true` makes counts lower bounds, including an all-zero block
when nothing was found before a limit, or attachment extraction was unavailable.
Known parser limits and unavailable extraction inside attached messages also set
the flag. The entire `pii` block is omitted when available-text inspection
completes without a finding. Text inside ordinary document, spreadsheet and PDF
files is not inspected by this detector; OCR and attached-message text are covered.
Counts remain lower bounds for excluded file text even when `truncated` is absent.
Missing findings are not assurance that all attachments were examined.

See [outbound data loss detections](detections.md#outbound-data-loss-detections).

### SenderProfile

| Field | Type | Presence |
|---|---|---|
| `first_seen_ts` | timestamp | When set |
| `days_known` | integer | Non-empty |
| `msg_count_30d` | integer | Non-empty |
| `flagged_count_180d` | integer | Non-empty |
| `sparse_flagged_history` | boolean | Non-empty |
| `established_high_volume` | boolean | Non-empty |
| `flagged_count_other_addresses_180d` | integer | Non-empty |
| `prevalence` | string | Non-empty |
| `profile_key` | string | Non-empty |

`established_high_volume` describes sustained sending history;
`sparse_flagged_history` qualifies that history with a low historical flag count.
Neither establishes safety or overrides content and authentication findings.

### SenderDomain

| Field | Type | Presence |
|---|---|---|
| `domain` | string | Non-empty |
| `age_days` | integer | When set |
| `registered_ts` | timestamp | When set |

### LinkFeature

| Field | Type | Presence |
|---|---|---|
| `domain` | string | Non-empty |
| `domain_age_days` | integer | When set |
| `popularity_bucket` | string | Non-empty |
| `in_urlhaus` | boolean | Non-empty |
| `feed_lookup_skipped` | boolean | Non-empty |
| `mixed_script` | boolean | Non-empty |
| `credentials_in_url` | boolean | Non-empty |
| `credential_path` | boolean | Non-empty. The URL path looks like a login or account page |

When `feed_lookup_skipped` is true, that URL exceeded the per-message lookup
budget. An absent or false `in_urlhaus` then means it was not checked, rather than
a completed lookup with no hit.

### ThreadVerification

| Field | Type | Presence |
|---|---|---|
| `checked` | integer | Non-empty |
| `known` | boolean | Non-empty |
| `unverified_reply` | boolean | Non-empty |

This optional block checks inbound reply references against mail the organization
participated in. `checked` counts bounded lookups; `known` means at least one
qualifying referenced message was found. A message from the same external sender
alone does not qualify. `unverified_reply` identifies an unsupported reply claim.
An absent block, or an omitted false boolean, does not prove the thread is safe;
lookup failure must not be treated as evidence against a message.

### Lookalike

| Field | Type | Presence |
|---|---|---|
| `vip_hit` | string | Non-empty |
| `org_domain_distance` | integer | When set |
| `brand_domain_distance` | integer | When set |
| `display_name_brand` | string | Non-empty |

`display_name_brand` names a well-known brand (for example `paypal`, `microsoft`,
`docusign`) when the sender's display name is that brand plus only role words such
as Support, Security or Team, and the sender's domain does not belong to the brand.
A personal name beside the brand ("John Smith via PayPal"), another company, or the
brand's own mail (regional domains included) never sets it. Consumer mailbox
domains such as `outlook.com` and `gmail.com` are never a brand's own. It needs no
organization configuration.

### BrandClaims

Well-known brands that the message's pictures, or the page behind a link, claim to
be. A brand is listed only when it is not the brand's own mail or page. Brand names
are the same ones `display_name_brand` uses. An absent field is not proof that no
brand is shown. Use these fields as supporting evidence, together with other
conditions.

| Field | Type | Presence |
|---|---|---|
| `image_brand` | string | Non-empty. Brand named by the text in an image |
| `image_text` | string | Non-empty. Text of the images that name a brand, joined and shortened |
| `logo_brand` | string | Non-empty. Brand whose logo was found in an image or on the first page of a PDF |
| `landing_brand` | string | Non-empty. Brand the landing page claims to be, when the page is not on that brand's domains |
| `landing_claim` | string | Non-empty. Where the claim was read: `title` or `text` |
| `landing_credential_form` | boolean | Non-empty. The landing page has a password field, or a form that posts to another domain |
| `logo_landing_agrees` | boolean | Non-empty. The landing page claims a brand whose logo is also in the message |

The `landing_*` fields and `logo_landing_agrees` need
[link detonation](detections.md#link-detonation), so they arrive after the first
verdict.

### PhoneNumbers

The telephone numbers a message asks its reader to use. Callback phishing carries
no link and often no attachment payload: the harm is the phone call, so the number
is a fact of its own. Numbers are normalised (`+18885550142`), validated (a
numbering-plan shape, not an order number), distinct and bounded.

| Field | Type | Presence |
|---|---|---|
| `body` | [PhoneSource](#phonesource) | When a number was found |
| `attachments` | [PhoneSource](#phonesource) | When a number was found |
| `pdf` | [PhoneSource](#phonesource) | When a PDF carried a valid number |
| `pdf_documents` | array of [PDFPhoneDocument](#pdfphonedocument) | When a root PDF carried a valid number |

`body` reads the newest segment the sender wrote (quoted history never supplies a
number). `attachments` unions the text recovered from images by OCR, the numbers
the PDF scanner read, and the body of attached messages: its number fields
(`count`, `numbers`, `toll_free`) are a union, while its context fields
(`call_to_action`, `toll_free_call_to_action`, `lure_terms`, `text_chars`) all
come from the one text that looks most like a callback lure, never a mixture of
unrelated texts. `pdf` holds only the numbers read from PDF text layers, so a rule
about a PDF is not satisfied by a number in an image. A PDF contributes numbers
only, with no `call_to_action` or `lure_terms`, and only North American numbers can
be recognised from it. `pdf_documents` binds validated numbers and shape to each
root PDF separately; a number from one file cannot satisfy a rule about another
file's page or word count. Absent means no number was found in the sources that were
available: an image that was not OCRed says nothing.

### PDFPhoneDocument

One root PDF attachment, up to 128 records. Small candidates are retained first
when the limit is reached. OCR, attached-message numbers and cross-document joins
do not supply these facts.

| Field | Type | Presence |
|---|---|---|
| `count` | integer | Always; distinct validated numbers in this PDF |
| `pages` | integer | Always; analyzer-reported page count |
| `words` | integer | Always; analyzer-reported word count |

### PhoneSource

| Field | Type | Presence |
|---|---|---|
| `count` | integer | Non-empty |
| `numbers` | array of string | Non-empty |
| `toll_free` | boolean | Non-empty |
| `call_to_action` | boolean | Non-empty |
| `toll_free_call_to_action` | boolean | Non-empty |
| `lure_terms` | integer | Non-empty |
| `text_chars` | integer | Non-empty |

`numbers` keeps at most five. `call_to_action` is true when a number sits within
about 80 characters of a verb that tells the reader to use it (call, dial,
contact, reach, helpline...). `toll_free_call_to_action` is true when the same
number is toll-free and has that call to action; `toll_free` and `call_to_action`
alone can belong to two different numbers. `lure_terms` counts distinct billing and support
words in the same text (purchase, subscription, invoice, refund, renew, charged,
antivirus, ...); one is ordinary commerce, four beside a phone number is the
callback-lure shape. The vocabulary is English. `text_chars` is the length of the
text examined.

### Detonation

| Field | Type | Presence |
|---|---|---|
| `url` | string | Always |
| `hops` | array of [DetonationHop](#detonationhop) | Non-empty |
| `landing` | [DetonationLanding](#detonationlanding) | When set |
| `refusal` | [DetonationRefusal](#detonationrefusal) | When set |
| `any_refused_scan` | boolean | Non-empty. At least one of the message's links was refused, even if this result is about another link |
| `elapsed_ms` | integer | Non-empty |
| `detonated_at` | timestamp | Always |

### DetonationHop

| Field | Type | Presence |
|---|---|---|
| `requested_url` | string | Non-empty |
| `host` | string | Non-empty |
| `resolved_ips` | array of string | Non-empty |
| `blocked_ips` | array of [DetonationBlockedIP](#detonationblockedip) | Non-empty |
| `connected_addr` | string | Non-empty |
| `status` | integer | Non-empty |
| `next_url` | string | Non-empty |
| `tls` | [DetonationTLS](#detonationtls) | When set |
| `duration_ms` | integer | Non-empty |
| `refusal` | [DetonationRefusal](#detonationrefusal) | When set |

### DetonationBlockedIP

| Field | Type | Presence |
|---|---|---|
| `ip` | string | Always |
| `reason` | string | Always |

### DetonationTLS

| Field | Type | Presence |
|---|---|---|
| `sni` | string | Non-empty |
| `version` | string | Non-empty |
| `cipher_suite` | string | Non-empty |
| `subject` | string | Non-empty |
| `issuer` | string | Non-empty |
| `sans` | array of string | Non-empty |
| `not_before` | timestamp | When set |
| `not_after` | timestamp | When set |
| `san_matches_host` | boolean | Always |
| `verified` | boolean | Always |
| `verify_error` | string | Non-empty |

### DetonationRefusal

| Field | Type | Presence |
|---|---|---|
| `reason` | string | Always |
| `kind` | string | Non-empty |
| `refusal_category` | string | When the refusal is about an address and the producer sets it. Values: `private_address`, `cloud_metadata`, `non_public_address`, `service_endpoint`, `scanner_policy`, `unavailable`. See [A refusal is a result](detections.md#a-refusal-is-a-result-not-an-error) |

### DetonationLanding

| Field | Type | Presence |
|---|---|---|
| `effective_url` | string | Non-empty |
| `status` | integer | Non-empty |
| `body_sha256` | string | Non-empty |
| `body_bytes` | integer | Always |
| `body_complete` | boolean | Always |
| `title` | string | Non-empty |
| `text_excerpt` | string | Non-empty |
| `has_password_input` | boolean | Non-empty |
| `form_count` | integer | Non-empty |
| `form_action_hosts` | array of string | Non-empty |
| `signals_truncated` | boolean | Non-empty |

### VerdictInfo

| Field | Type | Presence |
|---|---|---|
| `verdict` | string | Always |
| `severity` | string | Non-empty |
| `rule_severity` | string | Non-empty |
| `inspection_incomplete` | boolean | Non-empty |
| `coverage_signals` | array of string | Non-empty |
| `link_inspection_required` | boolean | Non-empty. See [The verdict](detections.md#the-verdict) |
| `score` | integer | Always |
| `top_signals` | array of [TopSignal](#topsignal) | Non-empty |
| `matched_signals` | array of string | Non-empty |
| `tags` | array of string | Non-empty |
| `engine_version` | string | Non-empty |
| `decided_at` | timestamp | Always |
| `mode` | string | Non-empty |
| `campaign_id` | string | Non-empty |

### TopSignal

| Field | Type | Presence |
|---|---|---|
| `rule_id` | string | Always |
| `name` | string | Non-empty |
| `weight` | integer | Non-empty |
| `renderings` | array of string | Non-empty |

### Meta

| Field | Type | Presence |
|---|---|---|
| `truncations` | array of string | Non-empty |
| `errors` | array of [ParseError](#parseerror) | Non-empty |
| `explode_timeout` | boolean | Non-empty |

### ParseError

| Field | Type | Presence |
|---|---|---|
| `stage` | string | Always |
| `code` | string | Non-empty |
| `message` | string | Always |

When present, `code` is the stable identifier for a recovered failure. Prefer it
over matching the human-readable `message`, which may change.

## Analysis status and timing on platform events

These fields belong to `EMAIL_VERDICT` and `EMAIL_ANALYSIS_COMPLETE`, rather
than the MDM rule root. A `dr-mail` scoring rule cannot wait for completion;
use a platform `dr-general` rule on the emitted completion event.

| Path | Available on | Meaning |
|---|---|---|
| `event/completion_id` | `EMAIL_ANALYSIS_COMPLETE` | Stable completion identity, equal to `msg_uuid`; use it to suppress retried delivery |
| `event/analysis/pending` | Seq-0 `EMAIL_VERDICT` | Array of `detonation` and/or `attachment_scan`; empty when none outstanding |
| `event/analysis/complete` | Seq-0 `EMAIL_VERDICT` | Whether there was no outstanding work in that snapshot |
| `event/results/<kind>` | `EMAIL_ANALYSIS_COMPLETE` | `completed`, `changed_verdict`, `skipped`, `shed`, `failed`, or `timed_out` |
| `event/completed_at` | `EMAIL_ANALYSIS_COMPLETE` | When the initial analysis window was durably closed |
| `event/revision/verdict`, `event/revision/score`, `event/revision/seq` | Both | Initial decision or final completion snapshot |
| `event/after_complete` | Later `EMAIL_VERDICT` | True when a revision was decided after the completion boundary |
| `event/timing/received`, `ingested`, `decided` | Both | Required absolute processing instants |
| `event/timing/sent`, `notified` | Both, when known | Sender Date header and notification arrival; sent is untrusted |
| `event/timing/completed` | Completion | Absolute completion instant |
| `event/timing/provider_lag_ms` | Both, when notified known | Received → notified, integer ms |
| `event/timing/queue_ms` | Both, when notified known | Notified → ingested, integer ms |
| `event/timing/processing_ms` | Both | Ingested → initial decided, integer ms |
| `event/timing/end_to_end_ms` | Both | Received → initial decided, integer ms |
| `event/timing/analysis_ms` | Completion | Initial decided → completed, integer ms |
| `event/timing/clock_skew` | When true | At least one negative interval was clamped to zero |

Completion delivery is at least once; key response suppression on
`event/completion_id`, as shown in the [triage example](automation.md#triage-after-initial-analysis).
Completion covers emitted live messages, including emitting re-drives. Initial
historical backfill emits no `EMAIL_*` events and no completion event.

Missing optional intervals are absent, never fabricated zero. A completion with
`failed`, `shed`, or `timed_out` results does not classify the message as benign.
See [completion triage and delay rules](automation.md#triage-after-initial-analysis).

## Provider delivery and release events

Provider visibility uses ordinary D&R events: match `routing/event_type` on
`EMAIL_PROVIDER_QUARANTINE` or `EMAIL_RELEASE_REQUEST`. For delivery observations,
`event/provider_status` is `quarantined`, `filteredAsSpam` or `failed`; a failure
is not quarantine. Request events contain `event/audit_id`, `event/requested_at`
and, when supplied, `event/network_message_id` and `event/recipient_address`.
Deduplicate retried work using `event/event_id`. These events have no engine
verdict and do not run `dr-mail` message analysis. See
[Provider Quarantine](provider-quarantine.md) for coverage and correlation limits.
