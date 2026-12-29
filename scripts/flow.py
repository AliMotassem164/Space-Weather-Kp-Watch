"""Operate only on the existing group. Never create a processor or cache."""
from api import *
import argparse,subprocess
NAME='Space Weather Kp Watch - Phase 3'

def open_group():
    global group,ids
    login()
    group,=[x['id'] for x in flow()['processGroups'] if x['component']['name']==NAME]
    ids={p['component']['name'].split(' - ')[0]:p['id'] for p in flow(group)['processors'] if p['component']['name'][:2].isdigit()}
    assert len(ids)==10
    return group

def state(n,target):
    path='processors/'+ids[n]
    p=api(path)
    if p['component']['state']!=target:
        api(path+'/run-status',dict(revision=p['revision'],state=target,disconnectedNodeAcknowledged=False))
    for _ in range(50):
        p=api(path)
        if p['component']['state']==target and (target!='STOPPED' or not p['status']['aggregateSnapshot']['activeThreadCount']):return
        time.sleep(.4)
    raise RuntimeError(n+' not '+target)

def update(pid,**fields):
    path='processors/'+pid
    p=api(path)
    assert p['component']['state']=='STOPPED'
    api(path,dict(revision=p['revision'],component=dict(id=pid,**fields)))

def threshold(k):
    assert 0<=k<=9
    state('08','STOPPED')
    update(ids['08'],name='08 - Active Kp >= '+str(k),config=dict(properties={'active':'${kp_index:toNumber():ge('+str(k)+')}'}))
    for p in flow(group)['processors']:
        if p['component']['name'].startswith('Count - Quiet'):
            path='processors/'+p['id']
            ids['quiet']=p['id']
            state('quiet','STOPPED')
            update(p['id'],name='Count - Quiet Kp < '+str(k))
            state('quiet','RUNNING')
    state('08','RUNNING')

def audit(label):
    f=flow(group)
    services=api('flow/process-groups/'+group+'/controller-services')['controllerServices']
    errors=[]
    rows=[]
    for s in services:
        c=s['component']
        print(c['name'],c['state'],c.get('validationStatus'))
        if c['state']!='ENABLED':errors.append(c['name'])
    save('nifi/controller-services/services.json',[dict(id=s['id'],name=s['component']['name'],properties=s['component']['properties'],state=s['component']['state']) for s in services])
    for p in f['processors']:
        c=p['component']
        snap=p['status']['aggregateSnapshot']
        linked=[r for x in f['connections'] if x['component']['source']['id']==p['id'] for r in x['component']['selectedRelationships']]
        missing=[r['name'] for r in c['relationships'] if not r['autoTerminate'] and r['name'] not in linked]
        if missing or c['validationStatus']!='VALID':errors.append([c['name'],missing,c.get('validationErrors')])
        print(c['name'],c['state'],c['validationStatus'],snap['flowFilesIn'],snap['flowFilesOut'])
        rows.append(dict(id=p['id'],name=c['name'],state=c['state'],validation=c['validationStatus'],period=c['config']['schedulingPeriod'],properties=c['config']['properties'],linked=linked,stats=snap))
    save('results/logs/'+label+'.json',dict(processors=rows,queues=[x['status']['aggregateSnapshot'] for x in f['connections']],errors=errors))
    if errors:raise ValueError(errors)

def mode(source):
    for n in ('01','02'):
        if n!=source:state(n,'STOPPED')
    if source:state(source,'RUNNING')

def deploy():
    audit('before')
    save('nifi/flow/before.json',api('process-groups/'+group+'/download'))
    mode(None)
    state('09','STOPPED')
    state('10','STOPPED')
    current=flow(group)
    # Keep the formatter's processing-error queue and remove only an empty redundant link.
    for x in current['connections']:
        c=x['component']
        if c['source']['id']==ids['09'] and c['destination']['name'].startswith('Inspect - Kafka') and c['selectedRelationships']==['failure']:
            assert x['status']['aggregateSnapshot']['flowFilesQueued']==0
            api('connections/'+x['id']+'?version='+str(x['revision']['version']),method='DELETE')
    for p in current['processors']:
        name=p['component']['name']
        if name in ('GenerateFlowFile','EvaluateJsonPath'):
            ids['manual']=p['id']
            state('manual','STOPPED')
            update(p['id'],position=dict(x=3000 if name=='GenerateFlowFile' else 3600,y=-430))

    update(ids['10'],config=dict(properties={'kafka-key':'kp-v2'},retriedRelationships=['failure'],retryCount=3,backoffMechanism='PENALIZE_FLOWFILE',maxBackoffPeriod='1 min'))
    for i in range(10,2,-1):state('%02d'%i,'RUNNING')
    mode('01')
    audit('running')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['audit','deploy','threshold','live','offline','pause','export'])
    parser.add_argument('level',nargs='?',type=int,default=4)
    a=parser.parse_args()
    open_group()
    if a.action=='deploy':deploy()
    elif a.action=='threshold':threshold(a.level)
    elif a.action=='audit':audit('audit')
    elif a.action=='export':save('nifi/flow/kp2.json',api('process-groups/'+group+'/download'))
    else:mode({'live':'01','offline':'02','pause':None}[a.action])

