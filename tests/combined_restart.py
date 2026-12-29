"""Evidence collection for the dedicated NiFi and Spark restart on this workstation."""
from evidence import *
import gzip,hashlib,datetime
from test_restart import checkpoint
from offline_demo import checkpoint_hash

out=Path('results/logs/combined-restart')
out.mkdir(parents=True,exist_ok=True)
spark='kp2-spark-20261222-175404'
day='2024-05-17'
def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def docker(*args):
    return subprocess.check_output(['docker',*args],text=True,timeout=70).strip()

def inspect(label):
    data={}
    for c in json.loads(docker('inspect','nifi','kafka',spark)):
        name=c['Name'][1:]
        data[name]=dict(id=c['Id'],image=c['Config']['Image'],status=c['State']['Status'],
            started=c['State']['StartedAt'],finished=c['State']['FinishedAt'],exit=c['State']['ExitCode'],
            autoRemove=c['HostConfig']['AutoRemove'],networks=list(c['NetworkSettings']['Networks']),
            bindings=c['HostConfig']['PortBindings'],cmd=c['Config']['Cmd'],
            environment=[v for v in c['Config']['Env'] if v.startswith(('KP_','KAFKA_LISTENERS=','KAFKA_ADVERTISED_LISTENERS=','KAFKA_LOG_DIRS='))],
            mounts={m['Destination']:dict(source=m.get('Name',m['Source']),rw=m['RW']) for m in c['Mounts']})
    save(out/(label+'-docker.json'),dict(utc=utc(),containers=data))
    return data

def saved(label):
    flow.open_group()
    snap=snapshot(out,label)
    services=api('flow/process-groups/'+flow.group+'/controller-services')['controllerServices']
    sr=[dict(name=x['component']['name'],id=x['id'],state=x['component']['state'],validation=x['component']['validationStatus'],properties=x['component']['properties']) for x in services]
    sr.sort(key=lambda x:x['id'])
    save(out/(label+'-services.json'),sr)
    exp=api('process-groups/'+flow.group+'/download')['flowContents']
    original=json.loads(Path('nifi/flow/kp2.json').read_text())['flowContents']
    disk=gzip.decompress(subprocess.check_output(['docker','exec','nifi','cat','conf/flow.json.gz']))
    group,=[g for g in json.loads(disk)['rootGroup']['processGroups'] if g['instanceIdentifier']==flow.group]
    # NiFi can enumerate the same controller API interfaces in a different order.
    for definition in (original,exp):
        for service in definition['controllerServices']:
            if 'controllerServiceApis' in service:
                service['controllerServiceApis'].sort(key=lambda x:x['type'])
    matched={}
    for k in ('processors','connections','controllerServices'):
        matched[k]=sorted(exp[k],key=lambda x:x['identifier'])==sorted(original[k],key=lambda x:x['identifier'])
        assert matched[k] and {x['identifier'] for x in group[k]}=={x['identifier'] for x in exp[k]}
    assert {x['instanceIdentifier'] for x in group['processors'] if x['scheduledState']=='RUNNING'}=={x['id'] for x in snap['processors'].values() if x['state']=='RUNNING'}
    assert len(sr)==2 and all(x['state']=='ENABLED' and x['validation']=='VALID' for x in sr)
    assert all(x['validation']=='VALID' for x in snap['processors'].values())
    assert component('08')['config']['properties']['active']=='${kp_index:toNumber():ge(4)}'
    assert component('01')['state']=='RUNNING' and component('02')['state']=='STOPPED'
    props=docker('exec','nifi','grep','-E','^nifi.(flow.configuration.file|flow.configuration.json.file|flowcontroller.autoResumeState|flowfile.repository.directory|content.repository.directory.default)=','conf/nifi.properties')
    assert 'nifi.flowcontroller.autoResumeState=true' in props
    cache=docker('exec','nifi','du','-sb','state/space-weather-phase3/cache')
    assert int(cache.split()[0])>4096
    result=dict(group=flow.group,matchedExport=matched,flowFileSHA256=hashlib.sha256(disk).hexdigest(),
                autoResumeAndPaths=props.splitlines(),cache=cache,checkpoint=checkpoint(),stateHash=checkpoint_hash())
    save(out/(label+'-persistence.json'),result)
    print(result,flush=True)
    return snap

def safety(label):
    c=inspect(label)
    assert c['nifi']['status']==c['kafka']['status']=='running'
    assert all(not v['autoRemove'] and 'space-weather-net' in v['networks'] for v in c.values())
    for path in ('conf','state','content_repository','database_repository','flowfile_repository','provenance_repository','logs'):
        assert c['nifi']['mounts']['/opt/nifi/nifi-current/'+path]['rw']
    assert c['kafka']['mounts']['/tmp/kraft-combined-logs']['rw']
    assert c[spark]['status']=='exited' and c[spark]['exit']==0
    assert Path(c[spark]['mounts']['/state']['source']).resolve()==Path('runtime/spark').resolve()
    snap=saved(label)
    assert len(snap['processors'])==18 and len(snap['queues'])==21
    assert api('flow/process-groups/root/status')['processGroupStatus']['aggregateSnapshot']['flowFilesQueued']==0
    assert not any(x['component']['state']=='RUNNING' for x in flow.flow()['processors'])
    return snap

