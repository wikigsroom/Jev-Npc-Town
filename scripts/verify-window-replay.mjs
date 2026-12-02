/** Verify the native test's recorded decisions with the same production transitions. */
import {readFile,writeFile} from 'node:fs/promises';
import {spawnSync} from 'node:child_process';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..');
const outputArgument=process.argv.find(value=>value.startsWith('--out='));
const out=path.join(root,outputArgument?outputArgument.slice('--out='.length):'docs/evaluations/regression-window-0.5');
const recorded=JSON.parse(await readFile(path.join(out,'report.json'),'utf8'));
if(recorded.failure||!recorded.replay?.path)throw new Error('Native test did not produce a complete replay');
const result=spawnSync(path.join(root,'.venv/Scripts/python.exe'),['-m','backend.replay',recorded.replay.path],
 {cwd:root,encoding:'utf8',windowsHide:true,env:{...process.env,PYTHONIOENCODING:'utf-8'}});
if(result.status!==0)throw new Error(result.stderr||result.stdout||'Replay process failed');
const report=JSON.parse(result.stdout);
await writeFile(path.join(out,'replay-verification.json'),JSON.stringify(report,null,2));
console.log(JSON.stringify(report));
if(!report.matched)process.exitCode=1;
