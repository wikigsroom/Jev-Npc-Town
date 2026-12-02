/** Gracefully stop this task's known test window only, retaining its partial evidence. */
import {readFile} from 'node:fs/promises';
import {chromium} from 'playwright-core';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..');
const out=path.join(root,process.argv[2]||'docs/evaluations/realtime-v4');
const [port]=String(await readFile(path.join(out,'JEV-NPC-data/profile/DevToolsActivePort'))).trim().split(/\r?\n/);
const browser=await chromium.connectOverCDP('http://127.0.0.1:'+port);
try {
 const page=browser.contexts()[0].pages().find(p=>p.url().startsWith('http://127.0.0.1:'));
 if(!page)throw new Error('Expected owned game page not found');
 const data=await page.evaluate(async()=>{const c=await window.jevDesktop.connection();return c.dataDir;});
 if(path.resolve(data)!==path.join(out,'JEV-NPC-data'))throw new Error('Unexpected data directory; refusing to close');
 await page.evaluate(()=>window.jevDesktop.quit()).catch(()=>{});
 console.log('Closed the owned realtime test game through its normal save-and-exit command.');
}finally{await browser.close().catch(()=>{});}
