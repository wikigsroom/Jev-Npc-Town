import {_electron as electron} from 'playwright-core';
import {mkdir,writeFile,stat} from 'node:fs/promises';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..'),out=path.join(root,'docs/evaluations/packaged-initial');await mkdir(out,{recursive:true});
const exe=path.join(root,'dist/win-unpacked/JEV-NPC.exe');
const env={...process.env,PATH:'C:\\Windows\\System32;C:\\Windows',PORTABLE_EXECUTABLE_DIR:out,PYTHONNOUSERSITE:'1'};
for(const key of ['ELECTRON_RUN_AS_NODE','PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','VIRTUAL_ENV','CONDA_PREFIX','TYPESAFE_API_KEY','ANTHROPIC_API_KEY','OPENAI_API_KEY'])delete env[key];
const start=performance.now(),errors=[],requests=[];
const app=await electron.launch({executablePath:exe,args:[],cwd:out,env,timeout:90000});let page;
try{
  page=await app.firstWindow({timeout:90000});page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(!r.url().startsWith('http://127.0.0.1:')&&!r.url().startsWith('data:'))requests.push(r.url());});
  await page.waitForSelector('#loading',{state:'detached',timeout:60000});
  await page.waitForFunction(()=>window.__JEV_QA__?.state()?.model?.loaded,null,{timeout:60000});
  const ready=performance.now()-start;
  await page.getByRole('button',{name:'开始新生活',exact:true}).click();
  await page.locator('input[name="name"]').fill('本机旅人');await page.getByRole('button',{name:'推开家门',exact:true}).click();
  await page.waitForFunction(()=>window.__JEV_QA__.state().stats.model>=3,null,{timeout:60000});
  await page.screenshot({path:path.join(out,'native-packaged.png')});
  const s=await page.evaluate(()=>window.__JEV_QA__.state());
  await page.getByRole('button',{name:'存档',exact:true}).click();await page.getByRole('button',{name:'保存当前小镇',exact:true}).click();
  const report={time:new Date().toISOString(),executable:exe,executableBytes:(await stat(exe)).size,
    readyMs:ready,restrictedPATH:env.PATH,externalRequests:requests,errors,model:s.model,stats:s.stats,
    scope:'Self-contained unpacked Electron build. Not yet the portable wrapper or final long-run acceptance.'};
  await writeFile(path.join(out,'report.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
}catch(error){console.error(String(error));process.exitCode=1;if(page){await page.screenshot({path:path.join(out,'failure.png')}).catch(()=>{});await writeFile(path.join(out,'failure-state.json'),JSON.stringify(await page.evaluate(()=>window.__JEV_QA__?.state()),null,2)).catch(()=>{});}}
finally{await app.close();}
