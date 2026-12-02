/** Explicitly select documentation-linked evidence, never browser caches or saves. */
import {execFileSync} from 'node:child_process';
import {readFile,readdir,stat} from 'node:fs/promises';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..');
const queue=['README.md','CONTRIBUTING.md',...(await readdir(path.join(root,'docs'))).filter(name=>name.endsWith('.md')).map(name=>'docs/'+name)];
const visited=new Set(),selected=new Set();
while(queue.length){
  const file=queue.shift();if(visited.has(file))continue;visited.add(file);
  const content=await readFile(path.join(root,file),'utf8');
  for(const match of content.matchAll(/\]\(<?([^\)<>]+)>?\)/g)){
    const target=match[1].split('#')[0];if(!target||/^[a-z]+:\/\//i.test(target))continue;
    const absolute=path.resolve(root,path.dirname(file),decodeURIComponent(target));
    const relative=path.relative(root,absolute).replaceAll(path.sep,'/');
    if(!relative.startsWith('docs/evaluations/'))continue;
    const info=await stat(absolute).catch(()=>null);if(!info?.isFile())continue;
    if(!/\.(md|json|xml|png|webp|jsonl|txt)$/.test(relative)||info.size>20_000_000||/\/(data|JEV-NPC-data)\/(?!logs\/memory\.jsonl$)/.test(relative))
      throw new Error('Review evidence selection explicitly: '+relative);
    selected.add(relative);if(relative.endsWith('.md'))queue.push(relative);
  }
}
const files=[...selected].sort();
let bytes=0;for(const file of files)bytes+=(await stat(path.join(root,file))).size;
if(process.argv.includes('--stage')){
  for(let i=0;i<files.length;i+=40)execFileSync('git',['add','--force','--',...files.slice(i,i+40)],{cwd:root,stdio:'pipe',windowsHide:true});
}
console.log(JSON.stringify({files:files.length,bytes,staged:process.argv.includes('--stage')}));
