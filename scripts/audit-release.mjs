/** Check the shipped resource identity and keep development assets out of distribution. */
import {readFile,readdir,stat,writeFile,mkdir} from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {createHash} from 'node:crypto';
import {listPackage,extractFile} from '@electron/asar';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..');
const version=JSON.parse(await readFile(path.join(root,'package.json'),'utf8')).version;
const outputArgument=process.argv.find(value=>value.startsWith('--out='));
const output=path.resolve(root,outputArgument?outputArgument.slice(6):`docs/evaluations/release-audit-${version}.json`);
if(!output.startsWith(root+path.sep))throw new Error('Audit output must remain in this project');
if(await stat(output).catch(error=>{if(error.code==='ENOENT')return null;throw error;}))throw new Error('Use fresh output to preserve previous audit evidence');
const resources=path.join(root,'dist/win-unpacked/resources');
const asar=path.join(resources,'app.asar');
const embedded=extractFile(asar,'desktop/integrity.json');
const local=await readFile(path.join(root,'desktop/integrity.json'));
const manifest=JSON.parse(embedded);
const report={scope:'Packaged native directory intended for the portable archive; resource identity and package inventory. The self-extracting EXE and clean-machine behavior require separate verification.',checks:[],mismatches:[]};
const packaged=JSON.parse(extractFile(asar,'package.json').toString('utf8'));
report.checks.push({name:'packaged application version matches selected build',ok:packaged.name==='jev-npc'&&packaged.version===version});
report.checks.push({name:'embedded integrity manifest matches build input',ok:embedded.equals(local)});
for(const name of ['main.cjs','preload.cjs']){
  report.checks.push({name:'packaged desktop/'+name+' matches reviewed source',
    ok:extractFile(asar,'desktop/'+name).equals(await readFile(path.join(root,'desktop',name)))});
}
for(const entry of manifest.entries){
  const file=path.join(resources,entry.path),hash=createHash('sha256');
  for await(const chunk of createReadStream(file))hash.update(chunk);
  if((await stat(file)).size!==entry.bytes||hash.digest('hex')!==entry.sha256)report.mismatches.push(entry.path);
}
report.checkedFiles=manifest.entries.length;
report.checks.push({name:'all runtime resource hashes match',ok:report.mismatches.length===0});
const shipped=[];
async function walk(dir,prefix=''){
  for(const e of await readdir(dir,{withFileTypes:true})){
    const relative=prefix+e.name;
    if(e.isDirectory())await walk(path.join(dir,e.name),relative+'/');else shipped.push(relative);
  }
}
await walk(resources);
const names=[...shipped,...listPackage(asar).map(v=>'app.asar'+v.replaceAll('\\','/'))];
const forbidden=names.filter(v=>/(^|\/)(?:\.env(?:\.[^/]*)?|SKILL\.md|sub2[^/]*|runtime-training\.json|ordinary-training\.json|SocialIQA\.json|replays|saves)(?:\/|$)/i.test(v));
report.forbiddenNames=forbidden;
report.checks.push({name:'no gateway skill, environment file, training set or user saves packaged',ok:forbidden.length===0});
const adaptation=JSON.parse(await readFile(path.join(resources,'models/nanojev/town-task-adaptation.json'),'utf8'));
report.adaptation=adaptation.version;
for(const [name,expected] of [['town-head.safetensors',adaptation.head_sha256],['town-lora.safetensors',adaptation.lora_sha256]]){
  const hash=createHash('sha256');for await(const chunk of createReadStream(path.join(resources,'models/nanojev',name)))hash.update(chunk);
  report.checks.push({name:'adaptation identity '+name,ok:hash.digest('hex')===expected});
}
const licenses=['NanoJev-MIT.txt','NanoJev-model-metadata.json','Qwen3-Apache-2.0.txt','SocialIQA-training.txt','electron-LICENSE.txt','Chromium-LICENSES.html','PyTorch-BSD.txt','three-LICENSE.txt'];
report.checks.push({name:'model and runtime attribution included',ok:licenses.every(v=>shipped.includes('licenses/'+v))});
report.passed=report.checks.every(c=>c.ok);
report.version=version;
await mkdir(path.dirname(output),{recursive:true});
await writeFile(output,JSON.stringify(report,null,2));
console.log(JSON.stringify(report));if(!report.passed)process.exitCode=1;
