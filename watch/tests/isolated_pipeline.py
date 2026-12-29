"""Explicitly invoked one-off test. Only a newly created test topic accepts writes."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import time
from confluent_kafka import Consumer, Producer, TopicPartition, KafkaException
from confluent_kafka.admin import AdminClient, NewTopic

ROOT = Path(__file__).resolve().parents[2]
BROKER = {'bootstrap.servers':'127.0.0.1:9092'}
IMAGE = 'apache/spark:4.3.0-scala2.13-java21-python3-ubuntu'
PREFIX = 'kp2-test-stability-'
KEY = b'kp-v2'


def dump(path, obj):
    with path.open('x', encoding='utf8') as f:
        json.dump(obj, f, indent=2)


def snapshot():
    cp = ROOT/'runtime/spark/space-kp/checkpoints'
    files = {str(p.relative_to(cp)):sha256(p.read_bytes()).hexdigest()
             for p in sorted(cp.rglob('*')) if p.is_file()}
    assert files
    c = reader()
    try:
        partition = TopicPartition('space-kp',0)
        bounds = c.get_watermark_offsets(partition,timeout=8)
    finally:
        c.close()
    return dict(production_bounds=bounds,checkpoint_files=len(files),
                checkpoint_digest=sha256(json.dumps(files,sort_keys=True).encode()).hexdigest())


def reader():
    return Consumer({**BROKER,'group.id':'kp-isolated-inspection','enable.auto.commit':False,
                     'enable.auto.offset.store':False,'allow.auto.create.topics':False,
                     'auto.offset.reset':'error','isolation.level':'read_committed'})


def fixture():
    # Events are UTC and deliberately far outside the live observation range.
    def row(clock,k,e):
        return json.dumps(dict(time_tag='2003-01-02T00:'+clock+'Z',kp_index=k,estimated_kp=e))
    return [row('00:00',4,4.0),row('04:00',4,4.33),row('04:30',5,5.0),
            row('05:00',5,5.33),row('14:00',6,6.0),row('23:00',7,7.0),
            row('02:00',4,4.66),row('12:00',6,6.66),'{',row('24:00',12,9.0),
            row('18:00',8,8.0), row('19:00',8,8.33),
            row('03:00',4,7.0), row('11:00',6,6.33)]


def populate(topic, out, *, extension=False):
    if not topic.startswith(PREFIX) or not topic[len(PREFIX):].isdigit():
        raise ValueError('Expected a fresh timestamped isolated topic')
    admin = AdminClient(BROKER)
    if not extension:
        admin.create_topics([NewTopic(topic,num_partitions=1,replication_factor=1)],
                        request_timeout=15)[topic].result()
    c=reader()
    try:
        partition=TopicPartition(topic,0)
        for attempt in range(10):
            try:
                bounds=c.get_watermark_offsets(partition,timeout=3)
                break
            except KafkaException:
                if attempt==9:
                    raise
                time.sleep(1)
        start=10 if extension else 0
        if bounds!=(0,start):
            raise RuntimeError('Unexpected test topic offsets')
        if extension:
            previous=json.loads((out.parent/'kafka.json').read_text())
            if previous['topic']!=topic or [m['raw'] for m in previous['messages']]!=fixture()[:start]:
                raise ValueError('Unexpected fixture')
        acks=[]
        def delivered(err,m):
            acks.append((str(err) if err else None,m.topic(),m.partition(),m.offset()))
        producer=Producer({**BROKER,'enable.idempotence':True,'acks':'all','allow.auto.create.topics':False})
        data=fixture()
        for raw in data[start:]:
            producer.produce(topic,partition=0,key=KEY,value=raw.encode(),on_delivery=delivered)
        if producer.flush(20) or acks!=[(None,topic,0,i) for i in range(start,len(data))]:
            raise RuntimeError(acks)
    finally:
        c.close()
    verify_topic(topic,out)


def verify_topic(topic,out):
    c=reader()
    try:
        data=fixture()
        partition=TopicPartition(topic,0,0)
        c.assign([partition])
        messages=[]
        deadline=time.monotonic()+15
        while len(messages)<len(data) and time.monotonic()<deadline:
            msg=c.poll(.5)
            if msg is None:
                continue
            assert not msg.error() and msg.topic()==topic and msg.key()==KEY
            assert msg.offset()==len(messages) and msg.value().decode()==data[msg.offset()]
            messages.append(dict(offset=msg.offset(),key=msg.key().decode(),raw=msg.value().decode()))
        assert len(messages)==len(data)
        bounds=c.get_watermark_offsets(partition,timeout=8)
        assert bounds==(0,len(data))
        dump(out/'kafka.json',dict(topic=topic,partition=0,bounds=bounds,messages=messages))
        print('PASS test topic',topic,'bounds',bounds,'verified deliveries',len(messages),flush=True)
    finally:
        c.close()


def run(topic,out):
    if not topic.startswith(PREFIX) or not topic[len(PREFIX):].isdigit():
        raise ValueError('Not a test topic')
    # Use the project implementation verbatim except for test identifiers and deterministic
    # micro-batch sizes. The isolated container cannot see the production state directory.
    work=ROOT/'runtime/isolated'/topic
    if out.name=='post-eviction':
        work=work/'post-eviction'
    work.mkdir(parents=True,exist_ok=False)
    state=work/'state'
    state.mkdir()
    app=work/'app'
    app.mkdir()
    (app/'schemas.py').write_bytes((ROOT/'spark/schemas.py').read_bytes())
    source=(ROOT/'spark/spark_streaming.py').read_text(encoding='utf-8')
    changes={'topic = os.getenv("KP_TOPIC", "space-kp")':f'topic = "{topic}"',
             'writer.queryName(name)':f'writer.queryName("{topic}_{"replay_" if out.name=="post-eviction" else ""}" + name)',
             '.option("subscribe", topic)':'.option("subscribe", topic).option("maxOffsetsPerTrigger", "6")'}
    for old,new in changes.items():
        if source.count(old)!=1:
            raise ValueError('Review changed runner before executing')
        source=source.replace(old,new)
    if 'space-kp' in source:
        raise ValueError('Unexpected production reference')
    (app/'isolated.py').write_text(source,encoding='utf8')
    jars=ROOT/'runtime/ivy/jars'
    libs=','.join('/deps/'+p.name for p in sorted(jars.glob('*.jar')))
    assert 'spark-sql-kafka' in libs
    cmd=['docker','run','--rm','--pull','never','--name',topic,'--network','space-weather-net',
         '--cpus','2','--memory','2g','--workdir','/tmp',
         '--mount',f'type=bind,source={app},target=/app,readonly',
         '--mount',f'type=bind,source={jars},target=/deps,readonly',
         '--mount',f'type=bind,source={state},target=/state',
         '-e','KP_ONCE=1','-e','KP_OFFSET=0','-e','PYTHONDONTWRITEBYTECODE=1','-e','PYTHONUNBUFFERED=1',
         IMAGE,'/opt/spark/bin/spark-submit','--master','local[2]','--driver-memory','1g','--jars',libs,
         '/app/isolated.py']
    dump(out/'command.json',cmd)
    with (out/'spark.log').open('xb') as f:
        subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)


if __name__=='__main__':
    topic=PREFIX+datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
    out=ROOT/'results/logs'/topic
    out.mkdir(exist_ok=False)
    print('Evidence',out,flush=True)
    dump(out/'before.json',snapshot())
    populate(topic,out)
    try:
        run(topic,out)
    finally:
        dump(out/'after.json',snapshot())
