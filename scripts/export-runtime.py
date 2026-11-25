#!/usr/bin/env python3
"""Exporta el servei versionat per a incorporar-lo en Commons o desplegar-lo."""

import argparse
import io
import json
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ["server.py", "recursos.py", "playcore", "src", "public", "h5p-libraries",
           "requirements.txt", "Dockerfile", ".dockerignore", "NOTICES.md", "LICENSE"]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if git("status", "--porcelain", "--untracked-files=normal"):
        parser.error("El checkout ha d'estar net: compileu, reviseu i commitegeu primer.")
    revision = git("rev-parse", "HEAD").decode().strip()
    archive = git("archive", "--format=tar", "HEAD", *RUNTIME)
    metadata = (json.dumps({"repository": "https://github.com/Edutictac/edutictac-play",
                            "revision": revision}, indent=2) + "\n").encode()
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as source:
        with tarfile.open(args.output, mode="x:") as target:
            for member in source:
                target.addfile(member, source.extractfile(member) if member.isfile() else None)
            info = tarfile.TarInfo("UPSTREAM.json")
            info.size = len(metadata)
            info.mode = 0o644
            target.addfile(info, io.BytesIO(metadata))
    print(f"Exportat {revision} a {args.output}")


if __name__ == "__main__":
    main()
