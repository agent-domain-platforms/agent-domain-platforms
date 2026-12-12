"""Bounded input readers for the declared MVR and CSV profiles."""

import csv
import io
import json
import re
import stat
import uuid
import zipfile
import zlib
from pathlib import Path
from xml.etree import ElementTree as ET

MAX_ARCHIVE = 128 * 1024 * 1024
MAX_TABLE = 4 * 1024 * 1024
MAX_XML = 8 * 1024 * 1024
MAX_FIXTURES = 5000
MAX_UNIVERSE = 63999
SCENE_XML = "GeneralSceneDescription.xml"
PATCH_FIELDS = ("field_id", "uuid", "name", "universe", "address", "footprint")
SCENE_OBJECTS = {
    "Fixture", "GroupObject", "SceneObject", "FocusPoint", "Support",
    "Truss", "VideoScreen", "Projector",
}
UUID_PATTERN = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
FIELD_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


class InputError(ValueError):
    """Input failed the supported profile."""


def read_limited(path: Path, limit: int) -> bytes:
    if not path.is_file():
        raise InputError(f"Expected a regular file: {path}")
    with path.open("rb") as source:
        data = source.read(limit + 1)
    if len(data) > limit:
        raise InputError(f"File exceeds {limit} bytes: {path}")
    return data


def uuid_value(value: str, label: str) -> str:
    if not UUID_PATTERN.fullmatch(value):
        raise InputError(f"{label}: expected a hyphenated UUID")
    result = uuid.UUID(value)
    if not result.int:
        raise InputError(f"{label}: nil UUID is unsupported")
    return str(result)


def text_value(value: str, label: str) -> str:
    if len(value) > 240 or any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise InputError(f"{label}: expected at most 240 single-line characters")
    if value.lstrip().startswith(("=", "+", "-", "@")):
        raise InputError(f"{label}: spreadsheet formula prefixes are unsupported")
    return value


def integer(value: str, low: int, high: int, label: str) -> int:
    if not re.fullmatch(r"[0-9]{1,9}", value) or not low <= int(value) <= high:
        raise InputError(f"{label}: expected an integer from {low} to {high}")
    return int(value)


def parse_patch(data: bytes) -> list[dict]:
    rows = []
    try:
        reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        if tuple(next(reader, ())) != PATCH_FIELDS:
            raise InputError(f"CSV header must be {','.join(PATCH_FIELDS)}")
        for index, row in enumerate(reader, start=2):
            label = f"CSV record {index}"
            if len(row) != len(PATCH_FIELDS) or len(rows) >= MAX_FIXTURES:
                raise InputError(f"{label}: incorrect field count or record limit exceeded")
            field_id, identity, name, universe, address, footprint = row
            if not FIELD_ID.fullmatch(field_id):
                raise InputError(f"{label}: invalid field_id")
            channel = integer(address, 1, 512, f"{label} address")
            width = integer(footprint, 1, 512, f"{label} footprint")
            if channel + width - 1 > 512:
                raise InputError(f"{label}: footprint crosses the universe boundary")
            rows.append({
                "record": index,
                "field_id": field_id,
                "uuid": uuid_value(identity, label) if identity else "",
                "name": text_value(name, label),
                "universe": integer(universe, 1, MAX_UNIVERSE, f"{label} universe"),
                "address": channel,
                "footprint": width,
            })
    except (UnicodeError, csv.Error) as error:
        raise InputError(f"Invalid UTF-8 patch CSV: {error}") from error
    if not rows:
        raise InputError("Patch CSV must contain at least one record")
    return rows


def parse_mapping(data: bytes) -> dict[str, str]:
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise InputError(f"Duplicate mapping key: {key}")
            result[key] = value
        return result

    try:
        raw = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_pairs)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise InputError(f"Invalid mapping JSON: {error}") from error
    if not isinstance(raw, dict) or len(raw) > MAX_FIXTURES:
        raise InputError("Mapping must be a JSON object with at most 5000 entries")
    result = {}
    for field_id, value in raw.items():
        if not FIELD_ID.fullmatch(field_id) or not isinstance(value, str):
            raise InputError("Mapping must use field_id keys and MVR UUID string values")
        result[field_id] = uuid_value(value, f"Mapping for {field_id}")
    return result


