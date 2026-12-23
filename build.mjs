import { build } from 'esbuild';
import fs from 'node:fs';
const read = (p) => fs.readFileSync(p, 'utf8');
const libs = ['three', 'manifold-3d', 'lucide']
  .map((n) => n + '\n' + read(`node_modules/${n}/LICENSE`))
  .join('\n\n');
const { outputFiles } = await build({
  entryPoints: ['src/app.mjs'],
  minify: true,
  bundle: true,
  format: 'iife',
  target: 'chrome96',
  write: false,
  external: ['node:*'],
  define: { 'import.meta.url': 'location.href', 'globalThis.process': 'undefined' },
  loader: { '.wasm': 'binary' },
});
const html = read('src/page.html')
  .replace('/*styles*/', () => read('src/style.css'))
  .replace('/*bundle*/', () => outputFiles[0].text.replace(/<\/script/gi, '<\\/script'))
  .replace('@@licenses@@', () => libs.replaceAll('&', '&amp;').replaceAll('<', '&lt;'));
fs.mkdirSync('dist', { recursive: true });
fs.writeFileSync('dist/Raut3D.html', html);
console.log('Raut3D.html', Buffer.byteLength(html), 'bytes');