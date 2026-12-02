"""Declared genealogy UI fixture, not evidence of natural JEV life choices."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.world import World
from backend.storage import Storage

ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);ap.add_argument('--packaged',action='store_true');args=ap.parse_args()
out=(ROOT/args.out).resolve();data=out/('JEV-NPC-data' if args.packaged else 'data')
if not out.is_relative_to(ROOT) or out==ROOT:raise ValueError('Output must remain inside the project')
if (data/'town.sqlite3').exists() or (out/'fixture.json').exists():raise ValueError('Use a fresh fixture output')
w=World(player_name='家谱观察员')
grandfather=w.create_person('grandfather','陈伯','m',57,'house3',None,7)
grandfather['death_age']=57.01
grandmother=w.people['n6'];grandmother['partner']='grandfather';grandfather['partner']='n6'
for pid in ('n3','n5'):
    w.people[pid]['parents']=['n6','grandfather']
    if pid not in grandmother['children']:grandmother['children'].append(pid)
    grandfather['children'].append(pid)
w.die(grandmother)
w.people['n4']['guardians']=['n5']
outside=w.new_household('family-abroad',None,1000,20)
carer=w.create_person('far-guardian','远方监护人','f',30,outside['id'],None,3,presence='outside')
w.create_person('far-neighbor','远方邻居','m',26,outside['id'],None,6,presence='outside')
for i,age in enumerate((3,6,9,12)):
    child=w.create_person('far-child-'+str(i),'远方孩子'+str(i+1),'f' if i%2 else 'm',age,outside['id'],None,2+i,presence='outside',parents=['n3'])
    w.people['n3']['children'].append(child['id']);child['guardians']=[carer['id']];w.ensure_guardians(child)
w.people['n3']['milestones']=[{'key':'fixture-'+str(i),'time':540,'text':'档案分页验证片段 '+str(i+1)} for i in range(31)]
w.assign_beds();w.assert_invariants()
store=Storage(data)
try:
    primary=store.save('genealogy','家谱与档案验证小镇',w.export())
    other=World(player_name='另一座小镇');other.people['n3']['name']='另一位陈舟'
    secondary=store.save('alternate','切换世界验证',other.export())
finally:store.close()
manifest={'scope':'Prepared genealogy UI fixture; explicit relationship setup, forced elder death and sample milestones. No natural-generation or model-quality claim.',
          'world':w.id,'slots':[{'slot':'genealogy','sha256':primary['digest']},{'slot':'alternate','sha256':secondary['digest']}],
          'people':len(w.people),'active':len(w.active()),'changes':['Three generations; deceased grandmother; surviving partner with a declared imminent age deadline','Four outside children with a distinct guardian, and an unrelated cohabitant','31 declared pagination samples on n3']}
out.mkdir(parents=True,exist_ok=True);(out/'fixture.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(manifest,ensure_ascii=False))
