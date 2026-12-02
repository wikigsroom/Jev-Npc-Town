import json
from backend.world import World
from backend.replay import Recording,verify


class DelayedChoices:
    failed=False
    def __init__(self):self.pending=[];self.polls=0
    def available(self):return len(self.pending)<3
    def submit(self,request):self.pending.append(request);return True
    def poll(self):
        self.polls+=1
        if self.polls%3 or not self.pending:return None
        request=self.pending.pop(0)
        return {'id':request['id'],'result':{'id':request['options'][0]['id'],'seconds':.125,'source':'test-recorded-choice'}}


def test_replay_async_choices_manual_commands_and_full_state(tmp_path):
    w=World(broker=DelayedChoices());file=tmp_path/'town.jsonl';record=Recording(w,file)
    record.command({'op':'pause','value':False})
    for index in range(100):
        if index==7:record.command({'op':'input','x':1,'z':0})
        if index==22:record.command({'op':'pause','value':True})
        if index==25:record.command({'op':'pause','value':False})
        if index==60:record.command({'op':'action','kind':'read','id':'player-read'})
        record.step(.35)
    record.finish();result=verify(file)
    assert result['matched'],result
    assert result['inference_calls_during_playback']==0 and w.stats['eligible']>0


def test_changed_command_is_detected_by_replay(tmp_path):
    w=World();file=tmp_path/'town.jsonl';record=Recording(w,file)
    record.command({'op':'mode','value':'manage'});record.finish()
    lines=file.read_text(encoding='utf-8').splitlines()
    row=json.loads(lines[1]);row['value']['value']='role';lines[1]=json.dumps(row)
    file.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    assert not verify(file)['matched']
