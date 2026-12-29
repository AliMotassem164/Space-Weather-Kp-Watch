from pathlib import Path
from datetime import datetime
import json, re, subprocess, math

ROOT = Path(__file__).resolve().parents[2]
CONFIG = '| kafka:19092 | space-kp | UTC | window=5 minutes, slide=5 minutes, watermark=10 minutes'


def parse(text):
    result = dict(inputs=[], rows=[], batches=[], errors=0, rejects=0)
    batch = None
    table = None
    for line in text.splitlines():
        if ' ERROR ' in line or 'StreamingQueryException' in line:
            result['errors'] += 1
        if match := re.search(r'Parsed Kafka readings \| batch (\d+)',line):
            batch = int(match[1])
            table = 'input'
        if match := re.match(r'Batch: (\d+)',line):
            result['batches'].append(int(match[1]))
            table = 'windows'
        if 'Rejected records |' in line:
            table = 'rejected'
        if not line.startswith('|') or not line.endswith('|'):
            continue
        cols = [c.strip() for c in line[1:-1].split('|')]
        try:
            if table=='input' and len(cols)==6 and cols[0].isdigit():
                partition,offset,key,event,kp,estimate = cols
                if math.isfinite(float(estimate)):
                    result['inputs'].append(dict(batch=batch,partition=int(partition),offset=int(offset),
                        event=datetime.fromisoformat(event).isoformat()+'Z',kp_index=int(kp),estimated_kp=float(estimate)))
            elif table=='windows' and len(cols)==5 and cols[0][:4].isdigit():
                start,end,kp,count,mean = cols
                if math.isfinite(float(mean)):
                    result['rows'].append(dict(start_utc=datetime.fromisoformat(start).isoformat()+'Z',
                        end_utc=datetime.fromisoformat(end).isoformat()+'Z',kp_index=int(kp),
                        readings=int(count),avg_estimated_kp=float(mean)))
            elif table=='rejected' and cols[0].isdigit():
                result['rejects'] += 1
        except ValueError:
            continue
    return result


def spark():
    try:
        running = subprocess.check_output(['docker','ps','--filter','label=com.docker.compose.project=kpwatch-v2',
            '--filter','label=com.docker.compose.service=spark','--format','{{.Names}}'],
            timeout=4,text=True,stderr=subprocess.DEVNULL).splitlines()
    except (OSError,subprocess.SubprocessError):
        running = None
    status = 'Unknown' if running is None else 'Starting / other' if running else 'Stopped'
    result = dict(status=status,log=None,watermark=None,**parse(''))
    for path in sorted((ROOT/'results/logs').glob('kp2-spark-*.log'),reverse=True)[:20]:
        with path.open('rb') as f:
            head = f.read(65536)
            encoding = 'utf-16-le' if head.startswith(b'\xff\xfe') else 'utf-8'
            if CONFIG not in head.decode(encoding,'ignore'):
                continue
            f.seek(max(0,path.stat().st_size-2000000))
            result.update(parse(f.read(2000000).decode(encoding,'ignore')))
        result['log']=path.name
        if running and path.stem in running:
            result['status']='Container up'
        break
    folder = ROOT/'runtime/spark/space-kp/checkpoints/windows_5-minutes_5-minutes_10-minutes/commits'
    try:
        commit=max((p for p in folder.iterdir() if p.name.isdigit()),key=lambda p:int(p.name))
        result['watermark']=int(json.loads(commit.read_text().splitlines()[1])['nextBatchWatermarkMs'])
        result['commit']=int(commit.name)
    except (OSError,ValueError,IndexError,KeyError):
        pass
    return result
