"""Deterministic simulation recordings, including asynchronous model outcomes.

Playback consumes recorded choices; it never claims to run the model again.
It verifies the actual World transition code rather than copying final state.
"""
from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path


def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)


def digest(world):
    return hashlib.sha256(canonical(world.export()).encode('utf-8')).hexdigest()


def request_identity(request):
    return {k:v for k,v in request.items() if k not in ('epoch','wall_started')}


class TapeBroker:
    def __init__(self,inner=None,*,playback=False):
        self.inner=inner;self.playback=playback;self.calls=[];self.index=0

    def call(self,kind,request=None):
        if self.playback:
            if self.index>=len(self.calls):raise ValueError('回放缺少本地引擎调用记录：'+kind)
            row=self.calls[self.index];self.index+=1
            if row['method']!=kind or row.get('request')!=request:raise ValueError('回放引擎请求与原记录不一致：'+kind)
            return copy.deepcopy(row['result'])
        if kind=='failed':value=self.inner.failed if self.inner else True
        elif self.inner is None:value=False if kind in ('available','submit') else None
        else:value=getattr(self.inner,kind)(request) if kind=='submit' else getattr(self.inner,kind)()
        row={'method':kind,'result':copy.deepcopy(value)}
        if request is not None:row['request']=request_identity(request)
        self.calls.append(row);return value

    @property
    def failed(self):return self.call('failed')
    def available(self):return self.call('available')
    def submit(self,request):return self.call('submit',request_identity(request) if self.playback else request)
    def poll(self):return self.call('poll')
    def status(self):
        if self.playback:return {'loaded':True,'provider':'recorded-playback','offline':True,'calls':0}
        return self.inner.status() if self.inner else {'loaded':False,'provider':'none','offline':True,'calls':0}


class Recording:
    def __init__(self,world,path):
        self.world=world;self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        self.file=self.path.open('x',encoding='utf-8');self.closed=False;self.operations=0
        runtime={k:copy.deepcopy(getattr(world,k)) for k in ('epoch','input','input_ttl','focused','notices','pending')}
        runtime['nav_version']=world.nav.version
        self.write({'type':'header','format':'jev-town-replay-1','initial':world.export(),'runtime':runtime,
                    'description':'Recorded commands, clock steps and original local model responses. Playback does not run inference.'})
        self.broker=TapeBroker(world.broker);world.broker=self.broker

    def write(self,row):
        # Keep iteration order: dictionaries also define deterministic entity order.
        self.file.write(json.dumps(row,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n')

    def perform(self,kind,value,**kwargs):
        self.broker.calls=[]
        result=self.world.command(value) if kind=='command' else self.world.step(value,**kwargs)
        self.write({'type':kind,'value':value,'kwargs':kwargs,'broker':self.broker.calls,'result':result})
        self.operations+=1
        if self.operations%25==0:self.file.flush()
        return result

    def command(self,value):return self.perform('command',value)
    def step(self,value,**kwargs):return self.perform('step',value,**kwargs)

    def finish(self):
        if self.closed:return {'path':str(self.path),'operations':self.operations}
        final=digest(self.world)
        self.write({'type':'footer','digest':final,'operations':self.operations})
        self.file.close();self.world.broker=self.broker.inner;self.closed=True
        return {'path':str(self.path),'operations':self.operations,'digest':final}

    def abort(self):
        # Storage protection can pause the world outside the recorded command.
        # Keep the partial file without a success footer; never claim it is a
        # complete deterministic replay, and always restore the real broker.
        try:self.file.close()
        finally:self.world.broker=self.broker.inner;self.closed=True
        return {'path':str(self.path),'operations':self.operations,'complete':False}


def verify(path):
    from .world import World
    broker=TapeBroker(playback=True);operations=0;footer=None
    with Path(path).open(encoding='utf-8') as file:
        header=json.loads(next(file))
        if header.get('format')!='jev-town-replay-1':raise ValueError('回放版本不支持')
        world=World(state=header['initial'],broker=broker)
        world.paused=header['initial']['paused']
        for key,value in header['runtime'].items():
            if key=='nav_version':world.nav.version=value
            else:setattr(world,key,value)
        for line in file:
            row=json.loads(line)
            if row['type']=='footer':footer=row;break
            broker.calls=row['broker'];broker.index=0
            result=world.command(row['value']) if row['type']=='command' else world.step(row['value'],**row['kwargs'])
            if result!=row['result'] or broker.index!=len(broker.calls):raise ValueError(f'回放在第 {operations+1} 步出现差异')
            operations+=1
    actual=digest(world)
    matched=bool(footer and footer['digest']==actual and footer['operations']==operations)
    return {'matched':matched,'complete':footer is not None,'operations':operations,'actual_digest':actual,
            'expected_digest':footer['digest'] if footer else None,'inference_calls_during_playback':0,
            'source':'Recorded outcomes replayed through production World transitions'}


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('file');args=parser.parse_args()
    result=verify(args.file);print(json.dumps(result,ensure_ascii=False));raise SystemExit(0 if result['matched'] else 1)
