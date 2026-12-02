/** Summarize completed native runs; never turn an interrupted run into a pass. */
import {readFile,writeFile,stat} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..');
const sources={
  before:{report:'docs/evaluations/realtime-0.6.0/21-2301/report.json',manifest:'docs/evaluations/integrity-0.6-candidate1.json'},
  after:{report:'docs/evaluations/realtime-0.6-rendercap-r1/21-2301/report.json',manifest:'docs/evaluations/integrity-0.6-rendercap.json'},
};
const output=path.join(root,'docs/evaluations/render-budget-comparison.json');
if(await stat(output).catch(error=>{if(error.code==='ENOENT')return null;throw error;}))throw new Error('Preserve the existing comparison report');
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const mean=values=>values.length?values.reduce((sum,value)=>sum+value,0)/values.length:null;
const reports={},manifests={};
for(const [key,source] of Object.entries(sources)){
  const bytes=await readFile(path.join(root,source.report)),r=JSON.parse(bytes);
  if(r.failure||!Number.isFinite(r.realSeconds)||!Number.isFinite(r.simulationMinutes)||r.realSeconds<1790||r.simulationMinutes<1800||r.count!==21||r.seed!==2301)throw new Error(key+' is not a completed matching 30-minute scenario');
  const manifestBytes=await readFile(path.join(root,source.manifest));
  if(sha(manifestBytes)!==r.integritySha)throw new Error(key+' resource identity differs from its preserved manifest');
  manifests[key]=new Map(JSON.parse(manifestBytes).entries.map(e=>[e.path,e.sha256]));
  const electron=r.electronResources.filter(s=>s.minute>0),host=r.hostResources.filter(s=>s.minute>0);
  const processMean=types=>mean(electron.map(s=>s.processes.filter(p=>types.includes(p.type)).reduce((sum,p)=>sum+p.cpu.percentCPUUsage,0)));
  reports[key]={source:source.report,sourceSha256:sha(bytes),integritySha:r.integritySha,passed:r.passed,
    realSeconds:r.realSeconds,simulationMinutes:r.simulationMinutes,
    adopted:r.adopted,eligible:r.eligible,coverage:r.coverage,modelErrors:r.modelErrors,
    inference:r.inference,frameP95ms:r.frameP95,
    peakWorkingSetBytes:Math.max(...r.samples.map(s=>s.memory.peak_working_set_bytes)),
    peakPrivateBytes:Math.max(...r.samples.map(s=>s.memory.peak_private_bytes)),
    peakJobCommitBytes:Math.max(...r.samples.map(s=>s.memory.kernel_peak_commit_bytes)),
    meanRendererAndGPUCPU:processMean(['Tab','GPU']),meanElectronCPU:processMean(['Tab','GPU','Browser','Utility']),
    meanHostCPU:mean(host.map(s=>s.cpuBusyPercent)),minuteSamples:electron.length,
    failedChecks:r.checks.filter(c=>!c.ok).map(c=>c.name),
  };
  if(key==='after'&&(r.prepared?.time!==540||r.prepared?.stats?.eligible!==0||r.prepared?.stats?.model!==0))throw new Error('Corrected run did not verify a fresh fixture');
  if(key==='before'&&(r.warmupSnapshots[0]?.eligible!==0||r.warmupSnapshots[0]?.adopted!==0))throw new Error('Baseline already contains old decisions');
}
const resourceChanges=[...new Set([...manifests.before.keys(),...manifests.after.keys()])].filter(key=>manifests.before.get(key)!==manifests.after.get(key));
if(resourceChanges.some(key=>!key.startsWith('ui/')))throw new Error('Non-UI runtime resources changed; this is not the intended comparison');
const report={createdAt:new Date().toISOString(),
  scope:'Sequential native 21-person, seed 2301 runs on the same machine; same backend, model and fixture recipe. Whole-game memory includes all owned processes.',
  limitations:'Other applications remained active, so host load was not held constant. The baseline overlapped a 43.43-second rule suite and a 6.82-second type check; the later run overlapped below-normal compression of an inactive test cache. World/history identifiers are regenerated. The corrected harness checks zero initial counters and uses a separate working save slot; the original baseline began with zero counters too. No claim of an isolated causal estimate or a new portable EXE.',
  cpuMetric:'Unweighted mean of native Electron percentCPUUsage readings after minute zero; host readings are reported separately.',
  resourceChanges,...reports};
await writeFile(output,JSON.stringify(report,null,2));
console.log(JSON.stringify(report));