def scene_xml(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > 512:
                raise InputError("MVR contains more than 512 ZIP entries")
            names = set()
            for entry in entries:
                name = entry.orig_filename
                if (
                    not name or len(name) > 255 or name.rstrip(" .") != name
                    or re.search(r'[<>:"/\\|?*\x00-\x1f\x7f]', name)
                    or name.casefold() in names
                    or entry.is_dir() or stat.S_ISLNK(entry.external_attr >> 16)
                    or entry.flag_bits & 1
                    or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                ):
                    raise InputError("MVR contains an unsafe or unsupported ZIP entry")
                names.add(name.casefold())
            info = archive.getinfo(SCENE_XML)
            if info.file_size > MAX_XML:
                raise InputError("MVR scene XML exceeds 8 MiB")
            with archive.open(info) as source:
                xml_bytes = source.read(MAX_XML + 1)
            if len(xml_bytes) > MAX_XML:
                raise InputError("MVR scene XML exceeds 8 MiB")
    except (OSError, KeyError, zipfile.BadZipFile, RuntimeError, EOFError, UnicodeError,
            zlib.error) as error:
        raise InputError("Invalid MVR archive or missing root GeneralSceneDescription.xml") from error
    try:
        xml = xml_bytes.decode("utf-8-sig")
    except UnicodeError as error:
        raise InputError("MVR scene must be UTF-8 XML") from error
    header = re.match(r"<\?xml\s+[^?]*\bencoding\s*=\s*['\"]([^'\"]+)['\"]", xml)
    if "\x00" in xml or (header and header[1].lower() != "utf-8"):
        raise InputError("MVR scene must be UTF-8 XML")
    if "<!DOCTYPE" in xml or "<!ENTITY" in xml:
        raise InputError("MVR scene must not contain DTDs or entity declarations")
    return xml


def child(node: ET.Element, tag: str, *, required: bool = False) -> ET.Element | None:
    elements = node.findall(tag)
    if len(elements) > 1 or (required and not elements):
        raise InputError(f"{node.tag}: expected {'one' if required else 'at most one'} {tag}")
    return elements[0] if elements else None


def content(node: ET.Element | None) -> str:
    if node is None:
        return ""
    if len(node):
        raise InputError(f"{node.tag}: expected text, not nested elements")
    return (node.text or "").strip()


def design_address(node: ET.Element) -> tuple[int | None, int | None]:
    addresses = child(node, "Addresses")
    if addresses is None:
        return None, None
    entries = addresses.findall("Address")
    if any(item.tag not in {"Address", "Network"} for item in addresses):
        raise InputError("Unknown MVR Addresses child")
    if not entries:
        return None, None
    if len(entries) != 1:
        raise InputError("Multiple MVR DMX breaks are outside this profile")
    entry = entries[0]
    integer(entry.get("break", "0"), 0, 65535, "MVR DMX break")
    address = content(entry)
    if "." in address:
        universe, channel = address.split(".", 1)
        return (
            integer(universe, 1, MAX_UNIVERSE, "MVR universe"),
            integer(channel, 1, 512, "MVR address"),
        )
    absolute = integer(address, 1, MAX_UNIVERSE * 512, "MVR absolute address")
    universe, offset = divmod(absolute - 1, 512)
    return universe + 1, offset + 1


def parse_mvr(data: bytes) -> dict:
    try:
        root = ET.fromstring(scene_xml(data))
    except ET.ParseError as error:
        raise InputError(f"Invalid MVR scene XML: {error}") from error
    if root.tag != "GeneralSceneDescription" or (
        root.get("verMajor"), root.get("verMinor")
    ) != ("1", "6"):
        raise InputError("Expected an unnamespaced MVR 1.6 GeneralSceneDescription")
    scene = child(root, "Scene", required=True)
    layers = child(scene, "Layers", required=True)
    aux = child(scene, "AUXData")
    positions = {}
    for position in aux.findall("Position") if aux is not None else ():
        key = uuid_value(position.get("uuid", ""), "MVR position")
        if key in positions:
            raise InputError(f"Duplicate MVR position UUID: {key}")
        positions[key] = text_value(position.get("name", ""), "MVR position name")

    fixtures = []
    recognized = set()
    stack = []
    for layer in reversed(layers):
        if layer.tag != "Layer":
            raise InputError("MVR Layers contains a non-Layer child")
        layer_id = uuid_value(layer.get("uuid", ""), "MVR layer")
        layer_name = text_value(layer.get("name", ""), "MVR layer name")
        children = child(layer, "ChildList")
        if children is not None:
            stack.extend((item, layer_id, layer_name, 1) for item in reversed(children))
    while stack:
        node, layer_id, layer_name, depth = stack.pop()
        if depth > 32 or node.tag not in SCENE_OBJECTS:
            raise InputError("Unsupported MVR scene object or nesting beyond 32 levels")
        if node.get("multipatch"):
            raise InputError("MVR multipatch links are outside this profile")
        if node.tag == "Fixture":
            if len(fixtures) >= MAX_FIXTURES:
                raise InputError("MVR fixture limit exceeded")
            recognized.add(node)
            position_ref = content(child(node, "Position"))
            position_id = uuid_value(position_ref, "MVR fixture position") if position_ref else ""
            if position_id and position_id not in positions:
                raise InputError(f"Unknown MVR position UUID: {position_id}")
            universe, address = design_address(node)
            fixtures.append({
                "record": len(fixtures) + 1,
                "uuid": uuid_value(node.get("uuid", ""), "MVR fixture"),
                "name": text_value(node.get("name", ""), "MVR fixture name"),
                "layer_uuid": layer_id,
                "layer": layer_name,
                "position_uuid": position_id,
                "position": positions.get(position_id, ""),
                "universe": universe,
                "address": address,
            })
        elif child(node, "Addresses") is not None:
            if design_address(node)[0] is not None:
                raise InputError("DMX addresses on non-Fixture scene objects are unsupported")
        children = child(node, "ChildList")
        if children is not None:
            stack.extend((item, layer_id, layer_name, depth + 1) for item in reversed(children))
    if any(node not in recognized for node in scene.iter("Fixture")):
        raise InputError("MVR contains fixtures outside the supported scene hierarchy")
    if not fixtures:
        raise InputError("MVR scene must include at least one fixture")
    return {"mvr_version": "1.6", "fixtures": fixtures}
