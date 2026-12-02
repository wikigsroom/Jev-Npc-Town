/** Actual packaged Electron + CPU NanoJev at 1x. Prepared populations are fixtures. */
import {_electron as electron} from 'playwright-core';
import {mkdir,writeFile,readFile,stat,statfs} from 'node:fs/promises';
import {appendFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {cpus,freemem,totalmem} from 'node:os';
import {spawn} from 'node:child_process';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..');
const argument=(name,fallback)=>process.argv.find(v=>v.startsWith('--'+name+'='))?.split('=')[1]??fallback;
const minutes=Number(argument('minutes','30'));
const seeds=argument('seeds','2301,7142,9027').split(',').map(Number);
const counts=argument('counts','9,21').split(',').map(Number);
const out=path.resolve(root,argument('out','docs/evaluations/realtime-v4'));
if(!out.startsWith(root+path.sep))throw new Error('Test output must remain in this project');
await mkdir(out,{recursive:true});
for(const seed of seeds)for(const count of counts){
 if(await stat(path.join(out,`${count}-${seed}`,'report.json')).catch(error=>{if(error.code==='ENOENT')return null;throw error;}))throw new Error('Use fresh output to preserve completed or interrupted reports');
}
const diskReserve=512_000_000;
async function diskFree(){const info=await statfs(out);return info.bavail*info.bsize;}
if(await diskFree()<diskReserve)throw new Error('Less than 512 MB disk reserve; leave room to preserve reports and saves');
const env={...process.env,PATH:'C:\\Windows\\System32;C:\\Windows',PORTABLE_EXECUTABLE_DIR:out,PYTHONNOUSERSITE:'1'};
for(const key of ['ELECTRON_RUN_AS_NODE','PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','VIRTUAL_ENV','CONDA_PREFIX','TYPESAFE_API_KEY','ANTHROPIC_API_KEY','OPENAI_API_KEY'])delete env[key];
const quantile=(v,p)=>{const s=[...v].sort((a,b)=>a-b);return s[Math.max(0,Math.ceil(s.length*p)-1)]??null;};
const cpuTotals=()=>cpus().reduce((a,c)=>({idle:a.idle+c.times.idle,total:a.total+Object.values(c.times).reduce((x,y)=>x+y,0)}),{idle:0,total:0});
let previousCpu=cpuTotals();
const hostSample=()=>{const current=cpuTotals(),elapsed=current.total-previousCpu.total;const used=elapsed?100*(1-(current.idle-previousCpu.idle)/elapsed):null;previousCpu=current;return {cpuBusyPercent:used,freeMemoryBytes:freemem(),totalMemoryBytes:totalmem()};};
const integritySha=createHash('sha256').update(await readFile(path.join(root,'desktop/integrity.json'))).digest('hex');
const app=await electron.launch({executablePath:path.join(root,'dist/win-unpacked/JEV-NPC.exe'),args:[],cwd:out,env,timeout:90000});
const diagnosticFile=path.join(out,'window-events.jsonl');
const recordEvent=(event,details={})=>appendFileSync(diagnosticFile,JSON.stringify({time:new Date().toISOString(),event,...details})+'\n');
recordEvent('harness-launched',{pid:app.process().pid,seeds,counts});
const focusMonitor=spawn(path.join(root,'.venv','Scripts','python.exe'),['-B',path.join(root,'scripts','monitor-window-focus.py'),
 '--parent',String(process.pid),'--out',path.join(out,'foreground-events.jsonl')],{cwd:root,windowsHide:true,stdio:['pipe','pipe','pipe']});
let focusReady=false,focusError='';
focusMonitor.stdout.on('data',data=>{if(data.toString().includes('FOCUS_MONITOR_READY'))focusReady=true;});
focusMonitor.stderr.on('data',data=>{focusError=(focusError+data.toString()).slice(-4000);});
focusMonitor.stdin.on('error',error=>{focusError=(focusError+String(error)).slice(-4000);});
const focusClosed=new Promise(resolve=>{
 focusMonitor.on('error',error=>{focusError=String(error);resolve({error:String(error)});});
 focusMonitor.on('close',(code,signal)=>resolve({code,signal}));
});
app.process().on('exit',(code,signal)=>recordEvent('process-exit',{code,signal}));
app.on('close',()=>recordEvent('automation-disconnected'));
let diagnosticBuffer='';
app.process().stdout.on('data',data=>{
 diagnosticBuffer+=data.toString();
 const lines=diagnosticBuffer.split('\n');diagnosticBuffer=lines.pop();
 for(const line of lines)if(line.startsWith('__JEV_RUNTIME_EVENT__'))appendFileSync(diagnosticFile,line.slice('__JEV_RUNTIME_EVENT__'.length)+'\n');
});
const page=await app.firstWindow({timeout:90000});
page.on('close',()=>recordEvent('page-closed'));
page.on('crash',()=>recordEvent('page-crashed'));
await app.evaluate(({app,BrowserWindow})=>{
 const record=(event,details={})=>console.log('__JEV_RUNTIME_EVENT__'+JSON.stringify({time:new Date().toISOString(),event,...details}));
 app.on('before-quit',()=>record('app-before-quit'));
 app.on('will-quit',()=>record('app-will-quit'));
 app.on('child-process-gone',(_event,details)=>record('child-process-gone',{type:details.type,reason:details.reason,exitCode:details.exitCode}));
 for(const w of BrowserWindow.getAllWindows()){
  for(const event of ['focus','blur','minimize','restore','hide','show'])w.on(event,()=>{
   if(!w.isDestroyed())record('native-window-'+event,{windowId:w.id,focused:w.isFocused(),visible:w.isVisible(),minimized:w.isMinimized()});
  });
  w.on('close',()=>record('native-window-close'));
  w.on('closed',()=>record('native-window-closed'));
  w.webContents.on('render-process-gone',(_event,details)=>record('renderer-gone',{reason:details.reason,exitCode:details.exitCode}));
 }
});
const errors=[],externalRequests=[];page.on('pageerror',e=>errors.push(e.message));
page.on('request',r=>{if(!r.url().startsWith('http://127.0.0.1:')&&!r.url().startsWith('data:'))externalRequests.push(r.url());});
const command=c=>page.evaluate(c=>window.__JEV_QA__.command(c),c);
const rpc=(route,body)=>page.evaluate(async({route,body})=>{const c=await window.jevDesktop.connection();const r=await fetch(c.url+'/api/'+route,{method:'POST',headers:{Authorization:'Bearer '+c.token,'Content-Type':'application/json'},body:JSON.stringify(body)});const value=await r.json();if(!r.ok||value.ok===false)throw new Error(JSON.stringify(value));return value;},{route,body});
const sample=()=>page.evaluate(()=>({state:window.__JEV_QA__.state(),metrics:window.__JEV_QA__.metrics()}));
const authoritative=()=>page.evaluate(async()=>{const c=await window.jevDesktop.connection();const r=await fetch(c.url+'/api/state',{headers:{Authorization:'Bearer '+c.token}});if(!r.ok)throw new Error('Cannot inspect prepared world');return r.json();});
const all=[];
try{
 const focusStarted=performance.now();
 while(!focusReady){
  if(focusError||focusMonitor.exitCode!==null||performance.now()-focusStarted>10000)throw new Error('Foreground diagnostic failed: '+focusError);
  await new Promise(resolve=>setTimeout(resolve,100));
 }
 await page.waitForSelector('#loading',{state:'detached',timeout:60000});
 await page.waitForFunction(()=>window.__JEV_QA__?.state()?.model?.loaded,null,{timeout:60000});
 await app.evaluate(({BrowserWindow})=>{const w=BrowserWindow.getAllWindows()[0];w.setContentSize(1920,1080);w.show();w.focus();});
 // Enter via the real start-menu control, then load each named fixture.
 const enter=page.getByRole('button',{name:'继续生活',exact:true});
 if(await enter.count())await enter.click();
 else {
   await page.getByRole('button',{name:'开始新生活',exact:true}).click();
   await page.getByRole('button',{name:'推开家门',exact:true}).click();
 }
 runs: for(const seed of seeds)for(const count of counts){
   const dir=path.join(out,`${count}-${seed}`);await mkdir(dir,{recursive:true});
   const report={count,seed,requestedMinutes:minutes,integritySha,diskReserveBytes:diskReserve,scope:'Packaged native runtime, real CPU NanoJev, 1x, 1920x1080 window. Portable extraction is tested separately.',quantile:'nearest rank ceil(p*n)-1',samples:[],electronResources:[],hostResources:[],playerCommands:[],errors:[],externalRequests:[],checks:[]};
   const startErrors=errors.length,startRequests=externalRequests.length;
   let completed=false;
   try{
     const beforeModel=(await sample()).state.model,callsBefore=beforeModel.calls,requestsBefore=beforeModel.requests;
     if(!Number.isInteger(requestsBefore))throw new Error('Runtime lacks dispatched-request accounting');
     await rpc('load',{slot:`performance-${count}-${seed}`});
     const prepared=await authoritative();
     report.prepared={world:prepared.id,time:prepared.time,population:prepared.people.length,stats:{...prepared.stats,seconds:undefined},paused:prepared.paused};
     if(prepared.time!==540||prepared.people.length!==count||!prepared.paused||prepared.stats.seconds.length||
        ['eligible','model','fallback','stale','errors','steps'].some(key=>prepared.stats[key]!==0)){
       throw new Error('Performance fixture contains prior gameplay; regenerate a fresh prepared world before measuring');
     }
     // Route autosaves into a working slot so the prepared fixture remains reusable.
     await rpc('save',{slot:`running-${count}-${seed}`,title:`运行中 ${count} 人 · ${seed}`});
     const warmupModelBase=prepared.stats.model;
     await command({op:'focus',value:true});await command({op:'pause',value:false});
     await page.waitForTimeout(1000);
     const warmupStarted=performance.now();report.warmupSnapshots=[];
     while(true){
       const {state:s}=await sample();
       report.warmupSnapshots.push({seconds:(performance.now()-warmupStarted)/1000,time:s.time,paused:s.paused,focused:s.focused,eligible:s.stats.eligible,adopted:s.stats.model,errors:s.stats.errors});
       if(!s.focused||s.paused)throw new Error('Warmup interrupted: native window lost focus or simulation paused');
       if(s.stats.model-warmupModelBase>=10&&s.model.calls-callsBefore>=10)break;
       if(performance.now()-warmupStarted>180000)throw new Error('Model warmup did not reach ten adopted choices in 180 seconds');
       await page.waitForTimeout(5000);
     }
     let initial=await sample();const started=performance.now(),startTime=initial.state.time,initialStats=structuredClone(initial.state.stats),initialCalls=initial.state.model.calls;
     report.initial={time:startTime,population:initial.state.people.length,stats:initialStats,model:initial.state.model,metrics:initial.metrics};
     let lastMinute=-1,lastTour=-180,sequence=0;
     while(true){
       const observed=await sample(),s=observed.state,p=s.people.find(p=>p.id==='player'),elapsed=s.time-startTime;
       report.samples.push({seconds:(performance.now()-started)/1000,simulationMinutes:elapsed,population:s.people.length,residents:s.people.filter(p=>p.presence==='resident'&&p.id!=='player').length,visitors:s.people.filter(p=>p.presence==='visitor').length,paused:s.paused,focused:s.focused,metrics:observed.metrics,stats:{...s.stats,seconds:undefined},memory:s.memory,model:{loaded:s.model.loaded,pending:s.model.pending,calls:s.model.calls,error:s.model.error}});
       if(elapsed>=minutes*60){completed=true;break;}
       if(performance.now()-started>(minutes*60+300)*1000)throw new Error('Simulation did not complete its requested real-time duration');
       if(!s.focused)throw new Error('Native window lost focus; do not silently count paused time');
       if(!s.model.loaded||s.model.error)throw new Error('Local model stopped: '+s.model.error);
       if(!p.action){
         const need=[['hunger','eat','fridge'],['bladder','toilet','toilet'],['energy','sleep','bed'],['hygiene','shower','shower'],['fun','read','shelf']].find(([key])=>p.needs[key]<35);
         let c;
         if(need){const h=s.households.find(h=>h.id===p.household),o=s.objects.find(o=>o.building===h.home&&o.kind===need[2]&&(need[1]!=='sleep'||o.assigned===p.id));if(o)c={op:'action',kind:need[1],target:o.id};}
         else if(elapsed-lastTour>=180){const points=[[0,12],[3,8],[-3,8],[0,2]];const [x,z]=points[sequence++%points.length];c={op:'walk',x,z};lastTour=elapsed;}
         if(c)report.playerCommands.push({time:s.time,command:c,result:await command(c)});
       }
       if(s.paused){
         report.playerCommands.push({time:s.time,command:{op:'pause',value:false},reason:'Resume after handling the player needs warning',result:await command({op:'pause',value:false})});
       }
       const minute=Math.floor(elapsed/60);
       if(minute!==lastMinute){
         lastMinute=minute;
         const diskFreeBytes=await diskFree();report.hostResources.push({minute,...hostSample(),diskFreeBytes});
         if(diskFreeBytes<diskReserve)throw new Error('Disk reserve fell below 512 MB; stopping to preserve reports and saves');
         report.electronResources.push({minute,processes:await app.evaluate(({app})=>app.getAppMetrics().map(p=>({pid:p.pid,creationTime:p.creationTime,type:p.type,memory:p.memory,cpu:p.cpu})))});
         console.log(JSON.stringify({count,seed,minute,model:s.stats.model-initialStats.model,eligible:s.stats.eligible-initialStats.eligible,errors:s.stats.errors-initialStats.errors,population:s.people.length,p95Frame:observed.metrics.p95_ms}));
         await writeFile(path.join(dir,'progress.json'),JSON.stringify(report,null,2));
       }
       await page.waitForTimeout(5000);
     }
     const final=await sample(),s=final.state;
     report.final={time:s.time,stats:s.stats,model:s.model,metrics:final.metrics,town:s.town,player:s.people.find(p=>p.id==='player')};
     report.realSeconds=(performance.now()-started)/1000;report.simulationMinutes=s.time-startTime;
     report.postWarmupDeltas={eligible:s.stats.eligible-initialStats.eligible,adopted:s.stats.model-initialStats.model,calls:s.model.calls-initialCalls,errors:s.stats.errors-initialStats.errors};
     // Adoption uses the whole session, retaining pending/cancelled opportunities.
     // A difference of cumulative M/E can exceed 1 across an in-flight boundary.
     report.coverageScope='Entire prepared session including warmup; inference timing and duration exclude warmup';
     report.eligible=s.stats.eligible;report.adopted=s.stats.model;
     report.calls=s.model.calls-callsBefore;report.requests=s.model.requests-requestsBefore;report.modelErrors=s.stats.errors;
     report.coverage=report.eligible?report.adopted/report.eligible:0;report.errorRate=report.requests?report.modelErrors/report.requests:0;
     report.errorDenominator='All requests dispatched to the owned worker during this prepared session, including pending, failed and timed-out requests';
     const times=s.stats.seconds.slice(initialStats.seconds.length);report.inference={samples:times.length,p50:quantile(times,.5),p95:quantile(times,.95),max:Math.max(0,...times)};
     report.frameP95=quantile(report.samples.map(r=>r.metrics.p95_ms),.95);
     report.checks=[{name:'30 real minutes at 1x',ok:completed&&report.simulationMinutes>=1800&&report.realSeconds>=1790},{name:'at least 100 eligible decisions',ok:report.eligible>=100},{name:'model adoption at least 70%',ok:report.coverage>=.7},{name:'model error rate no more than 10%',ok:report.errorRate<=.1},{name:'frame P95 <= 33.34 ms',ok:report.frameP95<=33.34},{name:'fixed adult player',ok:report.final.player.age===25&&report.final.player.stage==='adult'},{name:'resident/visitor capacities respected',ok:report.samples.every(r=>r.residents<=16&&r.visitors<=4)}];
     report.checks.push({name:'all owned processes below 10 GB with kernel budget enforced',ok:report.samples.every(r=>r.memory?.protected&&r.memory.peak_working_set_bytes<1e10&&r.memory.peak_private_bytes<1e10&&r.memory.kernel_commit_limit_bytes+r.memory.pre_assignment_private_bytes<=8e9&&!r.memory.reason)});
     await page.screenshot({path:path.join(dir,'final.png')});
     await rpc('save',{slot:`verified-${count}-${seed}`,title:`已验证 ${count} 人 · ${seed}`});
   }catch(e){
     report.failure=String(e);process.exitCode=1;
     report.lastWindowState=await app.evaluate(({BrowserWindow})=>BrowserWindow.getAllWindows().map(w=>({id:w.id,focused:w.isFocused(),visible:w.isVisible(),minimized:w.isMinimized()}))).catch(()=>null);
     report.lastPageState=await page.evaluate(()=>({focused:document.hasFocus(),visibility:document.visibilityState})).catch(()=>null);
     await page.screenshot({path:path.join(dir,'failure.png')}).catch(()=>{});
   }
   report.errors=errors.slice(startErrors);report.externalRequests=externalRequests.slice(startRequests);
   report.checks.push({name:'no renderer errors',ok:!report.errors.length},{name:'no external renderer requests',ok:!report.externalRequests.length});
   report.passed=!report.failure&&report.checks.every(c=>c.ok);if(!report.passed)process.exitCode=1;
   await writeFile(path.join(dir,'report.json'),JSON.stringify(report,null,2));all.push({count,seed,passed:report.passed,coverage:report.coverage,modelErrors:report.modelErrors,frameP95:report.frameP95,failure:report.failure});
   await writeFile(path.join(out,'summary.json'),JSON.stringify(all,null,2));console.log(JSON.stringify({finished:all.at(-1)}));
   if(!completed)break runs;
 }
}finally{
 recordEvent('harness-cleanup');
 try{await app.close();}
 finally{
  focusMonitor.stdin.end();
  const outcome=await focusClosed;
  recordEvent('focus-monitor-exited',{...outcome,error:focusError||outcome.error||null});
  if(outcome.code!==0||focusError)process.exitCode=1;
 }
}
