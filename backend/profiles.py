"""Read-only, bounded views of living and archived people; no model calls."""
from __future__ import annotations
from .content import SKILLS


def _number(value, default=0):
    if value is None:return default
    number=int(value)
    if str(number)!=str(value) or number<0 or number>2**31-1:raise ValueError('Invalid page')
    return number


def person_profile(world, actor, *, before=None, children=0, partners=0, wards=0):
    """IDs are explicit relationships, never inferred from a shared home.

    Milestone offsets are append-stable. At most 12 events and three people per
    paged relationship are returned; old pages replace, rather than accumulate.
    Callers hold the world lock, just as for the regular state snapshot.
    """
    p=world.people[actor]
    before=None if before is None else _number(before)
    children,partners,wards=(_number(v) for v in (children,partners,wards))
    def card(pid):
        person=world.people.get(pid)
        if person is None:return {'id':pid,'name':'未记录的人物','missing':True}
        return {k:person[k] for k in ('id','name','sex','stage','alive','presence','appearance')}
    def group(rows,page):
        total=len(rows);page=min(page,max(0,(total-1)//3))
        return {'items':rows[page*3:page*3+3],'total':total,'page':page,'pages':max(1,(total+2)//3)}
    def related(ids,page):
        # Slice IDs before projecting cards, so a large family stays inexpensive.
        result=group(ids,page);result['items']=[card(pid) for pid in result['items']]
        return result

    relationships=[];seen=set()
    partner=world.people.get(p.get('partner'))
    if partner:
        current=p['alive'] and partner['alive'] and partner.get('partner')==actor
        relationships.append({'id':partner['id'],'kind':'current' if current else 'death' if not p['alive'] or not partner['alive'] else 'recorded',
                              'ended':None if current else p.get('death_time',partner.get('death_time'))})
        seen.add(partner['id'])
    for previous in reversed(p.get('past_partners',[])):
        if previous['person'] in seen:continue
        seen.add(previous['person']);relationships.append({'id':previous['person'],
            'kind':'death' if previous.get('reason')=='death' else 'separated','ended':previous.get('ended')})
    relationship_page=group(relationships,partners)
    relationship_page['items']=[{**r,'person':card(r['id'])} for r in relationship_page['items']]
    # Only current, living minors have a current guardian. Historical guardian
    # identifiers retained on a deceased child are not active responsibilities.
    dependent=p['alive'] and p['stage'] in ('infant','toddler','child','teen')
    guardian_ids=[gid for gid in p['guardians'] if world.legal_guardian(p,world.people.get(gid))] if dependent else []
    ward_ids=[q['id'] for q in world.people.values() if q['alive'] and q['stage'] in ('infant','toddler','child','teen')
              and actor in q['guardians'] and world.legal_guardian(q,p)] if p['alive'] else []
    milestones=p['milestones'];end=len(milestones) if before is None else min(before,len(milestones));start=max(0,end-12)
    newer=min(len(milestones),end+12)
    return {
        'world':world.id,'branch':world.journal['branch'],
        'person':{**card(actor),'age':p['age'],'birth_time':p['birth_time'],'death_time':p.get('death_time'),
                  'skills':{k:p['skills'][k] for k in SKILLS},
                  'education':{k:p['education'][k] for k in ('attendance','completed','grade')},
                  'career':{k:p['career'][k] for k in ('job','level','hours','retired')},
                  'goals':[{'text':g['text'],'completed':g['completed']} for g in p['goals'] if g.get('text')][-6:]},
        'parents':[card(pid) for pid in p['parents'][:2]],'children':related(p['children'],children),
        'partners':relationship_page,'guardians':[card(pid) for pid in guardian_ids[:2]],'wards':related(ward_ids,wards),
        'care':'outside' if dependent and p.get('outside_care') else 'community' if dependent and p.get('community_care') else None,
        'history':{'items':[dict(m) for m in reversed(milestones[start:end])],'total':len(milestones),
                   'before':before,'next_before':start if start else None,'has_newer':end<len(milestones),
                   'previous_before':newer if newer<len(milestones) else None},
    }
