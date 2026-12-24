#!/usr/bin/env python3
"""Intelion Cloud API v2 server lifecycle helper.

Uses documented base URL https://intelion.cloud/api/v2/ and header:
    Authorization: Token <INTELION_API_KEY>

NOTE: The public OpenAPI schema exposes /api/v2/cloud-servers/{server_id}/actions/
(POST) without publishing its requestBody enum. Default payload is
{"action": "start"} / {"action": "stop"}; override via INTELION_START_BODY or
INTELION_STOP_BODY env vars if your account expects a different key/value.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE_URL = os.environ.get("INTELION_API_BASE", "https://intelion.cloud/api/v2").rstrip("/")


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
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Intelion API {method} {url} -> HTTP {e.code}: {err}") from e


def get_status(token: str, server_id: str) -> tuple[str, str, dict]:
    data = api_request("GET", f"cloud-servers/{server_id}/status/", token)
    state = str(data.get("server_state") or data.get("status") or "").upper()
    ip = str(data.get("ip_to_connect") or data.get("domain_to_connect") or "")
    return state, ip, data


def wait_for(token: str, server_id: str, wanted: set[str], timeout: int, poll: int) -> tuple[str, str]:
    deadline = time.time() + timeout
    last_state = ""
    while time.time() < deadline:
        state, ip, _ = get_status(token, server_id)
        if state != last_state:
            print(f"[intelion] server {server_id} state={state!r} ip={ip!r}", flush=True)
            last_state = state
        if state in wanted:
            return state, ip
        time.sleep(poll)
    raise TimeoutError(f"Server {server_id} did not reach {sorted(wanted)} within {timeout}s (last={last_state!r})")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["status", "start", "stop", "wait-running", "wait-stopped"])
    p.add_argument("--server-id", default=os.environ.get("INTELION_SERVER_ID", ""))
    p.add_argument("--timeout", type=int, default=600)
    p.add_argument("--poll", type=int, default=10)
    args = p.parse_args()

    token = os.environ.get("INTELION_API_KEY", "").strip()
    if not token:
        print("INTELION_API_KEY is not set", file=sys.stderr)
        return 2
    if not args.server_id:
        print("INTELION_SERVER_ID is not set", file=sys.stderr)
        return 2

    if args.command == "status":
        state, ip, data = get_status(token, args.server_id)
        print(json.dumps({"server_id": args.server_id, "state": state, "ip": ip, "login": data.get("login", "")}))
        return 0

    if args.command == "start":
        body = json.loads(os.environ.get("INTELION_START_BODY", '{"action":"start"}'))
        res = api_request("POST", f"cloud-servers/{args.server_id}/actions/", token, body)
        print(f"[intelion] start requested: {res}", flush=True)
        return 0

    if args.command == "stop":
        body = json.loads(os.environ.get("INTELION_STOP_BODY", '{"action":"stop"}'))
        res = api_request("POST", f"cloud-servers/{args.server_id}/actions/", token, body)
        print(f"[intelion] stop requested: {res}", flush=True)
        return 0

    if args.command == "wait-running":
        state, ip = wait_for(token, args.server_id, {"RUNNING", "ACTIVE", "ON", "STARTED"}, args.timeout, args.poll)
        gh_out = os.environ.get("GITHUB_OUTPUT")
        if gh_out:
            with open(gh_out, "a", encoding="utf-8") as f:
                f.write(f"state={state}\n")
                f.write(f"host={ip}\n")
        return 0

    if args.command == "wait-stopped":
        wait_for(token, args.server_id, {"STOPPED", "SHUTOFF", "OFF", "SUSPENDED", "POWERED_OFF"}, args.timeout, args.poll)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
