"""Local NiFi API. Credentials stay in memory and out of evidence."""
import os, time, json, pathlib, requests, urllib3
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[1])
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
base='https://localhost:8443/nifi-api/'
session=requests.Session()
session.verify=False
session.trust_env=False
def login():
    if 'NIFI_USER' in os.environ:
        u,p=os.environ['NIFI_USER'],os.environ['NIFI_PASSWORD']
    elif Path('runtime/nifi.xml').exists():
        import subprocess
        command = "$c=Import-Clixml runtime/nifi.xml; @($c.UserName,$c.GetNetworkCredential().Password) | ConvertTo-Json -Compress"
        u,p=json.loads(subprocess.check_output(['powershell','-NoProfile','-Command',command],text=True))
    else:
        u,p=Path('runtime/login.txt').read_text(encoding='utf-8-sig').splitlines()[:2]
    r=session.post(base+'access/token',data=dict(username=u,password=p),timeout=15)
    r.raise_for_status()
    session.headers['Authorization']='Bearer '+r.text

def api(path,body=None,method=None):
    r=session.request(method or ('GET' if body is None else 'PUT'),base+path,json=body,timeout=45)
    if not r.ok: raise RuntimeError((path,r.status_code,r.text[:1000]))
    return r.json() if r.content else {}
def flow(group='root'):
    return api('flow/process-groups/'+group)['processGroupFlow']['flow']
def save(path,obj):
    Path(path).write_text(json.dumps(obj,indent=2),encoding='utf8')
if __name__=='__main__':
    login()
    print([(x['component']['name'],x['runningCount']) for x in flow()['processGroups']])
