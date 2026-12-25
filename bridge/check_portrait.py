"""Run with Pillow and a fresh portrait screenshot from the 480x960 QA emulator."""
import sys
from PIL import Image
im=Image.open(sys.argv[1]).convert('RGB'); w,h=im.size
assert (w,h)==(480,960)
rows=[y for y in range(h) if sum(1 for x in range(w) if im.getpixel((x,y))==(97,230,193))>w*.75]
print('Full mint viewport border rows:', rows)
assert rows and rows[0]<80 and max(rows)>600, '3D workspace too short'
assert sum(n for n,color in im.getcolors(999999) if color==(255,255,255))>15000, 'Default scene not rendered'
