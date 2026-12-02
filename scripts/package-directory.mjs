/** Populate immutable runtime resources directly as verified NTFS hard links. */
import {build,Platform,Arch} from 'electron-builder';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..');
await build({projectDir:root,targets:Platform.WINDOWS.createTarget('dir',Arch.x64),publish:'never',
 config:path.join(root,'scripts/directory-config.cjs')});
await import('./dedupe-unpacked.mjs');
