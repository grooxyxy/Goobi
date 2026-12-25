"""Usage: python check_apk.py <APK> <bundle|qa>. Needs SDK build-tools on PATH."""
import hashlib, subprocess as sp, sys, zipfile
from pathlib import Path
apk, mode = sys.argv[1:]
root = Path(__file__).resolve().parents[1]
info = sp.check_output(['aapt','dump','badging',apk],text=True)
package = 'com.grooxyxy.goobi.studio' + ('.qa' if mode == 'qa' else '')
assert "package: name='" + package + "'" in info, info.splitlines()[0]
assert "application-label:'Goobi'" in info and "launchable-activity: name='com.whisk3d.Whisk3DActivity'" in info
assert "uses-permission: name='android.permission.INTERNET'" in info
assert "uses-permission: name='android.permission.FOREGROUND_SERVICE_SPECIAL_USE'" in info
assert "versionName='0.6.1'" in info
xml=sp.check_output(['aapt','dump','xmltree',apk,'AndroidManifest.xml'],text=True)
assert 'com.whisk3d.GoobiService' in xml and 'android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE' in xml
with zipfile.ZipFile(apk) as z:
    assert not z.testzip()
    dex = b''.join(z.read(n) for n in z.namelist() if n.endswith('.dex'))
    for marker in [b'GoobiBridge',b'nativeRun',b'nativeGrant',b'goobi_transform',b'goobi_scene',b'goobi_add',b'goobi_vessel',b'goobi_mesh',b'goobi_material',b'goobi_materials',b'goobi_asset_begin',b'goobi_asset_chunk',b'goobi_asset_commit',b'goobi_asset_cancel',b'login',b'revoked',b'Salin kode AI']:
        assert marker in dex, marker
    if mode == 'qa': assert b'ws://127.0.0.1:8765/device' in dex
    else:
        assert b'wss://goobimcp.grooxyxy.workers.dev/device' in dex
        assert b'ws://127.0.0.1' not in dex and 'application-debuggable' not in info
    assert b'GOOBI_TOKEN' not in dex and b'org/goobi/uitest' not in dex
    assert b'nativeToggleLights' in dex and b'GoobiService' in dex
    assert z.read('assets/licenses/Goobi.txt') == (root/'platform/android/app/src/main/assets/licenses/Goobi.txt').read_bytes()
    for abi in (['x86_64'] if mode=='qa' else ['arm64-v8a','x86_64']):
        for lib in ['libmain.so','libSDL2.so','libc++_shared.so']:
            data = z.read('lib/'+abi+'/'+lib)
            assert data[:4] == b'\x7fELF'
            if lib in ('libmain.so','libSDL2.so'):
                assert b'SDL_GoobiSetPausePump' in data
                assert data == (root/'platform/android/libs'/abi/lib).read_bytes()
            if lib=='libmain.so':
                assert b'Java_com_whisk3d_GoobiBridge_nativeSession' in data and b'forgeVersion' in data
                assert b'Java_com_whisk3d_GoobiPanel_nativeToggleLights' in data
                assert b'Java_com_whisk3d_GoobiBridge_nativeRun' in data and b'Java_com_whisk3d_GoobiBridge_nativeAsset' in data
                assert b'Java_com_whisk3d_GoobiBridge_nativeGrant' in data
    for f in ['res/config.ini','res/Skins/Whisk3D/skin.ini','res/Skins/Whisk3D/font.png','res/inter_atlas.png']:
        assert z.read('assets/'+f)==(root/f).read_bytes()
    assert not any(n.endswith(('.keystore','.p12','.jks','.html')) for n in z.namelist())
sp.check_call(['apksigner','verify','--verbose',apk])
sp.check_call(['zipalign','-c','-P','16','4',apk])
print('GOOBI APK OK', package, mode,hashlib.sha256(Path(apk).read_bytes()).hexdigest())