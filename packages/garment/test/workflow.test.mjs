import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import { verifyExport, verifyGeometry } from './geometry-oracle.mjs';

const testRoot = dirname(fileURLToPath(import.meta.url));
const packageRoot = dirname(testRoot);
const cli = resolve(process.env.ADP_GARMENT_CLI || join(packageRoot, 'bin/adp-garment.mjs'));
const input = join(testRoot, 'fixtures/sandy-synthetic.json');
const fixtureSettings = JSON.parse(readFileSync(input, 'utf8'));
const outputRoot = resolve(process.env.ADP_GARMENT_TEST_OUTPUT || 'test-output');
const hash = path => createHash('sha256').update(readFileSync(path)).digest('hex');

test('installed CLI: three composable revisions, stale evidence, durable retry, preservation, and measured exports', { timeout: 180_000 }, () => {
  mkdirSync(outputRoot, { recursive: true });
  const run = mkdtempSync(join(outputRoot, 'workflow-'));
  const state = join(run, 'state.json');
  const env = { ...process.env, TEMP: run, TMP: run, NODE_DISABLE_COMPILE_CACHE: '1' };
  delete env.NODE_COMPILE_CACHE;
  const receipt = {
    schema_version: 1, test: 'synthetic-composable-workflows', started_at: new Date().toISOString(),
    cli: relative(packageRoot, cli).replaceAll('\\', '/'), cli_sha256: hash(cli), node: process.version,
    synthetic: true, input_sha256: hash(input), commands: [], independent_exports: [],
    limits: ['One Sandy fixed profile; no physical sewing or fit verification', 'No public discovery or npm Registry claim'],
  };
  const call = (command, args = {}, expectedError = null, statePath = state) => {
    const cliArgs = [cli, command];
    if (command !== 'capability') cliArgs.push('--state', statePath);
    for (const [key, value] of Object.entries(args)) cliArgs.push(`--${key}`, String(value));
    const child = spawnSync(process.execPath, cliArgs, { encoding: 'utf8', cwd: run, env, timeout: 30_000, maxBuffer: 8 * 1024 * 1024, windowsHide: true });
    const entry = { command, arguments: args, state_path: statePath, exit_code: child.status, stdout: child.stdout, stderr: child.stderr };
    receipt.commands.push(entry);
    assert.ifError(child.error);
    let parsed;
    try { parsed = JSON.parse(child.stdout); }
    catch { assert.fail(`${command} did not emit one JSON envelope: ${child.stdout}\n${child.stderr}`); }
    entry.response = parsed;
    assert.equal(parsed.command, command);
    if (expectedError) {
      assert.notEqual(child.status, 0, `${command} must reject ${expectedError}`);
      assert.equal(parsed.ok, false);
      assert.equal(parsed.error.code, expectedError, JSON.stringify(parsed));
      assert.equal(typeof parsed.error.message, 'string');
    } else {
      assert.equal(child.status, 0, `${command}: ${child.stdout}\n${child.stderr}`);
      assert.equal(parsed.ok, true, JSON.stringify(parsed));
      assert.ok(parsed.result);
    }
    return parsed;
  };
  const ok = (command, args) => call(command, args).result;
  const head = () => ok('inspect');
  const unchanged = expected => assert.deepEqual(head(), expected, 'Failure must preserve the committed head');
  const exported = (revision, label, expected) => {
    const out = join(run, label);
    const response = ok('export', { revision, out, 'operation-id': `export-${label}` });
    const settings = structuredClone(fixtureSettings);
    settings.measurements.waist = expected.waist;
    settings.measurements.waistToFloor = expected.waistToFloor ?? 1030;
    settings.seam_allowance_mm = expected.sa;
    assert.equal(response.revision_id, revision);
    assert.deepEqual(response.settings, settings);
    const verification = verifyExport(out, expected, { revisionId: revision, settings });
    receipt.independent_exports.push({ label, revision_id: revision, response, ...verification });
    return { out, verification };
  };
  let success = false;
  try {
    ok('capability');
    const initialArgs = { input, 'operation-id': 'init-base' };
    const initialEnvelope = call('init', initialArgs);
    const r0 = initialEnvelope.result;
    for (const name of ['revision_id', 'artifact_id', 'validation_id']) assert.equal(typeof r0[name], 'string', `init ${name}`);
    assert.deepEqual(call('init', initialArgs), initialEnvelope, 'Retry must reproduce the initial response after a fresh process');
    const initialStatus = ok('status', { 'operation-id': 'init-base' });
    assert.equal(initialStatus.operation_id, 'init-base');
    assert.ok(initialStatus.request);
    assert.deepEqual(initialStatus.response, initialEnvelope);
    const h0 = head();
    assert.equal(h0.revision_id, r0.revision_id);
    const baseline = exported(r0.revision_id, 'base-760-sa10', { waist: 760, sa: 10 });

    // Flow 1: edit the waist. Old evidence must never authorize the target candidate.
    const edit1 = { base: r0.revision_id, field: 'waist', value: 780, 'operation-id': 'edit-waist' };
    const candidateEnvelope = call('edit', edit1);
    const c1 = candidateEnvelope.result;
    assert.equal(c1.base_revision, r0.revision_id);
    assert.equal(typeof c1.candidate_hash, 'string');
    assert.deepEqual(call('edit', edit1), candidateEnvelope, 'Edit retry must not create another candidate');
    call('edit', { ...edit1, value: 790 }, 'OPERATION_ID_CONFLICT');
    unchanged(h0);
    const c1Info = ok('inspect', { candidate: c1.candidate_id });
    assert.equal(c1Info.candidate_hash, c1.candidate_hash);
    assert.equal(c1Info.artifact_id, null);
    call('validate', { candidate: c1.candidate_id, 'operation-id': 'validate-before-regenerate' }, 'ARTIFACT_STALE');
    call('validate', { candidate: c1.candidate_id, artifact: r0.artifact_id, 'operation-id': 'validate-prior-artifact' }, 'ARTIFACT_STALE');
    call('commit', { candidate: c1.candidate_id, validation: r0.validation_id, 'operation-id': 'commit-prior-validation' }, 'VALIDATION_MISMATCH');
    unchanged(h0);
    const a1 = ok('regenerate', { candidate: c1.candidate_id, 'operation-id': 'regenerate-waist' });
    assert.equal(a1.candidate_hash, c1.candidate_hash);
    call('validate', { candidate: c1.candidate_id, artifact: r0.artifact_id, 'operation-id': 'validate-old-after-regenerate' }, 'ARTIFACT_STALE');
    const v1 = ok('validate', { candidate: c1.candidate_id, artifact: a1.artifact_id, 'operation-id': 'validate-waist' });
    assert.equal(v1.passed, true);
    assert.ok(Array.isArray(v1.checks) && v1.checks.length > 0);
    const commit1Args = { candidate: c1.candidate_id, validation: v1.validation_id, 'operation-id': 'commit-waist' };
    const commit1Envelope = call('commit', commit1Args);
    const r1 = commit1Envelope.result;
    assert.notEqual(r1.revision_id, r0.revision_id);
    assert.deepEqual(call('commit', commit1Args), commit1Envelope, 'Commit retry must not add a revision');
    const h1 = head();
    assert.equal(h1.revision_id, r1.revision_id);
    const waistExport = exported(r1.revision_id, 'waist-780-sa10', { waist: 780, sa: 10 });

    // Flow 2 changes length from the waist commit. The elastic-width snap also changes 40 -> 50 mm.
    const rejectedLength = { base: r1.revision_id, field: 'waistToFloor', value: 1201, 'operation-id': 'edit-length-out-of-range' };
    const rejectedLengthEnvelope = call('edit', rejectedLength, 'INVALID_INPUT');
    assert.deepEqual(ok('status', { 'operation-id': rejectedLength['operation-id'] }).response, rejectedLengthEnvelope);
    call('edit', { ...rejectedLength, value: 1160 }, 'OPERATION_ID_CONFLICT');
    unchanged(h1);
    const edit2 = { base: r1.revision_id, field: 'waistToFloor', value: 1160, 'operation-id': 'edit-length' };
    const c2Envelope = call('edit', edit2);
    const c2 = c2Envelope.result;
    assert.equal(c2.base_revision, r1.revision_id);
    assert.equal(c2.settings.measurements.waist, 780);
    assert.equal(c2.settings.measurements.waistToFloor, 1160);
    assert.equal(c2.settings.seam_allowance_mm, 10);
    assert.deepEqual(call('edit', edit2), c2Envelope);
    call('edit', { ...edit2, value: 1150 }, 'OPERATION_ID_CONFLICT');
    const prematureLengthValidation = { candidate: c2.candidate_id, 'operation-id': 'length-before-regenerate' };
    const failedLengthEnvelope = call('validate', prematureLengthValidation, 'ARTIFACT_STALE');
    call('validate', { candidate: c2.candidate_id, artifact: a1.artifact_id, 'operation-id': 'length-with-waist-artifact' }, 'ARTIFACT_STALE');
    call('commit', { candidate: c2.candidate_id, validation: v1.validation_id, 'operation-id': 'length-with-waist-validation' }, 'VALIDATION_MISMATCH');
    unchanged(h1);
    const a2 = ok('regenerate', { candidate: c2.candidate_id, 'operation-id': 'regenerate-length' });
    assert.equal(a2.candidate_hash, c2.candidate_hash);
    assert.deepEqual(call('validate', prematureLengthValidation, 'ARTIFACT_STALE'), failedLengthEnvelope,
      'A saved failure must replay unchanged after regeneration; retry is not a new evaluation');
    assert.deepEqual(ok('status', { 'operation-id': prematureLengthValidation['operation-id'] }).response, failedLengthEnvelope);
    call('validate', { ...prematureLengthValidation, artifact: a2.artifact_id }, 'OPERATION_ID_CONFLICT');
    call('validate', { candidate: c2.candidate_id, artifact: a1.artifact_id, 'operation-id': 'length-old-artifact-after-regenerate' }, 'ARTIFACT_STALE');
    const v2 = ok('validate', { candidate: c2.candidate_id, 'operation-id': 'validate-length-new-attempt' });
    assert.equal(v2.passed, true);
    assert.equal(v2.artifact_id, a2.artifact_id);
    const commit2Args = { candidate: c2.candidate_id, validation: v2.validation_id, 'operation-id': 'commit-length' };
    const commit2Envelope = call('commit', commit2Args);
    const r2 = commit2Envelope.result;
    assert.equal(r2.parent_revision, r1.revision_id);
    assert.deepEqual(call('commit', commit2Args), commit2Envelope);
    const h2 = head();
    assert.equal(h2.revision_id, r2.revision_id);
    // Literal external expectations, not values read from the engine's validator.
    const lengthExpected = { waist: 780, waistToFloor: 1160, sa: 10, nominalLength: 580, bandWidth: 50, radialLength: 530, hemAllowance: 11.6 };
    const lengthExport = exported(r2.revision_id, 'waist-780-length-1160-sa10', lengthExpected);

    // Flow 3 composes from the length commit, preserving both preceding edits.
    const c3 = ok('edit', { base: r2.revision_id, field: 'seam_allowance_mm', value: 0, 'operation-id': 'edit-allowance' });
    assert.equal(c3.base_revision, r2.revision_id);
    assert.equal(c3.settings.measurements.waist, 780);
    assert.equal(c3.settings.measurements.waistToFloor, 1160);
    call('validate', { candidate: c3.candidate_id, 'operation-id': 'allowance-without-regenerate' }, 'ARTIFACT_STALE');
    call('commit', { candidate: c3.candidate_id, validation: v2.validation_id, 'operation-id': 'allowance-with-length-evidence' }, 'VALIDATION_MISMATCH');
    unchanged(h2);
    const cStale = ok('edit', { base: r2.revision_id, field: 'waist', value: 800, 'operation-id': 'edit-concurrent-waist' });
    const aStale = ok('regenerate', { candidate: cStale.candidate_id, 'operation-id': 'regenerate-concurrent-waist' });
    const vStale = ok('validate', { candidate: cStale.candidate_id, artifact: aStale.artifact_id, 'operation-id': 'validate-concurrent-waist' });
    assert.equal(vStale.passed, true);
    const a3 = ok('regenerate', { candidate: c3.candidate_id, 'operation-id': 'regenerate-allowance' });
    const v3 = ok('validate', { candidate: c3.candidate_id, artifact: a3.artifact_id, 'operation-id': 'validate-allowance' });
    assert.equal(v3.passed, true);
    const r3 = ok('commit', { candidate: c3.candidate_id, validation: v3.validation_id, 'operation-id': 'commit-allowance' });
    const h3 = head();
    assert.equal(h3.revision_id, r3.revision_id);
    assert.equal(r3.parent_revision, r2.revision_id);
    assert.notEqual(r3.revision_id, r2.revision_id);
    call('commit', { candidate: cStale.candidate_id, validation: vStale.validation_id, 'operation-id': 'commit-concurrent-waist' }, 'REVISION_CONFLICT');
    unchanged(h3);
    const finalExport = exported(r3.revision_id, 'waist-780-length-1160-sa0', { ...lengthExpected, sa: 0 });
    assert.ok(Math.abs(waistExport.verification.measurements.waist_arc_mm - baseline.verification.measurements.waist_arc_mm - 20) < 0.02);
    assert.equal(finalExport.verification.measurements.waist_arc_mm, waistExport.verification.measurements.waist_arc_mm, 'Allowance edit must retain the waist seam');
    assert.equal(lengthExport.verification.measurements.waist_arc_mm, waistExport.verification.measurements.waist_arc_mm, 'Length edit must retain the waist seam');
    assert.ok(Math.abs(finalExport.verification.measurements.nominal_length_mm - 580) < 1e-7);
    assert.equal(finalExport.verification.measurements.radial_length_mm, lengthExport.verification.measurements.radial_length_mm);
    assert.equal(finalExport.verification.measurements.band_finished_width_mm, 50);
    assert.notEqual(hash(join(baseline.out, 'pattern.svg')), hash(join(waistExport.out, 'pattern.svg')));
    assert.notEqual(hash(join(waistExport.out, 'pattern.svg')), hash(join(lengthExport.out, 'pattern.svg')));
    assert.notEqual(hash(join(lengthExport.out, 'pattern.svg')), hash(join(finalExport.out, 'pattern.svg')));
    const historical = exported(r0.revision_id, 'historical-base-after-failures', { waist: 760, sa: 10 });
    for (const name of ['pattern.json', 'pattern.svg']) assert.equal(hash(join(historical.out, name)), hash(join(baseline.out, name)), 'Prior committed artifacts must be byte-preserved');
    for (const [revision, label, expected, original] of [
      [r1.revision_id, 'historical-waist-after-length-and-allowance', { waist: 780, sa: 10 }, waistExport],
      [r2.revision_id, 'historical-length-after-allowance', lengthExpected, lengthExport],
    ]) {
      const previous = exported(revision, label, expected);
      for (const name of ['pattern.json', 'pattern.svg', 'manifest.json']) {
        assert.equal(hash(join(previous.out, name)), hash(join(original.out, name)), 'Every preceding commit must remain byte-identical');
      }
    }
    assert.deepEqual(call('commit', commit1Args), commit1Envelope, 'Retry after later commits must return the original receipt');
    assert.deepEqual(call('commit', commit2Args), commit2Envelope, 'Length commit retry after allowance must return its saved receipt');
    unchanged(h3);
    const commitStatus = ok('status', { 'operation-id': 'commit-waist' });
    assert.deepEqual(commitStatus.response, commit1Envelope);
    assert.deepEqual(ok('status', { 'operation-id': 'commit-length' }).response, commit2Envelope);
    call('commit', { ...commit1Args, candidate: c2.candidate_id, validation: v2.validation_id }, 'OPERATION_ID_CONFLICT');
    unchanged(h3);

    // Calibrate the external oracle: reject concrete cross-output and geometry faults.
    const pattern0 = JSON.parse(readFileSync(join(baseline.out, 'pattern.json'), 'utf8'));
    const pattern1 = JSON.parse(readFileSync(join(waistExport.out, 'pattern.json'), 'utf8'));
    const svg1 = readFileSync(join(waistExport.out, 'pattern.svg'), 'utf8');
    const staleBand = structuredClone(pattern1);
    staleBand.parts['sandy.waistband'] = pattern0.parts['sandy.waistband'];
    assert.throws(() => verifyGeometry(staleBand, svg1, { waist: 780, sa: 10 }), /band_attachment_mm/);
    const offEdge = structuredClone(pattern1);
    offEdge.parts['sandy.waistband'].points.buttonNotch.y += 5;
    assert.throws(() => verifyGeometry(offEdge, svg1, { waist: 780, sa: 10 }), /band_attachment_mm|attachment_notch/);
    assert.throws(() => verifyGeometry(pattern1, svg1.replace(/width="([\d.]+)mm"/, 'width="1mm"'), { waist: 780, sa: 10 }), /svg_units_per_mm_x/);
    receipt.fault_injections = ['stale waistband', 'attachment notch 5mm off edge', 'SVG physical scale corrupted'];
    // A correct geometry bundle with stale metadata is still an invalid export receipt.
    const expectedLengthSettings = structuredClone(fixtureSettings);
    expectedLengthSettings.measurements.waist = 780;
    expectedLengthSettings.measurements.waistToFloor = 1160;
    assert.throws(() => verifyExport(lengthExport.out, lengthExpected, { revisionId: r1.revision_id }), /Manifest must bind/);
    assert.throws(() => verifyExport(lengthExport.out, lengthExpected, { settings: fixtureSettings }), /Manifest must preserve/);
    const manifestFaultDir = join(run, 'manifest-hash-fault');
    mkdirSync(manifestFaultDir);
    for (const name of ['pattern.json', 'pattern.svg']) writeFileSync(join(manifestFaultDir, name), readFileSync(join(lengthExport.out, name)));
    const badManifest = JSON.parse(readFileSync(join(lengthExport.out, 'manifest.json'), 'utf8'));
    badManifest.files['pattern.svg'] = '0'.repeat(64);
    writeFileSync(join(manifestFaultDir, 'manifest.json'), JSON.stringify(badManifest));
    assert.throws(() => verifyExport(manifestFaultDir, lengthExpected, { revisionId: r2.revision_id, settings: expectedLengthSettings }), /Manifest hash must match pattern.svg/);
    receipt.manifest_fault_injections = ['wrong revision', 'stale settings', 'wrong SVG hash'];

    // A corrupted saved revision cannot substitute its settings for the committed geometry.
    const pending = ok('edit', { base: r3.revision_id, field: 'waist', value: 790, 'operation-id': 'edit-before-corruption' });
    const pendingArtifact = ok('regenerate', { candidate: pending.candidate_id, 'operation-id': 'generate-before-corruption' });
    const pendingEvidence = ok('validate', { candidate: pending.candidate_id, artifact: pendingArtifact.artifact_id,
      'operation-id': 'validate-before-corruption' });
    const sourceHash = hash(state);
    const broken = JSON.parse(readFileSync(state, 'utf8'));
    broken.revisions[r3.revision_id].settings.measurements.waist = 820;
    const brokenPath = join(run, 'corrupted-revision-state.json');
    writeFileSync(brokenPath, JSON.stringify(broken));
    const refusedOut = join(run, 'corrupted-revision-export');
    call('inspect', {}, 'INVALID_STATE', brokenPath);
    call('edit', { base: r3.revision_id, field: 'waist', value: 805, 'operation-id': 'edit-corrupted-revision' }, 'INVALID_STATE', brokenPath);
    call('commit', { candidate: pending.candidate_id, validation: pendingEvidence.validation_id,
      'operation-id': 'commit-onto-corrupted-revision' }, 'INVALID_STATE', brokenPath);
    call('export', { revision: r3.revision_id, out: refusedOut,
      'operation-id': 'export-corrupted-revision' }, 'INVALID_STATE', brokenPath);
    assert.equal(existsSync(refusedOut), false);
    assert.equal(JSON.parse(readFileSync(brokenPath, 'utf8')).head_revision, r3.revision_id);
    assert.equal(hash(state), sourceHash);

    const brokenArtifactState = JSON.parse(readFileSync(state, 'utf8'));
    brokenArtifactState.artifacts[r3.artifact_id].svg = null;
    const brokenArtifactPath = join(run, 'corrupted-committed-artifact-state.json');
    writeFileSync(brokenArtifactPath, JSON.stringify(brokenArtifactState));
    const brokenArtifactOut = join(run, 'corrupted-artifact-export');
    const refusal = call('export', { revision: r3.revision_id, out: brokenArtifactOut,
      'operation-id': 'export-corrupted-committed-artifact' }, 'ARTIFACT_STALE', brokenArtifactPath);
    assert.equal(refusal.error.details.next, 'restore_state_backup');
    assert.equal(existsSync(brokenArtifactOut), false);
    assert.equal(hash(state), sourceHash);
    receipt.persisted_state_fault_injections = ['revision waist changed without changing ID', 'committed SVG replaced with null'];
    success = true;
  } finally {
    receipt.passed = success;
    receipt.finished_at = new Date().toISOString();
    // Keep actual command envelopes and numerical observations as auditable JSON receipts.
    writeFileSync(join(run, 'receipt.json'), JSON.stringify(receipt, null, 2) + '\n');
  }
});
