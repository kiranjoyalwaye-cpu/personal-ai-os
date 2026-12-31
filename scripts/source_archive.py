# SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
# SPDX-License-Identifier: MIT
"""Build a source-only archive of a Git commit and its SHA-256 checksum."""
import argparse
import hashlib
from pathlib import Path
import subprocess


def build_source_archive(output: Path, ref: str = "HEAD"):
    revision = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", ref + "^{commit}"], text=True
    ).strip()
    output.mkdir(parents=True, exist_ok=True)
    archive = output / f"personal-ai-os-{revision}.zip"
    subprocess.run(
        ["git", "archive", "--format=zip", "--prefix=personal-ai-os/",
         f"--output={archive.resolve()}", revision],
        check=True,
    )
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    checksum = output / (archive.name + ".sha256")
    checksum.write_text(f"{digest}  {archive.name}\n", encoding="utf-8")
    return archive, checksum


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ref", default="HEAD")
    args = parser.parse_args()
    for path in build_source_archive(args.output, args.ref):
        print(path)
