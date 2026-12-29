"""Verify captured test results without sending any messages or starting a service."""
from pathlib import Path
import json
import re
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'watch/backend'))
from spark_logs import parse


def verify(topic,replay=False):
    if not re.fullmatch('kp2-test-stability-[0-9]{14}',topic):
        raise ValueError('Expected a test topic ID')
    out=ROOT/'results/logs'/topic
    state=ROOT/'runtime/isolated'/topic/'state'/topic
    if replay:
        out=out/'post-eviction'
        state=ROOT/'runtime/isolated'/topic/'post-eviction'/'state'/topic
    text=(out/'spark.log').read_text(encoding='utf8')
    progress=[json.loads(line[9:]) for line in text.splitlines() if line.startswith('PROGRESS ')]
    data=parse(text)
    messages=json.loads((out/'kafka.json').read_text())['messages']
    count=len(messages)
    assert count in (10,14)
    assert [m['offset'] for m in messages]==list(range(count))
    assert all(m['key']=='kp-v2' for m in messages)
    assert data['errors']==0
    assert len(data['inputs'])==count-2
    for row in data['inputs']:
        payload=json.loads(messages[row['offset']]['raw'])
        assert payload==dict(time_tag=row['event'],kp_index=row['kp_index'],estimated_kp=row['estimated_kp'])
    print('PASS parsed Kafka payloads including UTC event times',len(data['inputs']))
    rejects=[json.loads(line) for p in (state/'rejected').glob('*/part-*.json') for line in p.read_text().splitlines()]
    assert {r['offset']:r['reason'] for r in rejects}=={8:'malformed JSON or type',9:'invalid kp_index'}
    print('PASS two expected rejects')
    names=['input','windows_5-minutes_5-minutes_10-minutes']
    for name in names:
        query=[p for p in progress if p['name']==topic+('_replay_' if replay else '_')+name]
        assert sum(p['numInputRows'] for p in query)==count
        assert query[-1]['sources'][0]['endOffset']=={topic:{'0':count}}
        cp=state/'checkpoints'/name
        assert json.loads((cp/'metadata').read_text())['id']==query[-1]['id']
        assert (cp/'commits'/str(query[-1]['batchId'])).exists()
    print('PASS two test queries, isolated commits and exclusive end offset',count)
    ops=[op for p in progress for op in p['stateOperators']]
    assert ops[1]['numRowsRemoved']==3
    assert ops[1]['numRowsDroppedByWatermark']==0
    if count==14:
        assert ops[2]['numRowsDroppedByWatermark']==1
    assert any(p.get('eventTime',{}).get('watermark')=='2003-01-02T00:13:00.000Z' for p in progress)
    print('PASS 00:13 UTC watermark, rows dropped by batch',[o['numRowsDroppedByWatermark'] for o in ops])
    final={}
    for row in data['rows']:
        a,b=[int(row[f+'_utc'][14:16]) for f in ['start','end']]
        assert b-a==5
        final[a,row['kp_index']]=(row['readings'],row['avg_estimated_kp'])
    # Spark updates the old Kp 4 group in batch 1 before evicting it.
    # Offset 12 must not reopen it. Offset 13 belongs to the open 10-15 interval.
    expected={(0,4):(3,4.33),(0,5):(1,5.0),(5,5):(1,5.33),(10,6):(2,6.33),(20,7):(1,7.0)}
    if count==14:
        expected.update({(15,8):(2,8.165),(10,6):(3,6.33)})
    assert final==expected,final
    assert sum(v[0] for v in final.values())==count-2-sum(o['numRowsDroppedByWatermark'] for o in ops)
    print('PASS final groups, counts and all averages',final)
    before=json.loads((out/'before.json').read_text())
    after=json.loads((out/'after.json').read_text())
    assert before['checkpoint_digest']==after['checkpoint_digest']
    print('PASS production checkpoint digest unchanged',before['production_bounds'],after['production_bounds'])


if __name__=='__main__':
    verify(sys.argv[1])
    if (ROOT/'results/logs'/sys.argv[1]/'post-eviction').exists():
        verify(sys.argv[1],True)
