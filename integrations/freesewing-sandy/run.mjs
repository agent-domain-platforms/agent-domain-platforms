// SPDX-License-Identifier: Apache-2.0
// Run from a clean npm consumer project containing this script and its dependencies.
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { Sandy } from '@freesewing/sandy';
import { pluginTheme } from '@freesewing/plugin-theme';

const ENGINE = '4.10.2';
const ADP = '0.1.0-alpha.5';
const require = createRequire(import.meta.url);
const cli = require.resolve('agent-domain-garment/bin/adp-garment.mjs');
const readJson = (path) => JSON.parse(readFileSync(path, 'utf8'));
const hash = (bytes) => createHash('sha256').update(bytes).digest('hex');
const pieceIds = ['sandy.skirt', 'sandy.waistband'];

function checkVersion(name) {
  const entry = require.resolve(name);
  const manifest = readJson(join(dirname(entry), '../package.json'));
  assert.equal(manifest.name, name);
  assert.equal(manifest.version, ENGINE);
}

function nativeSandy(settings) {
  // Translate only the documented sandy-straight-v1 profile back to native settings.
  assert.equal(settings.profile, 'sandy-straight-v1');
  assert.equal(settings.unit, 'mm');
  const draft = new Sandy({
    units: 'metric',
    expand: true,
    complete: true,
    paperless: false,
    sa: settings.seam_allowance_mm,
    measurements: settings.measurements,
    options: {
      waistbandPosition: 0,
      waistbandShape: 'straight',
      gathering: 0,
      seamlessFullCircle: false,
      circleRatio: 0.5,
      panels: 1,
      waistbandOverlap: settings.waistband_overlap_ratio,
      waistbandWidth: Object.hasOwn(settings, 'waistband_finished_height_mm')
        ? settings.waistband_finished_height_mm / settings.measurements.waistToFloor
        : 0.04,
      lengthBonus: 0.5,
      hemWidth: 0.02,
    },
  }).use(pluginTheme).draft();
  const logs = draft.getLogs();
  assert.deepEqual([logs.pattern, ...logs.sets].flatMap((entry) => entry?.error ?? []), []);
  return draft;
}

function verifyBundle(bundle, expected) {
  const manifest = readJson(join(bundle, 'manifest.json'));
  for (const key of ['project_id', 'revision_id', 'artifact_id', 'validation_id', 'candidate_hash']) {
    assert.equal(manifest[key], expected[key]);
  }
  assert.deepEqual(manifest.settings, expected.settings);
  assert.equal(manifest.engine_version, ENGINE);
  for (const filename of ['pattern.json', 'pattern.svg']) {
    assert.equal(hash(readFileSync(join(bundle, filename))), manifest.files[filename]);
  }

  const packagePattern = readJson(join(bundle, 'pattern.json'));
  const draft = nativeSandy(manifest.settings);
  assert.deepEqual(Object.keys(packagePattern.parts).sort(), pieceIds);
  const nativePieceChecks = {};
  for (const id of pieceIds) {
    const { points, paths, snippets, hidden } = draft.parts[0][id];
    // The draft objects serialize to the same public geometry carried in the bundle.
    const nativePiece = JSON.parse(JSON.stringify({ hidden: Boolean(hidden), points, paths, snippets }));
    assert.deepEqual(nativePiece, packagePattern.parts[id], id);
    nativePieceChecks[id] = { native_seam_outline_mm: Number(paths.seam.length().toFixed(6)) };
  }

  const nativeSvg = draft.render();
  assert.equal(nativeSvg, readFileSync(join(bundle, 'pattern.svg'), 'utf8'),
    'Native FreeSewing SVG differs from exported SVG');
  writeFileSync(join(dirname(bundle), 'native-sandy.svg'), nativeSvg, { flag: 'wx' });
  return { manifest, nativePieceChecks, nativeSvgSha256: hash(nativeSvg) };
}

