"""Build the GitHub Pages site for the organization root."""

import argparse
from pathlib import Path


OUTPUT = Path(__file__).resolve().parents[1] / "organization-site"
ORG = "agent-domain-platforms"
ROOT = f"https://{ORG}.github.io/"
SOURCE = f"https://github.com/{ORG}/"
PORTAL = f"{ROOT}{ORG}/"
DOMAINS = (
    ("publishing", "publishing-pdf", "Publishing PDF", "Edit fixed product cards and check text fit."),
    ("weaving", "weaving-wif", "Weaving WIF", "Edit four-shaft WIF drafts and check repeating floats."),
    ("garment", "garment-patterns", "Garment patterns", "Regenerate FreeSewing Sandy patterns and check seams."),
    ("packaging", "packaging-labels", "Packaging labels", "Edit label copy and check PDF margins and EAN-13."),
    ("stained-glass", "stained-glass-design", "Stained-glass design", "Edit shared seams and check material areas."),
    ("quilting", f"{ORG}/tree/main/packages/quilting", "Quilt patterns", "Audit cutting counts and material quantities by size."),
    ("subtitles", f"{ORG}/tree/main/packages/subtitles", "Subtitle recuts", "Retime Korean and English SRT files and review boundary cues."),
    ("lighting", f"{ORG}/tree/main/packages/lighting", "Stage lighting", "Check MVR fixtures against a venue patch CSV."),
)


def build_files():
    entries = "\n".join(
        f"""    <li>
      <h2>{title}</h2>
      <p>{description}</p>
      <p><a href="{SOURCE}{repo}">{title} source</a> · <a href="{PORTAL}tasks/{domain}/">{title} task guide</a></p>
    </li>"""
        for domain, repo, title, description in DOMAINS
    )
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Agent Domain Platforms | Organization</title>
  <meta name="description" content="Source code and task guides for eight open-source domain libraries.">
  <link rel="canonical" href="{ROOT}">
  <style>
    body {{ font: 1rem/1.6 system-ui, sans-serif; color: #18302a; background: #f8fbf9; margin: 0; }}
    main {{ box-sizing: border-box; max-width: 47rem; margin: auto; padding: 2rem 1.25rem; }}
    ul {{ padding-inline-start: 1.5rem; }}
    li {{ padding-block: .5rem; }}
    h1, h2 {{ line-height: 1.2; }}
    h2 {{ font-size: 1.2rem; margin: 0; }}
    li p {{ margin: .4rem 0; }}
    a {{ color: #154c82; text-underline-offset: .16em; }}
    a:focus-visible {{ outline: 2px solid #154c82; outline-offset: 3px; }}
  </style>
</head>
<body>
<main>
  <h1>Agent Domain Platforms</h1>
  <p>Eight open-source libraries for agents that edit, validate, and export files in specific domains.</p>
  <p>These experimental alpha releases support limited input formats and operations. Each task guide lists the supported profile, prerequisites, and release archive.</p>
  <ul>
{entries}
  </ul>
  <p><a href="{PORTAL}">Project task portal</a> · <a href="{SOURCE}{ORG}">Project source</a> · <a href="{SOURCE}{ORG}/blob/main/LICENSE">Apache-2.0 license</a></p>
</main>
</body>
</html>
"""
    return {
        ".nojekyll": b"",
        "index.html": html.encode("utf-8"),
        "robots.txt": (
            f"User-agent: *\nAllow: /\n\nSitemap: {ROOT}sitemap.xml\nSitemap: {PORTAL}sitemap.xml\n"
        ).encode("utf-8"),
        "sitemap.xml": (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"  <url><loc>{ROOT}</loc></url>\n"
            "</urlset>\n"
        ).encode("utf-8"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check exact bytes and reject extra entries.")
    args = parser.parse_args()
    expected = build_files()

    if OUTPUT.is_symlink() or (OUTPUT.exists() and not OUTPUT.is_dir()):
        parser.exit(1, f"{OUTPUT.name} must be a directory.\n")
    actual = {path.name: path for path in OUTPUT.iterdir()} if OUTPUT.exists() else {}
    extra = sorted(actual.keys() - expected.keys())
    if extra:
        parser.exit(1, f"Unexpected entries in {OUTPUT.name}: {', '.join(extra)}\n")
    invalid = sorted(path.name for path in actual.values() if path.is_symlink() or not path.is_file())
    if invalid:
        parser.exit(1, f"Expected regular files in {OUTPUT.name}: {', '.join(invalid)}\n")

    if args.check:
        mismatches = [name for name, data in expected.items() if name not in actual or actual[name].read_bytes() != data]
        if mismatches:
            parser.exit(1, f"Missing or stale files in {OUTPUT.name}: {', '.join(mismatches)}\n")
        print(f"Verified {len(expected)} generated files in {OUTPUT.name}/.")
        return

    OUTPUT.mkdir(exist_ok=True)
    for name, data in expected.items():
        (OUTPUT / name).write_bytes(data)
    print(f"Generated {len(expected)} files in {OUTPUT.name}/.")


if __name__ == "__main__":
    main()
