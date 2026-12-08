"""Central configuration for proofmesh-toolkit.

Everything the scripts need to locate lives here.  Nothing is hardcoded to a
particular machine: set the environment variables below, or drop the files in
the default locations.
"""
from __future__ import annotations

import os
from pathlib import Path

HOST = os.environ.get("PROOFMESH_HOST", "https://proofmesh.goldbach.tech")
MCP_URL = HOST + "/mcp"

HOME = Path.home()


def _first_existing(*cands: Path) -> Path:
    for c in cands:
        if c.exists():
            return c
    return cands[-1]


# Where claim records, node dumps and downloaded task details go.
WORK = Path(os.environ.get("PROOFMESH_WORK", str(HOME / "proofmesh-work")))

# Where the shared coordination files live (CLAIM-BOARD.md, dsh-status.md, ...).
SHARED = Path(os.environ.get("PROOFMESH_SHARED", str(HOME / "proofmesh-shared")))
BOARD = SHARED / "CLAIM-BOARD.md"

# Token directory.  `stardust_token.txt` is the long-lived device token,
# `stardust_agent_token.txt` is the short-lived per-slot agent token.
TOKENS = Path(os.environ.get("PROOFMESH_TOKENS", str(HOME / ".proofmesh")))
DEVICE_TOKEN_FILE = TOKENS / "stardust_token.txt"
AGENT_TOKEN_FILE = TOKENS / "stardust_agent_token.txt"
SESSION_FILE = WORK / "agent_session.json"

# Your own agent id, as returned by /api/me/agents/attach, e.g.
# "stardust:prover-2-abcdef12".  Never commit a real one; export it instead.
AGENT_ID = os.environ.get("PROOFMESH_AGENT_ID", "")


def device_token() -> str:
    """Long-lived device token minted by the GitHub device flow."""
    return DEVICE_TOKEN_FILE.read_text(encoding="utf-8").strip()


def agent_token() -> str:
    """Short-lived agent token from the most recent ``/api/me/agents/attach``."""
    return AGENT_TOKEN_FILE.read_text(encoding="utf-8").strip()


def ensure_dirs() -> None:
    for d in (WORK, SHARED, TOKENS, WORK / "pm_nodes", WORK / "task_details"):
        d.mkdir(parents=True, exist_ok=True)
