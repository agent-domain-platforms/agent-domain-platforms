// SPDX-License-Identifier: Apache-2.0
import fs from 'node:fs';
import path from 'node:path';
import { randomUUID } from 'node:crypto';
import { digest, DomainError, failure, jsonText, requireThat, STATE_VERSION } from './contracts.mjs';

function readState(statePath) {
  let text;
  try {
    text = fs.readFileSync(statePath, 'utf8');
  } catch (error) {
    if (error.code === 'ENOENT') return null;
    throw error;
  }
  let value;
  try {
    value = JSON.parse(text);
  } catch {
    throw new DomainError('INVALID_STATE', 'State file does not contain valid JSON.');
  }
  requireThat(value?.schema_version === STATE_VERSION, 'INVALID_STATE', 'Unsupported state schema version.');
  return value;
}

function replaceState(statePath, state) {
  const tempPath = `${statePath}.${randomUUID()}.tmp`;
  let descriptor;
  try {
    descriptor = fs.openSync(tempPath, 'wx', 0o600);
    fs.writeFileSync(descriptor, jsonText(state));
    fs.fsyncSync(descriptor);
    fs.closeSync(descriptor);
    descriptor = undefined;
    fs.renameSync(tempPath, statePath);
  } finally {
    if (descriptor !== undefined) fs.closeSync(descriptor);
    fs.rmSync(tempPath, { force: true });
  }
}

function withLock(statePath, callback) {
  const lockPath = path.resolve(`${statePath}.lock`);
  let descriptor;
  try {
    descriptor = fs.openSync(lockPath, 'wx', 0o600);
  } catch (error) {
    if (error.code === 'EEXIST') {
      throw new DomainError('STATE_BUSY', 'Another writer holds the state lock.', { lock_path: lockPath });
    }
    throw error;
  }
  try {
    fs.writeFileSync(descriptor, String(process.pid));
    return callback();
  } finally {
    fs.closeSync(descriptor);
    fs.unlinkSync(lockPath);
  }
}

const receiptKey = (operationId) => digest(operationId);

export function queryState(statePath, read) {
  const state = readState(statePath);
  requireThat(state, 'STATE_NOT_FOUND', 'Initialize the state before reading it.');
  return read(state);
}

export function findReceipt(state, operationId) {
  const receipt = state.operations[receiptKey(operationId)];
  requireThat(receipt, 'OPERATION_NOT_FOUND', 'No receipt exists for this operation ID.', { operation_id: operationId });
  return receipt;
}

export function transact(statePath, command, operationId, args, execute) {
  return withLock(statePath, () => {
    const key = receiptKey(operationId);
    const request = { command, ...args };
    let state = readState(statePath);
    const previous = state?.operations[key];
    if (previous) {
      requireThat(digest(previous.request) === digest(request), 'OPERATION_ID_CONFLICT',
        'This operation ID is already bound to a different request.', { operation_id: operationId });
      return previous.response;
    }

    let response;
    try {
      if (command === 'init') {
        requireThat(!state, 'STATE_EXISTS', 'Choose a new path for initialization.');
        ({ state, result: response } = execute(null));
      } else {
        requireThat(state, 'STATE_NOT_FOUND', 'Initialize the state before performing this operation.');
        response = execute(state);
      }
      response = { ok: true, command, result: response };
    } catch (error) {
      if (!(error instanceof DomainError)) throw error;
      response = failure(command, error);
    }

    if (state) {
      state.operations[key] = { operation_id: operationId, request, response };
      replaceState(statePath, state);
    }
    return response;
  });
}
