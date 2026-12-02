"""Authored training families, separate from development and future held-out stories.

Supervision expresses game design preferences, not an external language model.
No labels or scores are put into inference text. The unchanged NanoJev backbone
encodes each state/candidate and its original decision-head architecture learns.
"""
import random
from backend.decisions import DESCRIPTIONS


def training_cases():
    rng=random.Random(9187);cases=[]
    def add(state,options,answers,family):
        candidates=[{'id':k,'text':v} for k,v in options]
        rng.shuffle(candidates)
        cases.append({'id':f'train-{len(cases):04d}','split':'training','family':family,'state':state,
                      'question':'Choose a reasonable next action for this particular person.',
                      'candidates':candidates,'acceptable':answers})
    needs={'hunger':('eat','hungry'),'energy':('sleep','exhausted'),'hygiene':('shower','dirty'),
           'bladder':('toilet','in urgent need of a toilet'),'social':('chat','lonely'),'fun':('relax','bored')}
    names=['a gardener','a student','a tailor','a nurse','a retired sailor','a librarian']
    for need,(best,feeling) in needs.items():
        for i in range(18):
            values={n:rng.randint(65,96) for n in needs};values[need]=rng.randint(9,25)
            others=rng.sample([k for k in ['eat','sleep','shower','toilet','chat','relax','read','exercise','rest','work'] if k!=best],3)
            story=f"You are {names[i%len(names)]}. All actions are feasible and your time is free. You feel {feeling}. "
            story+='Needs use 0-100, lower means less satisfied: '+', '.join(f'{k}={v}' for k,v in values.items())+'.'
            add(story,[(k,DESCRIPTIONS[k]) for k in [best,*others]],[best],'needs-'+need)
    plans=[
      ('Your pantry has ingredients but there is no cooked food. You have not eaten and have time for a meal.', ['cook','read','exercise','work'],'cook'),
      ('Tomorrow the market is shut. Food at home is nearly gone. You have money and can go shopping now.', ['buy','read','chat','sleep'],'buy'),
      ('All needs are satisfied. Your regular paid shift is starting and you want to keep your job.', ['work','sleep','visit','wait'],'work'),
      ('Your school lesson begins now. You are rested and want to learn.', ['study','sleep','visit','wait'],'study'),
      ('A dependent child is hungry and upset. You are the rested guardian with no other commitment.', ['care','work','exercise','visit'],'care'),
      ('You meet the promotion requirements and would welcome the responsibility and pay increase.', ['promote','wait','visit','sleep'],'promote'),
      ('You have retired. You enjoy passing on your knowledge and a friend requests a lesson.', ['mentor','wait','exercise','sleep'],'mentor'),
      ('You are a visitor hoping to live here. You have savings and a confirmed vacant home.', ['settle','leave','wait','visit'],'settle'),
      ('You are a visitor with a return reservation tonight. Your household is waiting outside town.', ['leave','settle','wait','sleep'],'leave'),
      ('Your household jointly wants to move away. All children have care and the destination home is confirmed.', ['move_out','wait','read','exercise'],'move_out'),
    ]
    for story,kinds,answer in plans:
        for i in range(9):add(f"Day {i+3}. {names[i%len(names)]}: "+story,[(k,DESCRIPTIONS[k]) for k in kinds],[answer],'plan-'+answer)
    trait_pairs=[
      ('You have a free weekend and all needs are satisfied.', 'outgoing',
       'You prefer quiet solitude and dislike crowds.','You love social gatherings and meeting people.',
       [('alone','Read quietly in your own room.'),('group','Join the neighborhood gathering.'),('walk','Walk alone along a quiet lane.')],['alone','walk'],['group']),
      ('A new neighbor requests help unpacking boxes. You have enough time.', 'kind',
       'You guard your personal time and seldom help strangers.','You are compassionate and enjoy practical help.',
       [('assist','Help the neighbor carry the boxes.'),('decline','Politely say you are keeping the afternoon for yourself.'),('advice','Offer a brief suggestion and continue your day.')],['decline','advice'],['assist']),
      ('You have a free afternoon, feel well and can choose practice or leisure.', 'diligent',
       'You prioritize relaxation and are not interested in career progress.','You are ambitious, disciplined and want to master your job.',
       [('practice','Practice the skill required by your profession.'),('relax','Spend the afternoon relaxing.'),('walk','Take an unhurried recreational stroll.')],['relax','walk'],['practice']),
      ('A shop has an attractive but unnecessary ornament. Essential needs are covered.', 'frugal',
       'You enjoy buying decorations and have a generous spending budget.','You strongly prefer saving money and avoiding optional purchases.',
       [('buy','Purchase the appealing ornament.'),('save','Keep the money in savings.'),('later','Wait before deciding on the purchase.')],['buy'],['save','later']),
      ('A public event needs a volunteer presenter. The job is safe and optional.', 'brave',
       'You are shy, cautious and uncomfortable with public attention.','You are adventurous and confident about speaking in public.',
       [('present','Volunteer to present at the event.'),('listen','Attend quietly as a listener.'),('home','Enjoy a familiar pastime at home.')],['listen','home'],['present']),
    ]
    for story,trait,low,high,options,a,b in trait_pairs:
        for i in range(10):
            for desc,accepted,score in [(low,a,rng.randint(5,20)),(high,b,rng.randint(80,95))]:
                add(f"{names[i%len(names)]}. {story} Personality: {desc} {trait}={score}/100.",options,accepted,'trait-'+trait)
    memory_pairs=[
      ('A friend asks to borrow your bicycle.', 'They carefully returned a tool you lent them and repaired a scratch.', 'They damaged a borrowed tool and denied responsibility.',
       [('trust','Lend the bicycle with clear return arrangements.'),('keep','Politely keep the bicycle with you.'),('delay','Think about the request for longer.')],['trust'],['keep']),
      ('You receive an invitation to a neighborhood music rehearsal.', 'The group previously welcomed you warmly and you enjoyed the activity.', 'At the last meeting the group deliberately excluded you and ignored your concerns.',
       [('join','Join the group rehearsal.'),('skip','Choose another activity away from that group.'),('later','Consider joining at a later time.')],['join'],['skip']),
      ('A neighbor requests a small favor during your free time.', 'They spent an afternoon repairing your door when you needed help.', 'They repeatedly ignored your requests and blamed you for their own mistakes.',
       [('help','Provide the small practical favor.'),('decline','Decline and preserve your time.'),('delay','Offer to discuss the request later.')],['help'],['decline','delay']),
      ('A person asks to store your valuable family photograph for a week.', 'They have safely looked after important items for you before.', 'They once lost an irreplaceable item you trusted them with and lied about it.',
       [('entrust','Entrust the photograph to them.'),('retain','Keep the photograph safely at home.'),('show','Show them a copy without handing over the original.')],['entrust'],['retain','show']),
    ]
    for story,good,bad,options,a,b in memory_pairs:
        for i in range(8):
            for memory,accepted in [(good,a),(bad,b)]:add(f"{names[i%len(names)]}. {story} Personal memory: {memory}",options,accepted,'memory')
    social=[
      ('A trusted friend proposes a short conversation. You are free, rested and want company.', 'accept'),
      ('A neighbor requests a long conversation while you urgently need sleep.', 'decline'),
      ('Your partner proposes a child. You want a child, have savings, a crib and shared care arranged.', 'accept'),
      ('Your partner proposes a child. You feel unprepared, overloaded and do not want one now.', 'decline'),
      ('Someone invites you to an optional outing that conflicts with a promise to your child.', 'decline'),
      ('A trusted neighbor offers help with a task you cannot manage alone.', 'accept'),
      ('A neighbor invites you home after you expressed interest in visiting. You have time.', 'accept'),
      ('A resident pressures you to repeat a social activity after you requested quiet time.', 'decline'),
    ]
    for story,answer in social:
        for i in range(8):add(f"{names[i%len(names)]}. {story}", [('accept','Accept the invitation and spend time on it.'),('decline','Politely decline and continue your own day.')],[answer],'consent')
    # Opaque labels and varied verbs prevent memorizing a fixed action ID.
    paraphrases={
      'eat':['Have a meal now.','Eat a bowl of prepared food.','Get a quick nourishing bite to eat.','Sit down for breakfast.'],
      'sleep':['Go to bed for a full rest.','Sleep until rested.','Turn in and get some sleep.','Rest overnight in bed.'],
      'shower':['Wash yourself in the shower.','Take a shower to get clean.','Clean up before doing anything else.'],
      'toilet':['Use the bathroom.','Go to the toilet now.','Take a short toilet break.'],
      'chat':['Spend time talking with a friendly neighbor.','Join a friend for a conversation.','Catch up with neighbors.'],
      'relax':['Spend time on an enjoyable hobby.','Have fun with a favorite leisure activity.','Play a relaxing game.'],
      'read':['Read quietly for an hour.','Settle down with a book.'],
      'exercise':['Go for a vigorous workout.','Practice running in the park.'],
      'rest':['Sit down for a short break.','Rest on a bench for a while.'],
      'work':['Go to work for a scheduled shift.','Spend several hours working.']}
    for c in cases:
        old_answers=set(c['acceptable']);c['acceptable']=[]
        for i,option in enumerate(c['candidates']):
            old=option['id']
            if c['family'].startswith('needs-') and old in paraphrases:option['text']=rng.choice(paraphrases[old])
            option['id']=chr(65+i)
            if old in old_answers:c['acceptable'].append(option['id'])
    rng.shuffle(cases)
    return cases
