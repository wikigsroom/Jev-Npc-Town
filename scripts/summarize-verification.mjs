/** Aggregate completed evidence without converting unmet design targets into passes. */
import {readFile,writeFile} from 'node:fs/promises';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..');
const json=async relative=>JSON.parse(await readFile(path.join(root,relative),'utf8'));
const life=[];
for(const seed of [2301,7142,9027]){
  const r=await json(`docs/evaluations/long-life-final/report-${seed}.json`);
  life.push({seed,days:r.days,source:r.source,seconds:r.seconds,final:r.daily.at(-1),
    secondGeneration:r.second_generation.length,careerLevel:r.max_career_level,playerAge:r.player_age,
    passed:r.days===244&&r.invariants_passed&&r.complete_life_gate&&r.player_age===25});
}
const realtime=[];
for(const seed of [2301,7142,9027])for(const count of [9,21]){
  const r=await json(`docs/evaluations/realtime-0.5/${count}-${seed}/report.json`);
  realtime.push({seed,count,integritySha:r.integritySha,realSeconds:r.realSeconds,simulationMinutes:r.simulationMinutes,
    populationRange:[Math.min(...r.samples.map(s=>s.population)),Math.max(...r.samples.map(s=>s.population))],
    coverage:r.coverage,coverageScope:r.coverageScope,eligible:r.eligible,adopted:r.adopted,
    modelErrors:r.modelErrors,frameP95:r.frameP95,inference:r.inference,
    memory:{guardSampleIntervalMs:200,reportSampleIntervalMs:5000,
      observedWorkingSetPeakBytes:Math.max(...r.samples.map(s=>s.memory?.working_set_bytes??0)),
      lifetimePeakWorkingSetBytes:Math.max(...r.samples.map(s=>s.memory?.peak_working_set_bytes??0)),
      lifetimePeakPrivateBytes:Math.max(...r.samples.map(s=>s.memory?.peak_private_bytes??0)),
      kernelPeakCommitBytes:Math.max(...r.samples.map(s=>s.memory?.kernel_peak_commit_bytes??0)),
      allSamplesProtected:r.samples.length>0&&r.samples.every(s=>s.memory?.protected&&!s.memory.reason)},
    rendererErrors:r.errors.length,externalRendererRequests:r.externalRequests.length,
    passed:r.passed,checks:r.checks});
}
const portable=await json('docs/evaluations/portable-中文 路径-0.5/report.json');
const controls=await json('docs/evaluations/regression-window-0.5/report.json');
const replay=await json('docs/evaluations/regression-window-0.5/replay-verification.json');
const transparency=await json('docs/evaluations/rework-release-0.5/report.json');
const model=await json('docs/evaluations/regression-v5-on-v1b/summary.json');
const integration=await json('docs/evaluations/real-life-integration-final/summary.json');
const release=await json('dist/release-manifest.json');
const expectedIntegrity=release.files.find(f=>f.path==='desktop/integrity.json')?.sha256;
if(!expectedIntegrity||realtime.some(r=>r.integritySha!==expectedIntegrity))
  throw new Error('Continuous reports do not all match the current packaged resource identity');
const audit=await json('docs/evaluations/release-audit-0.5.json');
const memoryProtection=await json('docs/evaluations/memory-0.5/protection-report.json');
const memoryWindow=await json('docs/evaluations/memory-0.5/window/report.json');
const unit=await readFile(path.join(root,'docs/evaluations/life-unit-0.5.xml'),'utf8');
const testsuite=unit.match(/<testsuite\b[^>]*>/)?.[0]??'';
const number=name=>Number(testsuite.match(new RegExp('\\b'+name+'="(\\d+)"'))?.[1]??NaN);
const report={created:new Date().toISOString(),artifact:release.files[0],host:release.verificationHost,
  rules:{tests:number('tests'),failures:number('failures'),errors:number('errors')},
  portable:{readyMs:portable.readyMs,checks:portable.checks,normalExit:portable.wrapperExited&&!portable.forcedCleanup,
    completeProcessMemory:portable.completeProcessMemory,memory:portable.memory},
  controls:{samples:controls.inputLatencyMs.length,inputP95Ms:controls.inputP95,inputTargetMet:controls.inputTargetMet,checks:controls.checks},
  memoryProtection:{scope:memoryProtection.scope,checks:memoryProtection.checks},
  memoryWindow:{scope:memoryWindow.scope,checks:memoryWindow.checks},
  replay,life,realtime,transparency,
  realModelIntegration:integration,
  modelRegression:{classification:model.classification,gates:model.gates,passed:model.passed},
  packageAudit:audit,
  boundaries:['Rule longevity uses recorded test choices, not model inference; source differences documented in long-life-final/SCOPE.md',
    '8 GB kernel budget limits aggregate committed memory; physical working sets are sampled separately and sampling is not an instantaneous hard working-set cap',
    'Runtime performance fixtures prepare populations; population changes are recorded, not guaranteed constant',
    'General personality and memory targets remain unmet; no claim that all 80 composite requirements passed',
    'No fresh Windows account, system-wide network blocking, Windows 10 or other hardware verification'],
};
await writeFile(path.join(root,'docs/evaluations/final-summary.json'),JSON.stringify(report,null,2));
await writeFile(path.join(root,'docs/evaluations/realtime-0.5/summary.json'),JSON.stringify(realtime.map(r=>({
  seed:r.seed,count:r.count,passed:r.passed,coverage:r.coverage,modelErrors:r.modelErrors,
  frameP95:r.frameP95,inference:r.inference,memory:r.memory,realSeconds:r.realSeconds,
})),null,2));
console.log(JSON.stringify({artifact:report.artifact,rules:report.rules,life:life.map(r=>({seed:r.seed,passed:r.passed})),realtime:realtime.map(r=>({seed:r.seed,count:r.count,passed:r.passed})),modelQualityPassed:model.passed}));
