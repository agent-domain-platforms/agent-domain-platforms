// SPDX-License-Identifier: Apache-2.0
// The numerical verifier below does not call FreeSewing geometry/validation APIs.
import { Sandy } from '@freesewing/sandy';
import { pluginTheme } from '@freesewing/plugin-theme';

export const ENGINE_VERSION = '4.10.2';
const PROFILE = 'sandy-straight-v1';
const SKIRT = 'sandy.skirt';
const BAND = 'sandy.waistband';
const LIMITS = { waist: [400, 1600], hips: [400, 2000], waistToFloor: [900, 1200], waistToHips: [100, 400] };
const plain = (x) => JSON.parse(JSON.stringify(x));
function fail(code, message) { throw Object.assign(new Error(message), { code }); }
function object(x) { return x !== null && typeof x === 'object' && !Array.isArray(x); }
function exactKeys(x, keys, label, optional = []) {
  if (!object(x) || Object.keys(x).some(k => !keys.includes(k) && !optional.includes(k)) || keys.some(k => !Object.hasOwn(x, k)))
    fail('INVALID_SETTINGS', `${label} requires: ${keys.join(', ')}${optional.length ? `; optional: ${optional.join(', ')}` : ''}`);
}
function input(settings) {
  exactKeys(settings, ['profile', 'unit', 'measurements', 'seam_allowance_mm', 'waistband_overlap_ratio'],
    'settings', ['waistband_finished_height_mm']);
  if (settings.profile !== PROFILE || settings.unit !== 'mm') fail('UNSUPPORTED_PROFILE', 'Only sandy-straight-v1 with explicit mm is supported');
  exactKeys(settings.measurements, Object.keys(LIMITS), 'measurements');
  for (const [key, [min, max]] of Object.entries(LIMITS)) {
    const value = settings.measurements[key];
    if (typeof value !== 'number' || !Number.isFinite(value) || value < min || value > max)
      fail('MEASUREMENT_OUT_OF_RANGE', `${key} must be a finite number in [${min}, ${max}] mm for this profile`);
  }
  if (![0, 10].includes(settings.seam_allowance_mm) || ![0, 0.03].includes(settings.waistband_overlap_ratio))
    fail('UNSUPPORTED_OPTION', 'Supported seam allowances: 0, 10 mm; overlap ratios: 0, 0.03');
  if (Object.hasOwn(settings, 'waistband_finished_height_mm') && ![40, 50].includes(settings.waistband_finished_height_mm))
    fail('UNSUPPORTED_OPTION', 'Supported explicit finished waistband heights: 40, 50 mm');
  return settings;
}

export function generate(settings) {
  input(settings);
  try {
    const draft = new Sandy({
      units: 'metric', expand: true, complete: true, paperless: false,
      sa: settings.seam_allowance_mm, measurements: { ...settings.measurements },
      options: { waistbandPosition: 0, waistbandShape: 'straight', gathering: 0,
        seamlessFullCircle: false, circleRatio: 0.5, panels: 1,
        waistbandOverlap: settings.waistband_overlap_ratio,
        waistbandWidth: Object.hasOwn(settings, 'waistband_finished_height_mm')
          ? settings.waistband_finished_height_mm / settings.measurements.waistToFloor : 0.04,
        lengthBonus: 0.5, hemWidth: 0.02 },
    }).use(pluginTheme).draft();
    const logs = draft.getLogs();
    const errors = [logs.pattern, ...(logs.sets || [])].flatMap(log => log?.error || []);
    if (errors.length) fail('ENGINE_ERROR', errors.join('; '));
    const parts = {};
    for (const id of [SKIRT, BAND]) {
      const p = draft.parts[0]?.[id];
      if (!p || p.hidden) fail('ENGINE_PART_MISSING', `Required visible part: ${id}`);
      parts[id] = { hidden: Boolean(p.hidden), points: p.points, paths: p.paths, snippets: p.snippets };
    }
    // Snapshot before render: rendering may alter layout caches, not authoritative settings.
    const pattern = plain({ engine_version: ENGINE_VERSION, profile: PROFILE, parts });
    const svg = draft.render();
    if (typeof svg !== 'string' || !svg.includes('<svg')) fail('ENGINE_EXPORT_ERROR', 'No SVG returned');
    return { pattern, svg };
  } catch (error) {
    if (error.code) throw error;
    fail('ENGINE_ERROR', error.message);
  }
}

