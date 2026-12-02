/** Offline screening of two fixed, equal-weight label ensembles.
 * No model is loaded, fitted, or substituted in the shipping runtime.
 */
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const modes = ['native', 'opaque', 'numeric', 'text-only', 'neutral-label'];
const sources = ['label-diagnostic-v6', 'label-diagnostic-v6-full'];
const outputArg = process.argv.slice(2).find(arg => arg.startsWith('--out='));
if (process.argv.length !== 3 || !outputArg) throw new Error('Use --out=<fresh project-local directory>');
const out = path.resolve(root, outputArg.slice(6));
if (!out.startsWith(root + path.sep) || fs.existsSync(out)) throw new Error('Output must be fresh and inside this project');
fs.mkdirSync(out, {recursive: true});
const read = file => JSON.parse(fs.readFileSync(file, 'utf8'));
const hash = file => crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const write = (file, value) => fs.writeFileSync(path.join(out, file), JSON.stringify(value, null, 2) + '\n', {flag: 'wx'});
const softmax = logits => {
  const exp = logits.map(value => Math.exp(value - Math.max(...logits)));
  const total = exp.reduce((a, b) => a + b, 0);
  return exp.map(value => value / total);
};
const winner = (ids, values) => ids[values.indexOf(Math.max(...values))];
const mean = values => values.reduce((a, b) => a + b, 0) / values.length;
const groups = new Set(['development', 'production']);

write('protocol.json', {
  classification: 'Offline development screening, with previously observed production obligations reported separately; no new acceptance evidence',
  script_sha256: hash(fileURLToPath(import.meta.url)),
  sources, modes, methods: ['mean-probability', 'mean-logit-then-softmax'],
  parameters: 'All five previously recorded label modes have weight 1/5. No subset selection, learned weights, temperature, or threshold fitting.',
  thresholds: {paired_target_probability_increase: 0.05},
  invariants: 'Align candidates by original IDs. Require identical cases and candidate sets in all modes. Validate stored probabilities against logits.',
  limitations: 'These two experimental adapters are not shipping v5. Cached CUDA results cannot establish CPU latency, RAM cost, or new unseen quality.'
});

