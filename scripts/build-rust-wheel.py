#!/usr/bin/env python3
"""Build a PyO3 package's wheel with cargo, from its unpacked sdist.

    build-rust-wheel.py --target T --tag PY-ABI-PLAT --ext-suffix .x.so
                        --out DIR [--locked] SDIST_DIR

This stands in for maturin, which doesn't know wasm32-wasip3. It handles
only what the packages here need: the cdylib, the Python package under
[tool.maturin] python-source, and the .dist-info (PKG-INFO as METADATA,
entry points, license files). The cargo cross-build settings (RUSTFLAGS,
PYO3_*, CC_*, ...) come from the environment the Makefile sets.

`wheel pack` writes the archive, so run this on a Python that has `wheel`.
"""

import argparse
import email
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path


def cargo_build(manifest, target, locked):
    """Build the crate as a cdylib and return the path of the module."""
    cmd = ["cargo", "rustc", "--release", "--lib", "--crate-type", "cdylib",
           "--target", target, "--manifest-path", str(manifest),
           "--message-format", "json-render-diagnostics"]
    if locked:
        cmd.append("--locked")
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, text=True)
    if proc.returncode:
        sys.exit(proc.returncode)
    package = tomllib.loads(manifest.read_text())
    lib = package.get("lib", {}).get("name") or package["package"]["name"]
    lib = lib.replace("-", "_")
    for line in proc.stdout.splitlines():
        msg = json.loads(line)
        if msg.get("reason") == "compiler-artifact" and msg["target"]["name"] == lib:
            for f in msg["filenames"]:
                if f.endswith(".wasm"):
                    return Path(f)
    sys.exit(f"build-rust-wheel: cargo built no {lib}.wasm")


def entry_points(project):
    groups = dict(project.get("entry-points", {}))
    if "scripts" in project:
        groups["console_scripts"] = project["scripts"]
    if "gui-scripts" in project:
        groups["gui_scripts"] = project["gui-scripts"]
    return "\n".join(
        f"[{group}]\n" + "".join(f"{k}={v}\n" for k, v in entries.items())
        for group, entries in groups.items())


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("src", type=Path, help="the unpacked sdist")
    p.add_argument("--target", required=True, help="Rust target triple")
    p.add_argument("--tag", required=True, help="the wheel's tag")
    p.add_argument("--ext-suffix", required=True, help="the module's file suffix")
    p.add_argument("--out", required=True, type=Path, help="wheel directory")
    p.add_argument("--locked", action="store_true", help="pass --locked to cargo")
    args = p.parse_args()

    src = args.src.resolve()
    pyproject = tomllib.loads((src / "pyproject.toml").read_text())
    maturin = pyproject.get("tool", {}).get("maturin", {})
    pkg_info = (src / "PKG-INFO").read_bytes()
    metadata = email.message_from_bytes(pkg_info)
    dist = metadata["Name"].replace("-", "_")
    version = metadata["Version"]

    module_name = maturin.get("module-name", f"{dist}.{dist}").split(".")
    python_source = src / maturin.get("python-source", ".")
    package = python_source / module_name[0]
    if not package.is_dir():
        sys.exit(f"build-rust-wheel: no Python package at {package}")

    module = cargo_build(src / maturin.get("manifest-path", "Cargo.toml"),
                         args.target, args.locked)

    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / f"{dist}-{version}"
        shutil.copytree(package, root / module_name[0],
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.so"))
        dest = root.joinpath(*module_name[:-1])
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(module, dest / (module_name[-1] + args.ext_suffix))

        info = root / f"{dist}-{version}.dist-info"
        info.mkdir()
        (info / "METADATA").write_bytes(pkg_info)
        (info / "WHEEL").write_text(
            "Wheel-Version: 1.0\nGenerator: build-rust-wheel\n"
            f"Root-Is-Purelib: false\nTag: {args.tag}\n")
        points = entry_points(pyproject.get("project", {}))
        if points:
            (info / "entry_points.txt").write_text(points)
        for name in metadata.get_all("License-File", []):
            licence = info / "licenses" / name
            licence.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src / name, licence)

        subprocess.run([sys.executable, "-m", "wheel", "pack",
                        "-d", str(args.out.resolve()), str(root)], check=True)


if __name__ == "__main__":
    main()
