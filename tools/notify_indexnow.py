"""Notify IndexNow of newly published or changed project pages."""

import argparse
import json
from http.client import HTTPException
from pathlib import Path
import re
import sys
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree


HOST = "agent-domain-platforms.github.io"
SITE = f"https://{HOST}/agent-domain-platforms/"
ENDPOINT = "https://api.indexnow.org/indexnow"
SITEMAP = Path(__file__).resolve().parents[1] / "site" / "sitemap.xml"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
PAGE_URL = re.compile(re.escape(SITE) + r"(?:[a-z0-9-]+/)*")
PROOF_URL = re.compile(re.escape(SITE) + r"[A-Za-z0-9-]+\.txt")
KEY = re.compile(rb"[A-Za-z0-9-]{8,128}")
INDEXNOW_OUTCOMES = {
    200: "received",
    202: "key validation pending",
    400: "invalid request",
    403: "invalid or missing key",
    422: "URL scope or key format rejected",
    429: "rate limited",
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ValidationError(Exception):
    pass


def read_urls(path):
    root = ElementTree.parse(path).getroot()
    if root.tag != f"{NS}urlset":
        raise ValidationError("Expected a sitemap urlset.")
    urls = []
    for entry in root.findall(f"{NS}url"):
        locs = entry.findall(f"{NS}loc")
        if len(locs) != 1 or not PAGE_URL.fullmatch(locs[0].text or ""):
            raise ValidationError("Each sitemap entry must have a canonical project page URL.")
        urls.append(locs[0].text)
    urls = list(dict.fromkeys(urls))
    if not 1 <= len(urls) <= 10_000:
        raise ValidationError("Sitemap must contain between 1 and 10,000 distinct URLs.")
    return urls


def read_key(path):
    with path.open("rb") as proof:
        raw = proof.read(257)
    key = raw.rstrip(b"\r\n")
    if len(raw) > 130 or not KEY.fullmatch(key):
        raise ValidationError("Proof file must contain only an IndexNow key.")
    return key


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sitemap", type=Path, default=SITEMAP)
    parser.add_argument("--proof-file", type=Path, help="Local copy of the public proof file.")
    parser.add_argument("--key-location", help="Exact HTTPS URL of the public proof file.")
    parser.add_argument("--submit", action="store_true", help="Verify the public proof and send one POST.")
    args = parser.parse_args()
    if bool(args.proof_file) != bool(args.key_location) or (args.submit and not args.proof_file):
        parser.error("--proof-file and --key-location must be supplied together and are required for --submit.")

    report = {"mode": "submit" if args.submit else "dry-run", "endpoint": ENDPOINT}
    stage = "sitemap"
    try:
        urls = read_urls(args.sitemap)
        report["urls"] = urls
        stage = "local proof"
        if args.proof_file:
            if not PROOF_URL.fullmatch(args.key_location):
                raise ValidationError("Key location must be a project-root HTTPS text file.")
            key = read_key(args.proof_file)

        if args.submit:
            opener = build_opener(NoRedirect())
            stage = "public proof"
            with opener.open(args.key_location, timeout=15) as response:
                report["proof_http_status"] = response.status
                public_proof = response.read(257)
                if response.status != 200 or len(public_proof) > 130 or public_proof.rstrip(b"\r\n") != key:
                    raise ValidationError("Public proof must return HTTP 200 and match the local key.")
            payload = {
                "host": HOST,
                "key": key.decode("ascii"),
                "keyLocation": args.key_location,
                "urlList": urls,
            }
            stage = "indexnow"
            request = Request(
                ENDPOINT,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json; charset=utf-8"},
                method="POST",
            )
            with opener.open(request, timeout=15) as response:
                report["http_status"] = response.status
                report["outcome"] = INDEXNOW_OUTCOMES.get(response.status, "unexpected status")
                return_code = 0 if response.status in (200, 202) else 1
        else:
            report["outcome"] = "no requests sent"
            return_code = 0
    except HTTPError as error:
        try:
            report.update(stage=stage, http_status=error.code)
            report["outcome"] = (
                INDEXNOW_OUTCOMES.get(error.code, "HTTP error") if stage == "indexnow" else "HTTP error"
            )
        finally:
            error.close()
        return_code = 1
    except ValidationError as error:
        report.update(stage=stage, outcome=str(error))
        return_code = 1
    except ElementTree.ParseError:
        report.update(stage=stage, outcome="invalid sitemap XML")
        return_code = 1
    except (OSError, HTTPException) as error:
        report.update(stage=stage, outcome=type(error).__name__)
        return_code = 1

    print(json.dumps(report, indent=2))
    return return_code


if __name__ == "__main__":
    sys.exit(main())
