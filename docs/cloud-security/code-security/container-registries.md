# Scan private container images

Code Security scans digest-pinned images found in your cloud inventory. For now, the only **private** images it can scan are the ones stored in Google registries: Artifact Registry (`*-docker.pkg.dev`) and `gcr.io`. Public images need no registry login.

| Where the private image is stored | Can it be scanned? |
|---|---|
| Google Artifact Registry / GCR | Yes. Grant `roles/artifactregistry.reader` on the image's project to the connected service account. Legacy Container Registry may also need `roles/storage.objectViewer` on its image bucket. See [Google Cloud provider](../provider-setup/gcp.md#container-image-scanning-by-code-security). |
| Amazon ECR, Azure Container Registry, OCI Container Registry | Not yet |
| Docker Hub, Quay.io, GitHub Container Registry (`ghcr.io`) | Not yet |
| Any other registry | Not yet |

!!! note
    Adding a registry login or a pull permission for a registry marked "Not yet" does not make its private images scannable.

Registry credentials are used by the short-lived image fetch job. The scan container receives the downloaded image, without a registry credential.

## When an image cannot be scanned

An image that LimaCharlie cannot download stays **unscanned**, and findings for that image are incomplete. The pass is **partial**, not a clean result. Other images continue scanning.

- `image_registry_permission` means the registry refused the pull. For a Google registry, grant the role above.
- `image_registry_credential` means the image is private and is not in a Google registry, so it cannot be scanned yet.

After fixing access, use **Sync now** on the source connection to retry immediately, or wait for the next scheduled attempt.

See [Troubleshooting](troubleshooting.md#scanning) for other image failures.
