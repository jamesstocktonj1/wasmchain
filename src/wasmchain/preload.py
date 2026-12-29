"""Import whole packages at build time.

componentize-py only bundles modules that were imported while the component
was being built; anything imported lazily at request time (langchain_core's
deferred imports, provider SDK submodules, ...) would raise ModuleNotFoundError
in the guest. Walking the packages here pulls them all into the snapshot.
"""

import importlib
import pkgutil
import sys

_SKIP = ("test", "tests", "__main__", "cli", "_cli")


def preload(*packages: str) -> None:
    failed = []
    for name in packages:
        try:
            root = importlib.import_module(name)
        except Exception as e:  # noqa: BLE001
            failed.append((name, e))
            continue
        for info in pkgutil.walk_packages(root.__path__, name + "."):
            if any(part in _SKIP for part in info.name.split(".")):
                continue
            try:
                importlib.import_module(info.name)
            except BaseException as e:  # noqa: BLE001 - optional deps (boto3, ...) may be absent
                failed.append((info.name, e))
    print(f"preload: {len(sys.modules)} modules loaded, {len(failed)} skipped", file=sys.stderr)
