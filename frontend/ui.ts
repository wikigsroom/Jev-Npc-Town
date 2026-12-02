import type {API} from './api';
import type {Snapshot,Person,DecisionRecord,DecisionPage,PersonProfile} from './types';
import {renderDecisions} from './decision-ui';
import {renderFamily} from './family-ui';
import type {TownScene,Pick} from './scene';

const escape=(value:unknown)=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]!));
const ageNames:Record<string,string>={infant:'婴儿',toddler:'幼儿',child:'儿童',teen:'青少年',adult:'成年',elder:'老年'};
const jobs:Record<string,string>={shop:'杂货店员',cafe:'咖啡厨师',workshop:'工坊匠人'};
const icon=(name:string)=>'<img class="ui-icon" src="./art/ui-'+name+'.webp" alt="">';
const clock=(time:number)=>String(Math.floor(time%1440/60)).padStart(2,'0')+':'+String(Math.floor(time%60)).padStart(2,'0');
const money=(n:number)=>(n/100).toLocaleString('zh-CN',{maximumFractionDigits:0});
const portrait=(p:Person)=>'./art/'+(p.stage==='adult'?'portrait-'+p.appearance:'age-'+(p.sex==='f'?0:1)+'-'+['infant','toddler','child','teen','adult','elder'].indexOf(p.stage))+'.webp';

