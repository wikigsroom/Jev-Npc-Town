/** Reproducible release identity; no credentials or development environment values. */
import {readFile,readdir,stat,writeFile} from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {createHash} from 'node:crypto';
import os from 'node:os';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..');
const outArgument=process.argv.find(value=>value.startsWith('--out='));
const out=outArgument?path.resolve(root,outArgument.slice(6)):path.join(root,'dist/release-manifest.json');
if(!out.startsWith(root+path.sep))throw new Error('Manifest output must remain in this project');
async function identity(relative){const file=path.join(root,relative),hash=createHash('sha256');for await(const chunk of createReadStream(file))hash.update(chunk);return {path:relative,bytes:(await stat(file)).size,sha256:hash.digest('hex')};}
const pkg=JSON.parse(await readFile(path.join(root,'package.json'),'utf8'));
const files=await Promise.all([
 `dist/JEV-NPC-Portable-${pkg.version}-x64.exe`,'desktop/integrity.json','models/nanojev/best.safetensors',
 'models/nanojev/town-head.safetensors','models/nanojev/town-lora.safetensors','packaging/backend/JEV-NPC-service/JEV-NPC-service.exe',
 'assets/public/models/manifest.json','docs/assets/image-derivatives.json','docs/assets/rework-image-derivatives.json','docs/assets/model-derivatives.json',
].map(identity));
const source=await Promise.all(['package.json','package-lock.json','scripts/build-portable.mjs','packaging/JEV-NPC-service.spec'].map(identity));
for(const folder of ['backend','inference','frontend','desktop'])for(const name of await readdir(path.join(root,folder))){
 if(/\.(py|ts|css|html|cjs)$/.test(name))source.push(await identity(folder+'/'+name));
}
const manifest={product:pkg.description,version:pkg.version,created:new Date().toISOString(),platform:'win32-x64',
 offlineRuntime:true,model:'C-Tianyu/NanoJev with local town task adaptation',storage:'float16 base, float32 low-rank/head',compute:'CPU float32',
 portableLayout:{useZip:pkg.build.portable.useZip,unpackDirName:pkg.build.portable.unpackDirName,
   extraction:pkg.build.portable.unpackDirName===true?'Independent NSIS plugin directory for each invocation':'Configured build directory'},
 runtimeDependencies:{electron:pkg.devDependencies.electron,three:pkg.devDependencies.three,python:'3.13.1',pytorch:'2.14.0+cpu'},
 verificationHost:{os:os.version(),release:os.release(),arch:os.arch(),cpu:os.cpus()[0]?.model,logicalProcessors:os.cpus().length,memoryBytes:os.totalmem()},
 files,source,
 scope:'Artifact identity only; acceptance results and incomplete requirements are documented separately in docs/VERIFICATION_MATRIX.md'};
await writeFile(out,JSON.stringify(manifest,null,2),outArgument?{flag:'wx'}:{});
console.log(JSON.stringify({version:pkg.version,portable:files[0],sources:source.length}));
