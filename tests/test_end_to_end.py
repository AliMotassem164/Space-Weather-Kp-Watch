"""Independent checks on the saved offline demonstration. No network calls."""
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT/'results/logs/phase6-276'


def read(name):
    return json.loads((RUN/(name+'.json')).read_text())


def test_offline():
    plan, end = read('plan'), read('end')
    assert end['productionHash'] == plan['productionHash']
    assert plan['start'] == 276 and end['end'] == 281
    for name in ('blocked','first','replay','offline-end'):
        p=read(name)['processors']
        live=p['01 - NOAA live every minute']
        assert live['state']=='DISABLED'
        assert live['properties']['Remote URL'].startswith('http://127.0.0.1:')
        assert p['08 - Active Kp >= 4']['properties']['active']=='${kp_index:toNumber():ge(4)}'
    assert read('network')['services.swpc.noaa.gov'].split()[0]=='127.0.0.1'
    assert read('network')['kafka'].split()[0]!='127.0.0.1'
    assert all(not q['flowFilesQueued'] for q in read('offline-end')['queues'])
    restored=read('restored')['processors']
    assert restored['01 - NOAA live every minute']['state']=='RUNNING'
    assert restored['02 - NOAA fallback (manual)']['state']=='STOPPED'
    assert all(p['properties']==restored[k]['properties'] for k,p in read('initial')['processors'].items())
    print('PASS | NOAA blocked, Kafka reachable, settings restored, production checkpoint hash unchanged')

    sample=json.loads((ROOT/'data/fallback/sample_kp_data.json').read_text())
    active=[dict(r,time_tag=r['time_tag']+'Z') for r in sample if r['kp_index']>=4]
    assert len(sample)==6 and len(active)==4
    routes=read('routes')
    assert Counter(r['processor'] for r in routes)=={
        'Count - Kafka published':4,'Count - Quiet Kp < 4':2,
        'Count - Duplicate observations':6,'Count - Invalid field values':1}
    assert {r['time_tag'] for r in routes if 'Duplicate' in r['processor']}=={r['time_tag']+'Z' for r in sample}
    events=read('provenance')
    assert len([e for e in events if e['eventType']=='RECEIVE' and e['transitUri'].startswith('file:')])==2
    assert {e['flowFileUuid'] for e in events if e['eventType']=='SEND'}=={
        r['uuid'] for r in routes if 'published' in r['processor']}
    print('PASS | 6 sample rows, 4 published, 2 quiet, 6 replay duplicates, 1 rejected control')

    lines=(RUN/'consumer.txt').read_text().splitlines()
    records=[line.split('\t',2) for line in lines]
    assert sorted([json.loads(v) for _,_,v in records],key=lambda r:r['time_tag'])==active
    spark=(RUN/'spark.log').read_text()
    tables=[[v.strip() for v in line.split('|')[1:-1]] for line in spark.splitlines() if line.startswith('|')]
    for offset,key,value in records:
        r=json.loads(value)
        assert ['0',offset.split(':')[1],key,r['time_tag'][:-1].replace('T',' '),
                str(r['kp_index']),str(r['estimated_kp'])] in tables
    groups=defaultdict(list)
    for r in active:
        dt=datetime.fromisoformat(r['time_tag'][:-1])
        start=dt.replace(minute=dt.minute//5*5)
        groups[str(start),str(start+timedelta(minutes=5)),r['kp_index']].append(r['estimated_kp'])
    expected=sorted((s,e,k,len(v),round(sum(v)/len(v),3)) for (s,e,k),v in groups.items())
    actual=[]
    for row in tables:
        if len(row)==5 and row[0].startswith('2024'):
            s,e,k,n,avg=row
            actual.append((s,e,int(k),int(n),float(avg)))
    assert sorted(actual)==expected
    progress=[json.loads(l[9:]) for l in spark.splitlines() if l.startswith('PROGRESS ')]
    assert sum(q['numInputRows'] for q in progress if q['name']=='input')==4
    assert sum(q['numInputRows'] for q in progress if q['name'].startswith('windows'))==4
    for q in progress:
        assert q['sources'][0]['endOffset']=={'space-kp':{'0':281}}
        assert (ROOT/'runtime/offline/276/space-kp/checkpoints'/q['name']/'commits'/str(q['batchId'])).exists()
    print('PASS | all 4 Kafka records parsed by Spark, 3 correct windows by level, commits through offset 281')
    for row in expected: print(*row)


if __name__=='__main__':
    test_offline()
