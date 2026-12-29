"""Verify a committed Kafka value against a contemporaneous official snapshot."""
import subprocess,json,sys,requests,time
from pathlib import Path
out=Path('results/logs')
url='https://services.swpc.noaa.gov/json/planetary_k_index_1m.json'
def kafka(tool,*args):
    cmd=['docker','exec','kafka','/opt/kafka/bin/kafka-'+tool+'.sh','--bootstrap-server','kafka:19092','--topic','space-kp',*args]
    r=subprocess.run(cmd,text=True,capture_output=True,timeout=45)
    if r.returncode: raise RuntimeError(r.stderr)
    return r.stdout.strip()
def offset():
    return int(kafka('get-offsets').split(':')[-1])
def verify(start):
    end=offset()
    assert end>start,'No new messages'
    raw=kafka('console-consumer','--partition','0','--offset',str(start),'--isolation-level','read_committed','--timeout-ms','10000','--property','print.offset=true','--property','print.key=true')
    (out/'consumer.txt').write_text(raw+'\n')
    r=requests.get(url,timeout=25)
    r.raise_for_status()
    snapshot=r.json()
    (out/'noaa-delivery.json').write_text(json.dumps(snapshot,indent=2))
    observed={a['time_tag'].rstrip('Z')+'Z':a for a in snapshot}
    matches=[]
    for line in raw.splitlines():
        off,key,value=line.split('\t',2)
        if key!='kp-v2':continue
        obj=json.loads(value)
        assert set(obj)=={'time_tag','kp_index','estimated_kp'}
        a=observed[obj['time_tag']]
        assert all(a[k]==obj[k] for k in ('kp_index','estimated_kp'))
        matches.append(dict(offset=off,message=obj,noaa=a))
    assert matches,'No matching v2 records'
    evidence=dict(topic='space-kp',partition=0,start=start,endBeforeConsumer=end,matched=len(matches),matches=matches)
    (out/'delivery.json').write_text(json.dumps(evidence,indent=2))
    print(json.dumps(matches[-1],indent=2))
    print('Verified committed messages:',len(matches))
if __name__=='__main__':
    if len(sys.argv)>1: verify(int(sys.argv[1]))
    else: print(offset())
