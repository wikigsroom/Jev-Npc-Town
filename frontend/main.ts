import './style.css';
import {API} from './api';
import {TownScene} from './scene';
import {UI} from './ui';
import {GraphicsRecovery} from './graphics-recovery';
import type {Snapshot} from './types';

const api=new API(),scene=new TownScene(document.querySelector<HTMLCanvasElement>('#world')!),ui=new UI(api,scene);
scene.onPick=pick=>void ui.pick(pick);
scene.onHover=pick=>ui.hover(pick);
const keys=new Set<string>();let state:Snapshot|null=null,assetsReady=false,lastPoll=0,polling=false,lastHud=0,lastInput=0,lastFrame=performance.now(),inputWasActive=false,movementPollUntil=0;
const renderInterval=1000/60;let lastRender=lastFrame;
let movementSending=false,pendingMovement:{x:number;z:number}|null=null;
new GraphicsRecovery(api,()=>{keys.clear();inputWasActive=false;pendingMovement=null;},()=>ui.toast('画面已恢复。确认后点击 ▶ 继续。'));
const editable=()=>['INPUT','TEXTAREA','SELECT'].includes(document.activeElement?.tagName||'');
async function flushMovement(){
  if(movementSending||!pendingMovement)return;
  movementSending=true;
  const direction=pendingMovement;pendingMovement=null;
  try{
    await api.command({op:'input',...direction});
    lastPoll=0;void poll();
  }catch{}
  finally{movementSending=false;if(pendingMovement)void flushMovement();}
}
function sendMovement(){
  if(!api.graphicsAvailable||ui.menu||editable()||state?.mode!=='role')return;
  const x=(keys.has('d')?1:0)-(keys.has('a')?1:0),z=(keys.has('s')?1:0)-(keys.has('w')?1:0);
  const direction=scene.direction(x,z),length=Math.hypot(direction.x,direction.z)||1;
  movementPollUntil=performance.now()+160;
  pendingMovement={x:direction.x/length,z:direction.z/length};void flushMovement();
  inputWasActive=!!(x||z);lastInput=performance.now();
}
async function poll(){
  if(polling)return;polling=true;
  try{
    const previous=state;
    state=await api.request<Snapshot>('state'+(ui.panel==='tree'?'?debug=1':''));if(assetsReady)scene.setSnapshot(state);
    if(state.paused||state.mode!==previous?.mode||ui.menu){keys.clear();inputWasActive=false;}
    if(performance.now()-lastHud>400||ui.menu){ui.update(state);lastHud=performance.now();}
  }catch(error){if(performance.now()-lastPoll>3000)ui.toast((error as Error).message,'error');}
  finally{lastPoll=performance.now();polling=false;}
}
function frame(now:number){
  const dt=Math.min(.1,(now-lastFrame)/1000);lastFrame=now;
  if(now-lastPoll>(now<movementPollUntil?4:35))void poll();
  if(api.graphicsAvailable&&!ui.menu&&!editable()&&state){
    const x=(keys.has('d')?1:0)-(keys.has('a')?1:0),z=(keys.has('s')?1:0)-(keys.has('w')?1:0);
    if(state.mode==='manage'&&(x||z))scene.pan(x,z,dt);
    if(now-lastInput>80&&state.mode==='role'){
      if(x||z||inputWasActive)sendMovement();
      lastInput=now;
    }
  }
  // Bound GPU/scene work while keeping input and state polling on every RAF.
  // Retain the fractional interval; slow frames draw once without catch-up bursts.
  const renderElapsed=now-lastRender;
  if(api.graphicsAvailable&&renderElapsed>=renderInterval){lastRender=now-renderElapsed%renderInterval;scene.render();}
  requestAnimationFrame(frame);
}
document.addEventListener('keydown',e=>{
  if(!api.graphicsAvailable)return;
  if(editable())return;
  // Space/Enter on a focused DOM button belong to that control, not the clock.
  if([' ','Enter'].includes(e.key)&&document.activeElement?.closest('button'))return;
  const k=e.key.toLowerCase();keys.add(k);
  if(['w','a','s','d'].includes(k)&&!e.repeat)sendMovement();
  if([' ','w','a','s','d','e','f','r','escape'].includes(k))e.preventDefault();
  if(e.repeat)return;
  if(k==='e')void ui.interact();
  if(k==='f'&&!ui.menu)scene.focus();
  if(k==='r'&&ui.placing)scene.rotatePreview();
  if(k===' '&&!ui.menu&&ui.panel!=='build')void api.command({op:'pause',value:!state?.paused}).catch(e=>ui.toast(e.message));
  if(k==='escape'){
    if(ui.placing)ui.cancelPlacement();
    else if(document.querySelector('.context-menu'))document.querySelector('.context-menu')!.remove();
    else if(ui.panel)void ui.closePanel();
    else if(!ui.menu)void ui.handle('menu',{});
    else if(state?.has_game)void ui.handle('resume',{});
  }
});
document.addEventListener('keyup',e=>{const k=e.key.toLowerCase();keys.delete(k);if(['w','a','s','d'].includes(k))sendMovement();});
const syncBrowserFocus=()=>{
  // Electron owns native focus/minimize state; DOM focus can stay true while hidden.
  if(!window.jevDesktop)void api.command({op:'focus',value:document.hasFocus()&&!document.hidden}).catch(()=>{});
};
window.addEventListener('blur',()=>{keys.clear();inputWasActive=false;syncBrowserFocus();});
window.addEventListener('focus',syncBrowserFocus);
document.addEventListener('visibilitychange',()=>{if(document.hidden){keys.clear();inputWasActive=false;}syncBrowserFocus();});
ui.onStarted=()=>{keys.clear();scene.focus();void poll();};
async function boot(){
  try{
    await api.init();await poll();
    const progress=document.querySelector<HTMLProgressElement>('#loading progress')!;
    await scene.init(n=>{progress.value=n;progress.max=1;});
    assetsReady=true;
    if(state)scene.setSnapshot(state);
    scene.setQuality(localStorage.getItem('jev-quality')||'balanced');
    document.documentElement.style.setProperty('--text-scale',String(Number(localStorage.getItem('jev-font-size')||100)/100));
    await ui.init();document.querySelector('#loading')!.remove();
    if(!window.jevDesktop)await api.command({op:'focus',value:document.hasFocus()&&!document.hidden});
    window.__JEV_QA__={state:()=>state,metrics:()=>scene.metrics(),command:c=>api.command(c)};
    requestAnimationFrame(frame);
  }catch(error){document.querySelector('#loading p')!.textContent='小镇未能加载：'+(error as Error).message;console.error(error);}
}
void boot();
