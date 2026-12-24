# emeraldhos3 OTA

OTA metadata repository and manual Intelion Cloud build workflow for **Xiaomi emerald** (Evolution X `cnb-q2`, HyperOS 4 `OS4.0.1.0.XFOMIXM`, GKI `6.12.92`).

- Updater JSON: `builds/emerald.json`
- Changelog: `changelogs/emerald.txt`
- Workflow: `.github/workflows/build-ota.yml` (`workflow_dispatch`)

## Required GitHub Secrets

| Secret | Description |
|---|---|
| `INTELION_API_KEY` | Intelion Cloud API v2 token (`Authorization: Token <key>`) |
| `INTELION_SERVER_ID` | Server ID in Intelion Cloud |
| `SSH_PRIVATE_KEY` | Private SSH key authorized on the build server |
| `UPLOAD_CMD` *(optional)* | Shell command to upload `artifacts/*` (e.g. `rclone` / `rsync` / `s3`) for full ~3.2 GB zips |

## Optional GitHub Variables

| Variable | Default |
|---|---|
| `INTELION_API_BASE` | `https://intelion.cloud/api/v2` |
| `INTELION_START_BODY` | `{"action":"start"}` |
| `INTELION_STOP_BODY` | `{"action":"stop"}` |
| `INTELION_SSH_USER` | `builder` |
| `INTELION_SSH_PORT` | `22` |
| `INTELION_SSH_HOST` | *(from Intelion API `ip_to_connect`)* |
| `INTELION_WORKDIR` | `/home/builder/evox` |

> **Note:** Intelion's public OpenAPI schema documents `POST /api/v2/cloud-servers/{server_id}/actions/` without publishing the `requestBody` enum. Verify `INTELION_START_BODY` / `INTELION_STOP_BODY` once with `scripts/intelion_control.py status|start|stop` before relying on unattended runs.

The stop step runs with `if: always()`, so the server is stopped even when a build fails or is cancelled.

## Why full OTA zip is ~3.2 GB (even with EROFS)

EROFS **is** already active and compressed (`payload.bin` uses `REPLACE_XZ`), shrinking `4.61 GiB` of raw images to `3.07 GiB` (`3.22 GB`):

- `product`: `1420 MiB` / `1962 MiB` (72.4%) — mostly `WITH_GMS=true` APKs/APEXes that are already compressed
- `system`: `613 MiB` / `837 MiB` (73.3%)
- `vendor`: `484 MiB` / `900 MiB` (53.8%)
- `system_ext`: `471 MiB` / `692 MiB` (68.1%)
- `md1img`, `vendor_boot`, `boot`, `*_dlkm`, firmware: `~87 MiB`

## Incremental OTAs

Incremental A/B OTAs (`ota_from_target_files -i prev-target_files.zip curr-target_files.zip`) typically shrink updates dramatically and fit within GitHub Releases' **2 GiB** per-file limit, but require:
1. Keeping the previous build's `target_files.zip` (not the OTA `.zip`).
2. Signing both builds with the exact same keys (`vendor/evolution-priv/keys/keys.mk`).
3. Devices must be on the exact matching `pre-build-incremental` version.
