import test from 'node:test';
import assert from 'node:assert/strict';
import {key, fingerprint, start} from './harness.mjs';
import WebSocket from 'ws';
import {once} from 'node:events';
const bindings=true;
test('Keep MCP authentication and expose pairing on the existing endpoint', async t=>{
  const secret=key(); const {mf,rpc,request,base}=await start(secret,0,bindings); t.after(()=>mf.dispose());
  assert.equal((await request({},null)).status,401);
  assert.equal((await request({},key())).status,401);
  assert.equal((await request({},secret,{Origin:'https://example.com'})).status,403);
  assert.equal((await (await fetch(base)).json()).ready,true);
  const names=(await rpc('tools/list')).tools.map(t=>t.name);
  for (const name of ['hello','echo','goobi_bridge_status','goobi_pair_device','goobi_unpair_device','goobi_scene','goobi_add','goobi_transform']) assert.ok(names.includes(name),name);
});
function open(base,secret){
  const url=new URL('/device',base);url.protocol='ws:';
  const ws=new WebSocket(url,{headers:{Authorization:'Bearer '+secret}});
  return new Promise((resolve,reject)=>{ws.once('open',()=>resolve(ws));ws.once('error',reject);});
}
test('Only the registered device can join and unpair closes it',async t=>{
  const token=key(), device=key(), id=fingerprint(device);
  const {call,mf,base}=await start(token,0,bindings); t.after(()=>mf.dispose());
  assert.equal((await call('goobi_bridge_status')).paired,false);
  await assert.rejects(open(base,device),/401/);
  assert.ok((await call('goobi_pair_device',{fingerprint:'invalid'})).error);
  assert.equal((await call('goobi_pair_device',{fingerprint:id})).paired,true);
  assert.ok((await call('goobi_pair_device',{fingerprint:fingerprint(key())})).error);
  await assert.rejects(open(base,token),/401/);
  await assert.rejects(open(base,key()),/401/);
  const ws=await open(base,device); t.after(()=>ws.terminate());
  await assert.rejects(open(base,device),/409/);
  const closed=once(ws,'close');
  assert.ok((await call('goobi_unpair_device',{fingerprint:fingerprint(key())})).error);
  assert.equal((await call('goobi_unpair_device',{fingerprint:id})).paired,false);
  await closed;await assert.rejects(open(base,device),/401/);
});
test('Require a live reply; route only validated edits to the intended session', {timeout:22000}, async t=>{
  const d=key(), {mf,base,call}=await start(key(),0,bindings);
  t.after(()=>mf.dispose());await call('goobi_pair_device',{fingerprint:fingerprint(d)});
  assert.ok((await call('goobi_scene')).error);
  const ws=await open(base,d); t.after(()=>ws.terminate());
  const seen=[];
  ws.on('message',raw=>{
    const cmd=JSON.parse(raw); seen.push(cmd.name);
    ws.send(JSON.stringify({id:cmd.id,ok:true,value:{canEdit:false}}));
  });
  const status=await call('goobi_bridge_status');
  assert.equal(status.androidEditorConnected,true);
  assert.equal(status.canEdit,false);
  const s=await call('goobi_scene');assert.equal(s.session,status.session);
  const ids={session:s.session,sceneId:1};
  const add={...ids,shape:'cube'};
  for (const bad of [{...add,shape:'code'},{...add,script:'no'},{...add,session:'abc'},{...add,sceneId:0}]) assert.ok((await call('goobi_add',bad)).error);
  for(const value of [[1,-1,1],[0,0,0],['1',1,1],[1,2],null])assert.ok((await call('goobi_transform',{...ids,objectId:1,scale:value})).error);
  assert.ok((await call('goobi_transform',{...ids,objectId:1})).error);
  assert.ok((await call('goobi_execute',{code:'no'})).error);
  assert.deepEqual(seen,['goobi_bridge_status','goobi_scene']);
  assert.equal((await call('goobi_add',add)).session,s.session);
  assert.equal((await call('goobi_transform',{...ids,objectId:1,position:[1.25,-5,1]})).session,s.session);
  assert.deepEqual(seen.slice(2),['goobi_add','goobi_transform']);
  ws.close();await once(ws,'close');
  assert.equal((await call('goobi_bridge_status')).androidEditorConnected,false);
});
test('One vessel command, one socket request; reject stale or unsupported geometry', async t=>{
  const d=key(), {mf,base,call,rpc}=await start(key(),0,true);t.after(()=>mf.dispose());
  await call('goobi_pair_device',{fingerprint:fingerprint(d)});
  const ws=await open(base,d);t.after(()=>ws.terminate());const names=[];
  ws.on('message',raw=>{const c=JSON.parse(raw);names.push(c.name);ws.send(JSON.stringify({id:c.id,ok:true,value:{canEdit:true,features:['goobi_vessel','goobi_mesh']}}))});
  const s=await call('goobi_scene');const ids={session:s.session,sceneId:12};
  const req={...ids,shape:'mug',position:[0,0,2]};
  assert.equal((await call('goobi_vessel',req)).session,ids.session);
  const tri={...ids,vertices:[[0,0,0],[1,0,0],[0,1,0]],triangles:[[0,1,2]]};
  assert.equal((await call('goobi_mesh',tri)).session,ids.session);
  for(const change of [{session:'a'.repeat(36)},{shape:'other'},{position:[1]},{path:'file'}])assert.ok((await call('goobi_vessel',{...req,...change})).error);
  for(const change of [{session:'a'.repeat(36)},{triangles:[[0,-1,2]]},{vertices:[[0],[0],[0]]},{triangles:[[0,1,'2']]}])assert.ok((await call('goobi_mesh',{...tri,...change})).error);
  assert.deepEqual(names,['goobi_scene','goobi_vessel','goobi_mesh']);
  ws.close();await once(ws,'close');
});

