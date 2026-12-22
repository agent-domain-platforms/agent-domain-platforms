# SPDX-License-Identifier: Apache-2.0
"""Lossless editing for the declared four- and eight-shaft WIF 1.1 profiles.

The byte-span parser and run validator reuse the project's earlier validation
implementation. All external indices are one-based except float records, whose
thread and start fields are zero-based. No third-party runtime is required.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
from itertools import product
import re


PROFILE_VERSION = 'preserving-4shaft-v0.1'
PROFILES = {4: PROFILE_VERSION, 8: 'preserving-8shaft-v0.1'}
DIRECT_TIE_PREVIEW_PROFILE = 'preview-4shaft-direct-tie-v0.1'
MAX_SEARCH_PICKS = 3
MAX_TREADLE_CHOICES = 4
MAX_INPUT_BYTES = 1024 * 1024
TRUE = {'true', 'on', 'yes', '1'}
FALSE = {'false', 'off', 'no', '0'}
DECIMAL = re.compile(r'[0-9]+')
STRUCTURAL = {
    'WEAVING', 'WARP', 'WEFT', 'COLOR PALETTE', 'COLOR TABLE', 'THREADING',
    'TIEUP', 'TREADLING', 'WARP COLORS', 'WEFT COLORS',
}
INDEXED = {
    'THREADING', 'TIEUP', 'TREADLING', 'COLOR TABLE', 'WARP COLORS',
    'WEFT COLORS', 'WARP SPACING', 'WEFT SPACING', 'WARP THICKNESS',
    'WEFT THICKNESS', 'NOTES',
}
KEY_VALUE = STRUCTURAL | INDEXED | {'WIF', 'CONTENTS', 'TEXT', 'LIFTPLAN', 'TRANSLATIONS'}
NUMERIC_SECTIONS = INDEXED - {'NOTES'}
NUMERIC_FIELDS = {
    'WEAVING': {'shafts', 'treadles', 'rising shed'},
    'WARP': {'threads', 'color', 'spacing', 'thickness'},
    'WEFT': {'threads', 'color', 'spacing', 'thickness'},
    'COLOR PALETTE': {'entries', 'range'},
}
INTERPRETED = {
    'WIF': {'version', 'date', 'developers', 'source program', 'source version'},
    'WEAVING': {'shafts', 'treadles', 'rising shed'},
    'WARP': {'threads', 'color'},
    'WEFT': {'threads', 'color'},
    'COLOR PALETTE': {'form', 'range', 'entries'},
}


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class Rejected(ValueError):
    def __init__(self, code: str, kind: str = 'invalid', **details):
        self.code = code
        self.kind = kind
        self.details = details
        super().__init__(code)

    def as_dict(self) -> dict:
        return {'code': self.code, 'kind': self.kind, 'details': self.details}


@dataclass(frozen=True)
class Entry:
    section: str
    key: str
    value: str
    start: int
    end: int
    line: int


@dataclass(frozen=True)
class Document:
    raw: bytes
    sections: tuple[str, ...]
    entries: tuple[Entry, ...]
    opaque_lines: tuple[int, ...]

    def fields(self) -> dict[str, dict[str, str]]:
        fields = {section: {} for section in self.sections}
        for entry in self.entries:
            fields[entry.section][entry.key] = entry.value
        return fields


@dataclass(frozen=True)
class Domain:
    shafts: int
    treadles: int
    ends: int
    picks: int
    rising: bool
    threading: tuple[int, ...]
    tieup: tuple[tuple[int, ...], ...]
    treadling: tuple[int, ...]
    palette: tuple[tuple[int, int, int], ...]
    warp_colors: tuple[int, ...]
    weft_colors: tuple[int, ...]

    @property
    def profile(self) -> str:
        return PROFILES[self.shafts]


@dataclass(frozen=True)
class Loaded:
    document: Document
    domain: Domain
    diagnostics: tuple[dict, ...]


@dataclass(frozen=True)
class _DirectTieDraft:
    threading: tuple[int, ...]
    tieup: tuple[tuple[int, ...], ...]
    treadling: tuple[tuple[int, ...], ...]


def parse_document(raw: bytes) -> Document:
    if not isinstance(raw, bytes):
        raise Rejected('BYTES_REQUIRED')
    if len(raw) > MAX_INPUT_BYTES:
        raise Rejected('INPUT_SIZE_LIMIT', kind='unsupported', maximum_bytes=MAX_INPUT_BYTES)
    try:
        raw.decode('utf-8-sig')
    except UnicodeDecodeError as error:
        raise Rejected('UNSUPPORTED_ENCODING', kind='unsupported', accepted=['ASCII', 'UTF-8', 'UTF-8 BOM']) from error
    if any(octet < 32 and octet not in (9, 10, 13) for octet in raw):
        raise Rejected('CONTROL_CHARACTER')

    offset = 3 if raw.startswith(b'\xef\xbb\xbf') else 0
    section = None
    sections = {}
    entries = []
    seen = set()
    opaque = []
    aliases = []
    for number, line in enumerate(raw[offset:].splitlines(keepends=True), 1):
        line_offset = offset
        offset += len(line)
        content = line.rstrip(b'\r\n')
        stripped = content.strip(b' \t')
        if not stripped or stripped.startswith(b';'):
            continue
        if stripped.startswith(b'['):
            if not stripped.endswith(b']') or stripped.count(b'[') != 1 or stripped.count(b']') != 1:
                raise Rejected('MALFORMED_SECTION', line=number)
            section = stripped[1:-1].decode('utf-8').strip().upper()
            if not section:
                raise Rejected('EMPTY_SECTION', line=number)
            if section in sections:
                raise Rejected('DUPLICATE_SECTION', section=section, line=number)
            sections[section] = number
            continue
        if section is None:
            raise Rejected('ENTRY_OUTSIDE_SECTION', line=number)
        if b'=' not in content:
            if section in KEY_VALUE:
                raise Rejected('MALFORMED_ENTRY', section=section, line=number)
            opaque.append(number)
            continue

        left, right = content.split(b'=', 1)
        key = left.decode('utf-8').strip().lower()
        if not key:
            raise Rejected('EMPTY_KEY', line=number)
        normalized = key
        if section in INDEXED and DECIMAL.fullmatch(key):
            normalized = key.lstrip('0') or '0'
        elif section == 'CONTENTS':
            normalized = key.upper()
        identity = (section, normalized)
        if identity in seen:
            raise Rejected('DUPLICATE_KEY', section=section, key=key, line=number)
        seen.add(identity)
        if section in INDEXED and normalized != key:
            aliases.append((section, key))

        numeric = (
            section in NUMERIC_SECTIONS or section == 'CONTENTS'
            or key in NUMERIC_FIELDS.get(section, ())
        )
        semantic_right = right.split(b';', 1)[0] if numeric else right
        token = semantic_right.strip(b' \t')
        indent = len(semantic_right) - len(semantic_right.lstrip(b' \t'))
        start = line_offset + len(left) + 1 + indent
        entries.append(Entry(section, key, token.decode('utf-8'), start, start + len(token), number))

    if next(iter(sections), None) != 'WIF':
        raise Rejected('WIF_HEADER_REQUIRED')
    if aliases:
        raise Rejected('NONCANONICAL_INDEX', kind='unsupported', aliases=aliases)
    return Document(raw, tuple(sections), tuple(entries), tuple(opaque))


def _boolean(value: str, section: str, key: str) -> bool:
    if value.lower() in TRUE:
        return True
    if value.lower() in FALSE:
        return False
    raise Rejected('INVALID_BOOLEAN', section=section, key=key, value=value)


def _integer(value: str, section: str, key: str, low: int = 1, high: int = 400) -> int:
    if not DECIMAL.fullmatch(value):
        raise Rejected('INVALID_INTEGER', section=section, key=key, value=value)
    normalized = value.lstrip('0') or '0'
    # Compare the digit count before conversion to avoid Python's large-int
    # conversion limit for fields that will never be valid in this profile.
    if len(normalized) > len(str(high)):
        raise Rejected('VALUE_OUT_OF_RANGE', section=section, key=key, allowed=[low, high])
    result = int(normalized)
    if not low <= result <= high:
        raise Rejected('VALUE_OUT_OF_RANGE', section=section, key=key, value=result, allowed=[low, high])
    return result


def _dense_assignments(fields, section: str, count: int, upper: int, single: bool) -> tuple:
    values = fields.get(section, {})
    expected = {str(index) for index in range(1, count + 1)}
    if values.keys() != expected:
        raise Rejected(
            'UNSUPPORTED_SPARSE_OR_EXTRA', kind='unsupported', section=section,
            expected_index_count=count,
            missing_indices=sorted(int(index) for index in expected - values.keys()),
            unexpected_key_count=len(values.keys() - expected),
        )
    assignments = []
    for index in range(1, count + 1):
        parts = values[str(index)].split(',')
        if single and len(parts) != 1:
            raise Rejected('UNSUPPORTED_MULTI_ASSIGNMENT', kind='unsupported', section=section, index=index)
        numbers = tuple(_integer(part.strip(), section, str(index), 1, upper) for part in parts)
        if len(set(numbers)) != len(numbers):
            raise Rejected('DUPLICATE_ASSIGNMENT', section=section, index=index)
        assignments.append(numbers[0] if single else numbers)
    return tuple(assignments)


def load(raw: bytes) -> Loaded:
    """Read a supported byte-preserving WIF document into an immutable draft."""
    return _load(raw, direct_tie_preview=False)


def _load(raw: bytes, *, direct_tie_preview: bool) -> Loaded | _DirectTieDraft:
    document = parse_document(raw)
    fields = document.fields()
    diagnostics = []

    def required(section: str, key: str) -> str:
        if key not in fields.get(section, {}):
            raise Rejected('MISSING_FIELD', section=section, key=key)
        return fields[section][key]

    if required('WIF', 'version') != '1.1':
        raise Rejected('UNSUPPORTED_VERSION', kind='unsupported')
    for key in ('date', 'developers', 'source program'):
        required('WIF', key)
    if 'TRANSLATIONS' in fields:
        raise Rejected('UNSUPPORTED_TRANSLATIONS', kind='unsupported')
    if 'LIFTPLAN' in fields:
        raise Rejected('UNSUPPORTED_LIFTPLAN_OR_DUAL', kind='unsupported')

    shafts = _integer(required('WEAVING', 'shafts'), 'WEAVING', 'shafts', 1, 32)
    if shafts not in PROFILES:
        raise Rejected('UNSUPPORTED_SHAFT_COUNT', kind='unsupported', actual=shafts, allowed=list(PROFILES))
    treadles = _integer(required('WEAVING', 'treadles'), 'WEAVING', 'treadles', 1, 8)
    ends = _integer(required('WARP', 'threads'), 'WARP', 'threads')
    picks = _integer(required('WEFT', 'threads'), 'WEFT', 'threads')
    rising = _boolean(required('WEAVING', 'rising shed'), 'WEAVING', 'rising shed')

    if 'CONTENTS' not in fields:
        raise Rejected('MISSING_CONTENTS')
    declarations = {key.upper(): _boolean(value, 'CONTENTS', key) for key, value in fields['CONTENTS'].items()}
    actual = set(fields) - {'WIF', 'CONTENTS'}
    conflicts = [
        {'section': section, 'declared': declarations.get(section), 'present': section in actual}
        for section in sorted(actual | declarations.keys())
        if declarations.get(section, False) != (section in actual)
    ]
    if conflicts:
        raise Rejected('CONTENTS_MISMATCH', conflicts=conflicts)

    form = fields.get('COLOR PALETTE', {}).get('form')
    if form is not None and form.upper() != 'RGB':
        raise Rejected('UNSUPPORTED_LEGACY_COLOR_FORM', kind='unsupported')
    bounds = [token.strip(' \t') for token in required('COLOR PALETTE', 'range').split(',')]
    if bounds != ['0', '255']:
        raise Rejected('UNSUPPORTED_COLOR_RANGE', kind='unsupported')
    entries = _integer(required('COLOR PALETTE', 'entries'), 'COLOR PALETTE', 'entries', 1, 256)
    table = fields.get('COLOR TABLE', {})
    if set(table) != {str(index) for index in range(1, entries + 1)}:
        raise Rejected('UNSUPPORTED_COLOR_TABLE', kind='unsupported')
    palette = []
    for index in range(1, entries + 1):
        key = str(index)
        parts = table[key].split(',')
        if len(parts) != 3:
            raise Rejected('INVALID_RGB', index=index)
        palette.append(tuple(_integer(part.strip(), 'COLOR TABLE', key, 0, 255) for part in parts))

    def colors(section: str, count: int) -> tuple[int, ...]:
        default_token = fields[section].get('color')
        default = _integer(default_token, section, 'color', 1, entries) if default_token is not None else None
        name = section + ' COLORS'
        mapping = fields.get(name, {})
        if not set(mapping) <= {str(index) for index in range(1, count + 1)}:
            raise Rejected('INVALID_COLOR_INDEX', section=section)
        if len(mapping) < count:
            if default is None:
                raise Rejected('MISSING_FIELD', section=section, key='color')
            diagnostics.append({'code': 'DEFAULT_COLOR_USED', 'section': section, 'default': default})
        return tuple(
            _integer(mapping.get(str(index), str(default)), name, str(index), 1, entries)
            for index in range(1, count + 1)
        )

    if direct_tie_preview and (shafts != 4 or treadles != 4 or not rising):
        raise Rejected('UNSUPPORTED_DIRECT_TIE_PROFILE', kind='unsupported',
                       shafts=shafts, treadles=treadles, rising_shed=rising)
    threading = _dense_assignments(fields, 'THREADING', ends, shafts, True)
    tieup = _dense_assignments(fields, 'TIEUP', treadles, shafts, False)
    if direct_tie_preview and set(tieup) != {(shaft,) for shaft in range(1, 5)}:
        raise Rejected('UNSUPPORTED_DIRECT_TIEUP', kind='unsupported',
                       reason='Each treadle must lift exactly one distinct shaft.')
    treadling = _dense_assignments(fields, 'TREADLING', picks, treadles, not direct_tie_preview)
    warp_colors, weft_colors = colors('WARP', ends), colors('WEFT', picks)
    if direct_tie_preview:
        return _DirectTieDraft(threading, tieup, treadling)
    domain = Domain(shafts, treadles, ends, picks, rising, threading, tieup,
                    treadling, tuple(palette), warp_colors, weft_colors)
    opaque_sections = [section for section in fields if section not in STRUCTURAL | {'WIF', 'CONTENTS'}]
    opaque_fields = [
        {'section': section, 'key': key}
        for section, values in fields.items() for key in values
        if section in opaque_sections or (section in INTERPRETED and key not in INTERPRETED[section])
    ]
    diagnostics.append({
        'code': 'OPAQUE_DATA_PRESERVED', 'sections': opaque_sections, 'fields': opaque_fields,
        'opaque_lines': list(document.opaque_lines),
        'meaning': 'Non-edited fields are retained without asserting manufacturing validity.',
    })
    if form is None:
        diagnostics.append({'code': 'OBSOLETE_FORM_OMITTED', 'basis': 'WIF 1.1 does not require obsolete Form'})
    return Loaded(document, domain, tuple(diagnostics))


def drawdown(domain: Domain) -> list[list[int]]:
    """Return picks × ends; 1 is warp on the face and 0 is weft on the face.

    This restricted, single-assignment formula implements the interlacement
    semantics exercised against Weave Generator 1.0.0 (CC0-1.0, source commit
    391fd1e962642045432e129e28a665b62355117f) in the earlier validation. Its
    general NumPy engine and serializer are not included.
    """
    rows = _treadle_rows(domain)
    return [rows[treadle - 1].copy() for treadle in domain.treadling]


def _treadle_rows(domain: Domain) -> list[list[int]]:
    return [
        [int((shaft in moved) == domain.rising) for shaft in domain.threading]
        for moved in map(set, domain.tieup)
    ]


def _line_runs(line, periodic):
    size = len(line)
    if periodic and all(value == line[0] for value in line):
        yield 0, None
        return
    for start, value in enumerate(line):
        if (periodic or start > 0) and value == line[start - 1]:
            continue
        length = 1
        while length < size and (periodic or start + length < size):
            if line[(start + length) % size] != value:
                break
            length += 1
        yield start, length


def _run_record(kind, thread, line, start, length):
    face_value = 1 if kind == 'warp' else 0
    return {
        'kind': kind, 'side': 'face' if line[start] == face_value else 'back',
        'thread': thread, 'start': start, 'length': length,
        'wraps': length is None or start + length > len(line), 'unbound': length is None,
    }


def float_runs(matrix, periodic_ends: bool = False, periodic_picks: bool = False) -> list[dict]:
    """List face/back runs for each warp and weft using zero-based coordinates."""
    if type(periodic_ends) is not bool or type(periodic_picks) is not bool:
        raise Rejected('INVALID_REPEAT_POLICY')
    if not matrix or not matrix[0] or any(len(row) != len(matrix[0]) for row in matrix):
        raise Rejected('INVALID_DRAWDOWN', reason='nonempty rectangular matrix required')
    if any(type(value) not in (int, bool) or value not in (0, 1) for row in matrix for value in row):
        raise Rejected('INVALID_DRAWDOWN', reason='binary cells required')

    directions = (('warp', zip(*matrix), periodic_picks), ('weft', matrix, periodic_ends))
    return [
        _run_record(kind, thread, line, start, length)
        for kind, lines, periodic in directions
        for thread, line in enumerate(lines)
        for start, length in _line_runs(line, periodic)
    ]


def _compare_direct_tie_lifts(expected, actual: list[list[int]]) -> dict:
    if not isinstance(expected, list) or len(expected) != len(actual):
        raise Rejected('INVALID_EXPECTED_LIFTS', expected_pick_count=len(actual))
    mismatches = []
    for pick, (requested, lifted) in enumerate(zip(expected, actual), 1):
        if (not isinstance(requested, list) or not 1 <= len(requested) <= 4
                or any(type(shaft) is not int or not 1 <= shaft <= 4 for shaft in requested)
                or len(set(requested)) != len(requested)):
            raise Rejected('INVALID_EXPECTED_LIFTS', pick=pick,
                           reason='Each row must contain one to four distinct shaft numbers from 1 through 4.')
        reference = sorted(requested)
        if reference != lifted:
            mismatches.append({'pick': pick, 'expected_shafts': reference, 'actual_shafts': lifted})
    return {'matches': not mismatches, 'mismatches': mismatches}


def preview_direct_tie(
    raw: bytes,
    *,
    periodic_ends: bool = False,
    periodic_picks: bool = False,
    max_float: int | None = None,
    expected_lifts: list[list[int]] | None = None,
) -> dict:
    """Analyze simultaneous treadles on an explicit four-shaft direct tie-up."""
    if max_float is not None and (type(max_float) is not int or max_float < 1):
        raise Rejected('INVALID_FLOAT_LIMIT')
    draft = _load(raw, direct_tie_preview=True)
    active = [sorted(draft.tieup[treadle - 1][0] for treadle in row) for row in draft.treadling]
    matrix = [[int(shaft in lifted) for shaft in draft.threading] for lifted in active]
    comparison = None if expected_lifts is None else _compare_direct_tie_lifts(expected_lifts, active)
    runs = float_runs(matrix, periodic_ends, periodic_picks)
    violations = (
        [run for run in runs if run['unbound'] or run['length'] > max_float]
        if max_float is not None else []
    )
    return {
        'profile': DIRECT_TIE_PREVIEW_PROFILE,
        'input_sha256': sha(raw),
        'picks': [
            {'pick': pick, 'treadles': sorted(treadles), 'active_shafts': lifted}
            for pick, (treadles, lifted) in enumerate(zip(draft.treadling, active), 1)
        ],
        'drawdown': matrix,
        'liftplan_comparison': comparison,
        'float_audit': {
            'policy': {'periodic_ends': periodic_ends, 'periodic_picks': periodic_picks,
                       'max_float': max_float},
            'index_base': 0,
            'max_bounded_length': max((run['length'] for run in runs if not run['unbound']), default=None),
            'unbound_run_count': sum(run['unbound'] for run in runs),
            'boundary_runs': [run for run in runs if run['wraps']],
            'violations': violations,
            'passed': None if max_float is None else not violations,
        },
        'manufacturing_validation': 'NOT_PERFORMED',
    }


def _search_result(matrix, policy, line_cache):
    """Return the longest run or the first violation. Identical lanes share work."""
    longest = 0
    directions = (('warp', zip(*matrix), policy['periodic_picks']), ('weft', matrix, policy['periodic_ends']))
    for kind, lines, periodic in directions:
        for thread, line in enumerate(lines):
            cache_key = (tuple(line), periodic)
            if cache_key not in line_cache:
                maximum = 0
                violation = None
                for start, length in _line_runs(line, periodic):
                    if length is None or length > policy['max_float']:
                        violation = start, length
                        break
                    maximum = max(maximum, length)
                line_cache[cache_key] = maximum, violation
            maximum, violation = line_cache[cache_key]
            if violation is not None:
                return {'first_violation': _run_record(kind, thread, line, *violation)}
            longest = max(longest, maximum)
    return {'longest_float': longest}


def _protected_ends(domain: Domain, protected: tuple[tuple[int, int], ...]) -> dict[int, list[int]]:
    by_pick = {}
    for pick, end in sorted(protected):
        if type(pick) is not int or type(end) is not int or not (1 <= pick <= domain.picks and 1 <= end <= domain.ends):
            raise Rejected('INVALID_PROTECTED_CROSSING', pick=pick, end=end,
                           max_pick=domain.picks, max_end=domain.ends)
        ends = by_pick.setdefault(pick, [])
        if ends and ends[-1] == end:
            raise Rejected('DUPLICATE_PROTECTED_CROSSING', pick=pick, end=end)
        ends.append(end)
    return by_pick


def search_treadling(domain: Domain, choices: dict[int, list[int]], policy: dict, *,
                     protected: tuple[tuple[int, int], ...] = ()) -> dict:
    """Exhaustively rank allowed treadling choices without editing any WIF bytes."""
    if not 1 <= len(choices) <= MAX_SEARCH_PICKS:
        raise Rejected('INVALID_SEARCH_SIZE', max_picks=MAX_SEARCH_PICKS)
    if policy['max_float'] < 1:
        raise Rejected('INVALID_FLOAT_LIMIT')
    picks = sorted(choices)
    for pick in picks:
        if not 1 <= pick <= domain.picks:
            raise Rejected('INVALID_PICK', pick=pick, allowed=[1, domain.picks])
        options = choices[pick]
        if not 1 <= len(options) <= MAX_TREADLE_CHOICES or len(set(options)) != len(options):
            raise Rejected('INVALID_TREADLE_CHOICES', pick=pick, maximum=MAX_TREADLE_CHOICES)
        for treadle in options:
            if not 1 <= treadle <= domain.treadles:
                raise Rejected('INVALID_TREADLE', pick=pick, treadle=treadle, allowed=[1, domain.treadles])

    protected_ends = _protected_ends(domain, protected)
    rows = _treadle_rows(domain)
    base = [rows[treadle - 1] for treadle in domain.treadling]
    passing = []
    rejected = []
    line_cache = {}
    for assignments in product(*(sorted(choices[pick]) for pick in picks)):
        edits = {pick: treadle for pick, treadle in zip(picks, assignments) if domain.treadling[pick - 1] != treadle}
        matrix = base.copy()
        changed_cells = 0
        changed_crossings = []
        for pick, treadle in edits.items():
            row = rows[treadle - 1]
            original_row = base[pick - 1]
            changed_cells += sum(old != new for old, new in zip(original_row, row))
            changed_crossings.extend(
                {'pick': pick, 'end': end, 'before': original_row[end - 1], 'after': row[end - 1]}
                for end in protected_ends.get(pick, ()) if original_row[end - 1] != row[end - 1]
            )
            matrix[pick - 1] = row
        if changed_crossings:
            rejected.append({'edits': edits, 'reason': 'protected_crossing_changed', 'crossings': changed_crossings})
            continue
        outcome = _search_result(matrix, policy, line_cache)
        if 'first_violation' in outcome:
            rejected.append({'edits': edits, **outcome})
        else:
            passing.append({'edits': edits, 'changed_picks': len(edits), 'changed_cells': changed_cells, **outcome})
    # Python's stable sort retains lexicographic full assignments for ties.
    passing.sort(key=lambda item: (item['changed_picks'], item['changed_cells']))
    return {'evaluated': len(passing) + len(rejected), 'passing': passing, 'rejected': rejected, 'index_base': 0}


def edit(
    loaded: Loaded,
    edits: dict[int, int],
    *,
    expected_sha256: str,
    max_float: int | None = None,
    periodic_ends: bool = False,
    periodic_picks: bool = False,
) -> tuple[bytes, dict]:
    """Replace only genuinely changed treadling tokens and return a candidate."""
    return _edit_assignments(
        loaded, 'TREADLING', edits, expected_sha256=expected_sha256,
        max_float=max_float, periodic_ends=periodic_ends, periodic_picks=periodic_picks,
    )


def rethread(loaded: Loaded, end: int, shaft: int, *, expected_sha256: str) -> tuple[bytes, dict]:
    """Reassign one existing warp end to a shaft, preserving all other bytes."""
    if type(end) is not int:
        raise Rejected('INVALID_END', end=end, allowed=[1, loaded.domain.ends])
    return _edit_assignments(loaded, 'THREADING', {end: shaft}, expected_sha256=expected_sha256)


def compare_edits(loaded: Loaded, exported: bytes, allowed_edits: list[dict]) -> dict:
    """Compare the output with the original after exactly the requested edits."""
    by_section = {'THREADING': {}, 'TREADLING': {}}
    if not isinstance(allowed_edits, list):
        raise Rejected('INVALID_ALLOWED_EDITS')
    for rule_number, rule in enumerate(allowed_edits, 1):
        if (not isinstance(rule, dict) or rule.keys() != {'section', 'index', 'value'}
                or not isinstance(rule['section'], str) or rule['section'] not in by_section
                or type(rule['index']) is not int or type(rule['value']) is not int):
            raise Rejected('INVALID_ALLOWED_EDITS', rule=rule_number)
        section, index, value = rule['section'], rule['index'], rule['value']
        if index in by_section[section]:
            raise Rejected('DUPLICATE_EDIT', section=section, index=index)
        by_section[section][index] = value

    changes = []
    for section, edits in by_section.items():
        _, section_changes = _assignment_changes(loaded.domain, section, edits)
        changes.extend(section_changes)
    expected = _render_assignment_changes(loaded.document, changes)
    matches = expected == exported
    return {
        'matches': matches, 'profile': loaded.domain.profile, 'changes': changes,
        'original_sha256': sha(loaded.document.raw), 'expected_sha256': sha(expected),
        'exported_sha256': sha(exported),
        'first_mismatch': None if matches else _first_mismatch(expected, exported),
    }


def _first_mismatch(expected: bytes, exported: bytes) -> dict:
    offset = next((index for index, (before, after) in enumerate(zip(expected, exported)) if before != after),
                  min(len(expected), len(exported)))
    line = 1
    line_start = 0
    for boundary in re.finditer(rb'\r\n|\r|\n', expected):
        if boundary.end() > offset:
            break
        line += 1
        line_start = boundary.end()
    return {
        'byte_offset': offset, 'line': line, 'byte_column': offset - line_start + 1,
        'expected_byte': expected[offset] if offset < len(expected) else None,
        'exported_byte': exported[offset] if offset < len(exported) else None,
        'coordinate_basis': 'expected_export',
    }


def _edit_assignments(
    loaded: Loaded,
    section: str,
    edits: dict[int, int],
    *,
    expected_sha256: str,
    max_float: int | None = None,
    periodic_ends: bool = False,
    periodic_picks: bool = False,
) -> tuple[bytes, dict]:
    original_bytes = loaded.document.raw
    original_hash = sha(original_bytes)
    if expected_sha256 != original_hash:
        raise Rejected('STALE_REVISION')
    if not isinstance(edits, dict):
        raise Rejected('INVALID_EDIT_OBJECT')
    if max_float is not None and (type(max_float) is not int or max_float < 1):
        raise Rejected('INVALID_FLOAT_LIMIT')
    if type(periodic_ends) is not bool or type(periodic_picks) is not bool:
        raise Rejected('INVALID_REPEAT_POLICY')

    original = loaded.domain
    expected_domain, changes = _assignment_changes(original, section, edits)
    candidate_bytes = _render_assignment_changes(loaded.document, changes)
    candidate = load(candidate_bytes)
    if candidate.domain != expected_domain:
        raise Rejected('EXPORT_DOMAIN_MISMATCH')

    before = drawdown(original)
    after = drawdown(candidate.domain)
    runs = float_runs(after, periodic_ends, periodic_picks)
    policy = {'max_float': max_float, 'periodic_ends': periodic_ends, 'periodic_picks': periodic_picks}
    if max_float is not None:
        violations = [run for run in runs if run['unbound'] or run['length'] > max_float]
        if violations:
            raise Rejected('FLOAT_LIMIT_EXCEEDED', violations=violations, index_base=0, policy=policy)

    changed_cells = [
        {'pick': pick + 1, 'end': end + 1, 'before': old, 'after': new}
        for pick, (before_row, after_row) in enumerate(zip(before, after))
        for end, (old, new) in enumerate(zip(before_row, after_row))
        if old != new
    ]
    return candidate_bytes, {
        'status': 'EDITED' if changes else 'NO_OP', 'profile': loaded.domain.profile,
        'before_sha256': original_hash, 'after_sha256': sha(candidate_bytes),
        'edits': {change['index']: change['after'] for change in changes},
        'changes': changes, 'changed_cells': changed_cells, 'float_runs': runs,
        'float_coordinates': '0-based', 'policy': policy, 'manufacturing_validation': 'NOT_PERFORMED',
    }


def _assignment_changes(original: Domain, section: str, edits: dict[int, int]) -> tuple[Domain, list[dict]]:
    if section == 'THREADING':
        field = 'threading'
        index_name, value_name = 'end', 'shaft'
        index_limit, value_limit = original.ends, original.shafts
    else:
        field = 'treadling'
        index_name, value_name = 'pick', 'treadle'
        index_limit, value_limit = original.picks, original.treadles

    before_assignments = getattr(original, field)
    assignments = list(before_assignments)
    for index, value in edits.items():
        if type(index) is not int or not 1 <= index <= index_limit:
            raise Rejected('INVALID_' + index_name.upper(), allowed=[1, index_limit], **{index_name: index})
        if type(value) is not int or not 1 <= value <= value_limit:
            raise Rejected('INVALID_' + value_name.upper(), allowed=[1, value_limit], **{index_name: index, value_name: value})
        assignments[index - 1] = value
    changes = [
        {'section': section, 'index': index, 'before': before_assignments[index - 1], 'after': value}
        for index, value in sorted(edits.items()) if value != before_assignments[index - 1]
    ]
    return replace(original, **{field: tuple(assignments)}), changes


def _render_assignment_changes(document: Document, changes: list[dict]) -> bytes:
    tokens = {(change['section'], str(change['index'])): str(change['after']).encode('ascii') for change in changes}
    chunks = []
    previous = 0
    for entry in document.entries:
        token = tokens.get((entry.section, entry.key))
        if token is None:
            continue
        chunks.append(document.raw[previous:entry.start])
        chunks.append(token)
        previous = entry.end
    chunks.append(document.raw[previous:])
    return b''.join(chunks)
