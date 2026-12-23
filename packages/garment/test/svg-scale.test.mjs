// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { diagnoseScale } from '../src/svg-scale.mjs';

const cli = resolve(process.env.ADP_GARMENT_CLI || fileURLToPath(new URL('../bin/adp-garment.mjs', import.meta.url)));
const fixture = fileURLToPath(new URL('./fixtures/sandy-synthetic.json', import.meta.url));
const output = resolve(process.env.ADP_GARMENT_TEST_OUTPUT || 'test-output');
const sha = file => createHash('sha256').update(readFileSync(file)).digest('hex');

test('Sandy SVG scale diagnosis measures exported and altered files without changing them', { timeout: 90_000 }, () => {
  mkdirSync(output, { recursive: true });
  const dir = mkdtempSync(join(output, 'scale-'));
  const state = join(dir, 'state.json');
  const bundle = join(dir, 'bundle');
  const original = join(bundle, 'pattern.svg');
  const commands = [];
  const call = (command, flags, error) => {
    const argv = [cli, command, ...Object.entries(flags).flatMap(([key, value]) => [`--${key}`, value])];
    const child = spawnSync(process.execPath, argv, { cwd: dir, encoding: 'utf8', timeout: 30_000 });
    commands.push({ command, argv, exit_code: child.status, stdout: child.stdout, stderr: child.stderr });
    assert.ifError(child.error);
    const reply = JSON.parse(child.stdout);
    assert.equal(reply.command, command);
    assert.equal(child.status, error ? 1 : 0, child.stdout);
    assert.equal(reply.ok, !error, child.stdout);
    if (error) assert.equal(reply.error.code, error);
    return reply.result;
  };
  const cases = {};
  try {
    const initial = call('init', { state, input: fixture, 'operation-id': 'init' });
    const reference = { state, revision: initial.revision_id };
    const exportArgs = { ...reference, out: bundle, 'operation-id': 'export' };
    const exported = call('export', exportArgs);
    const untouchedState = sha(state);
    const exportHashes = Object.fromEntries(readdirSync(bundle).sort().map(name => [name, sha(join(bundle, name))]));
    assert.deepEqual(Object.keys(exportHashes), ['manifest.json', 'pattern.json', 'pattern.svg']);

    const source = readFileSync(original, 'utf8');
    const tagged = source.match(/<path\b[^>]*\bclass="scalebox metric [^"]*"[^>]*\/>/)?.[0];
    const viewBox = source.match(/\bviewBox="([^"]+)"/)?.[1];
    assert.ok(tagged && viewBox, 'The generated fixture must contain a metric box and viewBox');
    const [x, y, width, height] = viewBox.split(/\s+/).map(Number);
    const altered = (name, svg) => {
      const file = join(dir, `${name}.svg`);
      writeFileSync(file, svg, { flag: 'wx' });
      return file;
    };
    const half = altered('half-scale', source.replace(viewBox, `${x} ${y} ${2 * width} ${2 * height}`));
    assert.match(source, /\bheight="741\.22mm"/, 'The synthetic export must have the documented viewport height');
    const mixedUnit = altered('mixed-unit', source.replace('height="741.22mm"', 'height="74.122cm"'));
    const missing = altered('missing', source.replace(tagged, ''));
    const duplicate = altered('ambiguous', source.replace(tagged, tagged + tagged.replace(/\bid="[^"]+"/, 'id="second-metric-box"')));
    const aspect = altered('aspect-ratio', source.replace(viewBox, `${x} ${y} ${2 * width} ${height}`));
    const transform = altered('transform', source.replace(tagged, tagged.replace('<path', '<path transform="scale(2)"')));
    const nested = marker => `<g transform="scale(2)"><g transform="scale(0.5)">${marker}</g></g>`;
    const inverse = altered('inverse-scale', source.replace(tagged, nested(tagged)));
    const inverseMissing = altered('inverse-scale-missing', source.replace(tagged, nested('')));
    const malformed = altered('malformed', source.replace(/<\/svg>\s*$/, '</g>'));
    const files = { original, half, mixedUnit, missing, duplicate, aspect, transform, inverse, inverseMissing, malformed };
    const inputHashes = Object.fromEntries(Object.entries(files).map(([name, file]) => [name, sha(file)]));

    const measure = (label, svg, flags, status, size, ratios, reason = null) => {
      const result = call('diagnose-scale', { svg, ...flags });
      cases[label] = { file: svg, result };
      assert.equal(result.status, status);
      assert.equal(result.reason, reason);
      assert.deepEqual(result.expected_mm, [100, 50]);
      assert.deepEqual(result.measured_mm, size);
      assert.deepEqual(result.units_per_mm, ratios);
      assert.equal(result.svg_sha256, sha(svg));
      return result;
    };
    const normal = measure('original', original, reference, 'pass', [100, 50], [1, 1]);
    assert.deepEqual(normal.reference, {
      revision_id: exported.revision_id, artifact_id: exported.artifact_id, matches_export: true,
    });
    assert.deepEqual(normal.metric_box_user_units, [100, 50]);
    assert.deepEqual(call('diagnose-scale', { svg: original, state }), normal, 'Diagnosis is repeatable and defaults to HEAD');
    const reduced = measure('half', half, reference, 'mismatch', [50, 25], [2, 2]);
    assert.deepEqual(reduced.viewport_mm, normal.viewport_mm);
    assert.deepEqual(reduced.reference, { ...normal.reference, matches_export: false });
    const mixed = measure('mixedUnit', mixedUnit, reference, 'indeterminate', null, null, 'missing_mm_viewport');
    assert.equal(mixed.viewport_mm, null);
    assert.equal(mixed.view_box, null);
    assert.equal(mixed.metric_box_user_units, null);
    assert.deepEqual(mixed.reference, { ...normal.reference, matches_export: false });
    assert.equal(measure('missing', missing, {}, 'indeterminate', null, [1, 1], 'metric_box_missing').reference, null);
    measure('duplicate', duplicate, {}, 'indeterminate', null, [1, 1], 'metric_box_ambiguous');
    measure('aspect', aspect, {}, 'indeterminate', null, null, 'unsupported_aspect_ratio');
    measure('transform', transform, {}, 'indeterminate', null, [1, 1], 'unsupported_transform_or_style');
    const cancelled = measure('inverse', inverse, reference, 'indeterminate', null, [1, 1], 'unsupported_transform_or_style');
    const absent = measure('inverseMissing', inverseMissing, reference, 'indeterminate', null, [1, 1], 'metric_box_missing');
    for (const result of [cancelled, absent]) {
      assert.equal(result.metric_box_user_units, null);
      assert.deepEqual(result.reference, { ...normal.reference, matches_export: false });
    }
    call('diagnose-scale', { svg: malformed }, 'INVALID_SVG');
    call('diagnose-scale', { svg: original, revision: initial.revision_id }, 'INVALID_ARGUMENT');
    call('diagnose-scale', { svg: original, state, revision: 'revision_unknown' }, 'REVISION_NOT_FOUND');
    assert.deepEqual(call('export', exportArgs), exported, 'Export retry must retain its existing receipt');
    assert.deepEqual(readdirSync(bundle).sort(), Object.keys(exportHashes));
    for (const [name, checksum] of Object.entries(exportHashes)) assert.equal(sha(join(bundle, name)), checksum);
    for (const [name, file] of Object.entries(files)) assert.equal(sha(file), inputHashes[name]);
    assert.equal(sha(state), untouchedState, 'Read-only diagnosis must not add receipts or mutate the source state');
  } finally {
    writeFileSync(join(dir, 'scale-evidence.json'), JSON.stringify({ commands, cases }, null, 2) + '\n', { flag: 'wx' });
  }
});

test('Sandy metric markers follow XML namespaces and character references', () => {
  const svg = (body) => `<svg xmlns="http://www.w3.org/2000/svg" xmlns:s="http://www.w3.org/2000/svg"
    width="200mm" height="100mm" viewBox="0 0 200 100">${body}</svg>`;
  const measure = body => diagnoseScale(Buffer.from(svg(body)));
  const marker = '<path id="metric" class="scalebox metric" d="M 0,0 L 100,0 L 100,50 L 0,50 Z"/>';
  const second = marker.replace('id="metric"', 'id="second"');
  const qualified = second.replace('<path', '<s:path');
  const escaped = second.replace('scalebox metric', 'scalebox&#32;metric');
  assert.equal(measure(marker + qualified).reason, 'metric_box_ambiguous');
  assert.equal(measure(marker + escaped).reason, 'metric_box_ambiguous');
  assert.deepEqual(measure(escaped).measured_mm, [100, 50]);
  assert.deepEqual(measure(qualified).measured_mm, [100, 50]);
  assert.equal(measure(marker + `<g xmlns:s="urn:foreign">${qualified}</g>`).status, 'pass');
  assert.equal(measure(`<g xmlns:s="urn:foreign">${qualified}</g>`).reason, 'metric_box_missing');
  assert.equal(measure(marker + '<title>Front &amp; Back</title><style><![CDATA[/* & < > */]]></style>').status, 'pass');

  for (const fragment of ['<title>Front & Back</title>', '<title>Skirt&nbsp;A</title>',
    '<title>A\u0000B</title>', '<skirt:name>test</skirt:name>']) {
    assert.throws(() => measure(marker + fragment), { code: 'INVALID_SVG' });
  }
  const dtd = '<!DOCTYPE svg SYSTEM "https://example.invalid/sandy.dtd">';
  assert.throws(() => diagnoseScale(Buffer.from(dtd + svg(marker))), { code: 'INVALID_SVG' });
});
