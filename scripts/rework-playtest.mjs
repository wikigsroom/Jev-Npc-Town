/** Native own-app visual review and real local JEV decision-journal checks. */
import {_electron as electron} from 'playwright-core';
import {mkdir,writeFile,readFile,stat} from 'node:fs/promises';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..');
const packaged=process.argv.includes('--packaged');
const version=JSON.parse(await readFile(path.join(root,'package.json'),'utf8')).version;
const outArgument=process.argv.find(value=>value.startsWith('--out='));
const out=path.resolve(root,outArgument?outArgument.slice(6):'docs/evaluations/'+(packaged?'rework-release-':'rework-')+version);
if(!out.startsWith(root+path.sep))throw new Error('Test output must remain in this project');
if(await stat(path.join(out,'report.json')).catch(error=>{if(error.code==='ENOENT')return null;throw error;}))throw new Error('Use a fresh output directory to preserve prior evidence');
await mkdir(out,{recursive:true});
const env={...process.env};delete env.ELECTRON_RUN_AS_NODE;
if(packaged){env.PATH='C:\\Windows\\System32;C:\\Windows';env.PORTABLE_EXECUTABLE_DIR=out;env.PYTHONNOUSERSITE='1';for(const key of ['PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','VIRTUAL_ENV','CONDA_PREFIX','TYPESAFE_API_KEY','ANTHROPIC_API_KEY','OPENAI_API_KEY'])delete env[key];}
const app=await electron.launch({...(packaged?{executablePath:path.join(root,'dist/win-unpacked/JEV-NPC.exe')}:{}),args:packaged?[]:[root],cwd:root,env,timeout:60000});
const report={scope:'Native development app, real local CPU model; visual captures and decision transparency. Not portable or long-duration acceptance.',checks:[],errors:[],warnings:[],external:[]};
if(packaged)report.scope='Final native unpacked release, restricted PATH and no cloud keys, actual local CPU JEV. Includes lawful prepared 21-person age fixture for visual review.';
let page;
function check(name,ok,detail){report.checks.push({name,ok,detail});if(!ok)throw new Error(name+' '+JSON.stringify(detail));}
try{
 page=await app.firstWindow({timeout:60000});
 page.on('pageerror',e=>report.errors.push(e.message));
 page.on('console',m=>{if(['error','warning'].includes(m.type()))report.warnings.push(m.text());});
 page.on('request',r=>{if(!/^(http:\/\/127\.0\.0\.1:|data:|blob:)/.test(r.url()))report.external.push(r.url());});
 await page.waitForSelector('#loading',{state:'detached',timeout:60000});
 await page.screenshot({path:path.join(out,'01-menu.png')});
 await page.getByRole('button',{name:'开始新生活',exact:true}).click({timeout:60000});
 await page.locator('input[name="name"]').fill('旧城旅人');
 await page.getByRole('button',{name:'推开家门',exact:true}).click();
 await page.waitForFunction(()=>window.__JEV_QA__?.state()?.has_game);
 const command=c=>page.evaluate(c=>window.__JEV_QA__.command(c),c);
 const state=()=>page.evaluate(()=>window.__JEV_QA__.state());
 const rpc=(route,body)=>page.evaluate(async({route,body})=>{const c=await window.jevDesktop.connection();const r=await fetch(c.url+'/api/'+route,{...(body?{method:'POST',body:JSON.stringify(body)}:{}),headers:{Authorization:'Bearer '+c.token,'Content-Type':'application/json'}});if(!r.ok)throw new Error(await r.text());return r.json();},{route,body});
 await page.waitForTimeout(1200);await page.screenshot({path:path.join(out,'02-home.png')});
 console.log('Native new art loaded; 01-menu and 02-home captured.');
 await page.mouse.move(600,450);await page.mouse.wheel(0,1400);await page.waitForTimeout(1500);
 await page.locator('[data-do="panel"][data-panel="settings"]').click();
 const overview=page.locator('[data-do="overview"]');if(await overview.count())await overview.click();
 await page.getByRole('button',{name:'关闭面板',exact:true}).click();
 await page.screenshot({path:path.join(out,'03-town.png')});
 await page.getByRole('button',{name:'居民',exact:true}).click();
 await page.locator('[data-do="person"][data-id="n1"]').click();
 await page.locator('[data-do="focus-person"]').click();
 await page.getByRole('button',{name:'关闭面板',exact:true}).click();
 await page.mouse.move(600,450);await page.mouse.wheel(0,-1900);await page.waitForTimeout(1200);
 await page.screenshot({path:path.join(out,'04-resident.png')});
 // Capture the short-lived notice when this resident chooses, before waiting
 // for the other seven residents. Long work actions need not make new choices.
 const bubble=page.locator('.thought-bubble[data-actor="n1"]:is([data-status="selected"],[data-status="walking"],[data-status="executing"])');
 await bubble.waitFor({state:'visible',timeout:60000});
 const bubbleId=await bubble.getAttribute('data-id');await bubble.click();
 await page.waitForFunction(id=>document.querySelector('.decision-entry.expanded .decision-heading')?.getAttribute('data-id')===id,bubbleId);
 const bubbleRecord=(await rpc('decisions?actor=n1&decision='+encodeURIComponent(bubbleId))).records[0];
 check('head bubble opens its exact real-model record',bubbleRecord?.source==='model'&&!!bubbleRecord.model_result,{id:bubbleId,source:bubbleRecord?.source});
 await page.screenshot({path:path.join(out,'06-bubble-detail.png')});
 await page.getByRole('button',{name:'关闭面板',exact:true}).click();
 await page.waitForFunction(()=>window.__JEV_QA__.state().stats.model>=8,null,{timeout:120000});
 let s=await state();check('real local model active',s.model.loaded&&s.stats.model>=8,{model:s.model,stats:s.stats});
 let history=await rpc('decisions?actor=n1');
 const model=history.records.find(r=>r.source==='model'&&r.model_result?.probabilities?.length);
 check('immutable actual model record exists',!!model,history.records.map(r=>({id:r.id,status:r.status,source:r.source})));
 check('scores match candidate IDs',model.model_result.candidate_ids.length===model.candidates.length&&Math.abs(model.model_result.probabilities.reduce((a,b)=>a+b,0)-1)<.001,model.model_result);
 await page.getByRole('button',{name:'居民',exact:true}).click();
 await page.locator('[data-do="person"][data-id="n1"]').click();
 await page.locator('[data-do="decisions"][data-actor="n1"]').click();
 await page.locator('.decision-heading').first().waitFor();
 const entry=page.locator('.decision-heading').filter({has:page.locator('.decision-source.model')}).first();
 if(await entry.getAttribute('aria-expanded')!=='true')await entry.click();
 await page.screenshot({path:path.join(out,'05-decision.png')});
 check('facts disclosure visible',await page.locator('.decision-detail').innerText().then(t=>t.includes('状态解读')&&t.includes('候选与选择')&&t.includes('当时带入的记忆')));
 const recordId=await page.locator('.decision-entry.expanded .decision-heading').getAttribute('data-id');
 const shown=await rpc('decisions?actor=n1&decision='+encodeURIComponent(recordId));
 const recordedFacts=JSON.stringify(shown.records[0].facts);
 await page.locator('.decision-detail details summary').click();
 check('raw actual input displayed',await page.locator('.decision-detail pre').nth(1).innerText()===shown.records[0].context);
 const timing=shown.records[0].model_result;
 check('actual queue and inference timings recorded and displayed',Number.isFinite(timing.queue_seconds)&&timing.queue_seconds>=0&&timing.round_trip_seconds>=timing.seconds&&await page.locator('.decision-detail details').innerText().then(t=>t.includes('排队')&&t.includes('请求往返')),{queue:timing.queue_seconds,inference:timing.seconds,roundTrip:timing.round_trip_seconds});
 const save='decision-review-'+Date.now();await rpc('save',{slot:save,title:version+' 决策透明度验证'});
 await page.getByRole('button',{name:'关闭面板',exact:true}).click();
 const after=await rpc('decisions?actor=n1&decision='+encodeURIComponent(recordId));
 check('past factual input unchanged during live updates',JSON.stringify(after.records[0].facts)===recordedFacts);
 await page.getByRole('button',{name:'居民',exact:true}).click();
 await page.locator('[data-do="person"][data-id="n1"]').click();
 await page.locator('[data-do="decisions"][data-actor="n1"]').click();
 await command({op:'pause',value:true});await command({op:'manage_house',household:'house1'});
 await command({op:'cancel',actor:'n1'});await command({op:'action',actor:'n1',kind:'wait'});
 const future=(await rpc('decisions?actor=n1')).records[0].id;
 await page.locator('.decision-heading[data-id="'+future+'"]').waitFor();
 await rpc('load',{slot:save});await page.waitForTimeout(600);
 await page.locator('.decision-heading[data-id="'+future+'"]').waitFor({state:'detached'});
 check('same-world rollback removes future UI records',!(await rpc('decisions?actor=n1&decision='+encodeURIComponent(future))).records.length);
 const loaded=await rpc('decisions?actor=n1&decision='+encodeURIComponent(recordId));
 check('saved past decision restored',loaded.records.length===1&&JSON.stringify(loaded.records[0].facts)===recordedFacts);
 const other=await rpc('decisions?actor=n2');check('NPC history isolation',other.records.every(r=>r.actor==='n2'));
 await page.getByRole('button',{name:'关闭面板',exact:true}).click();
 await page.getByRole('button',{name:'居民',exact:true}).click();
 await page.locator('[data-do="person"][data-id="n2"]').click();
 await page.locator('[data-do="focus-person"]').click();
 await page.getByRole('button',{name:'关闭面板',exact:true}).click();
 await page.waitForTimeout(600);await page.screenshot({path:path.join(out,'07-resident-two.png')});
 report.metrics=await page.evaluate(()=>window.__JEV_QA__.metrics());report.stats=(await state()).stats;report.memory=(await state()).memory;
 check('no renderer errors',!report.errors.length,report.errors);
 check('no external renderer requests',!report.external.length,report.external);
 if(packaged){
  await rpc('load',{slot:'performance-21-2301'});await page.waitForTimeout(1000);
  const gallery=await state();
  for(const stage of ['infant','toddler','child','teen','adult','elder']){
   const person=gallery.people.find(p=>p.stage===stage&&p.id!=='player');if(!person)throw new Error('Missing stage '+stage);
   await page.getByRole('button',{name:'居民',exact:true}).click();await page.locator('[data-do="person"][data-id="'+person.id+'"]').click();
   await page.locator('[data-do="focus-person"]').click();await page.getByRole('button',{name:'关闭面板',exact:true}).click();
   await page.waitForTimeout(800);await page.screenshot({path:path.join(out,'age-'+stage+'.png')});
  }
  report.galleryPeople=gallery.people.map(p=>({id:p.id,stage:p.stage,appearance:p.appearance}));
  await page.mouse.move(600,450);await page.mouse.wheel(0,1600);await page.waitForTimeout(500);
  await page.screenshot({path:path.join(out,'21-residents.png')});
 }
}catch(error){report.failure=String(error);process.exitCode=1;if(page)await page.screenshot({path:path.join(out,'failure.png')}).catch(()=>{});}
finally{await writeFile(path.join(out,'report.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));await app.close();}
