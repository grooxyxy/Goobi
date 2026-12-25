import hashlib,base64,os
from pathlib import Path
async def verify_asset(call,ids,scene,path):
    assert os.environ.get('ANDROID_SERIAL','').startswith('emulator-')
    data=Path(path).read_bytes()
    assert data[:4]==b'GBA1'
    digest=hashlib.sha256(data).hexdigest()
    async def begin(blob,sha=None):
        result=await call('asset_begin',{**ids,'bytes':len(blob),'sha256':sha or hashlib.sha256(blob).hexdigest(),'position':[0,0,0]})
        assert result['offset']==0;return {**ids,'transfer':result['transfer']}
    async def chunk(handle,b,pos=0,error=None):
        ret=await call('asset_chunk',{**handle,'data':base64.b64encode(b).decode(),'offset':pos},error)
        if not error:assert ret['offset']==pos+len(b)
    small=b'Not a Goobi asset'; h=await begin(small)
    await call('asset_commit',h,'INCOMPLETE_TRANSFER');await chunk(h,small,1,'INVALID_OFFSET')
    await call('asset_cancel',h);await chunk(h,small,0,'STALE_TRANSFER')
    h=await begin(small,'0'*64);await chunk(h,small);await call('asset_commit',h,'CHECKSUM_MISMATCH')
    h=await begin(small);await chunk(h,small);await call('asset_commit',h,'INVALID_ASSET')
    assert (await call('scene'))['objects']==scene['objects']; print('PASS failed uploads did not edit scene')
    from goobi_asset import upload
    import asyncio
    loop=asyncio.get_running_loop();commits=[]
    def client(name,args):
        if name=='goobi_asset_commit':commits.append(args)
        return asyncio.run_coroutine_threadsafe(call(name[6:],args),loop).result(timeout=38)
    result=await asyncio.to_thread(upload,client,data,position=(0,0,0),fingerprint=(await call('bridge_status'))['fingerprint'])
    assert len(commits)==1;h=commits[0]
    print('PASS client helper, Arsa bytes',len(data),'points',result['points'],'triangles',result['triangles'],'materials',result['materials'],'lights',result['lights'],flush=True)
    assert result['sha256']==digest and result['meshes']==9 and result['points']==15556 and result['triangles']==30948 and result['materials']==17 and result['lights']==3
    await call('asset_commit',h,'STALE_TRANSFER')
    live=await call('scene');old={o['objectId']:o for o in scene['objects']}
    created=[o for o in live['objects'] if o['objectId'] not in old];assert len(created)==13 and not live['truncated']
    for prev in live['objects']:
        if prev['objectId'] in old:assert {**old[prev['objectId']],'active':prev['active']}==prev
    root=result['object']['objectId'];assert any(o['objectId']==root for o in created)
    parts={o['name']:o for o in created if o['type']=='mesh'}
    assert len(parts)==9 and sum(o['triangles'] for o in parts.values())==30948
    assert all(o['parentId']==root for o in parts.values())
    async def slots(p):return (await call('materials',{**ids,'objectId':parts[p]['objectId']}))['slots']
    skin=(await slots('Tubuh'))[0];assert skin['textured'] and parts['Tubuh']['uv']
    armor=await slots('Zirah');print('Armor slots',[(s['name'],s['color']) for s in armor])
    assert {'#EDA948','#A52D2B'}<={s['color'] for s in armor}
    assert any(s['emission']!='#000000' for s in await slots('Permata'))
    gem=await slots('Permata');slot=next(s for s in armor if s['color']=='#EDA948')
    await call('material',{**ids,'objectId':parts['Zirah']['objectId'],'slot':slot['slot'],'color':'#D8F4E8'})
    assert (await slots('Zirah'))[slot['slot']]['color']=='#D8F4E8' and (await slots('Permata'))==gem
    await call('material',{**ids,'objectId':parts['Zirah']['objectId'],'slot':slot['slot'],'color':'#EDA948'})
    assert (await slots('Zirah'))[slot['slot']]['color']=='#EDA948'
    print('PASS Arsa UV, texture reference, emission, gold, red, per-part copy and 3 lights')
