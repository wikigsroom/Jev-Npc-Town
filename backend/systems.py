"""Player/household controls, sustained plans, experiences and auditable ledgers."""
from __future__ import annotations
import copy
from .content import ACTIONS, DAY, SKILLS

STAGE_GOALS={
 'infant':('bond','获得三次稳定照护'),
 'toddler':('selfcare','学会基础自理'),
 'child':('school','累计参加五小时课程'),
 'teen':('direction','累计参加十小时课程，找到成长方向'),
 'adult':('vocation','晋升到二级岗位，或成为负责任的家长'),
 'elder':('legacy','三次向邻居分享经验'),
}


class Systems:
    def record_transaction(self,account,delta,reason,key=None):
        if not delta:return
        # Accrued wages are one hourly ledger entry, independent of render/tick rate.
        if reason=='wages':
            for row in reversed(self.ledger[-32:]):
                if row['account']==account and row['reason']==reason and row['source']==key and int(row['time']//60)==int(self.time//60):
                    row['delta']+=int(delta);return
        self.ledger.append({'id':self.new_id('tx'),'time':self.time,'account':account,'delta':int(delta),'reason':reason,'source':key})

    def balance(self,owner,delta,reason,key=None,field='money'):
        if owner.get(field,0)+delta<0:raise ValueError('资金不足，事务未执行')
        owner[field]=owner.get(field,0)+int(delta)
        self.record_transaction(owner.get('id','town')+':'+field,delta,reason,key)

    def goal_for_stage(self,p):
        key,text=STAGE_GOALS[p['stage']]
        if not any(g['kind']==key for g in p['goals']):p['goals'].append({'kind':key,'text':text,'stage':p['stage'],'completed':False,'time':self.time})
        p['selected_goal']=key

    def update_growth_goal(self,p):
        key=p['selected_goal'];done=False
        if key=='bond':done=p.get('care_count',0)>=3
        elif key=='selfcare':done=p['skills']['selfcare']>=25
        elif key=='school':done=p['education']['attendance']>=5
        elif key=='direction':done=p['education']['attendance']>=10
        elif key=='vocation':done=p['career']['level']>=2 or p.get('care_given',0)>=3
        elif key=='legacy':done=p.get('mentoring_count',0)>=3
        if done:
            for goal in p['goals']:
                if goal['kind']==key and not goal['completed']:
                    goal['completed']=True;goal['completed_at']=self.time
                    self.milestone(p,'goal:'+key,goal['text'])

    def selected_actor(self,cmd):
        pid=cmd.get('actor','player')
        if pid=='player':return self.people['player']
        if self.mode!='manage':raise ValueError('请先切换到家庭观察模式')
        p=self.people.get(pid)
        if not p or p['household']!=self.current_household or p['presence']!='resident':raise ValueError('请选择当前家庭中的在场成员')
        return p

    def command(self,cmd):
        with self.lock:
            cid=str(cmd.get('id',''))[:100]
            if cid and cid in self.processed_commands:return copy.deepcopy(self.processed_commands[cid])
            op=cmd.get('op');result=None
            if op=='manage_house':
                hid=cmd.get('household')
                if hid not in self.households or not self.households[hid]['members']:return {'ok':False,'error':'这个家庭没有在场成员'}
                self.current_household=hid;self.mode='manage';self.input_ttl=0
                result={'ok':True}
            elif op=='autonomy':
                h=self.households[self.current_household];h['autonomous']=bool(cmd.get('value'))
                for pid in h['members']:
                    p=self.people[pid];p['intent_version']+=1
                    if not h['autonomous'] and p.pop('model_opportunity',False):
                        self.stats['opportunities_cancelled']=self.stats.get('opportunities_cancelled',0)+1
                    if not h['autonomous'] and p['action'] and p['action']['source'] in ('model','fallback','plan'):self.cancel_action(p)
                result={'ok':True}
            elif op in ('enqueue','queue_remove','queue_move'):
                try:p=self.selected_actor(cmd)
                except ValueError as exc:return {'ok':False,'error':str(exc)}
                if op=='enqueue':
                    if len(p['queue'])>=5:return {'ok':False,'error':'行动队列最多五项'}
                    kind=cmd.get('kind');target=cmd.get('target')
                    if target is None:target=self.find_target(p,kind)
                    ok,reason=self.legal_action(p,kind,target)
                    if not ok:return {'ok':False,'error':reason}
                    item={'id':self.new_id('queued'),'kind':kind,'target':target,'source':'player-queue','name':ACTIONS[kind]['name']}
                    if p['action'] is None:result=self.start_action(p,kind,target,source='player-queue')
                    else:p['queue'].append(item);result={'ok':True}
                else:
                    idx=next((i for i,a in enumerate(p['queue']) if a['id']==cmd.get('entry')),None)
                    if idx is None:return {'ok':False,'error':'此队列行动已结束或取消'}
                    if op=='queue_remove':p['queue'].pop(idx)
                    else:
                        dest=max(0,min(len(p['queue'])-1,idx+int(cmd.get('direction',0))))
                        p['queue'].insert(dest,p['queue'].pop(idx))
                    result={'ok':True}
            elif op=='goal':
                p=self.selected_actor(cmd);key=cmd.get('value')
                if key not in ('fitness','knowledge','social','cooking','craft','selfcare'):return {'ok':False,'error':'成长方向无效'}
                p['interest_focus']=key;result={'ok':True}
            if result is None:return super().command(cmd)
            if cid:self.processed_commands[cid]=copy.deepcopy(result)
            return result

    def interrupt_for_needs(self,p):
        if p['stage']=='infant' or p.get('care_visit') or p.get('exit_kind'):return
        urgent=next(((key,kind) for key,kind in [('hunger','eat'),('bladder','toilet'),('energy','sleep'),('hygiene','shower')] if p['needs'][key]<8),None)
        if not urgent:return
        if p['action'] and p['action']['kind']==urgent[1]:return
        if p['id']=='player':
            if self.time-p.get('last_need_warning',-DAY)>60:
                self.paused=True;self.input_ttl=0;p['last_need_warning']=self.time
                self.notice('你的身体需要照顾。时间已暂停，请安排吃饭、休息或自理。','warning')
            return
        retry=p.get('emergency_retry')
        if retry and retry['until']>self.time and retry['nav']==self.nav.version and retry['need']==urgent[0] and abs(p['x']-retry['x'])+abs(p['z']-retry['z'])<.01:
            return
        kind=urgent[1]
        if p.get('social_lock'):
            lock_id=p['social_lock']
            for other in self.active():
                if other['action'] and other['action']['id']==lock_id:self.cancel_action(other,next_delay=20)
            p.pop('social_lock',None)
        if kind=='eat':
            h=self.households.get(p['household'])
            if h and h['food']+h['meals']==0:kind='buy'
        target=self.find_target(p,kind)
        if self.legal_action(p,kind,target)[0]:
            result=self.start_action(p,kind,target,source='safety-rule')
            if result['ok']:
                p.pop('emergency_retry',None)
                self.trace('npc',p['id'],['alive','urgent-needs','interrupt'],f"{urgent[0]} 低于保障线，打断普通计划",source='safety-rule',chosen=kind)
            else:
                p['emergency_retry']={'until':self.time+10,'nav':self.nav.version,'need':urgent[0],'x':p['x'],'z':p['z']}
                self.trace('npc',p['id'],['alive','urgent-needs','wait-retry'],result['error'],source='safety-rule',chosen=kind)

    def finish_action(self,p,a):
        if p.get('action') is not a:return
        queued=copy.deepcopy(p['queue'])
        kind=a['kind'];target=a['target']
        if kind=='care' and target in self.people:
            child=self.people[target];child['care_count']=child.get('care_count',0)+1
            p['care_given']=p.get('care_given',0)+1
            self.update_growth_goal(child)
        if kind=='mentor':p['mentoring_count']=p.get('mentoring_count',0)+1
        if p['id']!='player' and not queued and kind in ('buy','cook') and a['source'] not in ('player','player-queue'):
            follow=['cook','eat'] if kind=='buy' else ['eat']
            queued=[{'id':self.new_id('plan'),'kind':k,'target':None,'source':'plan','name':ACTIONS[k]['name']} for k in follow]
        super().finish_action(p,a)
        if kind=='cohabit' and p['partner']:
            self.cohabit(p,self.people[p['partner']])
        self.update_growth_goal(p)
        if p['alive'] and p['presence']=='resident' and not p['action']:
            while queued:
                entry=queued.pop(0)
                outcome=self.start_action(p,entry['kind'],entry['target'],source=entry['source'])
                if outcome['ok']:
                    p['queue']=queued
                    if entry['source']=='plan':self.trace('npc',p['id'],['plan','continue'],'继续已选定的生活计划',source='plan',chosen=entry['kind'])
                    break
                if entry['source']=='player-queue':self.notice(f"{p['name']}的队列行动取消：{outcome['error']}")

    def memory_search(self,p,query='',participants=None,limit=5,focus=None):
        known=set(p['memories']);participants=set(participants or []);focus=set(focus or [])-{p['id']}
        query=query.lower().strip()
        # Latin word tokens plus explicit Chinese bigrams support short CJK queries.
        words=set(query.split())
        words.update(query[i:i+2] for i in range(len(query)-1) if '\u4e00'<=query[i]<='\u9fff')
        scored=[]
        index=getattr(self,'_memory_index',None)
        if index is None or getattr(self,'_indexed_events',0)>len(self.events):index={};self._indexed_events=0
        for e in self.events[getattr(self,'_indexed_events',0):]:index[e['id']]=e
        self._memory_index=index;self._indexed_events=len(self.events)
        for eid in known:
            e=index.get(eid)
            if e is None:continue
            if e['id'] not in known or p['id'] not in e['observers'] and not e['public']:continue
            text=(e['text']+' '+e['summary']).lower()
            lexical=sum(word in text for word in words)
            involvement=len(participants&set(e['subjects']))
            salience=2 if e['kind'] in ('birth','death','pregnancy','guardianship','social_decline','social','growth') else 0
            recency=1/(1+max(0,self.time-e['time'])/1440)
            relevant=bool(focus&set(e['subjects']))
            scored.append((relevant,lexical*4+involvement*3+salience+recency,e['time'],e))
        scored.sort(key=lambda row:(row[0],row[1],row[2],row[3]['id']),reverse=True)
        return [row[3] for row in scored[:min(5,max(0,limit))]]
