"""Population, six-stage development, guardianship and durable family history."""
from __future__ import annotations
from .content import DAY, FAMILY_NAMES, GIVEN_NAMES, JOBS, SKILLS, STAGES, STAGE_LABELS
from .navigation import distance, object_anchor


class Life:
    def add_xp(self,p,skill,amount):
        if amount<=0:return
        day=int(self.time//DAY)
        if p.get('xp_day')!=day:p['xp_day']=day;p['daily_xp']={}
        earned=p['daily_xp'].get(skill,0)
        amount=min(max(0,180-earned),amount*(.4 if earned>90 else 1))
        p['daily_xp'][skill]=earned+amount
        previous=int((p['skills'][skill]/100)**.5)
        p['skills'][skill]=min(10000,p['skills'][skill]+amount)
        p['interests'][skill]=min(100,p['interests'][skill]+amount*.008)
        level=min(10,int((p['skills'][skill]/100)**.5))
        if level>previous:self.milestone(p,f'skill:{skill}:{level}',f'{SKILLS[skill]}达到 {level} 级')
        if p['stage']=='toddler' and skill=='selfcare' and p['skills'][skill]>=25:self.milestone(p,'selfcare','学会了基础自理')

    def milestone(self,p,key,text):
        if any(m['key']==key for m in p['milestones']):return
        p['milestones'].append({'key':key,'time':self.time,'text':text})
        outside=p['presence']=='outside'
        observers=self.households.get(p['household'],{}).get('members',[]) if outside else []
        self.event('growth',[p['id']],f"{p['name']}：{text}。",f"{p['name']} reached milestone {key}.",
                   public=not outside and key.startswith(('stage','birth','death','partner','promotion')),observers=observers)

    def promotion_ready(self,p):
        c=p['career'];j=JOBS.get(c['job'])
        return bool(j and not c['retired'] and c['level']<3 and c['hours']>=c['level']*18 and p['skills'][j['skill']]>=c['level']**2*100)

    def assign_beds(self):
        for o in self.objects.values():
            if o['assigned'] and (o['assigned'] not in self.people or not self.people[o['assigned']]['alive'] or self.people[o['assigned']]['presence']!='resident'):
                previous=self.people.get(o['assigned'])
                if previous and previous.get('bed')==o['id']:previous['bed']=None
                o['assigned']=None
        for h in self.households.values():
            if not h['home']:continue
            for pid in h['members']:
                p=self.people[pid]
                if p['presence']!='resident':continue
                bed=self.objects.get(p['bed'])
                if bed and bed['assigned']==pid and bed['building']==h['home']:continue
                kinds=('crib',) if p['stage']=='infant' else ('bed',)
                beds=[o for o in self.objects.values() if o['building']==h['home'] and o['kind'] in kinds and o['assigned'] is None and not o['protected']]
                if beds:
                    o=beds[0];o['assigned']=pid;p['bed']=o['id']

    def relatives(self,p,depth=2):
        found={p['id']};front=[p['id']]
        for _ in range(depth):
            nxt=[]
            for pid in front:
                q=self.people.get(pid,{})
                nxt.extend(q.get('parents',[]));nxt.extend(q.get('children',[]))
            found.update(nxt);front=nxt
        return found

    def can_partner(self,p,q):
        return (p['id']!='player' and q['id']!='player' and p['id']!=q['id'] and p['alive'] and q['alive']
                and p['stage']=='adult' and q['stage']=='adult' and p['presence']=='resident' and q['presence']=='resident'
                and not p['partner'] and not q['partner'] and q['id'] not in self.relatives(p)
                and not (set(p['parents']) & set(q['parents'])) and p['relations'].get(q['id'],0)>=35)

    def birth_reservations(self):
        return sum(bool(p['pregnancy']) and p['pregnancy'].get('place','town')=='town'
                   for p in self.people.values() if p['alive'])

    def can_family(self,p,q):
        if p['id']=='player' or q['id']=='player':return False,'玩家不参加自动出生系统'
        if not p['alive'] or not q['alive'] or p['stage']!='adult' or q['stage']!='adult':return False,'家庭计划需要两位在世的成年居民'
        if p['presence']!='resident' or q['presence']!='resident':return False,'新的家庭计划需要双方在镇内共同生活'
        if p['partner']!=q['id'] or q['partner']!=p['id']:return False,'双方尚未建立伴侣关系'
        if p['sex']==q['sex']:return False,'当前版本的出生流程需要一位女性和一位男性伴侣'
        mother=p if p['sex']=='f' else q
        if mother['age']+4>=47:return False,'预计迎接新生命时将进入退休阶段，暂不建立新的孕育计划'
        if p['household']!=q['household'] or not p['household']:return False,'双方需要共同住所'
        if p['pregnancy'] or q['pregnancy']:return False,'家庭已有待出生孩子'
        if q['id'] in self.relatives(p) or set(p['parents'])&set(q['parents']):return False,'近亲不能进入出生流程'
        h=self.households[p['household']]
        if self.time<h['birth_cooldown']:return False,'家庭仍在上一轮育儿恢复期'
        if min(p['relations'].get(q['id'],0),q['relations'].get(p['id'],0))<55:return False,'双方关系还需要进一步发展'
        if len(self.residents())+self.birth_reservations()>=self.config['resident_cap']:return False,'居民名额已满'
        if h['money']-h['reserved_money']<45000 or h['food']<8:return False,'需要保留 450 元育儿费用与 8 份食物'
        if not any(o['building']==h['home'] and o['kind']=='crib' and not o['assigned'] and not o['protected'] for o in self.objects.values()):return False,'家中没有空闲婴儿床'
        if sum(self.people[k]['stage'] in ('infant','toddler') for k in h['members'])>=2:return False,'家庭照护能力已满'
        return True,''

    def start_pregnancy(self,p,q):
        ok,reason=self.can_family(p,q)
        if not ok:return False
        mother=p if p['sex']=='f' else q
        father=q if mother is p else p
        h=self.households[p['household']]
        crib=next(o for o in self.objects.values() if o['building']==h['home'] and o['kind']=='crib' and not o['assigned'] and not o['protected'])
        rid=self.new_id('birth')
        mother['pregnancy']={'id':rid,'due':self.time+4*DAY/self.config['life_scale'],'parents':[mother['id'],father['id']],
                              'household':h['id'],'crib':crib['id'],'place':'town','reserved_money':45000,'reserved_food':8,'consents':[p['id'],q['id']]}
        crib['protected'].append(rid);h['reservations'].append(rid);h['reserved_money']+=45000
        h['food']-=8
        h['version']+=1
        self.event('pregnancy',[p['id'],q['id']],f"{p['name']}与{q['name']}共同决定迎接新生命，预计还需 {4/self.config['life_scale']:g} 个小镇日。",
                   'Both adult partners consented to a family plan; a crib, budget and resident place are reserved.',public=True)
        self.trace('town',mother['id'],['life','birth','reserve'],'双方同意；床位、人口名额、监护与预算已保留',reservation=rid)
        return True

    def release_pregnancy(self,p):
        preg=p['pregnancy']
        if not preg:return
        h=self.households[preg['household']]
        h['reserved_money']=max(0,h['reserved_money']-preg['reserved_money'])
        h['food']+=preg.get('reserved_food',0)
        h['reservations']=[r for r in h['reservations'] if r!=preg['id']]
        h['version']+=1
        if preg['crib'] in self.objects:
            self.objects[preg['crib']]['protected']=[r for r in self.objects[preg['crib']]['protected'] if r!=preg['id']]
            self.objects[preg['crib']]['version']+=1
        p['pregnancy']=None

    def transfer_birth_outside(self,mother):
        preg=mother['pregnancy']
        if not preg or preg.get('place','town')=='outside':return
        crib=self.objects.get(preg['crib'])
        if crib:
            crib['protected']=[rid for rid in crib['protected'] if rid!=preg['id']]
            crib['version']+=1
        preg.update(place='outside',crib=None,transferred_at=self.time)
        # The same household retains the reserved food, funds, parents and deadline.
        self.trace('outside',mother['id'],['life','birth','transfer'],
                   '出生计划随全家转入镇外档案；释放镇内床位与人口名额，原预算和期限继续有效',reservation=preg['id'])

    def deliver_birth(self,mother):
        preg=mother['pregnancy']
        if not preg:return
        h=self.households[preg['household']]
        outside=preg.get('place','town')=='outside'
        crib=self.objects.get(preg['crib'])
        if not mother['alive']:
            self.release_pregnancy(mother);return
        if outside and (mother['presence']!='outside' or h['home']):
            raise RuntimeError('An outside birth plan must remain with its outside household')
        if not outside and (not crib or preg['id'] not in crib['protected']):
            raise RuntimeError('A committed town birth lost its protected crib')
        if not outside and len(self.residents())>=self.config['resident_cap']:
            raise RuntimeError('A reserved birth place was consumed by another transaction')
        pid=self.new_id('n')
        sex=self.rng.choice(['f','m'])
        name=self.rng.choice(FAMILY_NAMES)+self.rng.choice(GIVEN_NAMES)
        child=self.create_person(pid,name,sex,0,h['id'],None,self.rng.randint(1,8),
                                 presence='outside' if outside else 'resident',parents=preg['parents'])
        child['birth_plan']=preg['id']
        parents=[self.people[pid] for pid in preg['parents']]
        for trait in child['traits']:
            child['traits'][trait]=max(0,min(100,round(sum(p['traits'][trait] for p in parents)/len(parents))+self.rng.randint(-10,10)))
        parent=self.rng.choice(parents);child['appearance']=parent['appearance'];child['color']=parent['color']
        child['guardians']=[g for g in preg['parents'] if g in self.people and self.people[g]['alive'] and self.people[g]['stage'] in ('adult','elder')]
        for parent in preg['parents']:
            if parent in self.people and pid not in self.people[parent]['children']:self.people[parent]['children'].append(pid)
        if not outside:
            child['bed']=crib['id'];crib['assigned']=pid
            child['x'],child['z']=object_anchor(crib)
        self.balance(h,-preg['reserved_money'],'birth-care',preg['id'])
        h['birth_cooldown']=self.time+7*DAY/self.config['life_scale']
        self.release_pregnancy(mother)
        self.ensure_guardians(child)
        counter='outside_births' if outside else 'births'
        self.town[counter]=self.town.get(counter,0)+1
        self.milestone(child,'birth','出生于镇外家庭住所' if outside else f"出生于{self.buildings[h['home']]['name']}")
        self.trace('outside' if outside else 'town',pid,['life','birth','commit'],
                   '出生事务完成，永久身份与家谱已建立',reservation=preg['id'])

    def legal_guardian(self,child,p):
        if not p or p['id']=='player' or not p['alive'] or p['stage'] not in ('adult','elder'):return False
        if child['presence']=='outside':return p['presence']=='outside' and p['household']==child['household']
        return p['presence'] in ('resident','visitor','leaving')

    def ensure_guardians(self,child):
        if child['id']=='player' or not child['alive'] or child['stage'] not in ('infant','toddler','child','teen'):return
        outside=child['presence']=='outside'
        legal=lambda p:self.legal_guardian(child,p)
        guardians=[g for g in child['guardians'] if legal(self.people.get(g))]
        if not guardians:
            h=self.households.get(child['household'],{})
            choices=[self.people[g] for g in h.get('members',[]) if legal(self.people.get(g))]
            if not choices:
                choices=[p for p in self.people.values() if legal(p) and p['id'] in self.relatives(child)]
            if choices:
                guardians=[max(choices,key=lambda p:p['traits']['kind'])['id']]
                self.event('guardianship',[child['id'],guardians[0]],f"{self.people[guardians[0]]['name']}接下了对{child['name']}的监护。",'A living adult relative assumed guardianship.',public=not outside)
        child['guardians']=guardians
        child['community_care']=not guardians and not outside
        if not guardians and outside:
            if not child.get('outside_care'):
                child['outside_care']={'kind':'outside-community','since':self.time,'household':child['household']}
                self.event('guardianship',[child['id']],f"{child['name']}由镇外社区接管监护，身份与亲缘记录保留。",
                           'The outside community assumed guardianship. No town nursery place or town funds were used.')
                self.trace('outside',child['id'],['life','guardian','outside-community'],'镇外监护机构登记接管，不占用镇内照护床位')
        else:child.pop('outside_care',None)
        if not guardians and not outside:
            self.trace('town',child['id'],['life','guardian','community'],'社区照护接管，保留孩子原身份与亲缘')
        for gid in guardians:
            home=self.households.get(child['household'],{}).get('home')
            if home:self.people[gid]['permissions'][home]=self.time+2*DAY

    def advance_life(self,previous,now,*,force_outside=False):
        # Fixed ID, never selection or camera mode, defines the player's exception.
        due=[p for p in self.people.values() if p['id']!='player' and p['alive'] and
             (p['presence']!='outside' or force_outside or now>=p.get('outside_life_next',now))]
        for p in due:
            p['age']=(now-p['birth_time'])/DAY*self.config['life_scale']
            if p['death_age'] is not None and p['age']>=p['death_age']:
                self.die(p)
        for p in due:
            if not p['alive']:continue
            if p['pregnancy'] and p['pregnancy']['due']<=now:self.deliver_birth(p)
            stage=next(s[0] for s in reversed(STAGES) if p['age']>=s[2])
            if stage!=p['stage']:
                self.change_stage(p,stage)
            if p['presence']=='outside':
                self.ensure_guardians(p)
                deadlines=[now+20]
                deadlines.extend(p['birth_time']+s[2]*DAY/self.config['life_scale'] for s in STAGES if s[2]>p['age'])
                if p['pregnancy']:deadlines.append(p['pregnancy']['due'])
                if p['death_age'] is not None:deadlines.append(p['birth_time']+p['death_age']*DAY/self.config['life_scale'])
                p['outside_life_checked_at']=now;p['outside_life_next']=min(deadlines)
        if now-self.last_life_check>=20:
            for child in self.active():
                if child['stage'] in ('infant','toddler','child','teen'):
                    self.ensure_guardians(child)
                    # Public nursery is an actual care resource, not an invisible adult reassignment.
                    if child.get('community_care') or child['stage'] in ('infant','toddler') and min(child['needs'].values())<12:
                        self.community_care(child)
            self.last_life_check=now

    def community_care(self,child):
        if self.town['care_places']<=0:return
        last=child.get('last_community_care',-DAY)
        if self.time-last<90:return
        child['last_community_care']=self.time
        for k in ('hunger','hygiene','social','energy'):child['needs'][k]=min(100,child['needs'][k]+45)
        if child['stage']=='toddler':self.add_xp(child,'selfcare',4)
        self.town['fund']=max(0,self.town['fund']-100)
        self.event('care',[child['id']],f"社区照护站照顾了{child['name']}。",'The community nursery provided supervised care.')

    def change_stage(self,p,stage):
        self.cancel_action(p)
        p['stage']=stage;p['life_version']+=1
        self.goal_for_stage(p)
        self.milestone(p,'stage:'+stage,'进入'+STAGE_LABELS[stage]+'阶段')
        if stage=='toddler':
            bed=self.objects.get(p['bed'])
            if bed and bed['kind']=='crib' and bed['assigned']==p['id'] and p['presence']=='resident':
                bed.update(kind='bed',name='成长床',w=1.3,d=2.1,version=bed['version']+1)
                self.nav.rebuild()
        if stage in ('child','teen'):
            p['goals'].append({'kind':'education','target':stage,'completed':False})
        if stage=='adult':
            p['guardians']=[];p['community_care']=False
            p.pop('outside_care',None)
            p['education']['completed']=True
            knowledge=min(12,int(p['education']['attendance']/5))
            p['traits']['diligent']=min(100,p['traits']['diligent']+knowledge)
            self.assign_job(p)
        if stage=='elder':
            p['death_age']=self.rng.uniform(max(48,p['age']+.25),max(61,p['age']+1))
            p['career']['retired']=True
            p['selected_goal']='legacy'
            self.milestone(p,'retirement','从工作中退休，开始分享经验与陪伴家人')
        self.assign_beds()

    def assign_job(self,p):
        if p['stage']!='adult' or p['presence']!='resident':return
        existing=p['career']['job']
        if existing in JOBS and not p['career']['retired'] and sum(q['alive'] and q['presence']=='resident' and q['career']['job']==existing and not q['career']['retired'] for q in self.people.values())<=JOBS[existing]['capacity']:
            return
        options=[j for j,spec in JOBS.items() if sum(q['alive'] and q['presence']=='resident' and q['career']['job']==j and not q['career']['retired'] for q in self.people.values())<spec['capacity']]
        if options:
            job=max(options,key=lambda j:p['skills'][JOBS[j]['skill']])
            p['career'].update(job=job,level=1,hours=0,retired=False)
            self.event('career',[p['id']],f"{p['name']}开始担任{JOBS[job]['name']}。",f"I started a job at {job}.",public=True)

    def die(self,p):
        if p['id']=='player' or not p['alive']:return
        known_in_town=p['presence'] in ('resident','visitor','leaving')
        was_resident=p['presence']=='resident'
        self.cancel_action(p)
        p.pop('social_lock',None)
        if p['pregnancy']:self.release_pregnancy(p)
        p['alive']=False;p['presence']='deceased';p['life_version']+=1
        p['death_time']=self.time;p['career']['retired']=True
        h=self.households.get(p['household'])
        if h:
            h['members']=[pid for pid in h['members'] if pid!=p['id']]
            h['version']+=1
        heirs=[self.people[pid] for pid in p['children'] if pid in self.people and self.people[pid]['alive']]
        partner=self.people.get(p['partner'])
        if partner and partner['alive']:
            heirs.insert(0,partner)
            partner.setdefault('past_partners',[]).append({'person':p['id'],'ended':self.time,'reason':'death'})
            partner['partner']=None;partner['life_version']+=1
        estate=p['wallet'];self.balance(p,-estate,'estate-transfer',p['id'],field='wallet')
        if h and not h['members']:
            share=h['money']-h['reserved_money'];estate+=share
            self.balance(h,-share,'estate-transfer',p['id']);h['home']=None
        if heirs:
            for i,heir in enumerate(heirs):
                share=estate//len(heirs)+(1 if i<estate%len(heirs) else 0)
                hh=self.households.get(heir['household'])
                if hh:self.balance(hh,share,'inheritance',p['id'])
                else:self.balance(heir,share,'inheritance',p['id'],field='wallet')
        else:self.balance(self.town,estate,'unclaimed-estate',p['id'],field='fund')
        p['estate']={'settled':True,'amount':estate,'heirs':[q['id'] for q in heirs],'time':self.time}
        informed=[]
        for q in self.people.values():
            if q.get('action') and q['action']['target']==p['id']:self.cancel_action(q)
            nearby_family=not known_in_town and q['presence']=='outside' and h and q['household']==h['id']
            town_friend=known_in_town and q['presence'] in ('resident','visitor') and (q['relations'].get(p['id'],0)>25 or p['id'] in q['parents'])
            if q['alive'] and (town_friend or nearby_family):
                q['mood_effects'].append({'kind':'grief','source':p['id'],'until':self.time+3*DAY,'value':-18})
                informed.append(q['id'])
            if p['id'] in q['guardians']:self.ensure_guardians(q)
        self.assign_beds()
        self.town['deaths']+=1
        if was_resident:self.town['resident_deaths']=self.town.get('resident_deaths',0)+1
        self.event('death',[p['id']],f"{p['name']}走完了自己的一生。亲友仍会记得那些共同度过的日子。",f"{p['name']} died of old age. Their family history remains.",public=known_in_town,observers=informed)
        self.trace('town',p['id'],['life','death','estate','guardians'],'离世已结算；遗产只分配一次，家谱永久保留',estate=estate)

    def daily_update(self):
        self.weather=self.rng.choice(['晴','多云','薄雾'])
        self.town['stock']=min(240,self.town['stock']+70)
        self.town['arrivals_today']=0
        self.town['visitor_next']=int(self.time//DAY)*DAY+self.rng.randint(8*60,10*60)
        self.balance(self.town,10000,'municipal-grant',field='fund')
        for h in self.households.values():
            if not h['members'] or not h['home']:continue
            if h['money']<h['reserved_money']+15000:
                support=min(10000,self.town['fund'])
                if support<=0:continue
                self.balance(h,support,'household-assistance')
                self.balance(self.town,-support,'household-assistance',h['id'],field='fund')
                self.event('support',h['members'],'社区向需要帮助的家庭发放了生活补助。','The household received community assistance.',public=True)
            for pid in h['members']:
                p=self.people[pid]
                if p['stage']=='elder' and p['presence']=='resident':self.balance(h,1800,'pension',pid)
        self.assign_beds()

    def can_move_out(self,p):
        if p['id']=='player' or p['presence']!='resident' or p['stage'] not in ('adult','elder'):return False
        h=self.households.get(p['household'])
        if not h or not h['home'] or h['id']=='house0':return False
        if len(self.residents())<=8:return False
        members=[self.people[x] for x in h['members']]
        if any(q['id']=='player' or not q['alive'] or q['presence']!='resident' for q in members):return False
        plans=[q['pregnancy'] for q in members if q['pregnancy']]
        if set(h['reservations'])!={plan['id'] for plan in plans}:return False
        return p['stress']>60 or p['age']>40 and self.time-p['last_visit']>5*DAY

    def prepare_exit(self,p,kind):
        if kind=='move_out':
            if not self.can_move_out(p):return False
            h=self.households[p['household']]
            if not self.start_household_exit(h,'move_out','household-migration'):return False
            self.event('departure',h['members'],'这个家庭开始打点行装，准备到镇外生活。','The whole household prepared a move outside town.',public=True)
            return True
        return self.start_action(p,'leave',[0,30.5],source='schedule')['ok']

    def complete_exit(self,p,kind):
        if p['id']=='player':return
        actual=p.pop('exit_kind',kind)
        self.cancel_action(p)
        p['presence']='outside';p['exit_at']=None;p['life_version']+=1;p['last_visit']=self.time
        if actual=='move_out':
            h=self.households.get(p['household'])
            if h and all(self.people[pid]['presence']=='outside' or self.people[pid]['stage']=='infant' for pid in h['members']):
                for pid in h['members']:
                    q=self.people[pid]
                    self.cancel_action(q);q['presence']='outside';q['life_version']+=1
                h['home']=None
                self.town['emigrations']+=len(h['members'])
                self.event('migration',h['members'],'一家人离开了潮汐里，身份、关系和记忆继续保留。','The household left town together with their children.',public=True)
        else:self.event('departure',[p['id']],f"{p['name']}踏上了离镇的路。",f"{p['name']} left the town boundary.",public=True)
        self.assign_beds()

    def spawn_visitor(self):
        visitors=[p for p in self.active() if p['presence']=='visitor']
        if len(visitors)>=self.config['visitor_cap'] or len(self.active())>=21:return None
        outside=[p for p in self.people.values() if p['alive'] and p['presence']=='outside' and not p['household'] and p['stage'] in ('adult','elder') and self.time-p['last_visit']>DAY]
        if outside and self.rng.random()<.55:
            p=self.rng.choice(outside)
            p.update(presence='visitor',x=0,z=30,last_visit=self.time)
            p['life_version']+=1
        else:
            pid=self.new_id('v')
            name=self.rng.choice(FAMILY_NAMES)+self.rng.choice(GIVEN_NAMES)
            p=self.create_person(pid,name,self.rng.choice(['m','f']),self.rng.uniform(20,37),None,None,self.rng.randint(1,8),presence='visitor')
            p['wallet']=self.rng.randint(80000,180000)
        p['exit_at']=self.time+self.rng.randint(6*60,18*60)
        self.town['arrivals_today']+=1
        self.event('visitor',[p['id']],f"{p['name']}来到了小镇，也许只是经过，也许会在这里停留。",f"{p['name']} entered as a visitor.",public=True)
        self.start_action(p,'visit',[self.rng.uniform(-6,10),12],source='arrival')
        return p

    def migration_available(self,p):
        if p['presence']!='visitor' or p['stage']!='adult':return None
        if len(self.residents())+self.birth_reservations()>=self.config['resident_cap']:return None
        if len(self.residents())>=12 and self.town['births']==0:return None
        used={h['home'] for h in self.households.values() if h['members'] and h['home']}
        homes=[b for b in self.buildings.values() if b['kind']=='house' and b['id'] not in used
               and self.sleeping_places_fit(b['id'],[p])]
        return homes[0]['id'] if homes and p['wallet']>=60000 else None

    def settle_visitor(self,p):
        home=self.migration_available(p)
        if not home:return False
        h=self.new_household(self.new_id('house'),home,p['wallet']/100,16)
        p['wallet']=0;p['household']=h['id'];h['members'].append(p['id'])
        p['presence']='resident';p['exit_at']=None;p['life_version']+=1
        self.cancel_action(p);self.assign_beds();self.assign_job(p)
        self.town['immigrations']+=1
        self.event('migration',[p['id']],f"{p['name']}决定留下，住进了{self.buildings[home]['name']}。",f"{p['name']} accepted a home and became a resident.",public=True)
        self.trace('town',p['id'],['population','immigration','commit'],'住房、储蓄与人口名额核验完成',home=home)
        return True

    def town_decision(self):
        nodes=['town','life-safety','population']
        if self.time>=self.town['visitor_next'] and self.town['arrivals_today']<2:
            p=self.spawn_visitor()
            self.town['visitor_next']=self.time+self.rng.randint(150,300) if p else self.time+90
        for p in list(self.active()):
            if p['presence']=='visitor' and p['exit_at'] and self.time>=p['exit_at'] and not (p['action'] and p['action']['kind']=='leave'):
                self.prepare_exit(p,'leave')
        self.trace('town',None,nodes,'检查人口上限、每日访客、已到期离镇与预留出生名额',
                   residents=len(self.residents()),visitors=sum(p['presence']=='visitor' for p in self.active()),birth_reservations=self.birth_reservations())