function run(taskPath, out) {
  checkVersion('@freesewing/sandy');
  checkVersion('@freesewing/plugin-theme');
  const adpVersion = JSON.parse(execFileSync(process.execPath, [cli, 'version'])).result.version;
  assert.equal(adpVersion, ADP);
  const task = readJson(taskPath);
  assert.equal(task.task_id, 'sandy-composite-edit-v1');
  assert.equal(task.synthetic, true);
  mkdirSync(out);
  const state = join(out, 'project.json');

  function call(name, { error, ...flags } = {}) {
    const args = Object.entries({ state, ...flags }).flatMap(([key, value]) => ['--' + key, String(value)]);
    const proc = spawnSync(process.execPath, [cli, name, ...args], { encoding: 'utf8' });
    if (proc.error) throw proc.error;
    const response = JSON.parse(proc.stdout);
    if (error) {
      assert.notEqual(proc.status, 0);
      assert.equal(response.error.code, error, JSON.stringify(response));
      return response.error;
    }
    assert.equal(proc.status, 0, JSON.stringify(response));
    assert.equal(response.ok, true);
    return response.result;
  }

  const initial = call('init', {
    input: resolve(dirname(taskPath), task.initial_settings_file), 'operation-id': 'init',
  });
  let head = initial;
  const revisions = [];
  let validation;
  for (const field of ['waist', 'waistToFloor', 'seam_allowance_mm']) {
    const candidate = call('edit', {
      base: head.revision_id, field, value: task.targets[field], 'operation-id': 'edit-' + field,
    });
    const draft = call('regenerate', { candidate: candidate.candidate_id, 'operation-id': 'draft-' + field });
    if (field === 'waistToFloor') {
      call('validate', { candidate: candidate.candidate_id, artifact: head.artifact_id,
        'operation-id': 'reject-old-artifact', error: 'ARTIFACT_STALE' });
      assert.equal(call('inspect').head_revision, head.revision_id);
    }

    validation = call('validate', {
      candidate: candidate.candidate_id, artifact: draft.artifact_id, 'operation-id': 'check-' + field,
    });
    assert.equal(validation.passed, true);
    assert.equal(validation.candidate_hash, draft.candidate_hash);
    assert.equal(validation.artifact_id, draft.artifact_id);
    const request = { candidate: candidate.candidate_id, validation: validation.validation_id,
      'operation-id': 'commit-' + field };
    const revision = call('commit', request);
    assert.equal(revision.parent_revision, head.revision_id);
    assert.equal(revision.project_id, initial.project_id);
    assert.equal(revision.artifact_id, draft.artifact_id);
    assert.equal(revision.validation_id, validation.validation_id);
    assert.deepEqual(call('status', { 'operation-id': request['operation-id'] }).response.result, revision);
    assert.deepEqual(call('commit', request), revision);
    assert.equal(call('inspect').head_revision, revision.revision_id);
    revisions.push({ field, value: task.targets[field], revision_id: revision.revision_id });
    head = revision;
  }
  const { waist, waistToFloor, seam_allowance_mm } = task.targets;
  assert.deepEqual(head.settings, { ...initial.settings, seam_allowance_mm,
    measurements: { ...initial.settings.measurements, waist, waistToFloor } });

  const bundle = join(out, 'bundle');
  call('export', { revision: head.revision_id, out: bundle, 'operation-id': 'export' });
  const { manifest, nativePieceChecks, nativeSvgSha256 } = verifyBundle(bundle, head);
  const seamChecks = validation.checks.filter(({ id }) =>
    ['skirt.assembled_waist_mm', 'waistband.attachment_mm', 'seam_pair.residual_mm'].includes(id));
  assert.equal(seamChecks.length, 3);
  const evidence = {
    node: process.versions.node, garment_version: ADP, freesewing_version: ENGINE,
    task_id: task.task_id, initial_revision: initial.revision_id, revisions,
    final_bundle: manifest, seam_checks: seamChecks,
    rejection: 'ARTIFACT_STALE', rejection_preserved_head: true, exact_commit_retries_matched: true,
    native_sandy_redraft: { pieces: nativePieceChecks, exact_svg_sha256: nativeSvgSha256 },
  };
  writeFileSync(join(out, 'evidence.json'), JSON.stringify(evidence, null, 2) + '\n', { flag: 'wx' });
}

const [taskPath, out] = process.argv.slice(2);
assert.ok(taskPath && out, 'Usage: node run.mjs <public-task.json> <fresh-output-directory>');
run(resolve(taskPath), resolve(out));
