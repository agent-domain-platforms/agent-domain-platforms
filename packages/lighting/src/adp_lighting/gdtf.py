"""Read bounded GDTF 1.2 footprints for one physical DMX break."""

import hashlib
from collections import defaultdict
from xml.etree import ElementTree as ET

from .inputs import InputError, archive_member, checked_archive, child, integer, xml_root

MAX_GDTF = 16 * 1024 * 1024
MAX_GDTF_XML = 4 * 1024 * 1024
MAX_EMBEDDED_TOTAL = 64 * 1024 * 1024


class UnknownMode(InputError):
    """The requested mode is absent from the supplied fixture definition."""


def fixture_xml(data: bytes) -> ET.Element:
    with checked_archive(data, "GDTF", allow_folders=True) as archive:
        root = xml_root(archive_member(archive, "description.xml", MAX_GDTF_XML), "GDTF")
    if root.tag != "GDTF" or root.get("DataVersion") != "1.2":
        raise InputError("Expected an unnamespaced GDTF 1.2 description")
    fixture = child(root, "FixtureType", required=True)
    if not fixture.get("Name", "").strip():
        raise InputError("GDTF FixtureType must have a name")
    return fixture


def mode_offsets(fixture: ET.Element, mode_name: str) -> list[int]:
    modes = child(fixture, "DMXModes", required=True)
    matches = [mode for mode in modes if mode.tag == "DMXMode" and mode.get("Name") == mode_name]
    if not matches:
        raise UnknownMode(f"Unknown GDTF mode: {mode_name!r}")
    if len(matches) != 1:
        raise InputError(f"Duplicate GDTF mode name: {mode_name!r}")
    mode = matches[0]
    geometry_name = mode.get("Geometry")
    geometries = child(fixture, "Geometries", required=True)
    roots = [geometry for geometry in geometries if geometry_name and geometry.get("Name") == geometry_name]
    if len(roots) != 1:
        raise InputError("GDTF mode must reference one top-level geometry")
    geometry_names = set()
    for geometry in roots[0].iter():
        if geometry.tag == "GeometryReference":
            raise InputError("GDTF mode uses geometry references")
        name = geometry.get("Name")
        if name:
            if name in geometry_names:
                raise InputError(f"Duplicate geometry name in GDTF mode: {name}")
            geometry_names.add(name)

    channels = child(mode, "DMXChannels", required=True)
    offsets = set()
    for channel in channels:
        if channel.tag != "DMXChannel" or channel.get("Geometry") not in geometry_names:
            raise InputError("Unexpected GDTF channel or unresolved channel geometry")
        if channel.get("DMXBreak", "1") != "1":
            raise InputError("Only GDTF DMXBreak 1 is supported")
        raw = channel.get("Offset", "None")
        if raw == "None":
            continue
        parts = raw.split(",")
        if len(parts) > 4:
            raise InputError("GDTF channel contains more than four offsets")
        values = [integer(part.strip(), 1, 512, "GDTF channel offset") for part in parts]
        if len(set(values)) != len(values) or offsets.intersection(values):
            raise InputError("GDTF mode has duplicate physical offsets")
        offsets.update(values)
    if not offsets:
        raise InputError("GDTF mode has no physical offsets")
    return sorted(offsets)


def inspect(data: bytes, mode: str) -> dict:
    fixture = fixture_xml(data)
    offsets = mode_offsets(fixture, mode)
    return {"fixture_type": fixture.get("Name"), "mode": mode, "footprint": offsets[-1], "offsets": offsets,
            "source_sha256": hashlib.sha256(data).hexdigest()}


def attach_footprints(data: bytes, fixtures: list[dict]):
    by_resource = defaultdict(list)
    for fixture in fixtures:
        by_resource[fixture["gdtf_resource"]].append(fixture)
    remaining = MAX_EMBEDDED_TOTAL
    with checked_archive(data, "MVR") as archive:
        names = set(archive.namelist())
        for resource, fixtures_for_resource in by_resource.items():
            if not resource.endswith(".gdtf") or resource not in names:
                for fixture in fixtures_for_resource:
                    fixture["gdtf"] = {"error": "missing_gdtf", "message": "Embedded GDTF not found"}
                continue
            member_size = archive.getinfo(resource).file_size
            if member_size > MAX_GDTF or member_size > remaining:
                raise InputError("Embedded GDTF archive exceeds the per-file or aggregate size limit")
            remaining -= member_size
            raw = archive_member(archive, resource, MAX_GDTF)
            checksum = hashlib.sha256(raw).hexdigest()
            try:
                definition = fixture_xml(raw)
            except InputError as error:
                for fixture in fixtures_for_resource:
                    fixture["gdtf"] = {
                        "error": "unsupported_gdtf", "message": str(error), "source_sha256": checksum,
                    }
                continue
            by_mode = {}
            for fixture in fixtures_for_resource:
                mode = fixture["gdtf_mode"]
                if mode not in by_mode:
                    try:
                        offsets = mode_offsets(definition, mode)
                        finding = {"footprint": offsets[-1], "physical_offset_count": len(offsets),
                                   "fixture_type": definition.get("Name")}
                    except UnknownMode as error:
                        finding = {"error": "unknown_gdtf_mode", "message": str(error)}
                    except InputError as error:
                        finding = {"error": "unsupported_gdtf_mode", "message": str(error)}
                    by_mode[mode] = {"source_sha256": checksum, **finding}
                fixture["gdtf"] = by_mode[mode]
