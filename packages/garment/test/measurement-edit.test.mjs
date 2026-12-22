// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { verifyExport } from './geometry-oracle.mjs';

const cli = resolve(process.env.ADP_GARMENT_CLI || fileURLToPath(new URL('../bin/adp-garment.mjs', import.meta.url)));
const fixture = fileURLToPath(new URL('../examples/sandy.json', import.meta.url));
const output = resolve(process.env.ADP_GARMENT_TEST_OUTPUT || 'test-output');
const read = file => JSON.parse(readFileSync(file, 'utf8'));
const sha256 = file => createHash('sha256').update(readFileSync(file)).digest('hex');
const pair = (waist, waistToFloor) => ({ measurements: { waist, waistToFloor } });

test('one Sandy candidate applies both measurements, with atomic rejection and replay', { timeout: 120_000 }, () => {
  mkdirSync(output, { recursive: true });
  const work = mkdtempSync(join(output, 'measurement-edit-'));
  const state = join(work, 'state.json');
  const commands = [];
  const out = {};
  const write = (name, value) => {
    const file = join(work, name);
    writeFileSync(file, JSON.stringify(value, null, 2) + '\n', { flag: 'wx' });
    return file;
  };
  const call = (command, args = {}, error = null) => {
    const argv = [cli, command, '--state', state];
    for (const [key, value] of Object.entries(args)) argv.push(`--${key}`, String(value));
    const child = spawnSync(process.execPath, argv, { cwd: work, encoding: 'utf8', timeout: 30_000,
      env: { ...process.env, TMP: work, TEMP: work, NODE_DISABLE_COMPILE_CACHE: '1' } });
    commands.push({ command, argv, exit_code: child.status, stdout: child.stdout, stderr: child.stderr });
    assert.ifError(child.error);
    const reply = JSON.parse(child.stdout);
    assert.equal(reply.command, command);
    assert.equal(child.status, error ? 1 : 0, child.stdout + child.stderr);
    assert.equal(reply.ok, !error, child.stdout);
    if (error) assert.equal(reply.error.code, error);
    return reply;
  };
  const ok = (command, args) => call(command, args).result;
  const domain = ({ operations, ...data }) => data;

  try {
    const stock = read(fixture);
    const { waistToHips, ...withoutHipDepth } = stock.measurements;
    const frontAndBack = { waistToHipsFront: 190, waistToHipsBack: 230 };
    const required = ['waist', 'hips', 'waistToFloor', 'waistToHips'];
    const initDetails = (name, measurements) => {
      const input = write(`${name}.json`, { ...stock, measurements });
      const rejected = call('init', { input, 'operation-id': name }, 'INVALID_INPUT');
      assert.equal(existsSync(state), false, 'Invalid measurement input must not create state');
      return rejected.error.details;
    };
    assert.deepEqual(initDetails('front-back-without-scalar', { ...withoutHipDepth, ...frontAndBack }), {
      field: 'measurements', required, missing_required_fields: ['waistToHips'],
      unexpected_fields: ['waistToHipsBack', 'waistToHipsFront'],
    });
    assert.deepEqual(initDetails('front-back-as-object', {
      ...withoutHipDepth, waistToHips: { front: 190, back: 230 },
    }), { field: 'waistToHips', min: 100, max: 400, expected_type: 'number', received_type: 'object' });
    assert.deepEqual(initDetails('measurements-array', [waistToHips]), {
      field: 'measurements', required, expected_type: 'object', received_type: 'array',
    });
    const head = ok('init', { input: fixture, 'operation-id': 'init' });
    const original = join(work, 'original');
    const originalArgs = { revision: head.revision_id, out: original, 'operation-id': 'export-original' };
    const originalExport = ok('export', originalArgs);
    const first = read(state);
    const originalSvg = sha256(join(original, 'pattern.svg'));
    const originalManifest = sha256(join(original, 'manifest.json'));
    out.before = verifyExport(original, { waist: 760, waistToFloor: 1030, sa: 10 },
      { revisionId: head.revision_id, settings: head.settings });
    out.snapshotBefore = write('before-state.json', first);

    const request = (input, id) => ({ base: head.revision_id, input, 'operation-id': id });
    const input = write('measurements.json', pair(800, 1160));
    const badInput = write('bad-length.json', pair(800, 1201));
    const good = request(input, 'pair');
    const bad = request(badInput, 'pair-invalid');
    const rejected = call('edit-measurements', bad, 'INVALID_INPUT');
    assert.deepEqual(rejected.error.details, { field: 'waistToFloor', min: 900, max: 1200 });
    const rejectedState = read(state);
    assert.deepEqual(domain(rejectedState), domain(first), 'Invalid pair must never leave a partial edit');
    assert.equal(Object.keys(rejectedState.operations).length, Object.keys(first.operations).length + 1);
    out.snapshotRejected = write('rejected-state.json', rejectedState);
    const afterRejected = sha256(state);
    assert.deepEqual(ok('status', { 'operation-id': 'pair-invalid' }).response, rejected);
    assert.deepEqual(call('edit-measurements', bad, 'INVALID_INPUT'), rejected);
    assert.equal(sha256(state), afterRejected);

    const created = call('edit-measurements', good);
    const ref = created.result;
    const expected = { ...head.settings, measurements: { ...head.settings.measurements, waist: 800, waistToFloor: 1160 } };
    assert.deepEqual(ref.settings, expected);
    assert.equal(ref.phase, 'needs_regeneration');
    assert.equal(ref.base_revision, head.revision_id);
    assert.equal(ref.artifact_id, null);
    assert.equal(ref.validation_id, null);
    const accepted = read(state);
    const { [ref.candidate_id]: candidate, ...previousCandidates } = accepted.candidates;
    assert.deepEqual(candidate.settings, expected);
    assert.deepEqual(domain({ ...accepted, candidates: previousCandidates }), domain(rejectedState));
    out.snapshotAccepted = write('accepted-state.json', accepted);
    const acceptedHash = sha256(state);
    const reordered = write('same-measurements.json', { measurements: { waistToFloor: 1160, waist: 800 } });
    assert.deepEqual(call('edit-measurements', request(reordered, 'pair')), created);
    call('edit-measurements', request(badInput, 'pair'), 'OPERATION_ID_CONFLICT');
    assert.equal(sha256(state), acceptedHash);

    const editRequired = { field: 'measurement edit measurements', required: ['waist', 'waistToFloor'] };
    for (const [label, body, details] of [
      ['missing', { measurements: { waist: 800 } },
        { ...editRequired, missing_required_fields: ['waistToFloor'], unexpected_fields: [] }],
      ['text', pair(800, '1160'),
        { field: 'waistToFloor', min: 900, max: 1200, expected_type: 'number', received_type: 'string' }],
      ['extra', { measurements: { ...pair(800, 1160).measurements, ...frontAndBack } },
        { ...editRequired, missing_required_fields: [], unexpected_fields: ['waistToHipsBack', 'waistToHipsFront'] }],
    ]) {
      const args = request(write(`${label}.json`, body), label);
      const diagnostic = call('edit-measurements', args, 'INVALID_INPUT');
      assert.deepEqual(diagnostic.error.details, details);
      assert.deepEqual(domain(read(state)), domain(accepted));
      const receiptHash = sha256(state);
      assert.deepEqual(call('edit-measurements', args, 'INVALID_INPUT'), diagnostic);
      assert.equal(sha256(state), receiptHash, 'Replay must preserve the failure receipt bytes');
    }
    const boundary = ok('edit-measurements', request(write('boundary.json', pair(400, 1200)), 'boundary'));
    assert.deepEqual(boundary.settings.measurements, { ...head.settings.measurements, waist: 400, waistToFloor: 1200 });
    assert.deepEqual(ok('inspect'), head);

    const selected = { candidate: ref.candidate_id };
    const draft = ok('regenerate', { ...selected, 'operation-id': 'regenerate' });
    assert.equal(draft.candidate_hash, ref.candidate_hash);
    call('validate', { ...selected, artifact: head.artifact_id, 'operation-id': 'reject-old-artifact' }, 'ARTIFACT_STALE');
    const checked = ok('validate', { ...selected, artifact: draft.artifact_id, 'operation-id': 'validate' });
    assert.equal(checked.passed, true);
    assert.equal(checked.candidate_hash, ref.candidate_hash);
    assert.equal(checked.artifact_id, draft.artifact_id);
    call('commit', { ...selected, validation: head.validation_id, 'operation-id': 'reject-old-validation' }, 'VALIDATION_MISMATCH');
    assert.deepEqual(ok('inspect'), head);
    const commit = { ...selected, validation: checked.validation_id, 'operation-id': 'commit' };
    const revised = ok('commit', commit);
    assert.deepEqual(ok('commit', commit), revised);
    assert.deepEqual(revised.settings, expected);
    assert.equal(revised.parent_revision, head.revision_id);
    assert.deepEqual(ok('inspect'), revised);
    assert.deepEqual(call('edit-measurements', good), created, 'Replay must return its original receipt after commit');
    const committedState = read(state);
    call('edit-measurements', request(input, 'stale-base'), 'REVISION_CONFLICT');
    assert.deepEqual(domain(read(state)), domain(committedState));

    const updated = join(work, 'updated');
    ok('export', { revision: revised.revision_id, out: updated, 'operation-id': 'export-updated' });
    out.after = verifyExport(updated, { waist: 800, waistToFloor: 1160, sa: 10,
      radialLength: 530, bandWidth: 50, nominalLength: 580, hemAllowance: 11.6 },
    { revisionId: revised.revision_id, settings: expected });
    assert.deepEqual(ok('export', originalArgs), originalExport);
    assert.equal(sha256(join(original, 'pattern.svg')), originalSvg);
    assert.equal(sha256(join(original, 'manifest.json')), originalManifest);
    assert.equal(sha256(join(original, 'pattern.json')), originalExport.files['pattern.json']);
    assert.deepEqual(read(input), pair(800, 1160));
    assert.deepEqual(read(badInput), pair(800, 1201));
  } finally {
    write('measurement-evidence.json', { commands, ...out });
  }
});
