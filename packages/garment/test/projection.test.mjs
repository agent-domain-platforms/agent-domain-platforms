// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const cli = resolve(process.env.ADP_GARMENT_CLI || fileURLToPath(new URL('../bin/adp-garment.mjs', import.meta.url)));
const fixture = fileURLToPath(new URL('../examples/sandy.json', import.meta.url));
const output = resolve(process.env.ADP_GARMENT_TEST_OUTPUT || 'test-output');
const sha = file => createHash('sha256').update(readFileSync(file)).digest('hex');
const near = (actual, expected) => assert.ok(Math.abs(actual - expected) < 1e-6, actual + ' vs ' + expected);

test('committed Sandy projection checks 1:1 contour and marker placement without writing state', { timeout: 120_000 }, () => {
  mkdirSync(output, { recursive: true });
  const dir = mkdtempSync(join(output, 'projection-'));
  const state = join(dir, 'state.json');
  const calls = [];
  const write = (name, text) => {
    const file = join(dir, name);
    writeFileSync(file, text, { flag: 'wx' });
    return file;
  };
  const call = (command, flags, error = null) => {
    const argv = [cli, command, '--state', state,
      ...Object.entries(flags).flatMap(([key, value]) => ['--' + key, String(value)])];
    const child = spawnSync(process.execPath, argv, { cwd: dir, encoding: 'utf8', timeout: 30_000 });
    assert.ifError(child.error);
    const body = JSON.parse(child.stdout);
    calls.push({ command, argv, exit_code: child.status, body });
    assert.equal(child.status, error ? 1 : 0, child.stdout);
    assert.equal(body.ok, !error, child.stdout);
    if (error) assert.equal(body.error.code, error);
    return body.result;
  };
  const allowed = { unit: 'mm', width_mm: 1600, height_mm: 800, margin_mm: 10, origin_mm: [10, 10] };
  const area = (name, changes = {}) => write(name + '.json', JSON.stringify({ ...allowed, ...changes }));
  const check = (svg, placement, flags = {}, error = null) =>
    call('check-projection', { svg, area: placement, ...flags }, error);

  try {
    const base = call('init', { input: fixture, 'operation-id': 'init' });
    const bundle = join(dir, 'bundle');
    const exported = call('export', { out: bundle, 'operation-id': 'export' });
    const original = join(bundle, 'pattern.svg');
    const svg = readFileSync(original, 'utf8');
    const passArea = area('fits');
    const cropArea = area('crops-only-cut', { width_mm: 1550 });
    const shiftedArea = area('margin-left-top', { origin_mm: [0, 0] });
    const exactWidth = area('piece-width-equal', { width_mm: 822.8 });
    const shortWidth = area('piece-width-short', { width_mm: 822.79 });
    const shortHeight = area('piece-height-short', { height_mm: 757.21 });
    const invalidArea = area('wrong-area-unit', { unit: 'cm' });
    const invalidMargin = area('no-usable-area', { margin_mm: 400 });
    const wrongUnit = write('wrong-svg-unit.svg', svg.replace('height="741.22mm"', 'height="74.122cm"'));
    const reduced = write('reduced.svg', svg.replace('viewBox="0 0 1538.02 741.22"', 'viewBox="0 0 3076.04 1482.44"'));
    const missingCut = write('missing-cut.svg', svg.replace(/<path\s+class="fabric sa"[^>]*\/>/, ''));
    assert.ok([wrongUnit, reduced, missingCut].every(file => sha(file) !== sha(original)));

    const inputs = [state, original, join(bundle, 'pattern.json'), join(bundle, 'manifest.json'),
      passArea, cropArea, shiftedArea, exactWidth, shortWidth, shortHeight, invalidArea, invalidMargin,
      wrongUnit, reduced, missingCut];
    const hashes = new Map(inputs.map(file => [file, sha(file)]));
    const fits = check(original, passArea);
    assert.equal(fits.status, 'pass');
    assert.deepEqual(fits.usable_bounds_mm, [10, 10, 1590, 790]);
    assert.deepEqual(fits.reference, { revision_id: base.revision_id, artifact_id: exported.artifact_id, matches_export: true });
    assert.deepEqual(fits.features.map(row => [row.part, row.role]), [
      ['sandy.skirt', 'seam'], ['sandy.skirt', 'cut'], ['sandy.waistband', 'seam'],
      ['sandy.waistband', 'cut'], [null, 'metric_reference'],
    ]);
    assert.deepEqual(fits.cut_fit.usable_size_mm, { width: 1580, height: 780 });
    assert.equal(fits.cut_fit.all_pieces_fit, true);
    const [skirt, band] = fits.cut_fit.pieces;
    assert.equal(fits.cut_fit.pieces.length, 2);
    assert.deepEqual([skirt.part, skirt.role, skirt.fits], ['sandy.skirt', 'cut', true]);
    assert.deepEqual([band.part, band.role, band.fits], ['sandy.waistband', 'cut', true]);
    near(skirt.size_mm.width, 727.22);
    near(skirt.size_mm.height, 737.22);
    near(band.size_mm.width, 802.8);
    near(band.size_mm.height, 100);
    const marker = fits.features.at(-1);
    // The pinned sample marker is x=-50..50, y=430.67..480.67. Layout translates
    // the skirt by about (173.0601, 82.8554), then the field origin adds (10, 10).
    const [left, top, right, bottom] = marker.projection_bounds_mm;
    near(left, 133.060100);
    near(top, 523.525413);
    near(right - left, 100);
    near(bottom - top, 50);
    // The bevel outer right endpoint is at x=412.8, not the seam's x=402.8.
    // Waistband layout translation is 1123.215513 mm and projection origin is 10 mm.
    near(fits.features[3].projection_bounds_mm[2], 1546.0155135);
    const crop = check(original, cropArea);
    assert.equal(crop.status, 'mismatch');
    assert.equal(crop.reason, 'outside_projection_area');
    near(crop.features[3].usable_area_overflow_mm.right, 6.0155135);
    assert.equal(crop.features[2].usable_area_overflow_mm.right, 0);
    assert.deepEqual(crop.cut_fit, { ...fits.cut_fit, usable_size_mm: { width: 1530, height: 780 } });
    const shifted = check(original, shiftedArea);
    assert.equal(shifted.status, 'mismatch');
    near(shifted.features[1].usable_area_overflow_mm.left, 7.99989993);
    near(shifted.features[1].usable_area_overflow_mm.top, 8.00458657);
    assert.deepEqual(shifted.cut_fit, fits.cut_fit, 'Changing the origin changes placement only');

    const equal = check(original, exactWidth);
    assert.equal(equal.reason, 'outside_projection_area');
    assert.equal(equal.cut_fit.usable_size_mm.width, 802.8);
    assert.equal(equal.cut_fit.all_pieces_fit, true);
    const narrow = check(original, shortWidth);
    assert.equal(narrow.reason, equal.reason);
    assert.equal(narrow.cut_fit.all_pieces_fit, false);
    assert.deepEqual(narrow.cut_fit.pieces.map(piece => piece.fits), [true, false]);
    near(narrow.cut_fit.pieces[1].excess_mm.width, 0.01);
    assert.equal(narrow.cut_fit.pieces[1].excess_mm.height, 0);
    const low = check(original, shortHeight);
    assert.equal(low.reason, 'outside_projection_area');
    assert.equal(low.cut_fit.all_pieces_fit, false);
    assert.deepEqual(low.cut_fit.pieces.map(piece => piece.fits), [false, true]);
    near(low.cut_fit.pieces[0].excess_mm.height, 0.01);
    assert.equal(low.cut_fit.pieces[0].excess_mm.width, 0);

    const noMillimetres = check(wrongUnit, passArea);
    assert.equal(noMillimetres.status, 'indeterminate');
    assert.equal(noMillimetres.reason, 'missing_mm_viewport');
    assert.equal(noMillimetres.features, null);
    assert.equal(noMillimetres.cut_fit, null);
    const half = check(reduced, passArea);
    assert.equal(half.status, 'mismatch');
    assert.equal(half.reason, 'source_scale_not_1_to_1');
    assert.deepEqual(half.scale.measured_mm, [50, 25]);
    assert.equal(half.cut_fit, null);
    const changed = check(missingCut, passArea);
    assert.equal(changed.scale.status, 'pass', 'A valid scale marker does not detect the missing cut line');
    assert.equal(changed.status, 'indeterminate');
    assert.equal(changed.reason, 'svg_not_committed_export');
    assert.equal(changed.reference.matches_export, false);
    assert.equal(changed.features, null);
    assert.equal(changed.cut_fit, null);
    check(original, invalidArea, {}, 'INVALID_INPUT');
    check(original, invalidMargin, {}, 'INVALID_INPUT');
    check(original, passArea, { revision: 'revision_unknown' }, 'REVISION_NOT_FOUND');
    assert.deepEqual(check(original, passArea), fits);
    for (const file of inputs) assert.equal(sha(file), hashes.get(file), 'Read-only check changed ' + file);

    const change = call('edit', { base: base.revision_id, field: 'seam_allowance_mm', value: 0, 'operation-id': 'no-sa' });
    const draft = call('regenerate', { candidate: change.candidate_id, 'operation-id': 'regenerate' });
    const evidence = call('validate', { candidate: change.candidate_id, artifact: draft.artifact_id, 'operation-id': 'validate' });
    call('commit', { candidate: change.candidate_id, validation: evidence.validation_id, 'operation-id': 'commit' });
    const noSaBundle = join(dir, 'no-sa');
    call('export', { out: noSaBundle, 'operation-id': 'no-sa-export' });
    const latest = check(join(noSaBundle, 'pattern.svg'), passArea);
    assert.equal(latest.status, 'pass');
    assert.deepEqual(latest.features.map(feature => feature.role), ['seam_and_cut', 'seam_and_cut', 'metric_reference']);
    assert.equal(latest.cut_fit.all_pieces_fit, true);
    assert.deepEqual(latest.cut_fit.pieces.map(({ part, role }) => [part, role]),
      [['sandy.skirt', 'seam_and_cut'], ['sandy.waistband', 'seam_and_cut']]);
    near(latest.cut_fit.pieces[0].size_mm.width, 716.92);
    near(latest.cut_fit.pieces[1].size_mm.width, 782.8);
    const stale = check(original, passArea);
    assert.equal(stale.reason, 'svg_not_committed_export');
    assert.equal(stale.cut_fit, null);
    const changedHeadHash = sha(state);
    assert.deepEqual(check(original, passArea, { revision: base.revision_id }), fits);
    assert.equal(sha(state), changedHeadHash, 'An explicit older committed check must not move HEAD');
  } finally {
    write('projection-evidence.json', JSON.stringify({ calls }, null, 2) + '\n');
  }
});
