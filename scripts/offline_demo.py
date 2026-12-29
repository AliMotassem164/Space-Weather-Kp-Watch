"""Run an isolated, offset-bounded GetFile demo against the deployed Kp group."""
import argparse, hashlib, json, os, subprocess, time
from datetime import date, datetime, timedelta
from collections import defaultdict
from pathlib import Path
import flow, delivery, fallback
from api import api, save

BLOCK = 'http://127.0.0.1:1/offline'
SAMPLE = Path('data/fallback/sample_kp_data.json')


def checkpoint_hash():
    digest = hashlib.sha256()
    for file in sorted(Path('runtime/spark/space-kp/checkpoints').rglob('*')):
        if file.is_file():
            digest.update(file.as_posix().encode())
            digest.update(file.read_bytes())
    return digest.hexdigest()


def component(n):
    return api('processors/'+flow.ids[n])['component']


def snapshot(out, name):
    f = flow.flow(flow.group)
    result = {'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()), 'processors': {},
              'queues': [x['status']['aggregateSnapshot'] for x in f['connections']]}
    for p in f['processors']:
        c = p['component']
        stats = p['status']['aggregateSnapshot']
        result['processors'][c['name']] = dict(id=p['id'], state=c['state'],
            validation=c['validationStatus'], properties=c['config']['properties'],
            received=stats['flowFilesIn'], sent=stats['flowFilesOut'])
    save(out / (name+'.json'),result)
    return result


def offline():
    live = component('01')
    assert live['state']=='DISABLED' and live['config']['properties']['Remote URL']==BLOCK
    assert component('08')['config']['properties']['active']=='${kp_index:toNumber():ge(4)}'


def restore():
    flow.state('02','STOPPED')
    flow.state('01','STOPPED')
    assert component('01')['config']['properties']['Remote URL'] in (delivery.url,BLOCK)
    flow.update(flow.ids['01'],config={'properties':{'Remote URL':delivery.url}})
    flow.state('01','RUNNING')


def capture(out):
    from playwright.sync_api import sync_playwright
    from api import session
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page(ignore_https_errors=True,viewport=dict(width=2220,height=1040))
        host='https://localhost:8443'
        page.context.add_cookies([dict(name='__Secure-Authorization-Bearer',value=session.headers['Authorization'][7:],url=host,httpOnly=True,secure=True)])
        for n in ['02','08','10']:
            page.goto(host+'/nifi/?processGroupId='+flow.group+'&componentIds='+flow.ids[n])
            page.wait_for_selector('g.processor')
            page.add_style_tag(content='#current-user-container {visibility:hidden!important}')
            page.wait_for_timeout(2100)
            page.screenshot(path=str(out/('nifi-'+n+'.png')))
        browser.close()


