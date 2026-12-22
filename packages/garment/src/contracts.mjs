// SPDX-License-Identifier: Apache-2.0
import { createHash } from 'node:crypto';

export const STATE_VERSION = 1;
export const RULESET = 'sandy-straight-geometry-v1';
export const PROFILE = 'sandy-straight-v1';
export const PIECE_IDS = ['sandy.skirt', 'sandy.waistband'];

export class DomainError extends Error {
  constructor(code, message, details = {}) {
    super(message);
    this.code = code;
    this.details = details;
  }
}

export function requireThat(condition, code, message, details) {
  if (!condition) throw new DomainError(code, message, details);
}

function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
  }
  return value;
}

export const sha256 = (text) => createHash('sha256').update(text).digest('hex');
export const digest = (value) => sha256(JSON.stringify(canonical(value)));
export const identifier = (type, value) => `${type}_${digest(value)}`;
export const jsonText = (value) => JSON.stringify(value, null, 2) + '\n';

const limits = { waist: [400, 1600], hips: [400, 2000], waistToFloor: [900, 1200], waistToHips: [100, 400] };
const editableMeasurements = ['waist', 'waistToFloor'];

function inputType(value) {
  if (value === null) return 'null';
  if (Array.isArray(value)) return 'array';
  return typeof value;
}

function requireKeys(object, keys, field, optional = []) {
  const details = { field, required: keys, ...(optional.length ? { optional } : {}) };
  const receivedType = inputType(object);
  requireThat(receivedType === 'object', 'INVALID_INPUT', `Expected supported fields for ${field}.`,
    { ...details, expected_type: 'object', received_type: receivedType });
  const missing = keys.filter(key => !Object.hasOwn(object, key));
  const unexpected = Object.keys(object).filter(key => !keys.includes(key) && !optional.includes(key)).sort();
  requireThat(
    missing.length === 0 && unexpected.length === 0,
    'INVALID_INPUT', `Expected supported fields for ${field}.`,
    { ...details, missing_required_fields: missing, unexpected_fields: unexpected },
  );
}

export function checkSettings(settings) {
  requireKeys(settings, ['profile', 'unit', 'measurements', 'seam_allowance_mm', 'waistband_overlap_ratio'],
    'settings', ['waistband_finished_height_mm']);
  requireThat(settings.profile === PROFILE, 'UNSUPPORTED_PROFILE', 'The declared pattern profile is unsupported.', {
    supported: PROFILE, received: settings.profile,
  });
  requireThat(settings.unit === 'mm', 'INVALID_INPUT', 'Explicit millimetre units are required.', { field: 'unit' });
  requireKeys(settings.measurements, Object.keys(limits), 'measurements');
  for (const [field, [min, max]] of Object.entries(limits)) {
    const number = settings.measurements[field];
    requireThat(Number.isFinite(number), 'INVALID_INPUT', 'Expected a finite numeric measurement in mm.',
      { field, min, max, expected_type: 'number', received_type: inputType(number) });
    requireThat(number >= min && number <= max, 'INVALID_INPUT',
      'Measurement is outside the supported range in mm.', { field, min, max });
  }
  requireThat([0, 10].includes(settings.seam_allowance_mm), 'UNSUPPORTED_PROFILE', 'Supported seam allowances are 0 and 10 mm.');
  requireThat([0, 0.03].includes(settings.waistband_overlap_ratio), 'UNSUPPORTED_PROFILE', 'Supported overlap ratios are 0 and 0.03.');
  if (Object.hasOwn(settings, 'waistband_finished_height_mm')) {
    requireThat([40, 50].includes(settings.waistband_finished_height_mm), 'UNSUPPORTED_PROFILE',
      'Supported explicit finished waistband heights are 40 and 50 mm.');
  }
  // Absence selects the legacy automatic height without changing canonical settings.
  return settings;
}

export function settingsAfterEdit(settings, field, suppliedValue) {
  const isMeasurement = editableMeasurements.includes(field);
  requireThat(isMeasurement || ['seam_allowance_mm', 'waistband_finished_height_mm'].includes(field),
    'INVALID_INPUT', 'The requested field is not editable.', { field });
  const result = structuredClone(settings);
  if (field === 'waistband_finished_height_mm' && suppliedValue === 'auto') {
    delete result.waistband_finished_height_mm;
    return checkSettings(result);
  }
  const value = typeof suppliedValue === 'number' ? suppliedValue : NaN;
  requireThat(Number.isFinite(value), 'INVALID_INPUT', 'A finite number in mm is required.', { field });
  if (isMeasurement) result.measurements[field] = value;
  else result[field] = value;
  return checkSettings(result);
}

export function settingsAfterMeasurementEdit(settings, changes) {
  requireKeys(changes, ['measurements'], 'measurement edit');
  requireKeys(changes.measurements, editableMeasurements, 'measurement edit measurements');
  return checkSettings({
    ...settings,
    measurements: { ...settings.measurements, ...changes.measurements },
  });
}

export function failure(command, error) {
  const expected = error instanceof DomainError;
  return {
    ok: false,
    command,
    error: {
      code: expected ? error.code : 'IO_ERROR',
      message: error.message,
      details: expected ? error.details : {},
    },
  };
}
