import type {Connection} from './types';
export class API {
  connection!:Connection;
  graphicsAvailable=true;
  async init(){
    if(window.jevDesktop)this.connection=await window.jevDesktop.connection();
    else{
      const token=new URLSearchParams(location.hash.slice(1)).get('session')||sessionStorage.getItem('jev-session')||'';
      if(token)sessionStorage.setItem('jev-session',token);
      this.connection={url:location.origin,token,dataDir:''};
      if(location.hash)history.replaceState(null,'',location.pathname);
    }
  }
  async request<T=any>(route:string,body?:unknown,signal?:AbortSignal):Promise<T>{
    if(!this.graphicsAvailable&&body!==undefined){
      const command=body as Record<string,unknown>;
      const safeCommand=route==='command'&&(command.op==='focus'||command.op==='pause'&&command.value===true||command.op==='input'&&command.x===0&&command.z===0);
      const safeSave=['save','shutdown'].includes(route)||route==='replay'&&command.start===false;
      if(!safeCommand&&!safeSave)throw new Error('画面尚未恢复，小镇保持暂停。');
    }
    const r=await fetch(this.connection.url+'/api/'+route,{method:body===undefined?'GET':'POST',
      headers:{Authorization:'Bearer '+this.connection.token,...(body===undefined?{}:{'Content-Type':'application/json'})},
      body:body===undefined?undefined:JSON.stringify(body),signal:signal?AbortSignal.any([signal,AbortSignal.timeout(12000)]):AbortSignal.timeout(12000)});
    const value=await r.json();
    if(!r.ok||value?.ok===false)throw new Error(value?.error||'暂时无法连接本地小镇');
    return value as T;
  }
  command(data:Record<string,unknown>){return this.request('command',{id:crypto.randomUUID(),...data});}
}
