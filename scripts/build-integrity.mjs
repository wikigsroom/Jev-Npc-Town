import {createHash} from 'node:crypto';
import {createReadStream} from 'node:fs';
import {readdir,stat,writeFile,rename} from 'node:fs/promises';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..'),entries=[];
async function walk(local,prefix){
  for(const e of await readdir(local,{withFileTypes:true})){
    const file=path.join(local,e.name),relative=prefix+'/'+e.name;
    if(e.isDirectory())await walk(file,relative);
    else {
      const hash=createHash('sha256');for await(const chunk of createReadStream(file))hash.update(chunk);
      entries.push({path:relative.replaceAll('\\','/'),bytes:(await stat(file)).size,sha256:hash.digest('hex')});
    }
  }
}
await walk(path.join(root,'frontend-dist'),'ui');
await walk(path.join(root,'models/nanojev'),'models/nanojev');
await walk(path.join(root,'packaging/backend/JEV-NPC-service'),'backend');
const destination=path.join(root,'desktop/integrity.json'),temporary=destination+'.'+process.pid+'.tmp';
await writeFile(temporary,JSON.stringify({version:1,entries},null,2),{flag:'wx'});
await rename(temporary,destination);
console.log(JSON.stringify({files:entries.length,bytes:entries.reduce((n,e)=>n+e.bytes,0)}));
