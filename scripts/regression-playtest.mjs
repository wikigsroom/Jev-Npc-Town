/** Native window input, focus, resolution and actual-model replay validation. */
import {_electron as electron} from 'playwright-core';
import {mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..');
const outputArgument=process.argv.find(value=>value.startsWith('--out='));
const out=path.join(root,outputArgument?outputArgument.slice('--out='.length):'docs/evaluations/regression-window-0.5');await mkdir(out,{recursive:true});
const env={...process.env};delete env.ELECTRON_RUN_AS_NODE;
const packaged=process.argv.includes('--packaged');
if(packaged){env.PATH='C:\\Windows\\System32;C:\\Windows';env.PORTABLE_EXECUTABLE_DIR=out;env.PYTHONNOUSERSITE='1';for(const key of ['PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','VIRTUAL_ENV','CONDA_PREFIX','TYPESAFE_API_KEY','ANTHROPIC_API_KEY','OPENAI_API_KEY'])delete env[key];}
const app=await electron.launch({...(packaged?{executablePath:path.join(root,'dist/win-unpacked/JEV-NPC.exe')}:{}),args:packaged?[]:[root],cwd:packaged?out:root,env,timeout:60000});
const report={packaged,checks:[],errors:[],inputLatencyMs:[],inputTiming:[],quantile:'nearest rank ceil(p*n)-1',inputMetric:'keydown API invocation to authoritative position observed by renderer; includes automation/polling latency'};let page;
function check(name,ok,detail){report.checks.push({name,ok,detail});if(!ok)throw new Error(name+' '+JSON.stringify(detail));}
try{
 page=await app.firstWindow();page.on('pageerror',e=>report.errors.push(e.message));
 await page.waitForSelector('#loading',{state:'detached',timeout:60000});
 await page.getByRole('button',{name:'开始新生活',exact:true}).click({timeout:60000});
 await page.locator('input[name="name"]').fill('回声');await page.getByRole('button',{name:'推开家门',exact:true}).click();
 await page.waitForFunction(()=>window.__JEV_QA__?.state()?.has_game);
 const rpc=(route,body)=>page.evaluate(async({route,body})=>{const c=await window.jevDesktop.connection();const r=await fetch(c.url+'/api/'+route,{method:'POST',headers:{Authorization:'Bearer '+c.token,'Content-Type':'application/json'},body:JSON.stringify(body)});return r.json();},{route,body});
 const command=c=>page.evaluate(c=>window.__JEV_QA__.command(c),c);
 const authoritative=()=>page.evaluate(async()=>{const c=await window.jevDesktop.connection();const r=await fetch(c.url+'/api/state',{headers:{Authorization:'Bearer '+c.token}});return r.json();});
 await rpc('replay',{start:true});
 await command({op:'walk',x:0,z:12});
 await page.waitForFunction(()=>{const p=window.__JEV_QA__.state().people.find(p=>p.id==='player');return Math.hypot(p.x,p.z-12)<.7;},null,{timeout:60000});
 await command({op:'cancel'});
 for(let i=0;i<100;i++){
   const p=await page.evaluate(()=>window.__JEV_QA__.state().people.find(p=>p.id==='player'));
   const key=i%2?'a':'d',start=performance.now();await page.keyboard.down(key);const dispatched=performance.now();
   await page.waitForFunction(({x,z})=>{const p=window.__JEV_QA__.state().people.find(p=>p.id==='player');return Math.hypot(p.x-x,p.z-z)>.03;},{x:p.x,z:p.z},{polling:'raf',timeout:2000});
   const observed=performance.now();report.inputLatencyMs.push(observed-start);report.inputTiming.push({dispatchMs:dispatched-start,observeMs:observed-dispatched});await page.keyboard.up(key);await page.waitForTimeout(160);
 }
  const before=(await authoritative()).time;
 report.nativeBeforeMinimize=await app.evaluate(({BrowserWindow})=>{const w=BrowserWindow.getAllWindows()[0];const value={focused:w.isFocused(),minimized:w.isMinimized(),visible:w.isVisible(),minimizable:w.isMinimizable()};w.minimize();return value;});await page.waitForTimeout(700);
 report.nativeAfterMinimize=await app.evaluate(({BrowserWindow})=>{const w=BrowserWindow.getAllWindows()[0];return {focused:w.isFocused(),minimized:w.isMinimized(),visible:w.isVisible()};});
 // A minimized renderer throttles polling, so cached UI snapshots may lag.
 // Read the simulation itself and wait for the actual native focus event.
 let paused=await authoritative();
 for(let i=0;i<30&&(!paused.paused||paused.focused);i++){await page.waitForTimeout(100);paused=await authoritative();}
 await page.waitForTimeout(800);
 const later=await authoritative();check('minimized window freezes world',paused.paused&&!paused.focused&&later.time===paused.time,{before,paused:{time:paused.time,paused:paused.paused,focused:paused.focused},after:{time:later.time,paused:later.paused,focused:later.focused}});
 await app.evaluate(({BrowserWindow})=>{const w=BrowserWindow.getAllWindows()[0];w.restore();w.focus();});await page.waitForTimeout(400);
 check('restore waits for explicit resume',(await authoritative()).paused);
 await command({op:'pause',value:false});
 await page.getByRole('button',{name:'设置',exact:true}).click();await page.getByRole('button',{name:'130%',exact:true}).click();
 for(const [width,height] of [[1280,720],[1920,1080]]){
   await app.evaluate(({BrowserWindow},{width,height})=>BrowserWindow.getAllWindows()[0].setContentSize(width,height),{width,height});await page.waitForTimeout(500);
   await page.screenshot({path:path.join(out,`settings-${width}-130.png`)});
   const bounds=await page.locator('.drawer').boundingBox();check('drawer visible '+width,bounds.x>=0&&bounds.y>=0&&bounds.x+bounds.width<=width+1&&bounds.y+bounds.height<=height+1,bounds);
 }
 await page.getByRole('button',{name:'100%',exact:true}).click();await page.getByRole('button',{name:'关闭面板',exact:true}).click();
 const saved=await rpc('replay',{start:false});report.replay=saved.saved;
 const final=await page.evaluate(()=>({state:window.__JEV_QA__.state(),metrics:window.__JEV_QA__.metrics()}));report.stats=final.state.stats;report.metrics=final.metrics;
 check('real model used during recorded gameplay',final.state.stats.model>=3,final.state.stats);
 check('no renderer errors',report.errors.length===0,report.errors);
 await page.screenshot({path:path.join(out,'live-1920.png')});
}catch(e){report.failure=String(e);process.exitCode=1;if(page){
 report.lastState=await page.evaluate(()=>{const s=window.__JEV_QA__?.state();return s?{time:s.time,paused:s.paused,focused:s.focused,model:s.model,stats:s.stats}:null;}).catch(()=>null);
 await page.screenshot({path:path.join(out,'failure.png')}).catch(()=>{});
}}
finally{report.inputLatencyMs.sort((a,b)=>a-b);report.inputP95=report.inputLatencyMs[Math.max(0,Math.ceil(report.inputLatencyMs.length*.95)-1)];report.inputTargetMet=report.inputLatencyMs.length===100&&report.inputP95<=100;await writeFile(path.join(out,'report.json'),JSON.stringify(report,null,2));console.log(JSON.stringify({checks:report.checks,errors:report.errors,stats:report.stats,metrics:report.metrics,inputP95:report.inputP95,inputTargetMet:report.inputTargetMet,operations:report.replay?.operations,failure:report.failure}));await app.close();}
