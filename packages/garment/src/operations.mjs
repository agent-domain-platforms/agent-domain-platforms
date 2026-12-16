// SPDX-License-Identifier: Apache-2.0
import fs from 'node:fs';
import path from 'node:path';
import { randomUUID } from 'node:crypto';
import {
  checkSettings, digest, DomainError, identifier, jsonText, PIECE_IDS, requireThat,
  RULESET, settingsAfterEdit, settingsAfterMeasurementEdit, sha256, STATE_VERSION,
} from './contracts.mjs';
import { ENGINE_VERSION, generate, verify } from './sandy.mjs';

function objectById(collection, id, type) {
  requireThat(Object.hasOwn(collection, id), `${type}_NOT_FOUND`, 'Unknown object reference.', { id });
  return collection[id];
}

function createCandidate(projectId, baseRevision, settings, operationId) {
  const candidateHash = digest({ project_id: projectId, base_revision: baseRevision, settings });
  return {
    candidate_id: identifier('candidate', { candidateHash, operationId }),
    candidate_hash: candidateHash,
    base_revision: baseRevision,
    settings,
    artifact_id: null,
    validation_id: null,
    committed_revision: null,
  };
}

function assertCandidate(state, candidate) {
  const hash = digest({ project_id: state.project_id, base_revision: candidate.base_revision, settings: candidate.settings });
  requireThat(candidate.candidate_hash === hash, 'INVALID_STATE', 'Candidate settings no longer match the recorded hash.');
}

function createArtifact(candidate) {
  let output;
  try {
    output = generate(candidate.settings);
  } catch (error) {
    throw new DomainError('ENGINE_FAILED', 'The pinned Sandy engine did not produce a pattern.', { reason: error.message });
  }
  const { pattern, svg } = output;
  const binding = {
    candidate_id: candidate.candidate_id,
    candidate_hash: candidate.candidate_hash,
    engine_version: ENGINE_VERSION,
    pattern_sha256: sha256(jsonText(pattern)),
    svg_sha256: sha256(svg),
  };
  return { artifact_id: identifier('artifact', binding), ...binding, pattern, svg };
}

function assertArtifact(candidate, artifact) {
  const { artifact_id: id, pattern, svg, ...binding } = artifact;
  requireThat(
    id === identifier('artifact', binding) && artifact.candidate_id === candidate.candidate_id &&
      artifact.candidate_hash === candidate.candidate_hash && artifact.engine_version === ENGINE_VERSION &&
      pattern && typeof pattern === 'object' && !Array.isArray(pattern) && typeof svg === 'string' &&
      artifact.pattern_sha256 === sha256(jsonText(pattern)) && artifact.svg_sha256 === sha256(svg),
    'ARTIFACT_STALE', 'Artifact content or binding does not match this candidate.',
    { candidate_id: candidate.candidate_id, artifact_id: id,
      next: candidate.committed_revision ? 'restore_state_backup' : 'regenerate' },
  );
}

function createValidation(candidate, artifact) {
  let evaluated;
  try {
    evaluated = verify(candidate.settings, artifact.pattern, artifact.svg);
  } catch (error) {
    evaluated = { passed: false, checks: [{ id: 'read_geometry', passed: false, message: error.message }] };
  }
  const evidence = {
    candidate_id: candidate.candidate_id,
    candidate_hash: candidate.candidate_hash,
    artifact_id: artifact.artifact_id,
    ruleset: RULESET,
    passed: evaluated.passed === true && evaluated.checks.length > 0 && evaluated.checks.every(check => check.passed === true),
    checks: evaluated.checks,
  };
  return { validation_id: identifier('validation', evidence), ...evidence };
}

function assertPassed(validation) {
  requireThat(validation.passed, 'VALIDATION_FAILED', 'Independent geometry checks did not pass.', {
    validation_id: validation.validation_id, checks: validation.checks, next: 'inspect',
  });
}

function makeRevision(candidate, artifact, validation) {
  const fields = {
    parent_revision: candidate.base_revision,
    candidate_id: candidate.candidate_id,
    candidate_hash: candidate.candidate_hash,
    artifact_id: artifact.artifact_id,
    validation_id: validation.validation_id,
    settings: candidate.settings,
  };
  return { revision_id: identifier('revision', fields), ...fields };
}

