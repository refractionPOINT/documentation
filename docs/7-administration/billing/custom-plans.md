# Using Custom Billing Plans

> Applicability
>
> This page only applies to Organizations with a contracted custom billing plan.

If your organization has a custom pricing plan, follow these steps to ensure it's correctly applied when creating your organization. You will need to know the exact plan ID that's been allocated for your organization. If you're unsure about your plan details or need assistance, please reach out.

How to apply your custom billing plan to newly created organizations:

- Web UI: When creating your organization, select your assigned plan from the drop-down menu.
- API Users: If using the API, specify your plan using the appropriate `loc` parameter. The standard region codes are listed in [Regions](../org-lifecycle.md#regions).
- REST API: Use the `loc` parameter (general location). If you need to specify a custom plan, provide the exact plan ID. [API Documentation](https://api.limacharlie.io/static/swagger/#/Organizations/requestCreateOrg)
- Python SDK: Use the `location` parameter for the same purpose. [Python SDK Reference](https://github.com/refractionPOINT/python-limacharlie/blob/master/limacharlie/sdk/organization.py)

Note: If you give a region code or pick the standard plan, LimaCharlie applies the custom plan that your email domain has in that region, as long as there is only one, or exactly one is set as the default. Otherwise, the organization gets standard pricing and no discount. Specify the exact plan ID to be sure.
