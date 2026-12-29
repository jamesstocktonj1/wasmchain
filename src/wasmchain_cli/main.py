"""Argument parsing for the ``wasmchain`` command."""

import argparse
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path

from wasmchain_cli import build, run

_BUILD_TOOLS = ("componentize_py", "pip", "uv")


def _require_build_tools() -> None:
    missing = [name for name in _BUILD_TOOLS if find_spec(name) is None]
    if missing:
        sys.exit(f"wasmchain: missing {', '.join(missing)}; install 'wasmchain[cli]'")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wasmchain", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    cmd = commands.add_parser("build", help="build a component from a Python module")
    cmd.add_argument("app", type=Path, help="the function module, e.g. app or app.py")
    cmd.add_argument("-o", "--output", type=Path, help="default: build/<app>.wasm")
    cmd.add_argument("--group", help="install this dependency group instead of the project's dependencies")
    cmd.add_argument("--find-links", action="append", default=[], help="directory or URL of wasm wheels")
    cmd.add_argument("--extra-index-url", action="append", default=[], help="extra index of wasm wheels")

    cmd = commands.add_parser("run", help="serve a component with wasmtime")
    cmd.add_argument("component", type=Path)
    cmd.add_argument("--env-file", type=Path, help="KEY=VALUE lines to pass to the guest")
    cmd.add_argument("--addr", help="address to listen on, e.g. 127.0.0.1:8080")

    cmd = commands.add_parser("bindings", help="generate typed bindings for editor completion")
    cmd.add_argument("output", type=Path, nargs="?", default=Path("bindings"))

    return parser


def main(argv: list[str] | None = None) -> None:
    args = _parser().parse_args(argv)
    try:
        if args.command == "run":
            run.serve(args.component, env_file=args.env_file, addr=args.addr)
            return
        _require_build_tools()
        if args.command == "bindings":
            build.bindings(args.output)
        else:
            build.build(args.app, output=args.output, group=args.group,
                        find_links=args.find_links, extra_index_urls=args.extra_index_url)
    except subprocess.CalledProcessError as e:
        sys.exit(e.returncode)
    except FileNotFoundError as e:
        sys.exit(f"wasmchain: not found: {e.filename}")
