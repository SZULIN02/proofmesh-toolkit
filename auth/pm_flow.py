"""Manual ProofMesh GitHub device flow, bypassing the client.pyz transport bug.

Steps:
  1. POST /auth/github/device/start         -> device_code, user_code
  2. (user authorizes at github.com/login/device)
  3. POST /auth/github/device/poll          -> setup_token
  4. POST /auth/github/account (token=...)  -> bind the existing device token
  5. persist the resulting member token

Phase is chosen by argv: "start" or "poll".
"""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _CfgPath
_sys.path.insert(0, str(_CfgPath(__file__).resolve().parent.parent))
import config as cfg  # noqa: E402

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HOST = cfg.HOST
STATE = cfg.WORK / "pm_flow.json"


def post(path: str, body: dict, bearer: str | None = None) -> dict:
    req = urllib.request.Request(
        HOST + path,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json",
                 **({"Authorization": "Bearer " + bearer} if bearer else {})},
        method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8", "replace")
    return json.loads(raw) if raw else {}


def get(path: str, bearer: str | None = None) -> dict:
    req = urllib.request.Request(
        HOST + path,
        headers={"Content-Type": "application/json",
                 **({"Authorization": "Bearer " + bearer} if bearer else {})})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8", "replace")
    return json.loads(raw) if raw else {}


def main() -> int:
    phase = sys.argv[1] if len(sys.argv) > 1 else "start"

    if phase == "start":
        r = post("/auth/github/device/start", {})
        STATE.write_text(json.dumps(r), encoding="utf-8")
        print("user_code :", r.get("user_code"))
        print("verify_at : https://github.com/login/device")
        print("interval  :", r.get("interval"), "expires_in:", r.get("expires_in"))
        return 0

    st = json.loads(STATE.read_text(encoding="utf-8"))
    interval = max(1, int(st.get("interval") or 5))
    until = time.monotonic() + int(st.get("expires_in") or 900)
    setup_token = None
    while time.monotonic() < until:
        time.sleep(interval)
        try:
            r = post("/auth/github/device/poll", {"device_code": st["device_code"]})
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            print("poll HTTP", exc.code, body[:160])
            if exc.code == 429:
                time.sleep(5)
                continue
            raise
        status = r.get("status")
        if status == "approved":
            setup_token = r.get("setup_token")
            print("approved, setup_token:", (setup_token or "")[:14] + "...")
            break
        if status == "slow_down":
            interval += 5
        elif status != "authorization_pending":
            print("poll status:", status)
            return 1
    if not setup_token:
        print("no setup_token (expired?)")
        return 1

    # account state
    acct = get("/auth/github/account", setup_token)
    print("login:", acct.get("login"), "member_id:", acct.get("member_id"), "pending:", acct.get("pending"))

    if not acct.get("member_id"):
        dev = Path(os.path.expanduser("~")).joinpath(".proofmesh", "stardust_token.txt").read_text(encoding="utf-8").strip()
        acct = post("/auth/github/account", {"token": dev}, setup_token)
        print("after bind -> login:", acct.get("login"), "member_id:", acct.get("member_id"), "pending:", acct.get("pending"))

    out = cfg.WORK / "pm_account.json"
    out.write_text(json.dumps(acct, ensure_ascii=False, indent=1), encoding="utf-8")
    if acct.get("token"):
        Path(os.path.expanduser("~")).joinpath(".proofmesh", "stardust_member_token.txt").write_text(acct["token"], encoding="utf-8")
        print("member token saved")
    print("account:", json.dumps(acct, ensure_ascii=False)[:500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
