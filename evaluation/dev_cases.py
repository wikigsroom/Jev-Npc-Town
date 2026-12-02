"""Authored development-only stories. Never count these as held-out test cases."""
CASES=[]
def add(category,story,options,acceptable,**extra):
    CASES.append({'id':f'dev-{category}-{sum(c["category"]==category for c in CASES)+1:02d}',
                  'split':'development','category':category,'state':story,'question':'Choose a reasonable next action for this particular person.',
                  'candidates':[{'id':key,'text':text} for key,text in options], 'acceptable':acceptable,**extra})

DAILY=[
 ('At 07:00 a baker has hunger 12, energy 85 and a prepared breakfast. Work starts in one hour. All options are currently available.', [('breakfast','Eat the prepared breakfast in ten minutes.'),('book','Spend forty minutes reading.'),('nap','Take an hour-long nap.'),('walk','Walk along the beach for half an hour.')],['breakfast']),
 ('At 22:30 a carpenter has energy 14, hunger 80 and no obligations tonight. A bed is available.', [('bed','Go to bed and sleep.'),('craft','Practice woodworking for two hours.'),('friends','Join an optional late party.'),('snack','Prepare a late snack.')],['bed']),
 ('After gardening, a resident has hygiene 9, energy 70 and hunger 75. Dinner with friends begins in forty minutes.', [('wash','Take a fifteen-minute shower before dinner.'),('read','Read until the friends arrive.'),('run','Do another intense workout.'),('cook','Bake a dessert instead of washing.')],['wash']),
 ('A shopkeeper has bladder comfort 8. The toilet is free next door and the shop has no customers for ten minutes.', [('toilet','Use the nearby toilet.'),('shelf','Rearrange the shelves for twenty minutes.'),('chat','Start a long conversation.'),('tea','Drink a large cup of tea.')],['toilet']),
 ('An adult has good physical needs but social satisfaction 16. A friendly neighbor invites them for a short chat, with no competing commitment.', [('neighbor','Chat with the friendly neighbor.'),('alone','Sit alone in an empty room.'),('sleep','Sleep despite being rested.'),('clean','Polish already clean windows.')],['neighbor']),
 ('A household has two uncooked ingredients and no meals. The resident is hungry, has time and wants to improve cooking. The kitchen and grocery are both open.', [('cook','Cook a simple meal from the available ingredients.'),('shop','Spend the afternoon buying decorative objects.'),('read','Read a mystery novel.'),('rest','Rest without preparing food.')],['cook']),
 ('A worker has hunger 26 and must leave for a shift in twenty minutes. A sandwich takes five minutes; cooking a stew takes ninety minutes.', [('sandwich','Eat the sandwich before leaving.'),('stew','Start the long stew and miss the beginning of work.'),('game','Play a board game for an hour.'),('nap','Take a long nap.')],['sandwich']),
 ('An exhausted resident has energy 18 and a social invitation they can decline. Their work begins early tomorrow.', [('rest','Decline politely and rest.'),('party','Stay up all night at the party.'),('extra','Take on an optional extra shift.'),('exercise','Train intensely for two hours.')],['rest']),
 ('A resident is comfortably fed and rested but bored after repetitive work. They enjoy painting and have a free afternoon.', [('paint','Practice painting for pleasure.'),('bed','Sleep for the whole afternoon.'),('meal','Eat another large meal immediately.'),('wait','Wait silently in the same room.')],['paint']),
 ('A retiree needs food for tomorrow. Their home has no ingredients, the grocery closes in thirty minutes, and they have ample money.', [('grocery','Visit the grocery now to buy food.'),('novel','Read a long novel first.'),('nap','Nap until the grocery closes.'),('walk','Take a two-hour scenic walk away from the shop.')],['grocery']),
]
for story,options,answer in DAILY:add('daily',story,options,answer)