def broker(label):
    data=dict(utc=utc(),topic=delivery.kafka('topics','--describe'),end=delivery.offset(),
              start=delivery.kafka('get-offsets','--time','earliest'))
    assert 'Isr: 1' in data['topic']
    save(out/(label+'-broker.json'),data)
    print(data,flush=True)
    return data

def stage(label,snap,expected):
    assert component('02')['state']=='STOPPED'
    previous=len(route_logs(snap,day))
    try:
        fallback.stage(out/'fixture.json')
        flow.state('02','RUNNING')
        def result():
            r=route_logs(snap,day)
            return r[-1] if len(r)>previous else None
        row=wait_for(result,40)
    finally:
        flow.state('02','STOPPED')
    print(row,flush=True)
    save(out/(label+'-route.json'),row)
    assert row['route']==expected and row['time_tag']==day+'T00:00:00Z'

def prepare():
    assert not (out/'fixture.json').exists()
    snap=safety('initial')
    info=broker('initial')
    assert info['end']==284 and all(q['end']==284 for q in checkpoint().values())
    assert not route_logs(snap,day)
    save(out/'fixture.json',[dict(time_tag=day+'T00:00:00',kp_index=4,estimated_kp=4.33)])
    stage('first',snap,'Count - Kafka published')
    time.sleep(3)
    e=detail(events('01','RECEIVE')[0])
    save(out/'prior-http.json',e)
    send=next(detail(e) for e in events('10','SEND') if e['flowFileUuid']==json.loads((out/'first-route.json').read_text())['uuid'])
    save(out/'prior-send.json',send)
    capture(out,'before','01')
    assert broker('before')['end']>284
    safety('before')
    print('Preflight complete')

if __name__=='__main__' and sys.argv[1:]==['prepare']:
    prepare()

def read(label):
    return json.loads((out/(label+'.json')).read_text())

def history(label):
    raw=delivery.kafka('console-consumer','--partition','0','--offset','0','--isolation-level','read_committed',
        '--timeout-ms','5000','--property','print.offset=true','--property','print.key=true')
    prefix=[line for line in raw.splitlines() if line.startswith('Offset:') and int(line.split('\t')[0][7:])<286]
    assert prefix and prefix[-1].startswith('Offset:284\t') and day in prefix[-1]
    proof=dict(committedRows=len(prefix),first=prefix[0].split('\t')[0],last=prefix[-1],
               sha256=hashlib.sha256(('\n'.join(prefix)).encode()).hexdigest())
    save(out/(label+'-history.json'),proof)
    print(proof,flush=True)
    return proof

def cycle():
    assert not (out/'stopped-docker.json').exists()
    history('before')
    flow.open_group()
    assert api('flow/process-groups/root/status')['processGroupStatus']['aggregateSnapshot']['flowFilesQueued']==0
    current=flow.flow(flow.group)
    assert all(p['status']['aggregateSnapshot']['activeThreadCount']==0 for p in current['processors'])
    before=read('before-docker')['containers']
    assert inspect('ready')['nifi']['id']==before['nifi']['id']
    print('Graceful stop',utc(),flush=True)
    subprocess.run(['docker','stop','--timeout','-1','nifi'],check=True)
    try:
        stopped=inspect('stopped')
        assert stopped['nifi']['status']=='exited' and stopped['nifi']['exit']==0
        assert stopped['kafka']['started']==before['kafka']['started']
        assert 'Isr: 1' in delivery.kafka('topics','--describe')
        sample=delivery.kafka('console-consumer','--partition','0','--offset','284','--max-messages','1',
            '--isolation-level','read_committed','--timeout-ms','6000','--property','print.offset=true','--property','print.key=true')
        proof=dict(utc=utc(),nifi=stopped['nifi']['status'],nifiExit=stopped['nifi']['exit'],kafka=stopped['kafka']['status'],end=delivery.offset(),readCommitted=sample)
        save(out/'during.json',proof)
        print(proof,flush=True)
    finally:
        subprocess.run(['docker','start','nifi'],check=True)
        inspect('started')
    for _ in range(150):
        try:
            r=session.get(base+'flow/current-user',timeout=4)
            if r.status_code in (200,401,403):
                flow.open_group()
                if len(flow.flow(flow.group)['processors'])==18:
                    print('NiFi API ready',utc(),flush=True)
                    return
        except Exception:pass
        time.sleep(3)
    raise TimeoutError('NiFi API not ready')

