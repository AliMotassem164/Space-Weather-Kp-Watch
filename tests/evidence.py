"""Local evidence helpers for the deployed v2 pipeline."""
import sys, time, json, subprocess, re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import flow, delivery, fallback
from api import api, save, base, session
from offline_demo import snapshot, component
from playwright.sync_api import sync_playwright

def begin(n):
    flow.open_group()
    out=Path('results/logs/university')/f'test{n}'
    out.mkdir(parents=True,exist_ok=True)
    assert component('01')['state']=='RUNNING'
    assert component('08')['config']['properties']['active']=='${kp_index:toNumber():ge(4)}'
    return out

def events(n,kind,limit=50):
    req=dict(searchTerms={'ProcessorID':dict(value=flow.ids[n],inverse=False)},maxResults=limit,startDate=time.strftime("%m/%d/%Y %H:%M:%S UTC",time.gmtime(time.time()-600)))
    q=api('provenance',dict(provenance=dict(request=req)),'POST')['provenance']
    try:
        for _ in range(50):
            time.sleep(.35)
            q=api('provenance/'+q['id'])['provenance']
            if q['finished']:break
        return sorted((e for e in q['results']['provenanceEvents'] if e['componentId']==flow.ids[n] and e['eventType']==kind),key=lambda x:int(x['eventId']),reverse=True)
    finally:
        api('provenance/'+q['id'],method='DELETE')

def detail(e):
    d=api('provenance-events/'+str(e['eventId']))['provenanceEvent']
    row={k:d.get(k) for k in ['eventId','eventTime','eventType','componentName','flowFileUuid','fileSize','transitUri','details','childUuids']}
    row['attributes']={v['name']:v['value'] for v in d['attributes'] if v['name'] in ['invokehttp.status.code','invokehttp.request.url','time_tag','kp_index','estimated_kp','filename','fragment.count','segment.original.filename','fragment.identifier']}
    return row

def capture(out,name,n=None,source=None):
    with sync_playwright() as pw:
        b=pw.chromium.launch()
        page=b.new_page(ignore_https_errors=True,viewport=dict(width=2140 if n else 1460,height=1050 if n else 300))
        if n:
            host='https://localhost:8443'
            page.context.add_cookies([dict(name='__Secure-Authorization-Bearer',value=session.headers['Authorization'][7:],url=host,httpOnly=True,secure=True)])
            page.goto(host+'/nifi/?processGroupId='+flow.group+'&componentIds='+flow.ids[n])
            page.wait_for_selector('g.processor')
            page.add_style_tag(content='#current-user-container {visibility:hidden!important}')
            page.wait_for_timeout(1800)
        else:
            page.goto((out/source).resolve().as_uri())
            page.add_style_tag(content='body{background:#101b2a;color:#e6f5ff;margin:26px}pre{font:17px/1.5 Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere;tab-size:3}')
        page.screenshot(path=str(out/(name+'.png')),full_page=True)
        b.close()

def wait_for(check,seconds=60):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        result=check()
        if result:return result
        time.sleep(1)
    raise TimeoutError('Condition did not occur within '+str(seconds)+' seconds')


def route_logs(snap,day):
    ids={p['id']:name for name,p in snap['processors'].items()}
    data=subprocess.check_output(['docker','exec','nifi','tail','-105000','logs/nifi-app.log']).decode(errors='replace')
    matches=[]
    for block in re.split(r'(?m)(?=^20\d\d-\d\d-\d\d )',data):
        if day not in block or 'noaa_planetary_k_index_1m_latest.json' not in block:continue
        pid=re.search(r'LogAttribute\[id=([^]]+)',block)
        if not pid or pid[1] not in ids:continue
        a=dict(re.findall(r"Key: '([^']+)'\s+Value: '([^']*)'",block))
        if not a.get('time_tag','').startswith(day):continue
        matches.append(dict(at=block[:23],route=ids[pid[1]],**{k:a.get(k) for k in ['time_tag','kp_index','estimated_kp','fragment.identifier','uuid']}))
    return matches
