/** Fetch the exact published weights for development; runtime never downloads. */
import {createHash} from 'node:crypto';
import {createReadStream,createWriteStream} from 'node:fs';
import {mkdir,readFile,rename,stat,statfs,unlink} from 'node:fs/promises';
import {Readable} from 'node:stream';
import {pipeline} from 'node:stream/promises';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..');
const lock=JSON.parse(await readFile(path.join(root,'scripts/model-artifacts.json'),'utf8'));
const directory=path.join(root,'models/nanojev');await mkdir(directory,{recursive:true});
const verifyOnly=process.argv.includes('--verify-only');
async function matches(file,expected){
  const info=await stat(file).catch(error=>{if(error.code==='ENOENT')return null;throw error;});
  if(!info)return false;
  if(info.size!==expected.bytes)throw new Error('Existing file size mismatch; preserve and inspect '+file);
  const hash=createHash('sha256');for await(const chunk of createReadStream(file))hash.update(chunk);
  if(hash.digest('hex')!==expected.sha256)throw new Error('Existing file checksum mismatch; preserve and inspect '+file);
  return true;
}
for(const artifact of lock.artifacts){
  if(!/^[a-z0-9.-]+\.safetensors$/.test(artifact.file))throw new Error('Unexpected artifact name');
  const file=path.join(directory,artifact.file);
  if(await matches(file,artifact)){console.log('Verified '+artifact.file);continue;}
  if(verifyOnly)throw new Error('Missing model artifact: '+artifact.file);
  const disk=await statfs(directory,{bigint:true});
  if(disk.bavail*disk.bsize<BigInt(artifact.bytes)+512_000_000n)throw new Error('Not enough free space for '+artifact.file);
  const temporary=file+'.download-'+process.pid;
  const url='https://github.com/'+lock.repository+'/releases/download/'+lock.release+'/'+artifact.file;
  console.log('Downloading '+artifact.file+' from '+lock.release);
  const response=await fetch(url);
  if(!response.ok||!response.body)throw new Error('Model download returned HTTP '+response.status);
  let owned=false;
  try{
    const stream=createWriteStream(temporary,{flags:'wx'});stream.once('open',()=>{owned=true;});
    await pipeline(Readable.fromWeb(response.body),stream);
    await matches(temporary,artifact);
    if(await stat(file).catch(()=>null))throw new Error('Another process created '+artifact.file);
    await rename(temporary,file);owned=false;
    console.log('Verified '+artifact.file);
  }finally{if(owned)await unlink(temporary).catch(()=>{});}
}
