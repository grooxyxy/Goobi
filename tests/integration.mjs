import { spawn } from 'node:child_process';
import { createInterface } from 'node:readline';
import { once } from 'node:events';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import assert from 'node:assert/strict';
import { chromium } from 'playwright';
const browser = await chromium.launch({
  executablePath: process.env.CHROME || undefined,
  args: ['--enable-unsafe-swiftshader'],
});
const page = await browser.newPage({ offline: true });
page.setDefaultTimeout(7000);
const host = spawn('java', ['-cp', process.argv[2], 'id.goobi.raut.LoopHost'], {
  stdio: ['pipe', 'pipe', 'inherit'],
});
try {
  const lines = createInterface({ input: host.stdout })[Symbol.asyncIterator]();
  const { value: secret } = await lines.next();
  assert.ok(secret?.length === 20);
  await page.addInitScript((s) => (window.Host = { start: () => s }), secret);
  await page.goto(pathToFileURL(resolve('dist/Raut3D.html')).href);
  await page.click('#mcp');
  await page.click('#startMcp');
  await page.check('#writeMcp');
  await page.click('#finishMcp');
  const initial = parseInt(await page.innerText('#stat'));
  const serve = async () => {
    for await (const line of lines) {
      const r = await page.evaluate((b) => window.rautRpc(b), line);
      host.stdin.write(JSON.stringify(r) + '\n');
    }
  };
  const client = spawn(process.env.PYTHON || 'python', ['tests/client.py'], {
    stdio: 'inherit',
    env: { ...process.env, RAUT_TOKEN: secret },
  });
  const [exit] = await Promise.race([once(client, 'exit'), serve().then(() => [-1])]);
  assert.equal(exit, 0);
  assert.equal(parseInt(await page.innerText('#stat')), initial + 1);
  assert.equal(await page.innerText('#sel'), 'Balok MCP');
  console.log('Verified in viewport: selected Balok MCP');
} finally {
  host.kill();
  await browser.close();
}