test('Paint and typed asset transport: strict schema, live features, bounded chunks',async t=>{
 const d=key(),{mf,base,call,rpc,request}=await start(key(),0,true);t.after(()=>mf.dispose());
 const features=['goobi_materials','goobi_material','goobi_asset_begin','goobi_asset_chunk','goobi_asset_cancel','goobi_asset_commit'];
 const tools=(await rpc('tools/list')).tools;
 for(const n of features)assert.equal(tools.find(x=>x.name===n)?.annotations.readOnlyHint,n==='goobi_materials',n);
 await call('goobi_pair_device',{fingerprint:fingerprint(d)});const ws=await open(base,d);t.after(()=>ws.terminate());
 let registered=[],log=[];ws.on('message',raw=>{const c=JSON.parse(raw);log.push(c.name);ws.send(JSON.stringify({id:c.id,ok:true,value:{features:registered,received:c.args?.data?.length}}))});
 const s=await call('goobi_scene'),ids={session:s.session,sceneId:1},obj={...ids,objectId:4},paint={...obj,slot:0,color:'#2BC6DF',roughness:0.4},h={...ids,transfer:'af'.repeat(16)};
 assert.ok((await call('goobi_material',paint)).error);registered=features;await call('goobi_scene');
 assert.equal((await call('goobi_materials',obj)).session,s.session);
 assert.equal((await call('goobi_material',paint)).session,s.session);
 const begin={...ids,bytes:12582912,sha256:'3b'.repeat(32),position:[0,0,0]};assert.equal((await call('goobi_asset_begin',begin)).session,s.session);
 const chunk={...h,offset:0,data:'A'.repeat(262144)};assert.equal((await call('goobi_asset_chunk',chunk)).received,262144);
 for(const n of ['goobi_asset_commit','goobi_asset_cancel'])assert.equal((await call(n,h)).session,s.session);
 const old=log.length;for(const bad of [{...obj,slot:0},{...paint,slot:-1},{...paint,color:'red'},{...paint,roughness:2},{...paint,file:'bad'},{...paint,shininess:false}])assert.ok((await call('goobi_material',bad)).error);
 for(const data of ['A','AB$!','AAAA==','AB=X','A'.repeat(262148)])assert.ok((await call('goobi_asset_chunk',{...chunk,data})).error);
 assert.ok((await call('goobi_asset_begin',{...begin,bytes:12582913})).error);
 assert.ok((await call('goobi_materials',{...obj,session:'a'.repeat(36)})).error);
 assert.equal((await request({jsonrpc:'2.0',id:1,method:'tools/call',params:{name:'echo',arguments:{message:'A'.repeat(34000)}}})).status,413);
 assert.equal(log.length,old);ws.close();await once(ws,'close');
});

test('MCP application compatibility and self-contained guide',async t=>{
  const {mf,rpc,call}=await start(key(),0,true);t.after(()=>mf.dispose());
  for(const protocolVersion of ['2025-03-26','2025-06-18','2025-11-25']){
    const r=await rpc('initialize',{protocolVersion});assert.equal(r?.protocolVersion,protocolVersion);assert.match(r.instructions,/goobi_guide/);
  }
  const defs=(await rpc('tools/list')).tools;
  assert.ok(defs.every(d=>d.annotations && d.inputSchema.type==='object'));
  const g=await call('goobi_guide');assert.match(g.workflow,/goobi_vessel/);assert.deepEqual(Object.keys(g.tools),defs.map(d=>d.name));
  assert.equal(defs.find(t=>t.name==='goobi_vessel').annotations.readOnlyHint,false);
});

