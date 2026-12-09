import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { verifyExport, segments, segmentLength } from './geometry-oracle.mjs';

const testRoot = dirname(fileURLToPath(import.meta.url));
const cli = resolve(process.env.ADP_GARMENT_CLI || join(testRoot, '../bin/adp-garment.mjs'));
const outputRoot = resolve(process.env.ADP_GARMENT_TEST_OUTPUT || 'test-output');

function assertBevel(ops) {
  assert.equal(ops.at(-1).type, 'close');
  assert.ok(ops.every(op => ['move', 'line', 'close'].includes(op.type)));
  const points = ops.filter(op => op.to).map(op => op.to);
  assert.equal(new Set(points.map(p => `${p.x},${p.y}`)).size, 8, 'Bevel requires eight distinct vertices');
  assert.equal(points.length, 8);
  const edges = segments(ops).map(segmentLength).sort((a, b) => a - b);
  const expected = [Math.SQRT2 * 10, Math.SQRT2 * 10, Math.SQRT2 * 10, Math.SQRT2 * 10, 80, 80, 400, 400];
  assert.equal(edges.length, expected.length);
  edges.forEach((length, i) => assert.ok(Math.abs(length - expected[i]) < 1e-7, `Bevel edge ${i}`));
  // All pairwise distances make this comparison invariant to translation/rotation.
  const reference = [[-210, -40], [-210, 40], [-200, 50], [200, 50], [210, 40], [210, -40], [200, -50], [-200, -50]];
  const distances = points => points.flatMap((a, i) => points.slice(i + 1).map(b => Math.hypot(a[0] - b[0], a[1] - b[1]))).sort((a, b) => a - b);
  const observedDistances = distances(points.map(p => [p.x, p.y]));
  distances(reference).forEach((value, i) => assert.ok(Math.abs(value - observedDistances[i]) < 1e-7, `Bevel pairwise distance ${i}`));
  return { vertex_count: 8, edge_lengths_mm: edges, reference_vertices_mm: reference, pairwise_distances_mm: observedDistances };
}

test('lower-bound profile preserves an eight-vertex bevel then composes a zero-allowance revision', { timeout: 90_000 }, () => {
  mkdirSync(outputRoot, { recursive: true });
  const run = mkdtempSync(join(outputRoot, 'bevel-'));
  const input = join(run, 'input.json'), state = join(run, 'state.json');
  const fixture = { profile: 'sandy-straight-v1', unit: 'mm', measurements: { waist: 400, hips: 950, waistToFloor: 900, waistToHips: 200 }, seam_allowance_mm: 10, waistband_overlap_ratio: 0 };
  writeFileSync(input, JSON.stringify(fixture));
  const receipt = { schema_version: 1, test: 'lower-bound-bevel-regression', synthetic: true, fixture, commands: [], exports: [] };
  const env = { ...process.env, TEMP: run, TMP: run, NODE_DISABLE_COMPILE_CACHE: '1' };
  delete env.NODE_COMPILE_CACHE;
  const invoke = (command, args) => {
    const child = spawnSync(process.execPath, [cli, command, '--state', state, ...Object.entries(args).flatMap(([k, v]) => [`--${k}`, String(v)])], { encoding: 'utf8', cwd: run, env, timeout: 30_000, windowsHide: true });
    receipt.commands.push({ command, request: args, exit_code: child.status, stdout: child.stdout, stderr: child.stderr });
    assert.ifError(child.error);
    assert.equal(child.status, 0, `${command}: ${child.stdout}\n${child.stderr}`);
    const envelope = JSON.parse(child.stdout); assert.equal(envelope.ok, true);
    return envelope.result;
  };
  try {
    const init = invoke('init', { input, 'operation-id': 'bevel-init' });
    const out10 = join(run, 'sa10');
    invoke('export', { revision: init.revision_id, out: out10, 'operation-id': 'bevel-export10' });
    const ideal = { waist: 400, sa: 10, radialLength: 410, bandWidth: 40, overlapRatio: 0, hemAllowance: 9 };
    receipt.exports.push(verifyExport(out10, ideal, { revisionId: init.revision_id, settings: fixture }));
    const pattern = JSON.parse(readFileSync(join(out10, 'pattern.json'), 'utf8'));
    receipt.bevel = assertBevel(pattern.parts['sandy.waistband'].paths.sa.ops);
    const rectangle = [{ type: 'move', to: { x: -210, y: -50 } }, ...[[210, -50], [210, 50], [-210, 50]].map(([x, y]) => ({ type: 'line', to: { x, y } })), { type: 'close' }];
    assert.throws(() => assertBevel(rectangle), /eight distinct vertices/);
    // Separate production-validator regression. This is not the independent export oracle.
    // Invoke verify directly in a fresh child so hash guards cannot mask a numerical defect.
    const corrupted = structuredClone(pattern);
    corrupted.parts['sandy.waistband'].paths.sa.ops = rectangle;
    const verifierUrl = pathToFileURL(resolve(dirname(cli), '../src/sandy.mjs')).href;
    const program = `import { readFileSync } from 'node:fs'; const { verify } = await import(${JSON.stringify(verifierUrl)}); const payload = JSON.parse(readFileSync(0, 'utf8')); process.stdout.write(JSON.stringify(verify(payload.settings, payload.pattern, payload.svg)));`;
    const numerical = spawnSync(process.execPath, ['--input-type=module', '-e', program], {
      encoding: 'utf8', cwd: run, env, timeout: 30_000, windowsHide: true,
      input: JSON.stringify({ settings: fixture, pattern: corrupted, svg: readFileSync(join(out10, 'pattern.svg'), 'utf8') }),
    });
    assert.ifError(numerical.error);
    assert.equal(numerical.status, 0, numerical.stderr);
    const rejection = JSON.parse(numerical.stdout);
    assert.equal(rejection.passed, false);
    assert.equal(rejection.checks.find(check => check.id === 'waistband.sa_outline')?.passed, false,
      'Numerical outline validator must reject a bbox rectangle independently of SVG disagreement');
    receipt.production_validator_regression = { fault: 'four bbox corners replace eight bevel vertices', result: rejection };
    const candidate = invoke('edit', { base: init.revision_id, field: 'seam_allowance_mm', value: 0, 'operation-id': 'bevel-edit0' });
    const artifact = invoke('regenerate', { candidate: candidate.candidate_id, 'operation-id': 'bevel-generate0' });
    const validation = invoke('validate', { candidate: candidate.candidate_id, artifact: artifact.artifact_id, 'operation-id': 'bevel-validate0' });
    assert.equal(validation.passed, true);
    const committed = invoke('commit', { candidate: candidate.candidate_id, validation: validation.validation_id, 'operation-id': 'bevel-commit0' });
    const out0 = join(run, 'sa0');
    invoke('export', { revision: committed.revision_id, out: out0, 'operation-id': 'bevel-export0' });
    receipt.exports.push(verifyExport(out0, { ...ideal, sa: 0 }, { revisionId: committed.revision_id, settings: { ...fixture, seam_allowance_mm: 0 } }));
    assert.equal(receipt.exports[0].measurements.waist_arc_mm, receipt.exports[1].measurements.waist_arc_mm);
    receipt.passed = true;
  } finally {
    receipt.passed ??= false;
    writeFileSync(join(run, 'receipt.json'), JSON.stringify(receipt, null, 2) + '\n');
  }
});
