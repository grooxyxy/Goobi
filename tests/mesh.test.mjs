import { test } from 'node:test';
import assert from 'node:assert/strict';
import Module from 'manifold-3d';
const wasm = await Module();
wasm.setup();
const { Studio } = await import('../src/core.mjs').catch((e) => {
  if (e.code !== 'ERR_MODULE_NOT_FOUND') throw e;
  return {};
});
const studio = () => {
  assert.ok(Studio, 'Editor harus tersedia');
  return new Studio(wasm);
};
test('buat solid berukuran presisi, rotasi dan posisi dalam koordinat dunia', () => {
  const s = studio(),
    box = s.create({ shape: 'box', size: [2, 3, 4], rotation: [0, 90, 0], position: [1, 0, 0] });
  const m = s.solid(box, true);
  assert.equal(m.volume(), 24);
  assert.deepEqual(m.boundingBox().max, [3, 1.5, 1]);
  m.delete();
  assert.equal(s.selected, box.id);
  assert.equal(s.items.length, 1);
});
test('8 bentuk termasuk sketsa ekstrusi menjadi mesh tertutup dengan volume positif', () => {
  const s = studio(),
    shapes = ['box', 'round', 'sphere', 'cylinder', 'cone', 'ring', 'hex', 'sketch'];
  for (const shape of shapes) {
    const args = { shape, size: [2, 4, 2] };
    if (shape === 'sketch')
      args.points = [
        [0, 0],
        [2, 0],
        [2, 2],
        [0, 2],
      ];
    const a = s.create(args);
    const m = s.solid(a);
    assert.equal(m.status(), 'NoError');
    assert.ok(m.volume() > 0);
    assert.equal(m.boundingBox().max[1], 2);
    if (shape === 'sketch') assert.equal(m.volume(), 16);
    if (shape === 'sphere') assert.ok(m.numTri() > 100);
    m.delete();
  }
});
test('tolak geometri atau parameter tidak sah tanpa mengubah proyek', () => {
  const s = studio();
  for (const arg of [
    { shape: 'bad' },
    { shape: 'sketch', points: [] },
    { shape: 'box', size: [-1, 1, 1] },
    { shape: 'sphere', position: [0, 0, Infinity] },
    { shape: 'box', color: 'red' },
  ])
    assert.throws(() => s.create(arg));
  assert.equal(s.items.length, 0);
});
test('allocator membungkus ID maksimum, melewati ID terpakai, dan tetap aman setelah undo/redo', () => {
  const s = studio();
  s.load({
    version: 1,
    title: 'Batas ID',
    items: [{ id: 99999999, shape: 'box' }, { id: 1, shape: 'box' }],
    selected: 99999999,
  });
  const first = s.create({ shape: 'box' });
  assert.equal(first.id, 2);
  s.undo();
  s.redo();
  assert.equal(s.copy(first.id).id, 3);
  studio().load(JSON.parse(JSON.stringify(s.snapshot())));

  // Undo restores a project whose low IDs are already occupied after wrapping.
  s.load({ version: 1, title: 'Lain', items: [{ id: 99999999, shape: 'box' }] });
  s.undo();
  assert.equal(s.create({ shape: 'box' }).id, 4);
  studio().load(JSON.parse(JSON.stringify(s.snapshot())));
});
test('sunting, duplikat, hapus, undo/redo dan pulihkan proyek', () => {
  const s = studio();
  let a = s.create({ shape: 'box' });
  s.edit(a.id, { size: [3, 2, 1], name: 'A' });
  const b = s.copy(a.id);
  s.remove(a.id);
  assert.equal(s.items.length, 1);
  s.undo();
  assert.equal(s.get(a.id).name, 'A');
  s.redo();
  assert.equal(s.items.length, 1);
  const t = studio();
  t.load(JSON.parse(JSON.stringify(s.snapshot())));
  assert.deepEqual(t.get(b.id).size, [3, 2, 1]);
  assert.throws(() => t.load({ items: [{}] }));
  assert.equal(t.items.length, 1);
});
for (const [mode, vol] of [
  ['union', 12],
  ['subtract', 4],
  ['intersect', 4],
])
  test('boolean ' + mode + ' menjaga volume dan dapat dibuka ulang', () => {
    const s = studio(),
      a = s.create({ shape: 'box', size: [2, 2, 2] }),
      b = s.create({ shape: 'box', size: [2, 2, 2], position: [1, 0, 0] });
    const v = s.combine(a.id, b.id, mode);
    assert.equal(s.items.length, 1);
    assert.equal(v.volume, vol);
    const t = studio();
    t.load(JSON.parse(JSON.stringify(s.snapshot())));
    assert.equal(t.items[0].volume, vol);
    s.undo();
    assert.equal(s.items.length, 2);
  });
test('operasi kosong batal tanpa menghapus operand', () => {
  const s = studio(),
    a = s.create({ shape: 'sphere' }),
    b = s.create({ shape: 'sphere', position: [5, 5, 5] });
  assert.throws(() => s.combine(a.id, b.id, 'intersect'), /kosong/);
  assert.equal(s.items.length, 2);
});