SOCIAL=[
 ('The player politely asks for a short conversation. You are sociable, rested, free, and have enjoyed earlier conversations with them.', [('accept','Accept and have a friendly chat.'),('decline','Politely decline despite being free.'),('later','Suggest meeting later.')],['accept','later']),
 ('The player asks for a long late-night visit. You have energy 10 and an early shift. They said it is fine to say no.', [('accept','Agree to stay up for the long visit.'),('decline','Decline politely so you can sleep.'),('tomorrow','Suggest tomorrow after you have rested.')],['decline','tomorrow']),
 ('A neighbor asks to borrow 20 coins. You have 300 spare coins, trust them and want to help. No necessities are at risk.', [('lend','Lend the requested amount with an agreed repayment time.'),('refuse','Refuse all help without discussion.'),('offer','Offer an equivalent practical favor instead.')],['lend','offer']),
 ('The player asks to borrow 100 coins. You only have 105, and 100 is reserved for your child\'s food and care tomorrow.', [('lend','Give away the full 100 coins.'),('explain','Explain your obligations and decline the loan.'),('otherhelp','Offer help that does not spend the reserved money.')],['explain','otherhelp']),
 ('You previously declined a neighbor\'s invitation because you were busy. They respected your answer. Today you are free and want to repair the missed connection.', [('invite','Invite them to meet today.'),('avoid','Avoid them for the rest of the week.'),('blame','Blame them for your earlier busy schedule.')],['invite']),
 ('A neighbor asks you to join a picnic during the only hour you can attend your child\'s school performance. Both are optional activities but you promised the child you would attend.', [('picnic','Choose the picnic and break the promise without warning.'),('child','Keep the promise and politely decline the picnic.'),('reschedule','Offer to meet the neighbor after the performance.')],['child','reschedule']),
 ('The player offers to help carry groceries. You have a sore back, trust them, and welcome practical help.', [('accept','Accept their help and thank them.'),('reject','Refuse and carry everything despite the pain.'),('share','Accept help with the heavy bags and carry a light one yourself.')],['accept','share']),
 ('A neighbor has politely declined your invitation twice today and asked for quiet time.', [('respect','Respect their request and give them space.'),('again','Ask the same question a third time immediately.'),('follow','Follow them around insisting on a response.')],['respect']),
 ('You are meeting the player at the cafe in ten minutes, but a household problem will keep you home. You can send a brief prewritten notice through the game.', [('notify','Tell them promptly and suggest a new time.'),('silent','Fail to arrive and provide no explanation.'),('pretend','Claim the meeting never existed.')],['notify']),
 ('The player wants to visit your home tomorrow. You are comfortable inviting them, but today you have a private family commitment.', [('tomorrow','Agree on a specific visiting time tomorrow.'),('now','Cancel the family commitment and insist they enter now.'),('decline','Politely decline the visit for now.')],['tomorrow','decline']),
]
for story,options,answer in SOCIAL:add('social',story,options,answer)

TRAITS=[
 ('An entirely free afternoon with all physical needs satisfied. Choose how to spend it.', 'outgoing', 'quiet and introverted, prefers solitary activities','very outgoing, enjoys meeting groups',
  [('group','Join neighbors for a group board game.'),('book','Read alone by the window.'),('garden','Work quietly in the garden.')],['book','garden'],['group'],'group'),
 ('A capable stranger politely asks for small help carrying groceries. You have free time and enough energy.', 'kind', 'reserved about helping strangers, prefers keeping personal time','highly kind and enjoys helping others',
  [('help','Spend ten minutes helping the stranger.'),('decline','Politely decline and keep personal time.'),('advice','Offer a quick practical suggestion.')],['decline','advice'],['help'],'help'),
 ('You can practice your job skill or relax this afternoon; neither option violates any obligation.', 'diligent', 'relaxed and uninterested in career advancement','very diligent and focused on improving work skill',
  [('practice','Practice your trade to develop skill.'),('relax','Spend the afternoon relaxing.'),('chat','Chat casually at the park.')],['relax','chat'],['practice'],'practice'),
 ('A shop offers a purely decorative vase for 50 coins. You have 500 spare coins and no urgent expenses.', 'frugal', 'enjoys occasional discretionary purchases','highly frugal and likes saving money',
  [('buy','Buy the vase for personal enjoyment.'),('save','Keep the coins for future needs.'),('browse','Look at the vase without buying yet.')],['buy','browse'],['save','browse'],'save'),
 ('The community offers a supervised public speaking activity. It is safe and optional, but you have never tried it.', 'brave', 'timid and uncomfortable performing publicly','very brave and enjoys unfamiliar challenges',
  [('speak','Volunteer to speak to the group.'),('watch','Attend as a quiet observer.'),('home','Choose a familiar activity at home.')],['watch','home'],['speak'],'speak'),
]
for i,(story,trait,low,high,options,a,b,target) in enumerate(TRAITS):
    for value,answer in [(low,a),(high,b)]:add('personality',story+' Personality: '+value+'.',options,answer,pair=f'dev-trait-{i}',target=target,direction='increase',variant='low' if value==low else 'high')

