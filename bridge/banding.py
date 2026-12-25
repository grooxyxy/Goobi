"""An inclined floor lit by a point light, only on isolated Android QA."""
import os,io,time,subprocess as sp,json,zipfile,re,sys
from pathlib import Path
from PIL import Image
import numpy as np
serial=os.environ['ANDROID_SERIAL']; assert re.fullmatch(r'emulator-\d+',serial)
pkg='com.grooxyxy.goobi.studio.qa'
work=Path(os.environ['TMPDIR'])/'goobi-030'/('band-'+sys.argv[1]);work.mkdir(parents=True,exist_ok=True)
def adb(*args,data=None):return sp.check_output(['adb','-s',serial,*args],input=data,timeout=60)
assert adb('shell','getprop','ro.kernel.qemu').strip()==b'1'
def shoot(title,shade=True,bias=1.):
    def obj(kind,name,pos,**kwargs):return dict(type=kind,name=name,pos=pos,scale=[1,1,1],rot=[0,0,0],**kwargs)
    m=dict(name='Stone',diffuse=[.88,.88,.88,1],ambient=[.7,.7,.7,1],emission=[0,0,0,1],specular=[0,0,0,1],brightness=14,perPixelLight=True,flags=dict(texture=False,light=True,culling=True,transparent=False,depth=True,depthWrite=True,vertexColor=False),interpolation=0)
    layout='Layout {\n  ViewportRow {\n    Viewport3D {\n      posZ: 0.0\n      orbitDistance: 7.5\n      rotY: -32\n      rotX: -32\n      rotZ: 0\n      orthographic: false\n      view: Rendered\n      showOverlays: false\n      showFloor: false\n      show3DCursor: false\n      ShowUi: true\n    }\n  }\n}\n'
    items=[obj('light','Point',[1,3.25,2.25],color=[1,1,1],intensity=1),obj('mesh','Plate',[0,0,0],mesh='Plate')]
    data=dict(version=4,container=dict(format=2,generator='Goobi'),fps=30,playing=False,fullscreen=True,meshes=[dict(name='Plate',entry='meshes/plate.w3dm')],scene=dict(objects=items),materials=[m],session=dict(frame=1,active='Point',selection=['Point']),layout=layout,render=dict(shadows=shade,softShadows=False,shadowResolution=512,shadowBias=bias))
    f=work/(title+'.w3d'); target='/data/data/'+pkg+'/files/'+f.name
    with zipfile.ZipFile(f,'w') as z:
        z.writestr('mimetype','application/vnd.whisk3d.project+zip');z.writestr('project.json',json.dumps(data))
        z.writestr('meshes/plate.w3dm','W3DMESH 1\nrequires V F\nname Plate\npoints 4\ncorners 4\nfaces 1\nsmooth 1\nV 4 point\n -4 0 4\n 4 0 4\n 4 0 -4\n -4 0 -4\nEND\nF 1 face\n 4 0 1 2 3\nEND\nNRM 4 corner\n'+' 0 127 0\n'*4+'END\nPARTS 1 global\n Stone\nEND\nPARTMAT 1 global\n 0 Stone\nEND\n')
    adb('shell','am','force-stop',pkg);adb('shell','run-as',pkg,'mkdir','-p','files');adb('shell','-T','run-as',pkg,'dd','of='+target,data=f.read_bytes());assert adb('exec-out','run-as',pkg,'stat','-c','%s',target).strip()==str(f.stat().st_size).encode()
    adb('shell','am','start','-W','-n',pkg+'/com.whisk3d.Whisk3DActivity','--es','w3d',target)
    time.sleep(6);deadline=time.monotonic()+55;prev=None
    while time.monotonic()<deadline:
        image=Image.open(io.BytesIO(adb('exec-out','screencap','-p'))).convert('RGB');assert image.size==(480,960)
        grey=np.asarray(image.convert('L'),dtype=int)[394:595,95:385]
        if grey.mean()>15 and prev is not None and np.abs(grey-prev).mean()<.8:break
        prev=grey;time.sleep(1.5)
    else:raise RuntimeError('Frame not stable')
    image.save(f.with_suffix('.png')); jumps=max((abs(np.diff(grey,axis=i))>50).sum() for i in (0,1));print(title,'average',grey.mean().round(2),'black %',100*(grey<12).mean(),'large transitions',jumps,flush=True);return grey,jumps
try:
    base,n=shoot('unshadowed',False);a,na=shoot('point');b,nb=shoot('bias-zero',True,0)
    assert n<12 and base.mean()>65
    assert max(na,nb)<30 and min(a.mean(),b.mean())>.96*base.mean(),'Unexpected stripes on a single face'
finally:adb('shell','am','force-stop',pkg)
