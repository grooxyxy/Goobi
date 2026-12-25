"""Goobi 0.4: offline static .w3d -> GBA1 conversion and a transport-neutral MCP sender.
No URL, shell, login or credential handling. The caller supplies a connected MCP client.
"""
import argparse, base64, hashlib, io, json, math, re, struct, zipfile
from pathlib import Path

LIMIT=12582912
FEATURES={'goobi_asset_'+part for part in ('begin','chunk','commit','cancel')}

def require(ok,msg='Unsupported or malformed static model'):
    if not ok: raise ValueError(msg)

def number(x,lo=0,hi=1):
    require(type(x) in (int,float) and lo<=x<=hi,'Numeric field out of bounds')
    return float(x)

def color(v):
    require(isinstance(v,list) and len(v) in (3,4))
    if len(v)==4:require(v[3]==1,'Only opaque colors supported')
    return [number(x) for x in v[:3]]

def label(name):
    require(isinstance(name,str)); s=re.sub('[^a-zA-Z0-9_ -]','_',name).strip()[:48].encode('ascii')
    require(s,'Empty name');return bytes([len(s)])+s

def rows(text):
    it=iter(text.decode('utf-8').splitlines());require(next(it)=='W3DMESH 1','Need W3DMESH 1 text')
    data={};metadata={}
    allowed={'V':60000,'F':100000,'FPART':100000,'NRM':300000,'UV':300000,'PARTS':32,'PARTMAT':32}
    for s in it:
        s=s.strip()
        if not s or s.startswith('#'):continue
        require(len(s)<256);key,rest=s.split(None,1)
        if key in ('name','points','corners','faces','smooth','requires','rverts','activeuv'):
            if key=='activeuv':require(rest.strip()=='0','Only UV map 0 supported')
            require(key not in metadata);metadata[key]=rest;continue
        require(key in allowed and key not in data,'Unsupported or duplicate block: '+key[:24]);n=int(rest.split()[0]);require(0<=n<=allowed[key])
        data[key]=[next(it).strip() for _ in range(n)];require(next(it).strip()=='END','Wrong block length')
    for k,h in [('V','points'),('F','faces'),('NRM','corners')]:require(len(data[k])==int(metadata[h]),'Missing or inconsistent '+k)
    return data

def geom(data,meta,matids,textured):
    v=data['V'];f=data['F'];norm=data['NRM'];uv=data.get('UV',[]);parts=data['PARTS'];mapping=data['PARTMAT']
    require(3<=len(v)<=60000 and 1<=len(f)<=100000 and 1<=len(parts)<=32 and len(parts)==len(mapping))
    slots=[]
    for i,item in enumerate(mapping):
        k,m=item.split(None,1);require(int(k)==i and m in matids,'Bad material mapping');slots.append(matids[m])
    require(uv or not textured.intersection(slots),'Textured mesh needs UV coordinates')
    out=bytearray(label(meta['name'])+struct.pack('<IIBB',len(v),len(f),bool(uv),len(slots))+bytes(slots))
    def nums(line,n,lo=0,hi=1):
        values=line.split();require(len(values)==n);return [number(float(x),lo,hi) for x in values]
    positions=[]
    for row in v:
        raw=struct.pack('<3f',*nums(row,3,-1000,1000));out.extend(raw);positions.append(struct.unpack('<3f',raw))
    slotlist=[0]*len(f);seen=set()
    for row in data.get('FPART',()):
        i,k=map(int,row.split());require(0<=i<len(f) and i not in seen and 0<=k<len(slots));seen.add(i);slotlist[i]=k
    require(len(norm)==len(f)*3 and (not uv or len(uv)==len(norm)),'Only triangles with corner normals and optional UVs supported')
    used=set()
    for i,row in enumerate(f):
        size,a,b,c=map(int,row.split());require(size==3 and min(a,b,c)>=0 and max(a,b,c)<len(v) and len({a,b,c})==3,'Triangle index')
        used.update((a,b,c));u=[y-x for x,y in zip(positions[a],positions[b])];w=[y-x for x,y in zip(positions[a],positions[c])]
        require(sum((u[k]*w[k-1]-u[k-1]*w[k])**2 for k in range(3))>1e-22,'Degenerate triangle')
        out.extend(struct.pack('<IIIB',a,b,c,slotlist[i]))
        for j in range(i*3,i*3+3):
            xyz=list(map(int,norm[j].split()));require(len(xyz)==3 and max(map(abs,xyz))<=127 and 124**2<=sum(x*x for x in xyz)<=130**2,'Bad normal')
            out.extend(struct.pack('<3b',*xyz))
        if uv:
            for j in range(i*3,i*3+3):out.extend(struct.pack('<2f',*nums(uv[j],2)))
    require(len(used)==len(v),'Unreferenced vertex');return out