function getRevision(state, id) {
  const revision = objectById(state.revisions, id, 'REVISION');
  const details = { revision_id: id, next: 'restore_state_backup' };
  requireThat(revision && typeof revision === 'object' && !Array.isArray(revision),
    'INVALID_STATE', 'The committed revision record is malformed.', details);
  const { revision_id: savedId, ...fields } = revision;
  requireThat(savedId === id && id === identifier('revision', fields),
    'INVALID_STATE', 'Committed revision contents no longer match the revision ID.', details);
  const candidate = Object.hasOwn(state.candidates, revision.candidate_id) && state.candidates[revision.candidate_id];
  requireThat(candidate && candidate.candidate_id === revision.candidate_id &&
    candidate.committed_revision === id && candidate.base_revision === revision.parent_revision &&
    candidate.candidate_hash === revision.candidate_hash && candidate.artifact_id === revision.artifact_id &&
    candidate.validation_id === revision.validation_id && candidate.settings && revision.settings &&
    digest(candidate.settings) === digest(revision.settings),
    'INVALID_STATE', 'Committed revision no longer matches its candidate and evidence references.', details);
  assertCandidate(state, candidate);
  return revision;
}

function summarizeRevision(state, revision) {
  return { project_id: state.project_id, head_revision: state.head_revision, ...revision, piece_ids: PIECE_IDS };
}

export function initialize(settings, operationId) {
  checkSettings(settings);
  const projectId = `project_${randomUUID()}`;
  const candidate = createCandidate(projectId, null, settings, operationId);
  const artifact = createArtifact(candidate);
  const validation = createValidation(candidate, artifact);
  assertPassed(validation);
  const revision = makeRevision(candidate, artifact, validation);
  candidate.artifact_id = artifact.artifact_id;
  candidate.validation_id = validation.validation_id;
  candidate.committed_revision = revision.revision_id;

  const state = {
    schema_version: STATE_VERSION,
    project_id: projectId,
    head_revision: revision.revision_id,
    revisions: { [revision.revision_id]: revision },
    candidates: { [candidate.candidate_id]: candidate },
    artifacts: { [artifact.artifact_id]: artifact },
    validations: { [validation.validation_id]: validation },
    operations: {},
  };
  return { state, result: summarizeRevision(state, revision) };
}

export function inspect(state, { candidate, revision, grade }) {
  if (grade !== undefined) return getGrade(state, grade).result;
  if (candidate !== undefined) {
    const value = objectById(state.candidates, candidate, 'CANDIDATE');
    const validation = state.validations[value.validation_id];
    let phase = 'needs_regeneration';
    if (value.committed_revision) phase = 'committed';
    else if (validation) phase = validation.passed ? 'validated' : 'validation_failed';
    else if (value.artifact_id) phase = 'needs_validation';
    return { project_id: state.project_id, head_revision: state.head_revision, ...value, phase, piece_ids: PIECE_IDS };
  }
  return summarizeRevision(state, getRevision(state, revision ?? state.head_revision));
}

function assertOpen(candidate) {
  requireThat(!candidate.committed_revision, 'CANDIDATE_COMMITTED', 'This candidate has already been committed.', {
    revision_id: candidate.committed_revision, next: 'edit',
  });
}

function edit(state, base, operationId, updateSettings) {
  const revision = getRevision(state, base);
  requireThat(base === state.head_revision, 'REVISION_CONFLICT', 'Editing requires the current committed revision.', {
    requested: base, head_revision: state.head_revision, next: 'inspect',
  });
  const settings = updateSettings(revision.settings);
  const candidate = createCandidate(state.project_id, base, settings, operationId);
  state.candidates[candidate.candidate_id] = candidate;
  return inspect(state, { candidate: candidate.candidate_id });
}

