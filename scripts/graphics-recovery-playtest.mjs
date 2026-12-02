/** Real WebGL context loss in a native window; never just dispatch synthetic events. */
import {_electron as electron} from 'playwright-core';
import {mkdir,readFile,stat,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import path from 'node:path';

const root=path.resolve(import.meta.dirname,'..');
const arg=(name,fallback)=>process.argv.find(value=>value.startsWith('--'+name+'='))?.slice(name.length+3)??fallback;
const out=path.resolve(root,arg('out','docs/evaluations/graphics-recovery-0.6-before'));
const packaged=process.argv.includes('--packaged');
const expectedEmbedding=arg('expect-embedding',null);
if(!out.startsWith(root+path.sep))throw new Error('Evidence must remain inside JEV-NPC');
if(await stat(path.join(out,'report.json')).catch(e=>{if(e.code==='ENOENT')return null;throw e;}))throw new Error('Use fresh evidence outputs');
await mkdir(out,{recursive:true});
const env={...process.env,PYTHONNOUSERSITE:'1'};
for(const key of ['ELECTRON_RUN_AS_NODE','PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','VIRTUAL_ENV','CONDA_PREFIX','TYPESAFE_API_KEY','ANTHROPIC_API_KEY','OPENAI_API_KEY'])delete env[key];
if(packaged){env.PATH='C:\\Windows\\System32;C:\\Windows';env.PORTABLE_EXECUTABLE_DIR=out;}
const report={scope:'Actual native Electron and local CPU JEV. WEBGL_lose_context extension simulates a driver context loss, not host OOM or a physical GPU reset.',packaged,checks:[],errors:[],externalRequests:[],cycles:[],source:{}};
report.expectedEmbedding=expectedEmbedding;
for(const file of ['package.json','frontend/main.ts','frontend/ui.ts','frontend/scene.ts','desktop/integrity.json','backend/model_process.py','inference/nanojev.py'])report.source[file]=createHash('sha256').update(await readFile(path.join(root,file))).digest('hex');
const launchOptions={...(packaged?{executablePath:path.join(root,'dist/win-unpacked/JEV-NPC.exe')}:{}),args:packaged?[]:[root,'--dev-data='+path.relative(root,path.join(out,'data'))],cwd:packaged?out:root,env,timeout:90000};
let app=await electron.launch(launchOptions);
let page;
const check=(name,ok,detail)=>{report.checks.push({name,ok,detail});if(!ok)throw new Error(name);};
const sample=()=>page.evaluate(()=>({state:window.__JEV_QA__.state(),metrics:window.__JEV_QA__.metrics()}));
const restore=()=>page.evaluate(()=>{if(window.__graphicsProbe?.gl.isContextLost())window.__graphicsProbe.extension.restoreContext();});
try{
 page=await app.firstWindow({timeout:90000});
 page.on('pageerror',error=>report.errors.push(error.message));
 page.on('request',r=>{if(!r.url().startsWith('http://127.0.0.1:')&&!r.url().startsWith('data:')&&!r.url().startsWith('blob:'))report.externalRequests.push(r.url());});
 await page.waitForSelector('#loading',{state:'detached',timeout:60000});
 await page.waitForFunction(()=>window.__JEV_QA__?.state()?.model.loaded,null,{timeout:60000});
 await page.getByRole('button',{name:'开始新生活',exact:true}).click();
 await page.locator('input[name="name"]').fill('归来的旅人');
 await page.getByRole('button',{name:'推开家门',exact:true}).click();
 await page.waitForFunction(()=>window.__JEV_QA__.state().stats.model>=3,null,{timeout:90000});
 report.before=await sample();
 check('actual local JEV runs before loss',report.before.state.model.provider==='local-nanojev'&&report.before.state.stats.errors===0);
 if(expectedEmbedding)check('actual worker uses the expected embedding storage',report.before.state.model.embedding_storage===expectedEmbedding,report.before.state.model);
 await page.evaluate(()=>{
   const canvas=document.querySelector('#world'),gl=canvas.getContext('webgl2'),extension=gl.getExtension('WEBGL_lose_context');
   if(!extension)throw new Error('Required context-loss extension unavailable');
   const probe=window.__graphicsProbe={gl,extension,events:[]};
   for(const type of ['webglcontextlost','webglcontextrestored'])canvas.addEventListener(type,()=>probe.events.push({type,time:performance.now(),lost:gl.isContextLost()}));
 });
 await page.screenshot({path:path.join(out,'before.png')});
 for(let cycle=0;cycle<3;cycle++){
   const record={cycle};report.cycles.push(record);
   await page.keyboard.down('d');
   await page.evaluate(()=>window.__graphicsProbe.extension.loseContext());
   await page.waitForFunction(()=>window.__graphicsProbe.gl.isContextLost()&&window.__JEV_QA__.state().paused,null,{timeout:10000});
   await page.keyboard.up('d');
   const frozen=await sample();record.frozen={time:frozen.state.time,player:frozen.state.people.find(p=>p.id==='player'),memory:frozen.state.memory};
   if(cycle===0)await page.screenshot({path:path.join(out,'lost.png')});
   // Exercise the player's normal resume shortcut while the graphics are unavailable.
   await page.evaluate(()=>document.activeElement?.blur());
   await page.keyboard.press('Space');
   await page.keyboard.press('e');
   await page.waitForTimeout(600);
   const attempted=await sample();record.resumeAttempt={time:attempted.state.time,paused:attempted.state.paused};
   check('loss blocks blind resume '+cycle,attempted.state.paused&&attempted.state.time===frozen.state.time,record.resumeAttempt);
   check('lost picture has a persistent recovery explanation '+cycle,await page.locator('#graphics-recovery').isVisible());
   const rejection=await page.evaluate(async()=>{try{await window.__JEV_QA__.command({op:'pause',value:false});return null;}catch(error){return error.message;}});
   check('command boundary rejects blind resume '+cycle,typeof rejection==='string'&&rejection.includes('画面尚未恢复'),rejection);
   await restore();
   await page.waitForFunction(()=>!window.__graphicsProbe.gl.isContextLost()&&window.__graphicsProbe.events.filter(e=>e.type==='webglcontextrestored').length>=1,null,{timeout:15000});
   await page.waitForTimeout(700);
   const recovered=await sample();record.recovered={time:recovered.state.time,paused:recovered.state.paused,metrics:recovered.metrics,memory:recovered.state.memory};
   check('restoration preserves world and explicit pause '+cycle,recovered.state.id===report.before.state.id&&recovered.state.paused&&recovered.state.time===frozen.state.time);
   check('recovery explanation clears after restoration '+cycle,!(await page.locator('#graphics-recovery').isVisible()));
   const p=recovered.state.people.find(p=>p.id==='player');
   check('no movement remains held after restoration '+cycle,p.x===record.frozen.player.x&&p.z===record.frozen.player.z);
   check('geometry and texture counts stay bounded '+cycle,recovered.metrics.geometries===report.before.metrics.geometries&&recovered.metrics.textures===report.before.metrics.textures,record.recovered.metrics);
   await page.locator('[data-do="pause"]').click();
   await page.waitForFunction(()=>!window.__JEV_QA__.state().paused,null,{timeout:5000});
   await page.waitForTimeout(500);
   record.resumed=await sample();
   const resumed=record.resumed.state.people.find(p=>p.id==='player');
   check('resume advances time without stale movement '+cycle,record.resumed.state.time>frozen.state.time&&Math.hypot(resumed.x-p.x,resumed.z-p.z)<.01);
 }
 const prior=(await sample()).state.stats.model;
 await page.waitForFunction(prior=>window.__JEV_QA__.state().stats.model>prior,prior,{timeout:90000});
 report.final=await sample();
 report.events=await page.evaluate(()=>window.__graphicsProbe.events);
 check('local JEV continues after recovery',report.final.state.stats.errors===0&&report.final.state.model.loaded);
 check('whole game remains below 10 GB',report.final.state.memory.protected&&report.final.state.memory.peak_working_set_bytes<1e10&&report.final.state.memory.peak_private_bytes<1e10,report.final.state.memory);
 check('no renderer errors',!report.errors.length,report.errors);
 check('no external renderer requests',!report.externalRequests.length);
 await page.screenshot({path:path.join(out,'restored.png')});
 await page.evaluate(()=>window.__graphicsProbe.extension.loseContext());
 await page.waitForFunction(()=>window.__graphicsProbe.gl.isContextLost()&&window.__JEV_QA__.state().paused,null,{timeout:10000});
 const saved=(await sample()).state;report.exitWhileLost={world:saved.id,time:saved.time,player:saved.people.find(p=>p.id==='player')};
 await Promise.all([app.waitForEvent('close',{timeout:30000}),page.locator('#graphics-recovery [data-do="quit"]').click()]);
 check('save and exit works while graphics remain lost',true);
 app=await electron.launch(launchOptions);
 page=await app.firstWindow({timeout:90000});
 page.on('pageerror',error=>report.errors.push(error.message));
 await page.waitForSelector('#loading',{state:'detached',timeout:60000});
 await page.waitForFunction(()=>window.__JEV_QA__?.state()?.model.loaded,null,{timeout:60000});
 await page.getByRole('button',{name:'继续生活',exact:true}).click();
 await page.waitForFunction(()=>window.__JEV_QA__.state().has_game);
 await page.locator('[data-do="pause"]').waitFor({state:'visible'});
 report.reopened=await sample();
 const reloaded=report.reopened.state,player=reloaded.people.find(p=>p.id==='player');
 check('reopening restores the exact paused town',reloaded.id===saved.id&&reloaded.time===saved.time&&reloaded.paused);
 if(expectedEmbedding)check('restarted worker keeps the expected embedding storage',reloaded.model.embedding_storage===expectedEmbedding,reloaded.model);
 check('player identity and position survive loss exit',player.name===report.exitWhileLost.player.name&&player.x===report.exitWhileLost.player.x&&player.z===report.exitWhileLost.player.z);
 check('reopened town renders without a stale recovery dialog',!(await page.locator('#graphics-recovery').isVisible())&&report.reopened.metrics.avatars===report.before.metrics.avatars);
 check('reopened town exposes the normal pause control',await page.locator('[data-do="pause"]').getAttribute('aria-label')==='继续');
 check('no renderer errors after reopening',!report.errors.length,report.errors);
 await page.screenshot({path:path.join(out,'reopened.png')});
}catch(error){report.failure=String(error);process.exitCode=1;await page?.screenshot({path:path.join(out,'failure.png')}).catch(()=>{});}
finally{
 await restore().catch(()=>{});
 await app.close();
 report.passed=!report.failure&&report.checks.every(c=>c.ok);
 await writeFile(path.join(out,'report.json'),JSON.stringify(report,null,2));
 console.log(JSON.stringify({passed:report.passed,checks:report.checks.map(({name,ok})=>({name,ok})),failure:report.failure,output:out}));
}
