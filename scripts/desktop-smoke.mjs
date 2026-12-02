/** Test the actual native Electron app when the product UI-control runtime is unavailable. */
import {_electron as electron} from 'playwright-core';
import {mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const folder=path.join(root,'docs/evaluations/screenshots-v2');await mkdir(folder,{recursive:true});
const env={...process.env};delete env.ELECTRON_RUN_AS_NODE;
const app=await electron.launch({args:[root],cwd:root,env,timeout:60000});
const errors=[],consoleMessages=[],requests=[];
let page;
try{
  page=await app.firstWindow({timeout:60000});
  page.on('pageerror',e=>errors.push(e.message));
  page.on('console',msg=>{if(msg.type()==='error'||msg.type()==='warning')consoleMessages.push(msg.text());});
  page.on('requestfailed',req=>requests.push({url:req.url().replace(/#.*/,''),failure:req.failure()?.errorText}));
  await page.waitForSelector('#loading',{state:'detached',timeout:60000});
  await page.screenshot({path:path.join(folder,'desktop-menu.png')});
  await page.getByRole('button',{name:'开始新生活',exact:true}).waitFor({state:'visible'});
  await page.getByRole('button',{name:'开始新生活',exact:true}).click({timeout:60000});
  await page.locator('input[name="name"]').fill('远舟');
  await page.getByRole('button',{name:'推开家门',exact:true}).click();
  await page.locator('.topbar').waitFor({state:'visible',timeout:15000});
  await page.waitForFunction(()=>window.__JEV_QA__?.state()?.has_game===true);
  await page.screenshot({path:path.join(folder,'desktop-home.png')});
  const before=await page.evaluate(()=>window.__JEV_QA__.state().people.find(p=>p.id==='player'));
  await page.keyboard.down('s');await new Promise(r=>setTimeout(r,1200));await page.keyboard.up('s');
  const after=await page.evaluate(()=>window.__JEV_QA__.state().people.find(p=>p.id==='player'));
  await page.getByRole('button',{name:'成长',exact:true}).click();
  await page.screenshot({path:path.join(folder,'desktop-growth.png')});
  await page.getByRole('button',{name:'关闭面板',exact:true}).click();
  await page.getByRole('button',{name:'居民',exact:true}).click();
  await page.screenshot({path:path.join(folder,'desktop-community.png')});
  await page.getByRole('button',{name:'关闭面板',exact:true}).click();
  await page.getByRole('button',{name:'布置',exact:true}).click();
  await page.screenshot({path:path.join(folder,'desktop-furniture.png')});
  await page.getByRole('button',{name:'关闭面板',exact:true}).click();
  await page.getByRole('button',{name:'存档',exact:true}).click();
  await page.getByRole('button',{name:'保存当前小镇',exact:true}).click();
  await page.getByRole('button',{name:'关闭面板',exact:true}).click();
  await new Promise(r=>setTimeout(r,20000));
  const details=await page.evaluate(()=>({metrics:window.__JEV_QA__.metrics(),state:window.__JEV_QA__.state()}));
  const report={time:new Date().toISOString(),errors,consoleMessages,requests,
    playerMovement:{before:[before.x,before.z],after:[after.x,after.z],distance:Math.hypot(before.x-after.x,before.z-after.z)},
    metrics:details.metrics,model:details.state.model,stats:details.state.stats,
    actions:details.state.people.map(p=>({id:p.id,name:p.name,action:p.action?.kind,phase:p.action?.phase})),
    scope:'Initial native-window smoke test, not full release acceptance.'};
  await writeFile(path.join(root,'docs/evaluations/desktop-smoke-v2.json'),JSON.stringify(report,null,2));
  console.log(JSON.stringify(report));
  await page.screenshot({path:path.join(folder,'desktop-live.png')});
}catch(error){
  if(page)await page.screenshot({path:path.join(folder,'desktop-error.png')}).catch(()=>{});
  console.error(JSON.stringify({error:String(error),errors,consoleMessages,requests}));process.exitCode=1;
}finally{await app.close();}
