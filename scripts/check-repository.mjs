/** Review the actual Git file set without printing matching secret values. */
import {execFileSync} from 'node:child_process';
import {readFile,stat} from 'node:fs/promises';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..');
const files=execFileSync('git',['ls-files','-z'],{cwd:root,encoding:'utf8',windowsHide:true,maxBuffer:4_000_000}).split('\0').filter(Boolean);
const tracked=new Set(files),issues=[];
let bytes=0,links=0;
const secrets=[/\bgh[pousr]_[A-Za-z0-9]{20,}\b/,/\bgithub_pat_[A-Za-z0-9_]{30,}\b/,/-----BEGIN (?:OPENSSH|RSA|EC|DSA)? ?PRIVATE KEY-----/,/\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}\b/];
for(const file of files){
  const full=path.join(root,file),size=(await stat(full)).size;bytes+=size;
  if(size>50_000_000)issues.push({file,issue:'File exceeds source repository budget'});
  if(/^(?:\.cache|\.venv|node_modules|data|dist|frontend-dist)\//.test(file)||/\.(?:sqlite3(?:-wal|-shm)?|safetensors|exe|dll|pfx|pem|key)$/.test(file)||/(?:^|\/)\.env(?:\.|$)/.test(file))
    issues.push({file,issue:'Runtime, private state or credential file must not be tracked'});
  if(!/\.(?:md|json|jsonl|xml|txt|ts|js|mjs|cjs|py|ps1|yml|yaml|html|css|spec)$/.test(file))continue;
  const text=await readFile(full,'utf8');
  if(!file.startsWith('models/nanojev/tokenizer/')&&secrets.some(pattern=>pattern.test(text)))issues.push({file,issue:'Credential-shaped content requires review'});
  if(!file.endsWith('.md')||file.startsWith('licenses/'))continue;
  for(const match of text.matchAll(/\]\(<?([^\)<>]+)>?\)/g)){
    const target=match[1].split('#')[0];if(!target||/^[a-z]+:\/\//i.test(target))continue;
    const relative=path.relative(root,path.resolve(root,path.dirname(file),decodeURIComponent(target))).replaceAll(path.sep,'/');links++;
    if(!tracked.has(relative)&&!files.some(candidate=>candidate.startsWith(relative.replace(/\/$/,'')+'/')))
      issues.push({file,issue:'Link target absent from Git',target:relative});
  }
}
for(const expected of ['README.md','LICENSE','CONTRIBUTING.md','package-lock.json','docs/DEVELOPMENT.md'])if(!tracked.has(expected))issues.push({file:expected,issue:'Required repository entry missing'});
console.log(JSON.stringify({files:files.length,bytes,markdownLinks:links,issues}));
if(issues.length)process.exitCode=1;
