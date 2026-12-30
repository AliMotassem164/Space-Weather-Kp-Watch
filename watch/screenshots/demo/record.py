"""Render a 450-frame cut from a verified run and the real Chromium scene."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from datetime import datetime,timedelta
from collections import defaultdict
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0,str(ROOT/'runtime/demo-codecs'))
MOVIE = 'Space_Weather_Kp_Watch_Demo.mp4'
MARK = '\n----- SPARK DRIVER LOG -----\n'

def evidence(raw):
    events, spark = raw.split(MARK,1)
    actions = {r['action']:r for r in map(json.loads, events.splitlines())}
    source = actions['offline input']
    topic = source['topic']
    assert re.fullmatch('kp2-test-stability-[0-9]+',topic)
    assert actions['isolated NiFi flow imported']['publisher']==topic
    assert source['production']['checkpoint_digest']==actions['Spark finished']['production']['checkpoint_digest']
    counts=actions['verified routing']
    obs=source['rows']
    replay=source['control']
    assert replay[:-1]==obs and replay[-1]['kp_index']==10
    assert counts['received']==len(obs)+len(replay)==counts['valid']+counts['invalid']
    assert counts['valid']==counts['duplicates']+counts['unique']
    assert counts['unique']==counts['quiet']+counts['published']
    kafka=actions['Kafka read_committed']
    records=kafka['records']
    assert len(records)==counts['published']
    progress=[json.loads(line[9:]) for line in spark.splitlines() if line.startswith('PROGRESS ')]
    for name in ('input','windows_'):
        q=[x for x in progress if x['name'].startswith(topic+'_'+name)]
        assert q and 'Committed query '+name in spark
        assert sum(x['numInputRows'] for x in q)==len(records)
        assert q[-1]['sources'][0]['endOffset']=={topic:{'0':kafka['bounds'][1]}}
    table=[[x.strip() for x in s.split('|')[1:-1]] for s in spark.splitlines() if s.startswith('|')]
    parsed=[row for row in table if len(row)==6 and row[0]=='0']
    windows=sorted(row for row in table if len(row)==5 and row[0][:4].isdigit())
    assert len(parsed)==len(records)
    groups=defaultdict(list)
    for row,entry in zip(sorted(parsed,key=lambda r:int(r[1])),records):
        p=entry['payload']
        dt=datetime.fromisoformat(p['time_tag'].rstrip('Z'))
        assert int(row[1])==entry['offset'] and row[2]=='kp-v2' and str(dt)==row[3]
        assert (int(row[4]),float(row[5]))==(p['kp_index'],p['estimated_kp'])
        start=dt.replace(minute=dt.minute//5*5)
        groups[str(start),str(start+timedelta(minutes=5)),p['kp_index']].append(p['estimated_kp'])
    assert [(s,e,int(k),int(n),float(avg)) for s,e,k,n,avg in windows]==sorted(
        (s,e,k,len(v),round(sum(v)/len(v),3)) for (s,e,k),v in groups.items())
    print('Verified',topic,counts,windows,flush=True)
    return dict(topic=topic,day=obs[0]['time_tag'][:10],obs=obs,replay=len(replay),
        counts=counts,records=records,parsed=len(parsed),windows=windows,
        query=q[0]['id'],batch=q[0]['batchId'],offsets=[r['offset'] for r in records])

def encoder():
    if shutil.which('ffmpeg'):
        return shutil.which('ffmpeg')
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()

# Let the existing animation loop draw once per output frame. Chromium may
# render slower than 30 fps on software WebGL. No interpolated scene frames.
INIT = """
window.nativeRAF=requestAnimationFrame.bind(window);
let queue=new Map(), sequence=0, clock=0;
window.requestAnimationFrame=cb=>{queue.set(++sequence,cb);return sequence};
window.cancelAnimationFrame=id=>queue.delete(id);
window.advance=ms=>{
  clock+=ms;
  const callbacks=queue;
  queue=new Map();
  for(const cb of callbacks.values())cb(clock);
};
"""
def render(data,out,preview):
    errors=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(args=['--enable-unsafe-swiftshader','--disable-background-timer-throttling'])
        p=browser.new_page(viewport=dict(width=1920,height=1080),device_scale_factor=1)
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('console',lambda m:errors.append(m.text[:400]) if m.type=='error' else None)
        p.add_init_script(INIT)
        p.goto(os.getenv('WATCH_URL','http://127.0.0.1:8765'),wait_until='networkidle')
        ev=p.evaluate
        ev('document.fonts.ready')
        assert ev("document.querySelectorAll('.track button').length")==5
        ev((HERE/'film.js').read_text(encoding='utf8'),data)
        ev("() => {for(let i=0;i<12;i++) advance(100)}")
        p.wait_for_timeout(250)
        assert not errors,errors
        frames=[35,91,164,253,332,380,449] if preview else range(450)
        if not preview:
            proc=subprocess.Popen([encoder(),'-hide_banner','-loglevel','error','-n','-f','image2pipe',
                '-framerate','30','-vcodec','mjpeg','-i','pipe:0','-an','-c:v','libx264',
                '-preset','veryfast','-threads','4','-crf','15','-pix_fmt','yuv420p','-r','30',
                '-frames:v','450','-movflags','+faststart',str(out/MOVIE)],stdin=subprocess.PIPE)
        finale=False
        last=0
        for frame in frames:
            if frame>=360 and not finale:
                ev("""() => {
                  const slider=document.querySelector('[aria-label="Kp slider"]');
                  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(slider,'9');
                  slider.dispatchEvent(new Event('input',{bubbles:true}));
                  document.querySelector('[title="Zoom out"]').click();
                  document.body.classList.add('end');
                }""")
                p.wait_for_timeout(250)
                ev("""() => {
                  const click=t=>Array.from(document.querySelectorAll('.solar button')).find(b=>b.innerText===t||b.textContent===t).click();
                  for(let i=0;i<14;i++)advance(100);
                  click('Trigger CME')
                }""")
                p.wait_for_timeout(120)
                ev("""()=>{for(let i=0;i<22;i++)advance(100);
                document.querySelector('.solar button').click()}""")
                p.wait_for_timeout(150)
                assert ev("document.querySelector('[aria-label=\"Kp slider\"]').value")=='9'
                finale=True
                last=359
            ev("""([frame,last])=>{
              if(frame<60||frame>=360)for(let i=last;i<frame;i++)advance(1000/30);
              present(frame)
            }""",[frame,last])
            last=frame
            if preview:
                p.screenshot(path=out/f'f{frame}.jpg',quality=94)
            else:
                proc.stdin.write(p.screenshot(type='jpeg',quality=97))
                if frame==449:
                    p.screenshot(path=out/'final.png')
            if frame%30==0 or preview:
                print('Rendered frame',frame,flush=True)
            assert not errors,errors
        if not preview:
            proc.stdin.close()
            assert proc.wait()==0
        browser.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--run',type=Path,help='Directory printed by offline.py')
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--preview',action='store_true')
    args=parser.parse_args()
    if not __debug__:
        raise RuntimeError('Do not disable evidence checks')
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    raw=((args.run/'execution.jsonl').read_text(encoding='utf8')+MARK+
         (args.run/'spark.log').read_text(encoding='utf8')) if args.run else (HERE/'offline-execution.txt').read_text(encoding='utf8')
    data=evidence(raw)
    if not args.preview:
        if (out/MOVIE).exists() or (out/'final.png').exists():
            raise FileExistsError('Use a fresh output folder')
        log=out/'offline-execution.txt'
        if not log.exists():
            log.write_text(raw,encoding='utf8')
        assert raw==log.read_text(encoding='utf8')
    render(data,out,args.preview)

