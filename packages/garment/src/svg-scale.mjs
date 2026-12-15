// SPDX-License-Identifier: Apache-2.0
import { DomainError, requireThat, sha256 } from './contracts.mjs';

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

function checkXml(condition) {
  requireThat(condition, 'INVALID_SVG', 'Expected a well-formed Sandy SVG without DTDs.');
}

// Scan the exported XML subset without rendering, entity resolution, or external resources.
// Only the root, tagged paths and their ancestry are needed for the measurement.
function readMetricPaths(xml) {
  const tag = /<(\/?)([A-Za-z_][\w.:-]*)((?:\s+[A-Za-z_][\w.:-]*\s*=\s*(?:"[^"<]*"|'[^'<]*'))*)\s*(\/?)>/y;
  const attribute = /([A-Za-z_][\w.:-]*)\s*=\s*(?:"([^"]*)"|'([^']*)')/g;
  const stack = [], paths = [];
  let root, cursor = 0;
  while (cursor < xml.length) {
    const next = xml.indexOf('<', cursor);
    if (stack.length === 0) checkXml(!xml.slice(cursor, next < 0 ? undefined : next).trim());
    if (next < 0) break;
    cursor = next;
    const special = xml.startsWith('<!--', cursor) ? ['-->', 4]
      : xml.startsWith('<![CDATA[', cursor) ? [']]>', 9]
        : xml.startsWith('<?', cursor) ? ['?>', 2] : null;
    if (special) {
      const [endMark, prefixLength] = special;
      checkXml(prefixLength !== 9 || stack.length > 0);
      const end = xml.indexOf(endMark, cursor + prefixLength);
      checkXml(end >= 0);
      cursor = end + endMark.length;
      continue;
    }
    tag.lastIndex = cursor;
    const match = tag.exec(xml);
    checkXml(match);
    const [, closing, name, rawAttrs, selfClosing] = match;
    cursor = tag.lastIndex;
    if (closing) {
      checkXml(!rawAttrs && !selfClosing && stack.pop()?.name === name);
      continue;
    }
    const attrs = Object.create(null);
    for (const [, key, doubleQuoted, singleQuoted] of rawAttrs.matchAll(attribute)) {
      checkXml(!Object.hasOwn(attrs, key));
      attrs[key] = doubleQuoted ?? singleQuoted;
    }
    const ns = attrs.xmlns ?? stack.at(-1)?.ns;
    const node = { name, attrs, ns };
    if (stack.length === 0) {
      checkXml(!root);
      root = node;
    }
    if (ns === SVG_NS && name === 'path') {
      const classes = attrs.class?.split(/\s+/) ?? [];
      if (classes.includes('scalebox') && classes.includes('metric')) paths.push([...stack, node]);
    }
    if (!selfClosing) stack.push(node);
  }
  checkXml(root && stack.length === 0);
  return { root, paths };
}

function pathSpans(d) {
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
  return aligned ? [Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)] : null;
}

export function diagnoseScale(bytes) {
  let xml;
  try { xml = new TextDecoder('utf-8', { fatal: true }).decode(bytes); }
  catch { throw new DomainError('INVALID_SVG', 'The Sandy SVG must be UTF-8.'); }
  const { root, paths } = readMetricPaths(xml);
  const report = {
    status: 'indeterminate', reason: null, svg_sha256: sha256(bytes),
    expected_mm: [...EXPECTED_MM], measured_mm: null, tolerance_mm: TOLERANCE_MM,
    viewport_mm: null, view_box: null, units_per_mm: null, metric_box_user_units: null,
  };
  const indeterminate = reason => ({ ...report, reason });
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
  const spans = pathSpans(chain.at(-1).attrs.d);
  const measured = spans?.map((span, axis) => span / ratios[axis]);
  if (!measured?.every(value => Number.isFinite(value) && value > 0)) return indeterminate('unsupported_path');
  return {
    ...report, measured_mm: measured, metric_box_user_units: spans,
    status: measured.every((value, axis) => Math.abs(value - EXPECTED_MM[axis]) <= TOLERANCE_MM) ? 'pass' : 'mismatch',
  };
}
