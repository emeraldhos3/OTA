# emeraldhos3 OTA

OTA metadata repository and manual Intelion Cloud build workflow for **Xiaomi emerald** (Evolution X `cnb-q2`, HyperOS 4 `OS4.0.1.0.XFOMIXM`, GKI `6.12.92`).

- Updater JSON: `builds/emerald.json`
- Changelog: `changelogs/emerald.txt`
- Workflow: `.github/workflows/build-ota.yml` (`workflow_dispatch`)

## Required GitHub Secrets

| Secret | Description |
|---|---|
| `INTELION_API_KEY` | Intelion Cloud API v2 token (`Authorization: Token <key>`) |
| `INTELION_SERVER_ID` | Numeric server ID in Intelion Cloud |
| `SSH_PRIVATE_KEY` | Private SSH key for server login |
| `PIXELDRAIN_API_KEY` *(optional)* | Pixeldrain API key for uploading full ~3.2 GB zips (`https://pixeldrain.com/api/file/<id>?download`) |

## Optional GitHub Variables

| Variable | Default |
|---|---|
| `INTELION_API_BASE` | `https://intelion.cloud/api/v2` |
| `INTELION_SSH_USER` | `root` |
| `INTELION_SSH_PORT` | `22` |
| `INTELION_SSH_HOST` | *(from Intelion API `ip_to_connect`)* |
| `INTELION_BUILD_USER` | `builder` |
| `INTELION_WORKDIR` | `/home/builder/evox` |

## Intelion Cloud API v2 (verified from `intelion-cloud` SDK v0.7.1)

- `GET  /api/v2/cloud-servers/{id}/` — server info (`status`, `server_state`, `ip_to_connect`, `login`)
- `GET  /api/v2/cloud-servers/{id}/status/` — pre-start balance/availability check (`can_start`, `affordable_runtime_seconds`, `message`)
- `POST /api/v2/cloud-servers/{id}/actions/`:
  - Start:  `{"status": 2}` (`ServerStatus.ACTIVE`)
  - Stop:   `{"status": -1}` (`ServerStatus.PAUSED`)
  - Reboot: `{"status": "REBOOT"}`

The stop step runs with **`if: always()`**, so the server is stopped even when a build fails or is cancelled.