function point(p) {
  if (!object(p) || !Number.isFinite(p.x) || !Number.isFinite(p.y)) fail('NONFINITE_GEOMETRY', 'Expected a finite x/y point');
  return [p.x, p.y];
}
const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const add = (a, x, y) => [a[0] + x, a[1] + y];
function segments(ops) {
  if (!Array.isArray(ops) || ops.length < 2 || ops.length > 200 || ops[0]?.type !== 'move') fail('UNSUPPORTED_PATH', 'Expected one bounded, explicit subpath');
  let current = point(ops[0].to), start = current;
  const result = [];
  for (let i = 1; i < ops.length; i++) {
    const op = ops[i];
    if (op.type === 'line') { const end = point(op.to); result.push(['L', current, end]); current = end; }
    else if (op.type === 'curve') { const end = point(op.to); result.push(['C', current, point(op.cp1), point(op.cp2), end]); current = end; }
    else if (op.type === 'close' && i === ops.length - 1) {
      if (distance(current, start) > 1e-9) result.push(['L', current, start]); current = start;
    } else fail('UNSUPPORTED_PATH', `Unsupported operation or multiple subpaths: ${op.type}`);
  }
  return result;
}
function closed(ops) { return ops?.at(-1)?.type === 'close'; }
function at(c, t) {
  const u = 1 - t;
  return [0, 1].map(i => u ** 3 * c[1][i] + 3 * u * u * t * c[2][i] + 3 * u * t * t * c[3][i] + t ** 3 * c[4][i]);
}
function length(s) {
  if (s[0] === 'L') return distance(s[1], s[2]);
  const speed = t => {
    const u = 1 - t;
    return Math.hypot(...[0, 1].map(i => 3 * u * u * (s[2][i] - s[1][i]) + 6 * u * t * (s[3][i] - s[2][i]) + 3 * t * t * (s[4][i] - s[3][i])));
  };
  const simpson = (a, b) => (b - a) * (speed(a) + 4 * speed((a + b) / 2) + speed(b)) / 6;
  function refine(a, b, whole, eps, depth) {
    const mid = (a + b) / 2, left = simpson(a, mid), right = simpson(mid, b), delta = left + right - whole;
    if (depth === 0 || Math.abs(delta) <= 15 * eps) return left + right + delta / 15;
    return refine(a, mid, left, eps / 2, depth - 1) + refine(mid, b, right, eps / 2, depth - 1);
  }
  return refine(0, 1, simpson(0, 1), 1e-8, 18);
}
function radiusError(curves, center, radius) {
  return Math.max(...curves.flatMap(c => Array.from({ length: 101 }, (_, i) => Math.abs(distance(at(c, i / 100), center) - radius))));
}
function rectError(ops, xmin, ymin, xmax, ymax) {
  const ss = segments(ops).filter(s => length(s) > 1e-8);
  if (!closed(ops) || ss.length !== 4 || ss.some(s => s[0] !== 'L')) return Infinity;
  const corners = [[xmin, ymin], [xmin, ymax], [xmax, ymax], [xmax, ymin]];
  const visited = new Set(); let error = 0;
  for (const s of ss) {
    const ds = corners.map(p => distance(p, s[1]));
    const index = ds.indexOf(Math.min(...ds)); visited.add(index); error = Math.max(error, ds[index]);
    if (Math.abs(s[1][0] - s[2][0]) > 1e-7 && Math.abs(s[1][1] - s[2][1]) > 1e-7) return Infinity;
  }
  return visited.size === 4 ? error : Infinity;
}
function opError(a, b) {
  if (!Array.isArray(a) || a.length !== b.length) return Infinity;
  let max = 0;
  for (let i = 0; i < a.length; i++) {
    if (a[i].type !== b[i].type) return Infinity;
    for (const key of ['to', 'cp1', 'cp2']) {
      if (Boolean(a[i][key]) !== Boolean(b[i][key])) return Infinity;
      if (a[i][key]) max = Math.max(max, distance(point(a[i][key]), point(b[i][key])));
    }
  }
  return max;
}

