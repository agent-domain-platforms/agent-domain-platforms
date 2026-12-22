#!/usr/bin/env node
// SPDX-License-Identifier: Apache-2.0
import fs from 'node:fs';
import path from 'node:path';
import { DomainError, failure, requireThat } from '../src/contracts.mjs';
import { compareCommittedSvg, initialize, inspect, runOperation } from '../src/operations.mjs';
import { checkProjection } from '../src/projection.mjs';
import { findReceipt, queryState, transact } from '../src/state.mjs';
import { diagnoseScale, inspectSvgScale } from '../src/svg-scale.mjs';

const schemas = {
  capability: { required: [] },
  version: { required: [] },
  init: { required: ['state', 'input', 'operation-id'] },
  inspect: { required: ['state'], optional: ['candidate', 'revision', 'grade'] },
  status: { required: ['state', 'operation-id'] },
  edit: { required: ['state', 'base', 'field', 'value', 'operation-id'] },
  'edit-measurements': { required: ['state', 'base', 'input', 'operation-id'] },
  regenerate: { required: ['state', 'candidate', 'operation-id'] },
  validate: { required: ['state', 'candidate', 'operation-id'], optional: ['artifact'] },
  commit: { required: ['state', 'candidate', 'validation', 'operation-id'] },
  export: { required: ['state', 'out', 'operation-id'], optional: ['revision'] },
  'diagnose-scale': { required: ['svg'], optional: ['state', 'revision'] },
  'check-projection': { required: ['state', 'svg', 'area'], optional: ['revision'] },
  grade: { required: ['state', 'base', 'input', 'operation-id'] },
  'export-grade': { required: ['state', 'grade', 'out', 'operation-id'] },
};

function parseArgs(command, args) {
  requireThat(Object.hasOwn(schemas, command), 'INVALID_COMMAND', 'Unknown command. Call capability for the command list.');
  const { required, optional = [] } = schemas[command];
  const allowed = [...required, ...optional];
  const entries = {};
  for (let index = 0; index < args.length; index += 2) {
    const flag = args[index];
    const key = flag.slice(2);
    const value = args[index + 1];
    requireThat(flag.startsWith('--') && allowed.includes(key) && !Object.hasOwn(entries, key),
      'INVALID_ARGUMENT', 'Unknown or repeated flag.', { flag });
    requireThat(value?.length && !value.startsWith('--'), 'INVALID_ARGUMENT', 'A flag value is required.', { flag });
    entries[key] = value;
  }
  for (const flag of required) {
    requireThat(Object.hasOwn(entries, flag), 'INVALID_ARGUMENT', 'A required flag is missing.', { flag: `--${flag}` });
  }
  requireThat(entries['operation-id'] === undefined || entries['operation-id'].length <= 128,
    'INVALID_ARGUMENT', 'Operation IDs are limited to 128 characters.');
  return entries;
}

function readInput(file) {
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
  } catch (error) {
    throw new DomainError('INVALID_INPUT', 'Could not read the input JSON.', { reason: error.message });
  }
}

const localJson = (filename) => JSON.parse(fs.readFileSync(new URL(`../${filename}`, import.meta.url), 'utf8'));
const success = (command, result) => ({ ok: true, command, result });

function dispatch(command, flags) {
  if (command === 'capability') return success(command, localJson('capability.json'));
  if (command === 'version') return success(command, { version: localJson('package.json').version });
  if (command === 'diagnose-scale') {
    const { svg, state, revision } = flags;
    requireThat(state !== undefined || revision === undefined, 'INVALID_ARGUMENT', '--revision requires --state.');
    const result = diagnoseScale(fs.readFileSync(svg));
    const reference = state === undefined ? null
      : queryState(path.resolve(state), data => compareCommittedSvg(data, revision, result.svg_sha256));
    return success(command, { ...result, reference });
  }
  if (command === 'check-projection') {
    const { state, svg, area, revision } = flags;
    const placement = readInput(area);
    const bytes = fs.readFileSync(svg);
    const scale = inspectSvgScale(bytes);
    const reference = queryState(path.resolve(state), data => compareCommittedSvg(data, revision, scale.report.svg_sha256));
    return success(command, checkProjection(bytes, placement, reference, scale));
  }
  const { state, 'operation-id': operationId, ...args } = flags;
  const statePath = path.resolve(state);
  if (command === 'inspect') {
    requireThat(Object.keys(args).length <= 1, 'INVALID_ARGUMENT', 'Choose at most one of --candidate, --revision or --grade.');
    return success(command, queryState(statePath, data => inspect(data, args)));
  }
  if (command === 'status') {
    return success(command, queryState(statePath, data => findReceipt(data, operationId)));
  }
  if (command === 'init') {
    const settings = readInput(args.input);
    return transact(statePath, command, operationId, { settings }, () => initialize(settings, operationId));
  }
  if (command === 'edit') {
    if (/^-?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(args.value)) {
      const numeric = Number(args.value);
      if (Number.isFinite(numeric)) args.value = numeric;
    }
  }
  if (command === 'grade') {
    args.table = readInput(args.input);
    delete args.input;
  }
  if (command === 'edit-measurements') {
    args.changes = readInput(args.input);
    delete args.input;
  }
  if (command === 'export' || command === 'export-grade') args.out = path.resolve(args.out);
  return transact(statePath, command, operationId, args, data => runOperation(data, command, args, operationId));
}

const [first, ...args] = process.argv.slice(2);
const command = first === '--version' ? 'version' : first === '--help' || !first ? 'capability' : first;
let response;
try {
  response = dispatch(command, parseArgs(command, args));
} catch (error) {
  response = failure(command, error);
}
console.log(JSON.stringify(response));
if (!response.ok) process.exitCode = 1;