def _pack(z,lights):
    entries=z.infolist();require(1<=len(entries)<=64 and sum(e.file_size for e in entries)<=40*1024*1024,'Archive too large')
    require(len(set(z.namelist()))==len(entries),'Duplicate archive name')
    for e in entries:
        require(e.compress_type in (0,8) and not e.flag_bits&1 and e.file_size<=24*1024*1024)
        require(re.fullmatch(r'(?:project\.json|mimetype|meshes/[^/\\:]{1,96}\.w3dm|textures/[^/\\:]{1,96}\.png)',e.filename),'Unexpected file in static asset')
    require(z.read('mimetype')==b'application/vnd.whisk3d.project+zip')
    require(z.getinfo('project.json').file_size<=1024*1024);p=json.loads(z.read('project.json'))
    require(p['version']==4 and p.get('container',{}).get('format')==2 and not p.get('scripts'))
    mats=p['materials'];meshes=p['meshes'];require(0<len(mats)<=32 and 0<len(meshes)<=24)
    matids={m['name']:i for i,m in enumerate(mats)};require(len(matids)==len(mats));tex=set();textures=set();mt=bytearray()
    for i,m in enumerate(mats):
        fl=m.get('flags',{});require(not any(fl.get(k) for k in ('transparent','normalMap','vertexColor')) and not m.get('shader'))
        if fl.get('texture'):
            require(m['texture'].startswith('textures/') and m['texture'] in z.namelist());textures.add(m['texture']);tex.add(i)
        values=color(m['diffuse'])+color(m.get('ambient',m['diffuse']))+color(m.get('specular',[0]*3))+color(m.get('emission',[0]*3))
        values.extend([number(m.get('brightness',32),0,128),number(m.get('roughness',.5)),number(m.get('metallic',0))]);mt.extend(label(m['name'])+struct.pack('<B15f',int(i in tex),*values))
    require(len(textures)<=1,'Only one embedded texture atlas');image=b''
    if textures:
        filename=textures.pop();require(z.getinfo(filename).file_size<=8388608);image=z.read(filename)
        require(image[:8]==b'\x89PNG\r\n\x1a\n' and image[12:16]==b'IHDR' and len(image)>=33)
        w,h,d,t=struct.unpack_from('>IIBB',image,16);require(0<w<=2048 and 0<h<=2048 and d==8 and t in (2,6),'Use one 8-bit RGB/RGBA PNG up to 2048 square')
        pos=8
        while pos<len(image):
            n,tag=struct.unpack_from('>I4s',image,pos);require(tag not in (b'acTL',b'iCCP',b'zTXt',b'iTXt'),'Use a plain, static PNG');pos+=12+n
        require(pos==len(image) and tag==b'IEND')
    nodes=p['scene']['objects'];groups=[];lamps=[];refs=[]
    def visit(node,depth):
        kind=node['type'];require(depth<=1 and kind in ('collection','light','mesh') and not node.get('scripts') and not node.get('modifiers'),'Only static collections, meshes and lights')
        require(node.get('scale',[1]*3)==[1]*3 and node.get('rot',[0]*3)==[0]*3,'Apply rotation/scale first')
        if kind!='light':require(node.get('pos',[0]*3)==[0]*3,'Bake mesh positions first')
        if kind=='collection':
            require(depth==0 and not groups);groups.append(node['name'])
            for child in node['children']:visit(child,1)
        else:
            require(not node.get('children'))
            if kind=='mesh':refs.append(node['mesh'])
            elif lights:
                require(not node.get('directional') and not node.get('area') and len(node['pos'])==3)
                values=[number(x,-10000,10000) for x in node['pos']]+color(node['color'])+color(node.get('ambient',[0,0,0]))+[number(node.get('intensity',1),0,10)]
                lamps.append(label(node['name'])+struct.pack('<10f',*values))
    for node in nodes:visit(node,0)
    require(len(lamps)<=4 and sorted(refs)==sorted(m['name'] for m in meshes) and len(set(refs))==len(meshes),'One object per mesh, up to four lamps')
    out=bytearray(b'GBA1'+label(groups[0] if groups else 'Model')+struct.pack('<BBBI',len(mats),len(meshes),len(lamps),len(image))+image+mt)
    vertices=faces=0
    require(len({m['entry'] for m in meshes})==len(meshes))
    for m in meshes:
        require(m['entry'].startswith('meshes/') and m['entry'] in z.namelist());data=rows(z.read(m['entry']))
        vertices+=len(data['V']);faces+=len(data['F']);require(vertices<=60000 and faces<=100000,'Too many points or triangles')
        out.extend(geom(data,m,matids,tex));require(len(out)<=LIMIT)
    out.extend(b''.join(lamps));require(len(out)<=LIMIT);return bytes(out)

