import {Miniflare,convertV4MiniflareOptions} from 'miniflare';
import {randomBytes, createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
export const key=()=>randomBytes(32).toString('hex');
export const fingerprint=secret=>createHash('sha256').update(secret).digest('hex');
export async function start(secret, port=0, pairing=false) {
  const script=await readFile(new URL('./worker.js',import.meta.url),'utf8');
  const mf=new Miniflare(convertV4MiniflareOptions({modules:true,script,host:'127.0.0.1',port,
    compatibilityDate:'2026-01-15', bindings:secret?{GOOBI_TOKEN:secret}:{},
    ...(pairing?{durableObjects:{GOOBI_ROOM:{className:'GoobiRoom', useSQLite:true}}}:{})}));
  const base=await mf.ready;
  const request=(payload,credential=secret,other={})=>fetch(new URL('/mcp',base),{method:'POST',headers:{
    'Content-Type':'application/json',Accept:'application/json, text/event-stream',...(credential?{Authorization:'Bearer '+credential}:{}),...other},body:JSON.stringify(payload)});
  let counter=0;
  const rpc=async(method,params={})=>(await (await request({jsonrpc:'2.0',id:++counter,method,params})).json()).result;
  const call=async(name,args={})=>{ const r=await rpc('tools/call',{name,arguments:args});return r.isError?{error:r.content[0].text}:JSON.parse(r.content[0].text); };
  return {mf,base,request,rpc,call};
}
