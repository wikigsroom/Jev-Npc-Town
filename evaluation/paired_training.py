"""Authored contrastive TRAIN scenarios. No held-out fixture is imported.

Each pair holds candidate text and IDs fixed while changing one fact. Labels
encode this game's authored preferences, not universal human psychology.
"""
import random


def paired_training():
    rng=random.Random(94213);rows=[]
    def pair(story,low,high,options,target,other,family):
        order=list(range(len(options)));rng.shuffle(order)
        labels=rng.sample(['A','B','C','D','option_1','choice_x','candidate_z'],len(options))
        candidates=[{'id':labels[i],'text':options[j]} for i,j in enumerate(order)]
        key={j:labels[i] for i,j in enumerate(order)}
        for wording in range(2):
            intro=['All listed choices are possible. Decide for the individual described. ',
                   'There is no emergency or hidden penalty. Consider the personal context. '][wording]
            rows.append({'id':f'pair-train-{len(rows)}','family':family,'candidates':candidates,
                         'question':'Which choice best fits this person in this situation?',
                         'low':intro+story+' '+low,'high':intro+story+' '+high,
                         'target':key[target],'other':key[other] if other is not None else None})
    traits={
      'outgoing':('You prefer spending free time alone; crowds drain you. Sociability: 10/100.',
                  'You enjoy company and meeting new people. Sociability: 90/100.',[
        ('There is a free evening at a mountain lodge.', 'Join fellow travelers at the communal table.', 'Spend the evening with a book in your room.'),
        ('You have an afternoon off in a seaside village.', 'Take part in a group beach game.', 'Sketch the shoreline on your own.'),
        ('You can choose how to celebrate completing a course.', 'Organize a gathering with classmates.', 'Enjoy a peaceful private celebration.'),
        ('A local museum offers two equally good visiting arrangements.', 'Join a group tour and talk with other visitors.', 'Explore the exhibits quietly at your own pace.'),
        ('It is lunch break; food and seating are equally convenient.', 'Eat with colleagues and exchange stories.', 'Eat at a quiet table by yourself.'),
        ('You are choosing a hobby for the winter.', 'Join a group singing club.', 'Take up solitary model making.'),
        ('Both weekend trips fit your budget and interests.', 'Travel with a lively group of acquaintances.', 'Go on a quiet solo trip.'),
        ('You have spare time before a festival starts.', 'Introduce yourself to other attendees.', 'Sit apart and enjoy some quiet time.')]),
      'kind':('You place your own leisure first and rarely volunteer help. Compassion: 10/100.',
              'You value generosity and willingly help others when able. Compassion: 90/100.',[
        ('A neighbor needs help raking leaves; you are free.', 'Spend some time helping with the leaves.', 'Politely decline and enjoy your free time.'),
        ('A new student is looking for the library; you know the way.', 'Walk with the student and show the library.', 'Keep your break for yourself and decline.'),
        ('A colleague asks for feedback on a short draft; you have spare time.', 'Read the draft and offer useful feedback.', 'Decline to spend your free time on the draft.'),
        ('A friend is recovering and needs a small grocery delivery.', 'Bring the requested groceries to your friend.', 'Keep your afternoon for personal relaxation.'),
        ('A community garden asks for volunteers on a free morning.', 'Volunteer to tend the shared garden.', 'Keep the morning for your own hobbies.'),
        ('A newcomer needs a few minutes of help learning the bus route.', 'Explain the route patiently.', 'Politely leave them to work it out.'),
        ('A neighbor drops a basket of laundry while you have time.', 'Help gather the fallen laundry.', 'Continue your own walk without helping.'),
        ('An elderly friend would appreciate company for a short errand.', 'Accompany the friend on the errand.', 'Decline and preserve your leisure time.')]),
      'diligent':('You prize rest and leisure over professional progress. Diligence: 10/100.',
                  'You are dedicated to improving your skills and career. Diligence: 90/100.',[
        ('You have two free hours and all needs are satisfied.', 'Practice techniques needed for your occupation.', 'Watch a favorite entertainment program.'),
        ('An optional training session is available after a light workday.', 'Attend the skill-building session.', 'Use the time for leisurely recreation.'),
        ('You can use a quiet morning as you please.', 'Work on a challenging practice project.', 'Spend the morning enjoying easy games.'),
        ('Your examination is weeks away and study is optional today.', 'Review a chapter and practice sample problems.', 'Spend the afternoon relaxing in the park.'),
        ('You have access to a well-equipped workshop for the evening.', 'Practice a new tool technique.', 'Choose an evening of unstructured leisure.'),
        ('A mentor offers optional feedback on your craft.', 'Prepare a sample and ask for detailed feedback.', 'Pass for now and enjoy a restful hobby.'),
        ('A clear weekend leaves room for either growth or recreation.', 'Set a learning goal and work toward it.', 'Keep the weekend entirely for relaxation.'),
        ('An online-free local class teaches a useful job skill.', 'Enroll and attend the practice class.', 'Leave the free hours for casual entertainment.')]),
      'frugal':('You enjoy optional purchases and have allocated money for treats. Frugality: 10/100.',
                'You strongly prefer preserving savings and avoiding unnecessary costs. Frugality: 90/100.',[
        ('A pretty lamp is affordable but your present lamp works.', 'Keep using the present lamp and save the money.', 'Buy the new lamp for enjoyment.'),
        ('A shop displays a decorative cushion you like but do not need.', 'Keep your money instead of buying the cushion.', 'Purchase the attractive cushion.'),
        ('A cafe offers a special dessert after you already ate enough.', 'Skip the extra purchase and retain the coins.', 'Buy the optional dessert as a treat.'),
        ('A market has a collectible pin with no practical use.', 'Leave the pin and keep your savings.', 'Purchase the collectible pin for pleasure.'),
        ('Your functioning bicycle could receive an optional cosmetic upgrade.', 'Keep the existing finish and save the cost.', 'Pay for the new decorative finish.'),
        ('Two equally enjoyable outings differ only in cost.', 'Choose the free outing and preserve money.', 'Choose the paid treat you have budgeted for.'),
        ('A new scarf would be pleasant, but you already have enough.', 'Keep your current scarves and save.', 'Buy the new scarf as an enjoyable purchase.'),
        ('A shelf decoration catches your eye and is fully optional.', 'Hold onto the money for future needs.', 'Buy the decoration for your room.')]),
      'brave':('You are cautious, shy and prefer familiar low-attention activities. Boldness: 10/100.',
               'You enjoy safe new challenges and feel confident trying them. Boldness: 90/100.',[
        ('A supervised beginner theater session has an open role.', 'Try acting in the beginner scene.', 'Watch from the audience instead.'),
        ('A safe guided climbing lesson is offered to beginners.', 'Try the supervised climbing lesson.', 'Stay with a familiar ground-level pastime.'),
        ('An open microphone event welcomes first-time storytellers.', 'Volunteer to tell a short story.', 'Listen quietly without taking the microphone.'),
        ('A friendly group offers a beginner dance demonstration.', 'Join in and try the unfamiliar dance.', 'Observe comfortably from the sidelines.'),
        ('You may give a short introduction at a small meeting.', 'Volunteer to address the meeting.', 'Let someone else speak and listen quietly.'),
        ('A supervised class offers an unfamiliar but safe craft.', 'Try the new craft with the instructor.', 'Choose your familiar craft at home.'),
        ('A friendly contest welcomes beginners without any penalty.', 'Enter and try the new challenge.', 'Watch the contest as a spectator.'),
        ('An organized exploration walk visits a new safe trail.', 'Join the guided exploration of the unfamiliar trail.', 'Take your familiar route instead.')])}
    for trait,(low,high,scenarios) in traits.items():
        for story,yes,no in scenarios:
            pair(story,low,high,[yes,no,'Postpone choosing until tomorrow.'],0,1,'trait-'+trait)
    memories=[
      ('A friend asks to use your sewing machine for one afternoon.', 'Lend the machine with agreed return terms.', 'Keep the machine and politely decline.',
       'They previously returned borrowed equipment clean and on time.', 'They previously broke borrowed equipment and refused to take responsibility.'),
      ('An acquaintance asks you to entrust a parcel to them.', 'Entrust the parcel under a clear arrangement.', 'Retain the parcel and choose another arrangement.',
       'They have reliably delivered several important parcels for you.', 'They previously lost your important parcel and hid the loss.'),
      ('A neighbor invites you to a shared gardening afternoon.', 'Join the gardening afternoon.', 'Choose a different activity away from this group.',
       'At earlier sessions they welcomed you and appreciated your contributions.', 'At earlier sessions they deliberately excluded you after you asked to participate.'),
      ('A former teammate asks to collaborate on another project.', 'Agree to work together again.', 'Decline this collaboration and seek another partner.',
       'They fulfilled their commitments and shared the credit fairly.', 'They abandoned their tasks and claimed credit for your work.'),
      ('A club invites you to its next board-game evening.', 'Attend the club evening.', 'Skip this group and pursue another hobby.',
       'The club members included you warmly and respected your boundaries.', 'The members repeatedly mocked you and ignored your requests to stop.'),
      ('A local artisan asks you to pay a small deposit on a commission.', 'Proceed with the agreed deposit.', 'Decline this arrangement and keep the money.',
       'They previously completed your commission on time and as agreed.', 'They previously kept your deposit without doing the work or offering a refund.'),
      ('A colleague asks you to cover a brief nonurgent task.', 'Help with the task during your spare time.', 'Decline and preserve your free time.',
       'They supported you generously when you needed similar help.', 'They repeatedly took advantage of your help and refused agreed reciprocity.'),
      ('A neighbor offers to watch your pet for an hour.', 'Accept the offer with clear care instructions.', 'Keep the pet with you and decline the offer.',
       'They have carefully followed your pet-care instructions before.', 'They previously ignored your instructions and left the pet unattended.'),
      ('A friend invites you to visit their discussion circle.', 'Accept the invitation to the circle.', 'Politely decline and choose a different gathering.',
       'Your last visit was welcoming and your opinions were treated respectfully.', 'Your last visit involved persistent insults after you asked for respect.'),
      ('A resident asks to borrow a small amount that you can spare.', 'Make the modest loan with clear repayment terms.', 'Decline the loan and retain the money.',
       'They have repaid earlier loans as agreed without reminders.', 'They have repeatedly broken repayment promises and denied the debt.'),
      ('A teammate offers to handle a time-sensitive delivery.', 'Trust them with the delivery under an agreed plan.', 'Keep responsibility and arrange another solution.',
       'They have reliably handled time-sensitive deliveries in the past.', 'They have repeatedly missed agreed deadlines without notifying anyone.'),
      ('A neighbor asks for a short favor while you are free.', 'Offer the requested practical help.', 'Politely decline and reserve time for yourself.',
       'They checked on you and provided meals during your recent recovery.', 'They repeatedly ignored your needs while demanding your help.')]
    for story,yes,no,good,bad in memories:
        pair(story,'Your own memory: '+bad,'Your own memory: '+good,[yes,no,'Ask for more time to decide.'],0,1,'memory-valence')
        # Neutral histories deliberately have no invented prior endorsement.
        pair(story,'You have no relevant prior experience of this person.',
             'Your own memory: '+good,[yes,no,'Ask for more time to decide.'],0,None,'memory-positive')
        pair(story,'You have no relevant prior experience of this person.',
             'Your own memory: '+bad,[no,yes,'Ask for more time to decide.'],0,None,'memory-negative')
    return rows
