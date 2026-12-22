// SPDX-License-Identifier: Apache-2.0
import { SaxesParser } from 'saxes';
import { DomainError, sha256 } from './contracts.mjs';

const SVG_NS = 'http://www.w3.org/2000/svg';
const EXPECTED_MM = [100, 50];
const TOLERANCE_MM = 1e-6;
const number = '[-+]?(?:\\d+(?:\\.\\d*)?|\\.\\d+)(?:[eE][-+]?\\d+)?';
const separator = '(?:\\s*,\\s*|\\s+)';
const pair = `(${number})${separator}(${number})`;
const mm = new RegExp(`^(${number})mm$`);
const viewport = new RegExp(`^${[1, 2, 3, 4].map(() => `(${number})`).join(separator)}$`);
const translation = new RegExp(`^translate\\(\\s*${number}(?:${separator}${number})?\\s*\\)$`);
const rectangle = new RegExp(`^M\\s*${pair}${`\\s*L\\s*${pair}`.repeat(3)}(?:\\s*L\\s*${pair})?\\s*[Zz]$`);

function readMetricPaths(xml) {
  const parser = new SaxesParser({ xmlns: true });
  const stack = [], paths = [];
  let root;
  parser.on('error', () => { throw new DomainError('INVALID_SVG', 'The Sandy SVG is not well-formed XML.'); });
  parser.on('doctype', () => { throw new DomainError('INVALID_SVG', 'SVG document type declarations are unsupported.'); });
  parser.on('xmldecl', ({ encoding }) => {
    if (encoding && encoding.toLowerCase() !== 'utf-8') {
      throw new DomainError('INVALID_SVG', 'The Sandy SVG must declare UTF-8 when specifying an encoding.');
    }
  });
  // Use resolved element namespaces and decoded, unqualified SVG attributes.
  // The parser only reads markup. It does not load resources or execute styles or scripts.
  parser.on('opentag', ({ local: name, uri: ns, attributes }) => {
    const attrs = Object.create(null);
    for (const attr of Object.values(attributes)) {
      if (!attr.uri) attrs[attr.local] = attr.value;
    }
    const node = { name, attrs, ns };
    if (stack.length === 0) root = node;
    if (ns === SVG_NS && name === 'path') {
      const classes = attrs.class?.split(/[\t\n\f\r ]+/) ?? [];
      if (classes.includes('scalebox') && classes.includes('metric')) paths.push([...stack, node]);
    }
    stack.push(node);
  });
  parser.on('closetag', () => stack.pop());
  parser.write(xml).close();
  return { root, paths };
}

function metricBox(d) {
  const match = rectangle.exec(d?.trim() ?? '');
  if (!match) return null;
  const [x1, y1, x2, y2, x3, y3, x4, y4, x5, y5] = match.slice(1).map(value => value === undefined ? null : Number(value));
  const corners = [[x1, y1], [x2, y2], [x3, y3], [x4, y4]];
  if (corners.some((point) => !point.every(Number.isFinite)) || (x5 !== null && (x5 !== x1 || y5 !== y1))) return null;
  const xs = new Set(corners.map(([x]) => x));
  const ys = new Set(corners.map(([, y]) => y));
  if (xs.size !== 2 || ys.size !== 2 || new Set(corners.map((corner) => corner.join(','))).size !== 4) return null;
  const aligned = corners.every(([x, y], i) => {
    const [nextX, nextY] = corners[(i + 1) % corners.length];
    return (x === nextX) !== (y === nextY);
  });
  return aligned ? [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)] : null;
}

function translatedBox(box, chain) {
  const offset = [0, 0];
  for (const { attrs } of chain) {
    if (!attrs.transform) continue;
    const [x, y = 0] = attrs.transform.match(new RegExp(number, 'g')).map(Number);
    offset[0] += x;
    offset[1] += y;
  }
  const placed = box.map((value, index) => value + offset[index % 2]);
  return placed.every(Number.isFinite) ? placed : null;
}

export function inspectSvgScale(bytes) {
  let xml;
  try { xml = new TextDecoder('utf-8', { fatal: true }).decode(bytes); }
  catch { throw new DomainError('INVALID_SVG', 'The Sandy SVG must be UTF-8.'); }
  const { root, paths } = readMetricPaths(xml);
  const report = {
    status: 'indeterminate', reason: null, svg_sha256: sha256(bytes),
    expected_mm: [...EXPECTED_MM], measured_mm: null, tolerance_mm: TOLERANCE_MM,
    viewport_mm: null, view_box: null, units_per_mm: null, metric_box_user_units: null,
  };
  const indeterminate = reason => ({ report: { ...report, reason }, metricBounds: null });
  if (root.name !== 'svg' || root.ns !== SVG_NS) return indeterminate('unsupported_root');
  const page = [root.attrs.width, root.attrs.height].map(value => mm.exec(value?.trim() ?? ''));
  if (page.some(match => !match)) return indeterminate('missing_mm_viewport');
  const pageMm = page.map(match => Number(match[1]));
  const viewBox = viewport.exec(root.attrs.viewBox?.trim() ?? '')?.slice(1).map(Number);
  if (!viewBox || ![...pageMm, ...viewBox].every(Number.isFinite) || Math.min(...pageMm, ...viewBox.slice(2)) <= 0)
    return indeterminate('invalid_viewport');
  report.viewport_mm = pageMm;
  report.view_box = viewBox;
  const ratios = pageMm.map((dimension, axis) => viewBox[axis + 2] / dimension);
  if (!ratios.every(ratio => Number.isFinite(ratio) && ratio > 0)) return indeterminate('invalid_viewport');
  if (Math.abs(ratios[0] - ratios[1]) > Math.max(...ratios) * 1e-9) return indeterminate('unsupported_aspect_ratio');
  report.units_per_mm = ratios;
  if (paths.length === 0) return indeterminate('metric_box_missing');
  if (paths.length > 1) return indeterminate('metric_box_ambiguous');
  const chain = paths[0];
  if (chain.slice(1, -1).some(node => node.name !== 'g' || node.ns !== SVG_NS))
    return indeterminate('unsupported_placement');
  if (chain.some(({ attrs }) => Object.hasOwn(attrs, 'style') ||
      (Object.hasOwn(attrs, 'transform') && !translation.test(attrs.transform.trim()))))
    return indeterminate('unsupported_transform_or_style');
  const box = metricBox(chain.at(-1).attrs.d);
  const spans = box && [box[2] - box[0], box[3] - box[1]];
  const measured = spans?.map((span, axis) => span / ratios[axis]);
  if (!measured?.every(value => Number.isFinite(value) && value > 0)) return indeterminate('unsupported_path');
  return {
    report: {
      ...report, measured_mm: measured, metric_box_user_units: spans,
      status: measured.every((value, axis) => Math.abs(value - EXPECTED_MM[axis]) <= TOLERANCE_MM) ? 'pass' : 'mismatch',
    },
    metricBounds: translatedBox(box, chain),
  };
}

export function diagnoseScale(bytes) {
  return inspectSvgScale(bytes).report;
}
