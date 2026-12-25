// Run only with an isolated test emulator, the .qa APK and a disposable scene.
import {start,key} from './harness.mjs';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
const token=key();
const {mf,base}=await start(token,8765,true);
try {
  const test=spawn('python',['-u','android_e2e.py'],{stdio:['pipe','inherit','inherit']});
  test.stdin.end(new URL('/mcp',base).href+'\n'+token+'\n');
  const [result]=await once(test,'exit');process.exitCode=result??1;
} finally {await mf.dispose();}
