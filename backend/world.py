"""Authoritative, serializable single-clock town simulation."""
from __future__ import annotations
import copy
import math
import random
import threading
import uuid

from .content import ACTIONS, BUILDINGS, CATALOG, COLORS, CONTENT_VERSION, DAY, JOBS, NEEDS, RESIDENTS, SKILLS, STAGES, TREE_VERSION, SAVE_SCHEMA, READABLE_SAVE_SCHEMAS
from .navigation import Navigation, distance, in_building, object_anchor
from .activities import Activities
from .life import Life
from .decisions import Decisions
from .systems import Systems
from .population import Population
from .social import Social
from .decision_journal import DecisionJournal


class World(Social, Population, Systems, Activities, Life, Decisions, DecisionJournal):
    SCHEMA = SAVE_SCHEMA

    def __init__(self, seed=2301, player_name="旅人", life_scale=1, *, broker=None, state=None):
        self.lock = threading.RLock()
        self.broker = broker
        self.epoch = uuid.uuid4().hex
        self.input = [0.0, 0.0]
        self.input_ttl = 0.0
        self.focused = True
        self.pending = {}
        self.notices = []
        if state is not None:
            self.restore(state)
            return
        self.id = uuid.uuid4().hex
        self.init_journal()
        self.seed = int(seed)
        self.rng = random.Random(self.seed)
        self.time = 9*60.0
        self.start_time = self.time
        self.seq = 0
        self.people = {}
        self.households = {}
        self.buildings = {b['id']:copy.deepcopy(b) for b in BUILDINGS}
        self.objects = {}
        self.events = []
        self.ledger = []
        self.traces = []
        self.processed_commands = {}
        self.config = {'life_scale':float(life_scale) if life_scale in (1,2,4,8) else 1.0,
                       'resident_cap':16,'visitor_cap':4,'target_population':[8,12],'outside_life_version':1}
        self.mode = 'role'
        self.current_household = 'house0'
        self.speed = 1
        self.paused = True
        self.weather = '晴'
        self.last_day = int(self.time//DAY)
        self.last_life_check = self.time
        self.next_town_check = self.time + 1
        self.town = {'fund':30000,'stock':160,'care_places':4,'visitor_next':self.time+40,
                     'arrivals_today':0,'births':0,'outside_births':0,'deaths':0,'immigrations':0,'emigrations':0}
        self.stats = {'eligible':0,'model':0,'fallback':0,'stale':0,'errors':0,'seconds':[],
                      'tree':TREE_VERSION,'steps':0,'stuck':0}
        self.new_household('house0','home0',3000,24)
        for i in range(1,5):
            self.new_household('house'+str(i),'home'+str(i),self.rng.randint(1100,2400),24)
        self.create_furniture()
        self.nav = Navigation(self)
        self.nav.rebuild()
        self.create_person('player',str(player_name).strip()[:16] or '旅人','f',25,'house0',None,0)
        for i,(name,sex,age,hh,job,traits) in enumerate(RESIDENTS,1):
            self.create_person('n'+str(i),name,sex,age,hh,job,i,traits=traits)
        for a,b in [('n1','n2'),('n7','n8')]:
            self.people[a]['partner']=b
            self.people[b]['partner']=a
            self.relation(a,b,72)
        self.people['n4']['parents']=['n3']
        self.people['n4']['guardians']=['n3']
        self.people['n5']['parents']=['n6']
        self.people['n3']['children']=['n4']
        self.people['n6']['children']=['n5']
        for hh in self.households.values():
            for a in hh['members']:
                for b in hh['members']:
                    if a!=b:self.people[a]['relations'].setdefault(b,55)
        self.assign_beds()
        self.event('arrival',['player'],'你来到潮汐里。新的生活，从推开家门开始。','The traveler arrived in Tidehaven.',public=True)

    def new_id(self, prefix):
        self.seq += 1
        return f'{prefix}{self.seq}'

    def new_household(self, hid, home, money=900, food=12):
        self.households[hid]={'id':hid,'home':home,'members':[],'money':round(money*100),
                              'food':food,'meals':4,'reserved_money':0,'reservations':[],
                              'birth_cooldown':0,'unhappy_since':None,'version':0,'autonomous':True}
        return self.households[hid]

    def create_furniture(self):
        layout=[('bed',-3.3,-1.7,0),('bed',-1.65,-1.7,0),('crib',.9,-2.6,0),
                ('shower',3.5,-2.85,0),('toilet',3.5,-.9,0),('fridge',3.5,1,270),
                ('stove',3.5,2.6,270),('table',-3.2,1.4,0),('chair',-3.2,2.8,90),
                ('shelf',-1.2,2.5,0),('sofa',.7,.0,180),('tv',.7,2,180),('desk',-4.1,.0,90)]
        for b in self.buildings.values():
            if b['kind']=='house':
                for typ,dx,dz,rot in layout:
                    self.add_object(typ,b['id'],b['x']+dx,b['z']+dz,rot)
        public={
            'shop':[('counter',0,-2,0),('toilet',-3,-2.8,0),('fridge',3,-2.8,0),('bench',-2,1,0),('bench',2,1,0)],
            'cafe':[('counter',0,-2,0),('stove',3,-2.7,0),('fridge',-3,-2.7,0),('toilet',-3,1,0),
                    ('table',-1.5,.5,0),('table',1.5,.5,0),('chair',-1.5,2,90),('chair',1.5,2,270)],
            'workshop':[('workbench',-4.7,-3.5,0),('workbench',-2.2,-3.5,0),('workbench',.4,-3.5,0),
                        ('desk',-4.7,.0,0),('desk',-2.2,.0,0),('shelf',3,-4.4,0),('care',4.8,-3.8,0),
                        ('crib',4.7,-1.5,0),('crib',2.8,-1.5,0),('bed',4.7,1,0),('bed',2.8,1,0),
                        ('fridge',-5.4,2.5,90),('toilet',-3.7,3.4,180),('shower',-1.8,3.4,180)]}
        for bid,items in public.items():
            b=self.buildings[bid]
            for typ,dx,dz,rot in items:self.add_object(typ,bid,b['x']+dx,b['z']+dz,rot)
        for x,z,rot in [(7,8,0),(12,8,0),(-8,9,0),(-5,13,180)]:self.add_object('bench',None,x,z,rot)
        self.add_object('memorial',None,9,14,0)

    def add_object(self, kind, building, x,z,rotation=0):
        spec=CATALOG[kind]
        oid=self.new_id('o')
        obj={'id':oid,'kind':kind,'name':spec['name'],'building':building,'x':float(x),'z':float(z),
             'rotation':rotation%360,'w':spec['w'],'d':spec['d'],'users':[],'protected':[],
             'assigned':None,'version':0,'solid':True,'nursery_origin':kind=='crib'}
        self.objects[oid]=obj
        return obj

    def create_person(self,pid,name,sex,age,household,job,appearance,traits=None,*,presence='resident',parents=None):
        stage=next(s[0] for s in reversed(STAGES) if age>=s[2])
        hh=self.households.get(household)
        home=self.buildings[hh['home']] if hh and hh['home'] else None
        x,z=(home['x']+(len(hh['members'])-.5)*1.1,home['z']+2.9) if home else (0,30)
        p={'id':pid,'name':name,'sex':sex,'birth_time':self.time-age*DAY/self.config['life_scale'],
           'age':age,'stage':stage,'death_age':self.rng.uniform(max(48,age+.8),61) if stage=='elder' else None,
           'alive':True,'presence':presence,'household':household,'appearance':appearance,'color':COLORS[appearance%len(COLORS)],
           'traits':dict(zip(['outgoing','kind','diligent','frugal','brave'],traits or [self.rng.randint(30,85) for _ in range(5)])),
           'needs':{k:float(self.rng.randint(66,94)) for k in NEEDS},'skills':{k:float(self.rng.randint(0,60) if age>=19 else 0) for k in SKILLS},
           'career':{'job':job,'level':1,'hours':0.0,'retired':stage=='elder','earned':0},
           'education':{'attendance':0.0,'completed':age>=19,'grade':0.0},'health':100.0,'stress':0.0,
           'parents':parents or [],'children':[],'guardians':[],'partner':None,'pregnancy':None,
           'relations':{},'memories':[],'milestones':[],'goals':[], 'mood_effects':[],
           'permissions':{},'x':x,'z':z,'heading':0.0,'action':None,'queue':[],
           'life_version':0,'intent_version':0,'next_decision':self.time+2+(len(self.active())*2),
           'next_family':self.time+DAY/self.config['life_scale'],'last_visit':self.time,'exit_at':None,
           'wallet':0,'bed':None,'moving':False,'selected_goal':'belonging'}
        if pid=='player':p.update(stage='adult',death_age=None,age=25)
        self.people[pid]=p
        p['interests']={k:self.rng.randint(20,80) for k in SKILLS}
        p['interest_focus']=max(p['interests'],key=p['interests'].get)
        p['daily_xp']={};p['xp_day']=int(self.time//DAY)
        self.goal_for_stage(p)
        if hh:hh['members'].append(pid)
        if hasattr(self,'nav') and not self.nav.walkable(x,z,p):
            p['x'],p['z']=(home['x'],home['z']+home['d']/2+1) if home else (0,30)
        return p

    def active(self):
        return [p for p in self.people.values() if p['alive'] and p['presence'] in ('resident','visitor','leaving')]

    def residents(self):
        return [p for p in self.people.values() if p['id']!='player' and p['alive'] and p['presence']=='resident']

    def relation(self,a,b,delta):
        if a==b or a not in self.people or b not in self.people:return
        for x,y in [(a,b),(b,a)]:
            self.people[x]['relations'][y]=max(-100,min(100,self.people[x]['relations'].get(y,0)+delta))

    def event(self,kind,subjects,text,summary='',*,public=False,observers=None):
        people=[self.people[s] for s in subjects if s in self.people]
        visible=set(subjects)|set(observers or [])
        present=[p for p in people if p['presence'] in ('resident','visitor','leaving')]
        if public and present:
            visible.update(p['id'] for p in self.active() if any(distance([p['x'],p['z']],[q['x'],q['z']])<6 for q in present))
        ev={'id':self.new_id('ev'),'time':self.time,'kind':kind,'subjects':list(subjects),'text':text,
            'summary':summary or text,'public':public,'observers':sorted(visible),'knowledge':'firsthand'}
        self.events.append(ev)
        for pid in visible:
            if pid in self.people:
                self.people[pid]['memories'].append(ev['id'])
                self.people[pid]['memories']=self.people[pid]['memories'][-40:]
        return ev

    def notice(self,text,kind='info'):
        self.notices.append({'id':self.new_id('notice'),'text':str(text),'kind':kind,'time':self.time})
        self.notices=self.notices[-12:]

    def trace(self,scope,actor,nodes,reason,**extra):
        row={'id':self.new_id('trace'),'time':self.time,'tree':TREE_VERSION,'scope':scope,'actor':actor,
             'nodes':nodes,'reason':reason,**extra}
        self.traces.append(row)
        self.traces=self.traces[-400:]
        return row

    def step(self,dt,*,force=False,allow_decisions=True):
        if not math.isfinite(dt) or dt<=0:return
        with self.lock:
            if (self.paused or not self.focused) and not force:return
            self.collect_decisions()
            remaining=dt
            while remaining>1e-8:
                amount=min(remaining,1.0)
                remaining-=amount
                previous=self.time
                self.time+=amount
                # Irreversible transitions precede ordinary activity completions.
                self.advance_life(previous,self.time)
                for p in list(self.active()):
                    self.update_needs(p,amount)
                    self.interrupt_for_needs(p)
                    if self.paused and not force:break
                    if p['id']=='player' and self.mode=='role' and self.input_ttl>0:
                        self.input_ttl=max(0,self.input_ttl-amount)
                        self.nav.move(p,*self.input,1.8*amount)
                        p['moving']=True
                    else:self.advance_action(p,amount)
                if int(self.time//DAY)>self.last_day:
                    self.daily_update()
                    self.last_day=int(self.time//DAY)
                if self.time>=self.next_town_check:
                    self.town_decision()
                    self.next_town_check=self.time+30
                if allow_decisions:self.dispatch_decisions()
                self.stats['steps']+=1
                if self.paused and not force:break

    def update_needs(self,p,dt):
        infant=p['stage'] in ('infant','toddler')
        rates={'hunger':.055 if infant else .034,'energy':.022,'hygiene':.023,'bladder':.044,'social':.017,'fun':.020}
        for k,r in rates.items():p['needs'][k]=max(0,p['needs'][k]-r*dt)
        critical=sum(p['needs'][k]<8 for k in ('hunger','energy','hygiene'))
        p['health']=max(20,min(100,p['health']+(-.012*critical if critical else .007)*dt))
        p['stress']=max(0,min(100,100-sum(p['needs'].values())/6))
        p['mood_effects']=[m for m in p['mood_effects'] if m['until']>self.time]

    def export(self):
        with self.lock:
            keys=['id','seed','time','start_time','seq','people','households','buildings','objects','events','ledger','current_household',
                  'traces','processed_commands','config','mode','speed','paused','weather','last_day',
                  'last_life_check','next_town_check','town','stats']
            state={k:copy.deepcopy(getattr(self,k)) for k in keys}
            state.update(schema=self.SCHEMA,content=CONTENT_VERSION,rng=self.rng.getstate())
            state['decision_journal']=copy.deepcopy(self.journal)
            return state

    def restore(self,state):
        if not isinstance(state,dict) or type(state.get('schema')) is not int or state.get('schema') not in READABLE_SAVE_SCHEMAS or state.get('content')!=CONTENT_VERSION:raise ValueError('存档版本不兼容')
        for k in ['id','seed','time','start_time','seq','people','households','buildings','objects','events',
                  'traces','processed_commands','config','mode','speed','paused','weather','last_day',
                  'last_life_check','next_town_check','town','stats']:
            setattr(self,k,copy.deepcopy(state[k]))
        def tuples(v):return tuple(tuples(x) for x in v) if isinstance(v,(list,tuple)) else v
        self.rng=random.Random();self.rng.setstate(tuples(state['rng']))
        self.paused=True
        self.ledger=copy.deepcopy(state.get('ledger',[]))
        self.current_household=state.get('current_household','house0')
        self.init_journal(state.get('decision_journal'))
        for h in self.households.values():h.setdefault('autonomous',True)
        for p in self.people.values():
            p.setdefault('interests',{k:50 for k in SKILLS});p.setdefault('interest_focus','knowledge')
            p.setdefault('daily_xp',{});p.setdefault('xp_day',int(self.time//DAY));self.goal_for_stage(p)
        self.pending={}
        self.nav=Navigation(self);self.nav.rebuild()
        if not self.config.get('outside_life_version'):
            self.town.setdefault('outside_births',0)
            for p in self.people.values():
                if p['presence']=='outside':self.ensure_guardians(p)
            for h in self.households.values():
                kinds={self.people[pid].get('exit_kind') for pid in h['members']}-{None}
                if len(kinds)==1 and not h.get('exit_plan'):
                    kind=next(iter(kinds))
                    h['exit_plan']={'kind':kind,'source':'household-migration' if kind=='move_out' else 'family-visit-end','started':self.time}
            self.config['outside_life_version']=1
            self.trace('storage',None,['save','migration','outside-life-v1'],'补齐旧存档镇外监护与离镇计划；不推进时钟或重新抽取人生结果')
        self.assert_invariants()

    def snapshot(self,debug=False):
        with self.lock:
            result={'id':self.id,'time':self.time,'day':int(self.time//DAY)+1,'mode':self.mode,'speed':self.speed,
                    'paused':self.paused,'focused':self.focused,'weather':self.weather,'config':self.config,
                    'people':self.active(),'households':list(self.households.values()),'buildings':list(self.buildings.values()),
                    'objects':list(self.objects.values()),'events':self.events[-70:],'notices':self.notices[-5:],
                    'town':self.town,'stats':self.stats,'catalog':CATALOG,'needs':NEEDS,'skills':SKILLS,'current_household':self.current_household,
                    'model':self.broker.status() if self.broker else {'loaded':False,'provider':'none','offline':True},
                    'thoughts':self.journal_previews(),'decision_revision':self.journal['clock'],'decision_branch':self.journal['branch'],
                    'archive':[{'id':p['id'],'name':p['name'],'stage':p['stage'],'alive':p['alive'],'presence':p['presence'],
                                'parents':p['parents'],'children':p['children'],'partner':p['partner'],'age':p['age']}
                               for p in self.people.values()]}
            if debug:result['traces']=self.traces[-120:]
            return copy.deepcopy(result)

    def assert_invariants(self):
        p=self.people['player']
        assert p['alive'] and p['stage']=='adult' and p['presence']=='resident' and not p['pregnancy']
        assert len(self.residents())<=self.config['resident_cap']
        assert len(self.residents())+self.birth_reservations()<=self.config['resident_cap']
        assert sum(p['presence']=='visitor' for p in self.active())<=self.config['visitor_cap']
        members=[]
        for h in self.households.values():
            assert h['money']>=0 and h['food']>=0 and h['meals']>=0 and h['reserved_money']>=0
            assert h['reserved_money']<=h['money']
            for pid in h['members']:
                assert self.people[pid]['household']==h['id'] and self.people[pid]['alive']
            members.extend(h['members'])
        assert len(members)==len(set(members))
        for p in self.people.values():
            assert all(math.isfinite(v) and 0<=v<=100 for v in p['needs'].values())
            assert p['id'] not in p['parents']
            if not p['alive']:assert p['action'] is None
            if p['pregnancy']:
                preg=p['pregnancy'];h=self.households[preg['household']]
                assert p['alive'] and preg['id'] in h['reservations'] and h['reserved_money']>=preg['reserved_money']
                if preg.get('place','town')=='outside':
                    assert p['presence']=='outside' and h['home'] is None and preg['crib'] is None
                else:
                    assert p['presence']=='resident' and h['home']
                    assert preg['id'] in self.objects[preg['crib']]['protected']
            if p['stage'] in ('infant','toddler','child','teen') and p['alive'] and p['presence']=='resident':
                assert any(g in self.people and self.people[g]['alive'] and self.people[g]['stage'] in ('adult','elder') and g!='player' for g in p['guardians']) or p.get('community_care')
            if p['alive'] and p['presence']=='outside' and p['stage'] in ('infant','toddler','child','teen'):
                assert any(self.legal_guardian(p,self.people.get(g)) for g in p['guardians']) or p.get('outside_care')
        return True
