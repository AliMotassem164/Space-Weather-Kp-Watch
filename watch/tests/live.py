"""Run separately against the local observer. No service lifecycle changes."""
from pathlib import Path
import sys, requests
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
import server
from spark_logs import parse

def get(name):
    r=requests.get('http://127.0.0.1:8765/api/watch/'+name,timeout=16)
    r.raise_for_status()
    x=r.json()
    print(name,x['status'],x.get('error'))
    assert x['data']
    return x['data']

a=get('noaa')
assert a['http']=='200' and a['count']>0 and 0<=a['latest']['kp_index']<=9
n=get('nifi')
assert len(n['processors'])==18 and n['processors'][0]['state']=='RUNNING'
k=get('kafka')
assert k['topic']=='space-kp' and k['partitions']==1 and k['replicas']==1
assert k['messages'] and k['messages'][0]['offset']<k['end']
assert any(m['key']=='kp-v2' and m['payload'] for m in k['messages'])
w=get('spark')
print('Spark log, parsed records, updates',w['log'],len(w['inputs']),len(w['rows']))
assert w['log'] and (server.ROOT/'results/logs'/w['log']).exists()
# Ground truth from the project's saved offline Spark evidence, never served as live.
fixture=server.ROOT/'results/logs/phase6-276'
def read(p):
    b=p.read_bytes()
    return b.decode('utf-16' if b.startswith(b'\xff\xfe') else 'utf-8',errors='replace')
rows=[r for p in fixture.glob('*.log') for r in parse(read(p))['rows']]
assert any(x['avg_estimated_kp']==4.165 and x['readings']==2 for x in rows),rows
assert requests.get('http://127.0.0.1:8765/api/watch/unknown',timeout=3).status_code==422
def fail():
    raise RuntimeError('private-test-marker')
server.sources['kafka']=fail
error=server.poll('kafka')
assert error.status=='Unavailable' and 'private-test-marker' not in error.model_dump_json()
print('Read-only integration, fixture and redaction checks passed')
