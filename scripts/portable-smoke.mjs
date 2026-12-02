/** Launch the actual self-extracting portable EXE in a Chinese/space path. */
import {chromium} from 'playwright-core';
import {spawn} from 'node:child_process';
import {mkdir,writeFile,readFile,readdir,link,unlink,stat,statfs} from 'node:fs/promises';
import net from 'node:net';
import path from 'node:path';
import asar from '@electron/asar';
const root=path.resolve(import.meta.dirname,'..');
const pkg=JSON.parse(await readFile(path.join(root,'package.json'),'utf8'));
const versionArgument=process.argv.find(value=>value.startsWith('--version='));
const version=versionArgument?versionArgument.slice('--version='.length):pkg.version;
const embeddingArgument=process.argv.find(value=>value.startsWith('--expect-embedding='));
const expectedEmbedding=embeddingArgument?embeddingArgument.slice('--expect-embedding='.length):null;
const checkRepeatLaunch=process.argv.includes('--check-repeat-launch');
if(!/^\d+\.\d+\.\d+$/.test(version))throw new Error('Use an explicit numeric release version');
const runtimePackage=JSON.parse(asar.extractFile(path.join(root,'dist/win-unpacked/resources/app.asar'),'package.json').toString('utf8'));
if(runtimePackage.version!==version)throw new Error('The preserved runtime used to size this test does not match the requested portable version');
const outArgument=process.argv.find(value=>value.startsWith('--out='));
const out=path.resolve(root,outArgument?outArgument.slice(6):`docs/evaluations/portable-中文 路径-${version}`);
if(!out.startsWith(root+path.sep))throw new Error('Test output must remain in this project');
if(await stat(path.join(out,'report.json')).catch(error=>{if(error.code==='ENOENT')return null;throw error;}))throw new Error('Use a fresh output directory to preserve prior evidence');
// Keep extraction and all test outputs in this project.
const scratchArgument=process.argv.find(value=>value.startsWith('--scratch='));
const scratch=scratchArgument?path.resolve(scratchArgument.slice('--scratch='.length)):path.join(root,`.cache/portable-${version}`);
if(!scratch.startsWith(root+path.sep))throw new Error('Extraction must remain in this project');
await mkdir(out,{recursive:true});await mkdir(scratch,{recursive:true});
const availableDisk=async()=>{const volume=await statfs(scratch,{bigint:true});return Number(volume.bavail*volume.bsize);};
const diskBeforeBytes=await availableDisk();
const original=path.join(root,`dist/JEV-NPC-Portable-${version}-x64.exe`),exe=path.join(out,'潮汐里 便携版.exe');
const portableBytes=(await stat(original)).size;
async function treeBytes(dir){
 let total=0;
 for(const entry of await readdir(dir,{withFileTypes:true})){
  const file=path.join(dir,entry.name);
  if(entry.isDirectory())total+=await treeBytes(file);
  else if(entry.isFile())total+=(await stat(file)).size;
  else throw new Error('Unexpected linked resource in the extraction size calculation');
 }
 return total;
}
const unpackedBytes=await treeBytes(path.join(root,'dist/win-unpacked'));
// Pinned portable + useZip uses APP_DIR_64 and NSIS File /r directly. Keep an
// extra EXE-sized safety margin after observed volume-space fluctuations; it is
// NOT a claim that this branch stages a ZIP. The alternate 7z branch needs two
// expanded copies. Never assume that NTFS compression will reduce peak space.
const unpackedCopies=pkg.build.portable.useZip===true?1:2,diskReserveBytes=512_000_000;
const concurrentLaunches=checkRepeatLaunch?2:1;
const requiredDiskBytes=Math.ceil((portableBytes+unpackedBytes*unpackedCopies*concurrentLaunches)*1.05)+diskReserveBytes;
const diskBudget={runtimeVersion:runtimePackage.version,sourceVersion:pkg.version,portableBytes,unpackedBytes,unpackedCopies,concurrentLaunches,additionalHeadroomBytes:portableBytes,filesystemOverheadPercent:5,diskReserveBytes,requiredDiskBytes};
if(diskBeforeBytes<requiredDiskBytes){
 const failure={scope:'Portable test preflight only; no executable launched',version,diskBeforeBytes,...diskBudget,failure:'Insufficient disk for the complete runtime and conservative validation reserve',checks:[]};
 await writeFile(path.join(out,'report.json'),JSON.stringify(failure,null,2));
 throw new Error(failure.failure);
}
if(process.argv.includes('--preflight-only')){
 await writeFile(path.join(out,'preflight.json'),JSON.stringify({scope:'Disk estimate only; no executable launched',version,diskBeforeBytes,...diskBudget},null,2));
 console.log(JSON.stringify({diskBeforeBytes,...diskBudget}));process.exit(0);
}
await link(original,exe);
const port=await new Promise(resolve=>{const server=net.createServer();server.listen(0,'127.0.0.1',()=>{const n=server.address().port;server.close(()=>resolve(n));});});
const env={...process.env,PATH:'C:\\Windows\\System32;C:\\Windows',TEMP:scratch,TMP:scratch,PYTHONNOUSERSITE:'1'};
for(const key of ['ELECTRON_RUN_AS_NODE','PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','VIRTUAL_ENV','CONDA_PREFIX','TYPESAFE_API_KEY','ANTHROPIC_API_KEY','OPENAI_API_KEY'])delete env[key];
const start=performance.now(),child=spawn(exe,['--remote-debugging-port='+port,'--remote-debugging-address=127.0.0.1'],{cwd:out,env,windowsHide:true,stdio:'ignore'});
const monitorPath=path.join(out,'complete-process-memory.json');
const memoryMonitor=spawn(path.join(root,'.venv/Scripts/python.exe'),['-X','utf8',path.join(root,'scripts/monitor-owned-memory.py'),'--pid',String(child.pid),'--out',monitorPath],{cwd:root,windowsHide:true,stdio:'ignore'});
const monitorDone=new Promise(resolve=>{memoryMonitor.once('exit',resolve);memoryMonitor.once('error',()=>resolve(-1));});
const report={scope:'Actual portable wrapper; native Windows, restricted PATH, Chinese and space-containing path',version,expectedEmbedding,temporaryDirectory:scratch,diskBeforeBytes,diskBudget,checks:[],errors:[],externalRequests:[],portableBytes};
let browser,page,exited=false;child.on('exit',()=>exited=true);child.on('error',e=>report.errors.push(String(e)));
const check=(name,ok,detail)=>{report.checks.push({name,ok,detail});if(!ok)throw new Error(name);};
async function verifyRepeatLaunch(){
  const extractionDirectories=async()=>{
    const found=[];
    for(const entry of await readdir(scratch,{withFileTypes:true})){
      if(!entry.isDirectory())continue;
      const candidate=path.join(scratch,entry.name,'app');
      if(await stat(candidate).catch(e=>{if(e.code==='ENOENT')return null;throw e;}))found.push(candidate);
    }
    return found;
  };
  const initialDirectories=await extractionDirectories();
  check('first portable launch uses one private extraction directory',initialDirectories.length===1,initialDirectories);
  const firstDirectory=initialDirectories[0],modelFile=path.join(firstDirectory,'resources/models/nanojev/best.safetensors');
  const originalModel=await stat(modelFile,{bigint:true});
  const wasPaused=await page.evaluate(()=>window.__JEV_QA__.state().paused);
  await page.evaluate(()=>window.__JEV_QA__.command({op:'pause',value:true}));
  const before=await page.evaluate(()=>window.__JEV_QA__.state());
  const second=spawn(exe,[],{cwd:out,env,windowsHide:true,stdio:'ignore'});
  const secondStarted=performance.now();
  let ended=false,exitCode=null,launchError=null;
  second.once('exit',code=>{ended=true;exitCode=code;});
  second.once('error',error=>{ended=true;launchError=String(error);});
  const secondMemoryFile=path.join(out,'second-launch-memory.json');
  const sampler=spawn(path.join(root,'.venv/Scripts/python.exe'),['-B',path.join(root,'scripts/monitor-owned-memory.py'),
    '--pid',String(second.pid),'--out',secondMemoryFile],{cwd:root,windowsHide:true,stdio:'ignore'});
  const sampled=new Promise(resolve=>{sampler.once('exit',resolve);sampler.once('error',()=>resolve(-1));});
  const observed=new Set(initialDirectories);
  report.secondLaunch={firstDirectory,firstModelFileId:originalModel.ino.toString(),observedDirectories:[]};
  try{
    while(!ended){
      if(performance.now()-secondStarted>180000)throw new Error('Repeated portable launch did not return within 180 seconds');
      if(await availableDisk()<diskReserveBytes)throw new Error('Disk reserve exhausted during second extraction');
      for(const dir of await extractionDirectories())observed.add(dir);
      const current=await stat(modelFile,{bigint:true});
      if(current.ino!==originalModel.ino||current.dev!==originalModel.dev||current.size!==originalModel.size)
        throw new Error('A second launch changed the first running instance\'s model file');
      await new Promise(resolve=>setTimeout(resolve,250));
    }
    report.secondLaunch.exitCode=exitCode;
    report.secondLaunch.error=launchError;
    report.secondLaunch.seconds=(performance.now()-secondStarted)/1000;
    report.secondLaunch.observedDirectories=[...observed];
    check('duplicate portable launch exits normally',exitCode===0&&!launchError,report.secondLaunch);
    check('repeated launches use separate extraction directories',observed.size===2,[...observed]);
    const after=await page.evaluate(()=>window.__JEV_QA__.state());
    check('active town and original worker survive repeated launch',after.id===before.id&&after.paused&&after.model.loaded&&
      !after.model.error&&after.stats.errors===before.stats.errors&&
      before.memory.processes.every(process=>after.memory.processes.some(other=>other.pid===process.pid)));
    check('first extraction remains intact after duplicate cleanup',(await stat(modelFile,{bigint:true})).ino===originalModel.ino);
    await page.screenshot({path:path.join(out,'portable-second-launch.png')});
  }finally{
    if(!ended){
      report.secondLaunch.forcedCleanup=true;
      await new Promise(resolve=>spawn('C:\\Windows\\System32\\taskkill.exe',['/PID',String(second.pid),'/T','/F'],
        {windowsHide:true,stdio:'ignore'}).once('exit',resolve));
    }
    const samplerCode=await sampled;
    if(samplerCode!==0)throw new Error('Second-launch process memory monitor failed');
    const memory=JSON.parse(await readFile(secondMemoryFile,'utf8'));
    report.secondLaunch.memory={peakWorkingSetBytes:memory.peak_working_set_bytes,peakPrivateBytes:memory.peak_private_bytes,samples:memory.samples.length};
  }
  if(!wasPaused)await page.evaluate(()=>window.__JEV_QA__.command({op:'pause',value:false}));
}
try{
  let endpoint;
  while(performance.now()-start<180000){
    const freeBytes=await availableDisk();
    if(freeBytes<diskReserveBytes){
      report.diskStoppedBytes=freeBytes;report.forcedCleanup=true;
      if(!exited)child.kill(); // Only this test's still-owned portable launcher.
      throw new Error('Extraction stopped before free disk fell below the test reserve');
    }
    try{const r=await fetch('http://127.0.0.1:'+port+'/json/version');if(r.ok){endpoint=(await r.json()).webSocketDebuggerUrl;break;}}catch{}
    if(exited)throw new Error('Portable process ended before opening its window');
    await new Promise(r=>setTimeout(r,250));
  }
  if(!endpoint)throw new Error('Portable extraction/startup exceeded 180 seconds');
  browser=await chromium.connectOverCDP(endpoint);const context=browser.contexts()[0];
  page=context.pages()[0]||await context.waitForEvent('page',{timeout:90000});
  page.on('pageerror',e=>report.errors.push(e.message));
  page.on('request',r=>{if(!r.url().startsWith('http://127.0.0.1:')&&!r.url().startsWith('data:'))report.externalRequests.push(r.url());});
  await page.waitForSelector('#loading',{state:'detached',timeout:60000});
  await page.waitForFunction(()=>window.__JEV_QA__?.state()?.model?.loaded,null,{timeout:60000});
  report.readyMs=performance.now()-start;
  await page.getByRole('button',{name:'开始新生活',exact:true}).click();
  await page.locator('input[name="name"]').fill('云间来客');await page.getByRole('button',{name:'推开家门',exact:true}).click();
  await page.waitForFunction(()=>window.__JEV_QA__.state().stats.model>=3,null,{timeout:60000});
  const initial=await page.evaluate(()=>window.__JEV_QA__.state());
  await page.keyboard.down('s');await page.waitForTimeout(800);await page.keyboard.up('s');await page.waitForTimeout(250);
  const after=await page.evaluate(()=>window.__JEV_QA__.state());
  report.memory=after.memory;
  check('whole game memory budget enforced below 10 GB',after.memory?.protected&&after.memory.peak_working_set_bytes<1e10&&after.memory.peak_private_bytes<1e10&&after.memory.kernel_commit_limit_bytes+after.memory.pre_assignment_private_bytes<=8e9,after.memory);
  const a=initial.people.find(p=>p.id==='player'),b=after.people.find(p=>p.id==='player');
  check('player moves in portable app',Math.hypot(a.x-b.x,a.z-b.z)>.5);
  check('actual local NanoJev',after.stats.model>=3&&after.stats.errors===0,after.stats);
  if(expectedEmbedding)check('portable worker uses expected embedding storage',after.model.embedding_storage===expectedEmbedding&&after.model.precision==='fp32',after.model);
  if(checkRepeatLaunch)await verifyRepeatLaunch();
  await page.getByRole('button',{name:'居民',exact:true}).click();
  await page.locator('[data-do="person"][data-id="n1"]').click();
  await page.locator('[data-do="decisions"][data-actor="n1"]').click();
  const modelDecision=page.locator('.decision-heading').filter({has:page.locator('.decision-source.model')}).first();
  await modelDecision.waitFor();if(await modelDecision.getAttribute('aria-expanded')!=='true')await modelDecision.click();
  check('portable decision history and actual scores visible',await page.locator('.decision-detail').innerText().then(t=>t.includes('状态解读')&&t.includes('候选与选择')&&t.includes('%')));
  await page.screenshot({path:path.join(out,'portable-decision.png')});
  await page.getByRole('button',{name:'关闭面板',exact:true}).click();
  const directory=await page.evaluate(async()=>{const c=await window.jevDesktop.connection();return c.dataDir;});
  check('portable data remains beside executable',directory===path.join(out,'JEV-NPC-data'),directory);
  await page.locator('[data-do="panel"][data-panel="settings"]').click();
  await page.locator('#memory-usage').scrollIntoViewIfNeeded();
  check('portable memory usage and recovery guidance visible',(await page.locator('#memory-usage').innerText()).includes('/ 10 GB'));
  await page.screenshot({path:path.join(out,'portable-memory.png')});
  await page.getByRole('button',{name:'关闭面板',exact:true}).click();
  await page.getByRole('button',{name:'存档',exact:true}).click();await page.getByRole('button',{name:'保存当前小镇',exact:true}).click();
  await page.getByRole('button',{name:'进入小镇',exact:true}).first().click();
  await page.waitForFunction(()=>window.__JEV_QA__.state().paused);
  const restored=await page.evaluate(()=>window.__JEV_QA__.state());
  check('save/load retains this town and Chinese player name',restored.id===after.id&&restored.people.find(p=>p.id==='player').name==='云间来客');
  await page.screenshot({path:path.join(out,'portable-window.png')});
  check('no external renderer requests',report.externalRequests.length===0);
  check('no renderer errors',report.errors.length===0);
  await page.evaluate(()=>window.jevDesktop.quit()).catch(()=>{});
}catch(e){
  report.failure=String(e);process.exitCode=1;
  if(page){
    report.lastState=await page.evaluate(()=>{const s=window.__JEV_QA__?.state();return s?{time:s.time,paused:s.paused,focused:s.focused,documentFocused:document.hasFocus(),visibility:document.visibilityState,model:s.model,stats:s.stats}:null;}).catch(()=>null);
    await page.screenshot({path:path.join(out,'failure.png')}).catch(()=>{});
  }
}
finally{
  if(page&&!page.isClosed())await page.evaluate(()=>window.jevDesktop?.quit()).catch(()=>{});
  if(browser)await browser.close().catch(()=>{});
  for(let i=0;i<45&&!exited;i++)await new Promise(r=>setTimeout(r,1000));
  if(!exited){report.forcedCleanup=true;await new Promise(resolve=>spawn('C:\\Windows\\System32\\taskkill.exe',['/PID',String(child.pid),'/T','/F'],{windowsHide:true,stdio:'ignore'}).once('exit',resolve));}
  report.wrapperExited=exited;report.seconds=(performance.now()-start)/1000;
  const monitorExit=await monitorDone;
  if(monitorExit===0){
    const memory=JSON.parse(await readFile(monitorPath,'utf8'));
    report.completeProcessMemory={peakWorkingSetBytes:memory.peak_working_set_bytes,peakPrivateBytes:memory.peak_private_bytes,samples:memory.samples.length};
    const ok=memory.samples.length>10&&memory.peak_working_set_bytes<1e10&&memory.peak_private_bytes<1e10;
    report.checks.push({name:'portable extraction and entire process tree stay below 10 GB',ok});if(!ok)process.exitCode=1;
    if(checkRepeatLaunch){
      const second=report.secondLaunch?.memory;
      const combined=second?{workingSetUpperBound:memory.peak_working_set_bytes+second.peakWorkingSetBytes,
        privateUpperBound:memory.peak_private_bytes+second.peakPrivateBytes,
        scope:'Conservative sum of each separately sampled process tree peak, not a claimed simultaneous measured peak'}:null;
      report.repeatLaunchMemoryBound=combined;
      const repeatOk=second?.samples>10&&combined.workingSetUpperBound<1e10&&combined.privateUpperBound<1e10;
      report.checks.push({name:'both launches together stay below 10 GB',ok:!!repeatOk});if(!repeatOk)process.exitCode=1;
    }
  }else{report.failure=report.failure||'Complete-process memory monitor failed';process.exitCode=1;}
  await writeFile(path.join(out,'report.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
  await unlink(exe); // Test-owned hard link only; the distribution EXE is retained.
}
