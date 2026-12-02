"""Observable decision records. Explanations describe captured facts, not hidden reasoning."""
from __future__ import annotations
import copy
from .content import ACTIONS, NEEDS, SKILLS, STAGE_LABELS, JOBS

LABELS={**{k:v['name'] for k,v in ACTIONS.items()},'settle':'定居小镇','accept':'接受邀请','decline':'婉拒邀请'}
TERMINAL={'completed','rejected','declined','accepted','committed','stale','cancelled','interrupted'}
NEED_ACTION={'eat':'hunger','sleep':'energy','rest':'energy','shower':'hygiene','toilet':'bladder','chat':'social','relax':'fun','read':'fun'}
SOURCE_NAMES={'model':'本地 JEV','fallback':'保障规则','safety-rule':'紧急需求规则','single-legal':'唯一合法行动',
              'mandatory-care':'监护责任','plan':'生活计划续行','schedule':'日程规则','arrival':'到访安排',
              'household-migration':'家庭迁居','player':'玩家指令','player-queue':'玩家队列'}


class DecisionJournal:
    def init_journal(self,state=None):
        self.journal=copy.deepcopy(state or {'branch':self.id,'parents':[],'clock':0,'records':{}})
        self.journal_sink=None

    def attach_journal(self,storage,*,fork=False):
        if fork:
            self.journal['parents'].append({'branch':self.journal['branch'],'until':self.journal['clock']})
            self.journal['branch']=self.epoch
        self.journal_sink=storage.write_decision
        for record in self.journal['records'].values():
            self.journal_sink(self.id,self.journal['branch'],record['revision'],record)
        if fork:
            for record in list(self.journal['records'].values()):
                if record['status']=='thinking':
                    self.revise_decision(record['id'],status='cancelled',reason='已读取存档；上次未完成的推理不会跨会话提交。')

    def decision_facts(self,p,memory_ids=()):
        h=self.households.get(p['household'],{})
        known=set(p['memories'])&set(memory_ids)
        memories=[{k:copy.deepcopy(e.get(k)) for k in ('id','time','text','summary','knowledge','source')}
                  for e in self.events if e['id'] in known]
        return {'time':self.time,'name':p['name'],'stage':p['stage'],'stage_label':STAGE_LABELS[p['stage']],
                'age':p['age'],'presence':p['presence'],'needs':copy.deepcopy(p['needs']),
                'traits':copy.deepcopy(p['traits']),'skills':copy.deepcopy(p['skills']),
                'goal':next((g.get('text',g['kind']) for g in p['goals'] if g['kind']==p['selected_goal']),p['selected_goal']),
                'interest':SKILLS.get(p.get('interest_focus'),p.get('interest_focus','')),
                'career':copy.deepcopy(p['career']),'job_label':JOBS.get(p['career']['job'],{}).get('name','暂无岗位'),
                'money':h.get('money',p['wallet'])-h.get('reserved_money',0),'food':h.get('food',0),
                'meals':h.get('meals',0),'partner':p['partner'],'memories':memories,
                'position':[p['x'],p['z']],'mood_effects':copy.deepcopy(p['mood_effects'])}

    def begin_decision_record(self,p,options,*,rid=None,source='model',question='',context='',memories=(),kind='daily'):
        rid=rid or self.journal['branch']+':local-'+str(self.journal['clock']+1)
        candidates=[]
        for option in options:
            target=option.get('target');entity=self.people.get(target) or self.objects.get(target) if isinstance(target,str) else None
            candidates.append({**copy.deepcopy(option),'label':LABELS.get(option['id'],option['id']),
                               'target_name':entity.get('name') if entity else '公共空间' if isinstance(target,(list,tuple)) else None})
        record={'id':rid,'actor':p['id'],'name':p['name'],'submitted':self.time,'time':self.time,
                'order':self.journal['clock']+1,'source':source,'source_label':SOURCE_NAMES.get(source,source),
                'kind':kind,'status':'thinking','chosen':None,'chosen_label':None,
                'question':question,'context':context,'candidates':candidates,'facts':self.decision_facts(p,memories),
                'model_result':None,'reason':'正在根据当时的状态权衡候选行动。','transitions':[],
                'explanation_kind':'captured-state-summary','execution':{}}
        self._publish_decision(record)
        return rid

    def explain_decision(self,record):
        facts=record['facts'];chosen=record.get('chosen');needs=facts['needs']
        pressing=sorted(((k,v) for k,v in needs.items() if v<45),key=lambda item:item[1])[:2]
        conditions='、'.join(f'{NEEDS[k]}偏低（{v:.0f}/100）' for k,v in pressing)
        opening='当时'+conditions+'。' if conditions else '当时没有低于 45 的明显需求缺口。'
        selected=next((c for c in record['candidates'] if c['id']==chosen),None)
        if selected:
            opening+='本次选定'+selected['label']+('，目标是'+selected['target_name'] if selected['target_name'] else '')+'。'
        else:opening+='正在权衡可执行的安排。'
        warnings=[]
        if selected and pressing and NEED_ACTION.get(chosen) not in {k for k,_ in pressing} and chosen not in ('care','buy','cook','decline','accept'):
            warnings.append('这一选择没有直接改善当时偏低的需求；可对照其他候选判断是否合理。')
        if record['source']!='model':opening+='该安排来自'+record['source_label']+'。'
        return opening,warnings

    def _publish_decision(self,record):
        self.journal['clock']+=1
        row=copy.deepcopy(record);row['revision']=self.journal['clock'];row['updated']=self.time
        row['source_label']=SOURCE_NAMES.get(row['source'],row['source'])
        row['summary'],row['logic_notes']=self.explain_decision(row)
        last=row['transitions'][-1] if row['transitions'] else None
        if not last or last['status']!=row['status'] or last['reason']!=row['reason']:
            row['transitions'].append({'time':self.time,'status':row['status'],'reason':row['reason']})
        self.journal['records'][row['id']]=row
        if self.journal_sink:self.journal_sink(self.id,self.journal['branch'],row['revision'],row)
        # Durable full history lives in SQLite; hot state retains recent and active records.
        protected=set(self.pending)
        protected.update(p['action'].get('decision_id') for p in self.people.values() if p.get('action'))
        newest={r['id'] for r in sorted(self.journal['records'].values(),key=lambda r:r['order'])[-128:]}
        self.journal['records']={key:value for key,value in self.journal['records'].items() if key in newest or key in protected}
        return row

    def revise_decision(self,rid,**changes):
        row=self.journal['records'].get(rid)
        if row is None:return None
        row={**row,**copy.deepcopy(changes)}
        return self._publish_decision(row)

    def action_decision_status(self,action,status,reason):
        rid=action.get('decision_id')
        row=self.journal['records'].get(rid)
        if not row or row['status'] in TERMINAL:return
        execution={**row['execution'],'action_id':action['id'],'phase':status,'target':copy.deepcopy(action['target'])}
        self.revise_decision(rid,status=status,reason=reason,execution=execution)

    def journal_previews(self):
        latest={}
        for row in sorted(self.journal['records'].values(),key=lambda r:r['order']):latest[row['actor']]=row
        return [{k:copy.deepcopy(row[k]) for k in ('id','actor','submitted','updated','revision','status','source','source_label','chosen_label','summary','reason')}
                for row in latest.values() if row['actor'] in self.people and self.people[row['actor']]['alive']]
