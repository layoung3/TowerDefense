"""Collect third-party notices available in the pinned build environment."""

import shutil
import sys
from importlib.metadata import distribution
from pathlib import Path


def main():
    destination = Path(sys.argv[1])
    destination.mkdir(parents=True, exist_ok=True)
    for name in ("pygame", "pyinstaller", "pyinstaller-hooks-contrib"):
        package = distribution(name)
        for item in package.files or ():
            source = Path(package.locate_file(item))
            filename = source.name.lower()
            if source.is_file() and (
                filename.startswith(("license", "copying", "notice", "copyright"))
                or any(part.lower() == "licenses" for part in item.parts)
            ):
                target = destination / name / Path(*item.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
    for directory in (Path(sys.base_prefix), Path(sys.base_prefix) / "DLLs"):
        for filename in ("LICENSE.txt", "LICENSE", "LICENSE.python.txt"):
            source = directory / filename
            if source.is_file():
                target = destination / "python" / filename
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)


if __name__ == "__main__":
    main()
