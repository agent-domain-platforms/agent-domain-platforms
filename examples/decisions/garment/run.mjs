// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { isAbsolute, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';

const { values } = parseArgs({ options: { package: { type: 'string' }, out: { type: 'string' } } });
assert.ok(values.package && values.out && isAbsolute(values.package) && isAbsolute(values.out),
  'Usage: node run.mjs --package <absolute installed package root> --out <absolute new directory>');
const pkg = resolve(values.package), out = resolve(values.out);
const cli = join(pkg, 'bin', 'adp-garment.mjs');
const oracle = join(pkg, 'test', 'geometry-oracle.mjs');
const fixture = join(pkg, 'examples', 'sandy.json');
const input = join(out, 'sandy.json'), state = join(out, 'project.json');
const json = file => JSON.parse(readFileSync(file, 'utf8'));
const hash = file => createHash('sha256').update(readFileSync(file)).digest('hex');
const { verifyExport } = await import(pathToFileURL(oracle));
const original = json(fixture);
assert.equal(original.profile, 'sandy-straight-v1');
assert.equal(original.unit, 'mm');
assert.equal(original.measurements.waist, 760);
assert.equal(original.measurements.waistToFloor, 1030);
assert.equal(original.seam_allowance_mm, 10);
assert.equal(original.waistband_overlap_ratio, 0.03);
assert.ok(!Object.hasOwn(original, 'waistband_finished_height_mm'));
const expected = { ...original, measurements: { ...original.measurements, waist: 800, waistToFloor: 1160 } };
mkdirSync(out);
writeFileSync(input, readFileSync(fixture));
const calls = [], observations = [];
const env = { ...process.env, TEMP: out, TMP: out, TMPDIR: out, NODE_DISABLE_COMPILE_CACHE: '1' };

function call(command, flags = {}, rejected) {
  const argv = [cli, command];
  if (command !== 'version') argv.push('--state', state);
  for (const [name, value] of Object.entries(flags)) argv.push('--' + name, String(value));
  const processResult = spawnSync(process.execPath, argv, { cwd: out, env, shell: false,
    encoding: 'utf8', timeout: 45_000, maxBuffer: 8 * 1024 * 1024, windowsHide: true });
  calls.push({ argv: [process.execPath, ...argv], exit_code: processResult.status,
    stdout: processResult.stdout, stderr: processResult.stderr });
  assert.ifError(processResult.error);
  const reply = JSON.parse(processResult.stdout);
  assert.equal(reply.command, command);
  assert.equal(processResult.status, rejected ? 1 : 0, processResult.stdout);
  assert.equal(reply.ok, !rejected, processResult.stdout);
  if (rejected) {
    assert.equal(reply.error.code, rejected, processResult.stdout);
    observations.push({ command, error: rejected, ok: false });
  }
  return reply;
}

const op = (command, id, flags, error) => call(command, { ...flags, 'operation-id': id }, error).result;
const change = (base, field, value, id) => op('edit', id, { base: base.revision_id, field, value });
const regenerate = (candidate, id) => op('regenerate', id, { candidate: candidate.candidate_id });
function validate(candidate, artifact, id) {
  const evidence = op('validate', id, { candidate: candidate.candidate_id, artifact: artifact.artifact_id });
  assert.equal(evidence.passed, true);
  assert.equal(evidence.candidate_id, candidate.candidate_id);
  assert.equal(evidence.artifact_id, artifact.artifact_id);
  return evidence;
}

function publish(revision, label, geometry) {
  const folder = join(out, label);
  op('export', 'export-' + label, { revision: revision.revision_id, out: folder });
  const manifest = json(join(folder, 'manifest.json'));
  for (const key of ['artifact_id', 'validation_id', 'candidate_hash']) assert.equal(manifest[key], revision[key]);
  return verifyExport(folder, geometry, { revisionId: revision.revision_id, settings: revision.settings });
}

const version = call('version').result.version;
assert.equal(version, '0.1.0-alpha.4');
assert.equal(json(join(pkg, 'package.json')).version, version);
const initial = op('init', 'start', { input });
const before = publish(initial, 'before', { waist: 760, waistToFloor: 1030, sa: 10,
  radialLength: 475, bandWidth: 40, nominalLength: 515, hemAllowance: 10.3 });
const widthCandidate = change(initial, 'waist', 800, 'edit-waist');
const widthArtifact = regenerate(widthCandidate, 'draft-waist');
const widthCheck = validate(widthCandidate, widthArtifact, 'validate-waist');
const width = op('commit', 'commit-waist', { candidate: widthCandidate.candidate_id, validation: widthCheck.validation_id });
assert.deepEqual(width.settings, { ...original, measurements: { ...original.measurements, waist: 800 } });

