"""Line-preserving reader for the GEDCOM 7 media migration profile."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass

LINE = re.compile(r"(0|[1-9][0-9]*) (?:(@[A-Z0-9_]+@) )?([A-Z][A-Z0-9_]*|_[A-Z0-9_]+)(?: (.*))?")
XREF = re.compile(r"@[A-Z0-9_]+@")
BANNED = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ufffe\uffff]")
VERSION = re.compile(r"7\.0(?:\.[0-9]+)?")

@dataclass(frozen=True)
class Line:
    index: int
    level: int
    xref: str | None
    tag: str
    value: str | None
    prefix: str
    ancestor_indices: tuple[int, ...]

    @property
    def number(self):
        return self.index + 1


class Gedcom:
    def __init__(self, raw: bytes):
        if raw.startswith(b"PK\x03\x04"):
            raise ValueError("GEDZIP containers are outside this profile")
        self.bom = raw.startswith(b"\xef\xbb\xbf")
        text = raw.decode("utf-8-sig")
        if BANNED.search(text):
            raise ValueError("GEDCOM contains prohibited control characters")
        self.physical = re.findall(r"([^\r\n]*)(\r\n|\r|\n|$)", text)
        self.physical.pop()  # Regex produces one empty match at end of input.
        self.lines = []
        self.slots = {}
        self.links = defaultdict(list)
        self.void_links = []
        self._read_lines()
        self._index_media()

    def _read_lines(self):
        stack = []
        identifiers = set()
        for index, (text, _) in enumerate(self.physical):
            match = LINE.fullmatch(text)
            if match is None:
                raise ValueError(f"Unsupported GEDCOM line syntax at line {index + 1}")
            level_text, xref, tag, value = match.groups()
            level = int(level_text)
            if level > len(stack) or (level and xref):
                raise ValueError(f"Invalid GEDCOM hierarchy at line {index + 1}")
            if xref and (xref == "@VOID@" or xref in identifiers):
                raise ValueError(f"Invalid or duplicate cross-reference at line {index + 1}")
            if xref:
                identifiers.add(xref)
            del stack[level:]
            prefix = text if value is None else text[:match.start(4) - 1]
            self.lines.append(Line(index, level, xref, tag, value, prefix, tuple(stack)))
            stack.append(index)
        roots = [line for line in self.lines if line.level == 0]
        if (
            len(roots) < 2 or roots[0].tag != "HEAD" or roots[-1].tag != "TRLR"
            or roots[-1].index != len(self.lines) - 1
            or roots[0].value is not None or roots[-1].value is not None
            or roots[0].xref or roots[-1].xref
            or any(line.tag in {"HEAD", "TRLR"} for line in roots[1:-1])
        ):
            raise ValueError("Expected one GEDCOM HEAD and one final TRLR")
        headers = [
            line for line in self.lines
            if line.ancestor_indices == (0,) and line.tag == "GEDC"
        ]
        versions = [
            line.value for line in self.lines
            if len(headers) == 1 and line.tag == "VERS"
            and line.ancestor_indices == (0, headers[0].index)
        ]
        if len(versions) != 1 or not VERSION.fullmatch(versions[0] or ""):
            raise ValueError("Expected a GEDCOM 7.0 UTF-8 text document")
        self.version = versions[0]

    def _index_media(self):
        records = {}
        counts = Counter()
        file_indices = {}
        media_indices = set()
        for line in self.lines:
            if line.tag == "OBJE" and not line.level:
                if not line.xref or line.value is not None:
                    raise ValueError(f"Expected an OBJE record identifier at line {line.number}")
                records[line.xref] = line.number
            elif line.tag == "OBJE":
                link = self._context(line)
                if line.value == "@VOID@":
                    self.void_links.append(link)
                elif XREF.fullmatch(line.value or ""):
                    self.links[line.value].append(link)
                else:
                    raise ValueError(f"Unsupported OBJE link at line {line.number}")
            if not line.level:
                continue
            parent = self.lines[line.ancestor_indices[-1]]
            if line.tag == "FILE" and parent.tag == "OBJE" and parent.level == 0:
                counts[parent.xref] += 1
                file_id = f"{parent.xref}/FILE[{counts[parent.xref]}]"
                self.slots[file_id] = line
                file_indices[line.index] = file_id
                media_indices.add(line.index)
            elif line.tag == "TRAN" and line.level == 2 and parent.index in file_indices:
                file_id = file_indices[parent.index]
                counts[file_id] += 1
                self.slots[f"{file_id}/TRAN[{counts[file_id]}]"] = line
                media_indices.add(line.index)
            elif line.tag == "CONT" and parent.index in media_indices:
                raise ValueError(f"Multiline FilePath is unsupported at line {line.number}")
        for ref, number in records.items():
            if not counts[ref]:
                raise ValueError(f"OBJE record has no FILE at line {number}")
        self.dangling_links = [
            {"obje": ref, **link} for ref, links in self.links.items()
            if ref not in records for link in links
        ]
        if any(line.value is None or line.value == "" for line in self.slots.values()):
            raise ValueError("OBJE FILE and TRAN must have a path payload")

    def _context(self, line):
        ancestors = [self.lines[index] for index in line.ancestor_indices]
        root = ancestors[0]
        return {
            "record": root.xref,
            "record_type": root.tag,
            "path": [node.tag for node in ancestors] + [line.tag],
            "line": line.number,
        }

    def attachments(self, file_id):
        return self.links.get(file_id.split("/", 1)[0], [])

    def skeleton(self):
        """Structure and every payload other than the managed FilePath slots."""
        indices = {line.index for line in self.slots.values()}
        return [
            line.prefix if line.index in indices else self.physical[line.index][0]
            for line in self.lines
        ]

    def render(self, replacements):
        physical = self.physical.copy()
        for file_id, value in replacements.items():
            line = self.slots[file_id]
            physical[line.index] = (f"{line.prefix} {value}", physical[line.index][1])
        body = "".join(text + newline for text, newline in physical)
        return body.encode("utf-8-sig" if self.bom else "utf-8")
