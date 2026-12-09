import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import { verifyExport, verifyGeometry } from './geometry-oracle.mjs';

const testRoot = dirname(fileURLToPath(import.meta.url));
const packageRoot = dirname(testRoot);
const cli = resolve(process.env.ADP_GARMENT_CLI || join(packageRoot, 'bin/adp-garment.mjs'));
const input = join(testRoot, 'fixtures/sandy-synthetic.json');
const outputRoot = resolve(process.env.ADP_GARMENT_TEST_OUTPUT || 'test-output');
const hash = path => createHash('sha256').update(readFileSync(path)).digest('hex');

test('installed CLI: two composable revisions, stale evidence, durable retry, preservation, and measured exports', { timeout: 180_000 }, () => {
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
  const call = (command, args = {}, expectedError = null) => {
    const cliArgs = [cli, command];
    if (command !== 'capability') cliArgs.push('--state', state);
    for (const [key, value] of Object.entries(args)) cliArgs.push(`--${key}`, String(value));
    const child = spawnSync(process.execPath, cliArgs, { encoding: 'utf8', cwd: run, env, timeout: 30_000, maxBuffer: 8 * 1024 * 1024, windowsHide: true });
    const entry = { command, arguments: args, exit_code: child.status, stdout: child.stdout, stderr: child.stderr };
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
    const verification = verifyExport(out, expected);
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

    // Flow 2 composes from the first committed revision and retains its changed waist.
    const c2 = ok('edit', { base: r1.revision_id, field: 'seam_allowance_mm', value: 0, 'operation-id': 'edit-allowance' });
    assert.equal(c2.base_revision, r1.revision_id);
    call('validate', { candidate: c2.candidate_id, 'operation-id': 'allowance-without-regenerate' }, 'ARTIFACT_STALE');
    call('commit', { candidate: c2.candidate_id, validation: v1.validation_id, 'operation-id': 'allowance-with-waist-evidence' }, 'VALIDATION_MISMATCH');
    unchanged(h1);
    const cStale = ok('edit', { base: r1.revision_id, field: 'waist', value: 800, 'operation-id': 'edit-concurrent-waist' });
    const aStale = ok('regenerate', { candidate: cStale.candidate_id, 'operation-id': 'regenerate-concurrent-waist' });
    const vStale = ok('validate', { candidate: cStale.candidate_id, artifact: aStale.artifact_id, 'operation-id': 'validate-concurrent-waist' });
    assert.equal(vStale.passed, true);
    const a2 = ok('regenerate', { candidate: c2.candidate_id, 'operation-id': 'regenerate-allowance' });
    const v2 = ok('validate', { candidate: c2.candidate_id, artifact: a2.artifact_id, 'operation-id': 'validate-allowance' });
    assert.equal(v2.passed, true);
    const r2 = ok('commit', { candidate: c2.candidate_id, validation: v2.validation_id, 'operation-id': 'commit-allowance' });
    const h2 = head();
    assert.equal(h2.revision_id, r2.revision_id);
    assert.notEqual(r2.revision_id, r1.revision_id);
    call('commit', { candidate: cStale.candidate_id, validation: vStale.validation_id, 'operation-id': 'commit-concurrent-waist' }, 'REVISION_CONFLICT');
    unchanged(h2);
    const finalExport = exported(r2.revision_id, 'waist-780-sa0', { waist: 780, sa: 0 });
    assert.ok(Math.abs(waistExport.verification.measurements.waist_arc_mm - baseline.verification.measurements.waist_arc_mm - 20) < 0.02);
    assert.equal(finalExport.verification.measurements.waist_arc_mm, waistExport.verification.measurements.waist_arc_mm, 'Allowance edit must retain the waist seam');
    assert.notEqual(hash(join(baseline.out, 'pattern.svg')), hash(join(waistExport.out, 'pattern.svg')));
    assert.notEqual(hash(join(waistExport.out, 'pattern.svg')), hash(join(finalExport.out, 'pattern.svg')));
    const historical = exported(r0.revision_id, 'historical-base-after-failures', { waist: 760, sa: 10 });
    for (const name of ['pattern.json', 'pattern.svg']) assert.equal(hash(join(historical.out, name)), hash(join(baseline.out, name)), 'Prior committed artifacts must be byte-preserved');
    assert.deepEqual(call('commit', commit1Args), commit1Envelope, 'Retry after later commits must return the original receipt');
    unchanged(h2);
    const commitStatus = ok('status', { 'operation-id': 'commit-waist' });
    assert.deepEqual(commitStatus.response, commit1Envelope);
    call('commit', { ...commit1Args, candidate: c2.candidate_id, validation: v2.validation_id }, 'OPERATION_ID_CONFLICT');
    unchanged(h2);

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
    success = true;
  } finally {
    receipt.passed = success;
    receipt.finished_at = new Date().toISOString();
    // Keep actual command envelopes and numerical observations as auditable JSON receipts.
    writeFileSync(join(run, 'receipt.json'), JSON.stringify(receipt, null, 2) + '\n');
  }
});