const allSummaries = [];
for (const source of sources) {
  const dir = path.join(root, 'docs', 'evaluations', source);
  const cases = read(path.join(dir, 'cases.json'));
  assert.equal(new Set(cases.map(c => c.id)).size, cases.length, 'Duplicate case IDs');
  const files = Object.fromEntries(modes.map(mode => [mode, read(path.join(dir, mode + '.json'))]));
  const maps = Object.fromEntries(modes.map(mode => [mode, new Map(files[mode].rows.map(row => [row.id, row]))]));
  for (const mode of modes) {
    assert.equal(files[mode].rows.length, cases.length);
    assert.equal(maps[mode].size, cases.length);
  }
  const aligned = cases.map(c => {
    assert(groups.has(c.group));
    const ids = c.candidates.map(option => option.id);
    assert.equal(new Set(ids).size, ids.length);
    const variants = modes.map(mode => {
      const row = maps[mode].get(c.id);
      assert(row, `${mode}: missing ${c.id}`);
      assert.equal(row.group, c.group); assert.equal(row.category, c.category);
      const r = row.result;
      assert.deepEqual([...r.candidate_ids].sort(), [...ids].sort());
      assert.equal(r.logits.length, ids.length); assert.equal(r.probabilities.length, ids.length);
      assert(r.logits.every(Number.isFinite));
      assert(r.probabilities.every(p => Number.isFinite(p) && p >= 0 && p <= 1));
      assert(Math.abs(r.probabilities.reduce((a, b) => a + b, 0) - 1) < 1e-5);
      const expected = softmax(r.logits);
      assert(expected.every((p, i) => Math.abs(p - r.probabilities[i]) < 1e-5), 'Stored scores do not match raw logits');
      const positions = ids.map(id => r.candidate_ids.indexOf(id));
      const probabilities = positions.map(i => r.probabilities[i]);
      const logits = positions.map(i => r.logits[i]);
      assert.equal(r.id, winner(ids, probabilities));
      assert.equal(row.accepted, c.acceptable === null ? null : c.acceptable.includes(r.id));
      return {mode, choice: r.id, probabilities, logits};
    });
    return {case: c, ids, variants};
  });

  const summarize = rows => {
    const byId = new Map(rows.map(row => [row.id, row]));
    const counts = selected => ({accepted: selected.filter(row => row.accepted === true).length,
      count: selected.filter(row => row.accepted !== null).length});
    const categories = {};
    for (const c of cases) {
      const key = `${c.group}/${c.category}`;
      if (!(key in categories)) categories[key] = counts(rows.filter(row => row.group === c.group && row.category === c.category));
    }
    const pairs = [...new Set(cases.filter(c => c.pair).map(c => c.pair))].sort().map(id => {
      const pair = cases.filter(c => c.pair === id);
      assert.equal(pair.length, 2);
      const low = pair.find(c => c.variant === 'low'); const high = pair.find(c => c.variant === 'high');
      assert(low && high); assert.equal(low.target, high.target);
      assert.deepEqual(low.candidates, high.candidates, 'Paired comparisons must hold alternatives fixed');
      const targetProbability = c => {
        const row = byId.get(c.id); const index = row.candidate_ids.indexOf(c.target);
        assert(index >= 0); return row.probabilities[index];
      };
      const lowProbability = targetProbability(low); const highProbability = targetProbability(high);
      return {id, category: low.category, low: lowProbability, high: highProbability,
        delta: highProbability - lowProbability, passed: highProbability - lowProbability >= 0.05};
    });
    const native = maps.native;
    return {
      development: counts(rows.filter(row => row.group === 'development')),
      production_obligations: counts(rows.filter(row => row.group === 'production')),
      categories,
      directions: Object.fromEntries(['trait', 'memory'].map(kind => {
        const selected = pairs.filter(pair => pair.id.includes(kind));
        return [kind, {passed: selected.filter(p => p.passed).length, positive: selected.filter(p => p.delta > 0).length, count: selected.length}];
      })),
      changed_choices: rows.filter(row => row.choice !== native.get(row.id).result.id).map(row => ({id: row.id,
        group: row.group, before: native.get(row.id).result.id, after: row.choice,
        accepted_before: native.get(row.id).accepted, accepted_after: row.accepted})),
      regressions: rows.filter(row => native.get(row.id).accepted === true && row.accepted === false).map(row => row.id),
      improvements: rows.filter(row => native.get(row.id).accepted === false && row.accepted === true).map(row => row.id),
      pairs
    };
  };

  const results = [];
  for (const method of ['native', 'mean-probability', 'mean-logit-then-softmax']) {
    const rows = aligned.map(({case: c, ids, variants}) => {
      const probabilities = method === 'native' ? variants[0].probabilities
        : method === 'mean-probability' ? ids.map((_, i) => mean(variants.map(v => v.probabilities[i])))
          : softmax(ids.map((_, i) => mean(variants.map(v => v.logits[i]))));
      const choice = winner(ids, probabilities);
      return {id: c.id, group: c.group, category: c.category, candidate_ids: ids, choice, probabilities,
        accepted: c.acceptable === null ? null : c.acceptable.includes(choice),
        ...(method === 'native' ? {} : {component_choices: Object.fromEntries(variants.map(v => [v.mode, v.choice]))})};
    });
    const summary = summarize(rows);
    write(`${source}-${method}.json`, {source, method, summary, rows});
    results.push({method, ...summary});
  }
  const sourceReport = {
    source, weight_hashes: read(path.join(dir, 'protocol.json')).weights_sha256,
    input_hashes: Object.fromEntries(['cases.json', 'protocol.json', ...modes.map(m => m + '.json')].map(file => [file, hash(path.join(dir, file))])),
    case_count: cases.length, results
  };
  allSummaries.push(sourceReport);
  console.log(JSON.stringify({source, methods: results.map(r => ({method: r.method, development: r.development,
    production_obligations: r.production_obligations, directions: r.directions, regressions: r.regressions, improvements: r.improvements}))}));
}
write('summary.json', {classification: 'Offline screening only; shipping v5 unchanged', sources: allSummaries});