function regenerate(state, candidate) {
  assertOpen(candidate);
  assertCandidate(state, candidate);
  const artifact = createArtifact(candidate);
  state.artifacts[artifact.artifact_id] = artifact;
  candidate.artifact_id = artifact.artifact_id;
  candidate.validation_id = null;
  return { candidate_id: candidate.candidate_id, candidate_hash: candidate.candidate_hash, artifact_id: artifact.artifact_id };
}

function validate(state, candidate, requestedArtifact) {
  assertOpen(candidate);
  assertCandidate(state, candidate);
  const artifactId = requestedArtifact ?? candidate.artifact_id;
  requireThat(artifactId && artifactId === candidate.artifact_id, 'ARTIFACT_STALE',
    'Regenerate this candidate before validating it with its current artifact.',
    { requested: artifactId, current: candidate.artifact_id, next: 'regenerate' });
  const artifact = objectById(state.artifacts, artifactId, 'ARTIFACT');
  assertArtifact(candidate, artifact);
  const evidence = createValidation(candidate, artifact);
  state.validations[evidence.validation_id] = evidence;
  candidate.validation_id = evidence.validation_id;
  assertPassed(evidence);
  return evidence;
}

function assertValidation(candidate, artifact, validation) {
  const { validation_id: id, ...evidence } = validation;
  requireThat(
    id === identifier('validation', evidence) && id === candidate.validation_id &&
      validation.candidate_id === candidate.candidate_id && validation.candidate_hash === candidate.candidate_hash &&
      validation.artifact_id === artifact.artifact_id && validation.ruleset === RULESET,
    'VALIDATION_MISMATCH', 'Validation does not bind the current candidate and artifact.', { next: 'validate' },
  );
  assertPassed(validation);
}

function commit(state, candidate, validationId) {
  assertOpen(candidate);
  assertCandidate(state, candidate);
  requireThat(candidate.base_revision === state.head_revision, 'REVISION_CONFLICT',
    'The committed head changed after this candidate was created.',
    { base_revision: candidate.base_revision, head_revision: state.head_revision, next: 'inspect' });
  getRevision(state, state.head_revision);
  requireThat(validationId === candidate.validation_id, 'VALIDATION_MISMATCH',
    'Commit requires the current validation for this candidate.', { next: 'validate' });
  const artifact = objectById(state.artifacts, candidate.artifact_id, 'ARTIFACT');
  const validation = objectById(state.validations, validationId, 'VALIDATION');
  assertArtifact(candidate, artifact);
  assertValidation(candidate, artifact, validation);
  const revision = makeRevision(candidate, artifact, validation);
  state.revisions[revision.revision_id] = revision;
  candidate.committed_revision = revision.revision_id;
  state.head_revision = revision.revision_id;
  return summarizeRevision(state, revision);
}

function matchesBundle(outDir, files) {
  if (!fs.lstatSync(outDir).isDirectory()) return false;
  const actualNames = fs.readdirSync(outDir).sort();
  const expectedNames = Object.keys(files).sort();
  return digest(actualNames) === digest(expectedNames) && expectedNames.every(name => {
    const file = path.join(outDir, name);
    return fs.lstatSync(file).isFile() && fs.readFileSync(file).equals(Buffer.from(files[name]));
  });
}

function exists(entry) {
  try {
    fs.lstatSync(entry);
    return true;
  } catch (error) {
    if (error.code === 'ENOENT') return false;
    throw error;
  }
}

function writeBundle(outDir, files) {
  if (exists(outDir)) {
    requireThat(matchesBundle(outDir, files), 'EXPORT_DESTINATION_EXISTS',
      'The destination already exists with different contents.', { out: outDir });
    return;
  }
  const staging = fs.mkdtempSync(path.join(path.dirname(outDir), '.adp-garment-export-'));
  try {
    for (const [name, content] of Object.entries(files)) {
      fs.writeFileSync(path.join(staging, name), content, { flag: 'wx' });
    }
    fs.renameSync(staging, outDir);
  } catch (error) {
    if (exists(staging)) {
      for (const name of Object.keys(files)) fs.rmSync(path.join(staging, name), { force: true });
      fs.rmdirSync(staging);
    }
    throw error;
  }
}

