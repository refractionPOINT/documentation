# Twilio

## Overview

The [Twilio](https://www.twilio.com/) Extension allows you to send messages through Twilio. It requires your Twilio credentials, set as `sid_token` in the extension's configuration.

See Twilio's [SMS send-messages reference](https://www.twilio.com/docs/sms/send-messages) for more detail.

## Setup

To start leveraging the Twilio extension, first subscribe to the `ext-twilio` add-on that can be accessed from the LimaCharlie **Marketplace**.

![twilio](../../../assets/images/twilio.png)

After you have subscribed to the extension, set `sid_token` in the `ext-twilio` configuration. You can enter the value directly, or store it in the [Secrets Manager](../../../7-administration/config-hive/secrets.md) and reference it as `hive://secret/<secret-name>`.

Authentication in Twilio uses two components--a SID and a token. `sid_token` combines both components in a single value like `SID/TOKEN`.

### Detection & Response

Example Response portion of a  rule that sends a message out via Twilio as the response action:

```yaml
- action: extension request
  extension action: run
  extension name: ext-twilio
  extension request:
    body: '{{ .event }}'
    from: '{{ "+10123456789" }}'
    to: '{{ "+10123456789" }}'
```

*Note that the* `{{ .event }}` *in the example above is the actual text that would be sent to the number you specify.*
