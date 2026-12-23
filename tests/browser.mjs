import { chromium } from 'playwright';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { existsSync } from 'node:fs';
import assert from 'node:assert/strict';
const file = resolve('dist/Raut3D.html');
assert.ok(existsSync(file), 'Editor mandiri belum dibangun');
const b = await chromium.launch({
  executablePath: process.env.CHROME || undefined,
  args: ['--enable-unsafe-swiftshader'],
});
const p = await b.newPage({
  viewport: { width: 393, height: 852 },
  isMobile: true,
  hasTouch: true,
  offline: true,
});
p.setDefaultTimeout(6500);
let errors = [];
p.on('pageerror', (e) => {
  console.error(e);
  errors.push(e.message);
});
p.on('console', (m) => {
  if (m.type() === 'error') console.log(m.text());
});
const click = (id) => p.locator('#' + id).click();
try {
  await p.goto(pathToFileURL(file).href);
  await p.waitForSelector('body[data-ready="yes"]');
  assert.ok((await p.locator('#viewport canvas').count()) > 0);
  assert.match(await p.locator('#project').innerText(), /Kamera/);
  assert.ok(
    await p
      .locator('#stat')
      .innerText()
      .then((t) => parseInt(t) > 10),
  );
  await p.screenshot({ path: 'dist/mobile.png' });
  console.log('Offline, WebGL2, contoh kamera: OK');
  assert.ok(await p.locator('#add').count(), 'Perlu menu bentuk');
  await click('project');
  await click('new');
  await click('empty');
  assert.match(await p.locator('#stat').innerText(), /^0 objek/);
  await click('add');
  await click('add-box');
  await click('edit');
  await p.locator('#size0').fill('3');
  await click('apply');
  await click('add');
  await click('add-cylinder');
  await click('layers');
  await p.locator('#panel [data-pick]').last().click();
  await click('boolean');
  await click('subtract');
  assert.match(await p.locator('#stat').innerText(), /^1 objek/);
  await click('undo');
  assert.match(await p.locator('#stat').innerText(), /^2 objek/);
  await click('redo');
  await p.reload();
  await p.waitForSelector('body[data-ready]');
  assert.match(await p.locator('#stat').innerText(), /^1 objek/);
  await click('layers');
  await p.locator('#panel [data-pick]').first().click();
  await click('edit');
  assert.equal(await p.locator('#size0').inputValue(), '3');
  await click('close');
  await click('add');
  await click('add-sketch');
  for (const [x, y] of [
    [30, 30],
    [150, 30],
    [95, 160],
  ])
    await p.locator('#sketch').click({ position: { x, y } });
  await click('extrude');
  assert.equal(
    await p
      .locator('#error')
      .allTextContents()
      .then((a) => a.join()),
    '',
  );
  assert.match(await p.locator('#stat').innerText(), /^2 objek/);
  await click('duplicate');
  assert.match(await p.locator('#stat').innerText(), /^3 objek/);
  await click('remove');
  assert.match(await p.locator('#stat').innerText(), /^2 objek/);
  await click('wire');
  await click('grid');
  await click('fit');
  await click('move');
  await click('turn');
  await click('scale');
  await click('pick');
  console.log('Sunting · boolean · riwayat · sketsa · simpan lokal: OK');
  await click('export');
  assert.ok(await p.locator('#glb').count(), 'Perlu menu ekspor');
  for (const ext of ['glb', 'obj', 'stl', 'raut']) {
    if (ext !== 'glb') await click('export');
    const dl = p.waitForEvent('download');
    await click(ext);
    const file = await dl;
    const buf = (await import('node:fs')).readFileSync(await file.path());
    assert.ok(buf.length > 100);
    if (ext === 'glb') {
      assert.equal(buf.toString('ascii', 0, 4), 'glTF');
      assert.equal(buf.readUInt32LE(8), buf.length);
      const content = JSON.parse(buf.toString('utf8', 20, 20 + buf.readUInt32LE(12)));
      assert.equal(content.meshes.length, 2);
    }
    if (ext === 'obj') assert.ok(buf.toString().includes('\nf '));
    if (ext === 'stl') assert.equal(buf.length, 84 + 50 * buf.readUInt32LE(80));
    if (ext === 'raut') {
      assert.equal(JSON.parse(buf).items.length, 2);
      await click('project');
      await click('new');
      await click('empty');
      await click('project');
      const chooser = p.waitForEvent('filechooser');
      await click('import');
      await (
        await chooser
      ).setFiles({ name: 'test.raut', mimeType: 'application/octet-stream', buffer: buf });
      await p.waitForFunction(() => document.querySelector('#stat').innerText.startsWith('2 objek'));
    }
    console.log(ext, buf.length, 'bytes');
  }
  await click('wire');
  await click('grid');
  await click('project');
  await click('new');
  await click('sample');
  await p.setViewportSize({ width: 1200, height: 748 });
  await click('fit');
  await p.waitForTimeout(280);
  await p.screenshot({ path: 'dist/desktop.png' });
  await click('mcp');
  assert.ok(
    await p
      .locator('#panel')
      .innerText()
      .then((t) => t.includes('127.0.0.1')),
    'Panel MCP belum tersedia',
  );
  await click('close');
  assert.equal(await p.evaluate(() => typeof window.rautRpc), 'function');
  // Simulate a picker result waiting for a fresh WebView, without a second import click.
  await p.addInitScript(() => {
    window.Host = { openProject: () => sessionStorage.setItem('picker', 'open') };
    if (sessionStorage.getItem('picker')) {
      window.Host.ready = () => {
        window.readyAtDelivery = document.body.dataset.ready;
        window.rautImport(btoa(JSON.stringify({ version: 1, title: 'Dari Android', items: [] })));
      };
    }
  });
  await p.reload(); // Older hosts can omit ready().
  await p.waitForSelector('body[data-ready="yes"]');
  await click('project');
  await click('import');
  await p.reload();
  await p.waitForSelector('body[data-ready="yes"]');
  assert.equal(await p.evaluate(() => window.readyAtDelivery), 'yes');
  assert.equal(await p.locator('#project').innerText(), 'Dari Android');
  assert.deepEqual(errors, []);
} finally {
  await b.close();
}