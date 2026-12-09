// Independent test oracle. No production code, FreeSewing, or geometry package imports.
// Restricted to the declared Sandy profile. Numerical budgets are not sewing tolerances.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createHash } from 'node:crypto';

const number = '[-+]?(?:\\d+\\.?\\d*|\\.\\d+)(?:[eE][-+]?\\d+)?';
const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const near = (actual, expected, tolerance, label) => {
  assert.ok(Number.isFinite(actual), `${label}: nonfinite result`);
  assert.ok(Math.abs(actual - expected) <= tolerance,
    `${label}: observed ${actual}, expected ${expected} +/- ${tolerance}`);
};

function entities(text) {
  return text.replace(/&([^;]*);|&/g, (all, name) => {
    assert.ok(name, 'Invalid XML entity');
    const named = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'" };
    if (Object.hasOwn(named, name)) return named[name];
    assert.match(name, /^#(?:[0-9]+|x[0-9a-fA-F]+)$/, 'Unknown XML entity');
    const value = name[1] === 'x' ? parseInt(name.slice(2), 16) : Number(name.slice(1));
    assert.ok(value > 0 && value <= 0x10ffff && !(value >= 0xd800 && value <= 0xdfff), 'Invalid XML codepoint');
    return String.fromCodePoint(value);
  });
}

// Small, strict XML subset reader for this exported profile; not a general XML parser.
// Checks all element nesting and quoted attributes, skips comments/CDATA/PI, rejects DTDs.
export function parseSvgXml(xml) {
  assert.ok(typeof xml === 'string' && xml.length > 0, 'SVG must contain XML');
  const document = { children: [] };
  const stack = [document];
  let i = 0;
  while (i < xml.length) {
    if (xml[i] !== '<') {
      const end = xml.indexOf('<', i);
      const text = xml.slice(i, end < 0 ? xml.length : end);
      entities(text);
      if (stack.length === 1) assert.equal(text.trim(), '', 'Text outside XML root');
      i = end < 0 ? xml.length : end;
      continue;
    }
    const special = xml.startsWith('<!--', i) ? ['-->', 4]
      : xml.startsWith('<![CDATA[', i) ? [']]>', 9]
        : xml.startsWith('<?', i) ? ['?>', 2] : null;
    if (special) {
      if (special[1] === 9) assert.ok(stack.length > 1, 'CDATA outside root');
      const end = xml.indexOf(special[0], i + special[1]);
      assert.ok(end >= 0, 'Unterminated XML section');
      i = end + special[0].length;
      continue;
    }
    assert.notEqual(xml[i + 1], '!', 'DOCTYPE/declarations are outside the supported export profile');
    let end = i + 1;
    let quote = null;
    for (; end < xml.length; end++) {
      const ch = xml[end];
      if (quote) { if (ch === quote) quote = null; }
      else if (ch === '"' || ch === "'") quote = ch;
      else if (ch === '>') break;
    }
    assert.ok(end < xml.length && !quote, 'Unterminated XML tag');
    let tag = xml.slice(i + 1, end).trim();
    i = end + 1;
    if (tag.startsWith('/')) {
      assert.ok(stack.length > 1, 'Unexpected closing element');
      assert.equal(stack.pop().name, tag.slice(1).trim(), 'XML nesting mismatch');
      continue;
    }
    const selfClosing = tag.endsWith('/');
    if (selfClosing) tag = tag.slice(0, -1).trimEnd();
    const name = tag.match(/^[A-Za-z_][\w:.-]*/)?.[0];
    assert.ok(name, 'Invalid XML element name');
    const attrs = {};
    let tail = tag.slice(name.length);
    while (tail.trim()) {
      const match = tail.match(/^\s+([A-Za-z_][\w:.-]*)\s*=\s*(["'])([\s\S]*?)\2/);
      assert.ok(match, `Invalid XML attributes in ${name}`);
      assert.ok(!Object.hasOwn(attrs, match[1]), 'Duplicate XML attribute');
      assert.ok(!match[3].includes('<'), 'Unescaped XML attribute');
      attrs[match[1]] = entities(match[3]);
      tail = tail.slice(match[0].length);
    }
    const node = { name, attrs, children: [], ancestors: stack.slice(1) };
    stack.at(-1).children.push(node);
    if (!selfClosing) stack.push(node);
  }
  assert.equal(stack.length, 1, 'Unclosed XML element');
  assert.equal(document.children.length, 1, 'SVG must have exactly one root');
  const root = document.children[0];
  assert.equal(root.name, 'svg');
  assert.equal(root.attrs.xmlns, 'http://www.w3.org/2000/svg');
  return root;
}

export function svgPathOps(d) {
  assert.equal(typeof d, 'string');
  const tokenPattern = new RegExp(`[A-Za-z]|${number}`, 'g');
  const tokens = [];
  let previous = 0;
  for (const match of d.matchAll(tokenPattern)) {
    assert.match(d.slice(previous, match.index), /^[\s,]*$/, 'Invalid path punctuation');
    tokens.push(match[0]); previous = match.index + match[0].length;
  }
  assert.match(d.slice(previous), /^[\s,]*$/, 'Trailing invalid path content');
  const result = [];
  for (let i = 0; i < tokens.length;) {
    const command = tokens[i++];
    const arity = { M: 2, L: 2, C: 6, Z: 0, z: 0 }[command];
    assert.notEqual(arity, undefined, `Unsupported SVG path command ${command}`);
    const values = tokens.slice(i, i + arity).map(Number);
    assert.equal(values.length, arity, 'Incomplete path command');
    assert.ok(values.every(Number.isFinite), 'Invalid path coordinate');
    i += arity;
    const pt = offset => ({ x: values[offset], y: values[offset + 1] });
    if (arity === 0) result.push({ type: 'close' });
    else if (command === 'C') result.push({ type: 'curve', cp1: pt(0), cp2: pt(2), to: pt(4) });
    else result.push({ type: command === 'M' ? 'move' : 'line', to: pt(0) });
  }
  assert.ok(result.length > 0, 'Empty path');
  return result;
}

export function segments(ops) {
  let current = null, start = null;
  const result = [];
  for (const op of ops) {
    for (const name of ['to', 'cp1', 'cp2']) if (op[name]) {
      assert.ok(Number.isFinite(op[name].x) && Number.isFinite(op[name].y), 'Nonfinite coordinate');
    }
    if (op.type === 'move') current = start = op.to;
    else {
      assert.ok(current, 'Path must start with move');
      if (op.type === 'line') result.push({ type: 'line', a: current, b: op.to });
      else if (op.type === 'curve') result.push({ type: 'curve', a: current, b: op.to, c: op.cp1, d: op.cp2 });
      else if (op.type === 'close') {
        if (distance(current, start) > 1e-10) result.push({ type: 'line', a: current, b: start });
      } else assert.fail(`Unsupported path operation ${op.type}`);
      current = op.type === 'close' ? start : op.to;
    }
  }
  return result;
}

export function segmentLength(s) {
  if (s.type === 'line') return distance(s.a, s.b);
  const speed = t => {
    const u = 1 - t;
    const dx = 3 * u * u * (s.c.x - s.a.x) + 6 * u * t * (s.d.x - s.c.x) + 3 * t * t * (s.b.x - s.d.x);
    const dy = 3 * u * u * (s.c.y - s.a.y) + 6 * u * t * (s.d.y - s.c.y) + 3 * t * t * (s.b.y - s.d.y);
    return Math.hypot(dx, dy);
  };
  // Composite Simpson integration: independent of the engine's path length routines.
  const intervals = 4096;
  let sum = speed(0) + speed(1);
  for (let i = 1; i < intervals; i++) sum += (i % 2 ? 4 : 2) * speed(i / intervals);
  return sum / (3 * intervals);
}
const pathLength = ops => segments(ops).reduce((sum, seg) => sum + segmentLength(seg), 0);
const closed = ops => ops.at(-1)?.type === 'close' || distance(ops[0].to, ops.at(-1).to) < 1e-7;
const box = ops => {
  const points = ops.filter(op => op.to).map(op => op.to);
  return ['x', 'y'].map(axis => Math.max(...points.map(p => p[axis])) - Math.min(...points.map(p => p[axis])));
};

function requireRigidTransform(value = '') {
  let end = 0;
  for (const match of value.matchAll(/([A-Za-z]+)\s*\(([^)]*)\)/g)) {
    assert.match(value.slice(end, match.index), /^[\s,]*$/, 'Invalid SVG transform');
    const v = match[2].trim().split(/[\s,]+/).map(Number);
    assert.ok(v.every(Number.isFinite));
    switch (match[1]) {
      case 'translate': assert.ok(v.length === 1 || v.length === 2); break;
      case 'rotate': assert.ok(v.length === 1 || v.length === 3); break;
      case 'scale': assert.ok(v.length === 1 || v.length === 2); v.forEach(n => near(Math.abs(n), 1, 1e-12, 'Rigid scale')); break;
      case 'matrix':
        assert.equal(v.length, 6); near(Math.hypot(v[0], v[1]), 1, 1e-12, 'Rigid matrix column');
        near(Math.hypot(v[2], v[3]), 1, 1e-12, 'Rigid matrix column');
        near(v[0] * v[2] + v[1] * v[3], 0, 1e-12, 'Orthogonal matrix'); break;
      default: assert.fail(`Unsupported SVG transform ${match[1]}`);
    }
    end = match.index + match[0].length;
  }
  assert.match(value.slice(end), /^\s*$/, 'Invalid SVG transform suffix');
}

function findPartPaths(root) {
  const found = {};
  const visit = node => {
    for (const part of ['sandy.skirt', 'sandy.waistband']) {
      if (node.name === 'g' && node.attrs.id?.endsWith(`-part-${part}`)) {
        assert.ok(!found[part], `Duplicate ${part} group`);
        for (const parent of [...node.ancestors, node]) requireRigidTransform(parent.attrs.transform);
        found[part] = {};
        for (const child of node.children.filter(n => n.name === 'path')) {
          const classes = (child.attrs.class || '').trim().split(/\s+/);
          if (classes.length === 1 && classes[0] === 'fabric' || classes.length === 2 && classes.includes('fabric') && classes.includes('sa')) {
            requireRigidTransform(child.attrs.transform);
            const type = classes.includes('sa') ? 'sa' : 'seam';
            assert.ok(!found[part][type], `Duplicate ${part} ${type}`);
            found[part][type] = svgPathOps(child.attrs.d);
          }
        }
      }
    }
    node.children.forEach(visit);
  };
  visit(root);
  assert.deepEqual(Object.keys(found).sort(), ['sandy.skirt', 'sandy.waistband']);
  return found;
}

export function verifyGeometry(pattern, svgText, { waist, sa, radialLength = 475, bandWidth = 40, nominalLength = radialLength + bandWidth, overlapRatio = 0.03, hemAllowance = 10.3 }) {
  const checks = [];
  const check = (label, actual, expected, tolerance) => {
    near(actual, expected, tolerance, label);
    checks.push({ label, actual, expected, tolerance, passed: true });
  };
  const root = parseSvgXml(svgText);
  const dims = ['width', 'height'].map(name => {
    assert.match(root.attrs[name], new RegExp(`^${number}mm$`), `SVG ${name} must use mm`);
    const value = Number(root.attrs[name].slice(0, -2)); assert.ok(value > 0); return value;
  });
  const viewBox = root.attrs.viewBox?.trim().split(/[\s,]+/).map(Number);
  assert.equal(viewBox?.length, 4);
  check('svg_units_per_mm_x', viewBox[2] / dims[0], 1, 1e-9);
  check('svg_units_per_mm_y', viewBox[3] / dims[1], 1, 1e-9);
  const svgParts = findPartPaths(root);
  const parts = pattern.parts;
  assert.ok(parts, 'Export must contain raw part geometry');
  const skirt = parts['sandy.skirt'], band = parts['sandy.waistband'];
  assert.ok(skirt && band && !skirt.hidden && !band.hidden, 'Expanded skirt and band required');
  const p = skirt.points, b = band.points;
  const skirtSegments = segments(skirt.paths.seam.ops);
  const curveSegments = skirtSegments.filter(s => s.type === 'curve');
  const joins = [[p.in2, p.in1], [p.in1, p.in2Flipped]];
  const waistSegments = joins.map(([a, z]) => {
    const matching = curveSegments.filter(s => distance(s.a, a) < 1e-7 && distance(s.b, z) < 1e-7);
    assert.equal(matching.length, 1, 'Unique waist arc segment'); return matching[0];
  });
  const hemSegments = curveSegments.filter(s => !waistSegments.includes(s));
  assert.equal(hemSegments.length, 2, 'Declared profile has two hem cubics');
  const waistLength = 2 * waistSegments.reduce((sum, s) => sum + segmentLength(s), 0);
  const hemLength = 2 * hemSegments.reduce((sum, s) => sum + segmentLength(s), 0);
  check('assembled_waist_mm', waistLength, waist, Math.max(0.2, waist * 0.0005));
  check('assembled_hem_mm', hemLength, waist + Math.PI * radialLength, (waist + Math.PI * radialLength) * 0.0005);
  check('waist_radius_mm', distance(p.center, p.in2), waist / Math.PI, 1e-7);
  check('band_attachment_mm', distance(b.bottomLeft, b.buttonNotch), waist, 1e-7);
  check('band_full_length_mm', distance(b.bottomLeft, b.bottomRight), waist * (1 + overlapRatio), 1e-7);
  check('overlap_mm', distance(b.buttonNotch, b.bottomRight), waist * overlapRatio, 1e-7);
  check('finished_band_width_mm', distance(b.topLeft, b.bottomLeft) / 2, bandWidth, 1e-7);
  const radial = skirtSegments.filter(s => s.type === 'line' && segmentLength(s) > 1e-7);
  assert.equal(radial.length, 2);
  radial.forEach((s, i) => {
    check(`radial_length_${i}_mm`, segmentLength(s), radialLength, 1e-7);
    check(`finished_length_${i}_mm`, segmentLength(s) + bandWidth, nominalLength, 1e-7);
  });
  check('attachment_notch_on_band_edge_mm', Math.abs(b.buttonNotch.y - b.bottomLeft.y), 0, 1e-7);
  for (const name of Object.keys(svgParts)) {
    const jsonPaths = parts[name].paths, svgPaths = svgParts[name];
    assert.ok(closed(jsonPaths.seam.ops) && closed(svgPaths.seam), `${name} seam must close`);
    assert.equal(Boolean(jsonPaths.sa), sa > 0, `${name} JSON allowance presence`);
    assert.equal(Boolean(svgPaths.sa), sa > 0, `${name} SVG allowance presence`);
    check(`${name}_svg_seam_length_mm`, pathLength(svgPaths.seam), pathLength(jsonPaths.seam.ops), 0.05);
    if (sa > 0) check(`${name}_svg_allowance_length_mm`, pathLength(svgPaths.sa), pathLength(jsonPaths.sa.ops), 0.08);
  }
  const svgWaist = segments(svgParts['sandy.skirt'].seam).filter(s => s.type === 'curve').slice(-2);
  const svgWaistLength = 2 * svgWaist.reduce((sum, s) => sum + segmentLength(s), 0);
  check('svg_assembled_waist_mm', svgWaistLength, waist, Math.max(0.2, waist * 0.0005));
  check('svg_object_waist_difference_mm', svgWaistLength, waistLength, 0.05);
  const svgRadial = segments(svgParts['sandy.skirt'].seam).filter(s => s.type === 'line' && segmentLength(s) > 1e-7);
  assert.equal(svgRadial.length, 2);
  svgRadial.forEach((s, i) => check(`svg_radial_length_${i}_mm`, segmentLength(s), radialLength, 0.02));
  for (const [kind, ops] of Object.entries(svgParts['sandy.waistband'])) {
    const bbox = box(ops), allowance = kind === 'sa' ? sa : 0;
    check(`svg_band_${kind}_width_mm`, bbox[0], waist * (1 + overlapRatio) + 2 * allowance, 0.02);
    check(`svg_band_${kind}_height_mm`, bbox[1], 2 * bandWidth + 2 * allowance, 0.02);
  }
  if (sa > 0) {
    assert.ok(closed(band.paths.sa.ops), 'Waistband cut outline must close');
    const bbox = box(band.paths.sa.ops);
    check('band_cut_width_mm', bbox[0], waist * (1 + overlapRatio) + sa * 2, 1e-7);
    check('band_cut_height_mm', bbox[1], 2 * bandWidth + sa * 2, 1e-7);
    const saOps = skirt.paths.sa.ops;
    check('skirt_open_sa_fold_start_mm', distance(saOps[0].to, p.ex2Flipped), 0, 1e-7);
    check('skirt_open_sa_fold_end_mm', distance(saOps.at(-1).to, p.in2Flipped), 0, 1e-7);
    const radii = segments(saOps).filter(s => s.type === 'curve').map(s => distance(p.center, s.a));
    check('waist_cut_radius_mm', Math.min(...radii), waist / Math.PI - sa, 1e-7);
    check('hem_cut_radius_mm', Math.max(...radii), waist / Math.PI + radialLength + hemAllowance, 1e-7);
  }
  return { oracle: 'Independent XML subset reader, cubic derivative Simpson integration, circle and rectangle algebra',
    limitations: ['Synthetic fixed profile only', 'Numerical budgets are not physical sewing tolerances', 'No fit or fabric verification', 'XML parser is profile-specific, not a general XML validator'],
    expected: { waist_mm: waist, allowance_mm: sa, radial_length_mm: radialLength, band_width_mm: bandWidth, nominal_length_mm: nominalLength, overlap_ratio: overlapRatio, hem_allowance_mm: hemAllowance }, svg_dimensions_mm: dims,
    measurements: { waist_arc_mm: waistLength, svg_waist_arc_mm: svgWaistLength, hem_arc_mm: hemLength,
      band_attachment_mm: distance(b.bottomLeft, b.buttonNotch), band_full_length_mm: distance(b.bottomLeft, b.bottomRight),
      band_finished_width_mm: distance(b.topLeft, b.bottomLeft) / 2, radial_length_mm: segmentLength(radial[0]),
      nominal_length_mm: segmentLength(radial[0]) + distance(b.topLeft, b.bottomLeft) / 2 }, checks };
}

export function verifyExport(directory, expected, { revisionId, settings } = {}) {
  const files = ['pattern.json', 'pattern.svg', 'manifest.json'];
  const bytes = Object.fromEntries(files.map(name => [name, readFileSync(join(directory, name))]));
  const pattern = JSON.parse(bytes['pattern.json']);
  const manifest = JSON.parse(bytes['manifest.json']);
  assert.ok(manifest && typeof manifest === 'object', 'Manifest must contain JSON');
  assert.equal(typeof manifest.revision_id, 'string', 'Manifest revision reference required');
  assert.ok(manifest.revision_id.length > 0);
  if (revisionId !== undefined) assert.equal(manifest.revision_id, revisionId, 'Manifest must bind the exported revision');
  if (settings !== undefined) assert.deepEqual(manifest.settings, settings, 'Manifest must preserve all expected settings');
  assert.equal(manifest.settings?.measurements?.waist, expected.waist, 'Manifest waist must agree with the requested output');
  assert.equal(manifest.settings?.seam_allowance_mm, expected.sa, 'Manifest allowance must agree with the requested output');
  if (expected.waistToFloor !== undefined) assert.equal(manifest.settings.measurements.waistToFloor, expected.waistToFloor);
  assert.deepEqual(Object.keys(manifest.files || {}).sort(), ['pattern.json', 'pattern.svg'], 'Manifest must hash both geometry files');
  for (const name of ['pattern.json', 'pattern.svg']) {
    assert.equal(manifest.files[name], createHash('sha256').update(bytes[name]).digest('hex'), `Manifest hash must match ${name} bytes`);
  }
  const result = verifyGeometry(pattern, bytes['pattern.svg'].toString('utf8'), expected);
  result.manifest_verified = { revision_id: manifest.revision_id, settings: manifest.settings, files: manifest.files };
  result.files = files.map(name => ({ name, bytes: bytes[name].length, sha256: createHash('sha256').update(bytes[name]).digest('hex') }));
  return result;
}
