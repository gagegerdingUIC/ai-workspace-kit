#!/usr/bin/env python3
"""Build ai-workspace.zip — the drop-in workspace kit.

Zip contents sit at the zip ROOT (template/* flattened up, plus INSTANTIATE.md),
so "extract here" into a project's root places everything correctly, including
the hidden .claude/ and .gitignore. Rerun after any template edit.
"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "ai-workspace.zip"
EXCLUDE_DIR_NAMES = {"__pycache__"}


def main():
    template = ROOT / "template"
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(template.rglob("*")):
            if p.is_dir() or any(part in EXCLUDE_DIR_NAMES for part in p.parts):
                continue
            z.write(p, str(p.relative_to(template)).replace("\\", "/"))
        z.write(ROOT / "INSTANTIATE.md", "INSTANTIATE.md")

    with zipfile.ZipFile(OUT) as z:
        names = z.namelist()
    print(f"wrote {OUT.name}: {len(names)} files, {OUT.stat().st_size:,} bytes")
    for n in names:
        print("  ", n)


if __name__ == "__main__":
    main()