export class UI {
  state:Snapshot|null=null;menu=true;panel='';selected='player';actorId='player';context='';saves:any[]=[];lastNotice='';
  menuPage='main';placing:string|null=null;movingObject:string|null=null;editPreviousPause=false;lastPanelUpdate=0;lastMemoryError='';lastStorageError='';
  decisionActor='';decisionSelected='';decisionRecords:DecisionRecord[]=[];decisionCursor:number|null=null;
  decisionLoading=false;decisionVersion=-1;lastDecisionPoll=0;decisionWorld='';decisionBranch='';decisionHistoryComplete=false;
  family:PersonProfile|null=null;familyTab='kin';familyBefore:number|null=null;familyPages={children:0,partners:0,wards:0};
  familyError='';familyRequest:AbortController|null=null;lastFamilyPoll=0;familyMarkup='';
  familyWorld='';familyBranch='';
  archivePage=0;
  hud=document.querySelector<HTMLDivElement>('#hud')!;panels=document.querySelector<HTMLDivElement>('#panels')!;
  toastRoot=document.querySelector<HTMLDivElement>('#toasts')!;onStarted=()=>{};
  constructor(public api:API,public scene:TownScene){
    document.addEventListener('click',event=>{const button=(event.target as HTMLElement).closest<HTMLElement>('[data-do]');if(button&&!button.hasAttribute('disabled'))void this.handle(button.dataset.do!,button.dataset);});
    document.addEventListener('submit',event=>{const form=event.target as HTMLFormElement;if(form.id==='new-game'){event.preventDefault();void this.start(new FormData(form));}});
  }
  async init(){await this.refreshSaves();this.renderMenu();}
  async refreshSaves(){try{this.saves=(await this.api.request('saves')).saves;}catch(error){this.toast(String(error),'error');}}
  update(s:Snapshot){
    this.state=s;
    if(this.panel!=='family'&&(this.family||this.familyRequest))this.clearFamily();
    const status=document.querySelector('#model-ready');
    if(status)status.textContent=s.model.loaded?'街道已就绪，居民正在等待你。':s.model.error||'正在唤醒本地居民…';
    const retry=document.querySelector<HTMLElement>('#menu-model-retry');if(retry)retry.hidden=!s.model.error;
    const memoryError=s.memory?.reason||s.model.error||'';
    if(memoryError&&memoryError!==this.lastMemoryError){this.toast(memoryError,'error');this.lastMemoryError=memoryError;}
    if(!memoryError)this.lastMemoryError='';
    const storageError=s.storage?.error||'';
    const storageChanged=storageError!==this.lastStorageError;
    if(storageError&&storageChanged)this.toast(storageError,'error');
    this.lastStorageError=storageError;
    if(storageChanged&&this.panel==='saves')this.renderPanel();
    const usage=document.querySelector('#memory-usage');
    if(usage&&s.memory)usage.textContent='游戏总内存 '+(s.memory.working_set_bytes/1e9).toFixed(2)+' / 10 GB · 内存保护已启用';
    document.querySelectorAll<HTMLButtonElement>('[data-requires-model]').forEach(b=>b.disabled=!s.model.loaded);
    if(this.menu)return;
    if(this.panel==='person'&&!s.people.some(p=>p.id===this.selected)&&s.archive.some(p=>p.id===this.selected))void this.showFamily(this.selected);
    this.renderHud();
    const avatar=this.hud.querySelector<HTMLImageElement>('.portrait');const player=s.people.find(p=>p.id==='player');if(avatar&&player)avatar.src=portrait(player);
    if(this.panel==='decisions'&&(s.id!==this.decisionWorld||s.decision_branch!==this.decisionBranch)){
      this.decisionRecords=[];this.decisionSelected='';this.decisionCursor=null;this.decisionVersion=-1;this.decisionHistoryComplete=false;
      this.decisionWorld=s.id;this.decisionBranch=s.decision_branch;this.renderPanel();
    }
    if(this.panel==='decisions'&&s.decision_revision!==this.decisionVersion&&performance.now()-this.lastDecisionPoll>1200&&!this.decisionLoading)void this.refreshDecisions();
    if(this.panel==='family'){
      if(this.familyWorld&&(this.familyWorld!==s.id||this.familyBranch!==s.decision_branch)){
        this.clearFamily();this.selected=s.archive.some(p=>p.id===this.selected)?this.selected:'player';this.renderPanel();
      }
      if(!this.familyRequest&&!this.familyError&&performance.now()-this.lastFamilyPoll>2000)void this.refreshFamily();
    }
    if(this.panel&&performance.now()-this.lastPanelUpdate>1500&&!['build','settings','saves','decisions','family'].includes(this.panel)){
      const container=this.panels.querySelector('.drawer-body');const scroll=container?.scrollTop||0;
      this.renderPanel();if(container)this.panels.querySelector('.drawer-body')!.scrollTop=scroll;
    }
    const n=s.notices.at(-1);if(n&&n.id!==this.lastNotice){this.lastNotice=n.id;this.toast(n.text,n.kind);}
  }
  renderMenu(){
    document.querySelector('#app')!.classList.add('in-menu');this.scene.labels.hidden=true;this.hud.innerHTML='';
    if(this.menuPage==='new'){
      this.panels.innerHTML='<section class="menu-backdrop"><div class="new-game-sheet"><button class="text-button" data-do="menu-back">← 返回</button><p class="eyebrow">在这里，开始一段日常</p><h1>成为邻居</h1><p class="muted">你可以走进每条街道。其余人的人生，会按各自的节奏展开。</p><form id="new-game"><label>你的名字<input name="name" maxlength="16" value="旅人" autocomplete="off" required></label><label>小镇种子<input name="seed" type="number" value="2301" min="1" max="2147483647" required></label><label>居民成长速度<select name="life_scale"><option value="1">标准 · 一代约 48–61 个小镇日</option><option value="2">两倍成长</option><option value="4">四倍成长</option><option value="8">八倍成长 · 更快看见代际变化</option></select></label><p class="footnote">你的角色保持成年。成长速度在新建后固定；退出、暂停和窗口失焦时，小镇时间都会停止。</p><button class="primary wide" data-requires-model '+(!this.state?.model.loaded?'disabled':'')+'>推开家门</button></form></div></section>';
      this.panels.querySelector('form label')!.insertAdjacentHTML('afterend','<fieldset class="appearance-picks"><legend>你的样子</legend>'+Array.from({length:9},(_,i)=>'<label><input type="radio" name="appearance" value="'+i+'" '+(i===0?'checked':'')+'><img src="./art/portrait-'+i+'.webp" alt="外观 '+(i+1)+'"></label>').join('')+'</fieldset>');
      return;
    }
    this.panels.innerHTML='<section class="menu-backdrop"><div class="brand-top">JEV-NPC <span>一座会生长的小镇</span></div><div class="menu-copy"><p class="eyebrow">一座小镇，许多种人生。</p><h1>潮汐里</h1><p class="menu-subtitle">有的人刚来，有的人将远行。<br>而你，恰好住在他们的故事里。</p><div class="menu-actions">'+
      (this.state?.has_game?'<button class="primary" data-do="resume">回到小镇</button>':this.saves.length?'<button class="primary" data-do="continue" data-requires-model>继续生活</button>':'')+
      '<button class="'+(this.saves.length?'secondary':'primary')+'" data-do="new-page" data-requires-model>开始新生活</button><button class="text-button" data-do="menu-saves">我的小镇</button><button class="text-button" data-do="quit">退出</button></div><p id="model-ready" class="footnote">正在唤醒本地居民…</p><button id="menu-model-retry" class="text-button" data-do="restart-model" hidden>释放内存后重新唤醒居民</button></div><div class="menu-footer"><span>故事保存在你的电脑里 · 无需联网</span><span>Windows 便携版 / 0.6.2</span></div></section>';
    if(this.state)this.update(this.state);
  }
  async start(form:FormData){
    try{
      const seed=Number(form.get('seed')),name=String(form.get('name'));
      await this.api.request('new',{seed,name,appearance:Number(form.get('appearance')),life_scale:Number(form.get('life_scale')),slot:'town-'+Date.now(),title:'潮汐里 · '+name});
      this.enterTown();this.toast('欢迎来到潮汐里。WASD 移动，E 与附近的人或物互动。');
    }catch(error){this.toast((error as Error).message,'error');}
  }
  enterTown(){this.clearFamily();this.menu=false;this.menuPage='main';this.panel='';this.context='';this.panels.innerHTML='';document.querySelector('#app')!.classList.remove('in-menu');this.scene.labels.hidden=false;this.scene.focus();this.onStarted();}
  actor(){const s=this.state;return s?.mode==='manage'&&s.people.some(p=>p.id===this.actorId&&p.household===s.current_household)?this.actorId:'player';}
  renderHud(){
    const s=this.state!,p=s.people.find(p=>p.id==='player')!,hh=s.households.find(h=>h.id===p.household)!;
    const residents=s.people.filter(p=>p.presence==='resident'&&p.id!=='player').length,visitors=s.people.filter(p=>p.presence==='visitor').length;
    const needs=Object.entries(s.needs).map(([k,label])=>'<div class="need"><span>'+label+'</span><i class="meter"><b style="width:'+p.needs[k]+'%;background:'+(p.needs[k]<25?'#B86645':'#6C8576')+'"></b></i></div>').join('');
    this.hud.innerHTML='<header class="topbar"><button class="wordmark" data-do="menu">潮汐里<small>JEV-NPC</small></button><div class="town-clock"><span>第 '+s.day+' 日</span><strong>'+clock(s.time)+'</strong><span>'+s.weather+'</span></div><button class="population" data-do="panel" data-panel="community">'+residents+' 位居民 <em>·</em> '+visitors+' 位来客</button><div class="time-controls"><button title="暂停 / 继续（空格）" data-do="pause" aria-label="'+(s.paused?'继续':'暂停')+'">'+(s.paused?'▶':'Ⅱ')+'</button>'+(s.mode==='manage'?[1,2,3].map(n=>'<button class="'+(s.speed===n?'active':'')+'" data-do="speed" data-value="'+n+'">'+n+'×</button>').join(''):'<span>1×</span>')+'</div></header>'+
      '<div class="rail">'+[['journal','journal','日记'],['growth','growth','成长'],['community','community','居民'],['build','furniture','布置'],['saves','save','存档'],['settings','settings','设置']].map(([panel,img,title])=>'<button data-do="panel" data-panel="'+panel+'" class="'+(this.panel===panel?'active':'')+'" title="'+title+'" aria-label="'+title+'">'+icon(img)+'<span>'+title+'</span></button>').join('')+'</div>'+
      '<section class="player-strip"><button class="portrait-button" data-do="person" data-id="player" aria-label="查看我的成长"><img class="portrait" src="./art/portrait-0.webp" alt="你的角色"></button><div class="player-info"><div class="player-name"><strong>'+escape(p.name)+'</strong><span>¤ '+money(hh.money-hh.reserved_money)+'</span></div><p class="action-line">'+(p.action?(p.action.phase==='walking'?'正前往 · ':p.action.phase==='consent'?'正在等待回应 · ':'')+p.action.name:'这一刻，由你决定。')+(p.action?' <button data-do="cancel" title="取消行动">×</button>':'')+'</p><div class="needs-grid">'+needs+'</div></div></section>'+
      '<div class="mode-controls"><button data-do="mode" class="'+(s.mode==='role'?'active':'')+'">'+(s.mode==='role'?'漫游 · 操控自己':'观察 · 看小镇生活')+'</button><button data-do="follow" title="跟随自己（F）">⌖</button></div>'+
      '<div id="target-tip" class="target-tip"></div><div class="control-hint">WASD '+(s.mode==='role'?'移动':'平移视角')+' <span>·</span> E 互动 <span>·</span> 右键拖动转向 <span>·</span> 滚轮缩放</div>'+
      (s.paused?'<div class="pause-indicator">'+(this.panel==='build'?'布置中 · 时间暂停':'时间暂停')+'</div>':!s.focused?'<div class="pause-indicator">窗口失焦 · 时间暂停</div>':'');
  }
  showPerson(id:string){
    if(!this.state?.people.some(p=>p.id===id)){void this.showFamily(id);return;}
    this.clearFamily();this.selected=id;this.scene.selected=id;this.panel='person';this.renderPanel();
  }
  clearFamily(){
    this.familyRequest?.abort();this.familyRequest=null;this.family=null;this.familyError='';this.familyBefore=null;
    this.familyPages={children:0,partners:0,wards:0};this.lastFamilyPoll=0;this.familyMarkup='';this.familyWorld='';this.familyBranch='';
  }
  async showFamily(id:string){
    if(this.panel==='family'&&this.selected===id&&this.family)return;
    const tab=this.panel==='family'?this.familyTab:'kin';this.clearFamily();this.familyTab=tab;
    this.selected=id;this.panel='family';this.renderPanel();await this.refreshFamily();
  }
  async refreshFamily(){
    this.familyRequest?.abort();const request=new AbortController();this.familyRequest=request;
    const actor=this.selected,world=this.state?.id,branch=this.state?.decision_branch;
    this.familyWorld=world||'';this.familyBranch=branch||'';
    this.lastFamilyPoll=performance.now();this.familyError='';
    const query=new URLSearchParams({actor,...Object.fromEntries(Object.entries(this.familyPages).map(([key,value])=>[key,String(value)]))});
    if(this.familyBefore!==null)query.set('before',String(this.familyBefore));
    try{
      const profile=await this.api.request<PersonProfile>('person?'+query,undefined,request.signal);
      if(this.panel!=='family'||request!==this.familyRequest||actor!==this.selected||world!==this.state?.id||branch!==this.state?.decision_branch)return;
      if(profile.world!==world||profile.branch!==branch)return;
      this.family=profile;this.familyPages={children:profile.children.page,partners:profile.partners.page,wards:profile.wards.page};
    }catch(error){if(!request.signal.aborted&&request===this.familyRequest)this.familyError=(error as Error).message;}
    finally{
      if(request===this.familyRequest){
        this.familyRequest=null;
        if(this.panel==='family')this.renderFamilyPanel();
      }
    }
  }
  renderFamilyPanel(){
    const s=this.state;if(!s)return;
    const html=renderFamily(this.family,this.familyTab,s,this.familyError,!!this.familyRequest);
    const body=this.panels.querySelector<HTMLElement>('.drawer-body');
    if(!body){this.renderPanel();return;}
    if(this.familyMarkup!==html){
      const scroll=body.scrollTop,focused=document.activeElement as HTMLElement|null;
      const attributes=focused&&body.contains(focused)?Object.entries(focused.dataset):null;
      body.innerHTML=html;this.familyMarkup=html;body.scrollTop=scroll;
      if(attributes)Array.from(body.querySelectorAll<HTMLElement>('[data-do]')).find(el=>attributes.every(([key,value])=>el.dataset[key]===value))?.focus({preventScroll:true});
    }
    const heading=this.panels.querySelector('h2');if(heading)heading.textContent=this.family?.person.name||s.archive.find(p=>p.id===this.selected)?.name||'人物档案';
  }
  async showDecisions(actor:string,id=''){
    this.clearFamily();
    this.decisionRecords=[];this.decisionCursor=null;this.decisionVersion=-1;this.decisionHistoryComplete=false;
    this.decisionActor=actor;this.decisionWorld=this.state?.id||'';this.decisionBranch=this.state?.decision_branch||'';this.decisionSelected=id;this.selected=actor;this.scene.selected=actor;
    this.panel='decisions';this.renderPanel();await this.refreshDecisions(false,id);
  }
  async refreshDecisions(append=false,exact=''){
    if(this.decisionLoading)return;
    const actor=this.decisionActor,world=this.decisionWorld,branch=this.decisionBranch;this.decisionLoading=true;this.lastDecisionPoll=performance.now();
    try{
      const page=await this.api.request<DecisionPage>('decisions?actor='+encodeURIComponent(actor)+(append&&this.decisionCursor!==null?'&before='+this.decisionCursor:''));
      if(actor!==this.decisionActor||world!==this.state?.id||branch!==this.state?.decision_branch)return;
      const entries=new Map(this.decisionRecords.map(r=>[r.id,r]));page.records.forEach(r=>entries.set(r.id,r));
      const focused=exact||this.decisionSelected;
      if(focused&&!page.records.some(r=>r.id===focused)){
        const selected=await this.api.request<DecisionPage>('decisions?actor='+encodeURIComponent(actor)+'&decision='+encodeURIComponent(focused));
        selected.records.forEach(r=>entries.set(r.id,r));
      }
      if(actor!==this.decisionActor||world!==this.state?.id||branch!==this.state?.decision_branch)return;
      this.decisionRecords=[...entries.values()].sort((a,b)=>b.order-a.order);
      if(!this.decisionHistoryComplete&&(append||this.decisionCursor===null||this.decisionRecords.length<=30)){
        this.decisionCursor=page.next_before;if(page.next_before===null)this.decisionHistoryComplete=true;
      }
      this.decisionVersion=page.revision;
      if(!this.decisionSelected)this.decisionSelected=page.records[0]?.id||'';
    }catch(error){this.toast((error as Error).message,'error');}
    finally{
      this.decisionLoading=false;
      if(this.panel==='decisions'&&actor===this.decisionActor){
        const scroll=this.panels.querySelector('.drawer-body')?.scrollTop||0;
        const open=[...this.panels.querySelectorAll<HTMLDetailsElement>('details[open][data-preserve]')].map(d=>d.dataset.preserve);
        this.renderPanel();this.panels.querySelector('.drawer-body')!.scrollTop=scroll;
        this.panels.querySelectorAll<HTMLDetailsElement>('details[data-preserve]').forEach(d=>{d.open=open.includes(d.dataset.preserve);});
      }
    }
  }
  hover(pick:Pick|null){
    const tip=document.querySelector('#target-tip');if(!tip||!this.state)return;
    const label=pick?.kind==='person'?this.state.people.find(p=>p.id===pick.id)?.name:pick?.kind==='object'?this.state.objects.find(p=>p.id===pick.id)?.name:pick?.kind==='building'?this.state.buildings.find(p=>p.id===pick.id)?.name:'';
    tip.textContent=label?label+' · 点击查看':'';
  }
  async pick(pick:Pick){
    if(this.menu)return;
    if(this.placing&&this.scene.placement){
      const p=this.scene.placement;
      try{await this.api.command({op:'furniture',action:this.movingObject?'move':'buy',object:this.movingObject,kind:this.placing,x:p.x,z:p.z,rotation:this.scene.ghostRotation});this.toast('已放置。');this.cancelPlacement();}
      catch(error){this.toast((error as Error).message,'error');}
      return;
    }
    if(pick.kind==='person'&&pick.id)this.showPerson(pick.id);
    else if(pick.kind==='object'&&pick.id){this.context=pick.id;this.scene.selected=pick.id;await this.openContext(pick.id);}
    else if(pick.kind==='building'&&pick.id){this.selected=pick.id;this.scene.selected=pick.id;this.panel='building';this.renderPanel();}
    else if(this.state?.mode==='role')try{await this.api.command({op:'walk',x:pick.point.x,z:pick.point.z});}catch(error){this.toast((error as Error).message,'error');}
  }
  async interact(){
    const s=this.state;if(!s||this.menu||this.panel==='build')return;
    const p=s.people.find(p=>p.id==='player')!;
    const candidates=[...s.people.filter(q=>q.id!=='player').map(q=>({id:q.id,x:q.x,z:q.z})),...s.objects];
    candidates.sort((a,b)=>Math.hypot(a.x-p.x,a.z-p.z)-Math.hypot(b.x-p.x,b.z-p.z));
    const selected=candidates.find(q=>q.id===this.scene.selected);
    const target=selected&&Math.hypot(selected.x-p.x,selected.z-p.z)<5?selected:candidates[0];
    if(target)await this.openContext(target.id);
  }
  async openContext(id:string){
    try{
      const options=await this.api.request<{kind:string;name:string;enabled:boolean;reason:string}[]>('context?target='+encodeURIComponent(id)+'&actor='+encodeURIComponent(this.actor()));
      const name=this.state?.people.find(p=>p.id===id)?.name||this.state?.objects.find(o=>o.id===id)?.name||'';
      this.context=id;
      document.querySelector('.context-menu')?.remove();
      const div=document.createElement('section');div.className='context-menu';
      div.innerHTML='<div class="context-title">'+escape(name)+'<button data-do="close-context" aria-label="关闭互动">×</button></div>'+options.map(o=>'<button data-do="interact" data-kind="'+o.kind+'" data-id="'+id+'" '+(!o.enabled?'disabled':'')+' title="'+escape(o.reason)+'">'+o.name+'</button>').join('');
      if(this.panel==='build'&&this.state?.objects.find(o=>o.id===id)?.building==='home0')div.innerHTML+='<hr><button data-do="move-item" data-id="'+id+'">移动</button><button data-do="rotate-item" data-id="'+id+'">旋转 90°</button><button data-do="sell-item" data-id="'+id+'">出售（退回半价）</button>';
      document.querySelector('#app')!.append(div);
      for(const button of div.querySelectorAll<HTMLButtonElement>('[data-do="interact"]')){
        const queue=button.cloneNode(true) as HTMLButtonElement;queue.dataset.do='enqueue';queue.textContent=button.textContent+' · 加入队列';queue.className='queue-add';button.after(queue);
      }
    }catch(error){this.toast((error as Error).message,'error');}
  }
  async openPanel(panel:string){
    if(panel===this.panel){await this.closePanel();return;}
    if(this.panel==='build')await this.closePanel();
    this.clearFamily();
    this.panel=panel;
    if(panel==='build'){this.editPreviousPause=this.state?.paused||false;await this.api.command({op:'pause',value:true});this.scene.editing=true;this.scene.focus('home0');this.scene.zoom=16;this.scene.resize();}
    if(panel==='saves')await this.refreshSaves();
    if(panel==='growth')this.selected='player';
    this.renderPanel();
  }
  async closePanel(){
    this.clearFamily();
    if(this.panel==='build'){this.cancelPlacement();this.scene.editing=false;await this.api.command({op:'pause',value:this.editPreviousPause});}
    this.panel='';this.panels.innerHTML='';document.querySelector('.context-menu')?.remove();
    if(this.menu)this.renderMenu();
  }
  cancelPlacement(){this.placing=null;this.movingObject=null;this.scene.preview(null);document.querySelector('#placement-tip')?.remove();}
  renderPanel(){
    const s=this.state;if(!s)return;this.lastPanelUpdate=performance.now();
    const p=s.people.find(p=>p.id===this.selected)||s.people.find(p=>p.id==='player')!;
    let title='',eyebrow='',html='';
    if(this.panel==='family'){
      title=this.family?.person.name||s.archive.find(p=>p.id===this.selected)?.name||'人物档案';eyebrow='一代又一代，故事相连';
      html=renderFamily(this.family,this.familyTab,s,this.familyError,!!this.familyRequest);
    }else if(this.panel==='decisions'){
      title=(s.archive.find(p=>p.id===this.decisionActor)?.name||'居民')+'的决定';eyebrow='每一个决定，都有来处';
      html=renderDecisions(this.decisionRecords,this.decisionSelected,this.decisionCursor,this.decisionLoading);
    }else if(this.panel==='person'||this.panel==='growth'){
      title=p.name;eyebrow=p.id==='player'?'你的生活':'一位邻居的人生';html=this.personPanel(p);
    }else if(this.panel==='community'){
      title='街坊邻里';eyebrow='来来往往，都是生活';
      html='<p class="muted">'+s.people.filter(p=>p.id!=='player'&&p.presence==='resident').length+' 位居民 · '+s.people.filter(p=>p.presence==='visitor').length+' 位来客</p><div class="resident-list">'+s.people.map(p=>'<button data-do="person" data-id="'+p.id+'"><img src="./art/portrait-'+p.appearance+'.webp" alt=""><span><strong>'+escape(p.name)+'</strong><small>'+ageNames[p.stage]+' · '+(p.id==='player'?'你':p.presence==='visitor'?'来访中':p.action?.name||'稍作停留')+'</small></span><i>↗</i></button>').join('')+'</div><h3>小镇的年轮</h3><p>镇内出生 '+s.town.births+' · 镇外出生 '+(s.town.outside_births||0)+'<br>迁入 '+s.town.immigrations+' · 迁出 '+s.town.emigrations+' · 离世 '+s.town.deaths+'</p><button class="secondary wide" data-do="tree">查看小镇决策树</button>';
    }else if(this.panel==='journal'){
      title='小镇日记';eyebrow='日子会留下痕迹';
      html='<div class="journal">'+s.events.slice().reverse().map(e=>'<article><time>第 '+(Math.floor(e.time/1440)+1)+' 日 · '+clock(e.time)+'</time><p>'+escape(e.text)+'</p></article>').join('')+'</div>';
    }else if(this.panel==='building'){
      const b=s.buildings.find(b=>b.id===this.selected)!;title=b.name;eyebrow=b.kind==='house'?'一盏灯，一个家':'小镇公共空间';
      const hh=s.households.find(h=>h.home===b.id);
      html='<p class="muted">'+(b.kind==='house'?(hh?'住户：'+hh.members.map(id=>s.people.find(p=>p.id===id)?.name||'').join('、'):'这座房子正在等待新的住户。'):'这里可以工作、学习，或遇见邻居。')+'</p>'+
        (b.id==='home0'?'<button class="primary wide" data-do="panel" data-panel="build">布置我的家</button>':'')+
        (jobs[b.kind]?'<button class="primary wide" data-do="job" data-job="'+b.kind+'">应聘'+jobs[b.kind]+'</button>':'')+
        '<h3>可以使用的物件</h3><div class="action-list">'+s.objects.filter(o=>o.building===b.id).map(o=>'<button data-do="object" data-id="'+o.id+'">'+o.name+'<span>↗</span></button>').join('')+'</div>';
    }else if(this.panel==='build'){
      title='把这里，布置成家';eyebrow='布置期间，小镇时间暂停';
      html='<p class="muted">选择家具后，在家中点击放置。R 旋转，Esc 取消。点击已有家具可移动或出售。</p><div class="catalog">'+Object.entries(s.catalog).map(([kind,item])=>'<button data-do="buy-item" data-kind="'+kind+'"><img src="./art/item-'+(kind==='bench'?'chair':kind)+'.webp" alt=""><span>'+item.name+'</span><small>¤ '+item.price+'</small></button>').join('')+'</div>';
    }else if(this.panel==='saves'){
      title='把日子留下';eyebrow='每分钟自动保存 · 最近三次备份';
      html=(s.has_game?'<button class="primary wide" data-do="save">保存当前小镇</button>':'')+'<div class="save-list">'+this.saves.map(save=>'<article><h3>'+escape(save.title)+'</h3><p class="muted">'+new Date(save.saved_at*1000).toLocaleString('zh-CN')+'</p><button class="secondary" data-do="load" data-slot="'+save.slot+'">进入小镇</button><button class="text-button" data-do="backup" data-slot="'+save.slot+'">恢复最近备份</button></article>').join('')+'</div><p class="footnote">读档后保持暂停。点击 ▶ 继续，小镇不会在你离开时偷偷长大。</p>';
      if(s.storage?.error)html='<article class="warm-note" role="alert"><p>'+escape(s.storage.error)+'</p><button class="text-button" data-do="show-data">打开存档目录</button></article>'+html;
    }else if(this.panel==='settings'){
      title='按你的习惯';eyebrow='小镇设置';
      html='<h3>画面</h3><div class="segmented">'+[['low','轻盈'],['balanced','均衡'],['high','精致']].map(([k,n])=>'<button class="'+(this.scene.quality===k?'active':'')+'" data-do="quality" data-value="'+k+'">'+n+'</button>').join('')+'</div><button class="secondary wide" data-do="fullscreen">切换全屏</button><h3>键盘与鼠标</h3><dl class="key-list"><dt>W A S D</dt><dd>移动自己 / 观察模式平移</dd><dt>E</dt><dd>与附近的人或物互动</dd><dt>F</dt><dd>找回自己的角色</dd><dt>空格</dt><dd>暂停或继续时间</dd><dt>右键拖动</dt><dd>旋转视角</dd><dt>滚轮</dt><dd>拉近或拉远</dd><dt>Esc</dt><dd>关闭面板 / 返回菜单</dd></dl><h3>本地生活引擎</h3><p>'+ (s.model.loaded?'NanoJev 已在本机运行。':'本地引擎尚未就绪。')+'<br>选择次数 '+s.model.calls+' · 等待 '+s.model.pending+'</p><p class="footnote">游戏运行不调用云端接口。素材、模型与存档均在本地。</p><button class="secondary wide" data-do="show-data">打开存档目录</button><button class="text-button" data-do="tree">决策树与运行详情</button>';
    }else if(this.panel==='tree'){
      title='小镇如何作出决定';eyebrow='规则维护世界，JEV 选择行动';
      html='<div class="decision-tree"><h3>小镇系统树</h3><ol><li>生命事件到期<small>离世 → 遗产 → 监护转移</small></li><li>成长与家庭<small>出生预留 → 出生 → 六阶段成长</small></li><li>人口流动<small>访客入镇 → 住房与资源检查 → 迁入 / 离镇</small></li></ol><h3>居民行为树</h3><ol><li>身份、年龄、生命状态检查</li><li>危急需求与行动合法性</li><li>个人观察与最多五条记忆</li><li>NanoJev 对候选行动评分</li><li>重新核验目标与资源，再执行</li></ol></div><h3>最近的选择</h3>'+ (s.traces||[]).slice(-24).reverse().map(t=>'<details class="trace"><summary>'+clock(t.time)+' · '+escape(s.people.find(p=>p.id===t.actor)?.name||'小镇')+' · '+escape(t.chosen||t.scope)+'</summary><p>'+escape(t.nodes.join(' → '))+'</p><p>'+escape(t.reason)+'</p>'+(t.candidates?'<p>候选：'+escape(t.candidates.join(' / '))+'</p>':'')+'<small>来源：'+escape(t.source||'确定性规则')+'</small></details>').join('')+'<p class="footnote">规则保障 '+s.stats.fallback+' 次；模型错误 '+s.stats.errors+' 次；已丢弃过期结果 '+s.stats.stale+' 次。</p>';
    }
    if(this.panel==='person'||this.panel==='growth')html+=this.managementPanel(p);
    if(this.panel==='community'){
      const history=s.archive.filter(p=>p.id!=='player'&&(!p.alive||p.presence==='outside'));
      this.archivePage=Math.min(this.archivePage,Math.max(0,Math.ceil(history.length/6)-1));
      if(history.length){
        html+='<h3>离镇与纪念名册 · '+history.length+'</h3>'+history.slice(this.archivePage*6,this.archivePage*6+6).map(p=>'<div class="archive-person"><button data-do="family" data-id="'+escape(p.id)+'">'+escape(p.name)+'<small>'+(!p.alive?'已离世':'镇外生活')+' · 家谱与人生 →</small></button><button class="text-button" data-do="decisions" data-actor="'+escape(p.id)+'" aria-label="'+escape(p.name)+'的决策记录">决策 ↗</button></div>').join('');
        if(history.length>6)html+='<nav class="family-pager" aria-label="历史人物分页"><button data-do="archive-page" data-value="'+(this.archivePage-1)+'" '+(!this.archivePage?'disabled':'')+'>← 上页</button><span>'+(this.archivePage+1)+' / '+Math.ceil(history.length/6)+'</span><button data-do="archive-page" data-value="'+(this.archivePage+1)+'" '+((this.archivePage+1)*6>=history.length?'disabled':'')+'>下页 →</button></nav>';
      }
      const invitations=(s.town.player_invitations||[]).filter((v:any)=>v.status==='pending'&&v.expires>s.time);
      html=invitations.map((v:any)=>'<article class="warm-note"><p>'+escape(v.name)+'想与你'+escape(v.text)+'</p><button class="secondary" data-do="social-reply" data-id="'+v.id+'" data-value="true">愿意</button><button class="text-button" data-do="social-reply" data-id="'+v.id+'" data-value="false">下次吧</button></article>').join('')+'<h3>家庭管理</h3><div class="action-list">'+s.households.filter(h=>h.home&&h.members.some(id=>s.people.some(p=>p.id===id))).map(h=>'<button data-do="manage-house" data-house="'+h.id+'">'+escape(s.buildings.find(b=>b.id===h.home)?.name)+' <span>查看家庭 →</span></button>').join('')+'</div>'+html;
      const meetingStatus:Record<string,string>={scheduled:'已约定',meeting:'见面时段',finished:'已见面',cancelled:'已取消',missed:'未能赴约'};
      html+='<h3>邻里的约定</h3>'+((s.town.meetings||[]).map((m:any)=>'<article class="warm-note"><p>'+escape(s.archive.find(p=>p.id===m.host)?.name)+' 与 '+escape(s.archive.find(p=>p.id===m.guest)?.name)+'</p><p>'+clock(m.start)+'–'+clock(m.end)+' · '+escape(s.buildings.find(b=>b.id===m.place)?.name)+' · '+meetingStatus[m.status]+'</p>'+([m.host,m.guest].includes(this.actor())&&['scheduled','meeting'].includes(m.status)?'<button class="text-button" data-do="meeting-cancel" data-id="'+m.id+'">取消这次约定</button>':'')+'</article>').join('')||'<p class="muted">还没有约定。邀请邻居来坐坐吧。</p>');
    }
    if(this.panel==='settings')html+='<h3>内存</h3><p id="memory-usage">'+(s.memory?'游戏总内存 '+(s.memory.working_set_bytes/1e9).toFixed(2)+' / 10 GB · 内存保护已启用':'正在读取内存占用…')+'</p><p class="footnote">空间不足时会暂停小镇、保存进度并释放居民引擎。关闭不用的应用后，可在下方重新唤醒。</p><h3>阅读大小</h3><div class="segmented">'+[100,115,130].map(n=>'<button data-do="font-size" data-value="'+n+'">'+n+'%</button>').join('')+'</div><button class="secondary wide" data-do="overview">查看全镇</button><h3>游玩记录</h3><p class="footnote">把这一段操作和居民选择保存在本机，方便复查发生过的事情。切换小镇或退出时自动收尾。</p><button class="secondary wide" data-do="record-replay">'+(s.recording?'保存本次游玩记录':'开始记录本次游玩')+'</button><button class="text-button" data-do="restart-model">重新唤醒本地居民引擎</button>';
    if(this.panel==='family')this.familyMarkup=html;
    this.panels.innerHTML='<aside class="drawer '+(this.panel==='build'?'build-drawer':this.panel==='decisions'?'decision-drawer':'')+'"><header><div><p class="eyebrow">'+eyebrow+'</p><h2>'+escape(title)+'</h2></div><button class="close" data-do="close-panel" aria-label="关闭面板">×</button></header><div class="drawer-body">'+html+'</div></aside>';
    for(const img of this.panels.querySelectorAll<HTMLImageElement>('img[src*="portrait-"]')){
      const id=img.closest<HTMLElement>('[data-id]')?.dataset.id||p.id,person=s.people.find(p=>p.id===id);if(person)img.src=portrait(person);
    }
  }
  managementPanel(p:Person){
    const s=this.state!,hh=s.households.find(h=>h.id===p.household),controlled=p.id==='player'||(s.mode==='manage'&&hh?.id===s.current_household);
    const needs=Object.entries(s.needs).map(([k,n])=>'<div class="skill-row"><span>'+n+'</span><i class="meter"><b style="width:'+p.needs[k]+'%"></b></i><small>'+Math.round(p.needs[k])+'</small></div>').join('');
    let html='<h3>此刻的状态</h3>'+needs+'<p>健康 '+Math.round(p.health)+' · 压力 '+Math.round(p.stress)+(p.mood_effects.length?' · 正在经历思念与哀伤':'')+'</p><h3>成长方向</h3>'+p.goals.filter(g=>g.text).map(g=>'<p>'+(g.completed?'✓ ':'○ ')+escape(g.text)+'</p>').join('');
    html+='<h3>性格与兴趣</h3><p>'+Object.entries({outgoing:'外向',kind:'友善',diligent:'勤勉',frugal:'节俭',brave:'勇气'}).map(([k,n])=>n+' '+p.traits[k]).join(' · ')+'</p>';
    if(hh&&p.presence==='resident'&&p.id!=='player'&&!controlled)html+='<button class="secondary wide" data-do="manage-house" data-house="'+hh.id+'" data-actor="'+p.id+'">管理这个家庭</button>';
    if(controlled){
      html+='<button class="secondary wide" data-do="control-actor" data-id="'+p.id+'">安排'+escape(p.name)+'的行动</button><div class="action-list">'+Object.entries(s.skills).map(([k,n])=>'<button data-do="interest" data-id="'+p.id+'" data-value="'+k+'">'+(p.interest_focus===k?'● ':'')+n+'方向 <span>'+Math.round(p.interests[k])+'</span></button>').join('')+'</div>';
      if(hh&&p.id!=='player')html+='<button class="secondary wide" data-do="autonomy" data-value="'+(!hh.autonomous)+'">家庭自主行动：'+(hh.autonomous?'开启':'关闭')+'</button>';
      html+='<h3>接下来的行动 · '+p.queue.length+'/5</h3><p class="muted">点击物件，再选择“加入队列”。观察模式下，当前安排对象为 '+escape(s.people.find(p=>p.id===this.actor())?.name||'你')+'。</p>';
      html+=p.queue.map((q,i)=>'<div class="queue-row"><span>'+escape(q.name)+'</span><button data-do="queue-move" data-id="'+p.id+'" data-entry="'+q.id+'" data-value="-1" aria-label="提前">↑</button><button data-do="queue-move" data-id="'+p.id+'" data-entry="'+q.id+'" data-value="1" aria-label="延后">↓</button><button data-do="queue-remove" data-id="'+p.id+'" data-entry="'+q.id+'" aria-label="移除">×</button></div>').join('');
      html+='<button class="text-button" data-do="cancel-actor" data-id="'+p.id+'">取消当前行动和队列</button>';
    }
    const relations=Object.entries(p.relations).sort((a,b)=>b[1]-a[1]).slice(0,8);
    html+='<h3>与邻居的关系</h3>'+relations.map(([id,value])=>'<p>'+escape(s.archive.find(p=>p.id===id)?.name||id)+' <span class="muted">'+value+'</span></p>').join('');
    if(p.id!==this.actor())html+='<h3>聊些什么</h3><div class="action-list">'+Object.entries({daily:'最近怎么样',learning:'交流本领',family:'聊聊家人',memories:'共同的回忆',plans:'往后的打算'}).map(([k,n])=>'<button data-do="topic" data-id="'+p.id+'" data-value="'+k+'">'+n+'</button>').join('')+'</div>';
    if(controlled&&p.partner)html+='<button class="text-button" data-do="breakup" data-id="'+p.id+'">结束伴侣关系</button>';
    return html;
  }
  personPanel(p:Person){
    const s=this.state!,hh=s.households.find(h=>h.id===p.household);
    const name=(id:string)=>s.archive.find(p=>p.id===id)?.name||id;
    const skills=Object.entries(s.skills).map(([k,n])=>{const level=Math.min(10,Math.floor(Math.sqrt(p.skills[k]/100)));return '<div class="skill-row"><span>'+n+'</span><i class="meter"><b style="width:'+Math.min(100,(p.skills[k]-level*level*100)/((2*level+1)*100)*100)+'%"></b></i><small>'+level+' 级</small></div>';}).join('');
    return '<div class="person-intro"><img src="./art/portrait-'+p.appearance+'.webp" alt="'+escape(p.name)+'的肖像"><div><span class="stage-name">'+ageNames[p.stage]+'</span><p>'+ (p.id==='player'?'你的时间，由你掌握。':'已走过 '+p.age.toFixed(1)+' 个成长日')+'</p><p>'+escape(hh?.home?s.buildings.find(b=>b.id===hh.home)?.name:'来访小镇')+'</p></div></div>'+
      (p.id!=='player'?'<div class="two-actions"><button class="primary" data-do="object" data-id="'+p.id+'">与 TA 互动</button><button class="secondary" data-do="focus-person" data-id="'+p.id+'">找到 TA</button></div>':'')+
      (p.id!=='player'?'<button class="secondary wide decision-open" data-do="decisions" data-actor="'+p.id+'">此刻的想法与决策记录 ↗</button>':'')+
      '<p class="current-intent">'+escape(p.action?.name||'稍作停留')+(p.action?.phase==='walking'?' · 正在路上':'')+'</p>'+
      '<h3>生活与成长</h3><div class="age-track">'+Object.entries(ageNames).map(([k,n])=>'<span class="'+(p.stage===k?'current':'')+'">'+n+'</span>').join('')+'</div>'+
      (p.pregnancy?'<p class="warm-note">家中正在等待一个新生命 · 还有 '+Math.max(0,(p.pregnancy.due-s.time)/1440).toFixed(1)+' 日</p>':'')+
      (p.community_care?'<p class="warm-note">由社区照护站提供监护与照料。</p>':'')+
      '<h3>积累的本领</h3><div class="skills">'+skills+'</div><h3>学业与职业</h3><p>'+(p.stage==='child'||p.stage==='teen'?'上课与练习 '+p.education.attendance.toFixed(1)+' 小时 · 成长成绩 '+p.education.grade.toFixed(0):p.career.retired?'已退休 · 可以分享经验，陪伴家人。':p.career.job?jobs[p.career.job]+' · '+p.career.level+' 级<br>累计工作 '+p.career.hours.toFixed(1)+' 小时':'还没有职业，可在店铺或工坊应聘。')+'</p>'+
      (p.id==='player'?'<div class="action-list">'+Object.entries(jobs).map(([j,n])=>'<button data-do="job" data-job="'+j+'">应聘'+n+' <span>↗</span></button>').join('')+'<button data-do="quick-action" data-kind="promote">申请晋升 <span>↗</span></button></div>':'')+
      '<h3>家人和重要的人</h3><div class="family-lines"><p><small>父母</small>'+escape(p.parents.map(name).join('、')||'未记录')+'</p><p><small>伴侣</small>'+escape(p.partner?name(p.partner):'暂无')+'</p><p><small>孩子</small>'+escape(p.children.map(name).join('、')||'暂无')+'</p><p><small>监护</small>'+escape(p.guardians.map(name).join('、')||'独立生活')+'</p></div><button class="secondary wide" data-do="family" data-id="'+escape(p.id)+'">家谱与人生记录 →</button>'+
      '<h3>人生片段</h3><div class="journal compact">'+(p.milestones.length?p.milestones.slice(-10).reverse().map(m=>'<article><time>第 '+(Math.floor(m.time/1440)+1)+' 日</time><p>'+escape(m.text)+'</p></article>').join(''):'<p class="muted">一些值得记住的事，正等着发生。</p>')+'</div>';
  }
  async handle(action:string,data:DOMStringMap){
    try{
      const s=this.state;
      if(action==='new-page'){this.menuPage='new';this.renderMenu();}
      else if(action==='menu-back'){this.menuPage='main';this.renderMenu();}
      else if(action==='continue'&&this.saves.length){await this.api.request('load',{slot:this.saves[0].slot});this.enterTown();}
      else if(action==='resume'){this.enterTown();await this.api.command({op:'pause',value:false});}
      else if(action==='menu'){await this.closePanel();await this.api.command({op:'pause',value:true});this.menu=true;await this.refreshSaves();this.renderMenu();}
      else if(action==='menu-saves'){this.panel='saves';await this.refreshSaves();this.renderPanel();}
      else if(action==='panel')await this.openPanel(data.panel!);
      else if(action==='close-panel')await this.closePanel();
      else if(action==='pause')await this.api.command({op:'pause',value:!s?.paused});
      else if(action==='speed')await this.api.command({op:'speed',value:Number(data.value)});
      else if(action==='mode'){await this.api.command({op:'mode',value:s?.mode==='role'?'manage':'role'});this.scene.follow=s?.mode!=='role';}
      else if(action==='follow')this.scene.focus();
      else if(action==='person')this.showPerson(data.id!);
      else if(action==='family')await this.showFamily(data.id!);
      else if(action==='family-tab'){
        if(['kin','care','life'].includes(data.value!)){this.familyTab=data.value!;this.renderFamilyPanel();this.panels.querySelector('.drawer-body')!.scrollTop=0;}
      }
      else if(action==='family-retry')await this.refreshFamily();
      else if(action==='family-page'){
        if(['children','partners','wards'].includes(data.kind!)){
          this.familyPages[data.kind as keyof typeof this.familyPages]=Math.max(0,Number(data.value));await this.refreshFamily();
        }
      }
      else if(action==='family-history'){this.familyBefore=data.value?Number(data.value):null;await this.refreshFamily();}
      else if(action==='archive-page'){this.archivePage=Math.max(0,Number(data.value));this.renderPanel();}
      else if(action==='decisions')await this.showDecisions(data.actor!);
      else if(action==='decision-detail'){
        if(this.panel==='decisions'&&this.decisionActor===data.actor&&this.decisionRecords.some(r=>r.id===data.id)){
          const scroll=this.panels.querySelector('.drawer-body')?.scrollTop||0;
          this.decisionSelected=this.decisionSelected===data.id?'':data.id!;this.renderPanel();
          this.panels.querySelector('.drawer-body')!.scrollTop=scroll;
        }else await this.showDecisions(data.actor!,data.id!);
      }
      else if(action==='decision-more')await this.refreshDecisions(true);
      else if(action==='focus-person')this.scene.focus(data.id!);
      else if(action==='object')await this.openContext(data.id!);
      else if(action==='close-context')document.querySelector('.context-menu')?.remove();
      else if(action==='interact'||action==='enqueue'){await this.api.command({op:action==='enqueue'?'enqueue':'action',actor:this.actor(),kind:data.kind,target:data.id});document.querySelector('.context-menu')?.remove();}
      else if(action==='quick-action')await this.api.command({op:'action',actor:this.actor(),kind:data.kind});
      else if(action==='cancel')await this.api.command({op:'cancel'});
      else if(action==='job'){await this.api.command({op:'job',value:data.job});this.toast('新的工作，新的日常。');}
      else if(action==='buy-item'||action==='move-item'){
        const o=action==='move-item'?s?.objects.find(o=>o.id===data.id):null,kind=o?.kind||data.kind!;
        if(!s?.catalog[kind])return;
        this.placing=kind;this.movingObject=o?.id||null;this.scene.ghostRotation=o?.rotation||0;
        this.scene.preview(kind,s.catalog[kind].w,s.catalog[kind].d,this.movingObject);document.querySelector('.context-menu')?.remove();
        document.querySelector('#placement-tip')?.remove();const tip=document.createElement('p');tip.id='placement-tip';tip.className='placement-tip';tip.setAttribute('role','status');tip.textContent='选择家中的地面 · R 旋转 · Esc 取消';document.querySelector('#app')!.append(tip);
        this.toast('点击家中的地面放置 · R 旋转 · Esc 取消');
      }else if(action==='rotate-item'){
        const o=s!.objects.find(o=>o.id===data.id)!;
        await this.api.command({op:'furniture',action:'move',object:o.id,x:o.x,z:o.z,rotation:(o.rotation+90)%360});
      }else if(action==='sell-item'){await this.api.command({op:'furniture',action:'sell',object:data.id});document.querySelector('.context-menu')?.remove();}
      else if(action==='save'){await this.api.request('save',{});this.toast('这一刻已保存。');await this.refreshSaves();this.renderPanel();}
      else if(action==='load'||action==='backup'){await this.api.request('load',{slot:data.slot,...(action==='backup'?{backup:0}:{})});this.enterTown();this.toast('已回到保存时的这一刻。点击 ▶ 继续。');}
      else if(action==='quality'){this.scene.setQuality(data.value!);localStorage.setItem('jev-quality',data.value!);this.renderPanel();}
      else if(action==='fullscreen'){if(window.jevDesktop)await window.jevDesktop.fullscreen();else if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}
      else if(action==='show-data'){if(window.jevDesktop)await window.jevDesktop.showData();else this.toast(this.api.connection.dataDir||'存档位于 JEV-NPC/data');}
      else if(action==='tree'){this.panel='tree';this.state=await this.api.request('state?debug=1');this.renderPanel();}
      else if(action==='manage-house'){await this.api.command({op:'manage_house',household:data.house});this.state=await this.api.request('state');const h=this.state!.households.find(h=>h.id===data.house)!;this.actorId=data.actor||h.members[0];this.showPerson(this.actorId);this.scene.focus(this.actorId);}
      else if(action==='control-actor'){this.actorId=data.id!;this.toast('现在可以为'+s!.people.find(p=>p.id===data.id)!.name+'安排物件互动和队列。');}
      else if(action==='autonomy')await this.api.command({op:'autonomy',value:data.value==='true'});
      else if(action==='interest')await this.api.command({op:'goal',actor:data.id,value:data.value});
      else if(action==='queue-move'||action==='queue-remove')await this.api.command({op:action==='queue-move'?'queue_move':'queue_remove',actor:data.id,entry:data.entry,direction:Number(data.value)});
      else if(action==='cancel-actor')await this.api.command({op:'cancel',actor:data.id});
      else if(action==='font-size'){document.documentElement.style.setProperty('--text-scale',String(Number(data.value)/100));localStorage.setItem('jev-font-size',data.value!);}
      else if(action==='overview'){this.scene.follow=false;this.scene.target.set(0,0,0);this.scene.zoom=42;this.scene.resize();}
      else if(action==='social-reply')await this.api.command({op:'social_reply',invitation:data.id,accept:data.value==='true'});
      else if(action==='meeting-cancel')await this.api.command({op:'meeting_cancel',actor:this.actor(),meeting:data.id});
      else if(action==='topic')await this.api.command({op:'talk_topic',actor:this.actor(),target:data.id,topic:data.value});
      else if(action==='breakup'){
        const person=s!.people.find(p=>p.id===data.id)!;
        const existing=this.panels.querySelector('.breakup-confirm');
        if(!existing){const div=document.createElement('p');div.className='warm-note breakup-confirm';div.innerHTML='结束后将保留孩子的亲缘与监护。<button class="text-button" data-do="confirm-breakup" data-id="'+person.id+'">确认结束伴侣关系</button>';this.panels.querySelector('.drawer-body')!.append(div);div.scrollIntoView({block:'nearest'});}
      }
      else if(action==='confirm-breakup')await this.api.command({op:'breakup',actor:data.id});
      else if(action==='restart-model'){await this.api.request('restart-model',{});this.toast('引擎正在重新加载，小镇保持暂停。');}
      else if(action==='record-replay'){await this.api.request('replay',{start:!s?.recording});this.toast(s?.recording?'游玩记录已保存在存档目录的 replays 文件夹。':'开始记录这一段游玩。');}
      else if(action==='quit'){if(window.jevDesktop)await window.jevDesktop.quit();else{await this.api.request('save',{});this.toast('已保存，可以关闭此页面。');}}
    }catch(error){this.toast((error as Error).message,'error');}
  }
  toast(text:string,kind='info'){
    const el=document.createElement('div');el.className='toast '+kind;el.textContent=text;this.toastRoot.append(el);setTimeout(()=>el.remove(),5500);
    while(this.toastRoot.children.length>4)this.toastRoot.firstElementChild!.remove();
  }
}
