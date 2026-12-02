"""Player consent, bounded invitations, topics and directional social history."""
from .content import DAY, ACTIONS
from .navigation import distance

TOPICS={'daily':('近况','daily life'),'learning':('本领','learning and skills'),'family':('家人','family'),
        'memories':('回忆','shared memories'),'plans':('未来','future plans')}


class Social:
    def meeting_available(self,p,q):
        h=self.households.get(p['household']);place=h['home'] if h and h['home'] else 'cafe'
        start,end=self.time+30,self.time+150
        active=[m for m in self.town.get('meetings',[]) if m['status'] in ('scheduled','meeting') and m['end']>start and m['start']<end]
        if any(p['id'] in (m['host'],m['guest']) or q['id'] in (m['host'],m['guest']) for m in active):return None
        if 2+sum(2 for m in active if m['place']==place)>6:return None
        return place

    def legal_action(self,p,kind,target=None):
        ok,reason=super().legal_action(p,kind,target)
        if ok and kind=='invite' and target in self.people and not self.meeting_available(p,self.people[target]):return False,'双方已有重叠约定，或见面地点已满员'
        return ok,reason

    def retell_memory(self,speaker,listener):
        known=set(listener['memories'])
        candidates=[e for e in self.memory_search(speaker,limit=5) if e['id'] not in known and e.get('knowledge','firsthand')=='firsthand']
        if not candidates:return None
        original=candidates[0]
        ev=self.event('recollection',[speaker['id'],listener['id']],f"{speaker['name']}向{listener['name']}转述了一段经历：{original['text']}",
                      f"{speaker['name']} told me: {original['summary']} This is a report from them, not something I witnessed.")
        ev.update(knowledge='reported',source_event=original['id'],speaker=speaker['id'])
        return ev

    def end_meeting(self,meeting,status):
        meeting['status']=status
        for key in ('host','guest'):
            p=self.people[meeting[key]]
            if p['permissions'].get(meeting['place'])==meeting['end']:p['permissions'].pop(meeting['place'],None)
        words={'cancelled':'约定已取消。','finished':'这次见面结束了。','missed':'约定的时段已过，双方没有完成见面。'}
        self.event('meeting',[meeting['host'],meeting['guest']],words[status],{'cancelled':'The meeting was cancelled.','finished':'The attended meeting ended.','missed':'The meeting time passed without both people attending.'}[status])

    def command(self,cmd):
        if cmd.get('op') in ('social_reply','breakup','talk_topic','meeting_cancel'):
            with self.lock:
                cid=str(cmd.get('id',''))
                if cid and cid in self.processed_commands:return self.processed_commands[cid]
                op=cmd['op'];result={'ok':True}
                if op=='meeting_cancel':
                    actor=self.selected_actor(cmd)
                    meeting=next((m for m in self.town.get('meetings',[]) if m['id']==cmd.get('meeting') and m['status'] in ('scheduled','meeting')),None)
                    if not meeting or actor['id'] not in (meeting['host'],meeting['guest']):return {'ok':False,'error':'只能取消自己仍在进行的约定'}
                    self.end_meeting(meeting,'cancelled')
                elif op=='social_reply':
                    invitation=next((a for a in self.town.get('player_invitations',[]) if a['id']==cmd.get('invitation') and a['status']=='pending'),None)
                    if not invitation or invitation['expires']<self.time:return {'ok':False,'error':'这次邀请已经结束'}
                    inviter=self.people.get(invitation['from']);player=self.people['player']
                    if not inviter or not inviter['alive'] or not inviter['action'] or inviter['action']['id']!=invitation['action']:return {'ok':False,'error':'对方的安排已经改变'}
                    if cmd.get('accept'):
                        if distance([player['x'],player['z']],[inviter['x'],inviter['z']])>2.5:return {'ok':False,'error':'请先靠近对方再接受'}
                        self.cancel_action(player);player['social_lock']=inviter['action']['id']
                        inviter['action']['phase']='active';inviter['action']['consent_source']='player'
                        invitation['status']='accepted'
                    else:
                        self.cancel_action(inviter,next_delay=45);invitation['status']='declined'
                        self.event('social_decline',['player',inviter['id']],f"你婉拒了{inviter['name']}，对方尊重了你的安排。",'The traveler politely declined; I respected their boundary.')
                elif op=='breakup':
                    p=self.selected_actor(cmd);q=self.people.get(p['partner'])
                    if not q:return {'ok':False,'error':'当前没有伴侣关系'}
                    for a,b in [(p,q),(q,p)]:a.setdefault('past_partners',[]).append({'person':b['id'],'ended':self.time,'reason':'separation'})
                    p['partner']=None;q['partner']=None;p['life_version']+=1;q['life_version']+=1
                    self.relation(p['id'],q['id'],-15)
                    self.event('relationship',[p['id'],q['id']],f"{p['name']}与{q['name']}结束了伴侣关系。孩子的亲缘和监护继续保留。",'The partnership ended; parentage and care obligations remain unchanged.',public=True)
                else:
                    topic=cmd.get('topic','daily')
                    if topic not in TOPICS:return {'ok':False,'error':'话题无效'}
                    p=self.selected_actor(cmd);result=self.start_action(p,'chat',cmd.get('target'))
                    if result['ok']:p['action']['topic']=topic
                if cid:self.processed_commands[cid]=result.copy()
                return result
        return super().command(cmd)

    def begin_social(self,p,a):
        q=self.people.get(a['target'])
        if q and q['id']=='player':
            if distance([p['x'],p['z']],[q['x'],q['z']])>2.5 or q['action'] or q.get('social_lock'):
                self.cancel_action(p,next_delay=30);return
            a['phase']='consent';a['consent_at']=self.time
            entries=self.town.setdefault('player_invitations',[])
            entries[:]=[e for e in entries if e['expires']>self.time][-5:]
            entries.append({'id':self.new_id('invite'),'from':p['id'],'action':a['id'],'kind':a['kind'],
                            'name':p['name'],'text':ACTIONS[a['kind']]['name'],'created':self.time,'expires':self.time+40,'status':'pending'})
            self.notice(f"{p['name']}想与你{ACTIONS[a['kind']]['name']}。你可以在居民面板回应。")
            return
        return super().begin_social(p,a)

    def finish_action(self,p,a):
        if p.get('action') is not a:return
        kind,target=a['kind'],a['target'];q=self.people.get(target) if isinstance(target,str) else None
        if q and kind in ('chat','help','mentor','invite','partner','cohabit','family'):
            for actor,other in [(p,q),(q,p)]:
                connection=actor.setdefault('connections',{}).setdefault(other['id'],{'familiarity':0,'friendship':0,'trust':0})
                connection['familiarity']=min(100,connection['familiarity']+4)
                connection['friendship']=min(100,connection['friendship']+3+actor['traits']['outgoing']/40)
                connection['trust']=min(100,connection['trust']+(6 if kind in ('help','care') else 2))
                connection['last_interaction']=self.time
            if kind=='chat' and a.get('topic'):
                label=TOPICS[a['topic']][0]
                self.event('conversation',[p['id'],q['id']],f"{p['name']}与{q['name']}聊起了{label}。",f"We talked about {TOPICS[a['topic']][1]}.")
                if a['topic']=='memories':self.retell_memory(p,q)
            if kind=='invite':
                place=self.meeting_available(p,q)
                if place:
                    meeting={'id':self.new_id('meeting'),'host':p['id'],'guest':q['id'],'place':place,
                             'start':self.time+30,'end':self.time+150,'status':'scheduled','attended':False,'dispatched':[]}
                    self.town.setdefault('meetings',[]).append(meeting)
                    self.event('invitation',[p['id'],q['id']],f"两人约好半小时后，在{self.buildings[place]['name']}见面。",'We agreed on a specific meeting time and place.')
                else:self.event('invitation',[p['id'],q['id']],'双方的时间或地点发生了变化，这次约定未能安排。','No meeting was booked because the slot became unavailable.')
        super().finish_action(p,a)

    def town_decision(self):
        for invitation in self.town.get('player_invitations',[]):
            if invitation['status']=='pending' and self.time>invitation['expires']:invitation['status']='expired'
        for meeting in self.town.get('meetings',[]):
            if meeting['status'] in ('finished','cancelled','missed'):continue
            people=[self.people[meeting[k]] for k in ('host','guest')]
            if any(not p['alive'] or p['presence'] not in ('resident','visitor') for p in people):self.end_meeting(meeting,'cancelled');continue
            if self.time>meeting['end']:
                self.end_meeting(meeting,'finished' if meeting.get('attended') else 'missed');continue
            if self.time>=meeting['start']:
                b=self.buildings[meeting['place']]
                point=[b['x'],b['z']+b['d']/2+1]
                for p in people:
                    p['permissions'][b['id']]=meeting['end']
                    sent=meeting.setdefault('dispatched',[])
                    if p['id']!='player' and not p['action'] and p['id'] not in sent:
                        if self.start_action(p,'visit',point,source='agreed-meeting')['ok']:sent.append(p['id'])
                if not meeting.get('attended') and all(distance([p['x'],p['z']],point)<3 for p in people):
                    meeting['attended']=True;meeting['attended_at']=self.time
                    self.event('meeting',[p['id'] for p in people],'两位邻居如约见了面。','Both people arrived for the agreed meeting.')
                meeting['status']='meeting'
        self.town['meetings']=[m for m in self.town.get('meetings',[]) if self.time-m['end']<DAY]
        return super().town_decision()
