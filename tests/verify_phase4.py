"""Cross-check the recorded December 22 Spark runs and local checkpoint evidence."""
import json
from pathlib import Path

base = Path(__file__).resolve().parents[1]
logs = base / 'results/logs'
state = base / 'runtime/spark'
fixture = 'kp2-test-phase4-20261222'


def run(stamp):
    data = (logs / f'kp2-spark-20261222-{stamp}.log').read_bytes()
    text = data.decode('utf-16' if data.startswith(b'\xff\xfe') else 'utf-8-sig')
    progress = [json.loads(line[9:]) for line in text.splitlines() if line.startswith('PROGRESS ')]
    return text, progress


real, p = run('172417')
test, t = run('172537')
recovered, r = run('172631')
live, _ = run('172733')
assert p[0]['numInputRows'] == p[1]['numInputRows'] == 2
assert p[1]['sources'][0]['endOffset'] == {'space-kp': {'0': 276}}
assert p[-1]['eventTime']['watermark'] == '2026-12-22T11:53:00.000Z'
for match in json.loads((logs / 'delivery.json').read_text())['matches']:
    row = match['message']
    stamp = row['time_tag'].replace('T',' ').rstrip('Z')
    offset = match['offset'].split(':')[-1]
    assert f"|0|{offset}|kp-v2|{stamp.replace(' ','')}|{row['kp_index']}|{row['estimated_kp']}|" in real.replace(' ', '')
assert '|2026-12-2212:00:00|2026-12-2212:05:00|0|2|0.0|' in real.replace(' ', '')
for q in p[:2]:
    cp = state / 'space-kp/checkpoints' / q['name']
    assert json.loads((cp/'metadata').read_text())['id'] == q['id']
    assert (cp/'commits/0').exists() and (cp/'offsets/0').exists()
    assert f"Started {q['name']} | id={q['id']}" in live
    assert q['runId'] not in live
assert (state/'space-kp/checkpoints'/p[1]['name']/'state').is_dir()
bad = [json.loads(l) for f in (state/fixture/'rejected/0').glob('part-*.json') for l in f.read_text().splitlines()]
assert {x['offset'] for x in bad} == {3,4,5,6}
assert test.replace(' ', '').count('|4|2|4.17|') == 2
assert test.replace(' ', '').count('|5|1|5.33|') == 2
for old, new in zip(t[:2], r[:2]):
    assert old['id'] == new['id'] and old['runId'] != new['runId']
    assert new['sources'][0]['startOffset'] == {fixture:{'0':7}}
    assert new['sources'][0]['endOffset'] == {fixture:{'0':9}}
assert recovered.replace(' ', '').count('|4|3|4.223|') == 2
assert r[1]['stateOperators'][0]['numRowsDroppedByWatermark'] == 2
print('PASS | NOAA offsets 273 and 274, UTC window, count, average, watermark')
print('PASS | persistent offsets, commits, state and resumed production query IDs')
print('PASS | isolated sliding windows, four rejects, restored averages, late event excluded')
