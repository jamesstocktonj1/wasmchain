"""Serve a built component with wasmtime."""

import os
import re
from pathlib import Path

_ASSIGNMENT = re.compile(r"\s*(?:export\s+)?([A-Za-z_]\w*)=(.*)")


def read_env_file(path: Path) -> dict[str, str]:
    """``KEY=VALUE`` lines, optionally quoted or ``export``-ed. No variable expansion."""
    env = {}
    for line in path.read_text().splitlines():
        match = _ASSIGNMENT.match(line)
        if match:
            key, value = match[1], match[2].strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            env[key] = value
    return env


def serve(component: Path, *, env_file: Path | None, addr: str | None) -> None:
    if not component.is_file():
        raise FileNotFoundError(2, "No such file", str(component))
    env = read_env_file(env_file) if env_file else {}

    # Only the names go on the command line, so values (API keys) stay out of the process
    # list; wasmtime inherits them. Nothing else from the host environment reaches the guest.
    command = ["wasmtime", "serve", "-Scli", "-Sp3"]
    if addr:
        command += ["--addr", addr]
    for key in env:
        command += ["--env", key]
    print(f"guest env: {len(env)} var(s)", flush=True)
    os.execvpe("wasmtime", [*command, str(component)], {**os.environ, **env})
