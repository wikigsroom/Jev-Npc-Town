/** Packaged native window, aggregate process coverage and abrupt-owner cleanup. */
import {_electron as electron} from 'playwright-core';
import {mkdir,writeFile,readFile,stat} from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..');
const version=JSON.parse(await readFile(path.join(root,'package.json'),'utf8')).version;
const outArgument=process.argv.find(value=>value.startsWith('--out='));
const out=path.resolve(root,outArgument?outArgument.slice(6):`docs/evaluations/memory-${version}/window`);
if(!out.startsWith(root+path.sep))throw new Error('Test output must remain in this project');
if(await stat(path.join(out,'report.json')).catch(error=>{if(error.code==='ENOENT')return null;throw error;}))throw new Error('Use a fresh output directory to preserve prior evidence');
await mkdir(out,{recursive:true});
const env={...process.env,PATH:'C:\\Windows\\System32;C:\\Windows',PORTABLE_EXECUTABLE_DIR:out};
for(const key of ['ELECTRON_RUN_AS_NODE','PYTHONPATH','PYTHONHOME','VIRTUAL_ENV','OPENAI_API_KEY','ANTHROPIC_API_KEY','TYPESAFE_API_KEY'])delete env[key];
const app=await electron.launch({executablePath:path.join(root,'dist/win-unpacked/JEV-NPC.exe'),args:[],env,cwd:out,timeout:90000});
const report={scope:'Actual packaged runtime, real CPU JEV, whole-process accounting and deliberate abrupt game-window exit.',checks:[]};
const check=(name,ok,detail)=>{report.checks.push({name,ok,detail});if(!ok)throw new Error(name);};
let page,exited=false,mainPid;
const alive=pids=>JSON.parse(execFileSync('C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe',
 ['-NoProfile','-Command',`ConvertTo-Json -Compress -InputObject @(Get-Process -Id ${pids.join(',')} -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id)`],{encoding:'utf8',windowsHide:true}).trim());
try{
 page=await app.firstWindow({timeout:90000});
 mainPid=await app.evaluate(()=>process.pid);report.launcherPid=app.process().pid;report.mainPid=mainPid;
 await page.waitForFunction(()=>window.__JEV_QA__?.state()?.model?.loaded,null,{timeout:60000});
 await page.getByRole('button',{name:'开始新生活',exact:true}).click();
 await page.getByRole('button',{name:'推开家门',exact:true}).click();
 await page.waitForFunction(()=>window.__JEV_QA__.state().stats.model>=3,null,{timeout:60000});
 const state=await page.evaluate(()=>window.__JEV_QA__.state());report.model=state.model;report.memory=state.memory;
 const electronPids=await app.evaluate(({app})=>app.getAppMetrics().map(p=>p.pid));
 check('all Electron processes appear in whole-game accounting',electronPids.every(pid=>state.memory.processes.some(p=>p.pid===pid)),electronPids);
 check('actual model and backend also counted',state.memory.processes.length>=electronPids.length+2,state.memory.processes);
 check('aggregate kernel budget below 10 GB',state.memory.kernel_commit_limit_bytes+state.memory.pre_assignment_private_bytes<=8e9,state.memory.groups);
 check('aggregate working-set and private peaks below 10 GB',state.memory.peak_private_bytes<1e10&&state.memory.peak_working_set_bytes<1e10);
 await page.locator('[data-do="panel"][data-panel="settings"]').click();
 check('memory usage is visible in settings',(await page.locator('#memory-usage').innerText()).includes('/ 10 GB'));
 await page.locator('#memory-usage').scrollIntoViewIfNeeded();
 await page.screenshot({path:path.join(out,'memory-settings.png')});
 const pids=state.memory.processes.map(p=>p.pid);
 // A packaged Electron may relaunch itself on Windows. Terminate the actual
 // main PID obtained from its own inspector, not the original launcher stub.
 execFileSync('C:\\Windows\\System32\\taskkill.exe',['/PID',String(mainPid),'/F'],{windowsHide:true,stdio:'ignore'});exited=true;
 const deadline=Date.now()+25000;let remaining=[];
 do{remaining=alive(pids);if(!remaining.length)break;await new Promise(r=>setTimeout(r,500));}while(Date.now()<deadline);
 check('abrupt window exit leaves no model or service process',!remaining.length,remaining);
}catch(error){report.failure=String(error);process.exitCode=1;}
finally{
 if(!exited)await app.close().catch(()=>{});
 await writeFile(path.join(out,'report.json'),JSON.stringify(report,null,2));
 console.log(JSON.stringify(report));
}