def verify_windows(log, expected, end):
    groups=defaultdict(list)
    for r in expected:
        dt=datetime.fromisoformat(r['time_tag'][:-1])
        start=dt.replace(minute=dt.minute//5*5)
        groups[str(start),str(start+timedelta(minutes=5)),r['kp_index']].append(r['estimated_kp'])
    wanted=sorted((s,e,k,len(v),round(sum(v)/len(v),3)) for (s,e,k),v in groups.items())
    actual=[]
    progress=[]
    for line in log.read_text(encoding='utf8').splitlines():
        if line.startswith('PROGRESS '):
            progress.append(json.loads(line[9:]))
        if line.startswith('|'):
            row=[v.strip() for v in line.split('|')[1:-1]]
            if len(row)==5 and row[0][:4].isdigit():
                s,e,k,n,avg=row
                actual.append((s,e,int(k),int(n),float(avg)))
    assert sorted(actual)==wanted,(actual,wanted)
    for prefix in ('input','windows_'):
        queries=[q for q in progress if q['name'].startswith(prefix)]
        assert sum(q['numInputRows'] for q in queries)==len(expected)
        assert queries[-1]['sources'][0]['endOffset']=={'space-kp':{'0':end}}
    print('Verified Spark windows:',wanted)


def run(sample_date=None):
    flow.open_group()
    assert component('01')['config']['properties']['Remote URL']==delivery.url
    assert component('01')['state']=='RUNNING' and component('02')['state']=='STOPPED'
    assert not subprocess.check_output(['docker','ps','-q','--filter','label=com.docker.compose.project=kpwatch-v2']).strip()
    data=json.loads(SAMPLE.read_text(encoding='utf-8-sig'))
    if sample_date:
        if sample_date.year!=2024:
            raise ValueError('Use an unused historical date in 2024')
        data=[dict(r,time_tag=sample_date.isoformat()+r['time_tag'][10:]) for r in data]
    expected=[dict(r,time_tag=r['time_tag']+'Z') for r in data if r['kp_index']>=4]
    assert len(data)==6 and len(expected)==4
    before=checkpoint_hash()
    start=delivery.offset()
    out=Path('results/logs') / f'phase6-{start}'
    if out.exists():
        out=out.with_name(out.name+'-'+str(time.time_ns()))
    out.mkdir(exist_ok=False)
    source=SAMPLE
    if sample_date:
        source=out/'dated-sample.json'
        save(source,data)
    print('Evidence',out,'start',start,flush=True)
    initial=snapshot(out,'initial')
    assert not any(q['flowFilesQueued'] for q in initial['queues'])
    save(out/'plan.json',dict(start=start,productionHash=before,expected=expected))
    try:
        flow.mode(None)
        flow.update(flow.ids['01'],config={'properties':{'Remote URL':BLOCK}})
        flow.state('01','DISABLED')
        offline()
        snapshot(out,'blocked')
        fallback.stage(source)
        flow.state('02','RUNNING')
        print('NOAA blocked. GetFile started.',flush=True)
        for _ in range(12):
            time.sleep(2)
            if delivery.offset()>start: break
        else: raise RuntimeError('No messages. Check the 24-hour deduplication cache.')
        offline()
        end=delivery.offset()
        raw=delivery.kafka('console-consumer','--partition','0','--offset',str(start),
            '--isolation-level','read_committed','--timeout-ms','10000','--max-messages',str(len(expected)),
            '--property','print.offset=true','--property','print.key=true')
        (out/'consumer.txt').write_text(raw+'\n')
        print(raw,flush=True)
        messages=[json.loads(line.split('\t',2)[2]) for line in raw.splitlines()]
        assert sorted(messages,key=lambda r:r['time_tag'])==expected
        snapshot(out,'first')
        # Repeat the six timestamps and add one out-of-range level to test rejects.
        control=out/'control.json'
        save(control,data+[dict(time_tag=data[0]['time_tag'][:10]+'T00:06:00',kp_index=10,estimated_kp=5.0)])
        fallback.stage(control)
        for _ in range(30):
            time.sleep(1)
            if api('processors/'+flow.ids['02'])['status']['aggregateSnapshot']['flowFilesOut']>=2: break
        else: raise RuntimeError('Second GetFile read timed out')
        time.sleep(4)
        offline()
        snapshot(out,'replay')
        assert delivery.offset()==end
        print('Control replay complete. Kafka end',end,flush=True)
        capture(out)
        offline()
        env=dict(os.environ,KP_TOPIC='space-kp',KP_OFFSET=str(start),KP_ONCE='1',
                 KP_WINDOW='5 minutes',KP_SLIDE='5 minutes',KP_WATERMARK='10 minutes')
        name='kp2-offline-'+str(start)
        cmd=['docker','compose','-f','docker-compose.yml','-f','docker-compose.offline.yml',
             'run','--no-deps','-T','--name',name,'spark']
        print('Starting',name,flush=True)
        with (out/'spark.log').open('wb') as log:
            subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
        offline()
        verify_windows(out/'spark.log',expected,end)
        final=snapshot(out,'offline-end')
        assert not any(q['flowFilesQueued'] for q in final['queues'])
        save(out/'end.json',dict(start=start,end=delivery.offset(),productionHash=checkpoint_hash()))
        assert checkpoint_hash()==before and delivery.offset()==end
    finally:
        restore()
        snapshot(out,'restored')
        print('Live NOAA restored. GetFile stopped.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    actions=parser.add_mutually_exclusive_group()
    actions.add_argument('--restore',action='store_true')
    actions.add_argument('--sample-date',type=date.fromisoformat,help='Optional unused 2024 date for a new fixture copy')
    args=parser.parse_args()
    if args.restore:
        flow.open_group()
        restore()
    else:
        run(args.sample_date)
