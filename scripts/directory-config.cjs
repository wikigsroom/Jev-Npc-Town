// Shared runtime files are populated by dedupe-unpacked.mjs after Electron builds.
const base = require('../package.json').build;
module.exports = {...base, extraResources: base.extraResources.filter(entry => ['content','licenses'].includes(entry.to))};
