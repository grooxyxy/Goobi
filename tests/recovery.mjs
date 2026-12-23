import { chromium } from 'playwright';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import assert from 'node:assert/strict';
const b = await chromium.launch({executablePath:process.env.CHROME||undefined,args:['--enable-unsafe-swiftshader']});
try {
  const page = await b.newPage({viewport:{width:393,height:852},offline:true});
  await page.goto(pathToFileURL(resolve('dist/Raut3D.html')).href);
  await page.waitForSelector('body[data-ready="yes"]');
  const result = await page.evaluate(async () => {
    const canvas=document.querySelector('#viewport canvas');
    const gpu=canvas.getContext('webgl2');
    const ext=gpu.getExtension('WEBGL_lose_context');
    if(!ext) throw Error('WebGL context loss extension unavailable');
    const event=type=>new Promise(ok=>canvas.addEventListener(type,ok,{once:true}));
    const frames=()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)));
    await frames();
    let renders=0;
    const draw=gpu.drawArrays.bind(gpu);
    gpu.drawArrays=(...args)=>{renders++;return draw(...args)};
    const lost=event('webglcontextlost'); ext.loseContext(); await lost; await frames();
    const restored=event('webglcontextrestored'); ext.restoreContext(); await restored; await frames();
    return {renders,restored:!gpu.isContextLost()};
  });
  console.log('GPU restore',result);assert.ok(result.restored && result.renders>0,'Scene must redraw after WebGL recovery');
} finally {await b.close()}
