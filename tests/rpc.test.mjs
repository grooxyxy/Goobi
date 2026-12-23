import { test } from 'node:test';
import assert from 'node:assert/strict';
import Module from 'manifold-3d';
import { Studio } from '../src/core.mjs';
const m = await Module();
m.setup();
const { rpc } = await import('../src/rpc.mjs').catch((e) => {
  if (e.code !== 'ERR_MODULE_NOT_FOUND') throw e;
  return {};
});
test('MCP: inisialisasi, baca saja, buat, atur posisi, boolean, batal, ulangi, hapus', () => {
  assert.ok(rpc, 'RPC belum ada');
  let edit = false,
    updates = 0;
  const s = new Studio(m);
  const send = (method, params = {}) =>
    rpc(
      { jsonrpc: '2.0', id: 1, method, params },
      s,
      () => edit,
      () => updates++,
    );
  assert.equal(
    send('initialize', { protocolVersion: '2025-06-18' }).result.protocolVersion,
    '2025-06-18',
  );
  assert.ok(send('tools/list').result.tools.length >= 7);
  const call = (name, args = {}) => send('tools/call', { name, arguments: args }).result;
  assert.ok(call('create_object', { shape: 'box' }).isError);
  assert.equal(s.items.length, 0);
  edit = true;
  assert.ok(!call('create_object', { shape: 'box' }).isError);
  assert.equal(s.items.length, 1);
  call('duplicate_object', { id: 1 });
  call('edit_object', { id: 2, position: [0.5, 0, 0] });
  call('boolean_mesh', { id: 1, other: 2, mode: 'union' });
  assert.equal(s.items[0].volume, 1.5);
  call('history', { action: 'undo' });
  assert.equal(s.items.length, 2);
  call('history', { action: 'redo' });
  assert.equal(JSON.parse(call('scene_info').content[0].text).items.length, 1);
  call('delete_object', { id: 1 });
  assert.equal(s.items.length, 0);
  assert.equal(updates, 7);
  assert.ok(call('create_object', { shape: 'mesh' }).isError);
  assert.ok(send('arbitrary').error);
  assert.ok(call('other').isError);
});