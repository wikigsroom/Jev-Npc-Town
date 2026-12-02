"""Versioned rule trees around real NanoJev candidate scoring.

The model sees only the acting character's observations. Rules retain authority
over life events, legality, resources and asynchronous commit validation.
"""
from __future__ import annotations
import copy
import hashlib
import queue
import time
from .content import ACTIONS, DAY, JOBS
from .navigation import distance
from .decision_journal import LABELS


DESCRIPTIONS={
    'wait':'Pause briefly and reconsider shortly.',
    'eat':'Eat available food, improving hunger and ability to continue the day.',
    'cook':'Cook ingredients into two meals, practice cooking and prepare food for the household.',
    'sleep':'Sleep in an available bed and recover energy for several hours.',
    'rest':'Take a short rest on a seat to recover energy.',
    'shower':'Take a shower and restore hygiene.',
    'toilet':'Use the toilet and relieve bladder discomfort.',
    'relax':'Enjoy leisure time and improve fun.',
    'read':'Read a book to improve knowledge and fun.',
    'study':'Attend class or practice at a study desk to develop education and knowledge.',
    'exercise':'Exercise in the park to develop fitness and improve fun.',
    'work':'Attend a shift at the assigned workplace, earn wages and develop job skills.',
    'buy':'Buy four portions of food for 12 coins from the local grocery.',
    'chat':'Approach a neighbor and ask to have a friendly conversation.',
    'help':'Offer a neighbor practical help and build trust.',
    'care':'Attend to a dependent child: feed, clean and comfort them.',
    'mentor':'Share knowledge and life experience with a neighbor.',
    'remember':'Visit the memorial and take time to remember someone.',
    'visit':'Walk around the park and experience the neighborhood.',
    'leave':'Walk to the boundary and leave town as planned.',
    'move_out':'Move the household out of town together to seek a fresh start.',
    'partner':'Ask an eligible close friend whether they want to become partners.',
    'family':'Ask the current partner about a child, with money, care and a crib already available.',
    'invite':'Invite a neighbor to visit the household for a few hours.',
    'promote':'Apply for a qualified career promotion and higher wages.',
    'settle':'Use savings to move into an available home and settle in the town.',
    'cohabit':'Ask your partner to share a suitable home, bringing dependent children and agreed household resources together.',
}


