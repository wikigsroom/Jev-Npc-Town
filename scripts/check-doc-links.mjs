import {readFile,readdir,stat} from 'node:fs/promises';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..','docs'),missing=[];let checked=0;
for(const name of await readdir(root)){
 if(!name.endsWith('.md'))continue;
 const content=await readFile(path.join(root,name),'utf8');
 for(const match of content.matchAll(/\]\(<?([^\)<>]+)>?\)/g)){
  const target=match[1].split('#')[0];if(!target||/^[a-z]+:\/\//i.test(target))continue;
  const file=path.resolve(root,decodeURIComponent(target));checked++;
  try{await stat(file);}catch{missing.push({document:name,target});}
 }
}
console.log(JSON.stringify({checked,missing}));if(missing.length)process.exitCode=1;
