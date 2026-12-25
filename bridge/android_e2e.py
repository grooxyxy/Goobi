"""Real SDK → workerd on loopback → QA APK in a disposable Android emulator.
Run via `node emulator.mjs`. Uses a fresh process with an unsaved default scene.
"""
import asyncio, json, os, re, subprocess as sp, sys, tempfile, time, threading
from pathlib import Path
import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

serial=os.getenv('ANDROID_SERIAL','emulator-5580')
assert re.fullmatch(r'emulator-\d+',serial)
package='com.grooxyxy.goobi.studio.qa'
artifacts=Path(os.environ.get('GOOBI_QA_ARTIFACTS') or Path(tempfile.gettempdir())/'goobi-qa/frames')
artifacts.mkdir(exist_ok=True,parents=True)

def adb(*args):
    return sp.check_output(['adb','-s',serial,*map(str,args)],timeout=65)

def shot(name):
    p=artifacts/(name+'.png');p.write_bytes(adb('exec-out','screencap','-p'));print(p)

latest_nodes=[]
probe=None
condition=threading.Condition()
clean_exit=threading.Event()
stopped=threading.Event()
resumed=threading.Event()

def track_views():
    global latest_nodes
    for line in probe.stdout:
        if line.strip()=='INSTRUMENTATION_CODE: -1':clean_exit.set()
        if 'PHASE=STOPPED' in line:stopped.set()
        if 'PHASE=RESUMED' in line:resumed.set()
        prefix='INSTRUMENTATION_STATUS: GOOBI_QA_NODES='
        if line.startswith(prefix):
            with condition:
                latest_nodes=json.loads(line[len(prefix):])
                print('Real app panel controls:',len(latest_nodes),flush=True)
                condition.notify_all()
        elif line.startswith(('Error','Failure','INSTRUMENTATION_FAILED')):
            print(line[:180])

def start_probe():
    global probe
    assert re.fullmatch(r'emulator-\d+',serial) and package=='com.grooxyxy.goobi.studio.qa'
    assert adb('shell','getprop','ro.kernel.qemu').strip()==b'1'
    probe=sp.Popen(['adb','-s',serial,'shell','am','instrument','-w','-r','org.goobi.uitest/.PanelProbe'],stdout=sp.PIPE,stderr=sp.STDOUT,text=True,bufsize=1)
    threading.Thread(target=track_views,daemon=True).start()

def nodes(want='Panel Goobi'):
    def ready(n):
        x,y,x2,y2=map(int,re.findall(r'-?\d+',n['bounds']))
        return n['content-desc'].startswith(want) and x2>x>=0 and y2>y>=0 and x2<=480 and y2<=960
    with condition:
        ok=condition.wait_for(lambda:any(ready(n) for n in latest_nodes),timeout=45)
        assert ok,('Test app missing control',want,probe.poll())
        return list(latest_nodes)

def find(ns, text):
    for n in ns:
        if (n.get('text')==text or n.get('content-desc','').startswith(text)
                or (n.get('class')=='android.widget.Switch' and n.get('text','').startswith(text+' '))):return n
    raise AssertionError((text, [n.get('text','')[:42] for n in ns]))

