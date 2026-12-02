/** Identical immutable build inputs share NTFS file data while constructing portable archives.
 * Hard links are ordinary files: the portable archive still embeds the complete byte content.
 * Only three declared resource roots and entries matching the integrity manifest are eligible.
 */
import {readFile,stat,link,rename,mkdir} from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {createHash} from 'node:crypto';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..'),destination=path.join(root,'dist/win-unpacked/resources');
const roots={ui:'frontend-dist',backend:'packaging/backend/JEV-NPC-service',models:'models'};
const manifest=JSON.parse(await readFile(path.join(root,'desktop/integrity.json'),'utf8'));
const digest=async file=>{const hash=createHash('sha256');for await(const chunk of createReadStream(file))hash.update(chunk);return hash.digest('hex');};
let count=0,bytes=0;
for(const entry of manifest.entries){
 const [prefix,...parts]=entry.path.split('/');if(!roots[prefix])continue;
 const originRoot=path.join(root,roots[prefix]),source=path.resolve(originRoot,...parts),target=path.resolve(destination,entry.path);
 if(!source.startsWith(originRoot+path.sep)||!target.startsWith(destination+path.sep))throw new Error('Outside declared resource root');
 const a=await stat(source),b=await stat(target).catch(e=>{if(e.code==='ENOENT')return null;throw e;});
 if(!a.isFile()||a.size!==entry.bytes||(b&&(!b.isFile()||b.size!==entry.bytes)))throw new Error('Unexpected file '+entry.path);
 if(b&&a.dev===b.dev&&a.ino===b.ino)continue;
 if(await digest(source)!==entry.sha256||(b&&await digest(target)!==entry.sha256))throw new Error('Resource bytes differ: '+entry.path);
 await mkdir(path.dirname(target),{recursive:true});
 const temporary=target+'.verified-hardlink';await link(source,temporary);await rename(temporary,target);
 count++;bytes+=entry.bytes;
}
console.log(JSON.stringify({filesShared:count,logicalBytesShared:bytes,scope:'Byte-identical declared packaging inputs only; no user data or prior release archives touched'}));
