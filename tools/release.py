#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Run package checks or build installable archives from the repository."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import venv


ROOT = Path(__file__).resolve().parents[1]
PACKAGES = (
    "publishing", "weaving", "garment", "packaging", "stained-glass",
    "quilting", "subtitles", "lighting",
    "archives", "genealogy", "photo",
)


def run(*command: str, cwd: Path) -> None:
    print(f"[{cwd.name}] {' '.join(command)}", flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def npm_command() -> str:
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if npm is None:
        raise RuntimeError("Install Node.js 24 with npm before running garment checks or builds.")
    return npm


def check(package: Path) -> None:
    if package.name == "garment":
        if not any(path.is_file() for path in package.glob("test/*.test.mjs")):
            raise RuntimeError("No garment test files matched test/*.test.mjs.")
        npm = npm_command()
        manifest = json.loads((package / "package.json").read_text(encoding="utf-8"))
        pnpm = (npm, "exec", "--yes", f"--package={manifest['packageManager']}", "--", "pnpm")
        run(*pnpm, "install", "--frozen-lockfile", cwd=package)
        run(*pnpm, "test", cwd=package)
        return

    with tempfile.TemporaryDirectory(prefix=f"check-{package.name}-") as temporary:
        environment = Path(temporary)
        venv.create(environment, with_pip=True)
        python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        with (package / "pyproject.toml").open("rb") as source:
            metadata = tomllib.load(source)
        extras = metadata["project"].get("optional-dependencies", {})
        target = ".[test]" if "test" in extras else "."
        run(str(python), "-m", "pip", "install", "-e", target, "pytest", cwd=package)
        run(str(python), "-m", "pytest", cwd=package)
        # The two-card example reads the Alpha 9 command and fixture contracts.
        if package.name == "publishing" and metadata["project"]["version"] == "0.1.0a5":
            example = ROOT / "examples/decisions/publishing/test_input.py"
            cli = python.with_name("adp-publishing.exe" if os.name == "nt" else "adp-publishing")
            run(str(python), "-B", "-O", str(example), "--package", str(package),
                "--cli", str(cli), "--out", str(environment / "card-fit"), cwd=ROOT)


def build(package: Path) -> None:
    output = ROOT / "artifacts" / package.name
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".build-", dir=output) as temporary:
        staging = Path(temporary)
        if package.name == "garment":
            run(npm_command(), "pack", "--pack-destination", str(staging), cwd=package)
            patterns = ("*.tgz",)
        else:
            run(sys.executable, "-m", "build", "--outdir", str(staging), cwd=package)
            patterns = ("*.whl", "*.tar.gz")

        archives = []
        for pattern in patterns:
            matches = list(staging.glob(pattern))
            if len(matches) != 1:
                raise RuntimeError(f"Expected one {pattern} archive for {package.name}.")
            archives.extend(matches)

        for archive in archives:
            destination = output / archive.name
            size = archive.stat().st_size
            with archive.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            archive.replace(destination)
            print(f"{destination.relative_to(ROOT)} ({size} bytes, SHA-256 {digest})", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "build"))
    parser.add_argument("packages", nargs="*", metavar="PACKAGE", help=", ".join(PACKAGES))
    args = parser.parse_args()
    selected = list(dict.fromkeys(args.packages)) or PACKAGES
    for name in selected:
        if name not in PACKAGES:
            parser.error(f"unknown package {name!r}; select from {', '.join(PACKAGES)}")

    action = check if args.action == "check" else build
    try:
        for name in selected:
            action(ROOT / "packages" / name)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"release {args.action} failed for {name}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