def tap(n):
    x,y,r,b=map(int,re.findall(r'\d+',n['bounds']));adb('shell','input','tap',(x+r)//2,(y+b)//2); time.sleep(1.3)

async def verify():
    endpoint, token=sys.stdin.read().splitlines()
    assert endpoint=='http://127.0.0.1:8765/mcp'
    assert adb('shell','getprop','ro.kernel.qemu').strip()==b'1'
    assert b'org.goobi.uitest/.PanelProbe' in adb('shell','pm','list','instrumentation',package), 'run bash probe.sh first'
    adb('reverse','tcp:8765','tcp:8765')
    adb('shell','am','force-stop',package)
    start_probe()
    nodes()
    import io
    from PIL import Image
    deadline=time.monotonic()+115
    time.sleep(5)  # software-only AVD: let the first GLES surface settle before screencap
    while True:
        image=adb('exec-out','screencap','-p')
        im=Image.open(io.BytesIO(image)).convert('RGB')
        whites=sum(count for count,rgb in im.getcolors(999999) if rgb==(255,255,255))
        if whites>15000:break
        assert time.monotonic()<deadline,'Scene did not render'
        time.sleep(1.5)
    (artifacts/'editor.png').write_bytes(image)
    header=find(nodes(),'Panel Goobi'); print('Rendered with',whites,'white pixels; opening panel',header['bounds']);tap(header)
    ns=nodes('Salin ID publik Goobi:');header=find(ns,'Panel Goobi');shot('pairing');public_id=find(ns,'Salin ID publik Goobi:')['content-desc'].split(': ')[1]
    assert re.fullmatch('[0-9a-f]{64}',public_id)
    assert find(ns,'Izinkan edit sesi ini')['enabled']=='false'
    async with httpx2.AsyncClient(headers={'Authorization':'Bearer '+token},timeout=36,trust_env=False) as http:
        for mode in ['discover','initialize']:
            async with streamable_http_client(endpoint,http_client=http) as streams:
                async with ClientSession(*streams[:2],read_timeout_seconds=37) as session:
                    await getattr(session,mode)()
                    names=[t.name for t in (await session.list_tools()).tools]
                    assert {'goobi_guide','goobi_vessel','goobi_mesh','goobi_transform'}<=set(names)
                    print('MCP',mode,session.protocol_version,names)
                    async def call(name,args=None,error=None):
                        result=await session.call_tool('goobi_'+name,args or {})
                        text=result.content[0].text
                        if error:
                            assert result.is_error and error in text,(name,text);print('Rejected',error);return
                        assert not result.is_error,(name,text)
                        return json.loads(text)
                    assert not (await call('bridge_status'))['androidEditorConnected']
                    if mode=='discover':
                        assert (await call('pair_device',{'fingerprint':public_id}))['paired'];continue
                    tap(find(ns,'Hubungkan'));time.sleep(3);shot('connection')
                    status=await call('bridge_status');print('Native session',status['androidEditorConnected'],status.get('note',''))
                    assert status['androidEditorConnected'] and not status['canEdit']
                    before=await call('scene');print('BEFORE count',len(before['objects']));assert not before['truncated']
                    ids={'sceneId':before['sceneId'],'session':before['session']}
                    add={**ids,'shape':'sphere'}
                    await call('add',add,'READ_ONLY');assert (await call('scene'))['objects']==before['objects']
                    await call('vessel',{**ids,'shape':'mug'},'READ_ONLY')
                    assert 'goobi_vessel' in before['features']
                    target=next(o for o in before['objects'] if o['type']=='mesh')
                    targetArgs={**ids,'objectId':target['objectId']}
                    current=(await call('materials',targetArgs))['slots'];assert current and current[0]['slot']==0
                    await call('material',{**targetArgs,'slot':0,'color':'#1099AB'},'READ_ONLY')
                    await call('asset_begin',{**ids,'bytes':100,'sha256':'0'*64},'READ_ONLY')
                    tap(find(ns,'Izinkan edit sesi ini'))
                    assert (await call('bridge_status'))['canEdit'];shot('editing')
                    tap(find(nodes('Salin ID publik Goobi:'),'Salin kode AI'))
                    assert find(nodes('Kode AI disalin'),'Kode AI disalin')['enabled']=='true'
                    print('PASS phone issued an ephemeral code and received acknowledgment')
                    tap(find(ns,'Tutup'))
                    adb('shell','input','keyevent','KEYCODE_HOME')
                    assert stopped.wait(15),'No onStop seen'
                    time.sleep(2.5)
                    status2=await call('bridge_status')
                    print('After Home:',status2['androidEditorConnected'],status2['canEdit'],status2.get('note',''))
                    assert status2['androidEditorConnected'], 'Switching apps lost the native editor'
                    assert status2['session']==status['session'] and status2['canEdit']
                    assert (await call('scene'))['objects']==before['objects']
                    sv=adb('shell','dumpsys','activity','services',package).decode()
                    assert 'GoobiService' in sv and 'isForeground=true' in sv, 'missing foreground service'
                    await call('add',{**add,'sceneId':before['sceneId']+100},'SCENE_CHANGED')
                    cup=(await call('vessel',{**ids,'shape':'mug','position':[0,0,2]}))['object']
                    print('MUG',cup)
                    assert cup['vertices']==1148 and cup['triangles']==2296 and cup['active'] and cup['name']=='Mug'
                    actual=(await call('scene'))['objects'];assert len(actual)==len(before['objects'])+1 and cup in actual
                    for old in before['objects']:
                        saved=next(o for o in actual if o['objectId']==old['objectId']);assert {**old,'active':saved['active']}==saved
                    verts=[[0,0,0],[1,0,0],[0,1,0],[0,0,1]]
                    tri={**ids,'vertices':verts,'triangles':[[0,2,1],[0,1,3],[1,2,3],[0,3,2]],'position':[-2,0,0]}
                    await call('mesh',{**tri,'triangles':[[0,2,1],[0,2,3]]},'INVALID_MESH')
                    assert (await call('scene'))['objects']==actual
                    tetra=(await call('mesh',tri))['object'];assert tetra['vertices']==4 and tetra['triangles']==4
                    before=await call('scene');assert len(before['objects'])==len(actual)+1
                    obj=(await call('add',add))['object'];assert obj['type']=='mesh' and obj['active'];print('ADDED',obj)
                    xform={'position':[2.5,0,0.5],'rotation':[0,0,30],'scale':[.75,.75,.75]}
                    params={**ids,'objectId':obj['objectId'],**xform}
                    after=(await call('transform',params))['object'];print('TRANSFORM',after)
                    scene=await call('scene');assert len(scene['objects'])==len(before['objects'])+1
                    for k,v in xform.items():assert all(abs(a-b)<1.e-5 for a,b in zip(after[k],v)),(k,v,after[k])
                    assert [o for o in scene['objects'] if o['objectId']==after['objectId']]==[after]
                    print('Background: same session, grant, read, add, transform and readback OK')
                    paint={**ids,'objectId':cup['objectId'],'slot':0,'color':'#1099AB','specular':'#DADADA','emission':'#010203','roughness':0.32,'metallic':0.46,'shininess':63}
                    await call('material',{**paint,'slot':63},'NO_SLOT')
                    await call('material',paint)
                    cupSlot=(await call('materials',{**ids,'objectId':cup['objectId']}))['slots'][0]
                    print('Cup paint:',cupSlot)
                    for k in ['color','emission','specular','metallic','roughness','shininess']:
                        if isinstance(paint[k],str):assert cupSlot[k]==paint[k]
                        else:assert abs(cupSlot[k]-paint[k])<1.e-5
                    assert (await call('materials',targetArgs))['slots']==current
                    print('PASS material slot changed independently of default')
                    if os.environ.get('GOOBI_TEST_FORGE'):
                        from forge.android_test import verify_forge
                        await verify_forge(call,ids)
                        scene=await call('scene')
                    if os.environ.get('GOOBI_TEST_ASSET'):
                        from asset_android import verify_asset
                        # Only the isolated test editor. Park the QA fixtures outside the camera.
                        for i,o in enumerate(scene['objects']):
                            if o['type']=='mesh':await call('transform',{**ids,'objectId':o['objectId'],'position':[70+10*i,0,-20]})
                        scene=await call('scene')
                        await verify_asset(call,ids,scene,os.environ['GOOBI_TEST_ASSET'])
                        scene=await call('scene')
                    adb('shell','am','start','-W','-n',package+'/com.whisk3d.Whisk3DActivity')
                    assert resumed.wait(15),'QA activity was not resumed'
                    time.sleep(8 if os.environ.get('GOOBI_TEST_ASSET') else 3.5);shot('after')
                    if os.environ.get('GOOBI_TEST_ASSET'):
                        image=Image.open(artifacts/'after.png').convert('RGB').crop((12,128,468,574))
                        pixels=image.getcolors(999999)
                        teal=sum(n for n,(r,g,b) in pixels if g>r*1.48 and g>38 and b>44)
                        red=sum(n for n,(r,g,b) in pixels if r>g*1.48 and r>b*1.4 and r>65)
                        print('Viewport teal and red pixels:',teal,red);assert teal>1200 and red>550
                    visible=await call('scene')
                    assert visible['session']==status['session'], 'Socket changed while resuming'
                    assert len(visible['objects'])==len(scene['objects']) and visible['sceneId']==scene['sceneId']
                    expected={o['objectId']:o for o in scene['objects']}
                    actual={o['objectId']:o for o in visible['objects']}
                    assert actual.keys()==expected.keys()
                    for i,old in expected.items():
                        for key,v in old.items():
                            if actual[i][key]!=v: print('RESUME DELTA',i,key,v,actual[i][key])
                            if key=='rotation':
                                assert len(v)==len(actual[i][key]) and all(abs(a-b)<1.e-5 for a,b in zip(v,actual[i][key])), (key,v,actual[i][key])
                            else:
                                assert actual[i][key]==v,(key,v,actual[i][key])
                    assert [o['objectId'] for o in scene['objects']]==[o['objectId'] for o in visible['objects']]
                    print('PASS same scene, transforms (rotation tolerance 0.00001 degree), order and session after resume')
                    tap(header); ns=nodes('Salin ID publik Goobi:');tap(find(ns,'Izinkan edit sesi ini'))
                    await call('transform',params,'READ_ONLY')
                    tap(find(ns,'Putuskan'));time.sleep(.6)
                    assert not (await call('bridge_status'))['androidEditorConnected']
                    assert 'GoobiService' not in adb('shell','dumpsys','activity','services',package).decode()
                    ns=nodes('Salin ID publik Goobi:');tap(find(ns,'Hubungkan'));time.sleep(2)
                    new=await call('bridge_status');assert new['androidEditorConnected'] and not new['canEdit'] and new['session']!=status['session']
                    tap(find(nodes('Salin ID publik Goobi:'),'Tutup'))
                    adb('shell','am','force-stop',package);time.sleep(1.5)
                    assert not (await call('bridge_status'))['androidEditorConnected']
                    assert 'GoobiService' not in adb('shell','dumpsys','activity','services',package).decode()
                    assert not (await call('unpair_device',{'fingerprint':public_id}))['paired']
                    print('PASS Home, resume, revoke, disconnect, fresh read-only session and force-stop')
try:
    asyncio.run(verify())
finally:
    adb('reverse','--remove','tcp:8765')
    if probe and probe.poll() is None:
        adb('shell','am','force-stop',package)
        try:probe.wait(timeout=5)
        except sp.TimeoutExpired:probe.terminate()