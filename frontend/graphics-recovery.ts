import type {API} from './api';

/** Presentation recovery never owns the simulation clock or creates a new renderer. */
export class GraphicsRecovery {
  private dialog=document.createElement('dialog');
  private message:HTMLParagraphElement;
  private retry:HTMLButtonElement;
  private lost=false;
  private epoch=0;
  private paused=false;

  constructor(private api:API,private suspend:()=>void,private restored:()=>void){
    this.dialog.id='graphics-recovery';
    this.dialog.className='graphics-recovery';
    this.dialog.setAttribute('aria-labelledby','graphics-recovery-title');
    this.dialog.innerHTML='<p class="eyebrow">潮汐里 · 画面恢复</p><h2 id="graphics-recovery-title" tabindex="-1" autofocus>街道暂时隐去了</h2><p role="status" aria-live="polite"></p><p class="footnote">恢复后仍会保持暂停，由你决定何时继续。</p><div class="graphics-recovery-actions"><button class="secondary" type="button" hidden>重试暂停</button><button class="text-button" type="button" data-do="quit">保存并退出</button></div>';
    this.message=this.dialog.querySelector<HTMLParagraphElement>('[role="status"]')!;
    this.retry=this.dialog.querySelector<HTMLButtonElement>('.secondary')!;
    this.retry.addEventListener('click',()=>void this.pause(this.epoch));
    this.dialog.addEventListener('cancel',event=>event.preventDefault());
    document.body.append(this.dialog);
    window.addEventListener('jev-graphics-lost',()=>{
      this.lost=true;this.paused=false;this.api.graphicsAvailable=false;
      this.suspend();this.message.textContent='正在暂停小镇并等待画面恢复。';
      this.retry.hidden=true;
      if(!this.dialog.open)this.dialog.showModal();
      void this.pause(++this.epoch);
    });
    window.addEventListener('jev-graphics-restored',()=>{this.lost=false;this.finish();});
  }

  private async pause(epoch:number){
    this.retry.disabled=true;
    try{
      await this.api.command({op:'pause',value:true});
      if(epoch!==this.epoch)return;
      this.paused=true;
      this.message.textContent='小镇已暂停。正在等待画面恢复，你也可以保存后退出。';
      this.retry.hidden=true;this.finish();
    }catch(error){
      if(epoch!==this.epoch)return;
      this.message.textContent='暂未确认小镇暂停：'+(error as Error).message;
      this.retry.hidden=false;
    }finally{if(epoch===this.epoch)this.retry.disabled=false;}
  }

  private finish(){
    if(this.lost||!this.paused||!this.dialog.open)return;
    this.suspend();this.api.graphicsAvailable=true;
    this.dialog.close();this.restored();
  }
}
