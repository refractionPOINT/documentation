# Reference: Error Codes

The follow error codes are found within various Report (`*_REP`) events found within the [EDR Events](edr-events.md), often in response to an [endpoint agent command](endpoint-commands.md).

| Error Code | Value |
| --- | --- |
| ERROR\_SUCCESS | 0, 200 |
| ERROR\_INVALID\_FUNCTION | 1 |
| ERROR\_FILE\_NOT\_FOUND | 2 |
| ERROR\_PATH\_NOT\_FOUND | 3 |
| ERROR\_ACCESS\_DENIED | 5 |
| ERROR\_INVALID\_HANDLE | 6 |
| ERROR\_NOT\_ENOUGH\_MEMORY | 8 |
| ERROR\_NOT\_INITIALIZED | 9 |
| ERROR\_ALREADY\_INITIALIZED | 10 |
| ERROR\_INVALID\_DATA | 13 |
| ERROR\_INVALID\_DRIVE | 15 |
| ERROR\_CURRENT\_DIRECTORY | 16 |
| ERROR\_WRITE\_PROTECT | 19 |
| ERROR\_CRC | 23 |
| ERROR\_SEEK | 25 |
| ERROR\_WRITE\_FAULT | 29 |
| ERROR\_READ\_FAULT | 30 |
| ERROR\_GEN\_FAILURE | 31 |
| ERROR\_SHARING\_VIOLATION | 32 |
| ERROR\_LOCK\_VIOLATION | 33 |
| ERROR\_HANDLE\_EOF | 38 |
| ERROR\_HANDLE\_DISK\_FULL | 39 |
| ERROR\_NOT\_SUPPORTED | 50 |
| ERROR\_BAD\_NETPATH | 53 |
| ERROR\_NETWORK\_BUSY | 54 |
| ERROR\_NETWORK\_ACCESS\_DENIED | 65 |
| ERROR\_BAD\_NET\_NAME | 67 |
| ERROR\_FILE\_EXISTS | 80 |
| ERROR\_INVALID\_PASSWORD | 86 |
| ERROR\_INVALID\_PARAMETER | 87 |
| ERROR\_BROKEN\_PIPE | 109 |
| ERROR\_OPEN\_FAILED | 110 |
| ERROR\_BUFFER\_OVERFLOW | 111 |
| ERROR\_DISK\_FULL | 112 |
| ERROR\_CALL\_NOT\_IMPLEMENTED | 120 |
| ERROR\_INVALID\_NAME | 123 |
| ERROR\_NEGATIVE\_SEEK | 131 |
| ERROR\_DIR\_NOT\_EMPTY | 145 |
| ERROR\_BUSY | 170 |
| ERROR\_BAD\_EXE\_FORMAT | 193 |
| ERROR\_FILENAME\_EXCED\_RANGE | 206 |
| ERROR\_FILE\_TOO\_LARGE | 223 |
| ERROR\_DIRECTORY | 267 |
| ERROR\_DISABLED | 270 |
| ERROR\_IPC\_FAILURE | 276 |
| ERROR\_INVALID\_ADDRESS | 487 |
| ERROR\_NOT\_FOUND | 1168 |
| ERROR\_CONNECTION\_ABORTED | 1236 |
| ERROR\_TIMEOUT | 1460 |
| ERROR\_EMPTY | 4306 |

`ERROR_GEN_FAILURE` (31) is the default: a command returns it when it failed and no more specific code applies. `ERROR_NOT_INITIALIZED` (9) means the feature the command needs is not running on the sensor, and `ERROR_CALL_NOT_IMPLEMENTED` (120) that the operation does not exist on the sensor's platform. `ERROR_IPC_FAILURE` (276) means the sensor's kernel component did not carry out the request; a failed USB DLP command returns it. `ERROR_EMPTY` (4306) means there was nothing to return or nothing to act on.

## Payload Specific

When dealing with Payloads or Artifact collection, you may receive HTTP specific error codes:
<https://developer.mozilla.org/en-US/docs/Web/HTTP/Status>

## Yara Specific

When doing Yara scanning operations, you may receive Yara specific error codes.

These are documented here:
<https://github.com/VirusTotal/yara/blob/master/libyara/include/yara/error.h>
