#!/usr/bin/env python3
"""Intelion Cloud API v2 server lifecycle helper.

Matches the official `intelion-cloud` SDK (v0.7.1):
- Base URL: https://intelion.cloud/api/v2/
- Auth:     Authorization: Token <INTELION_API_KEY>
- Server:   GET  cloud-servers/{id}/
- CanStart: GET  cloud-servers/{id}/status/
- Actions:  POST cloud-servers/{id}/actions/
    start  -> {"status": 2}        (ServerStatus.ACTIVE)
    stop   -> {"status": -1}       (ServerStatus.PAUSED)
    reboot -> {"status": "REBOOT"}
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE_URL = os.environ.get("INTELION_API_BASE", "https://intelion.cloud/api/v2").rstrip("/")

STATUS_NAMES = {
    -4: "ERROR",
    -3: "DELETED",
    -2: "REQUESTED",
    -1: "PAUSED",
    0: "PAUSING",
    1: "START",
    2: "ACTIVE",
    3: "PREPARING",
}

STATE_NAMES = {
    0: "IDLE",
    100: "STARTING",
    200: "SHELVING",
    500: "QUEUED",
    600: "AWAITING_PASSWORD",
    700: "MAINTENANCE",
    800: "CLEANUP_IN_PROGRESS",
    900: "REINSTALLING",
    950: "COLD_MOVING",
    1000: "COLD_STORAGE",
    1100: "COLD_GRACE",
}


def api_request(method: str, path: str, token: str, body: dict | None = None) -> dict:
    url = f"{BASE_URL}/{path.lstrip('/')}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": f"Token {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            if resp.status == 204:
                return {}
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Intelion API {method} {url} -> HTTP {e.code}: {err}") from e


def get_server(token: str, server_id: str) -> dict:
    return api_request("GET", f"cloud-servers/{server_id}/", token)


def needs_refetch(data: object) -> bool:
    return not isinstance(data, dict) or "id" not in data or "server_state" not in data


def fmt_server(data: dict) -> str:
    st = data.get("status")
    ss = data.get("server_state")
    ip = data.get("ip_to_connect") or data.get("domain_to_connect") or ""
    return (
        f"status={st}({STATUS_NAMES.get(st, '?')}) "
        f"server_state={ss}({STATE_NAMES.get(ss, '?')}) "
        f"ip={ip!r}"
    )


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "command",
        choices=["status", "can-start", "start", "stop", "reboot", "wait-running", "wait-stopped"],
    )
    p.add_argument("--server-id", default=os.environ.get("INTELION_SERVER_ID", ""))
    p.add_argument("--timeout", type=int, default=900)
    p.add_argument("--poll", type=int, default=10)
    p.add_argument("--run-on-affordable-time", action="store_true")
    args = p.parse_args()

    token = os.environ.get("INTELION_API_KEY", "").strip()
    if not token:
        print("INTELION_API_KEY is not set", file=sys.stderr)
        return 2
    if not args.server_id:
        print("INTELION_SERVER_ID is not set", file=sys.stderr)
        return 2

    if args.command == "status":
        data = get_server(token, args.server_id)
        print(json.dumps({
            "id": data.get("id"),
            "name": data.get("name"),
            "status": data.get("status"),
            "status_name": STATUS_NAMES.get(data.get("status"), "?"),
            "server_state": data.get("server_state"),
            "state_name": STATE_NAMES.get(data.get("server_state"), "?"),
            "ip": data.get("ip_to_connect") or data.get("domain_to_connect") or "",
            "login": data.get("login", ""),
        }))
        return 0

    if args.command == "can-start":
        data = api_request("GET", f"cloud-servers/{args.server_id}/status/", token)
        print(json.dumps(data, ensure_ascii=False))
        return 0 if data.get("can_start") else 1

    if args.command == "start":
        payload: dict = {"status": 2}
        if args.run_on_affordable_time:
            payload["run_on_affordable_time"] = True
        data = api_request("POST", f"cloud-servers/{args.server_id}/actions/", token, payload)
        if needs_refetch(data):
            data = get_server(token, args.server_id)
        print(f"[intelion] start -> {fmt_server(data)}", flush=True)
        if data.get("server_state") == 500:
            print("[intelion] server is QUEUED (500): no free capacity right now", file=sys.stderr)
            return 3
        return 0

    if args.command == "stop":
        data = api_request("POST", f"cloud-servers/{args.server_id}/actions/", token, {"status": -1})
        if needs_refetch(data):
            data = get_server(token, args.server_id)
        print(f"[intelion] stop -> {fmt_server(data)}", flush=True)
        return 0

    if args.command == "reboot":
        data = api_request("POST", f"cloud-servers/{args.server_id}/actions/", token, {"status": "REBOOT"})
        if needs_refetch(data):
            data = get_server(token, args.server_id)
        print(f"[intelion] reboot -> {fmt_server(data)}", flush=True)
        return 0

    if args.command == "wait-running":
        deadline = time.time() + args.timeout
        last = ""
        while time.time() < deadline:
            data = get_server(token, args.server_id)
            line = fmt_server(data)
            if line != last:
                print(f"[intelion] {line}", flush=True)
                last = line
            st = data.get("status")
            ss = data.get("server_state")
            ip = data.get("ip_to_connect") or data.get("domain_to_connect") or ""
            if st == 2 and ss in (0, None) and ip:
                gh_out = os.environ.get("GITHUB_OUTPUT")
                if gh_out:
                    with open(gh_out, "a", encoding="utf-8") as f:
                        f.write(f"host={ip}\n")
                        f.write(f"login={data.get('login', 'root')}\n")
                return 0
            if st == -4:
                raise RuntimeError(f"Server entered ERROR (-4): {line}")
            if ss == 500:
                raise RuntimeError(f"Server is QUEUED (500): no free capacity")
            time.sleep(args.poll)
        raise TimeoutError(f"Timed out waiting for ACTIVE/IDLE ({args.timeout}s): {last}")

    if args.command == "wait-stopped":
        deadline = time.time() + args.timeout
        last = ""
        while time.time() < deadline:
            data = get_server(token, args.server_id)
            line = fmt_server(data)
            if line != last:
                print(f"[intelion] {line}", flush=True)
                last = line
            st = data.get("status")
            ss = data.get("server_state")
            if st == -1 and ss in (0, 1000, 1100, None):
                return 0
            time.sleep(args.poll)
        raise TimeoutError(f"Timed out waiting for PAUSED (-1) ({args.timeout}s): {last}")

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
