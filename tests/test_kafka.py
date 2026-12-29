from evidence import *

def test_kafka():
    out=begin(3)
    src=out.parent/'test2'
    offsets=json.loads((src/'offsets.json').read_text())
    wanted=[x for x in json.loads((src/'routes.json').read_text()) if x['route']=='Count - Kafka published']
    ids={x['uuid'] for x in wanted}
    topic=delivery.kafka('topics','--describe')
    (out/'topic.txt').write_text(topic)
    assert 'PartitionCount: 1' in topic and 'Isr: 1' in topic
    sends=[detail(e) for e in events('10','SEND') if e['flowFileUuid'] in ids]
    save(out/'send.json',sends)
    assert len(sends)==len(ids)==2 and all(x['transitUri'].endswith('kafka:19092/space-kp') for x in sends)
    raw=delivery.kafka('console-consumer','--partition','0','--offset',str(offsets['start']),
        '--isolation-level','read_committed','--timeout-ms','5000','--property','print.offset=true','--property','print.key=true')
    (out/'consumer.txt').write_text(raw+'\n')
    values=[]
    for line in raw.splitlines():
        offset,key,body=line.split('\t',2)
        if int(offset.split(':')[1])>=offsets['end']:continue
        assert key=='kp-v2'
        obj=json.loads(body)
        assert set(obj)=={'time_tag','kp_index','estimated_kp'}
        assert type(obj['kp_index']) is int and type(obj['estimated_kp']) in (int,float)
        values.append(obj)
    assert sorted(values,key=lambda x:x['time_tag'])==sorted([dict(time_tag=x['time_tag'],kp_index=int(x['kp_index']),estimated_kp=float(x['estimated_kp'])) for x in wanted],key=lambda x:x['time_tag'])
    print(topic,raw,[e['eventId'] for e in sends],sep='\n')
    (out/'evidence.txt').write_text(topic+'\n\n'+raw+'\n\n'+json.dumps(sends,indent=2))
    capture(out,'consumer',source='evidence.txt')
    capture(out,'publisher','10')

if __name__=='__main__':test_kafka()
