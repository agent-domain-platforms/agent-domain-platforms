"""JSON CLI for the subtitle review profile."""

import argparse
import json
import os
import sqlite3
import tempfile
from importlib.resources import files
from pathlib import Path

from . import __version__
from .edl import import_edl
from .preflight import preflight_srt
from .recut import ReviewError
from .timing import diagnose_timing
from .workspace import MUTATIONS, Workspace


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ReviewError("INVALID_ARGUMENT", message)


def _parser():
    parser = Parser(prog="adp-subtitles", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--state", type=Path, help="Local SQLite workspace path")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("capabilities", help="Print the installed capability description")

    edl = commands.add_parser("import-edl", help="Propose original-time deletions from a Premiere CMX 3600 EDL")
    edl.add_argument("--edl", type=Path, required=True, help="UTF-8 video-only cut list")
    edl.add_argument("--fps", type=int, choices=[25], required=True, help="Explicit non-drop frame rate")
    edl.add_argument("--source-start", required=True, help="Source HH:MM:SS:FF at subtitle time zero")
    edl.add_argument("--source-end", required=True, help="Exclusive end of the full source video")
    edl.add_argument("--record-start", required=True, help="First timecode of the complete edited video")
    edl.add_argument("--record-end", required=True, help="Exclusive end of the complete edited video")
    edl.add_argument("--reel", required=True, help="Expected source reel token")
    edl.add_argument("--clip-name", required=True, help="Expected source clip name in every event comment")

    timing = commands.add_parser("diagnose-timing", help="Compare SRT timing using manually paired cue ranges")
    timing.add_argument("--reference", type=Path, required=True, help="Reference SRT")
    timing.add_argument("--candidate", type=Path, required=True, help="Candidate SRT")
    timing.add_argument("--anchors", type=Path, required=True, help="JSON list of paired inclusive cue ranges")
    timing.add_argument("--tolerance-ms", type=int, default=40, help="Allowed residual in milliseconds (default 40)")

    preflight = commands.add_parser("preflight-srt", help="Inspect overlaps and optionally short cues in one SRT")
    preflight.add_argument("--srt", type=Path, required=True, help="UTF-8 SRT to inspect")
    preflight.add_argument("--track", default="input", help="Track label for the report (default input)")
    preflight.add_argument("--min-duration-ms", type=int,
                           help="Report original cues strictly shorter than this many milliseconds")

    propose = commands.add_parser("propose", help="Classify source cues against one or more cuts")
    propose.add_argument("--video-version", required=True)
    propose.add_argument("--ko", type=Path, required=True)
    propose.add_argument("--en", type=Path, required=True)
    propose.add_argument("--cuts", type=Path, required=True,
                         help="JSON file of one or more ordered, non-overlapping source intervals in ms")
    propose.add_argument("--base-revision")

    resolve = commands.add_parser("resolve", help="Record decisions for pending boundary cues")
    resolve.add_argument("--candidate", dest="candidate_id", required=True)
    resolve.add_argument("--decisions", type=Path, required=True)

    review = commands.add_parser("review", help="Show cue rows and boundary cues grouped by original cut")
    target = review.add_mutually_exclusive_group(required=True)
    target.add_argument("--candidate", dest="candidate_id")
    target.add_argument("--revision", dest="revision_id")
    review.add_argument("--min-duration-ms", type=int,
                        help="Report retained cues shortened to less than this many milliseconds")

    validate = commands.add_parser("validate", help="Record evidence for an exact candidate")
    validate.add_argument("--candidate", dest="candidate_id", required=True)

    commit = commands.add_parser("commit", help="Advance the committed revision")
    commit.add_argument("--candidate", dest="candidate_id", required=True)
    commit.add_argument("--validation", dest="validation_id", required=True)

    export = commands.add_parser("export", help="Write the revision's subtitle and review ZIP")
    export.add_argument("--revision", dest="revision_id", required=True)
    export.add_argument("--out", type=Path, required=True)

    verify = commands.add_parser("verify", help="Check a ZIP against its artifact and revision")
    verify.add_argument("--artifact", dest="artifact_id", required=True)
    verify.add_argument("--bundle", type=Path, required=True)

    status = commands.add_parser("status", help="Read the head, a reference or a request receipt")
    lookup = status.add_mutually_exclusive_group()
    lookup.add_argument("--ref")
    lookup.add_argument("--request", help="Look up a request ID")
    for action in MUTATIONS:
        commands.choices[action].add_argument("--request-id", required=True)
    return parser


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReviewError("INVALID_JSON", "Duplicate JSON key", key=key)
        result[key] = value
    return result


def _read_json(path):
    return json.loads(path.read_bytes().decode("utf-8-sig"), object_pairs_hook=_unique_object)


def _read_srt(path, track):
    data = path.read_bytes()
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ReviewError("INVALID_INPUT", "Save the subtitle track as UTF-8 and retry",
                          track=track, byte_offset=error.start) from error


def _write_bundle(path, data):
    # Publish atomically with a same-directory hard link and no replacement.
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            if path.read_bytes() != data:
                raise ReviewError("OUTPUT_EXISTS", "Output path already contains different data",
                                  path=str(path)) from None
    finally:
        temporary.unlink(missing_ok=True)


def _run(args):
    parameters = vars(args).copy()
    action = parameters.pop("action")
    state = parameters.pop("state")
    if action == "capabilities":
        return json.loads(files(__package__).joinpath("capabilities.json").read_text(encoding="utf-8"))
    if action in {"import-edl", "diagnose-timing", "preflight-srt"} and state is not None:
        raise ReviewError("INVALID_ARGUMENT", f"{action} does not use --state")
    if action == "import-edl":
        data = parameters.pop("edl").read_bytes()
        return import_edl(data, **parameters)
    if action == "diagnose-timing":
        parameters["anchors"] = _read_json(parameters["anchors"])
        for track in ("reference", "candidate"):
            parameters[track] = _read_srt(parameters[track], track)
        return diagnose_timing(**parameters)
    if action == "preflight-srt":
        track = parameters["track"]
        return preflight_srt(_read_srt(parameters["srt"], track), track,
                             min_duration_ms=parameters["min_duration_ms"])
    if state is None:
        raise ReviewError("INVALID_ARGUMENT", "--state is required for this command")

    request_id = parameters.pop("request_id", None)
    out = parameters.pop("out", None)
    if action == "propose":
        parameters["tracks"] = {
            language: _read_srt(parameters.pop(language), language)
            for language in ("ko", "en")
        }
        parameters["cuts"] = _read_json(parameters["cuts"])
    elif action == "resolve":
        parameters["decisions"] = _read_json(parameters["decisions"])
    elif action == "verify":
        parameters["data"] = parameters.pop("bundle").read_bytes()

    workspace = Workspace(state)
    result = workspace.run(action, parameters, request_id=request_id)
    if out is not None:
        try:
            data = workspace.run("artifact_data", {"ref": result["artifact_id"]})
            _write_bundle(out, data)
        except (OSError, ReviewError) as error:
            code = error.code if isinstance(error, ReviewError) else "IO_ERROR"
            raise ReviewError(code, str(error), path=str(out), artifact_id=result["artifact_id"],
                              request_id=request_id) from error
        result = {**result, "path": str(out)}
    return result


def main(argv=None):
    try:
        args = _parser().parse_args(argv)
        result = _run(args)
    except ReviewError as error:
        response = {"ok": False, "error": {"code": error.code, "message": str(error),
                                          "details": error.details}}
    except (json.JSONDecodeError, UnicodeError) as error:
        response = {"ok": False, "error": {"code": "INVALID_INPUT", "message": str(error), "details": {}}}
    except (OSError, sqlite3.Error) as error:
        response = {"ok": False, "error": {"code": "IO_ERROR", "message": str(error), "details": {}}}
    else:
        response = {"ok": True, "result": result}

    print(json.dumps(response))
    return 0 if response["ok"] else 2