function committedExport(state, requestedRevision) {
  const revision = getRevision(state, requestedRevision ?? state.head_revision);
  const candidate = objectById(state.candidates, revision.candidate_id, 'CANDIDATE');
  const artifact = objectById(state.artifacts, revision.artifact_id, 'ARTIFACT');
  const validation = objectById(state.validations, revision.validation_id, 'VALIDATION');
  assertCandidate(state, candidate);
  assertArtifact(candidate, artifact);
  assertValidation(candidate, artifact, validation);
  const manifest = {
    project_id: state.project_id,
    revision_id: revision.revision_id,
    candidate_hash: candidate.candidate_hash,
    artifact_id: artifact.artifact_id,
    validation_id: validation.validation_id,
    engine_version: ENGINE_VERSION,
    ruleset: RULESET,
    settings: revision.settings,
    files: { 'pattern.json': artifact.pattern_sha256, 'pattern.svg': artifact.svg_sha256 },
  };
  return { manifest, artifact };
}

export function compareCommittedSvg(state, requestedRevision, fileHash) {
  const { manifest } = committedExport(state, requestedRevision);
  return {
    revision_id: manifest.revision_id, artifact_id: manifest.artifact_id,
    matches_export: manifest.files['pattern.svg'] === fileHash,
  };
}

function exportRevision(state, { revision: requestedRevision, out }) {
  const { manifest, artifact } = committedExport(state, requestedRevision);
  writeBundle(out, { 'pattern.json': jsonText(artifact.pattern), 'pattern.svg': artifact.svg, 'manifest.json': jsonText(manifest) });
  return { ...manifest, out };
}

function checkGradeTable(table) {
  requireThat(table && Object.keys(table).length === 2 && table.unit === 'mm' &&
    Array.isArray(table.sizes) && table.sizes.length === 3,
    'INVALID_INPUT', 'Supply a table with unit mm and exactly three sizes.');
  const used = new Set();
  for (const [index, row] of table.sizes.entries()) {
    const id = row?.id;
    requireThat(typeof id === 'string' && /^[a-z0-9][a-z0-9_-]{0,31}$/i.test(id),
      'INVALID_INPUT', 'Each size needs a safe ID of 1–32 characters.', { index });
    const normalized = id.toLowerCase();
    requireThat(!used.has(normalized), 'INVALID_INPUT', 'Size IDs must be unique ignoring case.', { index, id });
    used.add(normalized);
  }
}

const gradeGeometryChecks = {
  stitched_waist: 'skirt.assembled_waist_mm',
  waistband_attachment: 'waistband.attachment_mm',
  nominal_length: 'skirt.nominal_length_mm',
  skirt_radial_length: 'skirt.side_length_mm',
};

function gradeRow(state, base, row, operationId) {
  const { id, measurements } = row;
  const settings = { ...base.settings, measurements };
  try {
    requireThat(Object.keys(row).length === 2 && Object.hasOwn(row, 'measurements'), 'INVALID_INPUT',
      'Supply exactly id and measurements for this size.');
    checkSettings(settings);
    const rowOperation = identifier('grade-row', { operationId, id });
    const candidate = createCandidate(state.project_id, base.revision_id, settings, rowOperation);
    const artifact = createArtifact(candidate);
    const validation = createValidation(candidate, artifact);
    candidate.artifact_id = artifact.artifact_id;
    candidate.validation_id = validation.validation_id;
    const geometry = validation.passed
      ? Object.fromEntries(Object.entries(gradeGeometryChecks).map(([field, checkId]) =>
        [field, validation.checks.find(check => check.id === checkId).observed]))
      : null;
    return {
      candidate, artifact, validation,
      summary: { id, settings, passed: validation.passed, artifact_id: artifact.artifact_id,
        validation_id: validation.validation_id, geometry_mm: geometry,
        failures: validation.checks.filter(check => !check.passed) },
    };
  } catch (error) {
    if (!(error instanceof DomainError)) throw error;
    return {
      summary: { id, settings, passed: false, artifact_id: null, validation_id: null, geometry_mm: null, failures: [],
        error: { code: error.code, message: error.message, details: error.details } },
    };
  }
}

