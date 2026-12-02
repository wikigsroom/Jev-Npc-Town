import type {FamilyCard,FamilyGroup,PersonProfile,Snapshot} from './types';

const escape=(value:unknown)=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]!));
const stages:Record<string,string>={infant:'婴儿',toddler:'幼儿',child:'儿童',teen:'青少年',adult:'成年',elder:'老年'};
const jobs:Record<string,string>={shop:'杂货店员',cafe:'咖啡厨师',workshop:'工坊匠人'};
const status=(p:FamilyCard)=>p.missing?'未记录':!p.alive?'已离世':p.presence==='outside'?'镇外生活':p.presence==='visitor'?'来访中':p.presence==='leaving'?'正在离镇':'镇内生活';
const day=(time:number)=>'第 '+(Math.floor(time/1440)+1)+' 日';
function card(p:FamilyCard,relation:string,current=false){
  const image=p.stage==='adult'?'portrait-'+p.appearance:'age-'+(p.sex==='f'?0:1)+'-'+['infant','toddler','child','teen','adult','elder'].indexOf(p.stage||'');
  return '<button class="family-node '+(current?'family-current ':'')+(!p.alive?'family-memorial':'')+'" data-do="family" data-id="'+escape(p.id)+'" aria-label="'+escape(relation+'：'+p.name+'，'+status(p))+'" '+(p.missing?'disabled':'')+(current?' aria-current="true"':'')+'>'+
    (!p.missing?'<img src="./art/'+image+'.webp" alt="" loading="lazy">':'')+'<span class="family-relation">'+escape(relation)+'</span><strong>'+escape(p.name)+'</strong><small>'+escape((stages[p.stage||'']||'')+' · '+status(p))+'</small></button>';
}
function pager(group:FamilyGroup<unknown>,kind:string,label:string){
  if(group.pages<2)return '';
  return '<nav class="family-pager" aria-label="'+label+'分页"><button data-do="family-page" data-kind="'+kind+'" data-value="'+(group.page-1)+'" '+(!group.page?'disabled':'')+'>← 上页</button><span>'+(group.page+1)+' / '+group.pages+'</span><button data-do="family-page" data-kind="'+kind+'" data-value="'+(group.page+1)+'" '+(group.page+1===group.pages?'disabled':'')+'>下页 →</button></nav>';
}
export function renderFamily(profile:PersonProfile|null,tab:string,state:Snapshot,error:string,loading:boolean){
  if(!profile)return '<p role="status">'+escape(error||'正在翻阅人物档案…')+'</p>'+(error?'<button class="secondary wide" data-do="family-retry">重新读取</button>':'');
  const p=profile.person;
  let html='<section class="family-profile" data-person="'+escape(p.id)+'" aria-busy="'+loading+'"><nav class="family-tabs" aria-label="人物档案">'+[['kin','家谱'],['care','监护'],['life','人生记录']].map(([key,label])=>'<button data-do="family-tab" data-value="'+key+'" aria-pressed="'+(tab===key)+'">'+label+'</button>').join('')+'</nav>';
  if(error)html+='<p class="warm-note" role="status">'+escape(error)+'</p><button class="text-button" data-do="family-retry">重新读取</button>';
  if(tab==='kin'){
    html+='<p class="muted family-caption">点击人物，沿家谱继续翻阅。</p><div class="family-tree" aria-label="'+escape(p.name)+'的直系家谱"><div class="family-generation parents">'+(profile.parents.length?profile.parents.map(q=>card(q,'父母')).join(''):'<p class="family-empty">父母未记录</p>')+'</div>';
    html+=(profile.parents.length?'<div class="family-connector" aria-hidden="true">'+(profile.parents.length===2?'<i></i><i></i>':'<i></i>')+'</div>':'')+'<div class="family-generation focus">'+card(p,'当前人物',true)+'</div>';
    if(profile.children.items.length)html+='<div class="family-connector children" aria-hidden="true">'+profile.children.items.map(()=>'<i></i>').join('')+'</div><div class="family-generation descendants">'+profile.children.items.map(q=>card(q,'子女')).join('')+'</div>';
    else html+='<p class="family-empty">没有记录在册的子女</p>';
    html+='</div>'+pager(profile.children,'children','子女');
    html+='<h3>伴侣关系</h3><div class="family-partners">'+(profile.partners.items.map(r=>'<div>'+card(r.person,r.kind==='current'?'现任伴侣':r.kind==='death'?'曾经的伴侣 · 离世':r.kind==='recorded'?'伴侣记录':'曾经的伴侣 · 分开')+(r.ended!==null?'<p class="footnote">'+day(r.ended)+' · 关系留在记录中</p>':'')+'</div>').join('')||'<p class="muted">暂无伴侣记录</p>')+'</div>'+pager(profile.partners,'partners','伴侣');
    html+='<p class="footnote">上下连线表示亲子关系。同住与监护关系分别记录。</p>';
  }else if(tab==='care'){
    html+='<p class="muted">此刻由谁照料，又在照料着谁。</p>'+card(p,'当前人物',true)+'<h3>当前监护人</h3><div class="family-care-list">'+(profile.guardians.map(q=>card(q,'监护人')).join('')||'<p class="muted">'+(profile.care==='outside'?'由镇外社区监护与照料。':profile.care==='community'?'由小镇社区照护站监护与照料。':!p.alive?'人生已经结束，当前没有监护安排。':['adult','elder'].includes(p.stage||'')?'已经独立生活。':'未记录个人监护人。')+'</p>')+'</div><h3>正在监护的孩子 · '+profile.wards.total+'</h3><div class="family-care-list">'+(profile.wards.items.map(q=>card(q,'受监护的孩子')).join('')||'<p class="muted">当前没有监护责任。</p>')+'</div>'+pager(profile.wards,'wards','受监护的孩子')+'<p class="footnote">监护可能由亲属或社区承担。这里显示当前有效的安排。</p>';
  }else{
    const career=p.career,history=profile.history;
    html+='<div class="family-life-intro">'+card(p,'人生档案',true)+'<p>'+escape(status(p))+' · '+(p.id==='player'?'保持成年':Math.floor(p.age)+' 个成长日')+'<br>'+(p.birth_time<0?'来到小镇前已出生':day(p.birth_time)+'出生')+(p.death_time!==null?'<br>'+day(p.death_time)+'离世':'')+'</p></div>';
    html+='<h3>积累的本领</h3><div class="family-skills">'+Object.entries(state.skills).map(([key,label])=>'<div><span>'+label+'</span><strong>'+Math.min(10,Math.floor(Math.sqrt((p.skills[key]||0)/100)))+' 级</strong></div>').join('')+'</div>';
    html+='<h3>学业与职业</h3><p>'+(p.education.completed?'已完成基础教育':'正在成长与学习')+' · 累计学习 '+p.education.attendance.toFixed(1)+' 小时<br>'+(career.job?escape(jobs[career.job]||career.job)+' · '+career.level+' 级 · 工作 '+career.hours.toFixed(1)+' 小时':p.alive?'还没有职业记录':'没有留下职业记录')+(career.retired&&p.alive?'<br>已退休':'')+'</p>';
    html+='<h3>'+(p.alive?'成长方向':'留下的心愿')+'</h3>'+(p.goals.map(g=>'<p>'+(g.completed?'✓ ':'○ ')+escape(g.text)+'</p>').join('')||'<p class="muted">暂无记录</p>');
    html+='<h3>人生片段 · '+history.total+'</h3><div class="journal family-history">'+(history.items.map(m=>'<article data-milestone="'+escape(m.key)+'"><time>'+day(m.time)+'</time><p>'+escape(m.text)+'</p></article>').join('')||'<p class="muted">一些值得记住的事，正等着发生。</p>')+'</div><nav class="family-pager" aria-label="人生记录分页"><button data-do="family-history" data-value="'+(history.previous_before??'')+'" '+(!history.has_newer?'disabled':'')+'>← 较新记录</button><button data-do="family-history" data-value="'+(history.next_before??'')+'" '+(history.next_before===null?'disabled':'')+'>更早记录 →</button></nav>';
    if(history.has_newer)html+='<button class="text-button wide" data-do="family-history" data-value="">回到最新记录</button>';
  }
  if(p.alive&&state.people.some(q=>q.id===p.id))html+='<button class="secondary wide" data-do="person" data-id="'+escape(p.id)+'">查看此刻的生活 →</button>';
  if(p.id!=='player')html+='<button class="text-button wide" data-do="decisions" data-actor="'+escape(p.id)+'">翻阅 TA 的决策记录 →</button>';
  return html+'</section>';
}
