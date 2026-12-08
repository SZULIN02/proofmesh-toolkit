"""Issue a ProofMesh device token for an already-enrolled member, bypassing
# REQUIRES the platform client package proofmesh (from the official
# goldbach client .pyz).  This one script is the only one in the toolkit that
# needs it; everything else is pure standard library.  If you cannot install
# the client, use the platform's own install flow to refresh your token.

the Codex/Claude CLI requirement of `install -> prover`.

The Host's `device/activate` endpoint only checks that the member holds the
requested role; it does not require any local coding CLI. This script performs:

    device_login  ->  /auth/github/device/activate  ->  pm_device_ token

and writes the token to ``~/.proofmesh/stardust_token.txt``.
"""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _CfgPath
_sys.path.insert(0, str(_CfgPath(__file__).resolve().parent.parent))
import config as cfg  # noqa: E402

import os
import sys
from pathlib import Path

SRC = os.environ.get("PROOFMESH_CLIENT_SRC", "")
if SRC and os.path.isdir(SRC):
    sys.path.insert(0, SRC)

from proofmesh.client_setup import device_login  # noqa: E402
from proofmesh.device_auth import enrollment_token  # noqa: E402

HOST = os.environ.get("PM_HOST", "https://proofmesh.goldbach.tech")
DEVICE_NAME = os.environ.get("PM_DEVICE", "stardust-dsh")
ROLE = os.environ.get("PM_ROLE", "prover")
OUT = cfg.DEVICE_TOKEN_FILE


def main() -> int:
    print(f"[1/4] host={HOST} device={DEVICE_NAME} role={ROLE}")
    setup = device_login(HOST)

    print("[2/4] activating device ...", flush=True)
    try:
        issued = setup.request("/auth/github/device/activate",
                               {"name": DEVICE_NAME, "role": ROLE})
    except Exception as exc:  # noqa: BLE001
        print(f"[error] activate failed: {exc}")
        body = getattr(exc, "read", lambda: b"")()
        if body:
            print(f"[error] server: {body.decode('utf-8','replace')[:400]}")
        return 1

    token = issued.get("token")
    if not token:
        print(f"[error] no token in response: {issued}")
        return 1

    expect = enrollment_token(setup.token, ROLE, DEVICE_NAME)
    print(f"[3/4] token issued  : {token[:14]}...  len={len(token)}")
    print(f"[3/4] hmac agreement: {'OK' if token == expect else 'MISMATCH'}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(token, encoding="utf-8")
    print(f"[4/4] written to {OUT}")
    print(f"      role={issued.get('role')} name={issued.get('name')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
