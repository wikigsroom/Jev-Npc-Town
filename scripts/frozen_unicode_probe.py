from pathlib import Path
import os,sys,json,subprocess,time
ROOT=Path(__file__).resolve().parents[1]
exe=ROOT/'packaging/backend/JEV-NPC-service/JEV-NPC-service.exe'
request={'id':'unicode-probe','state':'You are 小夏 in 潮汐里. Hunger satisfaction is 12/100 and energy is 85/100. Your meal is ready.',
         'question':'Choose a reasonable next action.','candidates':[{'id':'吃饭','text':'Eat the prepared meal.'},{'id':'睡觉','text':'Go to sleep for hours.'},{'id':'聊天','text':'Start a long conversation.'}]}
env={**os.environ,'PATH':r'C:\Windows\System32;C:\Windows','PYTHONNOUSERSITE':'1'}
for key in ['PYTHONPATH','PYTHONHOME','VIRTUAL_ENV']:env.pop(key,None)
start=time.perf_counter()
process=subprocess.run([str(exe),'--model-worker','--models',str(ROOT/'models/nanojev')],
 input=json.dumps(request,ensure_ascii=False)+'\n'+json.dumps({'op':'shutdown'})+'\n',capture_output=True,text=True,encoding='utf-8',
 env=env,cwd=ROOT,timeout=40,creationflags=subprocess.CREATE_NO_WINDOW)
messages=[json.loads(line) for line in process.stdout.splitlines()]
report={'seconds':time.perf_counter()-start,'exit_code':process.returncode,'messages':messages,'stderr':process.stderr,
        'unicode_ids_round_trip':any(m.get('result',{}).get('id') in ['吃饭','睡觉','聊天'] for m in messages)}
(ROOT/'docs/evaluations/frozen-unicode.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=True));assert report['unicode_ids_round_trip'] and not process.returncode
