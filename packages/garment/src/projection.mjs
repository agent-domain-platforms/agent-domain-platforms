// SPDX-License-Identifier: Apache-2.0
import { DomainError, requireThat } from './contracts.mjs';
import { projectionContours } from './sandy.mjs';

const GEOMETRY_TOLERANCE_MM = 1e-8;
const areaKeys = ['unit', 'width_mm', 'height_mm', 'margin_mm', 'origin_mm'];

function readArea(area) {
  requireThat(area && typeof area === 'object' && !Array.isArray(area) &&
    Object.keys(area).length === areaKeys.length && areaKeys.every(key => Object.hasOwn(area, key)),
  'INVALID_INPUT', 'Supply a projection area with explicit dimensions, margin and origin.', { required: areaKeys });
  requireThat(area.unit === 'mm', 'INVALID_INPUT', 'Projection area units must be mm.', { field: 'unit' });
  const { width_mm: width, height_mm: height, margin_mm: margin, origin_mm: origin } = area;
  requireThat([width, height, margin].every(Number.isFinite) && width > 0 && height > 0 &&
    margin >= 0 && margin < Math.min(width, height) / 2,
  'INVALID_INPUT', 'Use positive dimensions and a nonnegative margin that leaves a usable area.',
  { fields: ['width_mm', 'height_mm', 'margin_mm'] });
  requireThat(Array.isArray(origin) && origin.length === 2 && origin.every(Number.isFinite),
    'INVALID_INPUT', 'origin_mm must be the two finite coordinates of the SVG viewport top-left.',
    { field: 'origin_mm' });
  return [margin, margin, width - margin, height - margin];
}

function excess([left, top, right, bottom], [minX, minY, maxX, maxY]) {
  return {
    left: Math.max(0, minX - left), top: Math.max(0, minY - top),
    right: Math.max(0, right - maxX), bottom: Math.max(0, bottom - maxY),
  };
}

const clipped = distances => Object.values(distances).some(distance => distance > GEOMETRY_TOLERANCE_MM);

function dimensions([left, top, right, bottom]) {
  return { width: right - left, height: bottom - top };
}

function cutFit(features, usable) {
  const usableSize = dimensions(usable);
  const pieces = features.filter(({ role }) => role === 'cut' || role === 'seam_and_cut')
    .map(({ part, role, document_bounds_mm }) => {
      const size = dimensions(document_bounds_mm);
      const excess = {
        width: Math.max(0, size.width - usableSize.width),
        height: Math.max(0, size.height - usableSize.height),
      };
      return { part, role, size_mm: size, excess_mm: excess, fits: !clipped(excess) };
    });
  return pieces.length ? { usable_size_mm: usableSize, all_pieces_fit: pieces.every(piece => piece.fits), pieces } : null;
}

export function checkProjection(bytes, area, reference, { report: scale, metricBounds }) {
  const usable = readArea(area);
  const report = {
    status: 'indeterminate', reason: null, area, usable_bounds_mm: usable,
    reference, scale, features: null, cut_fit: null,
  };
  if (scale.status === 'indeterminate') return { ...report, reason: scale.reason };
  if (scale.status !== 'pass' || scale.units_per_mm.some(ratio => Math.abs(ratio - 1) > GEOMETRY_TOLERANCE_MM))
    return { ...report, status: 'mismatch', reason: 'source_scale_not_1_to_1' };
  if (!reference.matches_export)
    return { ...report, reason: 'svg_not_committed_export' };
  if (!metricBounds)
    return { ...report, reason: 'unsupported_metric_placement' };

  let contours;
  try {
    contours = projectionContours(bytes.toString('utf8'));
  } catch (error) {
    throw new DomainError(error.code || 'INVALID_SVG', error.message);
  }
  const [viewX, viewY] = scale.view_box;
  const viewport = [0, 0, ...scale.viewport_mm];
  const origin = area.origin_mm;
  const features = [...contours, { part: null, role: 'metric_reference', bounds: metricBounds }].map(item => {
    const document = item.bounds.map((value, index) =>
      (value - (index % 2 === 0 ? viewX : viewY)) / scale.units_per_mm[index % 2]);
    const projected = document.map((value, index) => value + origin[index % 2]);
    requireThat(document.every(Number.isFinite) && projected.every(Number.isFinite), 'INVALID_INPUT',
      'Projection bounds could not be expressed as finite millimetres.');
    const viewportOverflow = excess(document, viewport), projectionOverflow = excess(projected, usable);
    return {
      part: item.part, role: item.role, document_bounds_mm: document, projection_bounds_mm: projected,
      svg_viewport_overflow_mm: viewportOverflow, usable_area_overflow_mm: projectionOverflow,
    };
  });
  const reason = features.some(item => clipped(item.svg_viewport_overflow_mm)) ? 'outside_svg_viewport'
    : features.some(item => clipped(item.usable_area_overflow_mm)) ? 'outside_projection_area' : null;
  return { ...report, status: reason ? 'mismatch' : 'pass', reason, features, cut_fit: cutFit(features, usable) };
}
