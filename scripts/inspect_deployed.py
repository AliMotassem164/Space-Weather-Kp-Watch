"""Read the existing group's configuration and correlate live NiFi logs with NOAA."""
import subprocess,json,gzip,re
from pathlib import Path
import requests
from api import save
def read(*args):
    return subprocess.check_output(['docker','exec','nifi',*args])
root=json.loads(gzip.decompress(read('cat','conf/flow.json.gz')))['rootGroup']
g,=[x for x in root['processGroups'] if x['name']=='Space Weather Kp Watch - Phase 3']
save('nifi/flow/deployed-snapshot.json',g)
save('nifi/controller-services/deployed.json',g['controllerServices'])
byid={p['identifier']:p for p in g['processors']}
steps={p['name'][:2]:p for p in g['processors'] if p['name'][:2].isdigit()}
links={}
for c in g['connections']:
    a,b=(byid[c[k]['id']]['name'] for k in ('source','destination'))
    for rel in c['selectedRelationships']:links.setdefault((a,rel),[]).append(b)
for i,rel in enumerate(['Response','success','split','matched','valid','success','non-duplicate','active','success','success'],1):
    dest=links[steps['%02d'%i]['name'],rel]
    expected=steps['%02d'%max(3,i+1)]['name'] if i<10 else 'Count - Kafka published'
    assert dest==[expected],dest
server,client=sorted(g['controllerServices'],key=lambda s:s['type'].endswith('ClientService'))
assert server['properties']['Port']==client['properties']['Server Port']
assert steps['07']['properties']['Distributed Cache Service']==client['instanceIdentifier']
assert all(s['scheduledState']=='ENABLED' for s in [server,client])
assert steps['07']['properties']['Cache Entry Identifier']=='${time_tag}'
assert steps['10']['properties']['bootstrap.servers']=='kafka:19092'
assert steps['10']['properties']['topic']=='space-kp'
url=steps['01']['properties']['Remote URL']
assert url=='https://services.swpc.noaa.gov/json/planetary_k_index_1m.json'
r=requests.get(url,timeout=25)
r.raise_for_status()
records=r.json()
save('results/logs/current.json',records)
obs={a['time_tag'].rstrip('Z')+'Z':a for a in records}
logs=read('tail','-60000','logs/nifi-app.log').decode(errors='replace')
hits=[]
for block in re.split(r'(?m)(?=^20\d\d-\d\d-\d\d )',logs):
    attrs=dict(re.findall(r"Key: '([^']+)'\s+Value: '([^']*)'",block))
    t=attrs.get('time_tag')
    if t not in obs or attrs.get('invokehttp.status.code')!='200' or attrs.get('invokehttp.request.url')!=url:continue
    if not all(float(attrs[k])==obs[t][k] for k in ('kp_index','estimated_kp')):continue
    hits.append(dict(logged=block[:23],**{k:attrs.get(k) for k in ('time_tag','kp_index','estimated_kp','fragment.count','invokehttp.status.code','invokehttp.request.url')}))
report=dict(group=g['name'],processorCount=len(byid),connectionCount=len(g['connections']),services=[s['name'] for s in [server,client]],multipleDestinations=[(a,r,b) for (a,r),b in links.items() if len(b)>1],observations=len(records),matchedUnique=len(set(h['time_tag'] for h in hits)),latest=hits[-1:] or None)
save('results/logs/inspection.json',report)
save('results/logs/http-matches.json',hits)
print(json.dumps(report,indent=2))
