"""Isolated adapter for scripts/offline_demo.py. Run with watch/.venv Python."""
import argparse
from datetime import date, datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time
import requests

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'watch/tests'))
import isolated_pipeline as iso
from confluent_kafka.admin import AdminClient, NewTopic
from confluent_kafka import TopicPartition

def docker(*args):
    return subprocess.check_output(['docker', *args], text=True).strip()

def wait(read, seconds=90):
    until = time.monotonic()+seconds
    while True:
        value = read()
        if value:
            return value
        if time.monotonic()>until:
            raise TimeoutError('No result from '+str(read))
        time.sleep(1)

def stamp():
    return datetime.now(timezone.utc).isoformat()

def run(day, container):
    if day.year!=2024 or not __debug__:
        raise ValueError('Use a 2024 sample and do not use python -O')
    topic=iso.PREFIX+datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
    out=ROOT/'runtime'/'demo-evidence'/topic
    out.mkdir(parents=True,exist_ok=False)
    print('Evidence',out,flush=True)
    def trace(action, **fields):
        record=dict(utc=stamp(),action=action,**fields)
        print(json.dumps(record),flush=True)
        with (out/'execution.jsonl').open('a',encoding='utf8') as fp:
            print(json.dumps(record),file=fp)
    sample='data/fallback/sample_kp_data.json'
    rows=json.loads((ROOT/sample).read_text(encoding='utf-8-sig'))
    rows=[dict(r,time_tag=day.isoformat()+r['time_tag'][10:]) for r in rows]
    control=rows+[dict(time_tag=day.isoformat()+'T00:06:00',kp_index=10,estimated_kp=5.0)]
    expected=[dict(r,time_tag=r['time_tag']+'Z') for r in rows if r['kp_index']>=4]
    assert len(rows)==6 and len(expected)==4
    before=iso.snapshot()
    trace('offline input',dataset=sample,topic=topic,rows=rows,control=control,production=before)
    flow=json.loads((ROOT/'nifi/flow/kp2.json').read_text(encoding='utf-8-sig'))
    group=flow['flowContents']
    group['name']=topic
    for p in group['processors']:
        if p['name'].startswith('10 -'):
            assert p['properties']['topic']=='space-kp'
            p['properties']['topic']=topic
            p['name']='10 - Publish one JSON to '+topic
        if p['name'].startswith('01 -') or p['name']=='GenerateFlowFile':
            p['scheduledState']='DISABLED'
        if p['name'].startswith('02 -'):
            p['schedulingPeriod']='1 sec'
            folder=p['properties']['Input Directory']
    assert folder=='/opt/nifi/nifi-current/state/space-weather-phase3/fallback'
    assert 'space-kp' not in str([p['properties'] for p in group['processors']])
    if not container:
        container=docker('run','-d','--rm','--pull','never','--name','kp-film-'+topic,
            '--network','space-weather-net','-p','127.0.0.1:18087:8080',
            '-e','NIFI_WEB_HTTP_PORT=8080','-e','NIFI_JVM_HEAP_INIT=512m',
            '-e','NIFI_JVM_HEAP_MAX=768m','apache/nifi:1.28.1')
    info=json.loads(docker('inspect',container))[0]
    assert info['Name'].startswith('/kp-film-') and info['Config']['Image']=='apache/nifi:1.28.1'
    assert info['NetworkSettings']['Ports']['8080/tcp']==[dict(HostIp='127.0.0.1',HostPort='18087')]
    assert not any(m['Type']=='bind' for m in info['Mounts'])
    cid=info['Id']
    session=requests.Session()
    session.trust_env=False
    session.headers['Host']='localhost:8080'
    def api(path,method='GET',**kw):
        r=session.request(method,'http://127.0.0.1:18087/nifi-api/'+path,timeout=30,**kw)
        if not r.ok:
            raise RuntimeError((path,r.status_code,r.text[:420]))
        return r.json() if r.content else {}
    def ready():
        try:
            return api('flow/process-groups/root')['processGroupFlow']
        except (requests.RequestException,RuntimeError):
            return None
    root=wait(ready,480)
    assert not root['flow']['processors'] and not root['flow']['processGroups']
    docker('exec',cid,'mkdir','-p',folder)
    entity=api('process-groups/'+root['id']+'/process-groups/upload','POST',
        data=dict(groupName=topic,positionX='0',positionY='0',clientId=topic,disconnectedNodeAcknowledged='false'),
        files={'file':('offline.json',json.dumps(flow),'application/json')})
    gid=entity['id']
    def view():
        return api('flow/process-groups/'+gid)['processGroupFlow']['flow']
    def components():
        return {p['component']['name']:p for p in view()['processors']}
    procs=components()
    assert len(procs)==18
    def proc(n):
        return next(p for k,p in procs.items() if k.startswith(n+' -'))
    assert proc('10')['component']['config']['properties']['topic']==topic
    assert proc('01')['component']['state']!='RUNNING'
    assert proc('08')['component']['config']['properties']['active']=='${kp_index:toNumber():ge(4)}'
    trace('isolated NiFi flow imported',group=gid,processors=len(procs),publisher=topic)
    def change(kind, pid, state):
        path=kind+'/'+pid
        rev=api(path)['revision']
        api(path+'/run-status','PUT',json=dict(revision=rev,state=state,disconnectedNodeAcknowledged=False))
        wait(lambda:api(path)['component']['state']==state)
    services=api('flow/process-groups/'+gid+'/controller-services')['controllerServices']
    for s in sorted(services,key=lambda s:s['component']['name'],reverse=True):
        change('controller-services',s['id'],'ENABLED')
    admin=AdminClient(iso.BROKER)
    admin.create_topics([NewTopic(topic,num_partitions=1,replication_factor=1)],request_timeout=20)[topic].result()
    trace('created empty Kafka test topic',topic=topic)
    for name,p in procs.items():
        if name.startswith('Count -'):
            change('processors',p['id'],'RUNNING')
    for n in range(10,2,-1):
        change('processors',proc(f'{n:02}')['id'],'RUNNING')
    def stage(name,data):
        path=out/name/'noaa_planetary_k_index_1m_latest.json'
        path.parent.mkdir()
        iso.dump(path,data)
        docker('cp',str(path),cid+':'+folder+'/')
        docker('exec','-u','0',cid,'chown','nifi:nifi',folder+'/'+path.name)
        change('processors',proc('02')['id'],'RUNNING')
        trace('GetFile '+name,count=len(data))
    def counts():
        return {k:p['status']['aggregateSnapshot']['flowFilesIn'] for k,p in components().items()}
    def done(target):
        c=counts()
        return c if sum(v for k,v in c.items() if k.startswith('Count -'))==target else None
    for name,data,target in [('sample',rows,6),('replay',control,13)]:
        stage(name,data)
        counters=wait(lambda:done(target))
        change('processors',proc('02')['id'],'STOPPED')
        trace('NiFi '+name,received=counters)
    def count(prefix):
        return next(v for k,v in counters.items() if k.startswith(prefix))
    totals=dict(received=count('05 -'),valid=count('06 -'),invalid=count('Count - Invalid'),
                duplicates=count('Count - Duplicate'),unique=count('08 -'),
                quiet=count('Count - Quiet'),published=count('Count - Kafka'))
    assert list(totals.values())==[13,12,1,6,6,2,4],totals
    trace('verified routing',**totals)
    consumer=iso.reader()
    records=[]
    try:
        part=TopicPartition(topic,0,0)
        consumer.assign([part])
        deadline=time.monotonic()+16
        while time.monotonic()<deadline:
            msg=consumer.poll(.4)
            if msg is None:
                if len(records)==len(expected): break
                continue
            assert not msg.error() and msg.topic()==topic and msg.key()==iso.KEY
            records.append(dict(offset=msg.offset(),payload=json.loads(msg.value())))
        bounds=consumer.get_watermark_offsets(part,timeout=10)
        assert sorted([r['payload'] for r in records],key=lambda r:r['time_tag'])==expected
    finally:
        consumer.close()
    trace('Kafka read_committed',bounds=bounds,records=records)
    docker('stop',cid)
    trace('isolated NiFi stopped, starting Spark',topic=topic)
    iso.run(topic,out)
    trace('Spark finished',production=iso.snapshot())
    print('Verified input and processing log:',out,flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--sample-date',type=date.fromisoformat,default=date(2024,5,20))
    parser.add_argument('--empty-demo-container')
    args=parser.parse_args()
    run(args.sample_date,args.empty_demo_container)
