"""Android render contrast test, disposable Goobi QA only."""
import subprocess as sp, time, os, sys, re, io
from pathlib import Path
from PIL import Image, ImageChops
import numpy as np
serial=os.environ['ANDROID_SERIAL'];pkg='com.grooxyxy.goobi.studio.qa'
assert re.fullmatch('emulator-[0-9]+',serial)
def adb(*args, data=None):
    return sp.check_output(['adb','-s',serial,*args],input=data,timeout=45)
assert adb('shell','getprop','ro.kernel.qemu').strip()==b'1'
work=Path(os.environ['TMPDIR'])/'goobi-030'/('lights-'+sys.argv[1]);work.mkdir(parents=True,exist_ok=True)
colors={'Putih':(1,1,1),'Merah':(1,0,0)}
def create(name,mode,c):
    text=f"""Whisk3D {{
    version: 20251127
    Scene {{
        clearScreen: true
        background: "0.08, 0.11, 0.15, 1.0"
        Collection {{
            name: "Tes Lampu Goobi"
            Light {{
                name: "{name}"
                x: -2.0
                y: 4.0
                z: 3.0
                r: {c[0]}
                g: {c[1]}
                b: {c[2]}
            }}
            Mesh {{
                name: "Kubus Uji"
                x: 0.0
                y: 0.0
                z: 0.0
                scale: 1.0
            }}
        }}
    }}
    Layout {{
        ViewportRow {{
            Viewport3D {{
                orthographic: false
                ViewFromCameraActive: false
                showOverlays: false
                ShowUi: true
                showFloor: false
                showYaxis: false
                showXaxis: false
                orbitDistance: 8.6
                view: {mode}
            }}
        }}
    }}
}}
"""
    return text.encode()

def shoot(name,mode,color):
    f=work/(name+'-'+mode+'.w3d');f.write_bytes(create(name,mode,color))
    target='/data/data/'+pkg+'/files/'+f.name
    adb('shell','am','force-stop',pkg)
    adb('shell','run-as',pkg,'mkdir','-p','files')
    adb('shell','-T','run-as',pkg,'dd','of='+target,data=f.read_bytes())
    assert adb('exec-out','run-as',pkg,'stat','-c','%s',target).strip()==str(f.stat().st_size).encode()
    adb('shell','am','start','-W','-n',pkg+'/com.whisk3d.Whisk3DActivity','--es','w3d',target)
    deadline=time.monotonic()+70;time.sleep(6); last=None
    while True:
        image=Image.open(io.BytesIO(adb('exec-out','screencap','-p'))).convert('RGB');assert image.size==(480,960)
        im=np.asarray(image)[150:855,35:445].astype(int)
        if im.std()>12 and last is not None and np.mean(abs(im-last))<0.9:break
        if time.monotonic()>deadline:raise RuntimeError('No stable preview')
        last=im;time.sleep(1.5)
    image.save(f.with_suffix('.png')); r,g,b=im.transpose(2,0,1)
    red=((r-g>50)&(r-b>50)&(r>80)).sum(); colored=np.count_nonzero((r>80)|(g>80)|(b>80));print(name,mode,'red:',red,'bright:',colored,'center:',im[300,200].tolist(),flush=True)
    return im
try:
    frames={}
    for mode in ('Rendered','MaterialPreview'):
        for name,color in colors.items():frames[mode,name]=shoot(name,mode,color)
    def compare(mode):
        a=frames[mode,'Putih'];b=frames[mode,'Merah'];r,g,bl=b.transpose(2,0,1);delta=a-b
        count=np.count_nonzero((r>80)&(r-g>40)&(r-bl>40)&(delta[:,:,1]>40)&(delta[:,:,2]>40));print(mode,'white to red pixels',count,'changed pixels',np.count_nonzero(np.abs(delta).max(axis=2)>10));return count
    n=compare('Rendered');prev=compare('MaterialPreview')
    assert n>5000,'Rendered is not responding to scene color'
    assert prev<200,'Unexpected scene light in MaterialPreview'
    if sys.argv[1]!='before':
        # Two clickable Android TextViews in the top bar: Lampu, MCP. Determine
        # bounds from the rendered QA app rather than guessing screen positions.
        layout=adb('shell','dumpsys','activity','top').decode().split('ACTIVITY '+pkg+'/')[-1]
        candidates=[]
        for line in layout.splitlines():
            if 'android.widget.TextView{' not in line or not re.search(r'C[.L]\.',line):continue
            match=re.search(r' (\d+),(\d+)-(\d+),(\d+)\}',line)
            if not match:continue
            x,y,r,b=map(int,match.groups())
            if b>y and y<=15 and b<=60 and x>40:candidates.append(((x+r)//2,(y+b)//2))
        assert len(candidates)==2,candidates
        tap=min(candidates);print('Lampu button at',tap)
        for action,mode in [('Lampu-on','Rendered'),('Lampu-off','MaterialPreview')]:
            adb('shell','input','tap',*map(str,tap));time.sleep(2.4)
            image=Image.open(io.BytesIO(adb('exec-out','screencap','-p'))).convert('RGB')
            image.save(work/(action+'.png'));pixels=np.asarray(image)[150:855,35:445].astype(int)
            diff=np.abs(pixels-frames[mode,'Merah']).max(axis=2)
            print(action, 'mean pixel error against reference:',diff.mean(), 'center',pixels[300,200].tolist())
            assert diff.mean()<1.0,'Lampu did not switch to expected shading'
        adb('shell','input','swipe',*map(str,tap),*map(str,tap),'940'); time.sleep(3)
        im=Image.open(io.BytesIO(adb('exec-out','screencap','-p'))).convert('RGB'); im.save(work/'stable.png')
        stable=np.asarray(im)[150:855,35:445].astype(int)
        r,g,b=stable.transpose(2,0,1)
        assert ((r>100)&(r-g>60)&(r-b>60)).sum()>5000,'Stable light preset must still use red lamp'
        assert np.mean(abs(stable-frames['Rendered','Merah']))>0.2,'Expected a small fill in stable preview'
        print('PASS taps, long press for stable shading, color preserved')
finally:
    adb('shell','am','force-stop',pkg)