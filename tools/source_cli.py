#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Run a dependency-free domain CLI from a trusted source checkout."""
import sys

# Use only the standard library and the selected local package. Re-launch normal
# invocations in isolated mode so the domain command ignores site-packages,
# PYTHONPATH and user startup files. Preserve stdin, stdout, stderr and cwd.
if __name__ == "__main__" and not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
    import subprocess
    sys.exit(subprocess.call([sys.executable, "-I", "-S", "-B", __file__, *sys.argv[1:]]))

import argparse
import importlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = {
    "weaving": "agent_domain_weaving",
    "quilting": "adp_quilting",
    "subtitles": "agent_domain_subtitles",
    "lighting": "adp_lighting",
}


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, usage="%(prog)s DOMAIN [domain CLI arguments]",
        epilog="Pass --help after the domain to see that CLI. Quilt PDF review needs a separate installation.",
    )
    parser.add_argument("domain", choices=sorted(MODULES))
    args = parser.parse_args(sys.argv[1:2])
    if sys.version_info < (3, 11):
        parser.error("Use Python 3.11 or newer. Python 3.12 is recommended.")
    name = MODULES[args.domain]
    source = ROOT / "packages" / args.domain / "src"
    entry = source / name / "cli.py"
    if not entry.is_file() or not entry.resolve().is_relative_to(ROOT):
        parser.error("Start in a trusted checkout containing the selected package.")
    if sys.argv[2:3] == ["--version"] or (args.domain == "weaving" and "--version" in sys.argv[2:]):
        # No installed distribution is required. An old .egg-info from a local
        # build can coexist with newer sources under src, so read the checkout.
        import tomllib
        project = tomllib.loads((source.parent / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        identity = {"name": project["name"], "version": project["version"], "source": "local-checkout"}
        print(json.dumps({"ok": True, "result": identity}))
        return 0
    if args.domain == "quilting" and sys.argv[2:3] == ["review-pdf"]:
        parser.error("PDF review needs the installed quilting CLI with the PDF extra.")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(source))
    sys.argv = ["adp-" + args.domain, *sys.argv[2:]]
    module = importlib.import_module(name + ".cli")
    if Path(module.__file__).resolve() != entry.resolve():
        parser.error("Loaded a module outside the selected checkout.")
    return module.main()


if __name__ == "__main__":
    sys.exit(main())