// Strictly parse the explicit M/L/C/Z subset emitted by this pinned recipe.
// Relative/repeated shorthand commands and arbitrary SVG are intentionally unsupported.
function svgOps(d) {
  if (typeof d !== 'string' || d.length > 100000) fail('UNSUPPORTED_SVG_PATH', 'Missing or oversized SVG path');
  const tokens = d.match(/[MLCZz]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?/g) || [];
  if (d.replace(/[MLCZz]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?|[\s,]/g, '')) fail('UNSUPPORTED_SVG_PATH', 'Only explicit absolute M/L/C/Z commands are supported');
  const ops = []; let i = 0;
  while (i < tokens.length) {
    const cmd = tokens[i++], count = { M: 2, L: 2, C: 6, Z: 0, z: 0 }[cmd];
    if (count === undefined) fail('UNSUPPORTED_SVG_PATH', 'Implicit SVG commands are unsupported');
    const values = tokens.slice(i, i + count).map(Number); i += count;
    if (values.length !== count || values.some(v => !Number.isFinite(v))) fail('INVALID_SVG', 'Invalid path coordinates');
    const p = j => ({ x: values[j], y: values[j + 1] });
    ops.push(cmd === 'C' ? { type: 'curve', cp1: p(0), cp2: p(2), to: p(4) }
      : count === 0 ? { type: 'close' } : { type: cmd === 'M' ? 'move' : 'line', to: p(0) });
  }
  segments(ops); return ops;
}
function attributes(raw) {
  const attrs = {}; const pattern = /([\w:.-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')/g; let match, end = 0;
  while ((match = pattern.exec(raw))) {
    if (raw.slice(end, match.index).trim() || Object.hasOwn(attrs, match[1])) fail('INVALID_SVG', 'Malformed or duplicate attribute');
    attrs[match[1]] = match[2] ?? match[3]; end = pattern.lastIndex;
  }
  if (raw.slice(end).trim()) fail('INVALID_SVG', 'Unparsed SVG attributes');
  return attrs;
}
function translation(raw = '') {
  if (!raw.trim()) return [0, 0];
  const m = raw.trim().match(/^translate\(\s*([-+\d.eE]+)(?:[\s,]+([-+\d.eE]+))?\s*\)$/);
  if (!m) fail('UNSUPPORTED_SVG_TRANSFORM', 'Geometry ancestry supports translation only');
  const result = [Number(m[1]), m[2] === undefined ? 0 : Number(m[2])];
  if (result.some(x => !Number.isFinite(x))) fail('INVALID_SVG', 'Nonfinite translation');
  return result;
}
function exported(svg) {
  if (typeof svg !== 'string' || svg.length > 2000000 || /<!DOCTYPE|<!ENTITY|<script\b|<foreignObject\b/i.test(svg)) fail('UNSUPPORTED_SVG', 'Expected bounded, generated SVG');
  for (const style of svg.match(/<style\b[^>]*>[\s\S]*?<\/style>/g) || []) {
    if (/(?:[;{])\s*(?:transform|translate|scale|rotate|d|clip-path|mask|display|visibility|opacity)\s*:|@import/i.test(style))
      fail('UNSUPPORTED_SVG_PRESENTATION', 'CSS geometry, visibility, or import overrides are unsupported');
  }
  // Do not accidentally parse tag-like content inside CSS or comments.
  const text = svg.replace(/<style\b[^>]*>[\s\S]*?<\/style>/g, '').replace(/<!--[\s\S]*?-->/g, '').replace(/<\?[\s\S]*?\?>/g, '');
  const stack = [], parts = {}, seenParts = new Set(); let root, match;
  const tag = /<\s*(\/?)\s*([\w:.-]+)([^<>]*?)\s*(\/?)>/g;
  while ((match = tag.exec(text))) {
    const [, closing, name, raw, self] = match;
    if (closing) { if (stack.pop()?.name !== name) fail('INVALID_SVG', 'Unbalanced SVG tags'); continue; }
    const attrs = attributes(raw), ancestors = stack;
    if (name === 'svg') { if (root || stack.length) fail('INVALID_SVG', 'Expected one root SVG'); root = attrs; }
    const partId = [SKIRT, BAND].find(id => name === 'g' && attrs.id?.endsWith(`-part-${id}`));
    if (partId) {
      if (seenParts.has(partId)) fail('INVALID_SVG', `Duplicate part ${partId}`);
      seenParts.add(partId); parts[partId] = {};
    }
    const parent = ancestors.at(-1);
    if (name === 'path' && parent?.partId) {
      const key = attrs.class === 'fabric' ? 'seam' : attrs.class === 'fabric sa' ? 'sa' : attrs.class === 'fabric dashed' ? 'fold' : null;
      if (key) {
        if (parts[parent.partId][key]) fail('INVALID_SVG', `Duplicate ${key} path`);
        let offset = [0, 0];
        for (const node of [...ancestors, { attrs }]) {
          if (['style', 'clip-path', 'mask', 'display', 'opacity'].some(k => Object.hasOwn(node.attrs, k))) fail('UNSUPPORTED_SVG_PRESENTATION', 'Geometry presentation overrides are unsupported');
          const t = translation(node.attrs.transform); offset = add(offset, ...t);
        }
        parts[parent.partId][key] = { ops: svgOps(attrs.d), offset };
      }
    }
    if (!self) stack.push({ name, attrs, partId });
  }
  if (stack.length || !root || seenParts.size !== 2) fail('INVALID_SVG', 'Missing or incomplete SVG parts');
  const mm = key => { const m = root[key]?.match(/^([\d.]+)mm$/); return m ? Number(m[1]) : NaN; };
  const view = (root.viewBox || '').trim().split(/\s+/).map(Number);
  if (view.length !== 4 || view.some(v => !Number.isFinite(v)) || view[2] <= 0 || view[3] <= 0 || !(mm('width') > 0) || !(mm('height') > 0)) fail('INVALID_SVG', 'Invalid physical dimensions or viewBox');
  return { parts, view, width: mm('width'), height: mm('height') };
}

function cubicExtrema(segment, axis) {
  const [p0, p1, p2, p3] = segment.slice(1).map(p => p[axis]);
  const a = -p0 + 3 * p1 - 3 * p2 + p3;
  const b = 2 * (p0 - 2 * p1 + p2);
  const c = p1 - p0;
  if (Math.abs(a) < 1e-12) return Math.abs(b) < 1e-12 ? [] : [-c / b];
  const discriminant = b * b - 4 * a * c;
  if (discriminant < 0) return [];
  const root = Math.sqrt(discriminant);
  return [(-b - root) / (2 * a), (-b + root) / (2 * a)];
}

function contourBounds({ ops, offset }) {
  const points = segments(ops).flatMap(segment => {
    if (segment[0] === 'L') return segment.slice(1);
    const extrema = [0, 1].flatMap(axis => cubicExtrema(segment, axis));
    return [segment[1], segment[4], ...extrema.filter(t => t > 0 && t < 1).map(t => at(segment, t))];
  });
  const xs = points.map(p => p[0]);
  const ys = points.map(p => p[1]);
  return [Math.min(...xs) + offset[0], Math.min(...ys) + offset[1],
    Math.max(...xs) + offset[0], Math.max(...ys) + offset[1]];
}

export function projectionContours(svg) {
  const { parts } = exported(svg);
  return [SKIRT, BAND].flatMap(part => {
    const { seam, sa } = parts[part];
    if (!seam) fail('INVALID_SVG', `Missing seam contour for ${part}`);
    const contours = [{ part, role: sa ? 'seam' : 'seam_and_cut', bounds: contourBounds(seam) }];
    if (sa) contours.push({ part, role: 'cut', bounds: contourBounds(sa) });
    return contours;
  });
}

export function verify(settings, pattern, svg) {
  const checks = [];
  const check = (id, observed, expected, tolerance = 0) => {
    const numeric = typeof observed === 'number' && typeof expected === 'number';
    const passed = numeric ? Number.isFinite(observed) && Math.abs(observed - expected) <= tolerance : observed === expected;
    checks.push({ id, passed, observed: typeof observed === 'number' && !Number.isFinite(observed) ? String(observed) : observed,
      expected, ...(numeric ? { tolerance_mm: tolerance, absolute_error: Number.isFinite(observed) ? Math.abs(observed - expected) : null } : {}) });
  };
  try {
    input(settings);
    check('profile', pattern?.profile, PROFILE); check('engine_version', pattern?.engine_version, ENGINE_VERSION);
    const parts = pattern?.parts;
    if (!object(parts) || Object.keys(parts).sort().join('|') !== [SKIRT, BAND].sort().join('|')) fail('MISSING_PART', 'Exactly two stable Sandy part IDs are required');
    for (const [id, p] of Object.entries(parts)) {
      if (!object(p.points) || !object(p.paths) || p.hidden) fail('MISSING_PART', `Missing visible geometry: ${id}`);
      Object.values(p.points).forEach(point);
    }
    const skirt = parts[SKIRT], band = parts[BAND], sp = skirt.points, bp = band.points;
    const W = settings.measurements.waist, F = settings.measurements.waistToFloor;
    // Within F=900..1200, the metric 4%-elastic snap is 40 up to the
    // inclusive 45 mm midpoint, then 50. This is an independent profile rule.
    const bw = Object.hasOwn(settings, 'waistband_finished_height_mm')
      ? settings.waistband_finished_height_mm : (F <= 1125 ? 40 : 50);
    const nominal = F / 2, radial = nominal - bw;
    const r = W / Math.PI, R = r + radial, sa = settings.seam_allowance_mm;
    const overlap = W * settings.waistband_overlap_ratio, c = point(sp.center), arcTol = Math.max(0.2, W * 0.0005);
    const seam = skirt.paths.seam?.ops, bandSeam = band.paths.seam?.ops;
    const ss = segments(seam), cs = ss.filter(s => s[0] === 'C');
    check('skirt.seam_topology', seam.map(x => x.type).join(','), 'move,curve,curve,line,curve,curve,line,close');
    check('skirt.closed', closed(seam), true); check('waistband.closed', closed(bandSeam), true);
    check('skirt.seam_straight_count', ss.filter(s => s[0] === 'L' && length(s) > 1e-8).length, 2);
    for (const [i, name] of [[0, 'ex2Flipped'], [3, 'in2'], [6, 'ex2Flipped']])
      check(`skirt.seam_endpoint.${i}`, distance(point(seam[i]?.to), point(sp[name])), 0, 1e-7);
    const expectedPoints = { in2: add(c, r, 0), in1: add(c, r / Math.SQRT2, r / Math.SQRT2), in2Flipped: add(c, 0, r),
      ex2: add(c, R, 0), ex1: add(c, R / Math.SQRT2, R / Math.SQRT2), ex2Flipped: add(c, 0, R) };
    for (const [id, value] of Object.entries(expectedPoints)) check(`skirt.point.${id}`, distance(point(sp[id]), value), 0, 1e-6);
    const pairs = [['ex2Flipped', 'ex1'], ['ex1', 'ex2'], ['in2', 'in1'], ['in1', 'in2Flipped']];
    const mapped = pairs.map(([a, b]) => cs.filter(s => distance(s[1], point(sp[a])) < 1e-7 && distance(s[4], point(sp[b])) < 1e-7));
    check('skirt.semantic_curve_mapping', cs.length === 4 && mapped.every(x => x.length === 1), true);
    if (mapped.some(x => x.length !== 1)) fail('UNSUPPORTED_WAIST_PATH_MAPPING', 'Named endpoints must map uniquely to four arc segments');
    const waist = mapped.slice(2).map(x => x[0]), hem = mapped.slice(0, 2).map(x => x[0]);
    const assembled = 2 * waist.reduce((sum, s) => sum + length(s), 0);
    check('skirt.assembled_waist_mm', assembled, W, arcTol);
    check('skirt.waist_radius_samples', radiusError(waist, c, r), 0, 0.05);
    check('skirt.hem_radius_samples', radiusError(hem, c, R), 0, 0.05);
    check('skirt.assembled_hem_mm', 2 * hem.reduce((sum, s) => sum + length(s), 0), W + Math.PI * radial, Math.max(0.2, (W + Math.PI * radial) * 0.0005));
    check('skirt.side_length_mm', distance(point(sp.ex2), point(sp.in2)), radial, 1e-6);
    check('skirt.fold_length_mm', distance(point(sp.ex2Flipped), point(sp.in2Flipped)), radial, 1e-6);
    check('skirt.nominal_length_mm', distance(point(sp.ex2Flipped), point(sp.in2Flipped)) + bw, nominal, 1e-6);
    check('waistband.rectangle', rectError(bandSeam, -W / 2, -bw, W / 2 + overlap, bw), 0, 1e-6);
    const expectedBand = { bottomLeft: [-W / 2, bw], bottomRight: [W / 2 + overlap, bw], topLeft: [-W / 2, -bw],
      topRight: [W / 2 + overlap, -bw], buttonNotch: [W / 2, bw], centerNotch: [-overlap / 2, bw],
      centerLeft: [-W / 2, 0], centerRight: [W / 2 + overlap, 0] };
    for (const [id, value] of Object.entries(expectedBand)) check(`waistband.point.${id}`, distance(point(bp[id]), value), 0, 1e-6);
    const attachment = distance(point(bp.bottomLeft), point(bp.buttonNotch));
    check('waistband.attachment_mm', attachment, W, 1e-6); check('seam_pair.residual_mm', assembled - attachment, 0, arcTol);
    const fold = band.paths.fold?.ops;
    check('waistband.fold', opError(fold, [{ type: 'move', to: bp.centerRight }, { type: 'line', to: bp.centerLeft }]), 0, 1e-6);
    // These are declared endpoint/edge anchors, not a complete cross-part notch pairing.
    for (const name of ['buttonNotch', 'bottomLeft', 'centerNotch']) {
      check(`waistband.anchor.${name}`, distance(point(band.snippets?.[`${name}-notch`]?.anchor), point(bp[name])), 0, 1e-6);
      check(`waistband.anchor.${name}.symbol`, band.snippets?.[`${name}-notch`]?.def, 'notch');
    }
    for (const [name, anchor] of [['in2-notch', sp.in2], ['gridAnchor-notch', sp.in2Flipped]]) {
      check(`skirt.anchor.${name}`, distance(point(skirt.snippets?.[name]?.anchor), point(anchor)), 0, 1e-6);
      check(`skirt.anchor.${name}.symbol`, skirt.snippets?.[name]?.def, 'notch');
    }
    for (const [id, p] of Object.entries(parts)) check(`${id}.sa_presence`, Boolean(p.paths.sa), Boolean(sa));
    if (sa) {
      // FreeSewing offsets the rectangle with beveled corners, not square miters.
      const left = -W / 2, right = W / 2 + overlap;
      const bandCut = [[left - sa, -bw], [left - sa, bw], [left, bw + sa], [right, bw + sa],
        [right + sa, bw], [right + sa, -bw], [right, -bw - sa], [left, -bw - sa]]
        .map(([x, y], i) => ({ type: i ? 'line' : 'move', to: { x, y } }));
      bandCut.push({ type: 'close' });
      check('waistband.sa_outline', opError(band.paths.sa?.ops, bandCut), 0, 1e-6);
      const ops = skirt.paths.sa?.ops, cut = segments(ops), arcs = cut.filter(s => s[0] === 'C');
      check('skirt.sa_topology', ops.map(x => x.type).join(','), 'move,line,curve,curve,line,line,line,curve,curve,line');
      check('skirt.sa_open_on_fold', !closed(ops), true);
      const hemAllowance = F * 0.5 * 0.02;
      const endpoints = [[0, point(sp.ex2Flipped)], [1, add(c, 0, R + hemAllowance)], [3, add(c, R + hemAllowance, 0)],
        [4, add(c, R, -sa)], [5, add(c, r, -sa)], [6, add(c, r - sa, 0)], [8, add(c, 0, r - sa)], [9, point(sp.in2Flipped)]];
      for (const [i, expected] of endpoints) check(`skirt.sa_endpoint.${i}`, distance(point(ops[i]?.to), expected), 0, 1e-5);
      check('skirt.sa_curve_count', arcs.length, 4);
      if (arcs.length !== 4) fail('UNSUPPORTED_SA_PATH', 'Expected exactly four offset curves');
      check('skirt.sa_waist_radius', radiusError(arcs.slice(2), c, r - sa), 0, 0.1);
      check('skirt.sa_hem_radius', radiusError(arcs.slice(0, 2), c, R + hemAllowance), 0, 0.1);
    }
    const out = exported(svg);
    check('svg.scale_x', out.view[2] / out.width, 1, 1e-8); check('svg.scale_y', out.view[3] / out.height, 1, 1e-8);
    for (const id of [SKIRT, BAND]) {
      for (const key of ['seam', 'sa', ...(id === BAND ? ['fold'] : [])]) {
        const actual = out.parts[id]?.[key], expected = parts[id].paths[key]?.ops;
        check(`svg.${id}.${key}.presence`, Boolean(actual), Boolean(expected));
        if (!actual || !expected) continue;
        check(`svg.${id}.${key}.coordinates`, opError(actual.ops, expected), 0, 0.011);
        const sampled = segments(actual.ops).flatMap(s => s[0] === 'L' ? [s[1], s[2]] : Array.from({ length: 101 }, (_, i) => at(s, i / 100)));
        const [vx, vy, vw, vh] = out.view;
        check(`svg.${id}.${key}.inside_page`, sampled.every(p => { const q = add(p, ...actual.offset); return q[0] >= vx - 0.05 && q[1] >= vy - 0.05 && q[0] <= vx + vw + 0.05 && q[1] <= vy + vh + 0.05; }), true);
      }
    }
    const svgCurves = segments(out.parts[SKIRT].seam.ops).filter(s => s[0] === 'C');
    check('svg.waist_arc_mm', 2 * svgCurves.slice(2).reduce((sum, s) => sum + length(s), 0), assembled, 0.05);
  } catch (error) {
    checks.push({ id: error.code || 'INVALID_GEOMETRY', passed: false, observed: error.message, expected: 'Supported complete finite profile geometry and SVG' });
  }
  return { passed: checks.length > 0 && checks.every(c => c.passed), checks,
    scope: PROFILE, unverified: ['complete_notch_pairing', 'physical_sewing', 'fit', 'fabric_effects', 'arbitrary_styles'],
    tolerances: 'Numerical consistency budgets in mm; not manufacturing tolerances.' };
}
