"""Bound only GetFile's outgoing queue. Leave InvokeHTTP running."""
from evidence import *
from datetime import datetime, timezone


def test_backpressure():
    out=begin(6)
    initial=snapshot(out,'initial')
    assert component('03')['state']=='RUNNING' and component('02')['state']=='STOPPED'
    edge,=[x for x in flow.flow(flow.group)['connections'] if x['component']['source']['id']==flow.ids['02']
           and x['component']['destination']['id']==flow.ids['03']]
    path='connections/'+edge['id']
    original=edge['component']['backPressureObjectThreshold']
    assert original>1 and edge['status']['aggregateSnapshot']['flowFilesQueued']==0
    save(out/'original.json',edge['component'])
    inbox=component('02')['config']['properties']['Input Directory']+'/noaa_planetary_k_index_1m_latest.json'
    def pending():
        return subprocess.run(['docker','exec','nifi','test','-f',inbox]).returncode==0
    assert not pending()
    def queue():
        return api(path)['status']['aggregateSnapshot']
    def limit(count):
        entity=api(path)
        api(path,dict(revision=entity['revision'],component=dict(id=edge['id'],backPressureObjectThreshold=count)))
        assert api(path)['component']['backPressureObjectThreshold']==count
    trace=[]
    def record(label):
        q=queue()
        row=dict(at=datetime.now(timezone.utc).isoformat(),label=label,queued=q['flowFilesQueued'],
                 percent=q['percentUseCount'],fileWaiting=pending(),limit=api(path)['component']['backPressureObjectThreshold'],
                 getFile=component('02')['state'],split=component('03')['state'],noaa=component('01')['state'])
        trace.append(row)
        save(out/'timeline.json',trace)
        print(row,flush=True)
        return row
    day='2024-05-14'
    for n in (1,2):
        save(out/f'quiet{n}.json',[dict(time_tag=f'{day}T00:0{n}:00',kp_index=n,estimated_kp=float(n))])
    record('before')
    try:
        flow.state('03','STOPPED')
        limit(1)
        fallback.stage(out/'quiet1.json')
        flow.state('02','RUNNING')
        wait_for(lambda:queue()['flowFilesQueued']==1 and not pending(),30)
        fallback.stage(out/'quiet2.json')
        start=time.monotonic()
        record('full')
        capture(out,'full','02')
        while time.monotonic()-start<23:
            time.sleep(4)
            row=record('held')
            assert row['queued']==1 and row['percent']==100 and row['fileWaiting']
            assert row['getFile']==row['noaa']=='RUNNING' and row['split']=='STOPPED'
        flow.state('03','RUNNING')
        wait_for(lambda:not pending() and queue()['flowFilesQueued']==0,35)
        def both():
            rows=route_logs(initial,day)
            return rows if len(rows)>=2 else None
        routed=wait_for(both,20)
        save(out/'routes.json',routed)
        assert sorted(x['time_tag'] for x in routed)==[day+'T00:01:00Z',day+'T00:02:00Z']
        assert all(x['route']=='Count - Quiet Kp < 4' for x in routed)
        record('drained')
    finally:
        flow.state('02','STOPPED')
        try:
            if api(path)['component']['backPressureObjectThreshold']!=original:
                flow.state('03','STOPPED')
                limit(original)
        finally:
            flow.state('03','RUNNING')
        record('restored')
    restored=api(path)['component']
    save(out/'restored.json',restored)
    final=snapshot(out,'final')
    for k in ('backPressureObjectThreshold','backPressureDataSizeThreshold','flowFileExpiration','selectedRelationships'):
        assert restored[k]==edge['component'][k]
    for name,p in initial['processors'].items():
        assert all(p[k]==final['processors'][name][k] for k in ('state','properties','validation'))
    assert not pending() and queue()['flowFilesQueued']==0
    capture(out,'restored','02')
    capture(out,'timeline',source='timeline.json')

if __name__=='__main__':test_backpressure()
