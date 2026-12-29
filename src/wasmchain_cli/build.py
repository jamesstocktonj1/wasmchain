"""Install the guest dependencies for wasm and componentize a function."""

import hashlib
import shutil
import subprocess
import sys
import sysconfig
from importlib.util import find_spec
from pathlib import Path

WORLD = "http-agent"
# The CPython that componentize-py embeds.
PYTHON_VERSION = "3.15"
ABI = "cp315"
PLATFORM = "wasi_wasm32"
# Where ``--release`` downloads wheels from, unless it names another repository.
WHEEL_REPO = "jamesstocktonj1/wasmchain"

# Never installed into the guest.
_EXCLUDED = (
    "jiter",  # shimmed
    "zstandard",  # optional, no wasm wheel
    "cffi",  # no wasm wheel
    "wasmchain",  # copied from this installation
    "componentize-py", "pip", "uv",  # host build tools
)


def _package_dir() -> Path:
    """Where the guest package, ``wasmchain``, is installed (without importing it)."""
    return Path(find_spec("wasmchain").submodule_search_locations[0])


def _componentize_py() -> str:
    return str(Path(sysconfig.get_path("scripts")) / "componentize-py")


def _requirements(project_dir: Path, group: str | None) -> str:
    """The locked requirements of the project that ``project_dir`` belongs to."""
    from uv import find_uv_bin

    selection = ["--only-group", group] if group else ["--no-dev", "--no-emit-project"]
    excluded = [arg for name in _EXCLUDED for arg in ("--no-emit-package", name)]
    command = [find_uv_bin(), "export", "--frozen", "--no-hashes", "--no-header",
               "--no-annotate", *selection, *excluded]
    return subprocess.run(command, cwd=project_dir, check=True, text=True,
                          stdout=subprocess.PIPE).stdout


def _download_release(release: str, build_dir: Path) -> Path:
    """The directory holding the wheels of a GitHub release, ``[OWNER/REPO@]TAG``.

    ``gh`` does the download, so private repositories work. A release that was
    already downloaded is reused.
    """
    repo, _, tag = release.rpartition("@")
    repo = repo or WHEEL_REPO
    wheels = build_dir / "wheels" / repo / tag
    if not wheels.is_dir():
        partial = wheels.with_name(f"{wheels.name}.partial")
        subprocess.run(["gh", "release", "download", tag, "--repo", repo, "--pattern", "*.whl",
                        "--dir", str(partial), "--clobber"], check=True)
        partial.rename(wheels)
    return wheels


def _fingerprint(requirements: str, find_links: list[str], extra_index_urls: list[str]) -> str:
    """Changes whenever the installed dependencies would have to change."""
    parts = [requirements, PYTHON_VERSION, *find_links, *extra_index_urls]
    for source in find_links:
        parts += [f"{wheel.name}:{wheel.stat().st_mtime_ns}"
                  for wheel in sorted(Path(source).glob("*.whl"))]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def _install(site: Path, requirements: str, find_links: list[str], extra_index_urls: list[str]) -> None:
    stamp = site / ".installed"
    fingerprint = _fingerprint(requirements, find_links, extra_index_urls)
    if stamp.is_file() and stamp.read_text() == fingerprint:
        return

    shutil.rmtree(site, ignore_errors=True)
    site.mkdir(parents=True)
    requirements_file = site.parent / "wasm-requirements.txt"
    requirements_file.write_text(requirements)

    sources = [arg for url in find_links for arg in ("--find-links", url)]
    sources += [arg for url in extra_index_urls for arg in ("--extra-index-url", url)]
    # --no-deps stops pip pulling the excluded packages back in; the lock lists every dependency.
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", "--target", str(site),
                    "--platform", PLATFORM, "--python-version", PYTHON_VERSION,
                    "--implementation", "cp", "--abi", ABI, "--abi", "abi3", "--abi", "none",
                    "--only-binary=:all:", *sources, "-r", str(requirements_file)], check=True)
    stamp.write_text(fingerprint)


def build(app: Path, *, output: Path | None, group: str | None,
          find_links: list[str], extra_index_urls: list[str], release: str | None) -> None:
    app = app.with_suffix(".py").resolve()
    if not app.is_file():
        raise FileNotFoundError(2, "No such file", str(app))
    build_dir = Path("build")
    output = output or build_dir / f"{app.stem}.wasm"
    site = build_dir / "wasm-site"

    if release:
        find_links = [*find_links, str(_download_release(release, build_dir))]
    _install(site, _requirements(app.parent, group), find_links, extra_index_urls)

    # Stage wasmchain on its own: its parent directory may be a host site-packages.
    lib = build_dir / "wasm-lib"
    shutil.rmtree(lib, ignore_errors=True)
    staged = lib / "wasmchain"
    shutil.copytree(_package_dir(), staged, ignore=shutil.ignore_patterns("__pycache__"))

    output.parent.mkdir(parents=True, exist_ok=True)
    # shims come before the dependencies so that they shadow them.
    paths = [app.parent, lib, staged / "shims", site]
    subprocess.run([_componentize_py(), "-d", str(staged / "wit"), "-w", WORLD, "componentize",
                    app.stem, *(arg for path in paths for arg in ("-p", str(path))),
                    "-o", str(output)], check=True)


def bindings(output: Path) -> None:
    shutil.rmtree(output, ignore_errors=True)
    subprocess.run([_componentize_py(), "-d", str(_package_dir() / "wit"), "-w", WORLD,
                    "bindings", str(output)], check=True)
