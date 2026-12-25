import unittest,os,sys,io,zipfile,struct,hashlib,json
from pathlib import Path
class AssetTests(unittest.TestCase):
 def test_real_asset(self):
  self.assertTrue(Path(__file__).with_name('goobi_asset.py').is_file(),'GBA1 encoder missing')
  import goobi_asset as ga
  p=Path(os.environ['ARSA_PROJECT']);raw=ga.pack(p,lights=True)
  self.assertEqual(raw[:4],b'GBA1');self.assertEqual(raw[5:9],b'Arsa');self.assertEqual(raw[9:12],bytes((17,9,3)))
  (n,)=struct.unpack_from('<I',raw,12)
  with zipfile.ZipFile(p) as z:self.assertEqual(raw[16:16+n],z.read('textures/Sisik.png'))
  self.assertEqual(ga.pack(p)[11],0);self.assertTrue(n<len(raw)<=12582912)
  self.assertEqual(ga.pack(p,lights=True),raw)
  for invalid in [b'bad file',b'GBA1']:
   with self.assertRaises((ValueError,zipfile.BadZipFile)):ga.pack(io.BytesIO(invalid))
  with zipfile.ZipFile(p) as z:
   for kind in ('script','filename','triangles','material'):
    project=json.loads(z.read('project.json'));buf=io.BytesIO()
    if kind=='script':project['scene']['objects'].append({'type':'script','name':'Code'})
    if kind=='filename':project['meshes'][0]['entry']='../not-a-mesh'
    if kind=='material':project['materials'][0]['diffuse']=[1,2,3,4]
    with zipfile.ZipFile(buf,'w') as out:
     for item in z.namelist():
      content=z.read(item) if item!='project.json' else json.dumps(project)
      if kind=='triangles' and item=='meshes/Tubuh.w3dm':content=content.replace(b'F 14800 face',b'F 14801 face')
      out.writestr(item,content)
    with self.assertRaises(ValueError,msg=kind):ga.pack(buf)
  print('Arsa',len(raw),hashlib.sha256(raw).hexdigest())
if __name__=='__main__':unittest.main()
