import type {DecisionRecord} from './types';
const esc=(value:unknown)=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]!));
export const decisionStatus:Record<string,string>={thinking:'正在权衡',selected:'已选定',walking:'前往目标',executing:'正在执行',
  'awaiting-consent':'等待对方回应',accepted:'已同意',declined:'已婉拒',committed:'安排已提交',completed:'已完成',
  interrupted:'已中断',cancelled:'已取消',stale:'结果已过期',rejected:'未能执行'};
const time=(v:number)=>'第 '+(Math.floor(v/1440)+1)+' 日 '+String(Math.floor(v%1440/60)).padStart(2,'0')+':'+String(Math.floor(v%60)).padStart(2,'0');
const needs:Record<string,string>={hunger:'饱腹',energy:'精力',hygiene:'卫生',bladder:'舒适',social:'社交',fun:'娱乐'};
const traits:Record<string,string>={outgoing:'外向',kind:'友善',diligent:'勤勉',frugal:'节俭',brave:'勇气'};

function detail(row:DecisionRecord){
  const f=row.facts,model=row.model_result;
  const scores=new Map((model?.candidate_ids||[]).map((id,i)=>[id,model?.probabilities?.[i]]));
  let html='<div class="decision-detail"><p class="decision-result">'+esc(row.reason)+'</p><h3>当时的想法 <small>状态解读</small></h3><p>'+esc(row.summary)+'</p>';
  html+=row.logic_notes.map(n=>'<p class="decision-caveat">'+esc(n)+'</p>').join('');
  html+='<p class="decision-disclosure">依据本次状态整理的说明。JEV 的原始输出是候选行动分数，不是一段语言独白。</p>';
  html+='<h3>做决定时的自己</h3><div class="decision-needs">'+Object.entries(f.needs).map(([key,value])=>
    '<div><span>'+esc(needs[key]||key)+'</span><meter min="0" max="100" low="25" optimum="80" value="'+value+'"></meter><strong>'+value.toFixed(0)+'</strong></div>').join('')+'</div>';
  html+='<dl class="decision-facts"><dt>成长</dt><dd>'+esc(f.stage_label)+' · '+f.age.toFixed(1)+'</dd><dt>目标</dt><dd>'+esc(f.goal)+'</dd><dt>兴趣</dt><dd>'+esc(f.interest)+'</dd><dt>岗位</dt><dd>'+esc(f.job_label)+'</dd><dt>家中</dt><dd>可用 ¤ '+(f.money/100).toFixed(0)+' · 食材 '+f.food+' · 餐食 '+f.meals+'</dd></dl>';
  html+='<p class="decision-disclosure">'+Object.entries(f.traits).map(([k,v])=>esc(traits[k]||k)+' '+v).join(' · ')+'</p>';
  html+='<h3>候选与选择</h3><div class="decision-candidates">'+row.candidates.map(option=>{
    const value=scores.get(option.id),chosen=option.id===row.chosen;
    return '<article class="'+(chosen?'is-chosen':'')+'"><div><strong>'+(chosen?'✓ ':'')+esc(option.label)+'</strong><span>'+(value===undefined?'—':(value*100).toFixed(1)+'%')+'</span></div>'+
      (option.target_name?'<p>'+esc(option.target_name)+'</p>':'')+(value===undefined?'':'<i><b style="width:'+Math.max(0,Math.min(100,value*100))+'%"></b></i>')+'</article>';
  }).join('')+'</div><p class="decision-disclosure">分数是这组候选中的相对偏好，不代表正确率或成功率。没有模型分数的记录会保留空白。</p>';
  html+='<h3>当时带入的记忆 · '+f.memories.length+'</h3>'+(f.memories.length?f.memories.map(m=>'<article class="decision-memory"><small>'+time(m.time)+' · '+esc(m.id)+'</small><p>'+esc(m.text||m.summary)+'</p></article>').join(''):'<p class="muted">这次没有向模型提交个人记忆。</p>');
  html+='<h3>从选择到结果</h3><ol class="decision-transitions">'+row.transitions.map(t=>'<li><time>'+time(t.time)+'</time><strong>'+esc(decisionStatus[t.status]||t.status)+'</strong><p>'+esc(t.reason)+'</p></li>').join('')+'</ol>';
  if(row.error)html+='<p class="decision-caveat">模型错误：'+esc(row.error)+'</p>';
  const timing=[model?.queue_seconds===undefined?'':'排队 '+model.queue_seconds.toFixed(2)+' 秒',model?.seconds===undefined?'':'推理 '+model.seconds.toFixed(2)+' 秒',model?.round_trip_seconds===undefined?'':'请求往返 '+model.round_trip_seconds.toFixed(2)+' 秒'].filter(Boolean).join(' · ');
  html+='<details data-preserve="input-'+esc(row.id)+'"><summary>查看实际模型输入与输出</summary><p class="decision-disclosure">来源：'+esc(row.source_label)+(timing?' · '+timing:'')+'</p><h4>问题</h4><pre>'+esc(row.question||'此记录来自规则安排，没有模型问题。')+'</pre><h4>输入状态</h4><pre>'+esc(row.context||'此记录未调用模型。')+'</pre><h4>原始候选和输出</h4><pre>'+esc(JSON.stringify({candidates:row.candidates,result:model,execution:row.execution},null,2))+'</pre></details></div>';
  return html;
}

export function renderDecisions(records:DecisionRecord[],selected:string,cursor:number|null,loading:boolean){
  return '<p class="decision-intro">按发生时间排列。选中一条记录，查看当时的状态、候选、分数与执行结果。</p>'+
    (!records.length?'<p class="muted">'+(loading?'正在读取本地记录…':'这位居民尚无记录。新版开始记录后，决定会出现在这里。')+'</p>':'')+
    '<div class="decision-timeline">'+records.map(row=>'<article class="decision-entry '+(row.id===selected?'expanded':'')+'"><button class="decision-heading" data-do="decision-detail" data-actor="'+esc(row.actor)+'" data-id="'+esc(row.id)+'" aria-expanded="'+(row.id===selected)+'"><time>'+time(row.submitted)+'</time><strong>'+esc(row.chosen_label||'正在权衡下一步')+'</strong><span class="decision-source '+(row.source==='model'?'model':'rule')+'">'+esc(row.source_label)+'</span><small>'+esc(decisionStatus[row.status]||row.status)+'</small></button>'+(row.id===selected?detail(row):'')+'</article>').join('')+'</div>'+
    (cursor!==null?'<button class="secondary wide" data-do="decision-more" '+(loading?'disabled':'')+'>'+(loading?'正在读取…':'加载更早的决定')+'</button>':'');
}