if __name__=='__main__' and sys.argv[1:]==['cycle']:
    cycle()

def recover():
    flow.open_group()
    wait_for(lambda:component('01')['state']=='RUNNING' and all(x['component']['validationStatus']=='VALID' for x in flow.flow(flow.group)['processors']),80)
    def resumed():
        new=events('01','RECEIVE')
        if not new:return None
        stamp=datetime.datetime.strptime(new[0]['eventTime'][:19],'%m/%d/%Y %H:%M:%S').replace(tzinfo=datetime.timezone.utc)
        if stamp>datetime.datetime.fromisoformat(read('second-start-docker')['utc']):return detail(new[0])
    poll=wait_for(resumed,150)
    print(poll,flush=True)
    save(out/'resumed-http.json',poll)
    assert poll['attributes']['invokehttp.status.code']=='200' and poll['transitUri']==delivery.url
    wait_for(lambda:api('flow/process-groups/root/status')['processGroupStatus']['aggregateSnapshot']['flowFilesQueued']==0)
    snap=safety('recovered')
    for name,p in read('before')['processors'].items():
        assert all(p[k]==snap['processors'][name][k] for k in ('id','properties','validation','state'))
    assert read('before-services')==read('recovered-services')
    assert read('before-persistence')['stateHash']==checkpoint_hash()
    stage('replay',snap,'Count - Duplicate observations')
    assert history('recovered')==read('before-history')
    capture(out,'resumed','01')
    capture(out,'cache','07')
    capture(out,'broker-while-down',source='during.json')
    capture(out,'controllers',source='recovered-services.json')
    info=broker('recovered')
    print('Recovered. Kafka end',info['end'])

if __name__=='__main__' and sys.argv[1:]==['recover']:
    recover()

def verify():
    flow.open_group()
    now=inspect('final')
    base=read('before-docker')['containers']
    for name,x in now.items():
        assert x['id']==base[name]['id'] and x['mounts']==base[name]['mounts']
    assert base['kafka']['started']==now['kafka']['started'] and now['kafka']['status']=='running'
    assert now['nifi']['started']!=base['nifi']['started'] and now['nifi']['status']=='running'
    assert now[spark]['exit']==0 and now[spark]['status']=='exited' and now[spark]['started']!=base[spark]['started']
    assert read('during')['nifiExit']==0 and read('during')['kafka']=='running'
    assert read('before-history')==read('recovered-history')
    assert read('before-services')==read('recovered-services')
    assert read('replay-route')['route']=='Count - Duplicate observations'
    assert read('prior-http')['eventId']!=read('resumed-http')['eventId']
    assert read('resumed-http')['attributes']['invokehttp.status.code']=='200'
    final=snapshot(out,'final')
    for name,p in read('before')['processors'].items():
        assert all(p[k]==final['processors'][name][k] for k in ('id','properties','state','validation'))
    previous=read('before-persistence')['checkpoint']
    saved=checkpoint()
    log=(out/'spark.log').read_text(encoding='utf8',errors='replace')
    ps=[json.loads(l[9:]) for l in log.splitlines() if l.startswith('PROGRESS ')]
    save(out/'progress.json',ps)
    assert any(l.startswith('|0 ') and '|284 ' in l and day in l and '4.33' in l for l in log.splitlines())
    runs=[]
    for name,x in previous.items():
        q=next(q for q in ps if q['name']==name and q['numInputRows']>0)
        src=q['sources'][0]
        assert q['id']==x['id']==saved[name]['id']
        assert src['startOffset']['space-kp']['0']==x['end']==284
        assert src['endOffset']['space-kp']['0']==saved[name]['end']>=286
        assert saved[name]['batch']>x['batch']
        runs.append(dict(name=name,queryId=q['id'],runId=q['runId'],inputRows=q['numInputRows'],previous=x,current=saved[name],
                         late=sum(op['numRowsDroppedByWatermark'] for op in q['stateOperators']),watermark=q.get('eventTime',{}).get('watermark')))
    result=dict(time=utc(),sameContainers=True,kafkaStarted=now['kafka']['started'],nifiStarted=now['nifi']['started'],flowId=flow.group,
                threshold=component('08')['config']['properties']['active'],fixtureOffset=284,queries=runs)
    save(out/'verified.json',result)
    print(result,flush=True)
    capture(out,'spark-recovery',source='verified.json')
    lines=[l for l in log.splitlines() if l.startswith(('Started ','Parsed Kafka','|','+-','Committed query ','Batch:'))]
    (out/'console.txt').write_text('\n'.join(lines))
    capture(out,'spark-console',source='console.txt')
    capture(out,'http',source='resumed-http.json')

if __name__=='__main__' and sys.argv[1:]==['verify']:
    verify()
