/** Native, isolated genealogy UI checks with the real local CPU model. */
import {_electron as electron} from 'playwright-core';
import {mkdir,writeFile,readFile,stat} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import path from 'node:path';

const root=path.resolve(import.meta.dirname,'..');
const packaged=process.argv.includes('--packaged');
const argument=process.argv.find(value=>value.startsWith('--out='));
const out=path.resolve(root,argument?.slice(6)||'docs/evaluations/family-window-0.6');
if(!out.startsWith(root+path.sep))throw new Error('Output must remain in project');
if(await stat(path.join(out,'report.json')).catch(e=>{if(e.code==='ENOENT')return null;throw e;}))throw new Error('Use fresh evidence output');
await mkdir(out,{recursive:true});
const fixture=JSON.parse(await readFile(path.join(out,'fixture.json'),'utf8'));
const report={scope:'Native source Electron app with real local CPU JEV and declared prepared family fixture. Not a packaged release or natural-lifecycle acceptance.',fixture,checks:[],errors:[],external:[],source:{}};
if(packaged){
  report.scope='Native frozen runtime with restricted PATH, real local CPU JEV and declared family fixture. Not the portable wrapper or natural-lifecycle acceptance.';
  report.integritySha256=createHash('sha256').update(await readFile(path.join(root,'desktop/integrity.json'))).digest('hex');
}
for(const file of ['backend/profiles.py','backend/service.py','backend/life.py','frontend/api.ts','frontend/family-ui.ts','frontend/ui.ts','frontend/types.ts','frontend/main.ts','frontend/style.css','desktop/main.cjs','scripts/family-playtest.mjs']){
  report.source[file]=createHash('sha256').update(await readFile(path.join(root,file))).digest('hex');
}
const env={...process.env,HF_HUB_OFFLINE:'1',TRANSFORMERS_OFFLINE:'1'};delete env.ELECTRON_RUN_AS_NODE;
for(const key of ['TYPESAFE_API_KEY','ANTHROPIC_API_KEY','OPENAI_API_KEY'])delete env[key];
if(packaged){
  env.PATH='C:\\Windows\\System32;C:\\Windows';env.PORTABLE_EXECUTABLE_DIR=out;env.PYTHONNOUSERSITE='1';
  for(const key of ['PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','VIRTUAL_ENV','CONDA_PREFIX'])delete env[key];
}
let app,page;
function check(name,ok,detail){report.checks.push({name,ok,detail});if(!ok)throw new Error(name+' '+JSON.stringify(detail));}
try{
  app=await electron.launch({...(packaged?{executablePath:path.join(root,'dist/win-unpacked/JEV-NPC.exe')}:{}),args:packaged?[]:[root,'--dev-data='+path.join(out,'data')],cwd:packaged?out:root,env,timeout:60000});
  page=await app.firstWindow({timeout:60000});page.on('pageerror',e=>report.errors.push(e.message));
  page.on('request',r=>{if(!/^(http:\/\/127\.0\.0\.1:|data:|blob:)/.test(r.url()))report.external.push(r.url());});
  await page.waitForSelector('#loading',{state:'detached',timeout:60000});
  await page.waitForFunction(()=>window.__JEV_QA__?.state()?.model.loaded,null,{timeout:90000});
  const rpc=(route,body)=>page.evaluate(async({route,body})=>{
    const c=await window.jevDesktop.connection();
    const r=await fetch(c.url+'/api/'+route,{...(body===undefined?{}:{method:'POST',body:JSON.stringify(body)}),headers:{Authorization:'Bearer '+c.token,'Content-Type':'application/json'}});
    if(!r.ok)throw new Error(await r.text());return r.json();
  },{route,body});
  const command=c=>page.evaluate(c=>window.__JEV_QA__.command(c),c);
  await page.getByRole('button',{name:'我的小镇',exact:true}).click();
  await page.locator('[data-do="load"][data-slot="genealogy"]').click();
  await page.waitForFunction(id=>window.__JEV_QA__?.state()?.id===id,fixture.world);
  const paused=await rpc('state');check('fixture opens paused with actual model ready',paused.paused&&paused.model.loaded,{world:paused.id,model:paused.model});
  await page.getByRole('button',{name:'居民',exact:true}).click();
  check('historical roster renders at most six people',await page.locator('.archive-person').count()===6);
  await page.locator('[data-do="archive-page"][data-value="1"]').click();
  check('historical roster remaining page accessible',await page.locator('.archive-person').count()===1);
  await page.getByRole('button',{name:'关闭面板',exact:true}).click();
  const family=async id=>{
    await page.getByRole('button',{name:'居民',exact:true}).click();
    await page.locator('[data-do="person"][data-id="'+id+'"]').click();
    await page.locator('[data-do="family"][data-id="'+id+'"]').click();
    await page.locator('.family-profile[data-person="'+id+'"] .family-current').waitFor();
  };
  await family('n4');
  check('parent branch is explicit',await page.locator('.parents [data-id="n3"]').count()===1&&await page.locator('.parents [data-id="n5"]').count()===0);
  const care=page.locator('[data-do="family-tab"][data-value="care"]');await care.focus();await page.keyboard.press('Space');
  await page.locator('.family-care-list [data-id="n5"]').waitFor();
  check('keyboard activates guardian tab without unpausing',(await rpc('state')).paused&&await care.getAttribute('aria-pressed')==='true');
  await page.screenshot({path:path.join(out,'01-guardian.png')});
  await page.locator('[data-do="family-tab"][data-value="kin"]').click();
  await page.locator('.parents [data-id="n3"]').click();await page.locator('.family-profile[data-person="n3"] .family-current').waitFor();
  check('three children per page',await page.locator('.descendants .family-node').count()===3);
  await page.screenshot({path:path.join(out,'02-family.png')});
  await page.locator('[data-do="family-page"][data-kind="children"][data-value="1"]').click();
  await page.locator('.descendants [data-id="far-child-3"]').waitFor();
  check('remaining children accessible',await page.locator('.descendants .family-node').count()===2);
  await page.locator('.descendants [data-id="far-child-3"]').click();await page.locator('.family-profile[data-person="far-child-3"] .family-current').waitFor();
  check('outside person has archive, no physical-location action',await page.locator('.family-current').textContent().then(t=>t.includes('镇外生活'))&&await page.locator('.family-profile [data-do="person"]').count()===0);
  await page.locator('.parents [data-id="n3"]').click();await page.locator('.family-profile[data-person="n3"] .family-current').waitFor();
  await page.locator('.parents [data-id="n6"]').click();await page.locator('.family-profile[data-person="n6"] .family-current').waitFor();
  check('deceased ancestor remains clickable with children',await page.locator('.family-current').textContent().then(t=>t.includes('已离世'))&&await page.locator('.descendants [data-id="n3"]').count()===1);
  await page.screenshot({path:path.join(out,'03-memorial.png')});
  await page.locator('.family-partners [data-id="grandfather"]').click();await page.locator('.family-profile[data-person="grandfather"] .family-current').waitFor();
  check('survivor retains historical partner',await page.locator('.family-partners [data-id="n6"]').textContent().then(t=>t.includes('曾经的伴侣')));
  await page.locator('.descendants [data-id="n3"]').click();await page.locator('.family-profile[data-person="n3"] .family-current').waitFor();
  await page.locator('[data-do="family-tab"][data-value="life"]').click();
  let events=[],latest=true;
  while(true){
    const keys=await page.locator('[data-milestone]').evaluateAll(nodes=>nodes.map(n=>n.dataset.milestone));
    check('bounded history page '+events.length,keys.length<=12,keys.length);events.push(...keys);
    const older=page.getByRole('button',{name:'更早记录 →',exact:true});
    if(await older.isDisabled())break;
    const first=keys[0];await older.click();await page.waitForFunction(first=>document.querySelector('[data-milestone]')?.getAttribute('data-milestone')!==first,first);latest=false;
  }
  check('all milestones retrieved once',!latest&&events.length===31&&new Set(events).size===31,events);
  await page.getByRole('button',{name:'回到最新记录',exact:true}).click();await page.locator('[data-milestone="fixture-30"]').waitFor();
  check('return to latest replaces old page',await page.locator('[data-milestone]').count()===12);
  const frozen=await rpc('state');
  for(const key of ['people','archive','stats','time','events'])check('browsing leaves '+key+' unchanged',JSON.stringify(frozen[key])===JSON.stringify(paused[key]));
  for(const [width,height] of [[1000,700],[1280,720]]){
    await app.evaluate(({BrowserWindow},{width,height})=>BrowserWindow.getAllWindows()[0].setContentSize(width,height),{width,height});
    await page.evaluate(()=>document.documentElement.style.setProperty('--text-scale','1.3'));
    await page.locator('[data-do="family-tab"][data-value="kin"]').click();
    const layout=await page.locator('.drawer').evaluate(el=>({x:el.getBoundingClientRect().x,y:el.getBoundingClientRect().y,right:el.getBoundingClientRect().right,bottom:el.getBoundingClientRect().bottom,overflow:el.querySelector('.drawer-body').scrollWidth-el.querySelector('.drawer-body').clientWidth}));
    check('130 percent family fits '+width,layout.x>=0&&layout.y>=0&&layout.right<=width+1&&layout.bottom<=height+1&&layout.overflow<=1,layout);
    await page.screenshot({path:path.join(out,'family-'+width+'-130.png')});
  }
  await page.evaluate(()=>document.documentElement.style.setProperty('--text-scale','1'));
  const focused=page.locator('[data-do="family-tab"][data-value="life"]');await focused.focus();
  await page.waitForTimeout(2500);
  check('poll preserves keyboard focus',await focused.evaluate(el=>el===document.activeElement));
  await rpc('load',{slot:'alternate'});
  await page.waitForFunction(()=>document.querySelector('.family-current strong')?.textContent==='另一位陈舟');
  check('world switch replaces retained genealogy',await page.locator('.parents [data-id="n6"]').count()===0&&await page.locator('.descendants .family-node').count()===1);
  await rpc('load',{slot:'genealogy'});await page.waitForFunction(()=>document.querySelector('.family-current strong')?.textContent==='陈舟');
  await page.locator('.parents [data-id="n6"]').waitFor();
  let started,release;
  const captured=new Promise(resolve=>started=resolve),released=new Promise(resolve=>release=resolve);
  let held=false;
  const delayed=async route=>{
    if(new URL(route.request().url()).searchParams.get('actor')==='n6'&&!held){
      held=true;const response=await route.fetch();started();await released;await route.fulfill({response}).catch(()=>{});
    }else await route.continue();
  };
  await page.route('**/api/person?**',delayed);
  await page.locator('.parents [data-id="n6"]').click();await Promise.race([captured,new Promise((_,reject)=>setTimeout(()=>reject(new Error('Delayed profile request was not captured')),8000))]);
  const alternate=await rpc('load',{slot:'alternate'});release();
  await page.waitForFunction(()=>document.querySelector('.family-profile[data-person="n6"] .family-current small')?.textContent?.includes('镇内生活'));
  check('late old-world response cannot resurrect archived state',await page.locator('.family-profile[data-person="n6"] .family-current.family-memorial').count()===0,{load:alternate});
  await page.unroute('**/api/person?**',delayed);
  await rpc('load',{slot:'genealogy'});await page.waitForFunction(()=>document.querySelector('.family-profile[data-person="n6"] .family-current small')?.textContent?.includes('已离世'));
  await page.locator('.descendants [data-id="n3"]').click();await page.locator('.family-profile[data-person="n3"] .family-current').waitFor();
  let failOnce=true;
  const temporaryError=async route=>{if(failOnce){failOnce=false;await route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({error:'本地档案暂时不可读，请重试'})});}else await route.continue();};
  await page.route('**/api/person?**',temporaryError);
  await page.getByRole('button',{name:'重新读取',exact:true}).waitFor({timeout:8000});
  check('temporary read failure preserves visible profile',await page.locator('.family-profile[data-person="n3"] .family-current').count()===1);
  await page.getByRole('button',{name:'重新读取',exact:true}).click();
  await page.getByRole('button',{name:'重新读取',exact:true}).waitFor({state:'detached'});
  await page.unroute('**/api/person?**',temporaryError);
  const cdp=await page.context().newCDPSession(page);await cdp.send('HeapProfiler.collectGarbage');
  report.heapBefore=(await cdp.send('Runtime.getHeapUsage')).usedSize;
  report.memoryBefore=(await rpc('state')).memory;
  for(let i=0;i<24;i++){
    await page.locator('.parents [data-id="n6"]').click();await page.locator('.family-profile[data-person="n6"] .family-current').waitFor();
    await page.locator('.descendants [data-id="n3"]').click();await page.locator('.family-profile[data-person="n3"] .family-current').waitFor();
    check('family nodes bounded cycle '+i,await page.locator('.family-profile .family-node').count()<=10);
  }
  await page.keyboard.press('Escape');await page.locator('.drawer').waitFor({state:'detached'});
  await cdp.send('HeapProfiler.collectGarbage');report.heapAfter=(await cdp.send('Runtime.getHeapUsage')).usedSize;await cdp.detach();
  check('archive cycling does not retain growing JS heap',report.heapAfter-report.heapBefore<32_000_000,{before:report.heapBefore,after:report.heapAfter});
  await page.getByRole('button',{name:'居民',exact:true}).click();
  await page.locator('[data-do="person"][data-id="grandfather"]').click();
  await page.locator('[data-do="focus-person"][data-id="grandfather"]').waitFor();
  await command({op:'pause',value:false});
  await page.waitForFunction(()=>document.querySelector('.family-profile[data-person="grandfather"] .family-current small')?.textContent?.includes('已离世'),null,{timeout:60000});
  check('live death converts open person sheet to the same historical person',await page.locator('.drawer h2').textContent()==='陈伯');
  await page.screenshot({path:path.join(out,'04-live-memorial.png')});
  await page.waitForFunction(()=>window.__JEV_QA__.state().stats.model>=2,null,{timeout:90000});
  await command({op:'pause',value:true});const end=await rpc('state');report.memory=end.memory;report.stats=end.stats;
  check('actual local model decisions and zero model errors',end.stats.model>=2&&end.stats.errors===0,end.stats);
  check('whole owned game remains below 10GB',end.memory.peak_working_set_bytes<10_000_000_000&&end.memory.peak_private_bytes<10_000_000_000,end.memory);
  check('no renderer errors or external requests',report.errors.length===0&&report.external.length===0,{errors:report.errors,external:report.external});
}catch(error){report.failure=String(error);process.exitCode=1;if(page)await page.screenshot({path:path.join(out,'failure.png')}).catch(()=>{});}
finally{
  if(app)await app.close().catch(e=>{report.closeFailure=String(e);process.exitCode=1;});
  await writeFile(path.join(out,'report.json'),JSON.stringify(report,null,2));
  console.log(JSON.stringify({checks:report.checks.length,failed:report.checks.filter(c=>!c.ok),failure:report.failure,closeFailure:report.closeFailure,memory:report.memory,heapBefore:report.heapBefore,heapAfter:report.heapAfter}));
}