class Decisions:
    def observed_context(self,p,*,options=None,participants=None,topic=''):
        h=self.households.get(p['household'],{})
        now=self.time%DAY
        need_words={
            'hunger':('very hungry and needs a meal','could eat a meal','well fed and not hungry'),
            'energy':('exhausted and needs sleep','somewhat tired','rested and energetic'),
            'hygiene':('dirty and needs washing','could use a wash','clean'),
            'bladder':('urgently needs the toilet','will need the toilet soon','comfortable and does not need the toilet'),
            'social':('lonely and needs company','would enjoy company','socially content'),
            'fun':('bored and needs recreation','would enjoy recreation','entertained and content'),
        }
        condition=lambda person,key:need_words[key][0 if person['needs'][key]<25 else 1 if person['needs'][key]<60 else 2]
        lines=[f"A life simulation in a small harbor town. Time {int(now//60):02d}:{int(now%60):02d}.",
               f"You are {p['name']}, stage {p['stage']}, a {p['presence']}.",
               'Your current physical and emotional condition: '+'; '.join(condition(p,k) for k in p['needs'])+'.',
               'Personality (0-100): '+', '.join(f'{k}={v}' for k,v in p['traits'].items())+'.',
               f"Household available money={(h.get('money',p['wallet'])-h.get('reserved_money',0))/100:.0f}; food={h.get('food',0)}; prepared meals={h.get('meals',0)}."]
        c=p['career'];job=JOBS.get(c['job'])
        if job:lines.append(f"Job: {c['job']}, level {c['level']}, hours {job['hours'][0]}:00-{job['hours'][1]}:00, retired={c['retired']}.")
        if p['stage'] in ('child','teen'):lines.append('School is at the community workshop from 09:00 to 15:00. Learning develops adult opportunities.')
        if p['partner']:lines.append('You have a partner: '+self.people[p['partner']]['name']+'.')
        children=[self.people[pid] for pid in p['children'] if pid in self.people and self.people[pid]['alive'] and self.people[pid]['stage'] in ('infant','toddler')]
        for child in children:
            if child['household']==p['household'] or distance([child['x'],child['z']],[p['x'],p['z']])<6:
                lines.append(f"Dependent child {child['name']} is {condition(child,'hunger')} and {condition(child,'hygiene')}.")
        # Candidate targets are observable; only this actor's own relationship
        # records and permitted memories may describe them.
        focal=set(participants or [])
        focal.update(o['target'] for o in options or [] if isinstance(o.get('target'),str) and o['target'] in self.people)
        focal.discard(p['id'])
        for pid in sorted(focal):
            person=self.people.get(pid)
            if person:
                connection=p.get('connections',{}).get(pid,{})
                lines.append(f"Your own relationship with {person['name']}: affinity={p['relations'].get(pid,0)}/100; "
                             f"familiarity={connection.get('familiarity',0)}/100; trust={connection.get('trust',0)}/100.")
        related=set(p['children'])|focal
        if p['partner']:related.add(p['partner'])
        memories=self.memory_search(p,query=' '.join([p.get('interest_focus',''),topic]).strip(),
                                    participants=related,focus=focal)
        if memories:
            lines.append('Recent personal memories:\n'+'\n'.join(
                f"- [{e['id']}; {e.get('knowledge','firsthand')}] {e['summary']}" for e in memories))
        else:lines.append('Recent personal memories: none available.')
        if p['mood_effects']:lines.append('You are experiencing: '+', '.join(m['kind'] for m in p['mood_effects'])+'.')
        lines.append(f"Current growth goal: {p['selected_goal']}. Personal interest: {p.get('interest_focus','knowledge')}.")
        descriptions={'outgoing':('prefers solitude','enjoys meeting people'),'kind':('protective of personal time','enjoys helping people'),
                      'diligent':('values leisure','values practice and career progress'),'frugal':('enjoys optional purchases','prefers saving money'),
                      'brave':('cautious about unfamiliar activities','confident trying unfamiliar activities')}
        lines.append('Personal preferences: '+', '.join(descriptions[k][int(v>=60)] for k,v in p['traits'].items() if v<40 or v>=60)+'.')
        return '\n'.join(lines),[e['id'] for e in memories]

    def feasible_options(self,p):
        stage=p['stage'];h=self.households.get(p['household'],{})
        hour=(self.time%DAY)/60
        kinds=['eat','toilet','shower','rest','relax','read','exercise','chat','help']
        if p['needs']['energy']<65 or hour>=21 or hour<6:kinds.append('sleep')
        if stage in ('child','teen') and 9<=hour<15:kinds.append('study')
        if stage=='toddler':kinds=['eat','rest','relax','exercise','chat']
        if stage in ('adult','elder'):
            kinds.append('invite')
            if p['career']['job'] and not p['career']['retired']:kinds.append('work')
            if h.get('food',0)<12:kinds.append('buy')
            if h.get('meals',0)<4:kinds.append('cook')
            if p['children']:kinds.append('care')
            if p['stage']=='elder':kinds.extend(['mentor','remember'])
            if self.promotion_ready(p):kinds.append('promote')
            if self.time>=p['next_family']:
                if p['partner']:kinds.extend(['family','cohabit'])
                else:kinds.append('partner')
            if self.can_move_out(p):kinds.append('move_out')
        if p['presence']=='visitor':kinds=['visit','chat','help','read','rest','eat']
        options=[]
        for kind in kinds:
            target=self.find_target(p,kind)
            if self.legal_action(p,kind,target)[0]:
                entity=self.people.get(target) or self.objects.get(target) if isinstance(target,str) else None
                label=(' Target: '+entity['name']+'.') if entity else ''
                options.append({'id':kind,'text':DESCRIPTIONS[kind]+label,'target':target,'key':kind+':'+str(target)})
        if p['presence']=='visitor' and self.time-p['last_visit']>120 and self.migration_available(p):
            options.append({'id':'settle','text':DESCRIPTIONS['settle'],'target':None})
        # Limit by relevant needs and scheduled commitments without inserting a hidden chosen answer.
        need_for={'eat':'hunger','sleep':'energy','rest':'energy','shower':'hygiene','toilet':'bladder','chat':'social','relax':'fun'}
        important=[o for o in options if o['id'] in ('work','study','care','family','partner','cohabit','settle','promote','move_out','buy')]
        def relevance(o):
            value=p['needs'].get(need_for.get(o['id']),70)
            if o['id'] in ('chat','relax'):value=min(70,value)
            # Equal relevance rotates deterministically, without using traits
            # to preselect the model's answer or consuming extra world RNG.
            tie=hashlib.blake2s(f"{p['id']}:{int(self.time//20)}:{o['id']}".encode(),digest_size=8).digest()
            return value,tie
        daily=sorted([o for o in options if o not in important],key=relevance)
        options=(important[:4]+daily[:max(3,8-len(important[:4]))])[:8]
        if len(options)<2:options.append({'id':'wait','text':DESCRIPTIONS['wait'],'target':None})
        self.rng.shuffle(options)
        return options

    def fallback_option(self,p,options):
        byid={o['id']:o for o in options}
        for need,action in sorted([('hunger','eat'),('energy','sleep'),('hygiene','shower'),('bladder','toilet'),('social','chat'),('fun','relax')],key=lambda pair:p['needs'][pair[0]]):
            if p['needs'][need]<45 and action in byid:return byid[action]
        for action in ('care','buy','study','work','cook','read','rest','visit','wait'):
            if action in byid:return byid[action]
        return options[0]

    def decision_agenda(self,p,options):
        partner=self.people.get(p['partner'])
        if partner and self.time>=p['next_family'] and self.can_family(p,partner)[0]:
            return ([{'id':'family','text':DESCRIPTIONS['family'],'target':partner['id']},
                     {'id':'wait','text':'Postpone the family discussion and continue ordinary daily life. Reconsider on a later day.','target':None}],
                    'Should you discuss having a child with your current partner today, or postpone that long-term decision? Either choice is allowed.',
                    'family-intent')
        return options,'Choose the next feasible action that fits this character and their current needs and commitments.','daily'

    def dispatch_decisions(self):
        pending_people={r['actor'] for r in self.pending.values()} | {r.get('initiator') for r in self.pending.values()}
        for p in sorted(self.active(),key=lambda p:p.get('last_model_request',0)):
            if p['id']=='player' or p['stage']=='infant' or p['action'] or p.get('exit_ready') or p.get('social_lock') or p['id'] in pending_people or self.time<p['next_decision']:continue
            options=self.feasible_options(p)
            if not options:p['next_decision']=self.time+10;continue
            if len(options)==1:
                self.start_action(p,options[0]['id'],options[0]['target'],source='single-legal');continue
            urgent=next((o for o in options if (o['id']=='eat' and p['needs']['hunger']<8) or (o['id']=='toilet' and p['needs']['bladder']<5)),None)
            if urgent:
                self.start_action(p,urgent['id'],urgent['target'],source='safety-rule')
                self.trace('npc',p['id'],['alive','critical-need','execute'],'严重生理需求优先',source='safety-rule',chosen=urgent['id'])
                continue
            hh=self.households.get(p['household'],{})
            if hh.get('exit_plan'):continue
            if not hh.get('autonomous',True):
                children=[q for q in self.active() if p['id'] in q['guardians'] and q['stage'] in ('infant','toddler') and min(q['needs'].values())<25]
                if children:self.start_action(p,'care',children[0]['id'],source='mandatory-care')
                continue
            if not p.get('model_opportunity'):
                p['model_opportunity']=True
                self.stats['eligible']+=1
            # Keep one of the three bounded worker slots for responses to an
            # interaction already under way. Two daily requests still keep
            # the single inference worker busy while people are thinking.
            daily_pending=sum(r['kind']=='daily' for r in self.pending.values())
            if self.broker and self.broker.available() and daily_pending<2:
                options,question,agenda=self.decision_agenda(p,options)
                state,memories=self.observed_context(p,options=options)
                self.submit_decision(p,'daily',state,options,question,memories=memories,decision_class=agenda)
            elif self.broker and not self.broker.failed:
                # Preserve this opportunity while waiting; do not lose it from E.
                p['next_decision']=self.time+2
            else:
                choice=self.fallback_option(p,options)
                p['model_opportunity']=False;self.stats['fallback']+=1
                self.trace('npc',p['id'],['alive','legal-actions','fallback'],'本地模型不可用；明确使用保障规则',source='fallback',chosen=choice['id'])
                self.start_action(p,choice['id'],choice['target'],source='fallback')

    def submit_decision(self,p,kind,state,options,question,**extra):
        # A restored/new world may reuse its saved sequence while the shared
        # worker still holds an older result. Namespace transport IDs by run.
        rid=self.epoch+':'+self.new_id('decision')
        request={'id':rid,'epoch':self.epoch,'actor':p['id'],'kind':kind,'life_version':p['life_version'],
                 'intent_version':p['intent_version'],'state':state,'options':copy.deepcopy(options),
                 'question':question,'submitted':self.time,'wall_started':time.monotonic(),**extra}
        request['related_versions']={}
        for option in options:
            target=option.get('target')
            if isinstance(target,str) and target in self.people:request['related_versions'][target]=self.people[target]['life_version']
            if isinstance(target,str) and target in self.objects:request['related_versions'][target]=self.objects[target]['version']
        if not self.broker or not self.broker.submit(request):
            if kind!='daily':
                self.stats['eligible']+=1;self.stats['fallback']+=1
                self.trace('npc',p['id'],['social-response','queue-unavailable'],'回应未能派发；没有得到同意，本次邀请取消',source='fallback')
            return False
        self.pending[rid]=request
        self.begin_decision_record(p,options,rid=rid,question=question,context=state,memories=extra.get('memories',[]),kind=kind)
        if kind!='daily' or not p.get('model_opportunity'):self.stats['eligible']+=1
        if kind=='daily':p['model_opportunity']=False
        p['next_decision']=self.time+5
        p['last_model_request']=self.time
        return True

    def begin_social(self,p,a):
        q=self.people.get(a['target'])
        if not q or not q['alive'] or q.get('social_lock') or q['action'] and q['action']['phase']=='active':
            self.cancel_action(p,'对方现在正忙');return
        if distance([p['x'],p['z']],[q['x'],q['z']])>2:
            self.cancel_action(p,'请再靠近对方一些');return
        if q['id']=='player':
            # NPCs never seize control of the player. The player may actively start a conversation.
            self.event('invitation',[p['id'],'player'],f"{p['name']}向你打了个招呼。按 E 可以与对方交谈。",'I greeted the traveler.')
            self.cancel_action(p,next_delay=30);return
        self.cancel_action(q)
        q['social_lock']=a['id']
        a['phase']='consent';a['consent_at']=self.time
        self.action_decision_status(a,'awaiting-consent','已向对方提出邀请，等待对方独立决定。')
        state,memories=self.observed_context(q,participants=[p['id']],topic=a['kind'])
        state+=f"\n{p['name']} is nearby and asks to {a['kind']}. Your relationship is {q['relations'].get(p['id'],0)}/100. You can freely decline."
        options=[{'id':'accept','text':'Accept the invitation and spend time on it.','target':None},
                 {'id':'decline','text':'Politely decline the invitation and continue your own day.','target':None}]
        if a['kind']=='family':state+='\nYou and your adult partner share a home. A crib, care capacity, money and a resident place are available. A child is a long-term responsibility.'
        success=self.submit_decision(q,'social',state,options,'Should you accept this particular social invitation?',
                                     initiator=p['id'],action_id=a['id'],memories=memories)
        if not success:
            q.pop('social_lock',None)
            self.cancel_action(p,'对方暂时想独处，稍后再试')

    def collect_decisions(self):
        if not self.broker:return
        while True:
            response=self.broker.poll()
            if response is None:break
            request=self.pending.pop(response.get('id'),None)
            if not request:continue
            p=self.people.get(request['actor'])
            stale=(request['epoch']!=self.epoch or not p or not p['alive'] or p['life_version']!=request['life_version'] or p['intent_version']!=request['intent_version'])
            for eid,version in request.get('related_versions',{}).items():
                entity=self.people.get(eid) or self.objects.get(eid)
                if not entity or entity.get('life_version',entity.get('version'))!=version:stale=True
            if stale:
                self.stats['stale']+=1
                self.revise_decision(request['id'],status='stale',reason='生命、意图或目标版本已变化；本次结果没有执行。',model_result=response.get('result'),error=response.get('error'))
                self.trace('npc',request['actor'],['model-result','revalidate','discard'],'状态已变化，丢弃旧推理结果',source='stale')
                self.release_social_request(request)
                continue
            failed=bool(response.get('error'))
            if failed:
                self.stats['errors']+=1;self.stats['fallback']+=1
                choice=self.fallback_option(p,request['options']) if request['kind']=='daily' else {'id':'decline','target':None}
                source='fallback'
            else:
                result=response['result'];selected=result['id']
                choice=next((o for o in request['options'] if o['id']==selected),None)
                if choice is None:
                    self.stats['errors']+=1
                    self.revise_decision(request['id'],status='rejected',reason='模型返回了候选列表以外的行动，已拒绝执行。',model_result=result)
                    self.release_social_request(request);continue
                source='model'
                self.stats['seconds'].append(result['seconds']);self.stats['seconds']=self.stats['seconds'][-2000:]
            self.revise_decision(request['id'],source=source,chosen=choice['id'],chosen_label=LABELS.get(choice['id'],choice['id']),
                                 status='selected',reason='已取得本地 JEV 选择，正在复核执行条件。' if source=='model' else '模型发生错误，采用明确标记的保障选择。',
                                 model_result=response.get('result'),error=response.get('error'),returned=self.time)
            self.trace('npc',p['id'],['alive',request.get('decision_class','legal-actions'),'NanoJev','revalidate','execute'],
                       'NanoJev 选择合法候选' if source=='model' else '模型失败后的显式保障策略',source=source,
                       candidates=[o['id'] for o in request['options']],chosen=choice['id'],
                       memories=request.get('memories',[]),result=response.get('result'),error=response.get('error'))
            adopted=False
            if request['kind']=='social':
                initiator=self.people.get(request['initiator'])
                a=initiator.get('action') if initiator else None
                if not a or a['id']!=request['action_id'] or a['phase']!='consent':
                    self.revise_decision(request['id'],status='stale',reason='对应邀请已结束，未提交这次回应。')
                    self.release_social_request(request);continue
                valid,invalid_reason=self.legal_action(initiator,a['kind'],p['id'])
                adopted=choice['id']=='decline' or valid
                if choice['id']=='accept' and valid:
                    a['phase']='active';a['duration']=max(4,ACTIONS[a['kind']]['duration']);a['consent_source']=source
                    self.revise_decision(request['id'],status='accepted',reason='已独立同意邀请；双方状态复核通过。',execution={'action_id':a['id'],'initiator':initiator['id']})
                    self.action_decision_status(a,'executing','对方已独立同意，互动开始。')
                    if a['kind']=='family':initiator['next_family']=self.time+DAY/self.config['life_scale'];p['next_family']=self.time+DAY/self.config['life_scale']
                    self.notice(f"{p['name']}：好啊，我们一起。" if a['kind']!='family' else f"{p['name']}愿意一起迎接新的家庭成员。")
                else:
                    self.release_social_request(request)
                    self.cancel_action(initiator,'对方婉拒了邀请。' if choice['id']=='decline' else invalid_reason,next_delay=40)
                    if a['kind']=='family':initiator['next_family']=self.time+DAY/self.config['life_scale']
                    self.revise_decision(request['id'],status='declined' if choice['id']=='decline' else 'rejected',
                                         reason='已选择婉拒，保留自己的安排。' if choice['id']=='decline' else '已经同意，但执行条件变化：'+invalid_reason)
                    if choice['id']=='decline':
                        self.event('social_decline',[p['id'],initiator['id']],f"{p['name']}：今天我想先安排自己的事情，下次再说吧。",'I politely declined the invitation.')
                    else:self.event('social_unavailable',[p['id'],initiator['id']],f"{p['name']}同意了邀请，但条件变化，本次互动未能开始。",'I agreed, but the invitation could no longer be executed.')
            else:
                if request.get('decision_class')=='family-intent':p['next_family']=self.time+DAY/self.config['life_scale']
                if choice['id']=='settle':adopted=self.settle_visitor(p)
                elif choice['id']=='move_out':adopted=self.prepare_exit(p,'move_out')
                else:
                    result=self.start_action(p,choice['id'],choice.get('target'),source=source,decision_id=request['id'])
                    adopted=result['ok']
                    if not result['ok']:
                        p['next_decision']=self.time+4
                        self.revise_decision(request['id'],status='rejected',reason='执行复核未通过：'+result['error'])
                if choice['id'] in ('settle','move_out'):
                    self.revise_decision(request['id'],status='committed' if adopted else 'rejected',reason='迁居安排已通过资源与人口检查。' if adopted else '当前住房、家庭或资源条件不再满足。')
            if source=='model' and adopted:self.stats['model']+=1
            if not adopted:
                self.stats['stale']+=1
                self.trace('npc',p['id'],['model-result','revalidate','not-adopted'],'目标当前不能执行，未计入模型采用次数',source='stale',chosen=choice['id'])

    def release_social_request(self,request):
        if request['kind']!='social':return
        p=self.people.get(request['actor'])
        if p and p.get('social_lock')==request.get('action_id'):p.pop('social_lock',None)

    def invalidate_pending(self):
        for request in self.pending.values():
            self.revise_decision(request['id'],status='cancelled',reason='小镇暂停、失焦或切换状态；未完成的推理不再提交。')
            p=self.people.get(request['actor'])
            if p:p['intent_version']+=1
            if request['kind']=='social':
                initiator=self.people.get(request['initiator'])
                if initiator and initiator['action'] and initiator['action']['id']==request['action_id']:
                    self.cancel_action(initiator,next_delay=4)
                self.release_social_request(request)
