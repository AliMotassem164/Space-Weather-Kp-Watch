from evidence import *

def test_filter():
    out=begin(2)
    before=snapshot(out,'before')
    assert component('02')['state']=='STOPPED'
    day='2024-05-13'
    records=[dict(time_tag=f'{day}T00:0{i}:00',kp_index=k,estimated_kp=v)
             for i,(k,v) in enumerate([(3,3.67),(4,4.0),(6,6.33),(0,0.0),(10,5.0),(5,-1.0)])]
    save(out/'fixture.json',records)
    start=delivery.offset()
    try:
        fallback.stage(out/'fixture.json')
        flow.state('02','RUNNING')
        def read():
            r=route_logs(before,day)
            return r if len(r)>=6 else None
        routes=wait_for(read,40)
        save(out/'routes.json',routes)
    finally:
        flow.state('02','STOPPED')
    after=snapshot(out,'after')
    assert component('01')['state']=='RUNNING'
    assert component('08')['config']['properties']['active']=='${kp_index:toNumber():ge(4)}'
    expected=['Quiet Kp < 4','Kafka published','Kafka published','Quiet Kp < 4','Invalid field values','Invalid field values']
    actual=[r['route'] for r in sorted(routes,key=lambda v:v['time_tag'])]
    assert actual==['Count - '+r for r in expected],actual
    save(out/'offsets.json',dict(start=start,end=delivery.offset()))
    print(start,actual,flush=True)
    capture(out,'threshold','08')
    capture(out,'routes',source='routes.json')

if __name__=='__main__':test_filter()
