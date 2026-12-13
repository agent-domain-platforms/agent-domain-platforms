// SPDX-License-Identifier: Apache-2.0
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { verifyExport, verifyGeometry } from './geometry-oracle.mjs';

const packageRoot = dirname(dirname(fileURLToPath(import.meta.url)));
const cli = resolve(process.env.ADP_GARMENT_CLI ?? join(packageRoot, 'bin/adp-garment.mjs'));
const legacyCli = resolve(process.env.ADP_GARMENT_LEGACY_CLI ?? cli);
const outputRoot = resolve(process.env.ADP_GARMENT_TEST_OUTPUT ?? 'test-output');
const readJson = path => JSON.parse(readFileSync(path, 'utf8'));
const hash = bytes => createHash('sha256').update(bytes).digest('hex');

test('edit the folded waistband height and export an independently checked, all-or-nothing size set', { timeout: 180_000 }, () => {
  mkdirSync(outputRoot, { recursive: true });
  const run = mkdtempSync(join(outputRoot, 'height-grading-'));
  const state = join(run, 'state.json');
  const commands = [];
  const exportChecks = {};
  let passed = false;

  function call(command, args = {}, failure = null, executable = cli, statePath = state) {
    const argv = [executable, command];
    if (!['version', '--help'].includes(command)) argv.push('--state', statePath);
    for (const [key, value] of Object.entries(args)) argv.push(`--${key}`, String(value));
    const output = spawnSync(process.execPath, argv, {
      cwd: run, encoding: 'utf8', timeout: 30_000, maxBuffer: 8 * 1024 * 1024, windowsHide: true,
      env: { ...process.env, TMP: run, TEMP: run, NODE_DISABLE_COMPILE_CACHE: '1' },
    });
    commands.push({ argv, exit_code: output.status, stdout: output.stdout, stderr: output.stderr });
    assert.ifError(output.error);
    const envelope = JSON.parse(output.stdout);
    assert.equal(output.status, failure === null ? 0 : 1, output.stdout + output.stderr);
    assert.equal(envelope.ok, failure === null, output.stdout);
    if (failure) {
      assert.equal(envelope.error.code, failure, output.stdout);
      return envelope.error;
    }
    return envelope.result;
  }

  try {
    const versions = [legacyCli, cli].map(executable => call('version', {}, null, executable).version);
    assert.equal(versions[1], '0.1.0-alpha.4');
    if (cli !== legacyCli) assert.equal(versions[0], '0.1.0-alpha.3');
    const help = call('--help');
    assert.equal(help.package.version, versions[1]);
    assert.ok(help.commands.grade && help.commands['export-grade']);
    assert.ok(help.profile.editable_fields.waistband_finished_height_mm);
    const input = join(packageRoot, 'examples', 'sandy.json');
    const init = { input, 'operation-id': 'init' };
    const old = call('init', init, null, legacyCli);
    assert.deepEqual(call('init', init), old);
    assert.equal(Object.hasOwn(old.settings, 'waistband_finished_height_mm'), false);
    const before = join(run, 'original');
    const ex0 = { out: before, revision: old.revision_id, 'operation-id': 'export-original' };
    call('export', ex0, null, legacyCli);
    const oldSvg = hash(readFileSync(join(before, 'pattern.svg')));
    const dimensions = { waist: 760, waistToFloor: 1030, sa: 10, nominalLength: 515, hemAllowance: 10.3 };
    exportChecks.before = verifyExport(before, { ...dimensions, radialLength: 475, bandWidth: 40 });

    const heightEdit = { base: old.revision_id, field: 'waistband_finished_height_mm', value: 50, 'operation-id': 'height' };
    call('edit', { ...heightEdit, value: 47, 'operation-id': 'unsupported-height' }, 'UNSUPPORTED_PROFILE');
    const candidate = call('edit', heightEdit);
    assert.deepEqual(call('edit', heightEdit), candidate);
    call('edit', { ...heightEdit, value: 40 }, 'OPERATION_ID_CONFLICT');
    assert.deepEqual(call('inspect'), old);
    const ref = { candidate: candidate.candidate_id };
    call('validate', { ...ref, artifact: old.artifact_id, 'operation-id': 'old-artifact' }, 'ARTIFACT_STALE');
    const draft = call('regenerate', { ...ref, 'operation-id': 'draft-height' });
    const check = call('validate', { ...ref, artifact: draft.artifact_id, 'operation-id': 'validate-height' });
    call('commit', { ...ref, validation: old.validation_id, 'operation-id': 'old-validation' }, 'VALIDATION_MISMATCH');
    assert.deepEqual(call('inspect'), old);
    const widened = call('commit', { ...ref, validation: check.validation_id, 'operation-id': 'commit-height' });
    const widenedSettings = { ...old.settings, waistband_finished_height_mm: 50 };
    assert.deepEqual(widened.settings, widenedSettings);
    const after = join(run, 'raised-height');
    call('export', { out: after, revision: widened.revision_id, 'operation-id': 'export-height' });
    exportChecks.after = verifyExport(after, { ...dimensions, radialLength: 465, bandWidth: 50 },
      { revisionId: widened.revision_id, settings: widenedSettings });
    call('export', { ...ex0, 'operation-id': 'export-original-after-height' });
    assert.equal(hash(readFileSync(join(before, 'pattern.svg'))), oldSvg);
    assert.equal(exportChecks.before.measurements.waist_arc_mm, exportChecks.after.measurements.waist_arc_mm);
    assert.equal(exportChecks.before.measurements.band_attachment_mm, exportChecks.after.measurements.band_attachment_mm);

    const tablePath = join(packageRoot, 'examples', 'size-table.json');
    const table = readJson(tablePath);
    const bad = structuredClone(table);
    delete bad.sizes[1].measurements.waistToHips;
    const badPath = join(run, 'missing-measurement.json');
    writeFileSync(badPath, JSON.stringify(bad));
    const args = { base: widened.revision_id, input: badPath, 'operation-id': 'grade-bad' };
    const partial = call('grade', args);
    assert.equal(partial.passed, false);
    assert.deepEqual(partial.sizes.map(row => row.passed), [true, false, true]);
    assert.equal(partial.sizes[1].id, 'M');
    assert.equal(partial.sizes[1].error.code, 'INVALID_INPUT');
    assert.ok(partial.adjacent_deltas_mm.every(delta => delta.measurements === null && delta.geometry === null));
    const blocked = join(run, 'incomplete-output');
    const badExportArgs = { grade: partial.grade_id, out: blocked, 'operation-id': 'export-incomplete' };
    const error = call('export-grade', badExportArgs, 'GRADE_VALIDATION_FAILED');
    assert.deepEqual(error.details.failed_size_ids, ['M']);
    assert.equal(existsSync(blocked), false);
    assert.deepEqual(call('export-grade', badExportArgs, 'GRADE_VALIDATION_FAILED'), error);
    assert.deepEqual(call('inspect'), widened);
    call('grade', { ...args, input: tablePath }, 'OPERATION_ID_CONFLICT');

    const corrected = { ...args, input: tablePath, 'operation-id': 'grade-good' };
    const grade = call('grade', corrected);
    assert.equal(grade.passed, true);
    assert.deepEqual(call('grade', corrected), grade);
    assert.deepEqual(call('inspect', { grade: grade.grade_id }), grade);
    assert.deepEqual(call('status', { 'operation-id': 'grade-good' }).response.result, grade);
    assert.deepEqual(grade.adjacent_deltas_mm.map(delta => [delta.from, delta.to, delta.measurements.waist]),
      [['S', 'M', 20], ['M', 'L', 20]]);
    const gradeDir = join(run, 'complete-output');
    const exportArgs = { grade: grade.grade_id, out: gradeDir, 'operation-id': 'export-complete' };
    const complete = call('export-grade', exportArgs);
    assert.deepEqual(call('export-grade', exportArgs), complete);
    assert.deepEqual(call('export-grade', { ...exportArgs, 'operation-id': 'recheck-complete' }), complete);
    const manifest = readJson(join(gradeDir, 'manifest.json'));
    const { out, ...responseManifest } = complete;
    assert.deepEqual(manifest, responseManifest);
    assert.equal(manifest.base_revision, widened.revision_id);
    assert.deepEqual(Object.keys(manifest.files).sort(), ['L', 'M', 'S'].flatMap(id =>
      [`size-${id}.pattern.json`, `size-${id}.pattern.svg`]));
    exportChecks.sizes = table.sizes.map(({ id, measurements }, index) => {
      const { waist, waistToFloor } = measurements;
      const filePrefix = `size-${id}.pattern`;
      const json = readFileSync(join(out, filePrefix + '.json'));
      const svg = readFileSync(join(out, filePrefix + '.svg'));
      assert.equal(hash(json), manifest.files[filePrefix + '.json']);
      assert.equal(hash(svg), manifest.files[filePrefix + '.svg']);
      assert.deepEqual(manifest.sizes[index].settings, { ...widenedSettings, measurements });
      const checked = verifyGeometry(JSON.parse(json), svg.toString(), {
        waist, sa: 10, radialLength: waistToFloor / 2 - 50, nominalLength: waistToFloor / 2,
        bandWidth: 50, hemAllowance: waistToFloor * 0.01,
      });
      return { id, ...checked };
    });
    const observedWaists = exportChecks.sizes.map(row => row.measurements.waist_arc_mm);
    for (let i = 1; i < observedWaists.length; i++) {
      const delta = observedWaists[i] - observedWaists[i - 1];
      assert.ok(Math.abs(delta - 20) < 0.001);
      assert.ok(Math.abs(delta - grade.adjacent_deltas_mm[i - 1].geometry.stitched_waist) < 1e-6);
    }
    const corrupt = readJson(state);
    corrupt.grade_sets[grade.grade_id].records[1].artifact.svg += '\n';
    const corruptPath = join(run, 'corrupt-copy.json');
    writeFileSync(corruptPath, JSON.stringify(corrupt));
    const corruptOut = join(run, 'corrupt-out');
    call('export-grade', { ...exportArgs, out: corruptOut, 'operation-id': 'export-corrupt' },
      'ARTIFACT_STALE', cli, corruptPath);
    assert.equal(existsSync(corruptOut), false);
    assert.deepEqual(call('inspect'), widened);

    const reset = call('edit', { ...heightEdit, base: widened.revision_id, value: 'auto', 'operation-id': 'height-auto' });
    assert.deepEqual(reset.settings, old.settings);
    passed = true;
  } finally {
    writeFileSync(join(run, 'height-and-grading-evidence.json'), JSON.stringify({
      passed, node: process.version, platform: process.platform, arch: process.arch, cli, legacy_cli: legacyCli,
      cli_sha256: hash(readFileSync(cli)), legacy_cli_sha256: hash(readFileSync(legacyCli)),
      fixture: 'synthetic', commands, independent_export_checks: exportChecks,
    }, null, 2) + '\n');
  }
});
