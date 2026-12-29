"""Check independent read-only snapshots and actual recorded aggregation rendering."""
from pathlib import Path
import json
import os
import sys
import time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright

base=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(base/'watch/backend'))
from spark_logs import parse

url=os.environ.get('WATCH_URL','http://127.0.0.1:8765')
samples={}
for name in ['noaa','nifi','kafka','spark']:
    start=time.perf_counter()
    with urlopen(url+'/api/watch/'+name,timeout=16) as response:
        snapshot=json.load(response)
    samples[name]=snapshot
    print(name, snapshot['status'], round((time.perf_counter()-start)*1000), 'ms',flush=True)
    assert snapshot['data'],snapshot['error']

n=samples['nifi']['data']['processors']
assert len(n)==18 and n[0]['state']=='RUNNING' and n[1]['state']=='STOPPED'
assert all(x['validation']=='VALID' for x in n[:10])
assert n[7]['name'].endswith('>= 4')
assert samples['noaa']['data']['http']=='200'
print("PASS source and live processor status")
messages=samples['kafka']['data']['messages']
offsets=[x['offset'] for x in messages]
assert offsets==sorted(set(offsets),reverse=True)
assert all(set(m['payload'])=={'kp_index','estimated_kp','time_tag'} for m in messages if m['payload'])
assert any(m['key']=='kp-v2' and m['payload'] for m in messages)
print('PASS committed broker sample',len(messages),'messages')
current=samples['spark']['data']
raw=(base/'results/logs'/current['log']).read_bytes()
log=raw.decode('utf-16' if raw.startswith(b'\xff\xfe') else 'utf-8',errors='replace')
expected=parse(log)
assert expected['inputs']==current['inputs'] and expected['rows']==current['rows']
print('PASS current console comparison',current['log'],len(current['rows']),'rows')
# Browser fixture intercepts only this test page. No data is posted to the observer.
saved=parse((base/'results/logs/phase6-276/spark.log').read_text(encoding='utf-8'))
assert len(saved['rows'])==3
saved.update(log='phase6-276/spark.log',watermark=0)
with sync_playwright() as pw:
    browser=pw.chromium.launch(args=['--enable-unsafe-swiftshader'])
    p=browser.new_page()
    p.set_default_timeout(15000)
    def fixture(route):
        source=route.request.url.split('/')[-1]
        if source=='spark':
            route.fulfill(json=dict(at=samples['spark']['at'],status='Stopped',data=saved))
        elif source=='noaa':
            route.abort()
        else:
            route.fulfill(json=samples[source])
    p.route('**/api/watch/*',fixture)
    p.goto(url)
    p.get_by_text('Live',exact=True).click()
    p.get_by_text('No observation available').wait_for()
    p.get_by_text('Connected',exact=True).wait_for()
    p.locator('.track button').last.click()
    p.get_by_text('Historical console',exact=False).wait_for()
    assert p.locator('.bucket').count()==3
    for row in saved['rows']:
        assert f"Mean {row['avg_estimated_kp']:.3f}" in p.locator('aside').inner_text()
    print('PASS recorded Spark rows in inspector during simulated NOAA outage')
    browser.close()
