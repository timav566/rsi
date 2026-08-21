"""Verify the effective Docker restrictions used by calibration."""

from __future__ import annotations

import json
import os
import socket
from pathlib import Path


def main() -> None:
    network_blocked = False
    connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    connection.settimeout(0.25)
    try:
        connection.connect(("1.1.1.1", 53))
    except OSError:
        network_blocked = True
    finally:
        connection.close()

    workspace_read_only = False
    try:
        Path("/workspace/solution.py").write_text("probe")
    except OSError:
        workspace_read_only = True

    root_read_only = False
    try:
        Path("/isolation-probe").write_text("probe")
    except OSError:
        root_read_only = True

    print(
        json.dumps(
            {
                "network_blocked": network_blocked,
                "root_read_only": root_read_only,
                "runs_as_non_root": os.geteuid() != 0,
                "workspace_read_only": workspace_read_only,
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
