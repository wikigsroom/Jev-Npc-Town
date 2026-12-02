/** Capture the shipped native app using normal player controls and real JEV. */
import {_electron as electron} from 'playwright-core';
import {mkdir,readFile,stat,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import path from 'node:path';

const root=path.resolve(import.meta.dirname,'..');
const version=JSON.parse(await readFile(path.join(root,'package.json'),'utf8')).version;
const revision=process.argv.find(arg=>arg.startsWith('--revision='))?.slice(11)||'';
if(revision&&!/^[a-z0-9-]+$/.test(revision))throw new Error('Use a simple revision label');
const captureVersion=version+(revision?'-'+revision:'');
const output=path.join(root,'docs/screenshots',captureVersion);
const session=path.join(root,'.cache/readme-capture-'+captureVersion);
if(await stat(path.join(output,'capture.json')).catch(()=>null))throw new Error('Keep existing captures; choose a new release directory');
await mkdir(output,{recursive:true});await mkdir(session,{recursive:true});
const env={...process.env,PATH:'C:\\Windows\\System32;C:\\Windows',PORTABLE_EXECUTABLE_DIR:session,PYTHONNOUSERSITE:'1'};
for(const key of ['ELECTRON_RUN_AS_NODE','PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','VIRTUAL_ENV','CONDA_PREFIX','OPENAI_API_KEY','ANTHROPIC_API_KEY','TYPESAFE_API_KEY'])delete env[key];
const report={version,scope:'Unedited current packaged-window screenshots; new ordinary town, actual local CPU NanoJev, no prepared life events or replacement UI.',
  integritySha256:createHash('sha256').update(await readFile(path.join(root,'desktop/integrity.json'))).digest('hex'),
  images:[],errors:[],checks:[]};
let app,page;
const check=(name,ok)=>{report.checks.push({name,ok});if(!ok)throw new Error(name);};
async function shot(file,caption){
  await page.mouse.move(12,870);await page.waitForTimeout(450);
  await page.screenshot({path:path.join(output,file)});
  const bytes=await readFile(path.join(output,file));
  report.images.push({file,caption,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')});
  console.log('Captured '+file);
}
const closePanel=()=>page.getByRole('button',{name:'关闭面板',exact:true}).click();
try{
  app=await electron.launch({executablePath:path.join(root,'dist/win-unpacked/JEV-NPC.exe'),args:[],cwd:session,env,timeout:90000});
  page=await app.firstWindow({timeout:90000});
  page.on('pageerror',error=>report.errors.push(error.message));
  await app.evaluate(({BrowserWindow})=>BrowserWindow.getAllWindows()[0].setContentSize(1600,900));
  await page.waitForSelector('#loading',{state:'detached',timeout:60000});
  await page.waitForFunction(()=>window.__JEV_QA__?.state()?.model.loaded,null,{timeout:90000});
  await page.getByRole('button',{name:'开始新生活',exact:true}).click();
  await page.locator('input[name="name"]').fill('旧城旅人');
  await page.getByRole('button',{name:'推开家门',exact:true}).click();
  await page.waitForFunction(()=>window.__JEV_QA__.state().stats.model>=3,null,{timeout:90000});
  await shot('player-home.png','玩家的新家；正常新建小镇与真实人物模型。');
  await page.locator('[data-do="panel"][data-panel="settings"]').click();
  await page.locator('[data-do="overview"]').click();await closePanel();
  await page.mouse.move(750,420);await page.mouse.wheel(0,95);
  await shot('town-overview.png','查看全镇：住宅、公共建筑与港口环境。');
  await page.getByRole('button',{name:'居民',exact:true}).click();
  await page.locator('[data-do="person"][data-id="n1"]').click();
  await page.locator('[data-do="decisions"][data-actor="n1"]').click();
  const decision=page.locator('.decision-heading').filter({has:page.locator('.decision-source.model')}).first();
  await decision.waitFor({timeout:30000});
  if(await decision.getAttribute('aria-expanded')!=='true')await decision.click();
  check('actual decision details',await page.locator('.decision-detail').innerText().then(t=>t.includes('候选与选择')&&t.includes('状态解读')));
  await shot('npc-decisions.png','NPC 时序决策与当时状态；来自实际本地模型。');
  await page.locator('.decision-detail h3').filter({hasText:'候选与选择'}).evaluate(el=>el.scrollIntoView({block:'start'}));
  await shot('npc-scores.png','本次合法候选与 JEV 的实际评分。');
  await closePanel();
  await page.getByRole('button',{name:'居民',exact:true}).click();
  await page.locator('[data-do="person"][data-id="n3"]').click();
  await page.locator('[data-do="family"][data-id="n3"]').click();
  await page.locator('.family-profile[data-person="n3"] .family-current').waitFor();
  await shot('family-tree.png','开局居民的亲子档案；并非自然繁衍长测的截图。');
  await closePanel();await page.keyboard.press('f');
  await page.locator('[data-do="panel"][data-panel="build"]').click();
  await shot('home-furnishing.png','住宅布置与可选家具，布置时暂停小镇。');
  await closePanel();
  await page.locator('[data-do="panel"][data-panel="settings"]').click();
  await page.locator('#memory-usage').scrollIntoViewIfNeeded();
  await shot('local-engine.png','本地生活引擎、全游戏内存统计和恢复入口。');
  const state=await page.evaluate(()=>window.__JEV_QA__.state());
  report.model=state.model;report.stats=state.stats;
  report.memory={workingSetPeak:state.memory.peak_working_set_bytes,privatePeak:state.memory.peak_private_bytes,commitLimit:state.memory.commit_budget_bytes};
  check('real JEV and original embedding storage',state.model.provider==='local-nanojev'&&state.model.embedding_storage==='float16'&&state.stats.errors===0);
  check('whole-game memory under 10 GB',state.memory.protected&&report.memory.workingSetPeak<1e10&&report.memory.privatePeak<1e10);
  check('no renderer error',report.errors.length===0);
}catch(error){report.failure=String(error);process.exitCode=1;}
finally{
  await app?.close().catch(()=>{});
  report.passed=!report.failure&&report.checks.every(check=>check.ok);
  await writeFile(path.join(output,'capture.json'),JSON.stringify(report,null,2));
  console.log(JSON.stringify(report));
}
