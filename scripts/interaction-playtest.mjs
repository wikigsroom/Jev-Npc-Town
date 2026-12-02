/** Own-app UI checks: actual clicks, paths, furniture transactions and queued actions. */
import {_electron as electron} from 'playwright-core';
import * as THREE from 'three';
import {mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..'),out=path.join(root,'docs/evaluations/interaction');await mkdir(out,{recursive:true});
const env={...process.env};delete env.ELECTRON_RUN_AS_NODE;
const app=await electron.launch({args:[root],cwd:root,env,timeout:60000});
let page;const report={checks:[],errors:[]};
function check(name,ok,detail){report.checks.push({name,ok,detail});if(!ok)throw new Error(name+' failed: '+JSON.stringify(detail));}
try{
  page=await app.firstWindow();page.on('pageerror',e=>report.errors.push(e.message));
  await page.waitForSelector('#loading',{state:'detached',timeout:60000});
  await page.getByRole('button',{name:'开始新生活',exact:true}).click({timeout:60000});
  await page.locator('input[name="name"]').fill('拾光');
  await page.locator('label:has(input[name="appearance"][value="2"])').click();
  await page.getByRole('button',{name:'推开家门',exact:true}).click();
  await page.waitForFunction(()=>window.__JEV_QA__?.state()?.has_game);
  const command=c=>page.evaluate(c=>window.__JEV_QA__.command(c),c);
  const state=()=>page.evaluate(()=>window.__JEV_QA__.state());
  await command({op:'pause',value:true});await page.waitForTimeout(600);
  let s=await state(),p=s.people.find(p=>p.id==='player');
  check('name and appearance',p.name==='拾光'&&p.appearance===2,{name:p.name,appearance:p.appearance});
  const box=await page.locator('#world').boundingBox(),cam=new THREE.OrthographicCamera(-19*box.width/box.height/2,19*box.width/box.height/2,9.5,-9.5,.1,200);
  cam.position.set(p.x+Math.sin(.62)*42,36,p.z+Math.cos(.62)*42);cam.lookAt(p.x,0,p.z);cam.updateMatrixWorld();
  function screen(x,y,z){const point=new THREE.Vector3(x,y,z).project(cam);return {x:box.x+(point.x*.5+.5)*box.width,y:box.y+(-point.y*.5+.5)*box.height};}
  const fridge=s.objects.find(o=>o.kind==='fridge'&&o.building==='home0'),point=screen(fridge.x,.8,fridge.z);
  await page.mouse.click(point.x,point.y);
  await page.locator('.context-menu').waitFor();
  check('3D furniture click',await page.locator('.context-title').innerText().then(t=>t.includes(fridge.name)),await page.locator('.context-title').innerText());
  await page.locator('.context-menu [data-do="interact"][data-kind="eat"]').click();
  await command({op:'pause',value:false});
  await page.waitForFunction(()=>window.__JEV_QA__.state().people.find(p=>p.id==='player').action?.phase==='active',null,{timeout:15000});
  await command({op:'pause',value:true});
  s=await state();p=s.people.find(p=>p.id==='player');check('walk to furniture',p.action?.kind==='eat',p.action);
  await page.getByRole('button',{name:'居民',exact:true}).click();
  await page.locator('[data-do="manage-house"][data-house="house1"]').click();
  await page.waitForFunction(()=>window.__JEV_QA__.state().current_household==='house1');
  await page.locator('[data-do="autonomy"]').click();
  await page.locator('[data-do="cancel-actor"]').click();
  await command({op:'action',actor:'n1',kind:'wait'});
  await command({op:'enqueue',actor:'n1',kind:'read'});
  await command({op:'enqueue',actor:'n1',kind:'shower'});
  await page.waitForTimeout(1700);
  check('household queue visible',await page.locator('.queue-row').count()===2,await page.locator('.queue-row').allTextContents());
  await page.locator('.queue-row').last().locator('[data-do="queue-move"][data-value="-1"]').click();
  await page.waitForFunction(()=>window.__JEV_QA__.state().people.find(p=>p.id==='n1').queue[0]?.kind==='shower');
  await page.screenshot({path:path.join(out,'household-queue.png')});
  check('queue reorder',true);
  await page.getByRole('button',{name:'关闭面板',exact:true}).click();
  await page.getByRole('button',{name:'布置',exact:true}).click();
  const before=(await state()).households.find(h=>h.id==='house0').money;
  const invalid=await command({op:'furniture',action:'buy',kind:'chair',x:0,z:0,rotation:0}).catch(error=>({ok:false,error:String(error)}));
  check('invalid placement rejected',invalid.ok===false,invalid);
  check('invalid placement no charge',(await state()).households.find(h=>h.id==='house0').money===before);
  await page.screenshot({path:path.join(out,'furniture.png')});
  await page.getByRole('button',{name:'关闭面板',exact:true}).click();
  await page.getByRole('button',{name:'存档',exact:true}).click();await page.getByRole('button',{name:'保存当前小镇',exact:true}).click();
  check('no renderer errors',report.errors.length===0,report.errors);
}catch(error){report.failure=String(error);process.exitCode=1;if(page)await page.screenshot({path:path.join(out,'failure.png')}).catch(()=>{});}
finally{await writeFile(path.join(out,'report.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));await app.close();}
