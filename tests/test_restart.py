"""Run Spark twice and retain checkpoint manifests. Never remove checkpoint files."""
from evidence import *
root=Path('runtime/spark/space-kp/checkpoints')

def checkpoint():
    result={}
    for d in root.iterdir():
        if not d.is_dir():continue
        last=max(int(f.name) for f in (d/'commits').iterdir() if f.name.isdecimal())
        end=json.loads((d/'offsets'/str(last)).read_text().splitlines()[-1])
        result[d.name]=dict(id=json.loads((d/'metadata').read_text())['id'],batch=last,end=end['space-kp']['0'])
    return result

def launch(out,label):
    with (out/(label+'.log')).open('wb') as log:
        subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File','scripts/run_spark.ps1','-Once'],stdout=log,stderr=subprocess.STDOUT,check=True)
    return (out/(label+'.log')).read_text(encoding='utf8',errors='replace')

def test_restart():
    out=begin(5)
    if (out/'second.json').exists():
        read=lambda f:json.loads((out/f).read_text())
        return check(out,read('before.json'),read('after.json'),read('second.json'),
                     (out/'resume.log').read_text(),(out/'second.log').read_text(),284)
    assert not (out/'before.json').exists()
    old=checkpoint()
    save(out/'before.json',old)
    target=delivery.offset()
    print(old,target,flush=True)
    first=launch(out,'resume')
    mid=checkpoint()
    save(out/'after.json',mid)
    print(mid,flush=True)
    second=launch(out,'second')
    final=checkpoint()
    save(out/'second.json',final)
    check(out,old,mid,final,first,second,target)

def check(out,old,mid,final,first,second,target):
    ps=[json.loads(l[9:]) for l in first.splitlines() if l.startswith('PROGRESS ')]
    save(out/'progress.json',ps)
    summary=[]
    assert len(old)==2 and mid==final
    for name,v in old.items():
        assert mid[name]['id']==v['id'] and mid[name]['end']==target
        runs=[re.search('Started '+name+r' \| id='+v['id']+r' run=([a-f0-9-]+)',s)[1] for s in (first,second)]
        assert runs[0]!=runs[1]
        q=next(x for x in ps if x['name']==name and x['numInputRows'])
        src=q['sources'][0]
        assert src['startOffset']['space-kp']['0']==v['end']
        assert src['endOffset']['space-kp']['0']==target and q['numInputRows']==6
        summary.append(dict(query=name,id=v['id'],runs=runs,fromOffset=v['end'],throughExclusive=target,
                            rows=q['numInputRows'],batchId=q['batchId'],watermark=q.get('eventTime',{}).get('watermark'),
                            droppedWindowGroups=sum(x['numRowsDroppedByWatermark'] for x in q['stateOperators'])))
    assert 'Parsed Kafka readings' not in second and second.count('Committed query ')==2
    # Spark's state-store metric is measured after local partial aggregation.
    from datetime import datetime
    table=[line.split('|') for line in first.splitlines() if line.startswith('|0 ')]
    assert [int(row[2]) for row in table]==[276,277,278,279,281,282]
    groups=set()
    for row in table:
        dt=datetime.fromisoformat(row[4].strip())
        groups.add((dt.replace(minute=dt.minute//5*5),int(row[5])))
    window=next(q for q in ps if q['name'].startswith('windows_') and q['numInputRows'])
    mark=datetime.fromisoformat(window['eventTime']['watermark']).replace(tzinfo=None)
    from datetime import timedelta
    assert all(t+timedelta(minutes=5)<=mark for t,k in groups)
    assert len(groups)==5 and window['sink']['numOutputRows']==0
    assert window['stateOperators'][0]['numRowsUpdated']==0
    assert sorted(x['droppedWindowGroups'] for x in summary)==[0,len(groups)]
    idle=[json.loads(l[9:]) for l in second.splitlines() if l.startswith('PROGRESS ')]
    assert len(idle)==2
    for q in idle:
        src=q['sources'][0]
        assert src['startOffset']==src['endOffset']=={'space-kp':{'0':target}}
        assert q['numInputRows']==0
    save(out/'recovery.json',summary)
    print(summary)
    capture(out,'recovery',source='recovery.json')
    excerpt=[l for l in first.splitlines() if l.startswith(('Started ','Parsed Kafka','|','+-','Committed query '))]
    excerpt.extend(l for l in second.splitlines() if l.startswith(('Started ','Committed query ')))
    (out/'console.txt').write_text('\n'.join(excerpt))
    capture(out,'console',source='console.txt')

if __name__=='__main__':test_restart()
