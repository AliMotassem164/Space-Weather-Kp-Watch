from evidence import *

def test_source():
    out=begin(1)
    e=events('01','RECEIVE')[0]
    received=detail(e)
    split=next(x for x in events('03','FORK',100) if x['flowFileUuid']==e['flowFileUuid'])
    content=session.get(base+'provenance-events/'+str(e['eventId'])+'/content/output',timeout=15)
    content.raise_for_status()
    records=content.json()
    save(out/'response.json',records)
    save(out/'split.json',detail(split))
    snap=snapshot(out,'status')
    queue=next(q for q in snap['queues'] if q['sourceName'].startswith('01') and q['destinationName'].startswith('03'))
    assert received['attributes']['invokehttp.status.code']=='200'
    assert received['transitUri']==delivery.url and component('01')['config']['schedulingPeriod']=='60 sec'
    assert len(records)==len(set(split['childUuids']))>0
    assert all({'time_tag','kp_index','estimated_kp'}<=x.keys() for x in records)
    assert queue['flowFilesIn']>0 and queue['flowFilesOut']>0
    report=dict(receive=received,splitEvent=split['eventId'],records=len(records),children=len(split['childUuids']),
                queueLast5minIn=queue['flowFilesIn'],queueLast5minOut=queue['flowFilesOut'],queued=queue['flowFilesQueued'])
    save(out/'source.json',report)
    print(report)
    capture(out,'source','01')
    capture(out,'http',source='source.json')

if __name__=='__main__':test_source()
