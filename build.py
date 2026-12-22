"""Build Frosty154 locally. No install, replacement or cleanup in Community."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
import shutil
import tempfile
from pathlib import Path
import packages as pkg


def build(community):
    root = Path(community).absolute()
    here = Path(__file__).resolve().parent
    if not root.is_dir():
        raise ValueError("Choose a local folder containing the TCPlanes package or its manifest.json.")
    if any(p.name.lower() == "community" for p in here.parents):
        raise ValueError("Extract the source outside Community and try again.")
    aircraft = pkg.locate(root)
    if here.is_relative_to(aircraft.resolve(strict=True)) or here.is_relative_to(root.resolve(strict=True)):
        raise ValueError("Extract the builder separately, outside the selected directory.")
    dest = here / "Ready-to-copy"
    if dest.exists() or dest.is_symlink():
        raise ValueError("Move the existing Ready-to-copy folder elsewhere before rebuilding.")
    if shutil.disk_usage(here).free < 1024**3:
        raise ValueError("At least 1 GB of free space is required.")
    print("Reading", aircraft)
    with tempfile.TemporaryDirectory(dir=here, prefix="building-") as temp:
        out = Path(temp) / "output"
        pkg.build(root, out)
        for name in (pkg.APP, pkg.NEW):
            folder = out / name
            layout = json.loads((folder / "layout.json").read_bytes())["content"]
            actual = {p.relative_to(folder).as_posix(): p.stat().st_size
                      for p in folder.rglob("*") if p.is_file() and p != folder / "layout.json"}
            if actual != {row["path"]:row["size"] for row in layout}:
                raise ValueError("Incomplete package: " + name)
        out.rename(dest)
    print("Verified. Copy the two folders inside", dest)
    print("No changes made to Community.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("community", nargs="?", help="Path to the native aircraft package, add-on library or Community")
    args = parser.parse_args()
    try:
        if sys.version_info < (3, 12) or sys.maxsize <= 2**32:
            raise ValueError("Use 64-bit Python 3.12 or later.")
        path = args.community or input("Paste the aircraft folder or Community path and press Enter: ").strip().strip('"')
        if not path:
            raise ValueError("No folder selected.")
        build(path)
    except (Exception, KeyboardInterrupt) as exc:
        sys.exit("Build stopped. " + str(exc))

