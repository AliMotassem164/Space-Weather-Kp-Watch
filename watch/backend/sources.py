"""Observer only. No flow controls, producer, group subscription or checkpoint writes."""
from datetime import datetime, timezone
from pathlib import Path
import time, sys, json, threading
from confluent_kafka.admin import AdminClient
from confluent_kafka import Consumer, TopicPartition, KafkaError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import flow
import api as client
from delivery import url

lock = threading.Lock()
TOPIC = 'space-kp'


class Missing(Exception):
    """Only fixed, public diagnostic strings may be used."""


def reading(row):
    stamp = datetime.fromisoformat(row['time_tag'])
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    k, e = row['kp_index'], row['estimated_kp']
    if type(k) != int or type(e) not in (float, int) or not (0 <= k <= 9 and 0 <= e <= 9):
        raise ValueError()
    return dict(time_tag=stamp.astimezone(timezone.utc).isoformat().replace('+00:00','Z'),
                kp_index=k, estimated_kp=e)


def group():
    if not getattr(flow, 'ids', None):
        flow.open_group()
    return flow.group


def nifi():
    try:
        data = client.flow(group())
    except Exception:
        flow.ids = {}
        raise Missing('NiFi session unavailable. Check port 8443, login and process group.')
    rows = []
    for p in data['processors']:
        c = p['component']
        snap = p['status']['aggregateSnapshot']
        rows.append(dict(name=c['name'], state=c['state'], validation=c.get('validationStatus'),
                         incoming=snap.get('flowFilesIn'), outgoing=snap.get('flowFilesOut'),
                         errors=sum(b.get('bulletin',{}).get('level')=='ERROR' for b in p.get('bulletins',[]))))
    queues = {q['status']['aggregateSnapshot']['destinationName']:0 for q in data['connections']}
    for q in data['connections']:
        a = q['status']['aggregateSnapshot']
        queues[a['destinationName']] += a['flowFilesQueued']
    failures = {k:v for k,v in queues.items() if 'Inspect' in k}
    expected = [r for r in rows if r['name'][:2] in ('01','03','04','05','06','07','08','09','10')]
    ok = len(expected)==9 and all(r['state']=='RUNNING' and r['validation']=='VALID' for r in expected)
    return dict(status='Running' if ok and not any(failures.values()) and not any(r['errors'] for r in rows) else 'Check flow',
                processors=sorted(rows,key=lambda r:r['name']), failures=failures)


def noaa():
    group()
    pid = flow.ids['01']
    req = dict(searchTerms={'ProcessorID':dict(value=pid,inverse=False)},maxResults=100,
               startDate=time.strftime('%m/%d/%Y %H:%M:%S UTC',time.gmtime(time.time()-900)))
    q = client.api('provenance',dict(provenance=dict(request=req)),'POST')['provenance']
    path = 'provenance/'+q['id']
    try:
        for _ in range(12):
            if q['finished']:
                break
            time.sleep(.3)
            q = client.api(path)['provenance']
        if not q['finished']:
            raise Missing('NiFi provenance query timed out.')
        events = [e for e in q['results']['provenanceEvents'] if e['componentId']==pid and
                  e['eventType']=='RECEIVE' and e['transitUri']==url]
    finally:
        # Release only this temporary search handle, leaving events untouched.
        client.api(path,method='DELETE')
    if not events:
        raise Missing('No NOAA RECEIVE event from processor 01 in the last 15 minutes.')
    event = max(events,key=lambda e:int(e['eventId']))
    endpoint = 'provenance-events/'+str(event['eventId'])
    d = client.api(endpoint)['provenanceEvent']
    code = next((a['value'] for a in d['attributes'] if a['name']=='invokehttp.status.code'),None)
    response = client.session.get(client.base+endpoint+'/content/output',timeout=5)
    if not response.ok:
        raise Missing('NOAA response content expired or inaccessible in NiFi.')
    data = response.json()
    if not isinstance(data,list) or not data:
        raise Missing('Empty or malformed NOAA response.')
    latest = max(map(reading,data),key=lambda r:r['time_tag'])
    stamp = datetime.strptime(d['eventTime'],'%m/%d/%Y %H:%M:%S.%f UTC').replace(tzinfo=timezone.utc)
    age = time.time()-stamp.timestamp()
    return dict(status='Recent' if code=='200' and 0<=age<150 else 'Check age',endpoint=url,
                received=stamp.isoformat(),http=code,count=len(data),latest=latest)


def active_members():
    # Only members with an explicit group assignment are visible here.
    admin = AdminClient({'bootstrap.servers':'127.0.0.1:9092'})
    try:
        groups=admin.list_consumer_groups(request_timeout=2).result(timeout=3)
        if groups.errors or len(groups.valid)>50:
            return None
        if not groups.valid:
            return 0
        jobs=admin.describe_consumer_groups([g.group_id for g in groups.valid],request_timeout=2)
        return sum(any(p.topic==TOPIC for p in m.assignment.topic_partitions)
                   for job in jobs.values() for m in job.result(timeout=3).members)
    except Exception:
        return None


def kafka():
    c = Consumer({'bootstrap.servers':'127.0.0.1:9092','group.id':'kp-watch-observer',
                  'allow.auto.create.topics':False,'enable.auto.commit':False,
                  'enable.auto.offset.store':False,'auto.offset.reset':'error',
                  'isolation.level':'read_committed','enable.partition.eof':True})
    try:
        topic = c.list_topics(timeout=4).topics.get(TOPIC)
        if not topic or topic.error or 0 not in topic.partitions:
            raise Missing('space-kp or partition 0 unavailable.')
        p = topic.partitions[0]
        lo, hi = c.get_watermark_offsets(TopicPartition(TOPIC,0),timeout=4)
        rows = []
        complete = hi==lo
        if hi>lo:
            c.assign([TopicPartition(TOPIC,0,max(lo,hi-100))])
            deadline = time.monotonic()+4
            while time.monotonic()<deadline:
                m = c.poll(.25)
                if not m:
                    continue
                if m.error():
                    if m.error().code()==KafkaError._PARTITION_EOF:
                        complete=True
                        break
                    raise Missing('Kafka read failed.')
                if m.offset()>=hi:
                    complete=True
                    break
                try:
                    raw=json.loads(m.value())
                    reading(raw)
                    if set(raw)!={'time_tag','kp_index','estimated_kp'}:
                        raise ValueError()
                except (TypeError,ValueError,KeyError):
                    raw=None
                rows.append(dict(offset=m.offset(),key='kp-v2' if m.key()==b'kp-v2' else 'Other key',payload=raw))
        return dict(status='Connected' if complete and p.leader>=0 else 'Partial',topic=TOPIC,
                    partitions=len(topic.partitions),leader=p.leader,replicas=len(p.replicas),
                    members=active_members(),first=lo,end=hi,messages=rows[::-1])
    finally:
        c.close()
