/** Retain old native-test resources byte for byte while sharing identical NTFS data.
 * No directory deletion, cache eviction, user data, CUDA dependency or EXE archive.
 * Apply consumes the exact reviewed plan; hashes and file identities are rechecked.
 */
import {readFile,writeFile,stat,lstat,realpath,link,rename,mkdir,readdir} from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import path from 'node:path';

const root=path.resolve(import.meta.dirname,'..');
const electron=process.argv.includes('--electron');
const partialProfiles=process.argv.includes('--partial-profiles');
const partial061=process.argv.includes('--partial-0.6.1');
if(partialProfiles&&partial061)throw new Error('Choose one declared extraction');
const sourceRoot=path.join(root,electron?(partial061?'dist/win-unpacked':'node_modules/electron/dist'):'dist/win-unpacked/resources');
const extractionRoots=partial061?[
 '.cache/portable-0.6.1-r1/3Ji49hVLPoIglvsZ8bMuRCOtNgd/resources',
]:partialProfiles?[
 '.cache/portable-0.6-profiles/3JhpB04pNxQFCsxeAUGqLr0qUSy/resources',
]:[
 '.cache/portable-0.5-final/3JgALXn4u8K1rcAHYIAuU9MoI1c/resources',
 '.cache/portable-0.5/3JccEtaASUS1TWDDWG8mNwz4Paq/resources',
];
const targets=electron?[...(partialProfiles||partial061?[]:['dist/win-unpacked']),...extractionRoots.map(t=>t.slice(0,-'/resources'.length))]:extractionRoots;
const tag=process.argv.find(v=>v.startsWith('--tag='))?.slice(6)||'';
if(tag&&!/^[a-z0-9-]+$/.test(tag))throw new Error('Invalid evidence tag');
const stem='shared-'+(electron?'electron':'test')+'-resources'+(tag?'-'+tag:'');
const planPath=path.join(root,'docs/evaluations/'+stem+'-plan.json');
const resultPath=path.join(root,'docs/evaluations/'+stem+'-result.json');
const eligible=relative=>electron?/^(?:locales\/[^/]+\.pak|[^/]+\.(?:dll|pak|dat|bin)|(?:electron|JEV-NPC)\.exe|LICENSES\.chromium\.html|vk_swiftshader_icd\.json)$/.test(relative):/^(models\/nanojev\/|backend\/_internal\/|ui\/(art|models)\/)/.test(relative);
const mapped=relative=>electron&&relative==='electron.exe'?'JEV-NPC.exe':relative;
const digest=async file=>{const h=createHash('sha256');for await(const part of createReadStream(file))h.update(part);return h.digest('hex');};
const identity=s=>[String(s.dev),String(s.ino),String(s.size)].join(':');
async function safe(file,base){
 if(!file.startsWith(base+path.sep))throw new Error('Outside declared resource root');
 let cursor=file;
 while(cursor!==root){
   const s=await lstat(cursor);if(s.isSymbolicLink())throw new Error('Reparse/symlink not eligible: '+cursor);
   cursor=path.dirname(cursor);if(cursor.length<root.length)throw new Error('Outside project');
 }
 const actual=await realpath(file);if(actual.toLowerCase()!==file.toLowerCase())throw new Error('Resolved path differs');
 const s=await stat(file,{bigint:true});if(!s.isFile())throw new Error('Regular file required');return s;
}
const exists=async file=>!!await stat(file).catch(e=>{if(e.code==='ENOENT')return null;throw e;});
if(!process.argv.includes('--apply')){
 if(await exists(planPath))throw new Error('Plan already exists; preserve its evidence');
 let entries;
 if(electron){
  if(JSON.parse(await readFile(path.join(root,'node_modules/electron/package.json'),'utf8')).version!=='44.4.3')throw new Error('Unexpected Electron version');
  const files=[...(await readdir(sourceRoot)),...(await readdir(path.join(sourceRoot,'locales'))).map(v=>'locales/'+v)].filter(eligible);
  entries=[];for(const file of files){const value=path.join(sourceRoot,file);entries.push({path:file,bytes:Number((await safe(value,sourceRoot)).size),sha256:await digest(value)});}
 }else entries=JSON.parse(await readFile(path.join(root,'desktop/integrity.json'),'utf8')).entries;
 const plan={created:new Date().toISOString(),scope:'Exact immutable resources in declared closed native runtimes. Every path and all bytes retained. No recursive removal.',sourceRoot,targets,files:[],skipped:[]};
 const verified=new Set();
 for(const targetRoot of targets){
  const base=path.join(root,targetRoot);
  for(const entry of entries){
   if(!eligible(entry.path))continue;
   const source=path.resolve(sourceRoot,entry.path),target=path.resolve(base,mapped(entry.path));
   if(!await exists(target))continue;
   const a=await safe(source,sourceRoot),b=await safe(target,base);
   if(identity(a)===identity(b))continue;
   if(Number(a.size)!==entry.bytes||Number(b.size)!==entry.bytes){plan.skipped.push({target,reason:'Different size'});continue;}
   if(!verified.has(entry.path)){if(await digest(source)!==entry.sha256)throw new Error('Source manifest mismatch: '+source);verified.add(entry.path);}
   if(await digest(target)!==entry.sha256){plan.skipped.push({target,reason:'Different hash'});continue;}
   plan.files.push({source,target,sha256:entry.sha256,bytes:entry.bytes,sourceIdentity:identity(a),targetIdentity:identity(b),targetLinks:Number(b.nlink)});
  }
 }
 plan.logicalBytes=plan.files.reduce((sum,f)=>sum+f.bytes,0);
 await writeFile(planPath,JSON.stringify(plan,null,2),{flag:'wx'});
 console.log(JSON.stringify({plan:path.relative(root,planPath),files:plan.files.length,logicalBytes:plan.logicalBytes,skipped:plan.skipped}));
}else{
 if(await exists(resultPath))throw new Error('Result already exists; do not repeat');
 const plan=JSON.parse(await readFile(planPath,'utf8'));
 if(plan.sourceRoot!==sourceRoot||JSON.stringify(plan.targets)!==JSON.stringify(targets))throw new Error('Unexpected plan roots');
 const processQuery=spawnSync('powershell.exe',['-NoProfile','-Command',
  "Get-CimInstance Win32_Process | Where-Object { $_.Name -in @('JEV-NPC.exe','JEV-NPC-service.exe','electron.exe','python.exe') } | Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Compress"],{encoding:'utf8',windowsHide:true,timeout:15000});
 if(processQuery.status!==0)throw new Error('Unable to verify native processes are closed');
 const found=processQuery.stdout.trim()?JSON.parse(processQuery.stdout):[];
 const active=(Array.isArray(found)?found:[found]).filter(p=>p.Name.startsWith('JEV-NPC')||p.CommandLine?.toLowerCase().includes(root.toLowerCase()));
 if(active.length)throw new Error('Project native processes still active: '+JSON.stringify(active));
 const report={planSha256:await digest(planPath),started:new Date().toISOString(),files:[],failure:null};
 try{
  for(const f of plan.files){
   const base=targets.map(t=>path.join(root,t)).find(t=>f.target.startsWith(t+path.sep));if(!base)throw new Error('Unexpected target');
   const relative=path.relative(sourceRoot,f.source).replaceAll('\\','/');
   if(!eligible(relative)||f.target!==path.resolve(base,mapped(relative)))throw new Error('Unexpected resource mapping');
   const a=await safe(f.source,sourceRoot),b=await safe(f.target,base);
   if(identity(a)!==f.sourceIdentity||identity(b)!==f.targetIdentity)throw new Error('File changed since plan: '+f.target);
   if(await digest(f.source)!==f.sha256||await digest(f.target)!==f.sha256)throw new Error('Bytes changed since plan: '+f.target);
   const temporary=f.target+'.verified-share';if(await exists(temporary))throw new Error('Temporary path already exists');
   await link(f.source,temporary);await rename(temporary,f.target);
   const shared=await safe(f.target,base);
   if(identity(shared)!==identity(a)||await digest(f.target)!==f.sha256)throw new Error('Post-share verification failed');
   report.files.push({target:f.target,sha256:f.sha256,bytes:f.bytes,identity:identity(shared)});
  }
 }catch(error){report.failure=String(error);process.exitCode=1;}
 report.finished=new Date().toISOString();report.pathsRetained=report.files.length;
 await mkdir(path.dirname(resultPath),{recursive:true});await writeFile(resultPath,JSON.stringify(report,null,2),{flag:'wx'});
 console.log(JSON.stringify({files:report.files.length,failure:report.failure,result:path.relative(root,resultPath)}));
}
