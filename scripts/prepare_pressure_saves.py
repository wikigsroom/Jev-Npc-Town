"""Prepare declared 9/21-person performance fixtures; not natural-life evidence."""
from pathlib import Path
import sys,os,argparse,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
from backend.world import World
from backend.storage import Storage
from backend.content import DAY

ap=argparse.ArgumentParser();ap.add_argument('--data',default='docs/evaluations/realtime/JEV-NPC-data')
ap.add_argument('--manifest',default='docs/evaluations/performance-fixtures.json');args=ap.parse_args()
for value in (args.data,args.manifest):
 if not (ROOT/value).resolve().is_relative_to(ROOT):raise ValueError('Fixture outputs must remain in this project')
if (ROOT/args.data/'town.sqlite3').exists() or (ROOT/args.manifest).exists():
 raise ValueError('Use fresh fixture outputs; existing saves and evidence must be preserved')
storage=Storage(args.data);rows=[]
for seed in [2301,7142,9027]:
 for count in [9,21]:
  w=World(seed=seed,player_name='驻镇观察员');w.people['player']['needs']={k:100. for k in w.people['player']['needs']}
  if count==21:
   for home in ['home5','home6']:
    h=w.new_household('fixture-'+home,home,2400,30)
    for i,sex in enumerate(['m','f']):
     p=w.create_person('fixture-'+home+'-'+sex,'新街坊'+str(i+1),sex,26+i,h['id'],None,2+i)
     w.assign_job(p)
   for i,age in enumerate([0,3,8,13],1):
    h=w.households['house'+str(i)];parents=[pid for pid in h['members'] if w.people[pid]['stage'] in ('adult','elder')]
    child=w.create_person('fixture-child-'+str(i),'小街坊'+str(i),'f' if i%2 else 'm',age,h['id'],None,i,parents=parents)
    child['guardians']=parents
    for pid in parents:w.people[pid]['children'].append(child['id'])
    if age:
     crib=next(o for o in w.objects.values() if o['building']==h['home'] and o['kind']=='crib')
     crib.update(kind='bed',name='成长床',w=1.3,d=2.1,version=crib['version']+1,nursery_origin=False)
   w.assign_beds();w.nav.rebuild()
   for _ in range(4):w.spawn_visitor()
   for p in w.active():
    if p['presence']=='visitor':p['exit_at']=w.time+2*DAY
    if p['stage']=='elder':p['death_age']=max(p['age']+2,60)
   w.town['visitor_next']=w.time+2*DAY
  assert len(w.active())==count;w.assert_invariants()
  slot=f'performance-{count}-{seed}';saved=storage.save(slot,f'{count} 人验证小镇 · {seed}',w.export())
  rows.append({'slot':slot,'count':count,'seed':seed,'world_id':w.id,'time':w.time,'state_sha256':saved['digest'],
               'decision_counts':{key:w.stats[key] for key in ['eligible','model','fallback','stale','errors','steps']},
               'source':'Explicitly prepared lawful performance fixture','alterations':'21-person visitors stay two days to sustain the pressure population; lifecycle verification is separate' if count==21 else 'Initial town with full player needs'})
storage.close()
manifest=(ROOT/args.manifest).resolve();manifest.parent.mkdir(parents=True,exist_ok=True)
manifest.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(rows,ensure_ascii=False))
