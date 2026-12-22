# Sleeper Deployment

LimaCharlie's usage-based billing enables incident responders to offer pre-deployments to their customers at almost zero cost. That is, they can deploy across an Organization's entire fleet and lay dormant in 'sleeper mode' at a cost of just [[price:sleeper]] per [[unit:sleeper]]. With agents deployed ahead of an incident, responders can offer competitive SLAs.

> Have more questions?
>
> For more details on sleeper mode deployments, feel free to contact us at [answers@limacharlie.io](mailto:answers@limacharlie.io) or book a quick call with the engineering team to discuss your use case.

Sleeper billing uses the following metrics. These are the standard list prices; the [Pricing API](../../7-administration/billing/pricing-api.md) returns the prices that apply to you.

| Connected Time | Events Processed | Events Retained |
| --- | --- | --- |
| [[price:sleeper]] per [[unit:sleeper]] | [[price:usage_events_processed]] per [[unit:usage_events_processed]] | [[price:usage_events_retained]] per [[unit:usage_events_retained]] |

Using sleeper deployments is done via Sensor tagging. Applying the `lc:sleeper` Tag to a Sensor will stop LimaCharlie telemetry collection activity on the host. Within 10 minutes of the tag being applied, the sensor will enter sleeper mode and will be billed only for its "Connected Time" as outlined above. If the tag is removed, normal operations resume within 10 minutes.

Using sleeper mode requires the organization in question to have billing enabled (a quota of at least 3 to be outside of the free tier).

This means a sample scenario around pre-deploying in an enterprise could look something like this:

1. Create a new Organization in LimaCharlie.
2. Set the Quota to 3 to enable billing.
3. Create a new Installation Key, and set the `lc:sleeper` tag on the key.
4. Enroll any number of EDR sensors. Charges will apply as specified above. For example, if you deploy 100 Sensors in sleeper mode, you pay the connected-time price (100 × [[price:sleeper]]) per 30 days.
5. Whenever you need to "wake up" and use some of the EDRs, set the Quota to the number of Sensors you need (e.g. if you want to wake up 5 sensors, set the quota to at least 5), remove the `lc:sleeper` tag from the specific Sensors, and within 10 minutes they will be online, billed according to the quota.
6. When you're done, just re-add the `lc:sleeper` tag and lower the Quota back down.

Switching to sleeper mode does not change the binary on disk, however, the code running in memory does change. Whether putting an org into sleeper mode or changing versions, the binary on disk remains as-is.

The changes to sleeper mode go into effect without the need for a reboot. In sleeper mode, activities such as read other process' memory (e.g. [YARA](../../5-integrations/extensions/third-party/yara.md)) will stop.

To stop every sensor of one or many organizations in an emergency, see [Emergency Stop](emergency-stop.md).