const target = change(width, 'waistToFloor', 1160, 'edit-length');
const alternative = change(width, 'waistToFloor', 1150, 'edit-alternative');
const targetArtifact = regenerate(target, 'draft-length');
const otherArtifact = regenerate(alternative, 'draft-alternative');
const otherCheck = validate(alternative, otherArtifact, 'validate-alternative');
const lengthCheck = validate(target, targetArtifact, 'validate-length');

const committedBeforeFailures = json(state).revisions;
for (const [name, artifact, validation] of [['prior-revision', widthArtifact, widthCheck],
  ['different-candidate', otherArtifact, otherCheck]]) {
  op('validate', 'reject-artifact-' + name, { candidate: target.candidate_id, artifact: artifact.artifact_id }, 'ARTIFACT_STALE');
  op('commit', 'reject-validation-' + name, { candidate: target.candidate_id, validation: validation.validation_id }, 'VALIDATION_MISMATCH');
  assert.equal(call('inspect').result.head_revision, width.revision_id);
  assert.deepEqual(json(state).revisions, committedBeforeFailures);
}

const commit = { candidate: target.candidate_id, validation: lengthCheck.validation_id, 'operation-id': 'commit-length' };
const committed = call('commit', commit);
const final = committed.result;
assert.deepEqual(final.settings, expected);
assert.equal(final.parent_revision, width.revision_id);
const savedHash = hash(state);
assert.deepEqual(call('commit', commit), committed);
assert.equal(hash(state), savedHash);
assert.equal(Object.keys(json(state).revisions).length, Object.keys(committedBeforeFailures).length + 1);
assert.deepEqual(call('status', { 'operation-id': 'commit-length' }).result.response, committed);
call('commit', { ...commit, validation: otherCheck.validation_id }, 'OPERATION_ID_CONFLICT');
op('commit', 'reject-stale-base', { candidate: alternative.candidate_id, validation: otherCheck.validation_id }, 'REVISION_CONFLICT');
assert.equal(call('inspect').result.head_revision, final.revision_id);
assert.deepEqual(json(state).revisions, { ...committedBeforeFailures, [final.revision_id]: json(state).revisions[final.revision_id] });
for (const file of before.files) assert.equal(hash(join(out, 'before', file.name)), file.sha256);
assert.equal(hash(input), hash(fixture));

const after = publish(final, 'after', { waist: 800, waistToFloor: 1160, sa: 10,
  radialLength: 530, bandWidth: 50, nominalLength: 580, hemAllowance: 11.6 });
const round = n => Number(n.toFixed(6));
function summary(bundle, settings) {
  const m = bundle.measurements;
  return {
    waist_mm: settings.measurements.waist, waist_to_floor_mm: settings.measurements.waistToFloor,
    nominal_length_mm: round(m.nominal_length_mm), radial_skirt_mm: round(m.radial_length_mm),
    finished_waistband_height_mm: round(m.band_finished_width_mm),
    waistband_attachment_mm: round(m.band_attachment_mm),
    skirt_waist_json_mm: round(m.waist_arc_mm), skirt_waist_svg_mm: round(m.svg_waist_arc_mm),
    sewn_pair_residual_json_mm: round(m.waist_arc_mm - m.band_attachment_mm),
    sewn_pair_residual_svg_mm: round(m.svg_waist_arc_mm - m.band_attachment_mm),
  };
}
const result = {
  domain: 'garment', package_version: version, profile: original.profile, synthetic: true,
  before: summary(before, original), after: summary(after, expected),
  rejections: {
    prior_revision_artifact: 'ARTIFACT_STALE', other_candidate_artifact: 'ARTIFACT_STALE',
    prior_revision_validation: 'VALIDATION_MISMATCH', other_candidate_validation: 'VALIDATION_MISMATCH',
    changed_payload_same_id: 'OPERATION_ID_CONFLICT', stale_candidate_base: 'REVISION_CONFLICT',
  },
  preserved_committed_revisions_on_rejection: true,
  exact_commit_replay_added_no_revision: true,
  limits: ['Two successive single-field commits', 'Digital geometry only', 'No projector, fabric or fit verification'],
};
const verification = {
  task_id: 'alpha9-garment-example', status: 'passed', package_version: version,
  command: process.argv, node: process.version, platform: process.platform,
  cli_path: cli, cli_sha256: hash(cli), fixture_sha256: hash(input),
  geometry_reader: { path: oracle, sha256: hash(oracle) }, commands: calls, expected_rejections: observations,
  production_seam_checks: lengthCheck.checks.filter(check => [
    'skirt.assembled_waist_mm', 'waistband.attachment_mm', 'seam_pair.residual_mm', 'svg.waist_arc_mm',
  ].includes(check.id)),
  exports: { before, after }, result,
};
writeFileSync(join(out, 'verification.json'), JSON.stringify(verification, null, 2) + '\n');
writeFileSync(join(out, 'public-result.json'), JSON.stringify(result, null, 2) + '\n');
console.log(JSON.stringify(result));
