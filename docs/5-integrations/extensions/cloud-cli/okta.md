# Okta

With this component of the Cloud CLI Extension, you can manage the users of your Okta instance(s) directly from LimaCharlie.

The `okta` tool supports the user commands listed under [Available Commands](#available-commands). It is not the full Okta CLI, and any other command is refused. For groups, MFA factors, sessions and the System Log, use the [Okta extension](../third-party/okta.md).

## Example

The following example returns a list of Okta users.

```yaml
- action: extension request
  extension action: run
  extension name: ext-cloud-cli
  extension request:
    tool: '{{ "okta" }}'
    command_line: '{{ "user list" }}'
    credentials: '{{ "hive://secret/secret-name" }}'
```

## Credentials

To make use of the `okta` tool, you will need:

- An API key. See Okta's [Create an API token guide](https://developer.okta.com/docs/guides/create-an-api-token/main/).
- Create a secret in the secrets manager in the following format:

```text
okta_domain/api_key
```

## Available Commands

> All "USERID" fields require the Okta User ID, not the user's name

### Get User Details

Fetches a user from your Okta organization.

#### Command

```bash
user get USERID
```

#### Example Input

```bash
user get 00untroxqpl08VcNC5d7
```

#### Example Output

```json
{
  "_links": {
    "deactivate": {
      "href": "https://dev-8675309.okta.com/api/v1/users/00up0nl0lftw7331WSz/lifecycle/deactivate",
      "method": "POST"
    },
    "schema": {
      "href": "https://dev-8675309.okta.com/api/v1/meta/schemas/user/otyn3jlrawrlmageyL2d7"
    },
    "self": {
      "href": "https://dev-8675309.okta.com/api/v1/users/00up0nl0lftw7331WSz"
    },
    "type": {
      "href": "https://dev-8675309.okta.com/api/v1/meta/types/user/otyn3jlrawrlmageyL2d7"
    },
    "unsuspend": {
      "href": "https://dev-8675309.okta.com/api/v1/users/00up0nl0lftw7331WSz/lifecycle/unsuspend",
      "method": "POST"
    }
  },
  "activated": "2025-03-13T17:37:33Z",
  "created": "2025-03-13T17:37:33Z",
  "credentials": {
    "password": {},
    "provider": {
      "name": "OKTA",
      "type": "OKTA"
    }
  },
  "id": "00up0nl0lftw7331WSz",
  "lastUpdated": "2025-03-14T13:37:10Z",
  "passwordChanged": "2025-03-13T17:37:33Z",
  "profile": {
    "email": "fake.user@limacharlie.com",
    "firstName": "Fake",
    "lastName": "User",
    "login": "fake.user@limacharlie.com",
    "mobilePhone": null,
    "secondEmail": null
  },
  "status": "ACTIVE",
  "statusChanged": "2025-03-14T13:37:10Z",
  "type": {
    "id": "otyn3jlrwwlmageyL2d7"
  }
}
```

### Get List of Users

Lists users that do not have a status of "DEPROVISIONED" (by default). Only the first page of results is returned (200 users for most orgs), so use a filter to narrow the list in a larger org.

> This command takes an optional filter expression. For more information on Okta's query filters, visit <https://developer.okta.com/docs/reference/api/users/>

#### Command

```bash
user list OPTIONAL_FILTER
```

#### Example Input

```bash
user list
```

#### Example Output

```json
[
  {
    "_links": {
      "self": {
        "href": "https://dev-8675309.okta.com/api/v1/users/00un2JpnNwheWSzOe5d7"
      }
    },
    "created": "2025-01-31T12:26:30Z",
    "credentials": {
      "password": {},
      "provider": {
        "name": "OKTA",
        "type": "OKTA"
      }
    },
    "id": "00up0nl0lftw7331WSz",
    "lastLogin": "2025-03-14T13:36:13Z",
    "lastUpdated": "2025-02-10T15:33:00Z",
    "passwordChanged": "2025-02-10T15:33:00Z",
    "profile": {
      "email": "fake.user@limacharlie.com",
      "firstName": "Fake",
      "lastName": "User",
      "login": "fake.user@limacharlie.com",
      "mobilePhone": null,
      "secondEmail": null
    },
    "status": "ACTIVE",
    "statusChanged": "2025-02-10T15:33:00Z",
    "type": {
      "id": "otyn2jpriwmLdgaiL5d7"
    }
  }
]
```

### Deactivate User

Deactivates a user.

> **Warning:** running this command on a user who is already deactivated ("DEPROVISIONED" status) permanently deletes that user. If a rule can fire more than once for the same user, use `user suspend` instead, or add a suppression to the response action.

#### Command

```bash
user deactivate USERID
```

#### Example Input

```bash
user deactivate 00up0nl0lftw7331WSz
```

#### Example Output

```json
{}
```

### Activate User

Activates a user.

> This operation can only be performed on users with a "STAGED" status.

#### Command

```bash
user activate USERID
```

#### Example Input

```bash
user activate 00up0nl0lftw7331WSz
```

#### Example Output

Okta emails the activation link to the user. The output is the object Okta returns. It holds the activation token and URL when Okta provides them, and is empty otherwise.

```json
{}
```

### Expire User Password

This operation transitions the user to the status of "PASSWORD\_EXPIRED" so that the user is required to change their password at their next login.

#### Command

```bash
user expire-password USERID
```

#### Example Input

```bash
user expire-password 00up0nl0lftw7331WSz
```

#### Example Output

The user object, in the same format as [Get User Details](#get-user-details).

### Suspend User

Suspends a user. The user will have a status of "SUSPENDED" when the process is complete.

> This operation can only be performed on users with an "ACTIVE" status.

#### Command

```bash
user suspend USERID
```

#### Example Input

```bash
user suspend 00up0nl0lftw7331WSz
```

#### Example Output

```json
{}
```

### Unsuspend User

Unsuspends a user and returns them to the "ACTIVE" state. This operation can only be performed on users that have a "SUSPENDED" status.

> This operation can only be performed on users that have a "SUSPENDED" status.

#### Command

```bash
user unsuspend USERID
```

#### Example Input

```bash
user unsuspend 00up0nl0lftw7331WSz
```

#### Example Output

```json
{}
```

### Unlock User

Unlocks a user with a "LOCKED\_OUT" status and returns them to "ACTIVE" status. Users will be able to login with their current password.

#### Command

```bash
user unlock USERID
```

#### Example Input

```bash
user unlock 00up0nl0lftw7331WSz
```

#### Example Output

```json
{}
```
