/** Preserve a closed, verified native runtime before rebuilding generated outputs. */
import fs from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {createHash} from 'node:crypto';
import path from 'node:path';
import asar from '@electron/asar';

const root=path.resolve(import.meta.dirname,'..');
const source=path.join(root,'dist','win-unpacked');
const version=JSON.parse(asar.extractFile(path.join(source,'resources','app.asar'),'package.json').toString('utf8')).version;
if(!/^\d+\.\d+\.\d+$/.test(version))throw new Error('Unexpected native package version');
const destination=path.join(root,'dist','history','win-unpacked-'+version);
const reportPath=path.join(root,'docs','evaluations','runtime-backup-'+version+'.json');
for(const file of [destination,reportPath]){
 if(await fs.stat(file).catch(e=>{if(e.code==='ENOENT')return null;throw e;}))throw new Error('Preserve existing backup: '+file);
}
const digest=async file=>{
 const hash=createHash('sha256');for await(const chunk of createReadStream(file))hash.update(chunk);return hash.digest('hex');
};
const entries=[];
async function inspect(dir){
 const real=await fs.realpath(dir);
 if(real!==source&&!real.startsWith(source+path.sep))throw new Error('Source escaped the owned runtime');
 for(const item of await fs.readdir(dir,{withFileTypes:true})){
  const file=path.join(dir,item.name),info=await fs.lstat(file);
  if(info.isSymbolicLink())throw new Error('No reparse links may enter the preserved runtime');
  if(info.isDirectory())await inspect(file);
  else if(info.isFile())entries.push({path:path.relative(source,file).replaceAll('\\','/'),bytes:info.size,sha256:await digest(file),dev:info.dev,ino:info.ino});
  else throw new Error('Unexpected resource type: '+file);
 }
}
await inspect(source);
const integrity=JSON.parse(await fs.readFile(path.join(root,'docs','evaluations','integrity-'+version+'.json'),'utf8'));
for(const resource of integrity.entries){
 const observed=entries.find(entry=>entry.path==='resources/'+resource.path);
 if(!observed||observed.bytes!==resource.bytes||observed.sha256!==resource.sha256)throw new Error('Existing runtime does not match '+version+': '+resource.path);
}
await fs.mkdir(destination,{recursive:true});
for(const entry of entries){
 const from=path.join(source,entry.path),to=path.join(destination,entry.path);
 const current=await fs.stat(from);
 if(current.dev!==entry.dev||current.ino!==entry.ino||current.size!==entry.bytes)throw new Error('Resource changed while preserving it');
 await fs.mkdir(path.dirname(to),{recursive:true});
 await fs.link(from,to);
 const linked=await fs.stat(to);
 if(linked.dev!==entry.dev||linked.ino!==entry.ino)throw new Error('Link identity mismatch');
}
await fs.writeFile(reportPath,JSON.stringify({version,source,destination,
 scope:'Immutable generated runtime only; all hashes checked before preservation. Rebuilds must unlink or replace files, never mutate shared bytes in place.',
 files:entries.length,logicalBytes:entries.reduce((sum,e)=>sum+e.bytes,0),entries},null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify({version,files:entries.length,logicalBytes:entries.reduce((sum,e)=>sum+e.bytes,0),destination}));