test('OAuth consent restricted to paired phone: DCR, S256, refresh rotation, revoke',async t=>{
 const {createHash}=await import('node:crypto');const verifier=key(),challenge=createHash('sha256').update(verifier).digest('base64url');
 const {mf,base,request,call}=await start(key(),0,true);t.after(()=>mf.dispose());const d=key(),pin=key().slice(0,16);
 const endpoint=new URL('/mcp',base).href;
 const auth=(await request({},null)).headers.get('www-authenticate');assert.match(auth,/resource_metadata=/);
 const meta=await (await fetch(auth.match(/resource_metadata="([^"]+)"/)[1])).json();assert.equal(meta.resource,endpoint);
 const info=await (await fetch(new URL('/.well-known/oauth-authorization-server',base))).json();assert.deepEqual(info.code_challenge_methods_supported,['S256']);
 const reg=redirect_uri=>fetch(info.registration_endpoint,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({redirect_uris:[redirect_uri],token_endpoint_auth_method:'none'})});
 assert.equal((await reg('https://example.org/no')).status,400);
 for(const url of ['http://127.0.0.1:2255/mcp/oauth/callback','http://localhost:4271/callback','https://claude.ai/api/mcp/auth_callback','https://chatgpt.com/connector/oauth/abc12'])assert.equal((await reg(url)).status,201);
 const redirect_uri='https://chatgpt.com/connector_platform_oauth_redirect';const {client_id}=await (await reg(redirect_uri)).json();assert.ok(client_id);
 const ctx={client_id,redirect_uri,resource:endpoint};const params={...ctx,response_type:'code',code_challenge:challenge,code_challenge_method:'S256',state:key(),scope:'goobi offline_access'};
 const url=info.authorization_endpoint+'?'+new URLSearchParams(params);const page=await fetch(url);assert.ok((await page.text()).includes('Goobi'));
 const post=(url,obj)=>fetch(url,{method:'POST',redirect:'manual',body:new URLSearchParams(obj),headers:{Origin:base.origin}});
 const token=extra=>post(info.token_endpoint,{...ctx,...extra});
 assert.equal((await post(url,{pin})).status,403);
 await call('goobi_pair_device',{fingerprint:fingerprint(d)});const ws=await open(base,d);t.after(()=>ws.terminate());
 const signal=async obj=>{const got=once(ws,'message');ws.send(JSON.stringify(obj));return JSON.parse((await got)[0])};
 assert.equal((await signal({login:fingerprint(pin)})).auth,'ready');
 assert.equal((await post(url,{pin:'0000000000000000'})).status,403);
 const redirect=await post(url,{pin});assert.equal(redirect.status,303);
 const cb=new URL(redirect.headers.get('location'));assert.equal(cb.searchParams.get('state'),params.state);
 assert.equal((await post(url,{pin})).status,403);
 const redemption={grant_type:'authorization_code',code:cb.searchParams.get('code'),code_verifier:verifier};
 assert.equal((await token({...redemption,code_verifier:key()})).status,400);
 const grant=await (await token(redemption)).json();assert.ok(grant.access_token && grant.refresh_token);
 assert.equal((await token(redemption)).status,400);
 const rpc=(cred,method='tools/list',params={})=>request({jsonrpc:'2.0',id:1,method,params},cred);
 const catalog=await (await rpc(grant.access_token)).json();assert.equal(catalog.result.tools.length,15);
 assert.ok(catalog.result.tools.every(d=>!d.name.includes('pair_device')));
 assert.ok((await (await rpc(grant.access_token,'tools/call',{name:'goobi_unpair_device',arguments:{fingerprint:fingerprint(d)}})).json()).result.isError);
 const refresh={grant_type:'refresh_token',refresh_token:grant.refresh_token};const next=await (await token(refresh)).json();assert.ok(next.access_token && next.refresh_token!==grant.refresh_token);
 assert.equal((await rpc(grant.access_token)).status,401);assert.equal((await token(refresh)).status,400);assert.equal((await rpc(next.access_token)).status,200);
 assert.equal((await signal({revoke:true})).auth,'revoked');assert.equal((await rpc(next.access_token)).status,401);
 ws.close();await once(ws,'close');
});

test('Consent navigation preserves same-origin POST, binds to this resource and never returns a code for foreign clients',async t=>{
  const {mf,base}=await start(key(),0,true);t.after(()=>mf.dispose());
  const redirect_uri='https://claude.ai/api/mcp/auth_callback';
  const registered=await fetch(new URL('/register',base),{method:'POST',body:JSON.stringify({redirect_uris:[redirect_uri]})});
  const {client_id}=await registered.json();
  const a=new URL('/authorize',base);a.search=new URLSearchParams({client_id,redirect_uri,response_type:'code',code_challenge_method:'S256',code_challenge:'A'.repeat(43),resource:new URL('/mcp',base).href});
  const page=await fetch(a);assert.equal(page.headers.get('referrer-policy'),'same-origin');
  const denied=await fetch(a,{method:'POST',headers:{Origin:'https://example.org'},body:new URLSearchParams({pin:key().slice(0,16)})});assert.equal(denied.status,403);
  a.searchParams.set('resource','https://example.org/mcp');assert.equal((await fetch(a)).status,400);
});

test('Root and challenge resource metadata describe the same protected service',async t=>{
  const {mf,base,request}=await start(key(),0,true);t.after(()=>mf.dispose());
  const challenge=(await request({},null)).headers.get('www-authenticate');const url=new URL(challenge.match(/resource_metadata="([^"]+)"/)[1]);
  assert.equal(url.pathname,'/.well-known/oauth-protected-resource/mcp');
  assert.deepEqual(await (await fetch(new URL('/.well-known/oauth-protected-resource',base))).json(),await (await fetch(url)).json());
  const r=await (await fetch(url)).json();assert.equal(r.resource,new URL('/mcp',base).href);
});

