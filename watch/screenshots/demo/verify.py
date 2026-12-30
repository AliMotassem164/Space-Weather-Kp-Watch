"""Decode all frames, verify the MP4 timing and check the run evidence."""
from pathlib import Path
import re
import subprocess
import sys
from record import HERE, MOVIE, evidence, encoder

if not __debug__:
    raise RuntimeError('Assertions must be enabled')
folder = Path(sys.argv[1]) if len(sys.argv)>1 else HERE
evidence((folder/'offline-execution.txt').read_text(encoding='utf8'))
media = folder/MOVIE
with media.open('rb') as fp:
    assert fp.read(8)[4:]==b'ftyp'
log = subprocess.run([encoder(),'-hide_banner','-nostats','-xerror','-i',str(media),
                      '-vf','showinfo','-an','-f','null','-'],
                     check=True,stderr=subprocess.PIPE,text=True,errors='replace').stderr
print(next(line for line in log.splitlines() if 'Duration:' in line))
print(next(line for line in log.splitlines() if 'Video:' in line))
assert 'Duration: 00:00:15.00,' in log
assert re.search(r'Video: h264 .*1920x1080.*30 fps',log)
scale=re.search(r'config in time_base:\s*(\d+)/(\d+), frame_rate:\s*30/1',log)
assert scale
a,b=map(int,scale.groups())
frames=re.findall(r'n:\s*(\d+)\s+pts:\s*(\d+)\s+pts_time:[^\n]*?checksum:([0-9A-F]+)',log)
assert len(frames)==450,len(frames)
for idx,(n,t,_) in enumerate(frames):
    assert idx==int(n) and int(t)*a*30==idx*b
assert len(set(row[2] for row in frames))>425
print('PASS 450 decoded frames with exact 1/30 s spacing')
if len(sys.argv)>2:
    preview=Path(sys.argv[2])
    select='+'.join(f'eq(n\\,{i})' for i in [35,94,128,144,165,182,201,252,332,368,404,449])
    subprocess.run([encoder(),'-loglevel','error','-n','-i',str(media),
        '-vf',f'select={select},scale=600:338,tile=2x6','-frames:v','1','-update','1',str(preview)],check=True)

