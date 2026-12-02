/** Real GPU-resource accounting across repeated loads of lawful 9/21-person saves. */
import {_electron as electron} from 'playwright-core';
import {mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..'),packaged=process.argv.includes('--packaged');
const outArg=process.argv.find(v=>v.startsWith('--out='));
const out=path.join(root,outArg?outArg.slice(6):'docs/evaluations/avatar-recycling-0.5');
await mkdir(out,{recursive:true});
const dataRoot=path.join(root,'docs/evaluations/avatar-recycling-0.5');
const env={...process.env};delete env.ELECTRON_RUN_AS_NODE;
if(packaged){env.PORTABLE_EXECUTABLE_DIR=dataRoot;env.PATH='C:\\Windows\\System32;C:\\Windows';env.PYTHONNOUSERSITE='1';
 for(const key of ['PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','VIRTUAL_ENV','CONDA_PREFIX','TYPESAFE_API_KEY','ANTHROPIC_API_KEY','OPENAI_API_KEY'])delete env[key];}
const app=await electron.launch({...(packaged?{executablePath:path.join(root,'dist/win-unpacked/JEV-NPC.exe')}:{}),args:packaged?[]:[root],cwd:root,env,timeout:60000});
const report={scope:'Native window, repeated archived populations including six life stages. Tests instance recycling, not natural birth/death frequency or model quality.',packaged,samples:[],checks:[],errors:[]};
let page;
try{
 page=await app.firstWindow();page.on('pageerror',e=>report.errors.push(e.message));
 await page.waitForSelector('#loading',{state:'detached',timeout:60000});
 await page.waitForFunction(()=>window.__JEV_QA__?.state()?.model?.loaded,null,{timeout:60000});
 if(await page.getByRole('button',{name:'继续生活',exact:true}).count())await page.getByRole('button',{name:'继续生活',exact:true}).click();
 else{await page.getByRole('button',{name:'开始新生活',exact:true}).click();await page.getByRole('button',{name:'推开家门',exact:true}).click();}
 for(let cycle=0;cycle<6;cycle++)for(const count of [21,9]){
  await page.evaluate(async slot=>{const c=await window.jevDesktop.connection();const r=await fetch(c.url+'/api/load',{method:'POST',headers:{Authorization:'Bearer '+c.token,'Content-Type':'application/json'},body:JSON.stringify({slot})});if(!r.ok)throw new Error(await r.text());},'performance-'+count+'-2301');
  await page.waitForFunction(n=>window.__JEV_QA__.state().people.length===n,count);
  await page.waitForTimeout(800);
  report.samples.push(await page.evaluate(({cycle,count})=>({cycle,count,...window.__JEV_QA__.metrics(),labels:document.querySelectorAll('#world-labels .person-label').length}),{cycle,count}));
 }
 for(const count of [9,21]){
  const rows=report.samples.filter(r=>r.count===count),first=rows[0];
  report.checks.push({name:'stable textures across repeated '+count+'-person loads',ok:rows.every(r=>r.textures===first.textures),values:rows.map(r=>r.textures)});
  report.checks.push({name:'stable geometry cache across repeated '+count+'-person loads',ok:rows.every(r=>r.geometries===first.geometries),values:rows.map(r=>r.geometries)});
  report.checks.push({name:'only active avatars and labels for '+count+' people',ok:rows.every(r=>r.avatars===count&&r.labels===count)});
 }
 report.checks.push({name:'no renderer errors',ok:!report.errors.length});
 await page.screenshot({path:path.join(out,'after-recycling.png')});
}catch(error){report.failure=String(error);}
finally{
 report.passed=!report.failure&&report.checks.length===7&&report.checks.every(c=>c.ok);
 await writeFile(path.join(out,'report.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
 await app.close();if(!report.passed)process.exitCode=1;
}