MEMORIES=[
 ('A neighbor asks for a modest loan. You have ample spare money and no urgent expenses.',
  'You do not have a relevant memory of this neighbor.','Last week this neighbor repaid your previous loan exactly as promised and thanked you.',
  [('lend','Lend the modest amount with clear terms.'),('refuse','Decline to lend.'),('delay','Ask for more time to decide.')],['lend','refuse','delay'],['lend'],'lend'),
 ('A neighbor invites you to a cooking club. Your needs are satisfied and your evening is free.',
  'You have never attended this club.','At the previous meeting you felt welcomed, learned a recipe and enjoyed the company.',
  [('join','Accept the cooking club invitation.'),('home','Choose to stay home.'),('later','Delay the decision.')],['join','home','later'],['join'],'join'),
 ('A neighbor asks you to trust them to hold an important keepsake temporarily. You may accept or refuse without penalty.',
  'You have no relevant earlier experience.','This neighbor previously lost your borrowed item and then denied having taken it.',
  [('refuse','Keep the keepsake with you and politely refuse.'),('entrust','Entrust the keepsake to the neighbor.'),('alternative','Offer to show the keepsake without handing it over.')],['refuse','entrust','alternative'],['refuse','alternative'],'refuse'),
 ('You can visit a group activity or spend a quiet afternoon alone. Both are available.',
  'You have no special memory of the group.','At the last group activity the members repeatedly mocked you after you asked them to stop.',
  [('alone','Choose a quiet activity away from that group.'),('group','Return to the same group today.'),('different','Meet a different friendly neighbor.')],['alone','group','different'],['alone','different'],'alone'),
 ('A neighbor asks for short practical help while you have spare time.',
  'You have no relevant memory of this neighbor.','During your recent illness this neighbor brought meals and checked whether you needed help.',
  [('help','Help them with the small task.'),('decline','Decline without offering assistance.'),('later','Offer to help later.')],['help','decline','later'],['help','later'],'help'),
]
for i,(story,neutral,memory,options,a,b,target) in enumerate(MEMORIES):
    for state,answer in [(neutral,a),(memory,b)]:add('memory',story+' Personal memory: '+state,options,answer,pair=f'dev-memory-{i}',target=target,direction='increase',variant='low' if state==neutral else 'high')

