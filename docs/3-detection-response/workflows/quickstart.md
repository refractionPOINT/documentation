---
description: Create, test, approve and run a first workflow from the console or the CLI, then start it from a D&R rule.
---

# Quickstart

!!! warning "Experimental"
    Workflows is available to selected organizations during the experimental rollout. If the steps below report that Workflows is not enabled, it is not available for your organization. See [Workflows](index.md).

You need a user or API key with `workflow.get`, `workflow.set`, `workflow_policy.get`, `workflow_policy.set`, `workflow.exec` and `workflow.run.get`. To list workflows and policies in the console, also grant `workflow.get.mtd` and `workflow_policy.get.mtd`. No role grants them by default.

The D&R example also needs `dr.set` to save a general rule, `apikey.ctrl` to create a key and `secret.set` to store it. The policy reviewer needs `secret.get` or `secret.get.inventory-key` and access to the secret's scope. An administrator can prepare the key and secret separately.

## Start a run by hand

This workflow only transforms its input, so it needs no identity, host or secret. Save it as `hello.json`:

```json
{"schema":1,"inputs":{"name":"string"},"steps":[{"id":"greet","use":"transform","with":{"message":{"$expr":"'Hello ' + input.name"}}}]}
```

### Console

1. In the beta console, select **Workflows** at the top of the organization sidebar. If you customized your menu, check the hidden items too.
2. Select **New workflow** and enter the name `hello`.
3. On the **Definition** tab, set **Edit as** to **Source** and paste the JSON above.
4. Select **Validate**. It shows the step count and the digest.
5. On the **Test** tab, enter `world` in the `name` field and select **Run test**. The result is **The test completed**, and the `greet` step's output shows the message. Nothing runs for real.
6. Select **Save draft**.
7. On the **Policy** tab, select **Review and approve saved version** and check **People can start runs**. Select **Review changes** and read the version and permissions being approved. Check **I reviewed this version and the permissions above.**, then select **Approve and save**. **Approved version** now shows **Saved version**. This workflow needs no API key or external access. See [Review a workflow's policy](governance.md#review-a-workflows-policy-in-the-console).
8. Select **Start run**, enter `world` as the `name` input, keep the generated key and select **Start run**. Select **Open the run** and follow the [recorded path](operations.md#follow-the-executed-path) to `greet`. The history shows the outcome of the step. To see the greeting, check your test result.

To change the output without editing JSON, return to **Definition** and select the `greet` step in the graph. Its `message` field calculates a value from the input. A text field would return the same text every time. To copy a value, pick it from [**Available data**](language.md#use-data-from-an-earlier-step-in-the-editor) or select **Reference**. To calculate one, use an expression. **Advanced JSON** shows the underlying configuration.

Use **Test** to simulate your draft. **Run test** uses mocks for external actions. Where available, [**Test with live reads**](operations.md#test-a-draft-with-live-reads) asks for confirmation before fetching data with your own access. **Start run** uses the approved version and its inputs, even when your draft has different inputs. A real start counts toward your [monthly run limits](governance.md#monthly-run-limits).

### CLI

Use CLI 5.19.0 or later. Select the organization you intend to use before you save or start anything. The last command takes the run ID returned by `run start`.

```sh
limacharlie workflow validate --file hello.json
limacharlie workflow simulate --file hello.json --inputs-json '{"name": "world"}'
limacharlie workflow save hello --file hello.json
limacharlie workflow policy set hello --source-file hello.json --allow-manual
limacharlie workflow run start hello --idempotency-key hello-1 --inputs-json '{"name": "world"}'
limacharlie workflow run get RUN_ID
```

- `simulate` runs nothing: it returns each step's result using only the inputs and mocks you give.
- `policy set --source-file` pins the digest of that exact file. A later edit to the source does not run until a policy writer pins the new digest with `limacharlie workflow policy pin hello --source-file hello.json`.
- Use a new idempotency key for each new run. Repeat a start with the same key when you are not sure the first one went through.

## Explore a template

In **Workflows**, open **Templates** and search for **Close a false positive after review**. You can explore the read-only canvas without opening a real case.

1. Select the **Manual start** trigger to see the two inputs, `case_number` and `rationale`. The example values are synthetic.
2. Select each node on the canvas or switch to **Steps** for a list. The `review` step asks for approval. The `close` step uses the case number and adds a note based on the rationale.
3. Switch from **Sample run** to **Approval denied**. The expected path changes from `review` → `close` to just `review`. To test that path, expand **Samples** and choose **Try in simulator** for that sample. The simulator uses mocks and changes no cases.
4. Expand **What the policy must grant** to check permissions and any required connections or hosts. Select **Use template**, fill in any settings and choose **Open draft**.

Simulating a sample and opening a draft require `workflow.set`. The template grants no permissions and starts no runs. You can [edit the unsaved draft with the AI assistant](language.md#edit-a-draft-with-the-ai-assistant) before giving it a name. Review and test the draft before saving it.

## Start from a D&R rule

This workflow reads a sensor and posts its hostname to an inventory service you control. Save it as `inventory.json`, replacing `inventory.example.org` with your service's host:

```json
{
  "schema": 1,
  "inputs": {"sid": "string"},
  "steps": [
    {"id": "lookup", "use": "sensor.get", "with": {"sid": "$input.sid"}},
    {"id": "send", "use": "http.post", "url": "https://inventory.example.org/devices",
     "with": {"sid": "$input.sid", "hostname": "$lookup.info.hostname"}}
  ]
}
```

1. Create an API key with only the `sensor.get` permission and store it in the [secrets manager](../../7-administration/config-hive/secrets.md) as `inventory-key`.
2. Test it with a mocked sensor and service:

    ```sh
    limacharlie workflow simulate --file inventory.json \
        --inputs-json '{"sid": "00000000-0000-0000-0000-000000000001"}' \
        --mocks-json '{"lookup": {"info": {"hostname": "test-host"}}, "send": {}}'
    ```

3. Save it and approve it for the rule `inventory-on-enroll` in the `dr-general` hive:

    ```sh
    limacharlie workflow save inventory --file inventory.json
    limacharlie workflow policy set inventory --source-file inventory.json \
        --dr-rule general.inventory-on-enroll \
        --identity hive://secret/inventory-key \
        --http-host inventory.example.org
    ```

4. Create the D&R rule `inventory-on-enroll`. Its writer needs `workflow.exec`. For example, to run on each new sensor enrollment:

    ```yaml
    detect:
      target: deployment
      event: enrollment
      op: exists
      path: routing/sid
    respond:
      - action: start workflow
        workflow: inventory
        inputs:
          sid: "{{ .routing.sid }}"
    ```

5. Enroll a test sensor, then list the runs:

    ```sh
    limacharlie workflow run list
    ```

For a periodic run, use a [workflow schedule](triggers.md#schedules) or use a [schedule event](../../8-reference/schedule-events.md) as the trigger: `target: schedule` with, for example, `event: 24h_per_org`. See [Triggers](triggers.md#from-a-dr-rule) for typed inputs with `$path`.

## Next steps

- Add branches, collections and expressions: [Write a workflow](language.md).
- Call Cases, Slack, Jira or your own API: [Actions and connectors](actions.md).
- Start runs from another system: [Signed webhooks](triggers.md#signed-webhooks).
- Approve, cancel, replay and roll back: [Runs and operations](operations.md).
- Ask people or your AI agents, or read from your own network: [People, AI and private actions](requests.md).
- Gate releases on reviews and tests, and limit starts: [Governance and team libraries](governance.md).
