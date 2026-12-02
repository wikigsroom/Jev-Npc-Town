"""Validated commands, reservations, movement and exactly-once activity effects."""
from __future__ import annotations
import copy
import math
from .content import ACTIONS, CATALOG, DAY, JOBS, STAGES
from .navigation import Navigation, distance, in_building, object_anchor


class Activities:
    def find_target(self,p,kind):
        if kind in ('wait','promote'):return None
        if kind in ('leave','move_out'):return [0.0,30.5]
        if kind in ('exercise','visit'):return [self.rng.uniform(-6,12),self.rng.uniform(9,15)]
        if kind in ('chat','help','mentor','invite','partner','family','cohabit'):
            candidates=[q for q in self.active() if q['id']!=p['id'] and q['stage']!='infant' and not q.get('social_lock')
                        and not any(b['kind']=='house' and in_building(q['x'],q['z'],b,-.1) and not self.nav.allowed(p,b) for b in self.buildings.values())]
            if kind in ('family','cohabit'):return p['partner']
            if kind=='partner':candidates=[q for q in candidates if self.can_partner(p,q)]
            return min(candidates,key=lambda q:distance([p['x'],p['z']],[q['x'],q['z']]))['id'] if candidates else None
        if kind=='care':
            children=[q for q in self.active() if q['stage'] in ('infant','toddler') and p['id'] in q['guardians']]
            return min(children,key=lambda q:min(q['needs'].values()))['id'] if children else None
        typ={'eat':['fridge','counter'],'cook':['stove'],'sleep':['bed'],'rest':['sofa','bench','chair'],
             'toilet':['toilet'],'shower':['shower'],'relax':['tv','bench'],'read':['shelf'],
             'study':['desk'],'work':['workbench','counter','stove'],'buy':['counter'],'remember':['memorial']}.get(kind,[])
        hh=self.households.get(p['household'],{})
        objects=[o for o in self.objects.values() if o['kind'] in typ and len(o['users'])<CATALOG[o['kind']]['capacity']
                 and (not o['building'] or self.nav.allowed(p,self.buildings[o['building']]))]
        if kind=='sleep':objects=[o for o in objects if o['assigned'] in (None,p['id'])]
        if kind=='work':objects=[o for o in objects if o['building']==p['career']['job']]
        if kind=='study':objects=[o for o in objects if o['building']=='workshop' or o['building']==hh.get('home')]
        if kind=='buy':objects=[o for o in objects if o['building']=='shop']
        if kind=='cook':objects=[o for o in objects if o['building']==hh.get('home')]
        if not objects:return None
        objects.sort(key=lambda o:distance([p['x'],p['z']],object_anchor(o))+(0 if o['building']==hh.get('home') else 15))
        return objects[0]['id']

    def legal_action(self,p,kind,target=None):
        if kind not in ACTIONS:return False,'未知行动'
        if not p['alive'] or p['presence'] not in ('resident','visitor','leaving'):return False,'角色当前不在镇上'
        if p['stage']=='infant' and kind!='wait':return False,'婴儿需要监护人照护'
        if kind in ('work','cook','partner','family','promote','invite','move_out') and p['stage'] not in ('adult','elder'):return False,'当前年龄阶段不能执行此行动'
        if kind in ('family','move_out','leave','partner') and p['id']=='player':return False,'玩家不参加自动人口生命周期'
        if kind in ('work','promote'):
            job=JOBS.get(p['career']['job'])
            if not job or p['career']['retired']:return False,'当前没有在职岗位'
            hour=(self.time%DAY)/60
            if kind=='work' and not job['hours'][0]<=hour<job['hours'][1]:return False,'现在不在工作时段'
            if kind=='promote' and not self.promotion_ready(p):return False,'工作时数或岗位技能还未达到晋升要求'
        h=self.households.get(p['household'])
        if kind=='buy' and not 8<=self.time%DAY/60<20:return False,'杂货店营业时间为 08:00–20:00'
        if kind=='cook' and (not h or h['food']<=0):return False,'需要一份食材'
        if kind=='eat' and h and h['food']+h['meals']<=0:return False,'家中没有食物，请到杂货店购买'
        if kind=='buy' and (not h or h['money']-h['reserved_money']<1200 or self.town['stock']<4):return False,'需要常住家庭、可用余额与店铺库存'
        if kind=='move_out' and not self.can_move_out(p):return False,'家庭尚不具备迁出条件'
        if isinstance(target,str) and target in self.objects:
            o=self.objects[target]
            if o['building'] and not self.nav.allowed(p,self.buildings[o['building']]):return False,'尚未获得住宅主人邀请'
            expected=self.object_actions(o)
            if kind not in expected:return False,'这个物件不支持此行动'
            if kind=='care':
                child=self.people.get(o['assigned'])
                if not child or child['stage'] not in ('infant','toddler'):return False,'请先选择需要照护的孩子'
                if p['id'] not in child['guardians']:return False,'当前角色不是孩子的监护人'
            if len(o['users'])>=CATALOG[o['kind']]['capacity'] and p['id'] not in o['users']:return False,'物件正在使用中'
            if kind=='sleep' and o['assigned'] not in (None,p['id']):return False,'床位已分配给其他住户'
        elif isinstance(target,str) and target in self.people:
            q=self.people[target]
            if kind not in ('chat','help','mentor','invite','partner','family','cohabit','care'):return False,'这项行动需要对应的设施'
            if not q['alive'] or q['presence'] not in ('resident','visitor'):return False,'对方已不在场'
            if any(b['kind']=='house' and in_building(q['x'],q['z'],b,-.1) and not self.nav.allowed(p,b) for b in self.buildings.values()):return False,'对方正在私人住宅内，等待外出或主人邀请后再互动'
            if kind=='partner' and not self.can_partner(p,q):return False,'双方年龄、亲缘或伴侣状态不符合条件'
            if kind=='family' and not self.can_family(p,q)[0]:return False,self.can_family(p,q)[1]
            if kind=='cohabit' and not self.housing_offer(p,q):return False,'共同居住需要双方成年、稳定伴侣关系和足够床位'
            if kind=='care' and p['id'] not in q['guardians']:return False,'当前角色不是孩子的监护人'
        elif kind not in ('wait','walk','exercise','visit','leave','move_out','promote'):
            return False,'没有可用的目标'
        return True,''

    def object_actions(self,o):
        primary=CATALOG[o['kind']]['action']
        extras={'counter':['work','eat'],'stove':['work'],'workbench':['work'],'desk':['read'],
                'bench':['relax'],'bed':['rest'],'shelf':['study']}.get(o['kind'],[])
        return [primary,*extras]

    def cancel_action(self,p,reason='',*,next_delay=1):
        if p.pop('model_opportunity',False):
            self.stats['opportunities_cancelled']=self.stats.get('opportunities_cancelled',0)+1
        action=p.get('action')
        if action:
            self.action_decision_status(action,'interrupted',reason or '行动已被后续安排替换或停止。')
            target=action.get('target')
            if isinstance(target,str) and target in self.objects:
                o=self.objects[target]
                o['users']=[pid for pid in o['users'] if pid!=p['id']]
            if isinstance(target,str) and target in self.people:
                q=self.people[target]
                if q.get('social_lock')==action['id']:q.pop('social_lock',None)
            if reason and p['id']=='player':self.notice(reason)
        p['action']=None;p['moving']=False;p['queue']=[]
        p['intent_version']+=1
        p['next_decision']=self.time+next_delay

    def start_action(self,p,kind,target=None,*,source='player',decision_id=None):
        if target is None:target=self.find_target(p,kind)
        if kind=='care' and isinstance(target,str) and target in self.objects:
            target=self.objects[target]['assigned']
            if target not in self.people:return {'ok':False,'error':'这个床位上没有需要照护的孩子'}
        ok,reason=self.legal_action(p,kind,target)
        if not ok:return {'ok':False,'error':reason}
        if isinstance(target,(list,tuple)):
            destination=[float(v) for v in target]
            if len(destination)!=2 or not all(math.isfinite(v) for v in destination):return {'ok':False,'error':'目的地无效'}
        elif isinstance(target,str) and target in self.objects:destination=object_anchor(self.objects[target])
        elif isinstance(target,str) and target in self.people:
            q=self.people[target]
            around=[[q['x']+dx,q['z']+dz] for dx,dz in [(0,.85),(.85,0),(-.85,0),(0,-.85)]]
            destination=next((v for v in around if self.nav.walkable(*v,p)),None)
            if destination is None:return {'ok':False,'error':'无法靠近对方'}
        else:destination=[p['x'],p['z']]
        path=self.nav.path(p,destination)
        if path is None:return {'ok':False,'error':'没有可通行的路线'}
        self.cancel_action(p)
        if p['id']!='player' and decision_id is None:
            decision_id=self.begin_decision_record(p,[{'id':kind,'target':target,'text':ACTIONS[kind]['name']}],source=source,kind='rule')
            self.revise_decision(decision_id,chosen=kind,chosen_label=ACTIONS[kind]['name'],status='selected',reason='行动资格与可通行路线检查通过。')
        action={'id':self.new_id('a'),'kind':kind,'name':ACTIONS[kind]['name'],'target':target,
                'phase':'walking','path':path,'destination':destination,'elapsed':0.0,
                'duration':ACTIONS[kind]['duration'],'source':source,'created':self.time,'started':False,
                'life_version':p['life_version'],'nav_version':self.nav.version,'repaths':0,'stuck':0.0}
        if decision_id:action['decision_id']=decision_id
        p['action']=action
        self.action_decision_status(action,'walking','行动合法且路线可通行，正在前往目标。')
        if isinstance(target,str) and target in self.objects:self.objects[target]['users'].append(p['id'])
        return {'ok':True,'action':action['id']}

    def advance_action(self,p,dt):
        p['moving']=False
        a=p['action']
        if not a:return
        if a['life_version']!=p['life_version']:
            self.cancel_action(p);return
        kind=a['kind'];target=a['target']
        if a['phase']=='active' and isinstance(target,str) and target in self.people:
            q=self.people[target]
            if not q['alive'] or q['presence'] not in ('resident','visitor') or distance([p['x'],p['z']],[q['x'],q['z']])>2.7:
                self.cancel_action(p,'对方已经离开，互动结束');return
        if a['phase']=='consent':
            if self.time-a.get('consent_at',self.time)>45:self.cancel_action(p,'对方暂时没有回应')
            return
        if a['phase']=='walking':
            if isinstance(target,str) and target in self.people:
                q=self.people[target]
                if not q['alive'] or q['presence'] not in ('resident','visitor'):
                    self.cancel_action(p,'对方已离开');return
                if distance(a['destination'],[q['x'],q['z']])>1.7 and self.time-a.get('repath_at',0)>3:
                    if a['repaths']>=4:self.cancel_action(p,'没能赶上对方');return
                    a['destination']=[q['x'],q['z']+.85]
                    a['path']=self.nav.path(p,a['destination']) or []
                    a['repaths']+=1;a['repath_at']=self.time
            if a['nav_version']!=self.nav.version:
                a['path']=self.nav.path(p,a['destination']) or []
                a['nav_version']=self.nav.version
            budget=next(s[3] for s in STAGES if s[0]==p['stage'])*dt
            while a['path'] and budget>1e-7:
                point=a['path'][0]
                d=distance([p['x'],p['z']],point)
                if d<.015:a['path'].pop(0);continue
                step=min(budget,d)
                if not self.nav.move(p,point[0]-p['x'],point[1]-p['z'],step):
                    a['stuck']+=dt
                    if a['stuck']>8:
                        self.stats['stuck']+=1
                        self.cancel_action(p,'路线暂时受阻，请尝试另一个位置')
                    return
                p['moving']=True;budget-=step
                if distance([p['x'],p['z']],point)<.025:a['path'].pop(0)
            if a['path']:return
            if distance([p['x'],p['z']],a['destination'])>1.1:
                self.cancel_action(p,'目标位置已改变');return
            ok,reason=self.legal_action(p,kind,target)
            if not ok:self.cancel_action(p,reason);return
            if kind in ('chat','help','mentor','invite','partner','family','cohabit'):
                self.begin_social(p,a)
                return
            a['phase']='active'
        if a['phase']!='active':return
        if kind=='work':
            job=JOBS.get(p['career']['job']);hour=self.time%DAY/60
            if not job or not job['hours'][0]<=hour<job['hours'][1]:self.cancel_action(p);return
        if not a['started']:
            if not self.consume_start(p,a):self.cancel_action(p,'所需资源已经不可用');return
            a['started']=True
            self.action_decision_status(a,'executing','已到达目标并取得所需资源，正在执行。')
        duration=max(0.001,a['duration'])
        progress=min(dt,max(0,duration-a['elapsed']))
        spec=ACTIONS[kind]
        if spec.get('need'):
            p['needs'][spec['need']]=min(100,p['needs'][spec['need']]+spec['gain']*progress/duration)
        skill=JOBS[p['career']['job']]['skill'] if kind=='work' and p['career']['job'] else spec.get('skill')
        if skill:self.add_xp(p,skill,spec.get('xp',0)*progress/duration)
        if kind=='work':
            career=p['career'];job=JOBS[career['job']]
            pay=int(round(job['hourly']*100*(1+(career['level']-1)*.35)*(a['elapsed']+progress)/60))-int(round(job['hourly']*100*(1+(career['level']-1)*.35)*a['elapsed']/60))
            hh=self.households.get(p['household'])
            if hh:self.balance(hh,pay,'wages',p['id'])
            else:self.balance(p,pay,'wages',p['id'],field='wallet')
            career['hours']+=progress/60;career['earned']+=pay
        if kind=='study' and p['stage'] in ('child','teen'):
            p['education']['attendance']+=progress/60
            p['education']['grade']=min(100,p['education']['grade']+progress/400)
        if kind=='care' and target in self.people:
            q=self.people[target]
            for n in ('hunger','hygiene','social'):q['needs'][n]=min(100,q['needs'][n]+65*progress/duration)
            q['needs']['energy']=min(100,q['needs']['energy']+35*progress/duration)
            if q['stage']=='toddler':self.add_xp(q,'selfcare',8*progress/duration)
        a['elapsed']+=progress
        if a['elapsed']+.0001>=duration:self.finish_action(p,a)

    def consume_start(self,p,a):
        h=self.households.get(p['household']);kind=a['kind']
        if kind=='eat':
            if h:
                if h['meals']>0:h['meals']-=1
                elif h['food']>0:h['food']-=1
                else:return False
            elif self.town['stock']>0:self.town['stock']-=1
            else:return False
        if kind=='cook':
            if not h or h['food']<=0:return False
            h['food']-=1
        if kind=='buy':
            if not h or self.town['stock']<4 or h['money']-h['reserved_money']<1200:return False
            self.town['stock']-=4
            if h:self.balance(h,-1200,'groceries',a['id']);h['food']+=4
        return True

    def finish_action(self,p,a):
        if p['action'] is not a:return
        self.action_decision_status(a,'completed','本次行动已达到完成条件。')
        kind,target=a['kind'],a['target'];h=self.households.get(p['household'])
        if kind=='cook' and h:h['meals']+=2
        if kind=='promote' and self.promotion_ready(p):
            p['career']['level']+=1
            self.milestone(p,'promotion'+str(p['career']['level']),f"晋升为 {p['career']['level']} 级{JOBS[p['career']['job']]['name']}")
        if kind in ('leave','move_out'):
            self.complete_exit(p,kind)
            return
        if kind in ('chat','help','mentor','invite','partner','family','cohabit') and target in self.people:
            q=self.people[target]
            self.relation(p['id'],target,8 if kind=='help' else 5)
            q['needs']['social']=min(100,q['needs']['social']+20)
            self.add_xp(q,'social',6)
            if kind=='mentor':self.add_xp(q,'knowledge',12)
            if kind=='partner' and self.can_partner(p,q):
                p['partner']=q['id'];q['partner']=p['id']
                self.milestone(p,'partner',f"与{q['name']}成为伴侣")
            if kind=='family':self.start_pregnancy(p,q)
            self.event('social',[p['id'],target],f"{p['name']}与{q['name']}{ACTIONS[kind]['name']}。",
                       f"{p['name']} and {q['name']} shared a positive {kind} interaction.")
        elif kind not in ('wait','walk','visit','rest','sleep','toilet','shower'):
            self.event('activity',[p['id']],f"{p['name']}完成了{a['name']}。",f"I completed {kind}.")
        self.cancel_action(p,next_delay=3)

    def contexts(self,target,actor='player'):
        p=self.selected_actor({'actor':actor})
        if target in self.people:
            kinds=['chat','help','mentor','invite','partner','family','care'] if target!=p['id'] else []
        elif target in self.objects:kinds=self.object_actions(self.objects[target])
        else:kinds=[]
        return [{'kind':k,'name':ACTIONS[k]['name'],'enabled':self.legal_action(p,k,target)[0],
                 'reason':self.legal_action(p,k,target)[1]} for k in kinds]

    def command(self,cmd):
        with self.lock:
            cid=str(cmd.get('id',''))[:100]
            if cid and cid in self.processed_commands:return copy.deepcopy(self.processed_commands[cid])
            op=cmd.get('op');p=self.people['player'];result={'ok':True}
            if op in ('action','cancel','job'):
                try:p=self.selected_actor(cmd)
                except ValueError as exc:return {'ok':False,'error':str(exc)}
            if op=='input':
                values=[float(cmd.get(k,0)) for k in ('x','z')]
                if not all(math.isfinite(v) and abs(v)<=1.01 for v in values):return {'ok':False,'error':'移动输入无效'}
                self.input=values
                if self.mode=='role' and not self.paused and self.focused and any(values):
                    self.cancel_action(p);self.input_ttl=.35
                else:self.input_ttl=0
            elif op=='focus':
                self.focused=bool(cmd.get('value'));self.input_ttl=0
                if not self.focused:self.paused=True;self.invalidate_pending()
            elif op=='pause':
                self.paused=bool(cmd.get('value'));self.input_ttl=0
                if self.paused:self.invalidate_pending()
            elif op=='speed':
                value=int(cmd.get('value',1));self.speed=value if self.mode=='manage' and value in (1,2,3) else 1
            elif op=='mode':
                self.mode='manage' if cmd.get('value')=='manage' else 'role';self.input_ttl=0
                if self.mode=='role':self.speed=1
                if self.mode=='role':self.current_household='house0'
            elif op=='action':result=self.start_action(p,str(cmd.get('kind')),cmd.get('target'))
            elif op=='walk':result=self.start_action(p,'walk',[float(cmd.get('x',0)),float(cmd.get('z',0))])
            elif op=='cancel':self.cancel_action(p)
            elif op=='job':
                job=cmd.get('value')
                if job not in JOBS:return {'ok':False,'error':'没有这个岗位'}
                filled=sum(q['career']['job']==job and q['alive'] and q['presence']=='resident' for q in self.people.values())
                if filled>=JOBS[job]['capacity']:return {'ok':False,'error':'这个岗位已满'}
                self.cancel_action(p);p['career'].update(job=job,level=1,hours=0,retired=False)
                self.event('career',[p['id']],f"{p['name']}成为了{JOBS[job]['name']}。",f"{p['name']} joined {job}.")
            elif op=='furniture':result=self.edit_furniture(cmd)
            else:result={'ok':False,'error':'不支持的操作'}
            if cid and op!='input':
                self.processed_commands[cid]=copy.deepcopy(result)
                if len(self.processed_commands)>512:del self.processed_commands[next(iter(self.processed_commands))]
            return result

    def edit_furniture(self,cmd):
        h=self.households['house0'];b=self.buildings[h['home']]
        if not self.paused:return {'ok':False,'error':'请先暂停再布置房间'}
        operation=cmd.get('action');oid=cmd.get('object');o=self.objects.get(oid)
        if operation!='buy' and (not o or o['building']!=b['id']):return {'ok':False,'error':'只能布置自己的住宅'}
        if o and (o['users'] or o['protected']):return {'ok':False,'error':'物件正在使用或已为孩子保留'}
        if operation=='sell':
            if o['assigned']:return {'ok':False,'error':'已分配的床位不能出售'}
            self.balance(h,int(CATALOG[o['kind']]['price']*50),'furniture-sale',oid)
            del self.objects[oid];self.nav.rebuild();return {'ok':True}
        kind=cmd.get('kind') if operation=='buy' else o['kind']
        if kind not in CATALOG:return {'ok':False,'error':'家具类型无效'}
        if operation=='buy' and h['money']-h['reserved_money']<CATALOG[kind]['price']*100:return {'ok':False,'error':'余额不足'}
        x,z=float(cmd.get('x',0)),float(cmd.get('z',0));rot=int(cmd.get('rotation',0))%360
        if not math.isfinite(x+z) or rot not in (0,90,180,270):return {'ok':False,'error':'位置或朝向无效'}
        spec=CATALOG[kind];w,d=(spec['w'],spec['d']) if rot%180==0 else (spec['d'],spec['w'])
        if abs(x-b['x'])+w/2> b['w']/2-.35 or abs(z-b['z'])+d/2>b['d']/2-.35:return {'ok':False,'error':'家具需完整放在住宅内'}
        if abs(x-b['x'])<w/2+.9 and z+d/2>b['z']+b['d']/2-1.4:return {'ok':False,'error':'请保留门口通道'}
        for other in self.objects.values():
            if other['id']==oid:continue
            ow,od=(other['w'],other['d']) if other['rotation']%180==0 else (other['d'],other['w'])
            if abs(x-other['x'])<(w+ow)/2+.08 and abs(z-other['z'])<(d+od)/2+.08:return {'ok':False,'error':'家具与现有物件重叠'}
        for person in self.active():
            if abs(x-person['x'])<w/2+.3 and abs(z-person['z'])<d/2+.3:return {'ok':False,'error':'这里有人，请先移开角色'}
        backup=copy.deepcopy(o);sequence=self.seq
        if operation=='buy':o=self.add_object(kind,b['id'],x,z,rot)
        else:o.update(x=x,z=z,rotation=rot,version=o['version']+1)
        # Validate against separate navigation while the world lock is held.
        # Rejected previews must not invalidate residents' current routes.
        candidate_nav=Navigation(self);candidate_nav.rebuild()
        actor=copy.deepcopy(self.people['player']);actor.update(x=b['x'],z=b['z']+b['d']/2+1)
        essential=[obj for obj in self.objects.values() if obj['building']==b['id'] and obj['kind'] in ('bed','fridge','toilet','shower')]
        if any(candidate_nav.path(actor,object_anchor(obj)) is None for obj in essential):
            if backup:
                # Existing navigation buckets retain this object's identity.
                o.clear();o.update(backup)
            else:
                del self.objects[o['id']];self.seq=sequence
            return {'ok':False,'error':'这个摆放会阻塞生活设施的通路'}
        self.nav.rebuild()
        if operation=='buy':self.balance(h,-CATALOG[kind]['price']*100,'furniture-buy',o['id'])
        return {'ok':True,'object':o['id']}
