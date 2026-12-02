"""Real local JEV lifecycle with simulated host pressure, without exhausting RAM."""
import json
from pathlib import Path
import subprocess
import sys
import time
import urllib.request
import uuid

root=Path(__file__).resolve().parents[1]
version=json.loads((root/'package.json').read_text(encoding='utf-8'))['version']
out=root/f'docs/evaluations/memory-{version}'
if (out/'protection-report.json').exists():raise ValueError('Preserve prior evidence; choose a new release version/output before rerunning')
data=out/('protection-'+uuid.uuid4().hex[:8]);data.mkdir(parents=True)
control=data/'simulated-pressure.json'
control.write_text(json.dumps({'available_commit_bytes':3_000_000_000}),encoding='utf-8')
code='''
import json,sys
from pathlib import Path
from backend.memory_guard import WindowsMemory
control=Path(sys.argv.pop(1));original=WindowsMemory.host
def host(self):
    result=original(self)
    if control.exists():result.update(json.loads(control.read_text(encoding='utf-8')))
    return result
WindowsMemory.host=host
from backend.service import main
raise SystemExit(main())
'''
log=(data/'service-stderr.log').open('w',encoding='utf-8')
child=subprocess.Popen([sys.executable,'-X','utf8','-c',code,str(control),'--models',str(root/'models/nanojev'),
                        '--data',str(data),'--assets',str(root/'frontend-dist')],cwd=root,
                       stdout=subprocess.PIPE,stderr=log,text=True,encoding='utf-8',creationflags=subprocess.CREATE_NO_WINDOW)
report={'scope':'Native service with actual CPU NanoJev. Host-pressure readings are explicitly simulated; no real host exhaustion.',
        'checks':[],'data_directory':str(data)}
connection=None

def check(name,ok,detail=None):
    report['checks'].append({'name':name,'ok':bool(ok),'detail':detail})
    if not ok:raise AssertionError(name)

def api(route,body=None):
    request=urllib.request.Request('http://127.0.0.1:'+str(connection['port'])+'/api/'+route,
        data=json.dumps(body).encode() if body is not None else None,
        headers={'Authorization':'Bearer '+connection['token'],'Content-Type':'application/json'})
    with urllib.request.urlopen(request,timeout=20) as response:return json.load(response)

def until(condition,seconds=65):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        state=api('state')
        if condition(state):return state
        time.sleep(.25)
    raise AssertionError('Timed out waiting for state: '+json.dumps(state['model']))

try:
    connection=json.loads(child.stdout.readline())
    state=api('state');report['startup_refusal']=state['model']
    check('low commit headroom refuses model before loading',not state['model']['loaded'] and '6 GB' in state['model']['error'])
    check('startup refusal has no model-sized allocation',state['memory']['working_set_bytes']<400_000_000,state['memory'])
    control.unlink()
    api('restart-model',{})
    until(lambda s:s['model']['loaded'])
    api('new',{'name':'内存验证','seed':2301,'slot':'memory-check'})
    api('command',{'op':'focus','value':True});api('command',{'op':'pause','value':False})
    before=until(lambda s:s['stats']['model']>=3,90)
    report['before_pressure']={'model':before['model'],'memory':before['memory'],'stats':before['stats']}
    check('real local JEV makes decisions before protection',before['model']['provider']=='local-nanojev' and before['stats']['model']>=3)
    control.write_text(json.dumps({'available_commit_bytes':1_000_000_000}),encoding='utf-8')
    paused=until(lambda s:s['paused'] and not s['model']['loaded'])
    released=until(lambda s:s['memory']['working_set_bytes']<500_000_000,20)
    report['after_release']={'model':released['model'],'memory':released['memory']}
    check('protection releases the entire model process tree',before['memory']['working_set_bytes']-released['memory']['working_set_bytes']>2_000_000_000)
    saved=api('saves')['saves'];check('protection saves the current town',any(row['slot']=='memory-check' for row in saved))
    time.sleep(.6);check('simulation remains frozen after protection',api('state')['time']==released['time'])
    control.unlink();api('restart-model',{})
    restored=until(lambda s:s['model']['loaded'])
    check('model reload preserves this town and pause',restored['id']==before['id'] and restored['paused'])
    api('command',{'op':'pause','value':False})
    resumed=until(lambda s:s['model']['calls']>=2,90)
    report['resumed']={'model':resumed['model'],'memory':resumed['memory']}
    check('real inference resumes after memory recovery',resumed['model']['calls']>=2 and not resumed['model']['error'])
    check('group peaks remain below 10 GB',resumed['memory']['peak_private_bytes']<10_000_000_000 and resumed['memory']['peak_working_set_bytes']<10_000_000_000)
    check('kernel aggregate commit budget stays below 8 GB',resumed['memory']['kernel_commit_limit_bytes']+resumed['memory']['pre_assignment_private_bytes']<=8_000_000_000)
except Exception as exc:
    report['failure']=str(exc);raise
finally:
    if connection:
        try:api('shutdown',{})
        except Exception:pass
    try:child.wait(timeout=20)
    except subprocess.TimeoutExpired:
        subprocess.run(['taskkill','/PID',str(child.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    log.close()
    report['exited']=child.poll() is not None
    (out/'protection-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'passed':not report.get('failure'),'checks':len(report['checks']),'failure':report.get('failure')}))
