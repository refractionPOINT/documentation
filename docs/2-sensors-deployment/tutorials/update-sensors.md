# Updating Sensors to the Newest Version

LimaCharlie releases a new version of the Sensor frequently - often every few weeks. However, we give you full control over what sensor version is running in your Organization. Sensors are not updated by default.

There are two methods for updating sensors in your organization to the latest version.

## Manual Update

Upgrading sensors is done transparently for you once you click the "Update to Latest" button, located at `Sensors > Deployed Versions`.

![Manual sensor update via the Update to Latest button](../../assets/images/image(316).png)

The new version should be in effect across the organization within about 20 minutes.

## Automated Update

You can also have sensors update on their own, by tagging applicable (or all) sensors in your fleet. Tagged sensors ignore the version assigned to the organization:

- `lc:stable`: the sensor follows the stable version. It changes rarely and can be older than the newest release, or than the version your organization runs now.
- `lc:latest`: the sensor follows every new release.

![Automated sensor update settings](../../assets/images/image(315).png)

When the version a tag points to changes, it is in effect on the tagged sensors within about 20 minutes.
