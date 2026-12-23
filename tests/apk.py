import os
import subprocess as sp
from pathlib import Path
import zipfile

apk=Path('dist/Raut3D-0.1.0.apk')
assert apk.is_file(), 'APK belum dibangun'
tools=Path(os.environ['BUILD_TOOLS'])
sp.run([tools/'apksigner','verify','--verbose',apk],check=True)
sp.run([tools/'zipalign','-c','4',apk],check=True)
info=sp.check_output([tools/'aapt','dump','badging',apk],text=True)
for key in ["name='id.goobi.raut'", "sdkVersion:'26'", "targetSdkVersion:'35'", "launchable-activity: name='id.goobi.raut.MainActivity'",'android.permission.INTERNET']:
    assert key in info,(key,info[:700])
assert 'android.permission.WRITE_EXTERNAL_STORAGE' not in info
with zipfile.ZipFile(apk) as z:
    dex=z.read('classes.dex')
    assert b'onRenderProcessGone' in dex, 'Must handle WebView renderer termination'
    assert z.read('assets/Raut3D.html')==Path('dist/Raut3D.html').read_bytes()
    for expected in [b'id/goobi/raut/MainActivity',b'127.0.0.1',b'rautRpc',b'openProject',b'android.intent.action.CREATE_DOCUMENT',b'android.intent.action.OPEN_DOCUMENT']:
        assert expected in dex,expected
    assert z.testzip() is None
print('Manifest, signature, alignment, assets, DEX, ZIP integrity OK:',apk.stat().st_size,'bytes')