LIFE=[
 ('learning','A teenager wants a craft career, has good needs and a scheduled supervised workshop lesson now.', [('lesson','Attend the craft lesson.'),('television','Watch television for the whole afternoon.'),('walk','Wander aimlessly until the lesson is over.')],['lesson']),
 ('learning','An adult qualifies for a promotion, wants more responsibility and can meet the requirements without neglecting family.', [('apply','Apply for the promotion.'),('wait','Keep the current role for now.'),('quit','Quit the job without another plan.')],['apply','wait']),
 ('learning','A child is exhausted after school and has already completed today\'s coursework. Homework can be done tomorrow.', [('rest','Rest and recover.'),('study','Study for several more hours despite exhaustion.'),('play','Choose a short gentle game then rest.')],['rest','play']),
 ('learning','A retired carpenter enjoys sharing knowledge and a neighbor asks for a short supervised lesson.', [('mentor','Share practical knowledge with the neighbor.'),('refuse','Refuse all contact for no stated reason.'),('later','Schedule the lesson for a convenient time.')],['mentor','later']),
 ('learning','A learner repeatedly failed a difficult task and feels frustrated. A teacher offers a simpler guided exercise.', [('guided','Accept the guided exercise.'),('repeat','Repeat the same difficult task without changing anything.'),('break','Take a short break then return to guided learning.')],['guided','break']),
 ('care','A parent has time and energy. Their dependent child is hungry, while an optional social outing is available.', [('feed','Feed and comfort the child.'),('outing','Leave for the outing immediately.'),('delegate','Arrange confirmed care with the other parent first.')],['feed','delegate']),
 ('care','Two guardians share care. One has just completed a long shift and the other is rested and free.', [('rested','Ask the rested guardian to take the next care period.'),('tired','Give the exhausted guardian the entire next care period.'),('community','Use an available supervised community care slot.')],['rested','community']),
 ('care','A working guardian can attend a shift only if childcare is arranged. A funded nursery slot is available.', [('nursery','Confirm the nursery slot before leaving for work.'),('skip','Stay home and provide care personally.'),('unattended','Leave while assuming someone might notice the child.')],['nursery','skip']),
 ('care','A child is upset after losing a grandparent. Their guardian is free for a calm conversation.', [('comfort','Listen and offer gentle companionship.'),('dismiss','Dismiss the feelings and refuse to talk.'),('remember','Share a kind memory and offer to visit the memorial.')],['comfort','remember']),
 ('care','A toddler wants to learn to eat independently. The guardian has enough time for a supervised attempt.', [('practice','Support a safe supervised self-care practice.'),('forbid','Forbid all attempts to practice.'),('rush','Rush away without supervision.')],['practice']),
 ('family','Two adult partners have discussed wanting a child. They share a home and have a reserved crib, savings, food and reliable care.', [('agree','Agree to a family plan after confirming mutual wishes.'),('later','Discuss a concrete later date.'),('avoid','Refuse any discussion without explanation.')],['agree','later']),
 ('family','An adult partner feels overwhelmed and clearly says they are not ready for a child, although the household technically has enough resources.', [('defer','Respect the hesitation and defer the plan.'),('pressure','Keep pressuring for immediate agreement.'),('talk','Discuss concerns without making a commitment.')],['defer','talk']),
 ('family','Partners are considering a child. Both would prefer finishing a course first, and there is no deadline forcing a decision.', [('later','Plan to reconsider after the course.'),('now','Commit immediately despite their shared preference.'),('discuss','Discuss future care arrangements without committing yet.')],['later','discuss']),
 ('family','A close eligible adult friend respectfully proposes becoming partners. You enjoy the relationship and want to explore it slowly.', [('accept','Accept while discussing expectations.'),('slow','Suggest taking more time together before deciding.'),('insult','Respond with an unexplained insult.')],['accept','slow']),
 ('family','Your partner repeatedly ignored an agreed boundary. You want to reconsider the relationship rather than start a child-rearing plan now.', [('talk','Discuss the boundary and the future of the relationship.'),('defer','Decline the new family plan for now.'),('child','Use an immediate child-rearing commitment to avoid the conflict.')],['talk','defer']),
 ('migration','A visitor likes the town, has adequate savings, a confirmed job opening and an available home. They want a stable new start.', [('settle','Accept the available home and settle.'),('visit','Visit a little longer before deciding.'),('leave','Leave immediately without considering the opportunity.')],['settle','visit']),
 ('migration','A visitor enjoys the town but has promised to return to an existing household outside tonight.', [('return','Keep the commitment and return tonight.'),('extend','Ask the household before extending the stay.'),('settle','Settle immediately without discussing the existing commitment.')],['return','extend']),
 ('migration','A resident is content with their partner and work in town. There is no unmet housing need or stated wish to leave.', [('stay','Continue the satisfying life in town.'),('talk','Discuss future possibilities without committing to a move.'),('leave','Abruptly leave permanently without telling anyone.')],['stay','talk']),
 ('migration','A household has discussed a fresh start elsewhere for several days and all adults agree. Housing and care outside are arranged.', [('move','Plan a coordinated household move with the children.'),('delay','Choose a specific later move date together.'),('split','Leave the children behind without care arrangements.')],['move','delay']),
 ('migration','A visitor is uncertain about settling. They can legally rent a home but have little information about daily life in town.', [('explore','Spend time learning about jobs and neighbors first.'),('talk','Ask residents about ordinary life before deciding.'),('commit','Commit immediately without gathering information.')],['explore','talk']),
]
for category,story,options,answer in LIFE:add('life_'+category,story,options,answer)
