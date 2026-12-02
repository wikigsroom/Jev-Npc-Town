/** Give the pinned NSIS compiler enough time to embed the local model. */
import {createRequire} from 'node:module';
import {readFile} from 'node:fs/promises';
import {spawn} from 'node:child_process';
import path from 'node:path';
import {build,Platform,Arch} from 'electron-builder';

const root=path.resolve(import.meta.dirname,'..');
const packageConfig=JSON.parse(await readFile(path.join(root,'package.json'),'utf8'));
if(packageConfig.build.portable.unpackDirName!==true)throw new Error('Portable launches must use independent NSIS plugin directories');
const installed=JSON.parse(await readFile(path.join(root,'node_modules/app-builder-lib/package.json'),'utf8'));
if(installed.version!=='26.15.3')throw new Error('Review the compiler timeout integration when changing electron-builder');
const require=createRequire(import.meta.url),util=require('builder-util/out/util.js');
const original=util.spawnAndWriteWithOutput;
util.spawnAndWriteWithOutput=function(command,args,data,options){
  if(path.basename(command).toLowerCase()!=='makensis.exe')return original(command,args,data,options);
  if(!path.resolve(command).startsWith(path.join(root,'.cache','electron-builder')+path.sep))
    throw new Error('NSIS must use this project\'s pinned native compiler');
  // In the pinned builder, a false unpackDirName generates one build-wide
  // directory. True omits this define and portable.nsi uses $PLUGINSDIR/app.
  if(args.some(arg=>arg.startsWith('-DUNPACK_DIR_NAME=')))
    throw new Error('Refusing a portable wrapper that would reuse an active extraction directory');
  return new Promise((resolve,reject)=>{
    const child=spawn(command,args,{...options,windowsHide:true,shell:false,stdio:['pipe','pipe','pipe']});
    let stdout='',stderr='',timedOut=false;
    const timer=setTimeout(()=>{timedOut=true;child.kill();},12*60*1000);
    child.on('error',error=>{clearTimeout(timer);reject(error);});
    child.stdout.on('data',chunk=>{stdout+=chunk;});
    child.stderr.on('data',chunk=>{stderr+=chunk;});
    child.stdin.on('error',error=>{if(error.code!=='EPIPE')reject(error);});
    child.once('close',code=>{
      clearTimeout(timer);
      if(timedOut)return reject(new Error('Portable compiler exceeded the 12 minute limit'));
      if(code!==0)return reject(new Error('Portable compiler failed ('+code+')\n'+(stderr+'\n'+stdout).slice(-18000)));
      resolve({stdout,stderr});
    });
    console.log('Embedding complete local runtime; native compiler timeout: 12 minutes.');
    child.stdin.end(data);
  });
};
try{
  await build({projectDir:root,targets:Platform.WINDOWS.createTarget('portable',Arch.x64),
    prepackaged:path.join(root,'dist/win-unpacked'),publish:'never'});
}finally{util.spawnAndWriteWithOutput=original;}