const subtractDimensions = (left, right) => Object.fromEntries(
  Object.entries(right).map(([key, value]) => [key, value - left[key]]),
);

function gradeSizes(state, { base: baseId, table }, operationId) {
  const base = getRevision(state, baseId);
  checkGradeTable(table);
  const records = table.sizes.map(row => gradeRow(state, base, row, operationId));
  const sizes = records.map(record => record.summary);
  const adjacent_deltas_mm = sizes.slice(1).map((right, index) => {
    const left = sizes[index];
    const comparable = left.passed && right.passed;
    return {
      from: left.id, to: right.id,
      measurements: comparable ? subtractDimensions(left.settings.measurements, right.settings.measurements) : null,
      geometry: comparable ? subtractDimensions(left.geometry_mm, right.geometry_mm) : null,
    };
  });
  const report = { project_id: state.project_id, base_revision: baseId, input_sha256: digest(table),
    passed: sizes.every(row => row.passed), sizes, adjacent_deltas_mm };
  const grade_id = identifier('grade', report);
  const result = { grade_id, ...report };
  state.grade_sets ??= {};
  state.grade_sets[grade_id] = { result, records };
  return result;
}

function getGrade(state, id) {
  const entry = objectById(state.grade_sets ?? {}, id, 'GRADE');
  const { grade_id, ...report } = entry?.result ?? {};
  requireThat(grade_id === id && id === identifier('grade', report) && report.project_id === state.project_id,
    'INVALID_STATE', 'Size set no longer matches its recorded ID.', { grade_id: id });
  getRevision(state, report.base_revision);
  return entry;
}

function exportGrade(state, { grade: id, out }) {
  const { result, records } = getGrade(state, id);
  requireThat(result.passed, 'GRADE_VALIDATION_FAILED', 'All three sizes must pass before export.',
    { grade_id: id, failed_size_ids: result.sizes.filter(row => !row.passed).map(row => row.id), next: 'grade' });
  requireThat(Array.isArray(records) && records.length === result.sizes.length, 'INVALID_STATE',
    'Size set records do not match the report.', { grade_id: id });
  const files = {}, hashes = {};
  for (const [index, record] of records.entries()) {
    const { candidate, artifact, validation } = record ?? {};
    const row = result.sizes[index];
    requireThat(candidate?.base_revision === result.base_revision && digest(candidate.settings) === digest(row.settings) &&
      artifact?.artifact_id === row.artifact_id && validation?.validation_id === row.validation_id,
      'INVALID_STATE', 'Size record references do not match the report.', { grade_id: id, size_id: row.id });
    assertCandidate(state, candidate);
    assertArtifact(candidate, artifact);
    assertValidation(candidate, artifact, validation);
    const prefix = `size-${row.id}.pattern`;
    files[`${prefix}.json`] = jsonText(artifact.pattern);
    files[`${prefix}.svg`] = artifact.svg;
    hashes[`${prefix}.json`] = artifact.pattern_sha256;
    hashes[`${prefix}.svg`] = artifact.svg_sha256;
  }
  const manifest = { ...result, engine_version: ENGINE_VERSION, ruleset: RULESET, files: hashes };
  writeBundle(out, { ...files, 'manifest.json': jsonText(manifest) });
  return { ...manifest, out };
}

export function runOperation(state, command, args, operationId) {
  if (command === 'edit') return edit(state, args.base, operationId,
    settings => settingsAfterEdit(settings, args.field, args.value));
  if (command === 'edit-measurements') return edit(state, args.base, operationId,
    settings => settingsAfterMeasurementEdit(settings, args.changes));
  if (command === 'export') return exportRevision(state, args);
  if (command === 'grade') return gradeSizes(state, args, operationId);
  if (command === 'export-grade') return exportGrade(state, args);
  const candidate = objectById(state.candidates, args.candidate, 'CANDIDATE');
  if (command === 'regenerate') return regenerate(state, candidate);
  if (command === 'validate') return validate(state, candidate, args.artifact);
  return commit(state, candidate, args.validation);
}
