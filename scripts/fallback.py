"""Stage an isolated copy for the existing manual GetFile processor."""
import subprocess,uuid,sys
from pathlib import Path
import flow
from api import api

def stage(source):
    p=api('processors/'+flow.ids['02'])['component']['config']['properties']
    directory=p['Input Directory']
    assert directory=='/opt/nifi/nifi-current/state/space-weather-phase3/fallback'
    target=directory+'/noaa_planetary_k_index_1m_latest.json'
    temp=directory+'/.'+str(uuid.uuid4())
    source=Path(source).resolve()
    assert source.is_relative_to(Path.cwd()) and source.is_file()
    def docker(*args):
        subprocess.run(['docker',*args],check=True)
    docker('exec','nifi','test','!','-e',target)
    docker('cp',str(source),'nifi:'+temp)
    docker('exec','-u','0','nifi','chown','nifi:nifi',temp)
    docker('exec','nifi','ln',temp,target)
    docker('exec','nifi','unlink',temp)

if __name__=='__main__':
    flow.open_group()
    flow.mode(None)
    stage(sys.argv[1] if len(sys.argv)>1 else 'data/fallback/sample_kp_data.json')
    flow.mode('02')
    print('GetFile active. Return to NOAA with python scripts/flow.py live')
