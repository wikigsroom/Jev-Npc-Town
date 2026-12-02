"""Atomic households, retained identity, and a finite staffed care service."""
from .content import DAY, CATALOG
from .navigation import distance, object_anchor


class Population:
    def sleeping_places_fit(self,home,members):
        free=[o for o in self.objects.values() if o['building']==home and not o['assigned'] and not o['protected'] and not o['users']]
        # An unassigned former growth bed reverts to a crib before allocation.
        kinds=['crib' if o.get('nursery_origin') and o['kind']=='bed' else o['kind'] for o in free]
        infants=sum(p['stage']=='infant' for p in members)
        return kinds.count('crib')>=infants and kinds.count('bed')>=len(members)-infants

    def spawn_visitor(self):
        # Former resident households can return together with the same identities.
        self.advance_life(self.time,self.time,force_outside=True)
        remaining=min(self.config['visitor_cap']-sum(p['presence']=='visitor' for p in self.active()),21-len(self.active()))
        groups=[h for h in self.households.values() if not h['home'] and h['members'] and len(h['members'])<=remaining
                and any(self.people[pid]['stage'] in ('adult','elder') for pid in h['members'])
                and all(self.people[pid]['alive'] and self.people[pid]['presence']=='outside' and not self.people[pid]['pregnancy']
                        and self.time-self.people[pid]['last_visit']>DAY for pid in h['members'])]
        if groups and self.rng.random()<.35:
            h=self.rng.choice(groups);deadline=self.time+self.rng.randint(360,900)
            for i,pid in enumerate(h['members']):
                p=self.people[pid];p.update(presence='visitor',x=i*.65,z=30,last_visit=self.time,exit_at=deadline,life_version=p['life_version']+1)
                if p['stage']!='infant':self.start_action(p,'visit',[i*.65,15],source='return-visit')
            for pid in h['members']:self.ensure_guardians(self.people[pid])
            self.town['arrivals_today']+=1
            self.event('visitor',h['members'],'熟悉的邻居一家回到了镇口，带着原来的身份与故事。','The former resident household returned together with its existing identities.',public=True)
            return self.people[h['members'][0]]
        return super().spawn_visitor()

    def migration_available(self,p):
        h=self.households.get(p['household'])
        if not h or h['home']:return super().migration_available(p)
        members=[self.people[pid] for pid in h['members']]
        if p['presence']!='visitor' or p['stage']!='adult' or not all(q['presence']=='visitor' for q in members):return None
        if len(self.residents())+self.birth_reservations()+len(members)>self.config['resident_cap'] or h['money']<60000:return None
        used={hh['home'] for hh in self.households.values() if hh['home'] and hh['members']}
        for b in self.buildings.values():
            if b['kind']=='house' and b['id'] not in used:
                if self.sleeping_places_fit(b['id'],members):return b['id']
        return None

    def settle_visitor(self,p):
        h=self.households.get(p['household'])
        if not h or h['home']:return super().settle_visitor(p)
        home=self.migration_available(p)
        if not home:return False
        h['home']=home;h['version']+=1
        for pid in h['members']:
            q=self.people[pid];self.cancel_action(q);q.update(presence='resident',exit_at=None,life_version=q['life_version']+1)
            self.assign_job(q)
        self.assign_beds();self.town['immigrations']+=len(h['members'])
        self.event('migration',h['members'],'这一家人共同决定回镇定居，住房与名额已一次确认。','The entire returning household accepted a home in one transaction.',public=True)
        return True

    def housing_offer(self,p,q):
        if not (p['alive'] and q['alive'] and p['stage']=='adult' and q['stage']=='adult'
                and p['presence']=='resident' and q['presence']=='resident'
                and p['partner']==q['id'] and q['partner']==p['id']
                and p['household']!=q['household'] and not p['pregnancy'] and not q['pregnancy']):return None
        moving=[p['id'],q['id']]
        for child in self.residents():
            if child['stage'] in ('infant','toddler','child','teen') and child['guardians'] and set(child['guardians'])<=set(moving):moving.append(child['id'])
        used={h['home'] for h in self.households.values() if h['home'] and h['members']}
        for home in self.buildings:
            b=self.buildings[home]
            if b['kind']!='house' or home in used:continue
            if self.sleeping_places_fit(home,[self.people[pid] for pid in moving]):return {'home':home,'people':moving}
        # Joining an existing partner household can retain an elderly relative.
        for base,other in [(p,q),(q,p)]:
            h=self.households.get(base['household'])
            if not h or h['reservations']:continue
            additions=[pid for pid in moving if pid not in h['members']]
            if self.sleeping_places_fit(h['home'],[self.people[pid] for pid in additions]):return {'home':h['home'],'household':h['id'],'people':moving}
        return None

    def cohabit(self,p,q):
        offer=self.housing_offer(p,q)
        if not offer:return False
        h=self.households.get(offer.get('household'))
        if h is None:h=self.new_household(self.new_id('house'),offer['home'],0,0);h['meals']=0
        oldgroups={}
        for pid in offer['people']:
            person=self.people[pid]
            if person['household']!=h['id']:oldgroups.setdefault(person['household'],[]).append(pid)
        for hid,members in oldgroups.items():
            old=self.households[hid];fraction=len(members)/len(old['members'])
            share=int((old['money']-old['reserved_money'])*fraction)
            self.balance(old,-share,'household-split',h['id']);self.balance(h,share,'household-merge',hid)
            for item in ('food','meals'):
                quantity=int(old[item]*fraction);old[item]-=quantity;h[item]+=quantity
            for pid in members:
                old['members'].remove(pid);h['members'].append(pid)
                person=self.people[pid];self.cancel_action(person);person['household']=h['id'];person['life_version']+=1
                if person['bed'] in self.objects:self.objects[person['bed']]['assigned']=None
                person['bed']=None
            old['version']+=1
            if not old['members']:old['home']=None
        h['version']+=1;self.assign_beds()
        for pid in offer['people']:
            person=self.people[pid];bed=self.objects.get(person['bed'])
            if bed:self.start_action(person,'rest',bed['id'],source='household-move')
        self.event('household',offer['people'],f"{p['name']}与{q['name']}共同组建家庭，住进了{self.buildings[h['home']]['name']}。",'Both partners agreed to share a home. Household funds and dependents moved together.',public=True)
        return True

    def assign_beds(self):
        changed=False
        for o in self.objects.values():
            previous=self.people.get(o['assigned'])
            if o.get('nursery_origin') and previous and (not previous['alive'] or previous['presence']!='resident'):
                if previous.get('bed')==o['id']:previous['bed']=None
                o['assigned']=None
            if o.get('nursery_origin') and o['kind']=='bed' and not o['assigned'] and not o['users'] and not o['protected']:
                spec=CATALOG['crib'];o.update(kind='crib',name=spec['name'],w=spec['w'],d=spec['d'],version=o['version']+1)
                changed=True
        super().assign_beds()
        if changed:self.nav.rebuild()

    def change_stage(self,p,stage):
        self.end_community_care(p)
        super().change_stage(p,stage)

    def die(self,p):
        self.end_community_care(p)
        super().die(p)

    def end_community_care(self,p):
        care=p.pop('care_visit',None)
        if care:
            bed=self.objects.get(care['bed'])
            if bed:bed['users']=[pid for pid in bed['users'] if pid!=p['id']]
            if p.get('action') and p['action']['kind']=='nursery':self.cancel_action(p)

    def community_care(self,child):
        if child['presence']=='outside':self.ensure_guardians(child);return
        if child.get('care_visit') or self.time-child.get('last_community_care',-DAY)<90:return
        beds=[o for o in self.objects.values() if o['building']=='workshop' and o['kind'] in ('crib','bed') and not o['users']]
        occupants=sum(bool(p.get('care_visit')) for p in self.active())
        if not beds or occupants>=self.town['care_places'] or self.town['fund']<100:return
        bed=min(beds,key=lambda b:(b['kind']!=('crib' if child['stage']=='infant' else 'bed'),b['id']))
        route=self.nav.path(child,object_anchor(bed))
        if route is None:return
        self.cancel_action(child);bed['users'].append(child['id'])
        self.balance(self.town,-100,'nursery-service',child['id'],field='fund')
        child['care_visit']={'bed':bed['id'],'elapsed':0,'origin':[child['x'],child['z']]}
        child['action']={'id':self.new_id('care'),'kind':'nursery','name':'社区接送与照护','target':bed['id'],
                         'phase':'walking','path':route,'destination':object_anchor(bed),'elapsed':0,'duration':60,
                         'source':'community-service','created':self.time,'started':True,'life_version':child['life_version']}
        self.event('care',[child['id']],f"照护站为{child['name']}保留床位并安排接送。",'The funded nursery reserved one supervised place and dispatched an escort.')

    def advance_action(self,p,dt):
        care=p.get('care_visit');a=p['action']
        if not care:return super().advance_action(p,dt)
        if not a or a['kind']!='nursery':self.end_community_care(p);return
        if a['phase']=='walking':
            budget=1.4*dt;p['moving']=False
            while a['path'] and budget>0:
                x,z=a['path'][0];d=distance([p['x'],p['z']],[x,z])
                if d<.03:a['path'].pop(0);continue
                step=min(budget,d)
                if not self.nav.move(p,x-p['x'],z-p['z'],step):
                    self.end_community_care(p);return
                p['moving']=True;budget-=step
            if a['path']:return
            a['phase']='active';p['moving']=False
        amount=min(dt,60-a['elapsed']);a['elapsed']+=amount
        for key in p['needs']:p['needs'][key]=min(100,p['needs'][key]+80*amount/60)
        if p['stage']=='toddler':self.add_xp(p,'selfcare',4*amount/60)
        if a['elapsed']>=60:
            p['last_community_care']=self.time;p['care_count']=p.get('care_count',0)+1
            self.update_growth_goal(p);self.end_community_care(p)
            self.event('care',[p['id']],f"{p['name']}完成了一次社区照护。",'I received a full supervised care session at the nursery.')

    def complete_exit(self,p,kind):
        if not p['alive'] or p['presence'] not in ('resident','visitor','leaving'):return
        actual=p.get('exit_kind',kind)
        if actual not in ('move_out','visitor-family'):return super().complete_exit(p,kind)
        h=self.households.get(p['household'])
        if not h:return
        self.cancel_action(p,next_delay=DAY);p['exit_ready']=True;p['exit_ready_position']=[p['x'],p['z']]
        for pid in h['members']:
            q=self.people[pid]
            if q.get('exit_ready') and (q['action'] or distance([q['x'],q['z']],q.get('exit_ready_position',[q['x'],q['z']]))>.1):
                q.pop('exit_ready',None);q.pop('exit_ready_position',None)
        if not all(self.people[pid].get('exit_ready') or self.people[pid]['stage']=='infant' for pid in h['members']):return
        if not any(self.people[pid]['stage'] in ('adult','elder') for pid in h['members']):
            self.cancel_household_exit(h,'监护条件变化，未成年人暂留镇内照护');return
        for pid in h['members']:
            member=self.people[pid];self.end_community_care(member);self.cancel_action(member)
            member.update(presence='outside',exit_at=None,last_visit=self.time,life_version=member['life_version']+1)
            member['outside_life_next']=self.time
            self.transfer_birth_outside(member)
            member.pop('exit_ready',None);member.pop('exit_ready_position',None);member.pop('exit_kind',None)
        h['home']=None;h['version']+=1
        h.pop('exit_plan',None)
        for pid in h['members']:self.ensure_guardians(self.people[pid])
        if actual=='move_out':self.town['emigrations']+=len(h['members'])
        self.assign_beds()
        self.event('migration',h['members'],'全家已到达镇口，一同迁往新的住所。身份与亲缘继续保留。','The whole household crossed the town boundary together.',public=True)

    def prepare_exit(self,p,kind):
        h=self.households.get(p['household'])
        if kind=='leave' and p['presence']=='visitor' and h and not h['home']:
            return self.start_household_exit(h,'visitor-family','family-visit-end')
        return super().prepare_exit(p,kind)

    def start_household_exit(self,h,kind,source):
        if h.get('exit_plan'):return True
        members=[self.people[pid] for pid in h['members']]
        if not any(q['alive'] and q['stage'] in ('adult','elder') for q in members):return False
        movers=[q for q in members if q['stage']!='infant']
        if any(not self.legal_action(q,'leave',[0,30.5])[0] or self.nav.path(q,[0,30.5]) is None for q in movers):return False
        h['exit_plan']={'kind':kind,'source':source,'started':self.time}
        for q in movers:
            result=self.start_action(q,'leave',[0,30.5],source=source)
            if not result['ok']:
                self.cancel_household_exit(h,'家庭离镇路线已变化，原住房与出生预留保留');return False
            q['exit_kind']=kind;q.pop('exit_ready',None);q.pop('exit_ready_position',None)
        return True

    def cancel_household_exit(self,h,reason):
        h.pop('exit_plan',None)
        for pid in h['members']:
            q=self.people[pid]
            if q.get('action') and q['action']['kind']=='leave':self.cancel_action(q)
            q.pop('exit_kind',None);q.pop('exit_ready',None);q.pop('exit_ready_position',None)
            self.ensure_guardians(q)
        self.trace('town',None,['population','departure','cancel'],reason,household=h['id'])

    def town_decision(self):
        for h in self.households.values():
            plan=h.get('exit_plan')
            if not plan:continue
            members=[self.people[pid] for pid in h['members']]
            if not any(q['alive'] and q['stage'] in ('adult','elder') for q in members):
                self.cancel_household_exit(h,'离镇家庭已无同行成年监护人，暂留镇内照护');continue
            for q in members:
                if q['stage']=='infant':continue
                if q.get('exit_ready') and (q['action'] or distance([q['x'],q['z']],[0,30.5])>1.1):q.pop('exit_ready',None)
                if q.get('exit_ready') or q['action']:continue
                if self.start_action(q,'leave',[0,30.5],source=plan['source'])['ok']:q['exit_kind']=plan['kind']
        return super().town_decision()