def pack(path,lights=False):
    if not hasattr(path,'read'):require(Path(path).stat().st_size<=48*1024*1024,'File too large')
    try:
        with zipfile.ZipFile(path) as z:return _pack(z,lights)
    except (AttributeError,IndexError,KeyError,TypeError,OverflowError,StopIteration,struct.error,RecursionError,zipfile.BadZipFile) as err:
        raise ValueError('Invalid or unsupported static W3D data') from err

def upload(call,payload,position=(0,0,0),*,fingerprint=None,chunk_size=196608):
    """Sender-side helper. call(name,args) must raise on MCP errors and return the unwrapped value."""
    require(type(payload) is bytes and 12<=len(payload)<=LIMIT and payload.startswith(b'GBA1'));require(1<=chunk_size<=196608)
    require(len(position)==3);pos=[number(x,-10000,10000) for x in position]
    nm,np,nl=struct.unpack_from('3B',payload,5+payload[4]);require(1<=nm<=32 and 1<=np<=24 and nl<=4)
    status=call('goobi_bridge_status',{});require(status['paired'] and status['androidEditorConnected'] and status['canEdit'],'Enable edit on the paired phone')
    if fingerprint is not None:require(status['fingerprint']==fingerprint,'Phone mismatch')
    scene=call('goobi_scene',{});require(scene['session']==status['session'] and scene['canEdit'] and not scene['truncated'] and FEATURES<=set(scene['features']),'Scene or permission changed')
    before={o['objectId']:o for o in scene['objects']};require(len(before)+np+nl+1<=64,'Not enough room in scene')
    ids={k:scene[k] for k in ('session','sceneId')};digest=hashlib.sha256(payload).hexdigest()
    def send(step,**args):
        reply=call('goobi_asset_'+step,{**ids,**args});require(reply['session']==ids['session'],'Connection changed');return reply
    h=send('begin',sha256=digest,bytes=len(payload),position=pos);require(h['offset']==0);transfer=h['transfer']
    try:
        for start in range(0,len(payload),chunk_size):
            chunk=payload[start:start+chunk_size];r=send('chunk',transfer=transfer,offset=start,data=base64.b64encode(chunk).decode('ascii'))
            require(r['offset']==start+len(chunk),'Transfer acknowledgement mismatch')
    except Exception:
        try:send('cancel',transfer=transfer)
        except Exception:pass
        raise
    try:result=send('commit',transfer=transfer)
    except Exception as e:
        current=call('goobi_scene',{});raise RuntimeError('Commit uncertain; compare object IDs, do not retry: '+str([o['objectId'] for o in current['objects']])) from e
    after=call('goobi_scene',{});require(not after['truncated'] and all(after[k]==v for k,v in ids.items()),'Scene changed during transfer')
    now={o['objectId']:o for o in after['objects']};new=set(now)-set(before);root=result['object']['objectId']
    require(result['sha256']==digest and (result['materials'],result['meshes'],result['lights'])==(nm,np,nl))
    require(root in new and len(new)==1+np+nl and now[root]['type']=='collection' and all(now[k]['parentId']==root for k in new-{root}),'Unexpected collection')
    require(sum(now[k].get('triangles',0) for k in new)==result['triangles'])
    for k,o in before.items():
        require(k in now and all(now[k][field]==o[field] for field in ('name','position','scale','type')) and all(abs(a-b)<1e-4 for a,b in zip(now[k]['rotation'],o['rotation'])),'An existing object changed')
    return result

if __name__=='__main__':
    cli=argparse.ArgumentParser(description='Convert a local static Goobi .w3d to the bounded GBA1 transfer format. No network.')
    cli.add_argument('input',type=Path);cli.add_argument('output',type=Path);cli.add_argument('--lights',action='store_true');args=cli.parse_args()
    payload=pack(args.input,args.lights)
    with args.output.open('xb') as out:out.write(payload)
    print(len(payload),'bytes SHA256',hashlib.sha256(payload).hexdigest())
